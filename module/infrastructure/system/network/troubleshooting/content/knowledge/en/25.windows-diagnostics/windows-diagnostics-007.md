# Comparing User Proxy, System Proxy, and Application Configuration

A Windows host can open `https://api.example.test` in Microsoft Edge, yet a Windows Service on the same machine reports `407 Proxy Authentication Required`. In PowerShell, `Test-NetConnection api.example.test -Port 443` fails, while `curl.exe` through a proxy returns HTTP 200. An operator can easily jump to “machine has no internet”, “wrong DNS”, or “firewall blocks 443”. In reality, these probes may take **different paths**: the browser uses the interactive user's proxy; the service uses **WinHTTP**, a dedicated proxy, or different credentials; `Test-NetConnection` tries TCP **directly** to the target hostname without issuing HTTP CONNECT to a proxy; and `curl.exe` may read environment variables or explicit arguments.

This lesson belongs to the **Windows Diagnostics** chapter of the `NETWORK_TROUBLESHOOTING` module. The goal is to compare **user proxy, WinHTTP/system proxy, and per-application proxy settings**, then gather evidence across DNS → IP/routing → TCP → HTTP CONNECT → TLS → HTTP. Never reset WinHTTP, disable proxies, or bypass TLS certificate validation before identifying the real cause.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish proxy settings across **Windows user**, **WinHTTP**, and **application/process**, rather than assuming all software shares one proxy.
- Explain **manual proxy, PAC, WPAD/auto-detect, bypass, user policy, service identity**, and how selection shifts by hostname, URL, and VPN state.
- Separate **DIRECT** from **HTTPS via HTTP proxy/CONNECT**, TCP to the proxy vs. TCP to origin, and whether DNS runs at the client or the proxy.
- Use read-only commands (`Get-ItemProperty`, `netsh winhttp show proxy`, `Get-CimInstance`, `Get-NetTCPConnection`, `Resolve-DnsName`, `Test-NetConnection`, `curl.exe`, and `Get-NetRoute`) to verify each layer.
- Explain why Edge/Chrome, Firefox, Windows Services, Scheduled Tasks, Windows PowerShell 5.1, PowerShell 7, Java, Python, Node.js, and HTTP libraries can use different settings.
- Correctly interpret **407 proxy auth, 403 policy, 502/504 upstream, CONNECT 200, TLS interception/trust, and origin HTTP status**.
- Build a diagnostic matrix holding **URL, account, method, timestamp, IP, and proxy route** constant, preserving evidence and verifying safely post-fix.

## 2. Same URL, Multiple Paths

~~~mermaid
flowchart LR
    U["Windows user session<br/>browser/desktop"] --> US["User proxy<br/>Manual / PAC / WPAD"]
    S["Windows Service<br/>separate account"] --> WH["WinHTTP default<br/>or app override"]
    C["CLI / other app"] --> APP["Env vars / config / SDK"]
    US --> P["HTTP proxy / secure web gateway"]
    WH --> P
    APP --> P
    US -. "DIRECT if bypassed" .-> O["Origin API/VIP"]
    WH -. "DIRECT if app chooses" .-> O
    APP -. "DIRECT if app chooses" .-> O
    P --> O
~~~

This diagram illustrates **sources of proxy selection**, not three proxies chained in series. A WinHTTP app can set a proxy **per request**; a Java app may read JVM properties instead of WinHTTP; `curl.exe` may read environment variables. **There is no single universal precedence rule across all software.**

### 2.1. DIRECT and HTTP proxy paths differ on DNS

~~~text
DIRECT to https://api.example.test/v1/health:
  Windows client → DNS for api.example.test → origin IP:443
  → TCP connect → TLS certificate verification → HTTP response

HTTP proxy for HTTPS:
  Windows client → DNS for proxy.corp.example (if needed)
  → proxy IP:8080 → TCP connect
  → CONNECT api.example.test:443
  → proxy resolves DNS/routes to origin
  → TCP tunnel, then TLS with origin hostname
  → HTTPS request and response
~~~

In the second case, the client **does not necessarily resolve** the origin IP itself; the proxy may use a different resolver and pick a different IP. Therefore `Resolve-DnsName` on the client, `Test-NetConnection origin:443`, and an HTTPS call **via proxy** are not three tests of the same connection branch.

## 3. Three Configuration Sources and a Policy Layer

| Source | Typically stored/configured in | Context | Does NOT guarantee |
| --- | --- | --- | --- |
| **User proxy (WinINet/Windows Settings)** | Settings → Network & Internet → Proxy; Internet Options/LAN Settings; user registry | Many browsers/desktop apps reference per-account system proxy settings | Automatically applying to Windows Services under other accounts |
| **WinHTTP** | `netsh winhttp show proxy`, WinHTTP APIs, session/request options | Apps/services actually using WinHTTP, depending on version/config | Being the global proxy for every app, even apps using WinHTTP overrides |
| **Application proxy** | Config files, HTTP client/SDK, environment, JVM properties, CLI args | A single app/process, potentially per-URL | Matching user UI or WinHTTP |
| **Administrative policy** | Group Policy, MDM, browser enterprise policy, security agent | User, device, or app depending on policy | User edits sticking instead of being overridden by policy |
| **In-path proxy/device** | Transparent interception, VPN, cloud/secure web gateway | Can affect traffic even when apps believe they go DIRECT | Appearing in proxy registry keys |

**WinINet and WinHTTP are separate APIs/models**, and cannot be oversimplified to “interactive app vs. service”. Some newer WinHTTP versions support advanced/per-user options; some services do not use WinHTTP at all, while some desktop apps do. Verify **the actual API and account**.

## 4. Current User Account Proxy

On modern Windows, Settings → Network & Internet → Proxy typically exposes:

- **Automatically detect settings**: enables proxy auto-detection, potentially contacting WPAD depending on OS/policy.
- **Use setup script**: URL pointing to a **PAC file** that decides proxies per request.
- **Manual proxy**: proxy hostname/IP and port, optionally per scheme.
- **Bypass/exceptions**: host/direct patterns; exact matching semantics vary by API/app.

Internet Properties → Connections → LAN settings also reflects legacy WinINet-related proxy configuration. The UI of **user A** is not the configuration of a service running under **`LocalSystem`** or domain account B.

### 4.1. Reading user registry with PowerShell (read-only)

~~~powershell
$path = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings'
Get-ItemProperty -Path $path |
    Select-Object ProxyEnable,ProxyServer,ProxyOverride,AutoConfigURL,AutoDetect

# Record the identity of the current PowerShell process itself
whoami
whoami /user
~~~

Simulated example:

~~~text
ProxyEnable  : 1
ProxyServer  : proxy.corp.example:8080
ProxyOverride: <local>;*.internal.example
AutoConfigURL:
AutoDetect   : 0
~~~

**How to read:**

