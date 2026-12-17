# Using curl to Inspect Protocols, Headers, and Stage Timings

In the **NETWORK_TROUBLESHOOTING** module, diagnosis must move from symptoms and impact scope to evidence across DNS, IP, routing, TCP, TLS, and HTTP layers. `curl` is a useful command-line tool because it sends a controlled HTTP(S) request, reveals which protocol the connection actually used, displays headers, and measures timing milestones. These outputs help pinpoint the failing stage before resorting to packet analysis or changing configurations.

This lesson belongs to the **Diagnostic Toolkit** chapter and focuses on three practical questions:

1. **Which protocol was actually used?** Did HTTPS succeed in certificate verification? Did the connection use HTTP/1.1, HTTP/2, or HTTP/3?
2. **What did the client send, and what did the server or proxy reply?** What are the method, URL, `Host`, redirects, status code, and incident-relevant headers?
3. **Where was time spent?** DNS, connection setup, TLS, waiting for the first response byte, or downloading the body?

Examples use `https://api.demo.example/health` and IP `198.51.100.20` strictly as illustrative data. The `.example` TLD and `198.51.100.0/24` block are reserved for documentation; **they are not live services**. When practicing, substitute an endpoint you are authorized to test. Use only safe tests on live systems and avoid load-generating loops.

## 1. Preparation and Understanding curl's Limits

Check the installed binary and compiled features:

```bash
curl --version
curl --help all
```

On **Windows PowerShell**, invoke `curl.exe` explicitly because older Windows PowerShell versions alias `curl` to `Invoke-WebRequest`:

```powershell
curl.exe --version
```

In `--version` output, check the curl version, TLS library, and `Features` or `Protocols`. HTTP/2 and HTTP/3 support depends on the build and linked libraries; do not assume every host supports them. The `-w` option also adds variables across releases. If a variable is unsupported, upgrade curl or omit that variable and note the limitation in your report.

**curl measures from the client's perspective.** It shows whether and where a request issued by that curl session succeeded or failed. It does not directly expose the full routing path, which firewall rules touched packets, or which backend sits behind a load balancer. Gateway/server-level conclusions require correlating logs, multi-point measurements, and sometimes pcaps.

### Starting with a Default Request

```bash
# Linux/macOS
curl 'https://api.demo.example/health'

# Show connection progress and headers in verbose mode
curl -v 'https://api.demo.example/health'
```

```powershell
# Windows PowerShell
curl.exe -v 'https://api.demo.example/health'
```

`-v` (or `--verbose`) prints progress details to stderr: name resolution, connection, TLS negotiation, HTTP protocol, and headers. Exact formatting varies by curl version and TLS backend. In typical versions, `>` marks outgoing request data and `<` marks incoming response data. Lines starting with `*` are curl status/informational notes, **not actual HTTP headers**.

> **Data protection:** verbose logs may expose `Authorization`, `Cookie`, URL tokens, internal hostnames, proxy credentials, or certificate details. Capture logs only within authorized scope and scrub secrets before pasting into tickets. Avoid full payload dumps like `--trace` on sensitive traffic unless specifically required.

## 2. Checking Protocols: HTTP, HTTPS, TLS, and Versions

A URL beginning with `https://...` only indicates the client requests TLS. It does not prove the TLS handshake or certificate verification succeeded. Distinguish:

| Component | What to Confirm | Evidence from curl |
| --- | --- | --- |
| URL scheme and logical target | `http` vs. `https`, hostname, port, path | Executed command and URL; note redirects can change target |
| DNS | Which addresses the hostname resolved to | Verbose `Trying ...`, actual connection's `remote_ip` |
| TCP or QUIC | Where it connected, via proxy or direct | Verbose, peer IP/port, `time_connect`; HTTP/3 uses QUIC |
| TLS | Whether handshake, certificate, and hostname are valid | Verbose status or curl exit code; TLS details depend on backend |
| HTTP | Final version, status code, response headers | `%{http_version}`, `%{http_code}`, and `-D`/`-v` |

### 2.1. Checking the Actual HTTP Version

```bash
curl -sS -o /dev/null \
  -w 'http_version=%{http_version} http_status=%{http_code}\n' \
  'https://api.demo.example/health'
```

