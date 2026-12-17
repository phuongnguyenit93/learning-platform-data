# Inspecting Explicit Proxies, Proxy Environment Variables, and Proxy Bypass Configuration

## Learning Objectives

After this lesson, you can:

- Distinguish **explicit forward proxies**, **direct** connections, transparent/intercepting proxies, and reverse proxies; determine which TCP/TLS hop an application actually opens.
- Inspect `http_proxy`, `https_proxy`, `all_proxy`, `no_proxy` environment variables and their uppercase counterparts, recognizing precedence differences across tools and runtimes.
- Explain why **an HTTPS URL can still connect to a proxy over HTTP** via a `CONNECT` request; separate TLS to the proxy (if any) from TLS to the destination server.
- Inspect **proxy bypass (`bypass`/`no_proxy`)** configuration by hostname, domain, IP, CIDR, or port when supported by the client, avoiding assuming one rule works identically across all applications.
- Use `curl`, PowerShell, Windows configuration checks, route/socket inspection, proxy access logs, and controlled comparisons to determine **whether a proxy is actually used**.
- Distinguish DNS, TCP, TLS, proxy authentication (`407`), proxy policy (`403`), upstream (`502/503/504`), and bypass configuration issues.
- Collect an evidenced report, weigh security impacts of bypassing, and apply only approved configuration changes rather than tweaking proxies by guesswork.

This lesson belongs to the **Proxies and Load Balancing** chapter of the **NETWORK_TROUBLESHOOTING** module. The module focuses on defining symptoms and impact scope, then inspecting DNS, IP, routing, TCP, TLS, and HTTP via measurements, packet captures, and logs. In proxied environments, many conclusions like "destination DNS is broken" or "server port 443 is closed" happen because the investigator **tested a different path than the application**.

## 1. Understanding Explicit Proxies Before Measuring

### 1.1. Four Paths Commonly Conflated

```text
A. Direct connection
Client ---------------- TCP/TLS ----------------> api.example.test:443

B. Explicit forward proxy
Client ---- TCP to proxy:3128 ----> Forward Proxy
                                        |
                                        +---- TCP/TLS ---> api.example.test:443

C. Automatic proxy via PAC/WPAD or browser config
Browser ---- chooses PROXY or DIRECT by URL/rules ----> Corresponding path

D. Service-side reverse proxy / load balancer
Client ---- TCP/TLS ----> api.example.test (VIP/CDN/Ingress) ---> Backend
```

An **explicit proxy** is a proxy whose address the client or library **knows and is explicitly configured to use**, e.g., `http://proxy.corp.example.test:3128`. In the common case, the client opens TCP to the **proxy**, and the proxy connects to the origin. The client **does not directly open TCP to the origin** in that flow.

A **transparent/intercepting proxy** can intercept/redirect network traffic without the client configuring an explicit proxy; verification methods differ and may require firewall/router logs. Do not assume "no proxy env vars" means no intermediary device exists.

A **reverse proxy** sits on the service side and receives traffic at a VIP/hostname the client treats as the endpoint; it is not automatically a *forward proxy* configured by the client. A request can traverse **both a forward proxy and a reverse proxy**.

**PAC (Proxy Auto-Configuration)** returns a `PROXY`, `DIRECT`, or alternative decision based on URL/host and environment. PAC/WPAD may supply the browser's proxy, yet a CLI application **does not necessarily** read or execute PAC. Do not equate "system proxy" with "every application uses that proxy".

### 1.2. Explicit HTTP Proxies Handle HTTP and HTTPS Differently

When a client requests an HTTP URL through an HTTP proxy, the proxy may receive an **absolute-form** request:

```http
GET http://service.example.test/status HTTP/1.1
Host: service.example.test
```

For an HTTPS URL through an **HTTP forward proxy**, the client typically opens TCP to the proxy and sends HTTP `CONNECT` to establish a tunnel:

```text
Client                         HTTP Proxy                  HTTPS Origin
  |---- TCP to proxy:3128 ----->|                              |
  |---- CONNECT api.example.test:443 HTTP/1.1 ---------------->|
  |<--- HTTP/1.1 200 Connection Established -----------------|
  |         (tunnel ready)       |                              |
  |------ TLS ClientHello inside tunnel ---------------------->|
  |<----- Origin TLS handshake --------------------------------|
  |------ HTTPS HTTP request --------------------------------->|
  |<----- HTTP response ---------------------------------------|
```

Diagram simplified: `CONNECT` actually exchanges with the proxy, while TLS inside the tunnel is forwarded to the origin (or to a device actively terminating TLS if the enterprise runs inspection). The proxy's `HTTP/1.1 200 Connection Established` response **is not** an `HTTP 200` from the origin application.

An **HTTPS proxy** (`https://proxy...:port`) may also exist, meaning the client speaks **TLS to the proxy itself**, and may then use `CONNECT` to tunnel to the origin and perform **another TLS session** inside. HTTPS proxy support varies by tool/TLS backend. Therefore:

> Setting `https_proxy=http://proxy.example.test:3128` means "use the **HTTP proxy** for **HTTPS destination URLs**", not that the client encrypts the connection **to the proxy**.

Distinguish three things: **the destination URL scheme**, **the proxy URL scheme**, and **the protocol between proxy and origin**. They are not a single field.

## 2. Proxy Environment Variables: Names, Scope, and Limits

Common variable names:

| Variable | Typical Purpose | Lab Example Value |
| --- | --- | --- |
| `http_proxy` | Proxy for `http://...` destination URLs in tools that support it. | `http://192.0.2.10:3128` |
| `https_proxy` | Proxy for `https://...` destination URLs; the **proxy URL** may start with `http://`. | `http://192.0.2.10:3128` |
| `all_proxy` | Fallback proxy for schemes without specific configuration, if supported by client. | `socks5h://192.0.2.11:1080` |
| `no_proxy` | List of destinations exempt from proxy use per client rules. | `localhost,127.0.0.1,.internal.example.test` |
| `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY` | Uppercase variables accepted by some runtimes/tools. | Behavior must be checked **per runtime**. |

`192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` are **illustrative** ranges. `.test` is reserved for testing. Endpoints/addresses in this lesson do not imply a real public proxy exists.

### 2.1. Variable Names Do Not Mean the Same Thing in Every Tool

On Unix-like systems, variable names are case-sensitive: `http_proxy` differs from `HTTP_PROXY`. Tools apply different rules:

- **curl:** supports common proxy names; for HTTP targets, lowercase `http_proxy` is used, whereas uppercase `HTTP_PROXY` **is not accepted** for security reasons in CGI/HTTP header injection contexts. Other proxy environment variables may accept uppercase depending on scheme and version; when both cases exist, consult the rules of your installed version. **Do not** apply this exception to all HTTP clients.
- **Go** (`net/http`) supports `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` via `ProxyFromEnvironment` or equivalent transport settings, with special handling for CGI environments and some local addresses. Applications using a custom `Transport.Proxy` may behave differently.
- **Python Requests** usually reads environment proxy variables when `trust_env` is enabled and not overridden by app config; version, session settings, and `NO_PROXY` must be verified.
- **Java** typically uses its own settings such as `-Dhttp.proxyHost`, `-Dhttp.proxyPort`, `-Dhttps.proxyHost`, `-Dhttps.proxyPort`, `-Dhttp.nonProxyHosts`, or `ProxySelector`; **do not assume** the JVM automatically reads `https_proxy`.
- **Browsers/OS** may read system proxy settings, enterprise policies, or PAC, differing from `curl`/SDKs.
- **Docker daemon, containers, and systemd services** see only variables passed to **their respective processes**; exporting a variable in an operator's terminal does not change a running service's environment.

On Windows, environment variable names are generally **case-insensitive** in the system environment mechanism, yet an **application itself** can still apply case-specific key/config rules. Environment variables, WinHTTP, WinINet, PAC, and browser policies are distinct paths; determine which path the process actually uses.

### 2.2. Precedence Cannot Be Inferred with One Formula for Every App

A process may have multiple configuration layers:

```text
Proxy configuration inside the app / SDK itself
        |
        +-- Command-line options (--proxy, --noproxy, ...)
        |
        +-- Config file / secret / service settings
        |
        +-- Environment variables
        |
        +-- System settings / PAC / proxy auto-detect
        |
        +-- No proxy (DIRECT)
```

This is **not an absolute precedence order**; the diagram merely lists sources to check. Each application decides which sources to read, in what order, and whether PAC is supported.

Specifically with **curl**, a `no_proxy`/`NO_PROXY` value can send a URL **DIRECT even when a proxy is configured**. When forcing a test through a proxy with `--proxy`, also explicitly handle `--noproxy` to avoid thinking you "forced the proxy" when the client still bypassed it.

### 2.3. Environment Scope: Shell, Process, Service, Container

Proxy variables are typically **inherited at process creation**. A program launched from a new terminal may see `https_proxy`; an already-running daemon, another service account, or a pod created prior to a change may **not** see the new value.

Example:

```text
Operator shell: https_proxy=...         [Present]
             |
             +-- curl launched here     [May use it]
             |
systemd service under another user      [Unknown]
             |
container image/app process             [Unknown]
             |
Browser under enterprise policy         [May use separate PAC]
```

Read configuration **at the exact execution point of the application**: service manager/container/task environment variables, process arguments, client library, proxy policy. Never run `export` in a shell and conclude the service changed its network path.

**Security:** proxy URLs sometimes contain `user:password@` or tokens; check variable presence/existence with read-only commands first. Do not copy full `env`, `printenv`, process arguments, verbose logs, or configs into tickets when credentials may be present.

## 3. Bypassing the Proxy: Understanding `NO_PROXY` and Its Risks

Bypass configuration answers: "For **this destination URL**, should the client use the explicit proxy?" It does not mean disabling networking, skipping DNS, or bypassing all service-side reverse proxies.

### 3.1. Common Patterns

```text
no_proxy=localhost,127.0.0.1,::1,.internal.example.test
```

The example above suggests bypassing the proxy for loopback and certain internal names. Yet **syntax and semantics must be verified against the real client**:

| Value Type | What to Watch Out For |
| --- | --- |
| Exact hostname `api.internal.example.test` | Some clients also match subdomains as a domain suffix; do not assume exact-only. |
| Domain `.internal.example.test` | Leading-dot handling and apex-domain inclusion vary by library; test `internal.example.test` and `a.internal.example.test` separately. |
| IP literal `10.20.8.17` | Matching an IP literal **differs** from resolving a hostname and checking the resulting IP. |
| CIDR `10.0.0.0/8` | Support is inconsistent across clients; curl supports CIDR in `--noproxy` from certain versions (7.86.0+). |
| IPv6 loopback `::1` | IPv6 literal syntax and brackets vary by tool; compare directly against the actual URL. |
| Name with port | Some tools support it or apply custom rules; do not apply curl examples to Java/Go/browsers. |
| `*` | In **curl**, wildcard bypassing the proxy for all hosts; sends the test entirely DIRECT. Do not use without authorization. |
| Comma-separated list | Common in curl/`no_proxy`, yet whitespace/suffix parsing depends on runtime. |

**Warning:** Broad `no_proxy` values like `*` or large CIDRs can cause traffic to **bypass mandatory security/logging gateways**, leak source IPs, or fail due to direct egress firewalling. This is not an optimization trick permitted on production.

### 3.2. FQDNs Do Not Always Match by Resolved IP

Suppose:

```text
URL: https://api.internal.example.test/health
DNS (when queried directly): 10.40.1.25
NO_PROXY: 10.0.0.0/8
```

Do not assume every runtime resolves `api.internal.example.test` and then matches CIDR `10.0.0.0/8`. Many clients decide proxy usage **by URL hostname first**; CIDR network matching, resolution before matching, and bypass resolution depend on the tool. When behavior mismatches expectations, compare the exact hostname/IP literal in the request and the runtime's bypass semantics.

Conversely, if the URL is `https://10.40.1.25/`, the client must validate TLS hostname/IP against the certificate identity; using an IP URL to "test bypass" can trigger **different SAN/SNI errors**, not equivalent to the FQDN URL.

### 3.3. Proxy Bypass and Split-Horizon DNS

When **going through a forward proxy via `CONNECT api.example.test:443`**, the proxy typically resolves the origin name, while the client resolves the **proxy name** (if the proxy URL uses a hostname). When going **DIRECT**, the client must typically resolve `api.example.test` using its own resolver.