- `ProxyEnable=1` normally indicates manual proxy in this user's registry data, not a summary of all policies/apps.
- `ProxyServer` may look like `http=proxy1:8080;https=proxy2:8443`, distinguishing URL **scheme** from how TLS connects to the proxy.
- `ProxyOverride` may contain `<local>` for dotless hostnames under WinINet semantics; it **does not automatically include all RFC1918 subnets**.
- `AutoConfigURL` is the PAC URL if set; `AutoDetect` may be absent from this key depending on version/policy.
- `HKCU` here belongs to the **current process's** profile, not another Windows Service's profile.

If `ProxyEnable=0`, **do not conclude DIRECT**, because PAC/auto-detect or app-specific proxies may still apply. Conversely, seeing a proxy in the registry does not prove a request used it; verify policy and actual sockets/logs.

### 4.2. Security notes when collecting configuration

Proxy URLs, PAC URLs, usernames, and policies can expose network topology or auth details. Never dump full registries, user profiles, or histories into public tickets. Redact internal details when reporting, and never write to HKCU/HKLM during investigation.

## 5. WinHTTP Default Proxy: netsh Reflects Only One Scope

~~~powershell
# WinHTTP classic default proxy (read-only).
netsh winhttp show proxy

# Read OS build to know version capabilities.
Get-ComputerInfo | Select-Object WindowsProductName,WindowsVersion,OsBuildNumber
~~~

Example:

~~~text
Current WinHTTP proxy settings:
    Proxy Server(s) : proxy-winhttp.corp.example:8080
    Bypass List     : *.internal.example;<local>
~~~

Or:

~~~text
Current WinHTTP proxy settings:
    Direct access (no proxy server).
~~~

**Limitation:** “Direct access” describes only the default proxy displayed by that command in that scope. It does not prove every WinHTTP request, browser, PowerShell, Java, or Python process goes direct: apps can use per-session/per-request proxy APIs, PAC/WPAD, WinHTTP advanced/user settings (depending on OS), or environment variables.

### 5.1. Where to look first

| Symptom | First source to inspect | Why |
| --- | --- | --- |
| Edge/Chrome under user A fails | User settings + browser policy + socket | Usually integrates OS proxy, yet has policies/flags |
| WinINet desktop app fails | User-context WinINet/PAC | Usually isolated per user |
| WinHTTP service fails | WinHTTP session/default + app config | Default is not guaranteed to be effective request proxy |
| PowerShell/cURL CLI fails | Edition/runtime, environment, CLI args | PS 5.1 has `curl` alias; `curl.exe` is a separate binary |
| Java/Python service fails | Process env + SDK/runtime config + service account | Often ignores WinHTTP |

**Commands NOT to execute during observation:**

~~~text
netsh winhttp set proxy ...
netsh winhttp import proxy source=ie
netsh winhttp reset proxy
~~~

These are **state-mutating commands**. `import proxy source=ie` does not guarantee copying all PAC/WPAD decisions, credentials, auth policies, or app overrides. Resetting proxy can sever egress for multiple Windows Services.

## 6. PAC and WPAD: Selecting a Proxy Per Exact URL

A PAC (Proxy Auto-Configuration) script typically implements `FindProxyForURL(url, host)`:

~~~javascript
// Academic illustrative PAC snippet, not a production deployment config.
function FindProxyForURL(url, host) {
    if (dnsDomainIs(host, ".internal.example")) {
        return "DIRECT";
    }
    if (shExpMatch(url, "https://api.example.test/*")) {
        return "PROXY proxy-a.corp.example:8080";
    }
    return "PROXY proxy-b.corp.example:8080; DIRECT";
}
~~~

PAC can return `DIRECT` for internal APIs, proxy A for one URL, and proxy B for another. **Fallback to DIRECT** when a proxy is unreachable depends on engine, client, and policy; do not assume every application handles the returned string identically.

WPAD (Web Proxy Auto-Discovery) discovers configuration automatically via OS-supported mechanisms such as DHCP/DNS. When troubleshooting, record:

1. **PAC URL source:** user settings, GPO/MDM, or auto-detect?
2. **Actual PAC version** used by the app and download/parse/cache state?
3. **Decision for the exact URL:** scheme, hostname, path, DNS, IPv4/IPv6?
4. Do functions like `myIpAddress`, `dnsResolve`, `isInNet`, or `shExpMatch` depend on network/VPN state?
5. Does the app/service **support PAC/WPAD**, or only manual proxy?
6. Is proxy fallback permitted by security policy?

Never fetch/execute unverified PAC scripts on production. Rogue WPAD/PAC can redirect traffic to an attacker-controlled proxy; if suspected, verify the source with network/security admins per procedure.

## 7. Bypass and NO_PROXY Lack Universal Semantics

| Bypass source | Example | Pitfall |
| --- | --- | --- |
| WinINet `ProxyOverride` | `*.internal.example;<local>` | `<local>` usually means dotless hostnames, not all private IPs |
| WinHTTP bypass | `*.internal.example` | Default/mapping can differ from user and app overrides |
| PAC | `DIRECT` per hostname/URL/interface | Script decides dynamically, not just string suffix |
| `NO_PROXY`/`no_proxy` | `localhost,127.0.0.1,.internal.example` | Matching hostnames, ports, wildcards, CIDRs, IPv6 varies by library |
| Browser enterprise policy | Policy bypass list | May override GUI settings |
| Application | `http.nonProxyHosts`, custom patterns | Depends on exact HTTP client/library |

Never assume every client parses `NO_PROXY=10.0.0.0/8` or IPv6 literals identically. One app may bypass `api.internal.example` while another sends it through the proxy; if the proxy lacks an internal route, only the second app fails.

### 7.1. Bypass mismatch illustration

~~~text
Browser:
    PAC for *.internal.example → DIRECT
    api.internal.example → 10.60.2.30:443 → TCP/TLS/HTTP PASS

Service:
    App proxy → proxy.corp.example:8080
    Bypass misses *.internal.example
    Proxy CONNECT api.internal.example:443
    Proxy has no route to 10.60.2.0/24 → 502 or 504
~~~

The sound conclusion here is **the two apps took different paths**. Direct success does not prove the proxy works, nor does it justify opening ports indiscriminately on the server.

## 8. Process Environment Variables: HTTP_PROXY, HTTPS_PROXY, ALL_PROXY, NO_PROXY

~~~text
HTTP_PROXY / http_proxy
HTTPS_PROXY / https_proxy
ALL_PROXY / all_proxy
NO_PROXY / no_proxy
~~~

Many tools honor these variables, yet **there is no universal precedence across runtimes**. In many HTTP clients, `HTTPS_PROXY` specifies which proxy to use for **HTTPS URLs**, not necessarily a proxy reached over TLS; `http://proxy:8080` can still tunnel HTTPS via `CONNECT`.

~~~powershell
# Do not print raw values, as proxy env vars can contain user:password/tokens.
$names = 'HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','NO_PROXY',
         'http_proxy','https_proxy','all_proxy','no_proxy'