On Windows:

```powershell
curl.exe -sS -o NUL -w 'http_version=%{http_version} http_status=%{http_code}\n' 'https://api.demo.example/health'
```

`-sS` hides the progress meter while still showing curl errors. `-o /dev/null` (Windows: `-o NUL`) discards the body for cleaner output; it **does not prevent the request from occurring**. `-w` (`--write-out`) prints metadata after the request completes. `http_version=2` means HTTP/2, `1.1` means HTTP/1.1, and `3` means HTTP/3, provided the curl build reports them.

When comparing HTTP/1.1 and HTTP/2 behavior:

```bash
# Force HTTP/1.1 attempt
curl --http1.1 -v -o /dev/null 'https://api.demo.example/health'

# Request HTTP/2 negotiation over HTTPS if curl supports it
curl --http2 -v -o /dev/null 'https://api.demo.example/health'
```

Over HTTPS, `--http2` asks curl to attempt HTTP/2 via ALPN; **verify the negotiated version** via verbose output or `%{http_version}` because the server/path may decline and fall back to HTTP/1.1. One version failing while another succeeds signals a need to compare gateway, ALPN, proxy, or backend handling, without automatically proving root cause.

For HTTP/3, only test when `curl --version` confirms support:

```bash
# --http3 may fall back to HTTP/2 or HTTP/1.1 if QUIC fails
curl --http3 -v -o /dev/null 'https://api.demo.example/health'

# --http3-only: require HTTP/3 and fail if unavailable
curl --http3-only -v -o /dev/null 'https://api.demo.example/health'
```

HTTP/3 uses QUIC over **UDP/443** (under standard HTTPS ports). A successful test over TCP/443 does not prove UDP/443 works. Conversely, `--http3` succeeding does not guarantee QUIC was used if it fell back; always log `http_version`. Some curl builds lack `--http3-only` or HTTP/3 altogether, in which case document the tool limitation instead of claiming the server lacks support.

### 2.2. Checking TLS and Certificate Errors

```bash
curl -v --connect-timeout 5 --max-time 15 \
  'https://api.demo.example/health'
```

Inspect CA/certificate verification, hostname, protocol name, and TLS version if emitted by the build. Common clues:

- `SSL certificate problem` or exit code `60`: curl could not validate the certificate against its trust store and provided info. Inspect certificate, CA chain, hostname, and system clock.
- `SSL connect error` or exit code `35`: TLS connection setup error, possibly version/cipher mismatch, middlebox, or server-side fault. Use verbose and TLS logs for specifics.
- TCP/443 succeeds while TLS fails: narrow focus to TLS/middlebox/server. Do not adjust routing if evidence shows TCP connected.

In an authorized lab testing TLS compatibility, you can bound **minimum and maximum** versions to test TLS 1.2:

```bash
curl --tlsv1.2 --tls-max 1.2 -v \
  'https://api.demo.example/health'
```

`--tlsv1.2` alone means **at least** TLS 1.2, not strictly TLS 1.2; pairing it with `--tls-max 1.2` caps it at 1.2. Do not treat failure of an older version as a bug if security policy intentionally disables that version.

**Never use `-k`/`--insecure` as a way to "fix" TLS errors**: this flag skips certificate verification, hides trust/hostname root causes, and degrades security. When testing a private trust store in an authorized environment, supply the proper CA via `--cacert` and document which certificate was used.

## 3. Inspecting Request/Response Headers and HTTP Status Codes

Normally use the endpoint's **actual GET** request to test the application path, separating headers from body:

```bash
# Keep GET; print response headers to stdout, discard response body
curl -sS -D - -o /dev/null \
  'https://api.demo.example/health'
```

```powershell
curl.exe -sS -D - -o NUL 'https://api.demo.example/health'
```

`-D -` (`--dump-header -`) prints response headers; `-o ...` discards the body. Useful for checking status, `Location`, `Content-Type`, `Cache-Control`, `Retry-After`, `Server`, `Via`, or request ID headers. Do not infer backend health solely from `Server`, as gateways/CDNs may rewrite it.

### 3.1. Distinguishing HEAD from GET

