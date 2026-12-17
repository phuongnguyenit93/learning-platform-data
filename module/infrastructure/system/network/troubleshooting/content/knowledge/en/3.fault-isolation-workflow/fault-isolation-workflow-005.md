# Comparing Name-Based Access Against Direct IP Access While Preserving Protocol Context

## Objectives and Problem to Solve

In fault isolation workflows, a familiar check goes: “Accessing by domain name fails, while using the IP address works; so DNS must be broken?” **That conclusion is often premature.** Switching from a domain name to an IP in the address bar can simultaneously alter the hostname in the URL, the TLS server name, HTTP routing information, certificate validation conditions, cookies, and application behavior. The two tests may therefore be sending requests to **two different logical services**, even though they hit the same IP address.

This lesson belongs to the **Fault Isolation Workflow** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is using controlled measurements to separate DNS, IP path, routing, TCP, TLS, and HTTP faults without guessing configuration changes.

After this lesson, you will be able to:

- Explain the difference between the **hostname in the URL**, **connected IP address**, **TLS SNI**, **certificate name verification**, and **HTTP Host / HTTP/2 `:authority`**.
- Use `curl --resolve` or `curl --connect-to` to test a specific IP **while preserving hostname context**.
- Compare results across different machines, networks, IPv4/IPv6 stacks, and destination addresses using reproducible tests.
- Tell when results point to DNS vs TCP/TLS/HTTP or reverse proxy/CDN, and identify what evidence is still missing before asserting a root cause.

> **Core rule:** To test “the same application but connecting to a different IP,” keep the URL and logical hostname unchanged and vary only the **connection IP**. Do not treat `https://domain-name` and `https://ip-address` as equivalent HTTPS tests.

## 1. When You Type a URL, What Does the Client Actually Do?

Suppose an application is accessed via `https://app.example.com/login` and DNS at measurement time returns `203.0.113.10`. This IP belongs to a documentation range and is **not a real server**. A typical HTTPS session goes through these steps:

1. **Normalize the URL:** The client extracts scheme `https`, hostname `app.example.com`, default port `443`, path `/login`, and query parameters.
2. **Determine the target IP:** The domain is looked up via client/environment mechanisms: OS DNS, cache, hosts file, browser DNS-over-HTTPS (DoH), proxy, or other app resolvers. Results may contain multiple A/AAAA addresses.
3. **Establish the transport path:** The client chooses an IP, routes via an interface/gateway, and opens TCP to port 443; for HTTP/3, transport may use QUIC over UDP 443.
4. **TLS handshake:** In standard HTTPS over TCP, the client sends **SNI** matching hostname `app.example.com` (aside from exceptions like proxies or special TLS setups). The server selects the matching config/certificate; the client validates that the certificate is valid and issued for the requested name.
5. **Send HTTP:** HTTP/1.1 requests carry `Host: app.example.com`; HTTP/2 uses the `:authority: app.example.com` pseudo-header. A reverse proxy can route by this name, path, method, headers, and cookies.
6. **Application processing:** The backend may redirect to a login domain, verify cookies belong to the right domain, enforce authorization, return HTML, or invoke downstream APIs.

~~~text
URL: https://app.example.com/login
  ├─ logical hostname: app.example.com
  ├─ DNS / cache / proxy  ──► connection IP: 203.0.113.10
  ├─ transport: TCP 443 (HTTPS/1.1 or HTTPS/2)
  ├─ TLS SNI: app.example.com
  ├─ certificate verified for: app.example.com
  ├─ HTTP Host / :authority: app.example.com
  └─ path + method + headers + cookies: /login + ...
~~~

A single IP address can serve **many hostnames** behind the same load balancer, ingress, reverse proxy, or CDN. Thus, an IP is only a network-layer connection target; it is insufficient to identify the logical application a user intends to reach.

### Clearly Distinguish Each Name and Address