$names | ForEach-Object {
    $v = [Environment]::GetEnvironmentVariable($_, 'Process')
    $length = 0
    if ($null -ne $v) { $length = $v.Length }
    [pscustomobject]@{
        Name=$_; Defined=($null -ne $v);
        Length=$length
    }
}

# User/Machine variables can seed new processes.
foreach ($scope in 'User','Machine') {
    foreach ($name in 'HTTP_PROXY','HTTPS_PROXY','NO_PROXY') {
        $v = [Environment]::GetEnvironmentVariable($name, $scope)
        [pscustomobject]@{ Scope=$scope; Name=$name; Defined=($null -ne $v) }
    }
}
~~~

An already-running Windows Service **does not automatically pick up environment edits** made in a console user session. Process-scope env vars can also be injected by launchers, scheduled tasks, containers, or service wrappers.

### 8.1. Distinguishing by runtime

- **Python `requests`:** usually honors env vars by default (`trust_env`), though session/per-request proxies or app code can override.
- **Java:** uses properties such as `http.proxyHost`, `https.proxyHost`, `http.nonProxyHosts`, `java.net.useSystemProxies`; embedded HTTP libraries may follow separate policies.
- **Node.js:** automatic handling of `HTTP_PROXY`/`HTTPS_PROXY` varies by version, HTTP client/agent/dispatcher, and config; do not assume every `fetch` supports it natively.
- **PowerShell/.NET:** `Invoke-WebRequest`, `HttpClient`, and `WebRequest` proxy handling varies by edition, runtime, defaults, and app overrides.
- **Git, npm, pip, Docker, management agents:** often keep their own proxy config files rather than reading WinHTTP defaults.

Never dump all of `Env:` or raw process command lines into open tickets: they frequently contain passwords, access tokens, cloud credentials, and private proxy hosts.

## 9. Windows Services: Account and Real Process

A service running under `LocalSystem`, `NetworkService`, `LocalService`, a virtual service account, or a domain account can differ from an interactive user in **HKCU/WinINet profile, proxy auth permissions, startup environment, and certificate trust**.

~~~powershell
# Example: read-only check of a known service; substitute real service name.
Get-CimInstance Win32_Service -Filter "Name='ExampleSvc'" |
    Select-Object Name,State,StartName,ProcessId,PathName

# Real service PID; helper/worker subprocesses may also exist.
$svc = Get-CimInstance Win32_Service -Filter "Name='ExampleSvc'"
if ($svc.ProcessId -gt 0) {
    Get-Process -Id $svc.ProcessId |
        Select-Object Id,ProcessName,StartTime,Path
}
~~~

`PathName` or command lines may include sensitive flags: redact before reporting. A service can spawn multiple workers/subprocesses; the PID in Service Control Manager **is not necessarily the PID opening the HTTP client TCP socket**.

### 9.1. Why running PowerShell as user A does not reproduce service B

- User A's `HKCU` **differs** from service B.
- Browser A may send integrated Kerberos/NTLM credentials; service B may lack matching proxy permissions.
- The proxy trust CA may live in A's `CurrentUser\Root`, while service B uses a different user store or custom app truststore.
- Console user's env differs from the running service's startup env.
- The app may configure proxies per-request rather than relying on WinHTTP defaults.

Workflow: record **identity, PID, runtime, effective application config**, fetch proxy access logs for account B, and verify the actual TCP peer. If testing under the target account is needed, use authorized admin/delegation mechanisms; never impersonate `LocalSystem` or inspect another user's profile improperly.

## 10. Get-NetTCPConnection: Real TCP Endpoints Opened by a Process

~~~powershell
# Read-only established TCP connections.
Get-NetTCPConnection -State Established |
    Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess

# If application PID is known:
$targetPid = 1234   # Example only; substitute real PID.
Get-NetTCPConnection -OwningProcess $targetPid |
    Select-Object State,LocalAddress,LocalPort,RemoteAddress,RemotePort

# Classic fallback if cmdlet unavailable:
netstat -ano -p tcp
~~~

If the app opens a socket to `10.20.1.10:8080`, evidence supports **connecting to a proxy**; if to `10.60.2.30:443`, it aligns with **direct origin** or another intermediate endpoint. Correlate **PID, request timestamp, hostname/IP, NAT/VPN, and logs**:

- TCP established to the proxy **does not prove CONNECT 200/auth succeeded**.
- HTTP/2 connection pooling/keepalive may avoid creating a new SYN per request.
- One process can hold both direct and proxied connections simultaneously for different URLs.
- `netstat -p tcp` omits QUIC/UDP; for HTTP/3 issues, collect UDP/app logs separately.
- A helper process may handle proxy connections rather than the main GUI/service PID.

## 11. Comparing Origin DNS, Proxy DNS, and Two TCP Probes

Example names/IPs:

~~~text
URL:          https://api.example.test/v1/health
Proxy:        proxy.corp.example:8080
Origin:       10.60.2.30:443
Client:       Authorized Windows lab host
~~~

~~~powershell
# Client-side DNS; proxy may use a different resolver.
Resolve-DnsName -Name api.example.test -Type A
Resolve-DnsName -Name api.example.test -Type AAAA
Resolve-DnsName -Name proxy.corp.example -Type A
Resolve-DnsName -Name proxy.corp.example -Type AAAA

# Local IP/interface/route summary.
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4 |
    Select-Object DestinationPrefix,NextHop,InterfaceAlias,RouteMetric

# Direct TCP to origin (does not send HTTP CONNECT).
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed

# TCP to proxy listener (does not test auth/policy/origin).
Test-NetConnection -ComputerName proxy.corp.example -Port 8080 -InformationLevel Detailed
~~~

| Direct origin TCP | Proxy TCP | Valid line of inference |
| --- | --- | --- |
| FAIL | PASS | Direct route/firewall may be blocked; proxy reachable, CONNECT/auth untested |
| PASS | FAIL | Direct reachable; proxy host/port broken or wrong path |
| PASS | PASS | Both TCP targets reachable; does not prove TLS/HTTP works |
| FAIL | FAIL | Check DNS/route/VPN/IP family/firewall, exact endpoint, and time window |

**Origin DNS failing on the client** does not rule out HTTPS via an HTTP proxy: the client may only need to resolve the **proxy hostname**, leaving origin resolution to the proxy. Conversely, broken proxy DNS can yield 502 even when the client resolves origin cleanly.

## 12. curl.exe vs. PowerShell Alias: Comparing at the Right Layer

In **Windows PowerShell 5.1**, `curl` may be an alias for `Invoke-WebRequest`. Call `curl.exe` to run the real cURL binary:

~~~powershell
Get-Command curl -All
Get-Command curl.exe
curl.exe -V
~~~

Run the following only against **authorized endpoints** and **never pass credentials on the CLI**:

~~~powershell
# Default proxy behavior of curl.exe itself: env/CLI/config vary by build.
curl.exe -v --connect-timeout 5 --max-time 20 -o NUL https://api.example.test/v1/health

# Direct control via curl mechanism; does not bypass transparent proxies/VPN.
curl.exe --noproxy "*" -v --connect-timeout 5 --max-time 20 -o NUL https://api.example.test/v1/health

# Force authorized test HTTP proxy; never put username/password in the command.
curl.exe --proxy "http://proxy.corp.example:8080" --noproxy "no-bypass.invalid" -v --connect-timeout 5 --max-time 20 -o NUL https://api.example.test/v1/health
~~~

Inspect verbose output for: which proxy env var took effect, which `Trying`/`Connected to` address was used, whether `CONNECT` ran, status codes, and TLS verification results. `--proxy` interaction with `NO_PROXY` and other flags can vary by cURL build; **actual logs** decide. In the explicit proxy example above, `--noproxy "no-bypass.invalid"` intentionally sets a dummy hostname **not matching** `api.example.test` to suppress inherited `NO_PROXY` bypasses during the proxy test. Do not use this dummy bypass pattern in production configs. `--noproxy "*"` is cURL's own bypass flag to test direct only when egress security policy permits—never as a service workaround.

### 12.1. Measuring timing milestones and remote IP

~~~powershell
curl.exe -sS -o NUL --connect-timeout 5 --max-time 20 -w "remote=%{remote_ip} local=%{local_ip} tcp=%{time_connect}s tls=%{time_appconnect}s first=%{time_starttransfer}s total=%{time_total}s http=%{http_code} connect=%{http_connect}" https://api.example.test/v1/health
~~~

`remote_ip` may be the **proxy** IP rather than the origin. `http_connect` is the `CONNECT` status when used/supported; `0` may simply mean no `CONNECT` occurred. `time_*` values are **cumulative** timestamps from transfer start, not independent durations to sum. Proxies, DNS caches, connection reuse, redirects, or HTTP/2 can alter phase semantics.

**Never run** `curl.exe -k`, `--insecure`, or proxy-cert-skip flags just to get a PASS: that hides TLS defects and weakens security. Use a business-appropriate read-only GET; `curl -I` sends HEAD, which can elicit different responses than GET.

## 13. HTTP CONNECT and Locating Error Origins

~~~text
Client → proxy.corp.example:8080:
  CONNECT api.example.test:443 HTTP/1.1
  Host: api.example.test:443

Proxy → client:
  HTTP/1.1 200 Connection Established

Next inside the tunnel:
  TLS handshake with origin hostname/SNI
  HTTPS request → HTTP response
~~~

This depicts a standard **HTTP proxy using `CONNECT`**. Some environments use HTTP/2 CONNECT, HTTPS proxies, or TLS inspection; document the real protocol rather than forcing this template onto every proxy.

| Signal | What to inspect | Do NOT jump to concluding |
| --- | --- | --- |
| TCP timeout to `proxy:8080` | Proxy DNS/IP, route, VPN, firewall, listener | Origin API TCP/443 is down |
| **407 Proxy Authentication Required** | Proxy auth challenge, service identity, Kerberos/NTLM/Negotiate | Origin returned HTTP 401 |
| **403** | Proxy policy/URL category or origin policy—find who generated it | Client firewall definitely dropped it |
| **502/504** | Proxy/upstream DNS, TCP route, TLS, backend timeout | Client→proxy path is broken |
| **CONNECT 200**, then TLS verify FAIL | Cert issuer/SAN/chain, TLS inspection, trust store, clock | Proxy TCP is unreachable |
| **CONNECT 200**, TLS PASS, origin HTTP 401/503 | Origin auth/backend or reverse proxy/app | Proxy authentication 407 |
| HTTP 200 with wrong body | Cache/CDN/proxy/backend/business logic | Every network layer is healthy |

**`CONNECT 200` is not API `HTTP 200`.** Status codes like `403`/`502` can originate from a corporate proxy, CDN, reverse proxy, or origin; pinpoint them with response headers, proxy transaction IDs, request/trace IDs, and upstream logs.

## 14. Proxy Authentication: When Browser Passes Yet Service Gets 407

An enterprise proxy may require **Kerberos, NTLM, Negotiate, Basic**, or other auth schemes. A browser under domain user A can use integrated credentials per internal policy; a service running as `LocalSystem`, a virtual account, or domain service account B has a different identity, lacks permissions, or lacks challenge–response support.

~~~mermaid
sequenceDiagram
    participant U as Browser user A
    participant S as Windows Service account B
    participant P as Corporate proxy
    participant O as Origin HTTPS
    U->>P: CONNECT + valid auth
    P-->>U: 200 Connection Established
    U->>O: TLS and HTTPS via tunnel
    O-->>U: HTTP 200
    S->>P: CONNECT lacking valid proxy auth
    P-->>S: 407 Proxy Authentication Required
    Note over S,P: Origin may never have been tried
~~~

### 14.1. Checklist for 407

1. Confirm **which proxy returned 407**, for which request, and at what timestamp; do not conflate with origin HTTP 401.
2. Read **service `StartName`**, PID, real user/identity, network zone, and auth scheme required by the proxy.
3. Check **proxy access logs**: challenge scheme, final HTTP CONNECT status, policy rule, username/service identity (redact private data in reports).
4. Check whether the app's HTTP client supports **default credentials**, explicit proxy credentials, or the required scheme; do not assume WinHTTP always forwards user credentials.
5. For **Kerberos**, verify SPN, realm/domain access, clock skew, and policy via authorized workflows; never alter SPNs/delegation blindly from one 407.
6. An initial 407 may be a **normal challenge inside a successful auth handshake**. Separate an **intermediate challenge** from a **final failing 407**.
7. Only after pinpointing identity/policy mismatch, propose a **least-privilege** change rather than disabling proxy authentication.

**Never embed passwords** in `--proxy-user user:password` or `http://user:pass@proxy` URLs on command lines, logs, or public docs. Command lines are often captured in process lists, shell histories, and telemetry. Use organization-supported secret management and integrated authentication.

## 15. TLS Inspection: How Proxies Alter Certificate Chains

In a DIRECT HTTPS connection, the client validates the certificate against the **origin hostname**, chain, validity window, and trust roots. When an enterprise deploys **TLS inspection**, the proxy may terminate TLS and issue a certificate for that hostname signed by a **corporate CA** that clients must trust by policy.

### 15.1. Browser passes yet service TLS fails

| Component | Browser / user A | Service / account B |
| --- | --- | --- |
| Selected proxy | `proxy-a` with TLS inspection | `proxy-a` or `proxy-b` with different policy |
| Root certificates | Corporate CA in `CurrentUser\Root` or machine store | B's `CurrentUser` store may differ |
| HTTP library trust | Windows/browser trust per policy | Machine store, or custom .NET/Java/Python truststore |
| SNI/hostname | Browser sends standard hostname | App may send IP literal or wrong SNI |
| TLS settings | Browser ALPN, TLS version, policies | Different runtime/SDK version, mTLS/client cert |
| Authentication | User A integrated proxy auth | Service account B differs |