```bash
# HEAD: requests metadata only, may be handled differently from GET
curl -I 'https://api.demo.example/health'

# GET: discards body while still sending a GET request
curl -sS -D - -o /dev/null 'https://api.demo.example/health'
```

`-I` is equivalent to `--head` and sends **HEAD** for HTTP. HEAD is not "GET without a body": app routing, caches, auth, or CDNs may handle HEAD differently from GET, even returning `405 Method Not Allowed` while GET succeeds. When reproducing a user's GET failure, use GET with `-o /dev/null`. Avoid substituting `-X HEAD`, as that does not configure curl's full HEAD behavior.

### 3.2. Inspecting Sent Request Headers and Received Response Headers

```bash
curl -v -o /dev/null \
  -H 'Accept: application/json' \
  -H 'X-Diagnostic-Request-ID: diag-lab-001' \
  'https://api.demo.example/health'
```

Add `-H` for headers **the application actually expects**; do not add arbitrary headers and treat the request as identical to the user's failing call. A header like `X-Diagnostic-Request-ID` only helps if components are configured to log or forward it. If the gateway emits a system request ID, prioritize that ID when correlating logs.

When diagnosing authenticated systems, keep method, token scope, Host, cookies, and request body **equivalent to the failing flow**; avoid putting secrets directly on command lines captured in shell history. Verbose `-v` logs of the request can retain secrets even when the response body is discarded.

### 3.3. Reading HTTP Codes at the Right Layer

| Observation | What Can Be Said | Next Check |
| --- | --- | --- |
| `200` on health endpoint | The specific probe endpoint succeeded | Test the actual failing business flow if its path differs from health |
| `301`/`302`/`307`/`308` | Redirect returned | Check `Location`, new target, scheme, Host, and redirect count |
| `400` | Request rejected at an HTTP layer | Compare URL, method, headers, content type, gateway logs |
| `401` | Credentials required or invalid | Check token type, expiry, audience, and Authorization header |
| `403` | HTTP denial from a component | Check permissions, ACL/WAF, IP allowlist, user/tenant, and request ID |
| `404` | Path or resource not found at answering layer | Check Host, path, route, deploy/version, selected backend |
| `429` | Component enforced rate limiting | Check `Retry-After` and rate-limit policy; reduce test rate |
| `502` | Gateway received invalid upstream response or upstream error | Correlate gateway logs, backend selection, connectivity, and upstream errors |
| `503` | Service or gateway currently unavailable | Check backend health, load, maintenance, and logs |
| `504` | Gateway timed out waiting on upstream | Check timeouts, upstream processing time, gateway → backend path |

A status code is **HTTP-layer evidence**, not automatic proof of root cause. A `502` may stem from connection resets, crashed backends, or proxy misconfiguration. Use timestamps and request IDs to trace it.

### 3.4. Handling Redirects Under Control

By default, curl does not follow redirects. To inspect the first response headers, **omit `-L`**:

```bash
curl -sS -D - -o /dev/null \
  -w 'status=%{http_code} redirects=%{num_redirects}\n' \
  'https://api.demo.example/health'
```

If the goal is to trace the end-user path **following redirects**, run a second test:

```bash
curl -sS -L --max-redirs 5 -D - -o /dev/null \
  --connect-timeout 3 --max-time 15 \
  -w 'final_status=%{http_code} redirects=%{num_redirects} redirect_time=%{time_redirect}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

`-L`/`--location` follows redirects, which can change hostname, IP, port, TLS peer, and path. `-D -` with redirects prints **multiple header blocks**, one per hop, plus proxy headers if present. `time_redirect` is the combined time spent in redirect steps prior to the final request, not the final response's full latency. Record every `Location` and the final `http_code` so two endpoints are never confused.

Never embed credentials in URLs to avoid leaking them across redirects. For cross-host redirects, verify the sensitive-header forwarding policy of your app and curl version.

## 4. Measuring Stage Timings with curl --write-out

Performance troubleshooting requires knowing **what time interval is being measured** and **session state during measurement**. Use a clear output template:

```bash
# Linux/macOS; single GET, negotiating HTTP/TLS as default client
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 15 \
  -w 'remote=%{remote_ip}:%{remote_port} http=%{http_code} version=%{http_version}\ndns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s pretransfer=%{time_pretransfer}s ttfb=%{time_starttransfer}s total=%{time_total}s\nsize=%{size_download}B speed=%{speed_download}B/s\n' \
  'https://api.demo.example/health'