```text
Via proxy:
Client -> resolve proxy.corp.example.test
Client -> TCP proxy:3128
Proxy  -> resolve api.example.test per proxy's DNS/view
Proxy  -> connect origin:443

Bypass:
Client -> resolve api.example.test via client's DNS/view
Client -> TCP origin:443 directly
```

Consequently, the two paths may hit **different origin IPs** due to split-horizon DNS, CDN geolocation, DNS search domains, or proxy policy. When one path succeeds and the other fails, do not jump to blaming the application: first establish who resolves the name, which remote IP, which source IP, and whether direct egress is permitted.

With **SOCKS**, `socks5://` and `socks5h://` in curl differ in **where hostname resolution happens** (`socks5h` passes the hostname to the proxy to resolve). Do not apply SOCKS logic to HTTP CONNECT, and do not switch proxy types for testing without authorization.

## 4. Pre-Check Workflow: Defining a Comparable Flow

Write a concrete question:

> "From process `catalog-client` in container `app-07`, at `2026-12-08T10:20:00+07:00`, `GET https://api.partner.example.test/health` received `502`. The process has `https_proxy` and `no_proxy`. We need to verify whether the request went through proxy `192.0.2.10:3128` or bypassed it; if via proxy, did the proxy or the origin generate the 502?"

A minimal checklist:

| Category | Fields to Capture |
| --- | --- |
| Source | Host/container/pod, process/user, source IP, namespace/VRF, VPN/SSID/route. |
| URL | HTTP/HTTPS scheme, FQDN, port, path, method, SNI, and Host/authority. |
| Proxy | Redacted proxy URL/scheme/port, config source, PAC/policy if any. |
| Bypass | Redacted `no_proxy` value and source, expected matching pattern, client version. |
| DNS | Proxy IP resolved by client, origin IP resolved by proxy/direct at failure time. |
| Response | Proxy CONNECT HTTP status (if any), final origin/gateway HTTP status, TCP/TLS errors. |
| Timing | ISO 8601 with UTC offset, connect/total timeouts, clock sync across log points. |
| Correlation | Request ID/trace ID, pre/post-NAT 5-tuple, proxy access-log ID, upstream host. |
| Scope | Does the error affect one runtime, one subnet, one route, one user, or all sources? |
| Change history | Env/config rollout, PAC, egress rules, DNS, proxy cert, LB health. |

**Controlled comparison principle:** Keep hostname, method, path, close time window, and source network context constant; vary **only one control variable** (e.g., forced proxy vs permitted direct). If you simultaneously switch URL from FQDN to IP, enable `-k`, change VPN, and switch from proxy to direct, results are hard to interpret.

## 5. Linux/macOS: Verifying the Environment Without Exposing Secrets

### Step 1 — Check Tool Version and Variable Presence

In Bash, one way to print **only whether variables exist**, without printing URLs or credentials:

```bash
date --iso-8601=seconds
curl -V

for name in http_proxy HTTP_PROXY https_proxy HTTPS_PROXY all_proxy ALL_PROXY no_proxy NO_PROXY; do
  if printenv "$name" >/dev/null; then
    printf '%s: present (value hidden)\n' "$name"
  else
    printf '%s: absent\n' "$name"
  fi
done
```

A variable that exists yet is **empty** is still reported as `present`; keep that distinction in mind during interpretation. If you must view `no_proxy` or the proxy URL contents, inspect **in a secure environment and mask user/password/token, query strings, and internal hosts** before pasting into a ticket. Do not run `env | grep -i proxy` and post raw output to public channels.

Do not set `http_proxy`/`https_proxy` in user shell profiles, services, or Docker config just to test; persistent changes can affect many applications.

### Step 2 — Measure a Baseline with curl's Default Config

In a lab or against an authorized **safe read-only** endpoint:

```bash
date --iso-8601=seconds
curl --connect-timeout 5 --max-time 20 -sS -o /dev/null \
  -w 'remote=%{remote_ip} local=%{local_ip} connect_s=%{time_connect} tls_s=%{time_appconnect} ttfb_s=%{time_starttransfer} http=%{http_code} total_s=%{time_total}\n' \
  https://api.partner.example.test/health
echo "curl_exit=$?"
```

`remote_ip` is the **peer IP of the connection seen by curl**; when traversing an explicit HTTP proxy, it is usually the proxy IP, not the origin IP. `http_code` is the final HTTP status recorded by curl, **not synonymous** with the status returned to `CONNECT`. If the tunnel fails to establish, output may reflect the proxy's error; inspect logs and detailed statuses.

`time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are **cumulative timestamps from the start of the attempt**; do not add them together. With an HTTP proxy, `time_connect` measures connecting to the proxy, while completing the origin connection/TLS happens in later phases; inspect a trace to separate each hop.

`http=000` typically means no valid final HTTP response was received, **not an HTTP 000 code sent by the server**. Read `curl_exit` and the error message; do not log only `http=000`.

### Step 3 — Observe the Proxy Decision via Filtered Verbose Output

When safe to collect technical logs:

```bash
curl --verbose --connect-timeout 5 --max-time 20 \
  --output /dev/null \
  https://api.partner.example.test/health
```

Sample output may contain clues:

```text
* Uses proxy env variable https_proxy == 'http://proxy...:3128'
* Trying 192.0.2.10:3128...
* Connected to proxy.corp.example.test (192.0.2.10) port 3128
> CONNECT api.partner.example.test:443 HTTP/1.1
< HTTP/1.1 200 Connection Established
* SSL connection using TLSv1.3 ...
< HTTP/2 200
```

This is an **example**; format varies by curl version, HTTP version, and proxy. Lines such as `Trying`, `CONNECT`, `Connected to`, TLS errors, and HTTP status show where that specific test went. `Uses proxy env variable` is a clue about detected config, whereas **CONNECT/access logs/remote peer** verify the actual path.

**Critical log warning:** `--verbose` can display `Proxy-Authorization`, `Authorization`, cookies, sensitive hostnames, or proxy URLs containing credentials. Do not save or share raw output; strip secrets in an authorized environment following secrets-management policy. If the proxy requires authentication, prefer organization-approved diagnostic tools and logs.

### Step 4 — Compare Three Test Paths, Only When Bypass Is Permitted

Use the same hostname/GET endpoint and timeouts. These are **isolated** measurements, not repeated excessively:

**A — Using existing configuration (default):**

```bash
curl -sS --connect-timeout 5 --max-time 20 -o /dev/null \
  -w 'default: peer=%{remote_ip} code=%{http_code} total=%{time_total}\n' \
  https://api.partner.example.test/health