| Component | Example when accessed by name | Role in fault isolation |
| --- | --- | --- |
| Hostname in URL | `app.example.com` | Defines logical destination, browser policies, cookies, and name verified in certificate |
| Connection IP | `203.0.113.10` | Defines network-layer TCP/UDP destination and routing path |
| TLS SNI | `app.example.com` | Helps TLS endpoint select virtual host/certificate; may affect access policy |
| Name verified in TLS | `app.example.com` | Checked against certificate SANs and trust chain |
| HTTP/1.1 `Host` | `app.example.com` | Selects virtual host and HTTP route after TLS succeeds |
| HTTP/2 `:authority` | `app.example.com` | Carries authority info for HTTP/2 requests |
| Path, method, query | `GET /login` | Can select different backends/handlers even with identical name and IP |

**Be careful with the word “Host”:** `Host` is an HTTP header; **SNI** is TLS metadata sent before HTTP starts. Changing the HTTP header does not automatically change SNI or the name verified in the certificate.

## 2. Why Opening the IP Directly Can Yield Misleading Results

Consider four ways of calling the same HTTPS application URL:

| Test | Actual IP connected | TLS SNI and cert checked against | HTTP authority | Preserves hostname context? |
| --- | --- | --- | --- | --- |
| `https://app.example.com/login` | Current DNS/proxy result | `app.example.com` | `app.example.com` | Yes |
| `https://203.0.113.10/login` | `203.0.113.10` | Name in URL is an **IP**; SNI hostname may not be sent | `203.0.113.10` | **No** |
| IP URL with `Host: app.example.com` | `203.0.113.10` | Client-side check still uses **IP in URL**; adding Host does not fix SNI/cert verify | May be `app.example.com` | **Insufficient** |
| Hostname URL with `--resolve app.example.com:443:203.0.113.10` | Forces test to `203.0.113.10` for exact host/port | `app.example.com` | `app.example.com` | **Yes**, when direct and other settings stay constant |

For example, if you run:

~~~bash
curl https://203.0.113.10/login
~~~

the server may return a certificate issued for `app.example.com` without the IP in its SAN; curl then reports a **certificate name mismatch error**. That is valid security behavior, not evidence that domain-based HTTPS is broken. If the server uses SNI to pick the app, direct IP access may return a default site, 404, 421 (Misdirected Request), 403, or another tenant’s content.

Adding `-H 'Host: app.example.com'` to an IP URL still fails to make the tests equivalent because TLS happens **before** HTTP. Depending on HTTP version, curl may translate a custom Host into `:authority`, yet the name in the URL used for TLS verification remains the IP. Likewise, never pass `-k` or `--insecure` to skip certificate verification and declare the service “fine”: that test removes an essential condition of real access.

**For unencrypted HTTP** (`http://`), there is no TLS/SNI, yet HTTP Host, port, redirects, cookies, and virtual hosts can still differ. **For HTTPS**, keep both TLS and HTTP consistent.

## 3. The Right Way: Keep Hostname in URL, Vary Only the Connection IP

### 3.1. Establish a Name-Based Baseline

First, agree on an **authorized test endpoint**, such as `https://app.example.com/health` if the system actually exposes that path. The IPs `203.0.113.10` and `203.0.113.11` below are purely illustrative; replace them with valid IPs from the environment under investigation. Never send side-effecting business requests without authorization.

Linux/macOS:

~~~bash
# Observe A, AAAA, and CNAME chain from the resolver dig uses.
dig +noall +answer app.example.com A
dig +noall +answer app.example.com AAAA

# Baseline: URL and hostname via curl's normal access path.
curl -sS -o /dev/null \
  -w 'code=%{http_code} ip=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  --connect-timeout 4 --max-time 15 \
  https://app.example.com/health
~~~

Windows PowerShell:

~~~powershell
# Resolver, A/AAAA, and local DNS configuration.
Get-DnsClientServerAddress
Resolve-DnsName app.example.com -Type A
Resolve-DnsName app.example.com -Type AAAA

# Call curl.exe explicitly to avoid the legacy Windows PowerShell alias.
curl.exe -sS -o NUL -w 'code=%{http_code} ip=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' --connect-timeout 4 --max-time 15 https://app.example.com/health
~~~

Read **curl’s exit code**, stderr messages, and printed metrics together. `code=000` only indicates no valid HTTP status code was received; it does **not** pinpoint DNS, TCP, or TLS by itself. `time_namelookup`, `time_connect`, `time_appconnect`, and `time_total` are **cumulative timestamps** from invocation start; do not read them as independent per-layer latencies.