```

```powershell
# Windows PowerShell: use curl.exe and NUL
curl.exe -sS -o NUL --connect-timeout 3 --max-time 15 -w 'remote=%{remote_ip}:%{remote_port} http=%{http_code} version=%{http_version}\ndns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s pretransfer=%{time_pretransfer}s ttfb=%{time_starttransfer}s total=%{time_total}s\nsize=%{size_download}B speed=%{speed_download}B/s\n' 'https://api.demo.example/health'
```

### 4.1. Variable Names and Meanings

| `-w` Variable | Meaning Measured from Request Start | Analytical Notes |
| --- | --- | --- |
| `time_namelookup` | Time when name resolution completed | Cache/hosts/resolver/proxy can make this tiny or unexpected |
| `time_connect` | Time when peer connection completed (usually TCP to server or proxy) | Cumulative milestone including prior steps; not pure TCP RTT |
| `time_appconnect` | Time when TLS or application-connection handshake completed | May be `0` without TLS; multi-layer proxies complicate reading |
| `time_pretransfer` | Time when curl is ready to begin sending request data | Includes pre-request setup; not necessarily identical to TLS finish |
| `time_starttransfer` | Time when the first response byte was received | Commonly used as **TTFB**; includes network round-trip and remote processing |
| `time_total` | Total duration of the transfer | Can cover redirects, upload, and download when enabled |
| `time_redirect` | Total time spent in redirects before final transfer (with `-L`) | Compare with `num_redirects`; does not isolate a single redirect |
| `size_download` | Downloaded payload bytes per curl's accounting | Not total wire bytes including TCP/TLS/HTTP headers |
| `speed_download` | Average download rate reported by curl | Depends on payload size, total time, and compression |
| `remote_ip` / `remote_port` | Peer IP/port of curl's socket | Behind proxy/NAT/LB, this may be proxy/edge rather than backend |
| `http_version` / `http_code` | Recorded HTTP version and status code | `http_code=000` is not an HTTP code returned by the server |

**Critical rule:** `time_namelookup`, `time_connect`, `time_appconnect`, `time_pretransfer`, `time_starttransfer`, and `time_total` are all **cumulative timestamps from request start** (in seconds). They are **not** six independent intervals to add together.

For direct HTTPS over TCP on a fresh connection, you can estimate:

| Estimated Stage | Calculation | What It May Include |
| --- | --- | --- |
| Name resolution | `time_namelookup` | Name lookup/resolution used by curl |
| TCP setup after DNS | `time_connect - time_namelookup` | Connecting to peer, RTT, connect wait |
| TLS after TCP | `time_appconnect - time_connect` | TLS handshake and related steps |
| Request prep | `time_pretransfer - time_appconnect` | Steps required before transmitting request |
| Wait for first response byte | `time_starttransfer - time_pretransfer` | Request send, proxy/backend work, and first byte return |
| Receive remainder | `time_total - time_starttransfer` | Downloading body/trailers or closing transfer |

These subtractions are **interpretive estimates**, valid only when milestone ordering and connection mechanics match the model. With HTTP CONNECT proxies, TLS to proxies, reused connections, HTTP/2 multiplexing, HTTP/3, DNS caching, redirects, or server push, phases do not map cleanly "one layer per interval". Always document test conditions before concluding.

### 4.2. Numerical Analysis Example

Suppose a fresh direct HTTPS measurement (no proxy, no redirect) prints:

```text
remote=198.51.100.20:443 http=200 version=2
dns=0.012s tcp=0.035s tls=0.090s pretransfer=0.091s ttfb=0.280s total=0.294s
size=280B speed=952B/s
```

Then:

- DNS: roughly **12 ms**.
- From DNS completion to TCP connected: `35 - 12 = 23 ms`.
- From TCP connected to TLS completion: `90 - 35 = 55 ms`.
- Request prep after TLS: `91 - 90 = 1 ms`.
- From ready-to-send to first response byte: `280 - 91 = 189 ms`.
- From first byte to completion: `294 - 280 = 14 ms`.

In this measurement, **most time is spent waiting for the first byte**, yet you cannot immediately declare "the backend took 189 ms". That interval can include sending the request, gateway, queuing, backend execution, and return transit. To isolate server execution time, obtain the request ID and gateway/backend logs/metrics, then compare timestamps and `upstream_response_time` or equivalent fields.

### 4.3. Observation Flow Diagram

```mermaid
flowchart LR
    A[Start] --> B[DNS resolved]
    B --> C[TCP connected]
    C --> D[TLS completed]
    D --> E[Pretransfer ready]
    E --> F[First response byte]
    F --> G[Transfer complete]