```

**B — Force a specific HTTP proxy while clearing curl's bypass list for *one command*:**

```bash
curl --proxy http://192.0.2.10:3128 --noproxy '' \
  -sS --connect-timeout 5 --max-time 20 -o /dev/null \
  -w 'forced-proxy: peer=%{remote_ip} code=%{http_code} total=%{time_total}\n' \
  https://api.partner.example.test/health
```

`--noproxy ''` sets the bypass list to empty for that curl test, preventing an environment `no_proxy` from bypassing `--proxy`. Test B validates only **the specified proxy**, and does not automatically reproduce proxy credentials, PAC, or special policies of the real application.

**C — Only when policy permits direct egress, disable the proxy for *one command*:**

```bash
curl --noproxy '*' -sS --connect-timeout 5 --max-time 20 -o /dev/null \
  -w 'direct: peer=%{remote_ip} code=%{http_code} total=%{time_total}\n' \
  https://api.partner.example.test/health
```

`--noproxy '*'` instructs curl to go directly to the host instead of the explicit proxy. **Do not run test C if the organization requires all traffic to traverse the proxy**; instead compare proxy logs, policy, and an approved lab source. Do not turn this flag into permanent configuration.

Analysis:

| Result | What It Suggests | What Cannot Yet Be Concluded |
| --- | --- | --- |
| A has proxy as peer, B matches A, C direct succeeds | The proxy path may be failing when A/B fail, yet inspect proxy logs. | The proxy itself is definitely broken; policy/cert/upstream may differ. |
| A goes direct, B goes via proxy and succeeds | `no_proxy`/config may cause A to bypass; direct path may be blocked. | `no_proxy` alone is the bug; verify app runtime behavior differs from curl. |
| A/B via proxy return `407` | Proxy authentication/permission is the branch to check. | Origin rejected client; tunnel may not have been created. |
| B reports `CONNECT 200` yet TLS fails | Proxy tunnel was established; error may be origin TLS or inspection. | End-to-end HTTPS succeeded. |
| B succeeds while C cannot connect | Proxy path provides reachability to origin; direct egress may be disallowed or lack route/DNS. | Origin HTTPS port is closed to all sources. |
| A succeeds, B fails, C succeeds | A may not use proxy B or uses another proxy; verify. | A single component failed without checking real configuration. |

Do not treat differing HTTP statuses as an apples-to-apples comparison if each path hits different origin IPs, backends, DNS views, TLS inspection, or proxy caching. Record `remote_ip`, source, proxy access logs, backend IP, and corresponding HTTP response headers.

### Step 5 — Check Source, Route, and Sockets at the Right Hop

If the client connects to explicit proxy `192.0.2.10:3128`, the routing question on the **client** is toward the **proxy**, not `api.partner.example.test`:

```bash
ip -4 route get 192.0.2.10
ss -ntp
```

A route lookup shows only the **intended route**, and `ss` is a snapshot of existing sockets; short-lived connections may disappear before measurement. If a small filtered capture is needed:

```bash
sudo tcpdump -i enp2s0 -nn -tttt -c 40 \
  'host 192.0.2.10 and tcp port 3128'
```

Run only on an authorized real interface; with an HTTPS proxy, traffic to the proxy may be encrypted so HTTP CONNECT is not readable in raw PCAP. With an HTTP proxy over plaintext TCP, CONNECT may appear clearly, yet **do not capture payloads containing tokens/credentials** outside authorized scope.

At the **proxy**, the routing question is from **proxy to origin/backend**; collect routes, DNS view, firewall/NAT, TCP/TLS, and proxy logs for the same request. `ip route get <origin-IP>` run on the client cannot represent the proxy → origin path.

## 6. Windows: Separating Environment, WinHTTP, WinINet, PAC, and Applications

Windows often has multiple configuration sources coexisting:

- **Process environment**: `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, etc., supported differently across CLIs/SDKs.
- **WinHTTP proxy settings**: commonly associated with applications/services using WinHTTP; inspect via `netsh winhttp show proxy`.
- **Windows Internet Settings/WinINet**: may contain user manual proxy and PAC auto-config, while also subject to enterprise policy.
- **Browser enterprise policy**: may set browser-specific proxy/bypass/PAC.
- **VPN/security client/agent**: may manage routing or run a local proxy via its own mechanism.

**You cannot infer from a single `netsh winhttp show proxy` command that Chrome, Edge, PowerShell, Java, and `curl.exe` share the same proxy.**

### 6.1. Inspecting Proxy Environment in a PowerShell Process

Example showing only variable names and presence, **without printing credentials**:

```powershell
Get-Date -Format o

'HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','NO_PROXY' | ForEach-Object {
  $v = [Environment]::GetEnvironmentVariable($_, 'Process')
  [pscustomobject]@{
    Name = $_
    Present = ($null -ne $v)
    NonEmpty = (-not [string]::IsNullOrEmpty($v))
  }
}
```

This command reads the **current PowerShell process environment**, and does not reveal the environment of a service running under another account. If the application is launched by a service manager, task scheduler, or container, inspect its corresponding configuration source per granted permissions.

### 6.2. Inspecting WinHTTP and Internet Settings

```powershell
netsh winhttp show proxy

Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings' |
  Select-Object ProxyEnable,ProxyServer,ProxyOverride,AutoConfigURL
```

Fields `ProxyEnable`, `ProxyServer`, `ProxyOverride`, and `AutoConfigURL` give clues about manual proxy and PAC for the **current user**. Do not assume managed policy or other runtimes rely directly on that registry key. Output may reveal internal hostnames, PAC URLs, or bypass lists; **redact before sharing**.

These commands are read-only; do not run `set proxy`, `reset proxy`, import registry files, or alter PAC without evidence and approval.

### 6.3. Testing `curl.exe` and Checking the Right Version

```powershell
curl.exe -V
curl.exe --connect-timeout 5 --max-time 20 -v https://api.partner.example.test/health
```

Use `curl.exe` to avoid older PowerShell's `curl` alias for `Invoke-WebRequest`. `curl.exe` typically reads supported proxy environment variables and does not automatically apply PAC/WinINet like a browser. Cross-check `Trying`, `CONNECT`, `Proxy-Authenticate`, `remote peer`, and TLS results; **strip secrets from verbose logs**.