If CONNECT succeeds yet TLS reports untrusted issuer or SAN mismatch, **do not edit firewalls or MTU first**. Capture **issuer, subject/SAN, thumbprint, chain, hostname, timestamp, and exact trust store**. Trust stores and chains can differ because an enterprise CA was not installed for the service account or the library uses its own CA bundle.

### 15.2. Read-only trust store and clock checks

~~~powershell
Get-ChildItem Cert:\CurrentUser\Root |
    Select-Object Subject,Issuer,Thumbprint,NotAfter

Get-ChildItem Cert:\LocalMachine\Root |
    Select-Object Subject,Issuer,Thumbprint,NotAfter

# Do not alter clock; record timestamp and sync status only.
(Get-Date).ToUniversalTime().ToString('o')
w32tm /query /status
~~~

**Note:** `Cert:\CurrentUser\Root` belongs to **the account currently running PowerShell**, not service B. Java and some SDKs maintain **custom truststores/bundles**, so checking Windows certificate stores alone is not exhaustive. A cert signed by an “internal CA” should only be trusted once its CA/SHA-256 thumbprint is verified by security—never import arbitrary certificates to silence errors.

## 16. PowerShell 5.1, PowerShell 7, and .NET Handle Proxies Differently

| App / runtime | What to know | Comparison limits |
| --- | --- | --- |
| **Windows PowerShell 5.1** | Runs on .NET Framework, older web cmdlets | `curl` may alias `Invoke-WebRequest` |
| **PowerShell 7+** | Runs on modern .NET, different web cmdlets/`HttpClient` | Env/system proxy defaults can differ from PS 5.1 |
| **`Invoke-WebRequest`** | Supports `-Proxy` and auth flags depending on version | Passing explicit proxy in one command does not prove apps do |
| **`HttpClient`/.NET** | Handler, `Proxy`, `UseProxy`, `DefaultProxy`, environment | Apps can override per handler or per request |
| **`curl.exe`** | Real cURL binary; build and TLS backend vary by host | Does not read WinHTTP/WinINet identically to Edge |

~~~powershell
$PSVersionTable | Select-Object PSVersion,PSEdition,OS
Get-Command Invoke-WebRequest
Get-Command curl -All
curl.exe -V

# Explicit proxy control test, with authorization to hit test endpoint.
Invoke-WebRequest -Uri 'https://api.example.test/v1/health' -Proxy 'http://proxy.corp.example:8080' -TimeoutSec 20
~~~

If the proxy requires authentication, `Invoke-WebRequest` may return 407 unless credentials are supplied properly. For the same URL, PowerShell and cURL can differ in HTTP version, default headers, redirects, auth, TLS backend, and certificate store. **Never use `-SkipCertificateCheck`** or insecure flags to fake a TLS PASS.

### 16.1. Same URL does not mean identical request

An app may send a POST with a JSON body and bearer token, whereas `curl.exe` sends an unauthenticated GET. HTTP 200 from `/health` does not prove `POST /v1/payments` works. When comparing, record **URL, method, shareable headers, auth scope, body size, caching behavior, TLS SNI, and request ID**, keeping tokens/passwords out of PCAPs and tickets.

## 17. Edge, Chrome, Firefox, WebView2, and Desktop Applications

- **Microsoft Edge and Google Chrome** typically integrate Windows user proxy settings while supporting **enterprise policies, command-line flags, extensions, and custom network behavior**. Effective browser policies can be viewed at `edge://policy` or `chrome://policy` (read-only view pages, not configuration edits).
- **Firefox** maintains its own choices: no proxy, manual proxy, auto-detect, PAC URL, or use system proxy; profiles/policies may differ from Edge.
- **WebView2** inherits Chromium components yet runs embedded inside a **host application** with its own context/policy/flags.
- **Electron**, Java, Python, and WinHTTP/WinINet desktop apps use diverse libraries and proxy options; do not assume all read current Windows Settings.

### 17.1. Two-process comparison matrix

| Attribute | Passing browser | Failing application |
| --- | --- | --- |
| User/process | Interactive A, specific PID | Service B, PID/helper |
| Proxy config | User PAC + Edge policy | WinHTTP/app config/env |
| Selected proxy | `proxy-a` or `DIRECT` | `proxy-b` or `DIRECT` |
| Origin DNS | Local resolver or proxy resolver | May differ |
| TCP peer | `proxy:port` or `origin:443` | `proxy:port` or `origin:443` |
| Proxy auth | Domain user A | Service credentials B |
| TLS trust | User + machine/browser stores | User B/machine/custom truststore |
| App outcome | CONNECT 200, TLS PASS, HTTP 200 | 407, 502, or TLS error |

**A screenshot showing Settings “Proxy On” is insufficient** to prove an app uses that proxy. Gather evidence from app logs, proxy transaction IDs, PID sockets, and real requests.

## 18. DNS, IPv4/IPv6, VPN, and Windows Firewall Still Matter

A symptom labeled “proxy broken” can actually be:

- Client cannot resolve the **proxy hostname**; PAC is valid yet proxy TCP is never attempted.
- IPv4 proxy address works while IPv6 proxy address fails; browser falls back yet service tries IPv6 only.
- VPN split tunneling alters the route to the proxy; the service's interface/route/context differs from expectation.
- Client TCP to proxy port (8080/3128/443) is blocked by a firewall; origin TCP/443 might be reachable yet prohibited direct by policy.
- Proxy TCP/auth succeed, yet proxy DNS/route to **origin** fails.
- Proxy or corporate security agent performs **TLS inspection**, causing trust/hostname failures.
- Windows Firewall outbound rule scoped by process/service SID or security software blocks one specific app.
- Proxy PAC returns `DIRECT` for an internal hostname while the client lacks a VPN route to that subnet.

### 18.1. Read-only commands for routing and firewalls

~~~powershell
# Local interfaces, DNS servers, and route tables; no changes.
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6
Get-DnsClientServerAddress
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6

# Firewall profile summary and sample rules.
Get-NetFirewallProfile
Get-NetFirewallRule -PolicyStore ActiveStore |
    Select-Object -First 30 DisplayName,Direction,Action,Enabled,Profile
~~~

`Get-NetFirewallRule` returns rule metadata; to verify **ports, application path, service SID, and remote IPs**, inspect the filters attached to the rule. An outbound allow in Windows Firewall **does not guarantee** cloud security groups, VPN gateways, or proxy policies also permit the flow.

### 18.2. Test-NetConnection tells you nothing about HTTP CONNECT

`Test-NetConnection proxy:8080` PASS confirms TCP reachability to the **proxy listener** under test conditions; it checks neither proxy auth, policy, nor upstream connectivity. `Test-NetConnection origin:443` FAIL in an environment enforcing proxy egress can be **expected by design**, not the cause of a failing proxied request.