```

Nodes in the diagram represent **cumulative milestones**. For plain HTTP without TLS, or reused connections, values may be absent or fail to increase intuitively. For instance, `time_appconnect=0` does not prove TLS broke; check scheme, connection reuse, and curl version first.

## 5. Reliable Comparisons Require Consistent Test Setup

Comparing "host A took 3 seconds, host B took 100 ms" is only valid under equivalent conditions:

- **Same request:** full URL, method, path, query, body, headers, credential scope, and redirect policy.
- **Same version/protocol when comparing path performance:** HTTP/1.1 vs. HTTP/2 differs in session reuse; HTTPS over HTTP/3 changes the transport protocol itself.
- **Same actual destination IP or note differences:** DNS returns multiple A/AAAA records, CDNs steer clients to different edges, proxies route differently.
- **Same timeouts:** `--connect-timeout` bounds the connect phase (including applicable name lookup and handshakes); `--max-time` bounds the entire transfer. These two limits are not interchangeable.
- **Same time and context:** server load, backend health, caches, rate limits, VPN/egress, and access paths vary over time.
- **Do not mask errors:** when investigating intermittent failures, avoid enabling `--retry` before logging individual failures; avoid `--insecure` and `--fail` when full HTTPS/HTTP error visibility is needed.

### 5.1. A Low-Noise Single Test

```bash
# Run once and record exit code too. No retries, no redirect following.
curl -sS -D - -o /dev/null \
  --connect-timeout 3 --max-time 10 \
  -w '\nremote=%{remote_ip} http=%{http_code} http_ver=%{http_version} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/health'

echo "curl_exit_code=$?"
```

On PowerShell:

```powershell
curl.exe -sS -D - -o NUL --connect-timeout 3 --max-time 10 -w '\nremote=%{remote_ip} http=%{http_code} http_ver=%{http_version} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' 'https://api.demo.example/health'
$LASTEXITCODE
```

Each invocation runs a separate `curl` process, minimizing connection reuse **across invocations**. However, curl can still open or reuse connections **within the same command** across redirects or multiple URLs; proxies, TLS session reuse, or network caches may also affect results.

### 5.2. Exit Codes vs. HTTP Status Codes

`curl` typically exits with **code 0** if transfer completes at transport level, even when the server returns HTTP `404` or `500`. HTTP status is the application-layer answer; curl's exit code reflects execution status.

| Common Result | Suggested Fault Layer | Next Check |
| --- | --- | --- |
| Exit `6`: could not resolve host | DNS/resolver or host/proxy config | Resolver, VPN, split DNS, A/AAAA |
| Exit `7`: failed to connect | Connection to IP/port not established | Target IP, listener, route, firewall, proxy |
| Exit `28`: operation timed out | Some phase exceeded configured timeout | Inspect verbose output, timing milestones, test from another point |
| Exit `35`: TLS connect error | TLS handshake or middlebox | TLS version, SNI, backend TLS, logs |
| Exit `52`: empty reply from server | Server/middlebox closed or sent no HTTP reply as expected | Gateway and backend logs, pcap if needed |
| Exit `60`: peer verification failed | Certificate trust/hostname or chain | Check cert, CA trust store, system clock |
| Exit `0`, HTTP `404`/`500` | Valid HTTP response over transport | Check route, policy, app, and logs |

You can pass `--fail` to make curl exit nonzero on HTTP 4xx/5xx (typically exit `22`), though it suppresses helpful response bodies and has exceptions around auth/proxies. Use `--fail-with-body` (if supported) when you need both a failure exit code **and** the body; during initial troubleshooting, recording `http_code` and exit code separately is usually clearer.

**Never treat `http=000` as an HTTP status from the server.** It means curl did not record an HTTP response code during that transfer. Check the exit code and verbose output to distinguish DNS, TCP, TLS, timeout, or reset.

## 6. Isolating DNS, IP, and Proxy Policies

To test whether DNS picked a bad IP or whether one specific IP is failing, `--resolve` temporarily binds hostname:port to a test IP while **keeping the hostname for the URL, HTTP Host, and TLS SNI**:

```bash
curl -v --connect-timeout 3 --max-time 10 \
  --resolve api.demo.example:443:198.51.100.20 \
  'https://api.demo.example/health'