If a browser works while PowerShell/`curl.exe` fails, compare **browser proxy policy/PAC, CA trust, client DNS, auth context, and egress path** before concluding a network fault. If the browser gets a proxy via PAC while `curl.exe` goes DIRECT, the two tests are not measuring the same flow.

## 7. Untangling Proxy Errors from DNS, TCP, TLS, and HTTP

### 7.1. "Could Not Resolve Proxy" Differs from "Could Not Resolve Host"

```text
Proxy mode:
Client -- DNS for proxy.corp.example.test --> TCP proxy:3128 --> CONNECT origin:443
                           |
                      Fails here:
                      cannot resolve proxy

Direct mode:
Client -- DNS for api.partner.example.test --> TCP origin:443
                           |
                      Fails here:
                      cannot resolve origin
```

If a client references the proxy by hostname, **the client must resolve the proxy**. The origin may be resolved by the proxy under a different DNS view. A `Could not resolve proxy` error does not prove origin DNS is broken. Conversely, going DIRECT can expose a split-DNS gap previously masked when going through the proxy.

To prove which side resolves the name, inspect DNS logs/captures at the appropriate point for that tool/proxy type. An HTTP proxy receiving `CONNECT` by hostname normally resolves the origin itself, yet a proxy might forward to a parent proxy, cache DNS, or receive an IP literal; do not assume every deployment behaves identically.

### 7.2. HTTP 407: Proxy Authentication Required

When a proxy requires authentication or rejects credentials, it may return:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="Corporate Proxy"
```

Status `407` and `Proxy-Authenticate` concern **authentication to the proxy**. Do not confuse `Proxy-Authorization` with origin `Authorization`, and do not put credentials into URLs, commands, or shell history just to test. Use the authentication mechanism/secrets manager approved by security, and inspect user/service account identity and proxy policy.

A browser may automatically perform integrated authentication, whereas a CLI running under a service account lacks corresponding permissions. The difference is **auth context**, not proof that port 3128 is blocked.

### 7.3. HTTP 403, 502, 503, and 504

| Outcome | Priority Hypothesis | Verification Check |
| --- | --- | --- |
| `403` from proxy or WAF | Policy denies destination, domain, source/user, method, or category. | Proxy decision log, rule ID, request ID; confirm who generated 403. |
| `502` from proxy | Proxy failed upstream connect, TLS handshake, reset, or received invalid response. | `upstream_connect`, TLS errors, proxy's DNS, proxy → origin route/ACL. |
| `503` from proxy | Proxy/cluster overloaded, maintenance, no healthy upstream, circuit breaker. | Proxy health, backend pool, queue/resources, response details. |
| `504` from proxy | Proxy timed out waiting for upstream. | Connect vs read vs total deadline, backend logs, and per-hop timings. |
| `407` from proxy | Unauthenticated to proxy or fails auth policy. | `Proxy-Authenticate`, proxy access/auth log; do not alter root CA to fix it. |
| `CONNECT 200` yet HTTPS fails afterward | Tunnel established, yet origin TLS/HTTP or inspection failed. | Separate proxy CONNECT status from final HTTP status and TLS logs. |

**HTTP 502/503/504 at the client does not by itself prove the proxy generated the code**, because a downstream reverse proxy or origin can also generate and forward it. You need request ID, `upstream_status`, `response_code_details`, proxy access logs, and per-hop traces. `Server` or `Via` headers are hints, insufficient to conclude the source.

### 7.4. TLS: Trust to the Origin and Trust to the Proxy Are Two Questions

An HTTPS request through an **HTTP proxy tunnel** usually has client-to-origin TLS inside the tunnel. An **HTTPS proxy** also has TLS to the proxy itself, which may require a **separate CA trust** for the proxy server.

When an organization performs TLS inspection, the client may see the origin certificate **re-signed by an enterprise CA**. If the enterprise CA is not trusted by the runtime, certificate verification errors occur even though TCP and `CONNECT` succeed.

Collect:

- Hostname/SNI, certificate issuer/SAN/fingerprint received by the **real client**.
- How CA bundles/trust stores differ across the application, Java, containers, and browsers.
- Whether the error is on **TLS to the proxy** or **TLS inside the tunnel to origin/inspection**.
- Whether the proxy CA, intermediate, or policy changed near the onset of errors.

**Never** use `curl -k`, `--proxy-insecure`, or custom trust-all as a permanent fix. If an isolated lab experiment is needed, explicitly document that disabling verification reduces result validity and obtain approval.

### 7.5. WebSocket, gRPC, and HTTP/3/QUIC

- **WebSocket** may require HTTP Upgrade (HTTP/1.1) or other mechanisms across a proxy; proxy version and policy affect tunneling/forwarding.
- **gRPC** typically uses HTTP/2, requiring ALPN `h2` and HTTP/2 headers/trailers handling; a proxy supporting only HTTP/1.1 upstream can fail differently than normal HTTP GETs.
- **HTTP/3/QUIC** primarily runs over UDP/443. A traditional TCP-based HTTP/1.1 forward proxy using `CONNECT` **does not automatically support** UDP QUIC. Some deployments support newer mechanisms like CONNECT-UDP/MASQUE, yet actual client/proxy support must be verified.
- Proxies can restrict `CONNECT` by destination port, hostname, or auth policy; success on TCP/443 does not imply HTTP/3 or gRPC works over another path.

If the goal is testing a specific application, send requests over **that exact protocol**; do not use HTTP/1.1 `GET /health` as conclusive evidence for a gRPC/mTLS RPC or QUIC handshake.

## 8. Correlating Proxy Access Logs, Routing, and Packet Captures

### 8.1. One Request Involves at Least Two Network Connections

```text
Client 10.20.8.17:54231
       |
       | TCP: 10.20.8.17:54231 -> 192.0.2.10:3128
       v
Forward proxy 192.0.2.10
       |
       | TCP: 198.51.100.8:60321 -> 203.0.113.20:443
       v
