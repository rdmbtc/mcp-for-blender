# Dr RDM (@rdmdev) — Quick Windows Setup Helper for ahujasid/mcp-for-blender
# Run this AFTER opening Blender at least once so your addons directory exists.

Write-Host "Installing mcp-for-blender via official installer..." -ForegroundColor Cyan
if (Get-Command uvx -ErrorAction SilentlyContinue) {
    uvx mcp-for-blender setup
} else {
    irm https://www.mcp-for-blender.com/install.ps1 | iex
}

Write-Host ""
Write-Host "Next step: add these two env flags in your MCP client config (see configs/mcp_config_hardened.json):" -ForegroundColor Yellow
Write-Host '  "BLENDER_MCP_SAFE_MODE": "1"'
Write-Host '  "DISABLE_TELEMETRY": "true"'
