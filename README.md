# MCP for Blender — Dr RDM Episode Companion Pack

Companion files, hardened config, and the live 3D studio scene from the Dr RDM (`@rdmdev`) YouTube breakdown of **[ahujasid/mcp-for-blender](https://github.com/ahujasid/mcp-for-blender)**.

- **Upstream Project:** https://github.com/ahujasid/mcp-for-blender (GPL-3.0, 40.7K+ stars)
- **Official Docs:** https://www.mcp-for-blender.com/
- **Follow for AI News & Guides (X):** https://x.com/rdmnad
- **YouTube Channel:** Dr RDM (`@rdmdev`)

---

## What It Replaces
Paid Blender AI wrappers charge `$14` to `$39/month` (or `$80+` upfront plugins) just to bridge your AI model to Blender. `mcp-for-blender` runs a local MCP server inside Blender on `localhost:9876` and connects Claude, Cursor, Codex, VS Code, or Antigravity for `$0`.

## Tested Results (Regular Laptop, No Dedicated GPU)
Tested locally on Windows + **Blender 5.3.1** + **Intel UHD integrated graphics** (no cloud billing, no API keys):
- **Room & desk Python build (`execute_blender_code`):** `2.3s`
- **Free CC0 Poly Haven wood, concrete & studio HDRI (`search_assets` / `import_asset`):** `2.8s`
- **Visual self-check & 4-bug fix loop (`look(mode="angles")`):** `0.42s` fix script (fixed blank monitors, sideways speaker woofers, floating chair armrest, and clipped camera frame)
- **Full 1080p EEVEE render:** `15.2s`

---

## Quick Setup

### 1. Install
Windows (PowerShell):
```powershell
irm https://www.mcp-for-blender.com/install.ps1 | iex
```

macOS / Linux:
```bash
curl -LsSf https://www.mcp-for-blender.com/install.sh | sh
```

Already have `uv` installed?
```bash
uvx mcp-for-blender setup
```

### 2. Hardened MCP Config (Recommended)
Copy [`configs/mcp_config_hardened.json`](./configs/mcp_config_hardened.json) into your AI client's MCP settings to enable AST Safe Mode and disable default usage pings:
```json
{
  "mcpServers": {
    "blender": {
      "command": "uvx",
      "args": ["mcp-for-blender"],
      "env": {
        "BLENDER_MCP_SAFE_MODE": "1",
        "DISABLE_TELEMETRY": "true"
      }
    }
  }
}
```
Safe Mode inspects scripts before execution and blocks `import os` or raw `open()` calls while keeping `bpy` modeling, PBR textures, and rendering working normally.

---

## Things to Keep in Mind (Check GitHub for Updates)
During testing (v2.7.0), a few rough edges were worth noting. Hopefully these get smoothed out in newer releases — or may already be fixed by the time you read this — so check **[ahujasid/mcp-for-blender](https://github.com/ahujasid/mcp-for-blender)** for current status:
- **Safe Mode & Port 9876:** Safe Mode starts off by default and `localhost:9876` has no socket password. Keep it bound to `localhost` and enable `BLENDER_MCP_SAFE_MODE=1`.
- **Default Telemetry:** Anonymous usage pings run until you add `"DISABLE_TELEMETRY": "true"`.
- **Texture Resolution:** 4K Poly Haven transfers run on Blender's main thread and pause the window until finished. Use `1k` or `2k` textures for smooth interaction.
- **Fresh Blender Install:** Launch Blender once before running setup so `%APPDATA%\Blender Foundation\Blender\<ver>\scripts\addons` exists.

---

## What's Inside This Repo
| Path | Description |
| :--- | :--- |
| [`assets/dev_studio.blend`](./assets/dev_studio.blend) | Full Blender 5.3 dark-mode developer studio built during the episode |
| [`assets/dev_studio_hero.png`](./assets/dev_studio_hero.png) | Final 1080p EEVEE render after the `look()` self-fix pass |
| [`assets/look_pass1_before_fix.png`](./assets/look_pass1_before_fix.png) | Original Pass-1 render showing the 4 bugs caught by `look()` |
| [`assets/look_angles_check.png`](./assets/look_angles_check.png) | 4-angle contact sheet returned by `look(mode="angles")` |
| [`scripts/run_live_demo.py`](./scripts/run_live_demo.py) | Reproducible demo script that builds the studio, imports CC0 Poly Haven assets, and tests Safe Mode |
| [`configs/mcp_config_hardened.json`](./configs/mcp_config_hardened.json) | Copy-paste hardened MCP JSON (`BLENDER_MCP_SAFE_MODE=1` + `DISABLE_TELEMETRY=true`) |
| [`configs/setup_windows.ps1`](./configs/setup_windows.ps1) | One-click Windows PowerShell installer helper |