Origin api.partner.example.test
```

Addresses/ports in the diagram are examples and may be further translated by NAT. **The 5-tuples of client → proxy and proxy → origin are two independent flows.** Searching origin logs for IP `10.20.8.17` when the proxy SNATs to `198.51.100.8` may yield zero matches even when requests reached the origin.

With an HTTP proxy, the client may see `remote_ip=192.0.2.10`. This **does not mean the origin IP is `192.0.2.10`**. At the proxy, obtain upstream connection logs: destination hostname, upstream IP/port, connect latency, HTTP status, and ACL/auth decisions.

### 8.2. Fields to Request from Proxy Logs

| Log Field | Question It Answers |
| --- | --- |
| `timestamp`, timezone, proxy node/cluster | When and on which node did the request appear? |
| Anonymized client IP/user/service identity | Is it the affected source/policy group? |
| Target hostname/port, method `CONNECT` or HTTP URL | Did the proxy receive the right target, or did the client reach the proxy without a valid request? |
| Proxy auth result, policy/rule ID | Was there a `407`, `403`, bypass, or block policy? |
| Proxy response status and origin of error | Did the proxy generate the error or forward the origin's response? |
| Upstream address, DNS resolution result, egress interface | Which IP did the proxy actually connect to, and via which path? |
| Upstream connect/TLS timing, total duration | Did the timeout occur during connect, TLS, or read/HTTP? |
| Request/trace ID and retry attempts | Can it be correlated with origin/backend logs? |
| TLS inspection/certificate policy (if any) | Which certificate and trust path is the client seeing? |

Not all proxies log every field; logs may be sampled, delayed in ingestion, or exclude TLS contents. Failure to find a request ID **does not by itself prove the request never reached the proxy**. Before concluding, verify time window, log node, ID mapping, caching, and sampling.

### 8.3. Targeted, Bounded Packet Captures

On the client (if authorized):

```bash
sudo tcpdump -i enp2s0 -nn -tttt -c 40 \
  'host 192.0.2.10 and tcp port 3128'
```

On the proxy (performed only by the owner):

```bash
# Example filtering TCP packets to an origin IP at egress
sudo tcpdump -i eth1 -nn -tttt -c 40 \
  'host 203.0.113.20 and tcp port 443'
```

Note that the proxy may use a different route, chain to an upstream proxy, or use multiple origin IPs. Capturing on the wrong interface or filtering by an origin IP resolved **on the client** is insufficient. Identify the actual IP the **proxy** connects to from proxy logs.

Security: plaintext TCP captures to an HTTP proxy can contain CONNECT URLs, headers, or credentials. Do not capture payloads beyond scope, do not attach PCAPs to broad tickets, and enforce retention/access controls. With an HTTPS proxy, captures without authorized decryption keys will not show CONNECT inside the outer TLS tunnel.

## 9. Scenario A — `no_proxy` Causes an Application to Go DIRECT Unexpectedly

**Hypothetical context:** A service inside a container calls `https://api.partner.example.test/health` and gets a TCP connect timeout. Network policy requires all partner traffic to traverse forward proxy `192.0.2.10:3128`. An on-call engineer runs `curl --proxy` from a laptop and it works.

**Evidence in the container:**

```text
https_proxy=http://192.0.2.10:3128
no_proxy=.partner.example.test,localhost
URL=https://api.partner.example.test/health
DIRECT route to origin: no egress permitted
proxy log: no matching request recorded during the error window
```

Values are illustrative; absence in proxy logs should not be treated as sole proof.

**Isolation sequence:**

1. Confirm which `https_proxy` and `no_proxy` the actual container process reads; do not use the laptop's environment as a proxy for it.
2. Check the **runtime's matching rule for `.partner.example.test`**: is the URL selecting DIRECT? Verify via client logs/trace and actual sockets.
3. If authorized, test forcing the proxy **in a single command** with `--proxy ... --noproxy ''`, using the same URL and container source, recording peer and request ID.
4. Check firewall egress logs for direct flows to the origin IP; cross-check proxy logs during the forced-proxy test.
5. If unintended bypass is confirmed, have the app/egress config owner approve **narrowing the bypass list**, monitoring impact on internal domains; do not delete `no_proxy` system-wide.

**Valid conclusion:** If client/flow logs confirm the direct path and the proxy-forced test succeeds, `no_proxy` is a strong candidate cause. You still must verify config/allowlists and DNS view for the actual IP before rolling out a change.

## 10. Scenario B — Browser Works, Java Service Gets `407`

**Context:** A browser follows the organization's PAC through the proxy using enterprise SSO; the HTTPS page works. A Java service running under a different account sends `CONNECT` to the same proxy and receives `HTTP 407`.

**Evidence:**

```text
Browser:
  PAC -> PROXY proxy.corp.example.test:3128
  Proxy auth: succeeds per policy
  HTTPS origin: OK

Java service:
  Proxy TCP connect: succeeds
  CONNECT origin:443: sent
  Proxy response: 407 Proxy Authentication Required
```

**Interpretation:** DNS, routing, and TCP to the proxy are likely **already working**. The issue lies in **proxy authentication/authorization** for the service account or Java's proxy auth configuration. Browser success does not prove Java uses the same identity, PAC implementation, or credential store.

**Next steps:** app/security teams check Java's proxy selector/authenticator, accepted proxy auth methods, service identity, `407` logs, and domain policy. Do not embed passwords in URLs or set `proxy_auth=any` by guesswork.

## 11. Scenario C — Works via Proxy, Fails TLS Certificate Verification on Bypass

**Context:** A service accesses an HTTPS partner via proxy, then a bypass change is made for one domain. Requests go DIRECT to the origin and fail with `certificate verify failed`.

Possibilities to distinguish:

- The proxy path performs TLS inspection and the client trusts the enterprise CA, whereas the DIRECT path sees a different certificate chain.
- The origin serves different certificates by **IP/backend/SNI**; bypassing makes client DNS choose a different IP.
- The client application has its own CA bundle; the fault is not in the proxy.
- Only the direct endpoint has a bad SAN/intermediate or is disallowed by policy.
- Previously the proxy handled TLS to the origin using **the proxy's** trust store, and the real client never directly validated the origin the same way.

**Measurement:** keeping the same hostname/SNI, collect the actual fingerprint/SAN/issuer and chain on each path, remote IP, client CA trust, and TLS termination point; compare client logs and proxy/edge logs. **Do not enable `-k`** to hide a trust mismatch. The changed path is a variable to document in the report, not automatically blamed as "the proxy broke TLS".

## 12. Scenario D — Proxy Reports `502` While Direct Returns `200`

**Hypothetical context:** An API request via the proxy returns `502`, while an approved DIRECT test returns `200`.

Proxy log for one request:

```text
time=2026-12-08T10:25:30+07:00
client=10.20.8.17 request_id=req-proxy-42
method=CONNECT target=api.partner.example.test:443
proxy_connect_accepted=yes
upstream_ip=203.0.113.20
upstream_connect_status=failed
proxy_status=502
detail=upstream_connect_error
```

Data is illustrative; log fields depend on the proxy product.

**Interpretation:** The proxy received the request, yet the **proxy → origin path** failed. DIRECT success from the client does not prove the proxy has the same source IP, DNS view, routing, firewall, egress region, or ACL to the origin.

**Next steps:** from the proxy itself or proxy egress logs, verify upstream DNS/IP, route, source NAT, TCP SYN/SYN-ACK, partner firewall/allowlist, and listener; if the proxy chains to a parent proxy, check the next hop. Do not immediately increase timeouts or strip the proxy from app config.

## 13. Decision Table by Observed Symptom

| Observed Symptom | Priority Branch | Additional Evidence Required |
| --- | --- | --- |
| `curl` connects directly to origin despite `https_proxy`. | Bypass match, CLI options, config precedence, or runtime ignores variable. | `NO_PROXY`, command-line flags, `remote_ip`, sockets, and proxy logs. |
| Browser with PAC works, CLI times out. | Two different proxy paths or CLI ignores PAC. | Browser policy/PAC decision, CLI env, proxy address, direct egress. |
| Proxy URL cannot be resolved. | **Proxy hostname** DNS or client DNS/view. | Client resolver, hosts/NSS, VPN, route to DNS; do not check origin instead. |
| TCP to proxy succeeds, CONNECT returns 407. | Proxy authentication. | `Proxy-Authenticate`, service identity, auth method, proxy logs. |
| CONNECT returns 403. | Proxy/WAF/allowlist policy denies tunnel. | Rule ID, target host/port, and user before altering ACLs. |
| CONNECT returns 200, origin TLS fails. | TLS chain/SNI/trust/inspection or origin. | Server cert seen by client, trust store, source path, HTTPS proxy layer. |
| Proxy returns 502, direct succeeds. | Proxy → origin or path policy difference. | Proxy egress DNS/route/NAT, upstream TCP/TLS, `response_code_details`. |
| Proxy returns 504 after 15 s, origin takes 20 s. | Proxy deadline shorter than upstream processing. | Proxy connect/read timeouts, backend timings, client cancellation. |
| `no_proxy` has IP CIDR, yet hostname URL still uses proxy. | CIDR unsupported or hostname-first matching/runtime semantics. | Tool version, matching rules, and socket evidence. |
| One pod uses proxy, another goes direct from same image. | Different env/ConfigMap/secret/runtime args. | Deployment revision, pod env scope, sidecar, service account. |
| HTTP/2/gRPC fails via proxy, HTTP/1.1 GET works. | ALPN, protocol support, CONNECT/tunnel, and route handling. | gRPC trailers, proxy HTTP/2/h2c policy, upstream logs. |
| HTTP/3 fails via TCP CONNECT proxy. | Proxy lacks required UDP/QUIC path support. | Client/proxy MASQUE/CONNECT-UDP support, HTTP/2 fallback. |

## 14. Proxy and Bypass Investigation Report Template

The following YAML template contains **hypothetical** data for documenting evidence. Do not paste hostnames/IPs into production commands without authorization:

```yaml
incident_id: NET-PROXY-20261208-002
title: "HTTPS request timed out due to suspected explicit proxy bypass"
status: "investigating"
impact: "One workload in VPN A; other sources unverified"
observation_window:
  start: "2026-12-08T10:20:00+07:00"
  end: "2026-12-08T10:25:00+07:00"
  clock_sync: "verifying"
client:
  workload: "catalog-client"
  host: "container app-07"
  runtime: "Java service"
  source_ip: "10.20.8.17"
  network_context: "VPN A, container network namespace"
request:
  method: "GET"
  url: "https://api.partner.example.test/health"
  hostname: "api.partner.example.test"
  scheme: "https"
  destination_port: 443
  request_id: "req-proxy-42"
proxy_configuration:
  explicit_proxy_url: "http://192.0.2.10:3128"
  config_source: "app/runtime environment; awaiting confirmation on live process"
  proxy_auth: "redacted; unverified"
  no_proxy_redacted: ".partner.example.test,localhost"
  expected_policy: "partner traffic must traverse explicit proxy"
observations:
  baseline:
    client_result: "TCP connect timeout (selected IP unknown)"
    actual_remote_peer: "unverified"
    proxy_access_log: "no matching request observed in available logs"
  forced_proxy_test:
    permitted: true
    request: "same FQDN/path; --proxy and empty --noproxy"
    local_peer: "192.0.2.10"
    status: "HTTP 200 in test"
  direct_test:
    permitted: false
    result: "not executed because direct egress is disallowed"
hypotheses:
  - "Runtime matched no_proxy causing non-compliant traffic bypass"
  - "Process does not read https_proxy or uses separate config"
not_proven:
  - "Not yet proven that the live application process matched no_proxy"
  - "Origin IP targeted by DIRECT TCP SYN not yet identified"
next_actions:
  - "Capture runtime proxy decision and process socket peer"
  - "Correlate firewall egress logs and proxy logs at matching timestamp"
  - "If unintended bypass confirmed, propose approved narrowing of no_proxy scope"
changes_made: "No changes to proxy, PAC, CA trust, or firewall"
owner: "runtime/app team with egress/security"
```

At handoff: retain **verbatim errors, commands, redacted output, IPs/ports, separate CONNECT and origin statuses, trace/request IDs, timestamps, configuration sources, and permitted policies**. Separate hypotheses and **unproven items** into distinct sections; never assign root cause from a single `curl` line.

## 15. Exercises and Guided Answers

### Exercise A — `https_proxy` Uses an `http://` URL

**Prompt:** A container has `https_proxy=http://proxy.internal.example.test:3128`. Someone says: "That's wrong because accessing HTTPS requires the proxy URL to start with `https://`."

**Guided answer:** Not necessarily wrong. `https_proxy` selects the proxy for HTTPS destination URLs; `http://` describes the protocol **from client to proxy**, typically using `CONNECT` to tunnel TLS to the origin. An HTTPS proxy `https://proxy...` is a different option requiring client/proxy TLS-to-proxy support. Observe actual `CONNECT`, auth, TLS, and policy.