Note that `dig` and `Resolve-DnsName` do not always use the exact same resolution mechanism as a browser: browsers may use DoH, private caches, hosts files, proxies, or network policies. If outcomes differ from the browser, inspect the actual resolution path of the **failing application**.

### 3.2. Pin an IP Using `curl --resolve`

~~~bash
# Same URL, same hostname in TLS and HTTP; test only IP .10.
curl -sS -o /dev/null \
  -w 'code=%{http_code} ip=%{remote_ip} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  --connect-timeout 4 --max-time 15 \
  --resolve 'app.example.com:443:203.0.113.10' \
  https://app.example.com/health

# Compare against IP .11 also serving the same hostname.
curl -sS -o /dev/null \
  -w 'code=%{http_code} ip=%{remote_ip} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  --connect-timeout 4 --max-time 15 \
  --resolve 'app.example.com:443:203.0.113.11' \
  https://app.example.com/health
~~~

PowerShell uses equivalent syntax, substituting `curl.exe` for `curl`; you can keep `--resolve 'app.example.com:443:203.0.113.10'`. The `--resolve` flag instructs curl to use a **hostname:port → IP** mapping for this test run while keeping the **URL as** `https://app.example.com/health`. Curl therefore continues sending the proper logical name to TLS and HTTP while validating the certificate against the right hostname.

For IPv6, bracket the address in the mapping syntax:

~~~bash
curl --resolve 'app.example.com:443:[2001:db8::10]' https://app.example.com/health
~~~

`2001:db8::/32` is also a documentation range. If you suspect the IPv6 path, run `curl -4` and `curl -6` separately with the hostname URL first, then use `--resolve` with an address from the matching IP family. Differing results between those two runs can come from DNS, routing, or a service configured on only one IP family.

**Important limitation:** When curl uses an **HTTP/HTTPS proxy**, hostname resolution and target connection may be performed by the proxy. Therefore, `--resolve` on the workstation **does not guarantee** the proxy connects to the pinned IP. Check proxy settings, CONNECT handling, and proxy logs; if policy allows, test a direct path via `--noproxy '*'` and note explicitly that it represents **a different measurement condition**. Never secretly bypass a proxy or change routes/policies just to produce clean results.

### 3.3. When to Use `--connect-to`?

The command below keeps the logical URL `app.example.com` while connecting to a **specified destination address and port**:

~~~bash
curl -sS -o /dev/null \
  -w 'code=%{http_code} ip=%{remote_ip} total=%{time_total}\n' \
  --connect-timeout 4 --max-time 15 \
  --connect-to 'app.example.com:443:203.0.113.10:443' \
  https://app.example.com/health
~~~

`--connect-to` changes the **connection target**, while the URL hostname still drives SNI, certificate validation, and HTTP authority. Unlike `--resolve`, it can redirect to a **different target hostname or port** (when doing so, document the changed condition explicitly); if the target is another hostname, curl may resolve that target name. When the goal is solely comparing IPs for the same hostname/port, `--resolve` is usually easier to read and evaluate.

### 3.4. Separate TLS Verification When Needed

On an environment with OpenSSL installed:

~~~bash
# Test TCP/TLS path to a specific IP, explicitly sending SNI
# and verifying the certificate against the logical hostname.
openssl s_client \
  -connect 203.0.113.10:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error -brief </dev/null
~~~

If the TLS handshake succeeds, you have evidence for **TCP/TLS and the certificate with that specified SNI** from that vantage point; the test still **has not sent an application HTTP request**, so it does not prove `/login` or `/health` works. You can use Wireshark or tcpdump at an authorized observation point to distinguish connection failures, TLS alerts, and reset connections; TLS encryption prevents viewing HTTP content without authorized, proper decryption mechanisms.

## 4. Keeping the Entire Test Context Consistent

When comparing “by name” vs “pinned IP,” check off this table:

| Condition | How to keep consistent | Common mistakes |
| --- | --- | --- |
| Scheme and port | `https://...:443` on both sides | Comparing `http://IP` with `https://domain` |
| Logical hostname and SNI | Use hostname URL and `--resolve` | Typing IP in address bar and only changing Host header |
| TLS trust and certificate | Never disable verify; inspect SAN, CA, clock, and SNI | Using `-k` as a “passing control” |
| HTTP version/ALPN | Keep default on both tests; if forcing `--http1.1`, force on both | Comparing one HTTP/1.1 run with HTTP/2 or HTTP/3 |
| URL and action | Same path, query, method, body, and expectations | Comparing home page 200 with login API 401 |
| Identity and session | Same account, policy, appropriate cookies/tokens; safe test data | Logged in on one run, logged out on the other |
| Device/network | Same machine, VPN, proxy, route, IPv4/IPv6, and close timestamps | Switching networks while switching destination |
| Redirects | Record 301/302/307/308 and redirect target | Blindly following redirects to another host and crediting the first IP |
| IP/CDN/LB | Record actual connected IP/port, edge/region if known | Pinning an old IP after CDN DNS changed |
| Outcome | Record exit code, stderr, HTTP status, timings, and business result | Looking only at “Connected” or HTTP 200 |

In particular, `curl -I` typically sends **HEAD**; a system may reject or process HEAD differently from GET. Never use HEAD results to represent user GET/POST actions. When reproducing POST, use only authorized test endpoints and payloads; never repeat commands that create orders, transfer funds, or mutate data.

For HTTPS behind proxies or CDNs, routing layers may also depend on **SNI, ALPN, Host, path, WAF policies, region, and source IP**. Changing even one layer can alter the meaning of your control.

## 5. Interpreting Results in Pairs, Not from One Isolated Command

Suppose three tests are:

- **N:** normal hostname URL, following curl’s real DNS/connection config.
- **P1:** same hostname URL, pinned to IP `203.0.113.10` via `--resolve`.
- **P2:** same hostname URL, pinned to IP `203.0.113.11` via `--resolve`.

| Outcome | Evidenced assessment | What to verify next |
| --- | --- | --- |
| N fails name resolution; P1/P2 return expected HTTP | Suspect client name-resolution path or DNS cache/policy | Actual resolver, A/AAAA/CNAME, hosts, DoH, proxy, timeouts, DNS logs |
| N fails; P1 works; P2 fails | One IP/edge/backend may be unhealthy, or DNS returned/picked an unhealthy path | Which IP N actually hit, per-edge health, TLS/HTTP, routes, geography |
| N and P1/P2 all fail to establish TCP | Cannot blame DNS alone; may be route, ACL, firewall, proxy, or closed port | TCP timeout/refused, gateway, packet capture, test from another network |
| N and P1/P2 complete TCP but fail TLS | Focus on SNI, certificate chain/name, TLS version, TLS-inspecting proxy, clock | Cert error/TLS alert, endpoint config, results from working vantage point |
| N works; P1 fails | IP P1 may no longer serve hostname, be unreachable from this network, or be policy-blocked | Does current DNS still return P1, does IP still belong to service, source IP/region |
| N and P1/P2 return HTTP 200, yet business flow fails | Network path for test endpoint may be healthy; fault is in API, auth, data, or frontend | Same endpoint/method, request ID logs, app console, and secondary requests |
| IP URL returns 200, domain URL fails | Unclassified: the two URLs may hit two different virtual hosts | Repeat with `--resolve`; compare SNI, cert, Host/:authority, URL, and redirects |

**True DNS observation:** If N fails at resolution while P1 succeeds over the same network path, you have a strong DNS hypothesis—but still confirm **the resolution mechanism the real application uses** and the impact scope. If N resolves successfully yet connects to a different IP than P1, the difference may lie in A/AAAA records, CDN, or that address’s backend, rather than a DNS query failure itself.

**Watch out for load balancing:** Resolvers can return multiple IPs over time; one successful N run does not guarantee subsequent requests pick the same IP. Record `remote_ip` and repeat sufficiently within the fault window. Across multiple measurement sources, compare closely in time; DNS, CDNs, and proxies can shift between calls.

## 6. Practical Example: One CDN Address with a TLS Error

**Hypothetical context:** Users at branch A report `https://app.example.com/login` intermittently shows a certificate error. At the same hour, other machines connect fine. An engineer records:

| Test | Observation |
| --- | --- |
| DNS at branch A | Returns two A records `203.0.113.10` and `203.0.113.11` (illustrative IPs) |
| N, domain access | Sometimes connects to `.10` and succeeds; sometimes connects to `.11` and reports cert name mismatch |
| P1, `--resolve ...:203.0.113.10` | TLS and HTTP for the right hostname succeed |
| P2, `--resolve ...:203.0.113.11` | TCP succeeds; TLS returns a certificate not matching `app.example.com` |
| `https://203.0.113.11/login` with `-k` | Returns HTTP 200 of default site; not proof of the right app |

**Interpretation:** The issue likely sits in **TLS/SNI/certificate config or routing on edge `.11`**, failing a subset of domain-based connections. This is not evidence of a broken DNS resolver: the resolver returned an address within the published pool, while that endpoint appears misconfigured. Check whether `.11` is actively published for the service, CDN/ingress SNI policies, edge certificate deployment, deploy timestamps, and connection verification logs.

**Verification plan:** Keep `https://app.example.com/login`, measure P1/P2 from at least two networks, and log the exact TLS error. Correlate with CDN/ingress metrics per edge or certificate rollout. To mitigate impact, the service-owning team can drain the unhealthy edge from load balancing per procedure; **do not** edit hosts files, disable TLS verification, or pin IPs broadly as a permanent workaround.

A ticket-ready statement:

> At 10:20 UTC+7, domain access to `app.example.com` failed intermittently at branch A. Holding URL/SNI/Host constant and pinning destinations, IP `.10` completed TLS while IP `.11` failed with certificate name mismatch. Priority suspect: TLS configuration on one edge within the service’s IP pool. Scope across other users/regions and cause of config change are not yet confirmed; checking CDN/ingress and that edge’s certificate.

### Variant: Internal DNS Actually Is the Problem

If `Resolve-DnsName app.example.com` at the failing branch returns timeout/SERVFAIL while other sites resolve cleanly—and on that same branch network, `curl --resolve` to a valid serving IP succeeds—the evidence strongly points to **name resolution**. Then inspect the DNS server used by the machine, forwarders, route to resolver, split-horizon DNS, ACLs, and error timing. Never switch unilaterally to a public DNS server, as that can break internal resolution or violate access policy.

## 7. Common Cases That Cause Confusion

### Reverse Proxies and Multiple Virtual Hosts

One ingress can serve `api.example.com`, `app.example.com`, and `admin.example.com` on the same IP. Changing the URL name can change both SNI and Host, causing the ingress to select a different service. Even if both return HTTP 200, they may be **two completely different applications**. When comparing results, check hostname, endpoint, request ID, and actual upstream.

### Redirects, OAuth/SSO, and Cookies

An app may 302-redirect to `login.example.com` and then call back to `app.example.com`. Domain-scoped cookies, Secure/SameSite flags, and OAuth/SSO redirect URIs depend on hostname; direct IP access breaks this flow even when TLS/TCP works. `--resolve` applies only to the **declared hostname and port**; if following redirects to another hostname, test the new hostname’s path separately. Do not treat a loading login page as proof login succeeded.

### Proxies, VPNs, DNS-over-HTTPS, and Caches

An application might delegate DNS lookup to a proxy instead of resolving locally; browsers may use DoH while `dig` queries corporate DNS; VPNs may push custom resolvers and routes. Therefore, when CLI and browser disagree, document **which client, via which proxy/VPN, which resolver, and which actual IP was connected**. Check proxy logs or destination-side telemetry when the workstation does not expose the final IP.

### IPv4/IPv6 and Path Selection

A hostname may publish both A and AAAA records. Clients may prefer IPv6 or race both IP families. If IPv6 is misrouted, one group of machines fails while others on IPv4 work normally. Compare `curl -4` and `curl -6`, matching routes/interfaces, and connected IPs; avoid deleting AAAA records or disabling IPv6 by guesswork.

### HTTP/3 and TLS over QUIC