## 19. Packet Captures, Proxy Logs, and Transaction History

Collect **read-only logs and connection states** first. When PCAP/ETW/`pktmon`/`netsh trace` is needed, ensure proper scope, duration, and authorization: enabling tracing increases I/O and writes files containing metadata, payloads, cookies, or internal info; starting a capture is an **operationally impactful action**.

### 19.1. Five complementary evidence sources

1. **Application logs:** URL/host, chosen proxy, connect exception, TLS exception, final status, request ID.
2. **Proxy access logs:** client/source, account, CONNECT authority, auth scheme, rule/policy, upstream IP/status, latency.
3. **Process/sockets:** PID and established TCP peer; whether connecting to `proxy:port` or `origin:443`.
4. **Windows Event/ETW/WinHTTP diagnostics:** collect per procedure only when existing logs lack detail and matching the OS build.
5. **Two-point capture:** client→proxy and proxy→origin when locating drops/delays, with UTC/offsets and clear packet filters.

### 19.2. Boundary-by-boundary evidence matrix

| Client→proxy TCP | CONNECT/status | Proxy→origin | Diagnostic direction |
| --- | --- | --- | --- |
| No SYN / timeout | None | None | Client proxy DNS/route/firewall/VPN |
| TCP PASS | Final 407 | Likely not tried | Identity, proxy auth scheme/challenge |
| TCP PASS | Proxy-generated 403 | Likely not tried | Proxy ACL/category/URL policy |
| TCP PASS | 502/504 | Proxy cannot reach origin or upstream fails | Proxy-side upstream DNS/route/firewall/TLS |
| TCP PASS | CONNECT 200, TLS FAIL | TCP tunnel exists | Trust, TLS interception, SNI, clock |
| TCP PASS | CONNECT 200, TLS PASS, origin 503 | Path to API mostly healthy | Backend/application/reverse proxy |
| App chooses DIRECT | No CONNECT | Client→origin:443 | Bypass/PAC/app config and direct route |

Proxies can use **connection pooling**, retries, caching, or multiple upstreams, so never match packets by timestamp alone. Record **transaction/request ID, exact URL, source/remote IPs, and UTC**, adjusting for clock offset between the Windows host and proxy. A 407 in logs from a different session/account is not evidence for the request under investigation.

### 19.3. Check the clock instead of guessing skew

~~~powershell
(Get-Date).ToUniversalTime().ToString('o')
w32tm /query /status
~~~

RTT measured on the **same client** does not require comparing two clocks; however, one-way delay or correlating proxy/app logs across two hosts requires knowing time source, offset, timezone, and ingestion lag. Never claim a gateway blocked a request after the client received a response purely due to skewed server logs.

## 20. Decision Flowchart for Windows Proxy Troubleshooting

~~~mermaid
flowchart TD
    A["Windows app fails HTTPS call"] --> B["Confirm URL/method, PID, service account, UTC time"]
    B --> C["Read user WinINet/PAC, WinHTTP, app/env, and policy"]
    C --> D{"Does app actually use DIRECT or PROXY?"}
    D -->|"DIRECT"| E["Origin DNS, route, TCP origin:443"]
    D -->|"PROXY"| F["PAC/bypass decision, proxy DNS and TCP proxy:port"]
    D -->|"Unclear"| G["PID sockets + application/proxy access logs"]
    G --> D
    F --> H{"CONNECT/proxy status?"}
    H -->|"407"| I["Proxy auth/identity/challenge"]
    H -->|"403"| J["Proxy policy or status origin"]
    H -->|"502/504"| K["Proxy upstream DNS/route/TCP/TLS"]
    H -->|"200"| L["TLS trust/SNI/inspection then HTTP app"]
    E --> M["Correlate logs, packets, backend, competing causes"]
    I --> M
    J --> M
    K --> M
    L --> M
    M --> N["Narrow approved change + rollback"]
    N --> O["Test real app, user/service, and negative security tests"]
~~~

### 20.1. 12-Step Checklist

1. **Lock down symptoms:** which user/browser/CLI/service fails, URL, method, HTTP status/exception, UTC window, and request ID.
2. **Lock down identity:** account, PID/helper process, OS build, PowerShell/runtime/library version, active interfaces/VPN.
3. **Read proxy sources:** user Settings/registry (manual/PAC/WPAD/bypass), WinHTTP default, Process/User/Machine env, app config, GPO/MDM/enterprise policy.
4. **Determine effective proxy for the URL:** DIRECT vs. which proxy host, fallback/bypass behavior, real proxy policy, and source logs.
5. **Separate DNS:** proxy DNS vs. origin DNS, who resolves origin, A/AAAA, and actual remote IP.
6. **Test TCP on both paths separately:** `proxy:port` and `origin:443`; do not turn direct TCP failure into proof of proxy failure.
7. **Compare cURL conditionally:** default behavior, direct (if permitted), explicit proxy, recording verbose/exit/final status.
8. **Read HTTP layers:** 407 proxy auth, 403 policy, 502/504 proxy upstream, CONNECT 200, origin HTTP status.
9. **Verify TLS:** SNI, issuer, SAN, chain, `CurrentUser`/`LocalMachine`/custom truststore, TLS inspection, clock.
10. **Correlate logs and packets:** PID, user account, proxy transaction ID, request ID, source/remote IPs, time window, routes.
11. **Change only the evidenced component:** app proxy, PAC, bypass, auth, truststore, or route under change control/rollback.
12. **Acceptance check:** real browser and app/service, real URL, TLS verify enabled, business HTTP PASS, and **negative tests** proving no unauthorized egress was opened.

## 21. Six Practical Diagnostic Scenarios

### A. Edge works, default-DIRECT WinHTTP service fails

**Symptom:** Browser via user PAC calls a public API successfully; a WinHTTP service connects directly and times out.

**Evidence:** Browser PAC picks `proxy-a:8080`; WinHTTP classic default is DIRECT; service logs/peer socket confirm it **actually chose DIRECT**, and the egress firewall drops TCP `origin:443`. No evidence shows the WinHTTP app uses its own PAC/explicit proxy.

**Provisional conclusion:** **Different proxy paths** between browser and service. **Appropriate action:** configure the service with the approved proxy/auth via app/WinHTTP mechanisms and check peer services; do not blindly run `import proxy source=ie`.

### B. Same proxy yet service receives final 407

**Symptom:** User A's browser via `proxy-a` gets HTTP 200, while service account B gets 407.

**Evidence:** Proxy access logs associate account B with rejected `CONNECT` due to auth scheme/permissions; browser A succeeds via integrated auth. TCP to `proxy:8080` still passes.

**Conclusion:** **Proxy authentication/authorization**, not origin TCP routing. **Action:** work with IAM/proxy teams to verify service identity, challenge mechanism, and permission scope; never embed proxy passwords in commands.

### C. Internal API goes direct in browser yet proxied in Python service