```

Proper meaning: test the path to the chosen IP within the context of `api.demo.example`, avoiding system-wide `/etc/hosts` or hosts-file edits. Only test official IPs of authorized systems. If an endpoint sits behind a CDN/LB, "pinning an IP" bypasses geo-DNS and can behave differently from normal user traffic; explicitly mark this as a test **with manual IP override**.

Do not replace the URL with `https://198.51.100.20/` plus `-H 'Host: api.demo.example'` and assume equivalence: TLS SNI and certificate verification follow the URL hostname/TLS setup, so outcomes can differ.

### 6.1. Separating IPv4 and IPv6

```bash
# Force address family for this measurement
curl -4 -sS -o /dev/null -w 'v4_peer=%{remote_ip} status=%{http_code} total=%{time_total}s\n' \
  --connect-timeout 3 --max-time 10 'https://api.demo.example/health'

curl -6 -sS -o /dev/null -w 'v6_peer=%{remote_ip} status=%{http_code} total=%{time_total}s\n' \
  --connect-timeout 3 --max-time 10 'https://api.demo.example/health'
```

If `-4` succeeds while `-6` fails, check for valid AAAA records, IPv6 routing, listeners, and v6 firewalls. If the service does not support IPv6, `-6` failure may be expected; check published support requirements.

### 6.2. Checking the Proxy Path

When `HTTPS_PROXY`/`HTTP_PROXY`, `ALL_PROXY`, `NO_PROXY`, or `--proxy` is active, `remote_ip` and `time_connect` may reflect the proxy connection. Proxies may also return `HTTP/1.1 200 Connection established` for the CONNECT tunnel before the destination service responds.

Document **whether a proxy is active, who the TCP peer is, and whether the request actually traversed the proxy**. In a lab or with admin permission, you can run a direct test to isolate it:

```bash
# Bypass proxy for the named hostname in this single test
curl --noproxy api.demo.example -v \
  'https://api.demo.example/health'
```

This test is only meaningful if direct egress is permitted; a direct-path failure in a proxy-enforced environment does not prove the proxy is broken. Do not use `--noproxy '*'` to bypass organizational policies without authorization.

## 7. Case Study: "API Is Slow", But at Which Layer?

**Hypothesis:** users report `GET /health` is slow from a laptop on VPN. The investigator runs the exact same `curl -w` command from the VPN laptop (A) and a control machine inside the service network (B); both use the same URL, GET method, TLS verification, and peer IP.

| Milestone (seconds) | A: via VPN | B: inside service network |
| --- | ---: | ---: |
| `time_namelookup` | 0.020 | 0.008 |
| `time_connect` | 0.450 | 0.019 |
| `time_appconnect` | 0.730 | 0.041 |
| `time_pretransfer` | 0.731 | 0.042 |
| `time_starttransfer` | 0.900 | 0.205 |
| `time_total` | 0.910 | 0.216 |
| HTTP | `200` | `200` |

This is hypothetical data. Read the **milestone deltas** properly:

- A: DNS finish to TCP connect is `450 - 20 = 430 ms`; B is only `19 - 8 = 11 ms`. **The largest divergence occurs during peer connection setup.**
- TLS after TCP on A: `730 - 450 = 280 ms`; on B: `41 - 19 = 22 ms`. This gap likely reflects RTT/path latency or TLS handshake details, not enough yet to blame certificates.
- Wait for first byte after pretransfer: A `900 - 731 = 169 ms`, B `205 - 42 = 163 ms`; quite similar in this example.