HTTPS over HTTP/3 runs on **QUIC/UDP 443**, so `Test-NetConnection -Port 443` testing TCP reflects only **TCP** reachability and does not verify HTTP/3. If the browser uses HTTP/3 while curl measures HTTP/2 over TCP, those are two different transports. Identify the actual protocol in use, compare over matching transports, or explicitly document differing test conditions.

### CDNs, WAFs, and Source-IP-Based Policies

Changing networks or VPNs can hit a different CDN edge or a WAF applying policies by source IP, ASN, or geography. Even a DNS-published IP may only accept traffic and policies for a specific region. Pinning it from another network might not reproduce the production path. Record origin, region/edge, and relevant policies before concluding.

## 8. Evidence Recording and Handover Workflow

Follow in order:

1. **Frame the symptom** with a concrete URL, scheme, port, path, method, business action, and timestamp.
2. **Collect baseline N:** observe the client’s real DNS, IPv4/IPv6, proxy/VPN, connected IP, curl/browser error, HTTP status, and TLS if applicable.
3. **Pick valid control IPs:** use only IPs confirmed to belong to the service, sourced from DNS/telemetry or operations; record source and retrieval time.
4. **Preserve hostname and pin each IP:** run `--resolve` against the original URL; record exit code, certificate, SNI, HTTP status, and expected action.
5. **Test from an independent working vantage point:** same hostname, same target IP, closest possible time; isolate client/network/edge differences.
6. **Correlate logs and packets:** DNS query/response, TCP SYN–SYN/ACK/reset or timeout, TLS alert, HTTP status, request ID, trace ID, upstream/edge. Gather data only within authorized scope.
7. **Write a conditional conclusion:** current fault layer, scope, control results, untested factors, and next measurement; update as new evidence arrives.

Ticket recording template:

~~~text
Time/timezone: ...
App/URL/method/action: ...
Client, device, network, VPN/proxy: ...
Resolver and A/AAAA at measurement time: ...
N (normal hostname): actual connected IP / exit code / DNS / TCP / TLS / HTTP
P1 (--resolve to IP 1): IP / exit code / TLS / HTTP / action
P2 (--resolve to IP 2): IP / exit code / TLS / HTTP / action
Working control point: ...
Error code/log/trace ID (sensitive data redacted): ...
Provisionally confirmed scope and confidence: ...
Primary hypothesis; unverified items: ...
Owner and next check: ...
~~~

Never attach cookies, Authorization headers, access tokens, passwords, MFA codes, or sensitive payloads. If verbose curl output is required, filter out headers/URLs holding credentials before sharing logs.

## 9. Self-Check

**Question 1.** `curl https://app.example.com/` succeeds, while `curl https://203.0.113.10/` reports `SSL: certificate subject name does not match`. Is that enough evidence to conclude the IP is broken?

**Answer:** No. The IP URL makes TLS validate the certificate against the IP rather than the hostname; test `curl --resolve 'app.example.com:443:203.0.113.10' https://app.example.com/` while keeping network/proxy conditions identical.

**Question 2.** `--resolve` to IP A succeeds, while IP B returns HTTP 503; DNS returns both A and B. What is the next step?

**Answer:** Record which IP N actually picks, repeat testing B from another vantage point, and inspect logs/health for the backend, load balancer, or CDN. Evidence leans toward one faulty destination branch; it is not yet enough to blame the resolver.

**Question 3.** Running `curl --resolve` on a workstation does not change the IP the proxy connects to. Why?

**Answer:** The proxy may perform its own hostname resolution and open the destination connection itself. Determine proxy/CONNECT behavior, inspect proxy logs, and compare a direct path only when policy permits.

**Question 4.** `Test-NetConnection app.example.com -Port 443` succeeds, yet the browser fails when using HTTP/3. Is that a contradiction?

**Answer:** No. The command tests TCP 443; HTTP/3 runs on QUIC/UDP 443. Measure the right transport and verify which protocol the browser is using.

**Final practice exercise:** Given two IPs for an authorized test hostname, build a table recording baseline, `--resolve` to each IP, HTTP status, TLS verification outcome, actual connected IP, and failing layer if unsuccessful. Write a conclusion in at most three sentences stating **what was observed**, **what is inferred**, and **what remains unverified**. A good comparison always keeps protocol context tight enough that results reflect the exact variable you want to isolate.