**Symptom:** Browser calls `api.internal.example` cleanly; Python app gets proxy 504.

**Evidence:** Browser PAC returns `DIRECT`; Python HTTP client picks up `HTTPS_PROXY` and `NO_PROXY` does not match; proxy lacks a route to `10.60.2.0/24`.

**Conclusion:** **Inconsistent bypass** between PAC and app env. **Action:** if policy permits, update the bypass or internal proxy routing within exact scope; do not allow direct egress to out-of-scope public URLs.

### D. CONNECT 200 yet service TLS verification fails

**Symptom:** Proxy TCP and CONNECT pass; app reports untrusted certificate chain.

**Evidence:** Enterprise TLS inspection issues origin certificates signed by a corporate CA; user browser trusts the CA, while the service account or custom Java truststore lacks the valid chain.

**Conclusion:** **TLS trust/inspection context**, not a TCP firewall. **Action:** verify issuer/thumbprint and security policy, then update the right account's truststore after approval; never use insecure flags.

### E. Enabling VPN switches PAC/WPAD proxy

**Symptom:** Laptop with same user/URL works on corporate LAN yet fails on home-office VPN.

**Evidence:** PAC URL/version/`myIpAddress`/DNS and VPN source/interface change, selecting `proxy-b` or `DIRECT` instead of `proxy-a`; service uses a different auto-config engine than the browser.

**Provisional conclusion:** **Context-dependent proxy auto-selection**. **Action:** compare source IP, DNS, PAC decision, routes, proxy policy, and logs across both states before changing VPN/gateways.

### F. PowerShell explicit proxy passes, Java service still fails direct

**Symptom:** `Invoke-WebRequest -Proxy ...` succeeds; Java service dials direct and is blocked by the egress firewall.

**Evidence:** The Java client/library does not use PowerShell's proxy; startup JVM properties/SDK config are missing or overridden; Java's socket targets `origin:443`.

**Conclusion:** Diagnostic probe and application use **different proxy configuration paths**. **Action:** configure the Java HTTP client per policy, test under the service account, and verify via proxy logs/remote IP; do not edit WinHTTP if Java ignores WinHTTP.

## 22. Simulated Lab: Correlating Configuration Sources

~~~text
Windows user:       CORP\alice
Service account:    CORP\svc-api
URL:                https://api.example.test/v1/health

User settings:
  ProxyEnable=0
  AutoConfigURL=https://pac.corp.example/proxy.pac
  PAC chooses: PROXY proxy-a.corp.example:8080

WinHTTP default:
  Direct access (no proxy server)

Service ExampleSvc:
  App config: http://proxy-b.corp.example:8080
  Proxy authentication: not properly configured

PowerShell console user:
  HTTPS_PROXY=http://proxy-a.corp.example:8080
  NO_PROXY=.internal.example

Network:
  TCP to proxy-a:8080 = PASS
  TCP to proxy-b:8080 = PASS
  Direct TCP to origin:443 = BLOCK per egress policy

Results:
  Edge:        CONNECT proxy-a -> 200, TLS verified, HTTP 200
  curl.exe:    CONNECT proxy-a -> 200, TLS verified, HTTP 200
  ExampleSvc:  CONNECT proxy-b -> final 407
  Test-NetConnection origin:443 = FAIL
  Test-NetConnection proxy-b:8080 = PASS
~~~

### Self-Check Questions with Answers

**Q1.** Does `ProxyEnable=0` prove Edge uses no proxy?

*Answer:* No. Manual proxy may be disabled while PAC still selects `proxy-a`.

**Q2.** WinHTTP shows DIRECT while the service uses `proxy-b`—is there a contradiction?

*Answer:* No. The service has an **app-specific proxy override**; default is only one input.

**Q3.** Does `Test-NetConnection origin:443` FAIL prove the origin is down?

*Answer:* No. Network policy restricts egress through the proxy; direct TCP is blocked by design.

**Q4.** Does `Test-NetConnection proxy-b:8080` PASS prove the HTTP service works?

*Answer:* No. TCP to the proxy works, yet `CONNECT` failed with **407 auth**.

**Q5.** How does 407 differ from 401?

*Answer:* 407 requests **proxy** authentication; 401 typically indicates HTTP origin/application authentication. Verify which hop emitted the status.

**Q6.** Should you run `netsh winhttp import proxy source=ie` to fix it?

*Answer:* Not by default. That mutates configuration without guaranteeing PAC/credentials/app overrides; moreover, the service explicitly uses `proxy-b`.

**Q7.** What does `curl.exe --noproxy "*"` failing while default curl passes suggest?

*Answer:* Direct egress is restricted while the proxy path works. Never edit Windows routes/firewalls when that reflects intentional policy.

**Q8.** If `proxy-b` returned 502 instead of 407, what would you investigate?

*Answer:* Proxy origin DNS, upstream routes/firewalls, TCP/TLS connect, origin availability, and logs from the hop generating 502.

**Q9.** Why might `HTTPS_PROXY` in user A's PowerShell not apply to `ExampleSvc`?

*Answer:* Different process, service account, startup environment, and the service's own explicit proxy config.

**Q10.** If the browser passes yet the service fails TLS after `CONNECT 200`, what should you check?

*Answer:* Trust stores of the right account, issuer/SAN/chain, enterprise inspection/CA, system clock, and custom truststores. Never use `-k`.

**Q11.** Does `NO_PROXY=.internal.example` bypass `api.example.test`?

*Answer:* Not under normal domain matching: the suffixes differ; exact matching semantics still depend on the app's library.

**Q12.** Browser uses connection pooling so Refresh emits no new TCP SYN—does that mean no request occurred?

*Answer:* No. Persistent HTTP/2/TCP connections can be reused; inspect HTTP/proxy logs and request IDs.

**Q13.** Why record the remote IP when the API and proxy support IPv4/IPv6?

*Answer:* To confirm whether you are connecting to the **proxy or origin**, which IP family, and which route. Proxies can also pick a different origin IP than the client's resolver.

**Q14.** Should you put a proxy password in `curl --proxy-user` on the command line?

*Answer:* No. It risks exposure in process lists, shell histories, and logs; use organization-managed secrets or integrated auth.

**Q15.** After fixing a bypass so the app passes, which negative tests matter?

*Answer:* Public URLs must still traverse the proxy per policy, unauthorized service accounts must remain denied, TLS verification must stay enabled, and no out-of-scope egress may open.

**Q16.** When PAC returns `DIRECT` yet the app gets 407, what is the priority question?

*Answer:* **Is the app actually using that PAC?** It may be reading env vars, an app override, a different PAC, or its own proxy.

## 23. Symptom Matrix: Do Not Skip Competing Hypotheses