**Reasonable next hypothesis:** the VPN/egress path to the peer exhibits high latency or handshake overhead, whereas app response wait did not increase proportionally. Inspect IP/routes, proxies, RTT, packet loss, and pcaps at both ends if repeatable. You cannot yet assert "VPN adds 694 ms" because actual backend path, NAT, load policies, and connection history can still differ.

### When the Timing Table Points Elsewhere

If A and B have nearly equal DNS, TCP, and TLS times, yet A has an abnormally high `time_starttransfer - time_pretransfer`, focus shifts to gateway, queuing, upstream selection, backend load, or request/response transit. Correlate access logs and server timings to separate app processing from network delay.

If `time_total - time_starttransfer` climbs sharply during large downloads, inspect throughput, packet loss, flow control, receive buffers, compression, CDN, and transfer speeds. Slow body download does not mean slow DNS.

## 8. Scenarios for Diagnosing Header and Protocol Faults

### Scenario A: Getting HTTP 301 on the Health URL

```bash
curl -sS -D - -o /dev/null 'http://api.demo.example/health'
```

Suppose the server returns `301` with `Location: https://api.demo.example/health`. That shows the HTTP URL redirects to HTTPS; do not report that the HTTP URL returned business content. Test the HTTPS URL separately and retain both request records if measuring total user experience time.

### Scenario B: HTTPS Works Yet the App Still Returns 403

```bash
curl -sS -D - -o /dev/null \
  -w 'http=%{http_code} tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://api.demo.example/private'
```

Suppose HTTP `403` returns with curl exit code 0. The client received an HTTP response from a component; investigate access permissions, token scopes, WAF, IP allowlists, path/Host, or gateway policies. Running more pings will not explain why an access policy rejected the request.

### Scenario C: Passing `--http2` Yet Receiving HTTP/1.1

Check `curl --version`, `-v`, and `%{http_version}`. The server/proxy may not negotiate ALPN `h2`, or an intermediary does not support it. Compare from two vantage points using the same hostname/IP and proxy policy; if HTTP/2 is required, inspect ingress config and logs. Do not infer a network-path error simply because the request completed over HTTP/1.1.

### Scenario D: DNS Resolves Yet curl Reports Exit 28

Run `curl -v --connect-timeout 3 --max-time 10` and note where it stalls and at what time. If it prints `Trying 198.51.100.20:443...` without connecting, compare routes, proxies, ACLs, and tcpdump SYN/SYN-ACK. If TLS finished and request headers were sent, pivot to gateway/backend. A timeout exit code can arise **at multiple phases** and cannot immediately be blamed on DNS.

## 9. Combining curl with Logs and Packet Analysis When Needed

`curl` cleanly answers "what did the client try and receive?"; when faults lie along multi-hop paths, pair it with evidence at other checkpoints.

```mermaid
flowchart TD
    A[Confirm URL, method, timestamp, and client] --> B[Run curl -v, -D, and -w]
    B --> C{HTTP response received?}
    C -->|No| D[Identify DNS, TCP, TLS, or timeout]
    C -->|Yes| E[Inspect status, headers, request ID]
    D --> F[Correlate DNS, route, proxy, client/server pcap]
    E --> G[Correlate gateway and backend logs]
    F --> H[Find evidence at suspected boundary]
    G --> H
    H --> I[Verify hypothesis and retest]
```

When only `http=000` and client SYN timeouts appear, pcaps and firewall logs help determine whether packets reach the destination. When `HTTP 504` returns with a request ID, gateway logs and upstream timings are the next check. For TLS, inspect chain/hostname, TLS termination logs, and handshake pcaps; HTTPS payloads are encrypted, so pcaps do not replace application logs.

In Wireshark, helpful filters include `tcp.flags.syn == 1`, `tcp.analysis.retransmission`, `tls.handshake`, `http`, or `quic` depending on protocol and decryption availability. Avoid concluding from a single retransmission: capture points can drop packets or NIC offloading can alter how segments look on the host vs. wire.

## 10. Reporting Template and Self-Practice Checklist

The template below fits diagnostic tickets without attaching secrets:

```text
Incident ID:
Timestamp (ISO 8601 + timezone):
Client / network / VPN / proxy:
Endpoint: scheme://host:port/path?query
Method / requested HTTP version / redirect policy:
DNS resolver and A/AAAA; actual peer IP:
curl command (Authorization/cookie/secrets redacted):
curl --version (if features/protocols matter):
Exit code; verbatim stderr error (sensitive data redacted):
HTTP status; actual HTTP version:
Relevant request headers (secrets removed):
Response headers (Location, Retry-After, request ID, ...):
time_namelookup:
time_connect:
time_appconnect:
time_pretransfer:
time_starttransfer:
time_total:
Computed stage deltas and conditions applied:
Control vantage point and matching/differing conditions:
Evidence-backed hypothesis:
Unverified items / logs or pcaps needed:
Retest result after approved change:
```

### Practice 1 — Reading Actual GET Headers

Pick an authorized lab endpoint and compare `curl -I` against `curl -D - -o /dev/null`. Record each method, status, `Content-Type`, `Location` (if any), and explain why the two tests may not produce identical results.

### Practice 2 — Isolating the Slow Stage

Run a `curl -w` measurement as in Section 4 and record the milestone table. Compute `connect - namelookup`, `appconnect - connect`, `starttransfer - pretransfer`, and `total - starttransfer`; state one hypothesis for **the largest phase** and one follow-up test to validate it.

### Practice 3 — Testing HTTP Versions

If the endpoint and curl build support both, measure `--http1.1` and `--http2`. Record the **actual** HTTP version via `%{http_version}`, HTTP status, and timings. Explain why you cannot declare "HTTP/2 is faster" from a single test: results vary with RTT, caches, load, TLS, and connection reuse.

### Practice 4 — Comparing Transport Errors vs. HTTP Errors

In a controlled lab, observe one request returning HTTP `404` and one to an unreachable endpoint. Record `http_code`, curl exit code, and error line. Distinguish which case received an HTTP component's reply and which stopped earlier.

### Practice 5 — Comparing DNS vs. Pinned Target IPs

Given two **valid, authorized** IPs for the same lab service, use `--resolve` to test each individually. Keep the URL hostname intact to preserve SNI/Host. Record outputs and explain why pinning an IP differs from normal DNS/CDN resolution paths.

### Self-Assessment Questions and Answers

1. **Do `time_starttransfer = 0.8` and `time_total = 1.0` mean "the backend took 0.8 seconds"?** No. TTFB starts from request initiation and can include DNS, TCP, TLS, request transmission, proxy, and upstream processing. Subtract earlier milestones and check server logs.
2. **Is `curl` receiving HTTP `500` with exit code 0 contradictory?** No. The transport transfer succeeded even though the application returned 500; to fail on 4xx/5xx, use an appropriate flag like `--fail`.
3. **Why shouldn't `-I` be used to test an API that only accepts GET?** `-I` sends HEAD; servers may treat HEAD differently from GET.
4. **Does `--http2` guarantee an HTTP/2 session?** No. Over HTTPS, inspect ALPN/`%{http_version}` because the server or proxy may decline HTTP/2 negotiation.
5. **Does `-k` help prove a certificate is valid?** No. It disables peer verification and masks trust or hostname issues.
6. **If `http_code=000` appears, should you search HTTP logs or check lower layers first?** Inspect the exit code and verbose output for DNS, TCP, TLS, or timeout; review logs/pcaps at the relevant leg if needed. Never call 000 a server HTTP code.
7. **When using a proxy, is `remote_ip` necessarily the backend IP?** No. It may be the proxy or edge IP connected directly; check proxy/LB logs to identify the upstream.

## 11. Practical Conclusion

A `curl` diagnostic session is valuable when it clearly documents **the exact request**, **actual HTTP/TLS protocol and peer**, **headers/status**, **exit code**, **cumulative timing milestones**, and interpretation boundaries. Hold conditions constant across control points, vary one parameter at a time, and transition from observation to conclusion only with corroborating logs or pcaps. Done this way, curl becomes a reproducible tool for isolating DNS, TCP, TLS, and HTTP faults rather than an evidence-free "does the URL load?" check.