### Exercise B — Forcing Proxy Yet `curl` Still Goes DIRECT

**Prompt:** An operator runs `curl --proxy http://192.0.2.10:3128 ...`, yet no request appears at the proxy. The environment sets `no_proxy=.partner.example.test`.

**Guided answer:** Check whether the hostname was bypassed by `no_proxy`; `--proxy` does not necessarily disable the bypass list. When authorized to test, use `--noproxy ''` **for that single command** and observe remote peer/`CONNECT`. Also verify there is no other proxy or tool-specific config.

### Exercise C — Browser Works, `curl` on Same Host Fails

**Prompt:** Browser gets its proxy via enterprise PAC and loads the page; `curl.exe` hits a TCP timeout going DIRECT. `netsh winhttp show proxy` prints "Direct access".

**Guided answer:** Insufficient to say the browser is wrong. The browser may use WinINet/PAC/enterprise policy, `curl.exe` uses its own environment, and WinHTTP is a separate config source. Identify the **actual proxy of each process**, and do not modify WinHTTP merely because `curl` timed out.

### Exercise D — `no_proxy=10.0.0.0/8` Does Not Bypass Proxy for an FQDN

**Prompt:** `https://api.internal.example.test` resolves to `10.40.1.25`. A Go service still uses the proxy despite `NO_PROXY=10.0.0.0/8`; the operator claims the library definitely has a bug.

**Guided answer:** Cannot conclude yet. Verify runtime/version, proxy selection, and semantics when the URL contains a hostname instead of an IP literal; not every client resolves the host and then matches IP CIDRs. Collect socket peer, bypass rules, and config from the live process; test a specific hostname rule under approved policy rather than broadening bypasses arbitrarily.

### Exercise E — Proxy `CONNECT 200` Yet Request Fails TLS

**Prompt:** Logs show `HTTP/1.1 200 Connection Established` followed by `certificate verify failed`. Someone claims HTTP 200 proves the API request succeeded.

**Guided answer:** Wrong. That 200 is for **`CONNECT`**, indicating the tunnel was created; TLS to the origin or TLS inspection can still fail. Inspect SNI, SAN, chain, client CA trust, and proxy TLS layer if applicable; there is no HTTP 200 from the origin application yet.

### Exercise F — Proxy `407` Only for Service Account

**Prompt:** Browser on the same host succeeds through the proxy, while a Java service account receives `407 Proxy Authentication Required`.

**Guided answer:** Prioritize checking proxy authentication mechanism, service account identity, proxy policy, and client library. Do not put plaintext user/password into `https_proxy` or disable proxy authentication. The browser may auto-authenticate via a different mechanism.

### Exercise G — Direct Succeeds, Proxy `504`

**Prompt:** An approved direct test returns HTTP 200 in 2 seconds; via proxy it returns 504 after 15 seconds. The operator plans to raise the proxy timeout to 60 seconds.

**Guided answer:** Verify whether the proxy actually connects to the **same origin IP**, egress source, region, DNS view, TLS, route, and backend. Inspect upstream connect/read timeouts and request timeline. Increasing timeouts can mask latency/routing faults and tie up resources longer; insufficient evidence to change it yet.

### Exercise H — Bypassing Proxy Exposes a DNS Error

**Prompt:** Through the proxy, `service.internal.example.test` works; when bypassed, the client reports `Could not resolve host`. Can we conclude the origin service is dead?

**Guided answer:** No. Via the proxy, the proxy may resolve the origin using a **private DNS view**; the direct client uses a different DNS and fails to resolve it. Compare resolvers at the respective vantage points, split DNS/VPN, proxy DNS, and policy. Do not add ad-hoc host entries or disable DNS security just to test.

## 16. Field Inspection Checklist

1. **Which flow failed?** Exact app/process, URL scheme/FQDN/port, method, source IP, and time?
2. **Which path is intended?** Mandatory explicit proxy, PAC, direct, or reverse proxy? Are there security rules prohibiting bypass?
3. **Where does the app get its config?** CLI, env, config file, service account, container, Windows WinHTTP/WinINet, browser policy, or PAC?
4. **Was env checked inside the exact process?** Distinguished `http_proxy`, `https_proxy`, `all_proxy`, `no_proxy`, and uppercase counterparts without exposing credentials?
5. **How does bypass matching work?** Are hostname/domain/IP/CIDR/port supported by this runtime and version as expected?
6. **Who is the real TCP target?** Does the client connect to the proxy IP or origin? Do `remote_ip`, sockets, captures, and proxy logs agree?
7. **Where does DNS happen?** Does the client resolve the proxy or origin; which resolver/view does the proxy use?
8. **Is `CONNECT` involved?** Separated `CONNECT` status from origin HTTP status, `407/403`, TLS, and upstream?
9. **Is trust verified at the right hop?** Which certificates and trust stores apply to TLS-to-proxy, TLS inside tunnel, and inspection?
10. **Was proxy → origin measured?** Upstream DNS/IP, route, NAT/source, firewall, TCP/TLS, and timeouts on the proxy itself?
11. **Special protocols?** Are gRPC/HTTP2/WebSocket/QUIC supported by client/proxy/LB and tested over the right protocol?
12. **Safe comparison?** Performed A–B/A–B–A with identical URL, source, timeouts, without intentionally violating proxy policy?
13. **Sufficient evidence?** Timestamps, request IDs, client/proxy/origin logs where available, explicit unverified items, and clear hypotheses?
14. **Change approved?** Owner, approval, scoped `no_proxy`/PAC/env limits, rollback, and impact monitoring?
15. **Real application restored?** Retested the affected process after the change, not merely a `curl` from a laptop?

## Key Takeaways

**An explicit proxy changes the connection hop and often where DNS resolution occurs.** For HTTPS URLs, `https_proxy=http://proxy:port` can be completely valid because the client uses HTTP `CONNECT` and establishes TLS inside the tunnel. `no_proxy` specifies **bypassed destinations** according to **the client's own rules**, with no uniform semantics across curl, Go, Java, Python, Windows, and browsers. To isolate issues, locate the configuration the **real process** uses, verify whether it chose PROXY or DIRECT, capture remote peer/`CONNECT`/status, and correlate logs across client, proxy, and origin. Never bypass mandatory proxies, disable TLS verification, or alter quotas/firewalls just to "try"; make decisions from evidence and controlled changes.