| Browser | Service/CLI | Additional evidence | Priority direction |
| --- | --- | --- | --- |
| PASS | Fails TCP to proxy | Proxy hostname/IP/port, VPN, routes, egress ACL | Proxy reachability, app picked wrong proxy |
| PASS | Final 407 | Same proxy yet different identity/auth | Proxy auth / service account |
| PASS | 403 | Different proxy policy by user/URL/group | Proxy ACL/category, status origin |
| PASS | 502/504 | Proxy-to-origin connect/resolve failure | Proxy upstream DNS/route/firewall/TLS |
| PASS | TLS verification FAIL | Different CA/trust across user/machine/custom bundle | Trust/inspection/SNI/clock |
| PASS | Direct TCP timeout | Browser via proxy; service DIRECT | WinINet/WinHTTP/app config mismatch |
| FAIL | PASS | Different Firefox/manual/browser policy PAC | Browser context/enterprise policy |
| Both FAIL | Proxy port timeout | Same proxy/IP/time window | Proxy/network incident; check source |
| Both FAIL | HTTP 503 after CONNECT 200 | Origin/backend timeout or service error | Proxy/upstream/backend application |
| Fails only on VPN | PAC selects different proxy, DNS/route changes | WPAD/PAC/VPN split route, IPv4/v6 |

“Browser PASS” is meaningful only for **the same URL, method, hostname/SNI, account, and time**. A browser returning a cached HTTP 200 does not prove a service POST to the origin works.

## 24. Safe Changes: Right Place, Right Scope, With Rollback

| Verified evidence | Change to consider after approval | Mandatory acceptance checks |
| --- | --- | --- |
| Service needs proxy egress yet picks DIRECT | Align app/WinHTTP proxy config to design | Process socket targets right proxy; HTTP succeeds |
| PAC picks wrong proxy when VPN is on | Update trusted PAC/policy/DNS/WPAD source | Same URL picks right proxy on LAN and VPN without unsafe bypass |
| 407 due to service lacking permission | Least-privilege proxy account/auth config | Final CONNECT 200; out-of-scope accounts remain denied |
| Bypass missing internal hostname | Pattern matching exact app semantics | Internal URLs follow policy; public URLs do not bypass |
| Enterprise CA missing from right app truststore | Approved CA chain/trust update per security | TLS verified without insecure flags; hostname valid |
| Proxy resolves origin wrongly | Fix DNS/route **at the proxy** | CONNECT/TLS/HTTP pass; client DNS left untouched |
| WinHTTP default wrong and app actually uses default | Scoped WinHTTP change with rollback | Dependent Windows Services remain unaffected |

**Do not** reset WinHTTP machine-wide, edit registries en masse, disable proxies, turn off firewalls/VPN, or skip TLS verification to fix “Internet broken” without proof. Such edits can open unintended egress, leak credentials, and break unrelated apps.

### 24.1. Positive and negative tests

- **Positive:** exact app, account, URL, method, and SNI take the intended path; CONNECT/auth/TLS/HTTP succeed; logs and trace IDs align; latency meets SLO.
- **Negative:** disallowed domains/ports remain blocked; unauthorized service accounts do not get proxy auth; direct egress stays closed where restricted; TLS validation remains active.
- **Regression:** interactive user browsers, Windows Services, and scheduled tasks continue working; LAN/VPN, IPv4/IPv6, and PAC fallback tested if required by design.
- **Operational:** compare HTTP 407/403/502/504, error rates, TCP connect, TLS handshake times, and app responses against baseline; monitor post-change.

## 25. Reusable Investigation Report Template

~~~text
Incident ID / owner / UTC window / clock offset:
Host/Windows OS build/PowerShell runtime/VPN/IPv4-v6:
App/PID/helper process/version, Windows Service StartName:
URL/method/SNI and DNS A/AAAA/actual remote IP:
Symptoms: DNS, TCP, CONNECT 407, TLS, HTTP status:
User proxy: ProxyEnable/ProxyServer/ProxyOverride/AutoConfigURL/AutoDetect:
Settings and effective GPO/MDM/browser policy:
WinHTTP show proxy and context/OS version:
App proxy config/Process-User-Machine env (secrets redacted):
PAC/WPAD URL/version/decision for exact URL if verified:
Bypass/NO_PROXY patterns and runtime semantics:
Proxy hostname/IP/port, auth scheme, and policy rule ID:
Direct TCP origin:443 and proxy TCP:port results:
Process socket PID -> proxy/origin; NAT/VPN route:
CONNECT status (challenge and final), proxy upstream IP/status:
TLS issuer/SAN/chain/user-vs-service truststore/clock:
HTTP origin status, request ID, cache, response size/upstream logs:
Proxy logs and client logs aligned by timezone/time offset:
Packet/capture points if any, capture loss/filter limits:
Supported/disproven hypotheses, evidence sources, confidence:
Proposed change scope/security impact/approval/rollback:
Positive and negative tests, regressions, owner, and follow-up:
~~~

### 25.1. Example of an evidence-bounded conclusion

> **Symptom:** Edge under user A calls the API and receives HTTP 200. Windows Service `ExampleSvc` under domain account B receives a final 407. `Test-NetConnection` to `origin:443` fails while `proxy-b:8080` succeeds.
>
> **Evidence:** User PAC selects `proxy-a`, whereas the service's app config specifies `proxy-b`; `proxy-b` access logs record account B, the CONNECT URI, and timestamp, denying it per proxy auth policy. `netsh winhttp show proxy` displays DIRECT, yet the service overrides it, so WinHTTP cannot be used to claim the service runs direct. The proxy logged no upstream transaction to the origin for the 407 request.
>
> **Conclusion:** Evidence strongly points to **service proxy authentication/configuration**. Direct TCP failure aligns with policy enforcing proxy egress; there is no evidence the origin or TCP/443 firewall itself is broken.
>
> **Action:** Coordinate with app/IAM/proxy teams to verify auth scheme and service permissions and apply a scoped fix without resetting WinHTTP or disabling TLS verification. Retest final CONNECT 200, verified TLS, business HTTP PASS, and negative tests for unauthorized accounts.

## 26. Key Takeaway

**There is no single “Windows proxy” that every program is forced to use.** WinINet/user settings, WinHTTP defaults, and application/process settings (environment, PAC, policies, code, service identity) are **independent configuration sources that can overlap**. A request can go DIRECT, tunnel via HTTP proxy `CONNECT`, undergo TLS inspection, or hit a transparent network proxy unseen by the app. Success in Edge, `Test-NetConnection`, or `curl.exe` proves only **the path taken by that specific probe**.

Remember the sequence: **lock down URL/process/account/UTC → read user settings + WinHTTP + app/env/policy → identify PAC/bypass and actual selected proxy → separate origin DNS/TCP from proxy DNS/TCP → interpret CONNECT/auth 407, policy 403, upstream 502/504 → verify TLS/HTTP and request IDs → correlate logs/sockets per exact process → apply evidence-based, narrow changes with rollback and negative tests**. That is how to diagnose Windows proxies without accidentally opening egress, breaking peer apps, or masking security incidents.
