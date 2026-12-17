# Checking Egress Policies, Mandatory Proxies, and Destination Access Restrictions

Application A on a corporate network reaches a partner API from a laptop, yet the same URL from a worker host reports `Connection timed out`. On the laptop, an operator runs `curl` and receives HTTP 200. On the worker host, `curl` finds no path to the Internet. Checking logs, the security team confirms the network permits HTTP/HTTPS traffic **only through a designated proxy**, while direct connections from the worker subnet are blocked by egress policy. Another team tests `--noproxy`, sees worse failures, and hastily concludes the proxy is broken.

The question to answer is not "is port 443 open?", but rather: **where does the request originate, which egress path must it take, which proxy is mandatory, at which layer is enforcement occurring, which policy applies to the destination, and what does evidence at each boundary show?** A network may allow TCP/443 to a proxy while denying direct TCP/443 to the API, block DNS outside internal resolvers, restrict hostnames/methods/paths, or permit only a specific service identity to access approved destinations.

This lesson belongs to the **Firewall and Policies** chapter of the `NETWORK_TROUBLESHOOTING` module. Following module methodology, we diagnose from symptoms and scope of impact down through DNS, IP, routing, TCP, TLS, and HTTP; using tests, packet captures, and logs to **isolate evidence-based causes** without modifying firewalls, disabling proxies, or loosening allowlists on guesswork.

## Learning Objectives

You will be able to:

1. Distinguish **egress policies** from inbound firewalls, routing, NAT, DNS, forward proxies, service mesh egress, and destination access controls.
2. Build accurate diagrams for direct requests versus mandatory-proxy requests; identify which IP/port, hostname/SNI, and identity each policy sees.
3. Classify outcomes: DNS failure, TCP timeout/refused, proxy `407`/`403`, CONNECT tunnel succeeding while TLS fails, HTTP/gRPC denials, and upstream timeouts.
4. Use read-only tools like `curl`, `ip route get`, `ss`, `nft`/`iptables`, `tcpdump`, proxy observation commands, and Kubernetes/cloud telemetry.
5. Inspect policies by **source identity**, subnet, namespace/workload, destination IP/FQDN, protocol/port, proxy route, and timestamp.
6. Design controlled comparisons when suspecting mandatory proxies, split DNS, HTTPS inspection, NAT egress IPs, firewall state, UDP/QUIC, or destination permissions.
7. Write incident reports with enough evidence for network/security, proxy, and application owners to scope policy changes accurately.
8. Verify post-fix behavior without disabling security controls or over-widening access scopes.

> **Operational Principle:** Hostnames `api.partner.example`, `proxy.corp.example`, `repo.corp.example` and ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` are illustrative only; they are not real endpoints. Connection commands require authorization in the test environment. Evaluate direct/proxy-bypass paths only if permitted by the policy owner. Never use external VPNs, public proxies, tunneling, certificate bypasses, or DNS changes to circumvent security controls.

---

## 1. Understanding “Egress” and Administrative Boundaries

**Egress** is traffic exiting a system, workload, subnet, network, or trust zone toward a destination. An HTTP request from an internal service can traverse multiple boundaries:

```text
[Application / container / worker host]
             |
             | Application policy: URL, proxy mode, token, timeout
             v
[Host OS, resolver, routing, host firewall]
             |
             | Source IP, interface, namespace, DNS resolver
             v
[Subnet / Kubernetes CNI / cloud security boundary]
             |
             | NetworkPolicy, SG/NACL, egress ACL, route table
             v
[Corporate egress gateway / NAT / forward proxy]
             |
             | Source NAT, proxy authentication, CONNECT/FQDN policy
             v
[WAN / Internet / partner]
             |
             | Destination firewall, WAF, TLS/mTLS, HTTP authorization
             v
[API or gRPC backend]
```

Not every environment has every layer. In Kubernetes with a mesh egress gateway, the app's TCP session may terminate at a sidecar, which opens a new session to the proxy. For cloud workloads, subnet routes may point to a NAT gateway and a service firewall. On laptops, browsers may use PAC/WPAD while CLI `curl` uses different environment variables.

### 1.1. Egress Firewalls Are More Than Opening Port 443

A policy can be defined across many fields:

| Control Dimension | Example | What to Verify |
|---|---|---|
| Source IP/prefix | `10.20.4.0/24` | Actual source IP at hook; did NAT or VPN alter it? |
| Source identity | User, service account, workload label | Is the policy identity-based or IP-based? |
| Destination IP/CIDR | `203.0.113.50/32` | Does DNS have multiple A/AAAA records; does CDN rotate IPs? |
| Destination hostname/FQDN | `api.partner.example` | Is FQDN checked via DNS, SNI, or proxy HTTP request? |
| Protocol | TCP, UDP, ICMP | TCP/443 success does not prove UDP/443 |
| Destination port | 443, 8443, 53 | Proxy TCP/8443 differs from origin TCP/443 |
| Direction/state | NEW, ESTABLISHED, RELATED | Are replies permitted by state? |
| Time/rate | Business hours, quota/pps | Do errors happen only during certain hours or load? |
| Action | ALLOW, DROP, REJECT, LOG, redirect-to-proxy | At which stage are counters/logs recorded? |
| Additional inspection | SNI, URL path, HTTP method, TLS identity | L3 firewalls lack native visibility into HTTP fields |

**Never assume** an IP-based network ACL can accurately filter individual URL paths. Hostname/path controls usually require proxies or protocol-aware L7 gateways; with encrypted TLS, middleboxes face visibility and policy limits.

### 1.2. Separating Causes by Layer

- **DNS:** name fails to resolve or returns a different IP inside VPN; possibly resolver policy.
- **Routing:** no path to proxy/origin or wrong egress interface chosen.
- **Host/network firewall:** blocks outbound sockets, blocks return paths, or rate-limits.
- **NAT/conntrack:** wrong public source, exhausted state/ports, expired idle mapping.
- **Forward proxy:** mandatory usage, authentication failure, or unauthorized CONNECT/hostname.
- **TLS/mTLS:** invalid certificate/CA/SNI or client identity on that session.
- **HTTP/gRPC:** route, token/scope, URL, HTTP status, or `grpc-status` denied.
- **Destination security:** public egress IP allowlist, WAF, API gateway policy, or upstream backend.

`Connection timed out` alone never tells you which layer failed. Observe the **last step that succeeded** and the next boundary.

## 2. Two Diagrams That Must Be Distinguished: Direct vs. Proxy

### 2.1. Direct Access Path

```text
Client 10.20.4.18:53142
  |
  | DNS api.partner.example -> 203.0.113.50
  | TCP SYN dst=203.0.113.50:443
  v
Host firewall -> subnet ACL -> egress NAT
  |
  | SNAT 10.20.4.18:53142 -> 198.51.100.10:45001
  v
Partner firewall / API 203.0.113.50:443
  |
  | HTTPS/TLS, HTTP route/auth
  v
Response
```

Here, client/subnet firewalls can match private sources, while the destination firewall sees public egress source `198.51.100.10`. If the app uses QUIC HTTP/3 directly, transport may be **UDP/443** instead of TCP/443.

### 2.2. Path Through a Forward Proxy

```text
Client 10.20.4.18
  |
  | TCP -> proxy.corp.example:8080
  | HTTP CONNECT api.partner.example:443
  v
Corporate forward proxy 10.30.0.8
  |
  | Proxy checks caller identity + requested destination
  | Proxy DNS resolves api.partner.example -> 203.0.113.50
  | Creates separate upstream TCP connection
  v
Corporate NAT / Internet
  |
  | Source public could be 198.51.100.20
  v
Partner API 203.0.113.50:443
```

**Two independent TCP sessions** can exist: client→proxy and proxy→origin. With an HTTPS proxy, an additional TLS layer protects the client→proxy hop. In standard CONNECT tunneling, after the proxy returns `200 Connection Established`, the client establishes TLS to the origin inside the tunnel. If the proxy performs policy-mandated TLS inspection, certificate/trust chains and traffic visibility differ further.

**Important consequence:** `curl --resolve api.partner.example:443:203.0.113.50` on the client does not guarantee the **proxy** uses that IP, because the proxy may resolve the hostname independently on its upstream leg.

### 2.3. Which Addresses Appear at Each Hop?

| Log Location | Possible Source Seen | Possible Destination Seen |
|---|---|---|
| Client socket | `10.20.4.18` | Proxy IP if proxied; origin IP if direct |
| Client host firewall | Private IP on local hop | Proxy or origin |
| Corporate proxy access log | Client source and proxy auth identity | CONNECT authority/hostname and upstream |
| NAT/egress firewall | Translated proxy or client source | Actual IP chosen by device/route |
| Partner firewall | Public egress NAT IP | API VIP |
| Partner HTTP log | Proxy/LB/NAT peer IP | Host/path/request ID |
| App log | Authenticated user/service identity | Method/resource/result |

Never use an IP from proxy access logs to assume the destination API sees that exact IP; NAT, load balancers, double NAT, or multiple egress pools may intervene.

## 3. Firewall DROP/REJECT vs. Proxy 403/407

An "unable to reach" symptom can produce very different traces:

| Observation | Priority Layer to Check | Evidence to Find |
|---|---|---|
| DNS `Could not resolve host` | Resolver / split DNS / DNS policy | DNS server used, answer, records, search domains |
| Repeated TCP SYNs, no SYN-ACK/RST | Route, DROP, asymmetric path, endpoint down | Captures at source, proxy/origin, ACL/hit counters |
| TCP SYN receives immediate RST | Closed listener, REJECT tcp-reset, or middlebox | RST source IP, two-sided captures, rule logs |
| TCP to proxy opens, CONNECT returns **407** | Proxy authentication | Proxy auth realm, account/service identity, policy logs |
| CONNECT returns **403** | Proxy destination policy or proxy HTTP auth | Proxy log reason/rule/CONNECT hostname |
| CONNECT returns **200**, origin TLS fails | TLS to origin / inspection / SNI / CA / mTLS | Certificate chain, alerts, proxy inspection mode |
| HTTP to origin returns **403** | API/WAF/authorization/destination allowlist | Request ID, peer public IP, origin access logs |
| HTTP **502/503/504** from proxy/gateway | Upstream connect/TLS/read timeout/backend | Proxy upstream log, resolved IP, request path, timeout |
| TCP/443 healthy, HTTP/3-only times out | UDP/QUIC path / HTTP/3 endpoint | QUIC client, UDP captures, UDP/443 policy |
| Works under low load, fails at peak hours | Rate-limiting, state capacity, proxy quota | Drop counters, sessions, per-user rates, 5xx |
| Only one namespace/pod fails | CNI/NetworkPolicy/service account/sidecar | Pod selector, policies, proxy injection, namespace |

**Proxy HTTP 403 differs from destination API HTTP 403.** Identify which component emitted the response: did the proxy deny before CONNECT, or did the origin/gateway deny after TLS? Check `Via`/proxy error pages, access logs, and request IDs rather than looking only at code 403.

### 3.1. DROP and REJECT Differ

- **DROP:** packet is discarded with no active policy reply; client usually sees timeouts/retransmits.
- **REJECT:** device replies with an ICMP error or TCP reset per configuration; client may report refused/host prohibited.
- **LOG then ACCEPT/DROP:** logging merely records the event at that point and may not reflect the **final outcome** if later hooks/chains keep processing.

Never declare a firewall the culprit just because it is the nearest device. Inspect **rule ID, direction, protocol, action, counters, packets**, and policy structure.

### 3.2. Return-Path State

On stateful firewalls, an egress rule permitting `NEW` can auto-permit `ESTABLISHED/RELATED` replies depending on implementation. On stateless ACLs/NACLs, examine **both outbound and inbound**, including ephemeral destination ports on reply packets.

If SYN leaves the client yet SYN-ACK never returns, do not open inbound TCP/443 on the client machine: replies return to the **client's ephemeral port**, not destination port 443. Check return policies against the real tuple.

## 4. Understanding Mandatory Proxies as an Architectural Policy

When an enterprise mandates that all web access pass through a proxy:

- Direct traffic to the Internet may be DROPPED at the subnet/firewall, even for the same TCP/443 target.
- The proxy can check **user/service identity**, hostname/CONNECT port, URL category, policies, quotas, and audit logs.
- The proxy may require its own authentication, completely independent of the origin API's bearer token.
- The proxy may use separate DNS, a different public egress IP, different routes, and a different trust store.
- Not all applications automatically honor system proxies; configure each runtime per policy.
- Some applications do not support HTTP proxies for non-HTTP/gRPC/QUIC traffic the way browsers do; verify product capabilities.

**Direct access failing in a mandatory-proxy environment can be working as designed**, not a bug needing an "open firewall." To restore the application, configure the right proxy and identity, or request a policy exception through formal channels.

### 4.1. Common Proxy Configuration Sources

| Source | Example | Common Pitfall |
|---|---|---|
| Process environment variables | `https_proxy`, `HTTP_PROXY`, `NO_PROXY` | Different processes have different env; interactive shell differs from systemd service |
| System proxy | Windows Settings, macOS network service | `curl`/runtimes may ignore some browser settings |
| PAC/WPAD | Script picking PROXY or DIRECT per URL | `curl` usually does not execute PAC scripts like browsers |
| Library config | Java JVM properties, Python requests settings, Node agent | Inspect the **runtime's actual config** |
| App-specific config | `proxyUrl` in service config | May override env/system proxies |
| Mesh/sidecar | Transparent interception / egress gateway | App sockets may not see traditional proxy config |
| Network enforcement | Egress ACL allows only proxy subnet/port | App doesn't need to say "proxy required" to prove enforcement |

### 4.2. NO_PROXY Is an Exception That Must Be Verified

`NO_PROXY`/`no_proxy` specifies hostnames/domains/IPs that some clients **do not** route through the proxy. Syntax and support for CIDR/wildcards/ports can **vary across runtimes and versions**. A string like `.corp.example` matches names according to client-specific rules, with no universal semantics across languages.

Typical discrepancies:

- App sets an overly broad `NO_PROXY=*`, bypassing the mandatory proxy.
- App lacks a bypass for an internal service reachable only over private networking.
- One `curl` version parses CIDR patterns while another runtime does not.
- IPv6 literals or trailing-dot hostnames alter matching.
- Running service does not pick up new env vars even though a login shell has them.

**Never alter NO_PROXY to bypass controls.** Read official policy, check approved exception scopes, and verify whether the real client traverses the proxy.

### 4.3. Browsers and curl Do Not Default to the Same Path

Browsers can use system/PAC proxies, DoH, Alt-Svc/HTTP/3 fallbacks, and cookies/sessions; `curl` uses its own flags and process environment. If a browser returns 200 while `curl` times out, compare **request paths** before claiming `curl` is broken or a firewall is blocking.

## 5. Creating Baseline Tests Without Weakening Security

### 5.1. Record Tools and Exact URL

```bash
# Inspect HTTP/2, HTTP/3, TLS backend, and version support
curl -V

# Bounded GET test without disabling TLS verification
curl -v \
  --connect-timeout 3 --max-time 12 \
  -o /dev/null \
  -w 'ip=%{remote_ip} code=%{http_code} version=%{http_version} total=%{time_total}\n' \
  https://api.partner.example/health
```

In Windows PowerShell, use `curl.exe` if `curl` is aliased to another command. `-o /dev/null` only discards the body from output; it does not turn GET into HEAD. If the API requires mTLS/tokens, use an authorized test identity and avoid printing secrets in verbose logs.

**Warning:** `curl -v` may print Authorization/cookies/sensitive URLs; never paste raw output into tickets/chat. Prefer metrics alone when sufficient.

### 5.2. Determine Whether Requests Use the Proxy or Go Direct

In `curl -v`, check:

- Are there lines showing proxy env usage or connecting to `proxy.corp.example`?
- Is there a `CONNECT api.partner.example:443` request?
- Did the proxy return `HTTP/1.1 200 Connection established`, `407`, or `403`?
- After CONNECT, did the TLS handshake to the origin succeed?
- Is `remote_ip` the proxy's IP or the origin's?
- Did the final HTTP response come from the proxy or the API? Check logs/correlation IDs.

With a traditional HTTP proxy, HTTPS over CONNECT has **two stages**: TCP connect to the proxy, CONNECT establishing a tunnel, and then TLS to the origin inside the tunnel. **CONNECT 200 is not HTTP 200 from the destination API.**

### 5.3. Testing Through the Designated Proxy

```bash
# HTTP forward proxy (protects origin connection with TLS after CONNECT)
curl -v \
  --proxy http://proxy.corp.example:8080 \
  --connect-timeout 3 --max-time 12 \
  https://api.partner.example/health

# HTTPS proxy with its own TLS on the client -> proxy hop
curl -v \
  --proxy https://proxy.corp.example:8443 \
  --proxy-cacert proxy-root-ca.pem \
  --cacert origin-root-ca.pem \
  --connect-timeout 3 --max-time 12 \
  https://api.partner.example/health
```

With an HTTPS proxy:

- `--proxy-cacert` specifies the **CA to verify the HTTPS proxy** (on supported versions/backends).
- `--cacert` specifies the **CA to verify the origin certificate**.
- Proxy auth can be completely independent of origin auth.
- If the proxy performs TLS inspection, the origin certificate seen by `curl` may be re-signed by the proxy per policy; confirm the CA/termination point is approved by the organization.

Never use `--proxy-insecure` or `--insecure` to turn CA errors into fake "successes."

### 5.4. Direct Test Only as an Authorized Control

If the network/security team authorizes a direct test to isolate proxy behavior, `curl` can bypass the proxy **for that test only**:

```bash
# Use only when approved; not a policy bypass solution
curl --noproxy '*' -v \
  --connect-timeout 3 --max-time 12 \
  https://api.partner.example/health
```

Outcomes:

- **Proxy PASS, direct FAIL** may indicate **mandatory egress policy enforced properly**.
- **Proxy FAIL, direct PASS** points to an issue with the proxy/identity/proxy routing, **but never authorizes dropping the proxy**.
- **Both FAIL** does not prove a single cause; the two paths may be blocked differently.
- **Both PASS** on one machine does not guarantee another service account or pod will pass.

If policy **forbids direct testing**, do not run this command; rely on proxy logs, ACL/firewall counters, and owner-executed simulations.

## 6. DNS and FQDN-Based Egress: Domain Names Are Not Static IPs

### 6.1. Split-Horizon DNS Changes the Destination IP

The same hostname can resolve to different IPs depending on resolver, VPN, region, or namespace:

```text
Client inside VPN:
  api.partner.example -> 10.90.0.15 (private endpoint)

Client outside VPN:
  api.partner.example -> 203.0.113.50 (public edge)
```

If a policy allows only `203.0.113.50/32` while the real service uses `10.90.0.15`, requests can be blocked because the **actual destination misses the rule**, not necessarily because DNS is broken.

Observe on Linux:

```bash
# Addresses returned by the host's resolver in the running environment
getent ahosts api.partner.example

# If using systemd-resolved
resolvectl status
resolvectl query api.partner.example

# Route to the actually chosen IP
ip route get 203.0.113.50
```

Never treat `dig @8.8.8.8` as equivalent to internal resolvers; doing so may also violate corporate DNS policy. Use authorized resolvers only and state the exact source.

### 6.2. Hostname-Based Policies Have Limits

Depending on the product, FQDN egress policies may rely on:

- DNS answers observed and cached by the proxy/firewall.
- HTTP proxy CONNECT authority.
- TLS SNI or similar metadata if accessible.
- L7 HTTP Host/URL when the proxy terminates or inspects by design.
- Provider-maintained IP lists.

These mechanisms **are not equivalent**:

- CDNs rotate multiple IPs with short TTLs.
- Clients may use separate resolvers or caches from the firewall.
- SNI may be absent or unreadable under newer protocols and encryption features like ECH; never treat SNI as an infallible identity signal.
- One FQDN may serve multiple vhosts/paths; allowing a hostname does not guarantee every API method/tenant is permitted.
- DNS wildcards in policies differ from HTTP path wildcards.

To conclude an "FQDN policy allowed the destination," confirm the **product's exact matching mechanism, real DNS answers, flow tuple, and rule logs**.

### 6.3. Do Not Forget IPv6

If a hostname has both A and AAAA records, clients may prefer IPv6; an IPv4-only firewall rule causes failures only on certain runtimes or networks. Test with controls when authorized:

```bash
curl -4 -v --connect-timeout 3 --max-time 12 \
  https://api.partner.example/health

curl -6 -v --connect-timeout 3 --max-time 12 \
  https://api.partner.example/health
```

Keep proxy/SNI/auth consistent. Some forward proxies select IPv4/IPv6 toward the origin independently, so client `-4/-6` flags do not necessarily dictate the IP family on the proxy→origin hop. Record the real IP at the proxy/gateway.

## 7. Firewall Policy Processing Order: Chains/Hooks, State, Return Path

### 7.1. Linux Hosts and Gateways

In a Linux transit path, typical points include:

```text
Ingress NIC
   |
   v
PREROUTING (possible DNAT)
   |
   v
Routing decision
   |
   +--> INPUT: packet for this host
   |
   +--> FORWARD: packet forwarded through host
          |
          v
      POSTROUTING (possible SNAT)
          |
          v
       Egress NIC

Locally generated traffic:
process -> OUTPUT -> routing/POSTROUTING -> egress
```

This is conceptual only: `nftables` uses chains with varying hooks/priorities, while cloud appliances, eBPF, iptables-nft, TC/XDP, offload, or service meshes add control points. **Do not apply this model to every firewall product.**

- A standard `FORWARD ACCEPT` may see private sources **pre-SNAT**.
- An external partner firewall sees public sources **post-SNAT**.
- A process running directly on the gateway traverses `OUTPUT`, bypassing client LAN FORWARD policies.
- With DNAT in PREROUTING, FORWARD may already see the private backend destination.
- Rule priority and default policy affect packets even after one rule logs/ACCEPTs.

### 7.2. Read-Only Observation Commands

```bash
# Check source addresses, routes, and policy routing on Linux
ip -br addr
ip rule show
ip route get 203.0.113.50

# View sockets/TCP states (point-in-time snapshot)
ss -tanp

# View nftables ruleset; filter narrowly before sharing
sudo nft -a list ruleset

# If environment uses iptables / compatibility layer
sudo iptables -S
sudo iptables -t nat -S
sudo iptables -vnL OUTPUT
sudo iptables -vnL FORWARD
```

Admin privileges may be required; never alter rules or counters. If a host enforces policies via CNI/eBPF/cloud firewalls rather than iptables, an empty iptables table **does not prove there is no egress policy**.

### 7.3. Chained Firewalls Can Produce Different Outcomes

Example:

```text
Pod policy: ALLOW TCP to proxy:8443
Node firewall: ACCEPT
Corporate egress firewall: ALLOW source subnet to proxy:8443
Proxy: DENY CONNECT api.partner.example:443
Partner firewall: no request observed
```

Never propose opening the node firewall just because the app gets timeouts/403s. Record the **last boundary that saw the request** and the **first boundary that denied it**; here, that is the proxy policy.

### 7.4. Return-Path Rules: Stateful vs. Stateless

Stateful firewalls/conntrack can associate replies with permitted flows; stateless ACLs may require explicit return rules to ephemeral ports. If SYN leaves the host while SYN-ACK fails to return, inspect reverse routes and policies, NAT mappings, and post-translation reply sources. Some cloud NACLs are stateless while security groups are stateful; verify actual platform semantics rather than generalizing.

## 8. NAT Egress IP and Destination Allowlists

### 8.1. Private Source Machines Differ from Public Sources

Direct example:

```text
Client 10.20.4.18:53142
      |
      | SNAT gateway 198.51.100.10:45001
      v
Partner 203.0.113.50:443
```

A client-side firewall may ALLOW source `10.20.4.18`, while the partner allows only public `198.51.100.9` and DROPs `198.51.100.10`. Both logs are consistent.

When going through a **proxy**, the public source may be the **proxy's NAT IP**, e.g., `198.51.100.20`, differing from the direct client NAT IP. Always verify the **application's real egress path** before requesting an allowlist entry.

### 8.2. Reading Conntrack to Correlate Public Tuples

On an authorized Linux NAT gateway, `conntrack` may output:

```text
tcp 6 ... ESTABLISHED
src=10.20.4.18 dst=203.0.113.50 sport=53142 dport=443
src=203.0.113.50 dst=198.51.100.10 sport=443 dport=45001
```

The first tuple is the original direction, the second is the reply direction; the destination in the reply tuple indicates the post-SNAT public source/port. Both tuples are **two directions of one entry**, not two proxy TCP sessions.

```bash
# Read-only; limit window and scope on large gateways
sudo conntrack -L -p tcp \
  --orig-src 10.20.4.18 \
  --orig-dst 203.0.113.50

# Observe table utilization if files exist
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
```

Never run `conntrack -D`/`-F` or reset firewall state while investigating. Table exhaustion/insert_failed can break new connections, yet high count **alone** does not prove root cause; correlate counters and packets/logs by timestamp.

### 8.3. Which IP Does the Remote Endpoint See?

- Direct NAT: public IP of the egress gateway.
- Forward proxy: upstream proxy's post-NAT IP.
- Service mesh egress gateway: egress gateway IP or subsequent public NAT.
- Cloud NAT: public IP of the active NAT gateway/route.
- Double NAT/CGNAT: final public IP after all translation layers.

If remote access logs contain `X-Forwarded-For`, distinguish proxy-asserted HTTP headers from the **transport source IP**. Headers without a verified trust chain can be spoofed.

## 9. Toolkit for Identifying Source and Blocking Point

### 9.1. Linux: DNS, Route, Socket

```bash
# On the exact host/namespace of the failing process
ip -br address
ip rule show
ip route get 203.0.113.50
getent ahosts api.partner.example

# Sockets connecting to proxy port or direct origin port
ss -tanp

# Kernel logs in incident window; firewall logging may not be enabled
journalctl -k --since '2026-12-08 10:00:00' \
  --until '2026-12-08 10:20:00' --no-pager
```

`ip route get` shows the **local** source/route; it knows nothing about public IPs beyond a NAT gateway. `ss` shows a socket snapshot on the host/namespace; it does not prove HTTP requests succeeded. Empty kernel logs do not prove no firewall DROP occurred, since logging may be off/rate-limited or enforced elsewhere.

### 9.2. Linux: Targeted Packet Capture

Only when authorized, assuming the client connects directly to origin:

```bash
# Source-side: observe TCP SYN/SYN-ACK/FIN/RST and timeout behavior
sudo tcpdump -ni enp1s0 -tttt -s 128 -c 100 \
  'host 203.0.113.50 and tcp port 443'
```

If the app must use a proxy:

```bash
# Do not filter origin IP if the actual socket only connects to the proxy
sudo tcpdump -ni enp1s0 -tttt -s 128 -c 100 \
  'host 10.30.0.8 and tcp port 8080'
```

Bound interface, packet count, snaplen, and duration. When using an HTTPS proxy, captures will not show plaintext CONNECT if client→proxy is encrypted; rely on proxy logs or authorized client library traces. Seeing SYN leave the client does not prove it reached the proxy; capture on **both sides of a boundary** to pinpoint drops.

### 9.3. Comparing Paired Captures

| Client Capture | Proxy/Edge Capture | Priority Meaning |
|---|---|---|
| SYN leaves, no reply | No SYN arrives | Route/ACL before proxy/edge, or capture point |
| SYN leaves, proxy receives, proxy sends no SYN-ACK | Proxy listener / host firewall / overload | Do not blame destination origin API |
| Client↔proxy TCP opens, CONNECT 407 | Proxy logs auth failed | Verify proxy identity |
| CONNECT 403 | Proxy logs destination blocked | Hostname/port or account policy |
| CONNECT 200, TLS alert | Proxy/edge TLS logs, server cert | CA, SNI, mTLS, inspection |
| CONNECT 200, upstream timeout | Proxy sees SYN to origin, no SYN-ACK | Proxy egress route/firewall/remote |
| Origin receives and returns HTTP 403 | Application/WAF logs | Public source allowlist, token/scope |
| HTTPS/TCP healthy, QUIC unresponsive | UDP/443 logs/counters | Do not assume TCP rules apply to UDP |

Note: an "upstream timeout" at a proxy can return HTTP 502/503/504 depending on product; status alone does not distinguish connect vs. read timeout. Check proxy error reasons and upstream-leg packets.

## 10. Windows and macOS: Proxy Configs Can Differ from CLI

### 10.1. Windows PowerShell

```powershell
# System-observed DNS
Resolve-DnsName api.partner.example

# Routes and interfaces (read-only)
Get-NetRoute -AddressFamily IPv4
Get-NetIPConfiguration

# Effective Windows Defender Firewall rules must correlate profile/policy
Get-NetFirewallRule -Direction Outbound |
  Select-Object DisplayName,Enabled,Action,Profile

# WinHTTP proxy differs from some system/browser proxy settings
netsh winhttp show proxy

# Current process proxy environment
Get-ChildItem Env:*proxy*

# TCP connect test; does NOT prove TLS/HTTP/proxy/UDP
Test-NetConnection 203.0.113.50 -Port 443 -InformationLevel Detailed
```

**Limitations:** `Get-NetFirewallRule` is only one policy source; GPOs, EDR, VPNs, WFP callouts, third-party firewalls, and network ACLs can act outside displayed rules. `netsh winhttp show proxy` describes WinHTTP context, not necessarily the browser or running `curl`.

PowerShell aliases `curl` to `Invoke-WebRequest` in older versions; use `curl.exe` for exact `curl` flags.

### 10.2. macOS

```bash
# Proxy settings and network service; replace service name per machine
scutil --proxy
networksetup -getwebproxy Wi-Fi
networksetup -getsecurewebproxy Wi-Fi

# Route to verified origin or proxy
route -n get 203.0.113.50

# TCP sockets
lsof -nP -iTCP
```

PAC/autoproxy and apps managing their own proxies can differ from `curl` config. Never use Safari/browser success to assume `curl` uses the same proxy without verification.

### 10.3. Principle for Comparing Two Machines

When machine A succeeds and machine B fails, compare:

- Proxy config/env/PAC, VPN state, source IP, and DNS resolver.
- IPv4/IPv6 routes, local firewall profile, certificate trust store.
- TLS backend (e.g., `curl` OpenSSL vs. Schannel), client cert selection.
- Account/service identity and proxy auth.
- HTTP version, redirects, URL, headers/body, and timing.

Only when conditions are held equivalent can you attribute differences to the network or a specific policy.

## 11. Kubernetes, CNI, and Workload-Based Egress Policies

### 11.1. Kubernetes NetworkPolicy Is Not a Universal Internet Firewall

A standard Kubernetes `NetworkPolicy` specifies permitted flows by pod/namespace selectors, `ipBlock`, port, and direction, **if the CNI enforces NetworkPolicy**. Policies are additive: for an egress-isolated pod, permitted connections are the union of allow rules applied to it; there are no arbitrary deny rules in the standard NetworkPolicy API.

Example **for reading/understanding only**, do not apply:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: app-egress-approved
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: settlement-client
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 10.30.0.8/32
      ports:
        - protocol: TCP
          port: 8080
```

Idealized meaning: selects pods with that label and allows outbound TCP to `10.30.0.8:8080` (proxy). It **does not automatically** permit DNS to resolvers if DNS traffic is also restricted by policy. Match accuracy, pre/post-NAT positioning, `ipBlock` support for pod/service IPs, `hostNetwork`, and egress gateway extensions depend on the CNI.

**Do not copy this example to production.** Such a policy can block DNS, telemetry, and essential services unless other allow rules exist. Design per real policies and CNI enforcement.

### 11.2. Observing Policies Without Modifying Them

```bash
# From the right kubectl context with granted permissions
kubectl -n payments get networkpolicy
kubectl -n payments describe networkpolicy app-egress-approved

# Record pod labels, node, and IP of the failing source
kubectl -n payments get pods -o wide --show-labels
```

These read commands may not reveal advanced CNI policies (such as egress gateway/FQDN policies) outside standard NetworkPolicy. Check active CNI telemetry/policies, accessing only authorized sources.

### 11.3. “A Test Pod Can curl It” Must Match the Real Pod/Namespace

- A debug pod with a different service account/labels can receive different policies.
- Testing on the node instead of inside a pod can use different routes and NAT.
- Mesh/sidecar egress may route app pod traffic through a sidecar proxy absent from a debug container.
- Pod DNS uses ClusterDNS; the host uses another resolver.
- Public source after pod egress NAT may differ from direct node traffic.

Test results from another source are **controls only**—they do not prove what policy applies to the real workload.

### 11.4. DNS Egress Under Default-Deny

A common failure: deploying default-deny egress NetworkPolicy for a pod while allowing only TCP to the proxy, omitting DNS resolvers. The app tries to resolve the proxy hostname and fails.

Discriminating checks:

1. Check whether the app knows the proxy IP or if DNS queries to ClusterDNS leave the pod.
2. Check egress rules for **UDP/TCP 53** DNS per architecture, or other resolver protocols.
3. If the proxy URL uses a hardcoded IP, TCP to proxy may work—yet that does not prove DNS is fixed.
4. Correlate DNS pods, CNI flow logs, and Kubernetes policy selectors.

**Never** open outbound DNS to arbitrary Internet resolvers on guesswork. Request rules only to organization-approved resolvers.

## 12. Cloud Firewalls, Security Groups, NACLs, and NAT Gateways

### 12.1. Each Layer Has Distinct Semantics

In cloud environments, components may include:

- Workload/VM/pod firewalls.
- Security groups or stateful policies attached to ENIs/vNICs.
- Stateless Network ACLs at the subnet level.
- Route tables pointing to NAT gateways, internet gateways, private endpoints, or transit gateways.
- Managed firewalls/egress appliances with IP/port/FQDN rules.
- NAT gateways translating private sources to public egress IPs.
- Service-specific proxies or private service access.

Do not apply "Linux FORWARD sees pre-NAT sources" to every cloud flow log. Providers may log at ENIs pre- or post-NAT or use custom field schemas; check the provider's documentation and telemetry vantage.

### 12.2. A Private Subnet Does Not Reach the Internet Just Because 443 Is Open

Suppose a VM has no public IP, its subnet egress rule permits TCP/443, yet the route table lacks a route to a NAT gateway/egress appliance. Packets still never reach the API. This is an **egress path error**, not a reason to widen port ranges.

Diagnose in order: source IP, destination route, SG/NACL/rules, NAT gateway presence, public source, return path, destination logs. If cloud NAT lacks port allocation or state capacity, inspect NAT telemetry/counters at that timestamp rather than concluding from a timeout.

### 12.3. Private Endpoints and Internal DNS

A cloud API may be reached via a private endpoint inside a VPC/VNet and a public endpoint outside. If a client resolves a private IP without a reachable route, opening public egress 443 **will not fix it**. Cross-check DNS answers, endpoint associations, routes, and private-path policies.

## 13. Destination Access Restrictions Across Multiple Layers

### 13.1. IP/CIDR Allowlists

A proxy/firewall network policy may allow TCP only to a set of IPs or ports. When endpoints use CDNs/dynamic IPs, those lists change frequently. Identify the **actual address the client/proxy used at failure time** and how the policy updates.

Never add `0.0.0.0/0` or `::/0` to "clear the error"; widening egress creates data-exfiltration paths and violates control design.

### 13.2. Hostname/CONNECT Target Allowlists

A proxy may accept:

```text
CONNECT api.partner.example:443
```

while denying:

```text
CONNECT media.partner.example:8443
```

even if both hostnames resolve to the same IP. Rules can depend on account, service identity, FQDN category, port, URL category, or time. To prove policy denial, gather logs with **proxy rule ID, requested hostname/port, account, and reason**, not just remote IP.

### 13.3. SNI and TLS Inspection Have Their Own Limits

Transparent firewalls can read TLS SNI in some protocols/configs, yet modern HTTPS/TLS encryption features like ECH can restrict name visibility. When policies rely on SNI, know **exact product capabilities and TLS paths** rather than assuming SNI is always clear or identical to HTTP Host.

With TLS inspection, proxies may terminate/re-encrypt TLS per approved policy. In that case:

- Clients verify certificates issued by the proxy on behalf of the origin, requiring trust of an organization-approved CA.
- Proxy→origin is a **separate TLS session** with its own CA/SNI/config.
- A 502 due to upstream TLS at the proxy does not prove the client certificate is wrong.
- mTLS to an origin may require special bypass/handling decided by the system owner; never disable mTLS or inspection for testing.

### 13.4. HTTP Authorization Differs from Network Egress

API HTTP 401/403 can stem from expired tokens, scopes, user roles, tenants, request paths/methods, or post-NAT source IP allowlists. **Receiving an HTTP response from the origin proves upper-layer communication**, not "TCP/443 is completely blocked." Still, a proxy can emit its own 403; determine who generated the response.

### 13.5. gRPC Services

gRPC typically runs over HTTP/2 with metadata, deadlines, and trailers. `curl --http2` against the root path tests only HTTP/2 ingress, **not RPC methods/Protobuf**. A call with HTTP/2 `:status 200` and `grpc-status: 7` (PERMISSION_DENIED) may be rejected by application policy; status 14 (UNAVAILABLE) may be upstream transport. To separate egress from RPC, use an authorized gRPC client and log methods/request identities.

## 14. When Does HTTP/3/QUIC Mislead Conclusions?

HTTP/3 runs over QUIC/UDP, commonly UDP/443. In a network permitting only TCP/443 via proxy, browsers may:

1. Receive an Alt-Svc/HTTPS DNS record advertising HTTP/3.
2. Attempt QUIC/UDP per client capability/policy.
3. Receive no reply because UDP is blocked or unsupported.
4. Fall back to HTTP/2/TCP successfully after a delay.

A successful `curl --http1.1` **does not prove** HTTP/3 works. With an HTTP/3-enabled `curl` build, you can test within authorized scope:

```bash
curl -V

# Meaningful only when curl supports HTTP/3 and test path is approved
curl --http3-only -v \
  --connect-timeout 4 --max-time 15 \
  https://api.partner.example/health
```

However, if a mandatory proxy supports only HTTP CONNECT/TCP, a direct QUIC test may be blocked **per policy**. Never bypass via tunneling or relay services. Establish architecture and HTTP/3 policy first before designing tests; QUIC timeouts do not automatically mean a firewall is misconfigured.

## 15. Ten-Step Diagnostic Workflow

### Step 1 — Describe a Measurable Symptom

Example: "From job runner in subnet `10.20.4.0/24`, 14/20 HTTPS calls to `api.partner.example:443` timed out during 10:05–10:15 ICT; same request from a laptop via corporate proxy returned 20/20 HTTP 200."

Record URL, method, timeout, non-secret auth context, protocol, source, timestamps, and attempt counts.

### Step 2 — Determine the **Designed** Egress Path

Ask network/security owners: is the path **mandatory proxy**, direct, mesh egress gateway, private endpoint, or cloud NAT? Which source identities/subnets/namespaces are authorized? Never use one machine succeeding directly as proof all workloads are permitted direct access.

### Step 3 — Record the **Actual** Egress Path

From the failing process, inspect proxy env/app config/sidecar, DNS answers, routes, and socket peers. If the app actually connects to `proxy:8443`, do not look for TCP SYN to `origin:443` on the client host as if it ought to exist.

### Step 4 — Separate DNS, Connect, Proxy, and TLS

Use `curl` with timeouts, redacted logs, and metrics. Identify the last successful step: proxy/origin DNS, TCP to proxy, CONNECT, proxy TLS, origin TLS, HTTP response. Avoid labeling every failure "egress firewall."

### Step 5 — Inspect Firewalls/ACLs at Each Boundary

Check rule IDs, source/destination, port/protocol, direction, action, priority, state, counters, and log locations. For Kubernetes/cloud, check policies for the **exact workload/subnet**.

### Step 6 — Correlate NAT / Public Egress IP

If the destination uses an allowlist, determine the public IP the **partner actually sees**, rather than guessing from the client's private IP. With a proxy, it may be the proxy's public egress IP rather than the direct NAT pool.

### Step 7 — Compare Healthy and Failing Cases

Hold URL/SNI/CA, method, auth, proxy, HTTP version, IP family, source network, and timeouts constant. Vary one variable at a time: pod label, source subnet, proxy account, target FQDN, endpoint IP (where permitted), HTTP version…

### Step 8 — Form Competing Hypotheses with Predictions

H1 "mandatory proxy not configured in app": client sends direct SYN to origin, network policy DROPs; via approved proxy, CONNECT succeeds.

H2 "proxy denies hostname": TCP to proxy finishes, CONNECT returns 403 matching a deny rule.

H3 "partner allowlist lacks NAT IP": proxy connects upstream to partner, partner firewall DROPs public egress source IP.

H4 "pod DNS blocked": fails to resolve proxy hostname, CNI flow log shows DNS denied.

Advance to conclusions only with evidence separating the hypotheses.

### Step 9 — Propose Fixes to the **Right Owner**

- App team: configure proxy and credentials per standards.
- Network/security: minimally scoped egress/allowlist rules.
- Proxy owner: CONNECT policy, trust, capacity, upstream DNS, authentication.
- Kubernetes/cloud: NetworkPolicy/CNI, routes, egress gateway, SG/NACL/NAT.
- Partner owner: IP allowlist or API/WAF policies.
- PKI/TLS owner: chains, CAs, certs, mTLS/inspection configuration.

Never modify multiple layers simultaneously; always prepare rollback plans and security impact reviews.

### Step 10 — Verify Full Path and Business Functionality

After approved changes:

- Test from the exact source/app/identity, proxy path, and remote IP.
- Check DNS, TCP, CONNECT, TLS verification, HTTP status/body, or gRPC status.
- Record failure rate, latency, sample count, and load window.
- Cross-check counters/logs at the previously blocked boundary.
- Confirm no unintended destinations/ports were accidentally opened.

**Close the incident with proof the application works in the right security context**, not just a single passing TCP connect.

## 16. Practice Case A — Direct Blocked Per Policy, Proxy Succeeds

### 16.1. Symptoms

A batch job in subnet `10.20.4.0/24` tries direct HTTPS to `203.0.113.50:443` and times out. Policy requires all outbound web traffic through `proxy.corp.example:8080`.

Hypothetical evidence:

```text
Client app (no proxy configured):
  10.20.4.18:53142 -> 203.0.113.50:443 SYN retransmits

Egress firewall:
  DROP rule ID WEB-OUT-PROXY-ONLY
  src=10.20.4.18 dst=203.0.113.50 tcp dport=443

Approved test via corporate proxy:
  TCP to proxy:8080 established
  CONNECT api.partner.example:443 -> HTTP/1.1 200 Connection established
  TLS verified for api.partner.example
  HTTP response from origin: 200
```

### 16.2. Conclusion and Remediation

This is **direct access blocked by design**, not evidence to open outbound 443 for all machines. The proper fix is configuring the app with the mandatory proxy per standards, selecting the proper account/identity, and verifying success from the real process.

If the app does not support proxies, conduct an architectural review or request an approved egress exception; never use unauthorized VPNs/tunnels to bypass rules.

## 17. Practice Case B — CONNECT Denied Because Destination Is Not Allowlisted

### 17.1. Data

```text
Client -> proxy:8443             TLS to HTTPS proxy OK
Proxy authentication             Accepted
CONNECT api.partner.example:443  HTTP/1.1 403 Forbidden

Proxy access log:
  user=svc-report
  dst_host=api.partner.example
  dst_port=443
  rule=DEST-APPROVED-HOSTS
  decision=deny
  reason=destination_not_approved

Origin access log: no matching request
```

### 17.2. Analysis

TCP and TLS **to the proxy** succeeded; the proxy denied CONNECT **before establishing a tunnel to the origin**. Do not blame origin certificates or partner firewalls when no upstream request occurred.

Review hostname/port policies, service identity, virtual network scope, and destination approval workflows. Do not tweak proxy authentication when auth already passed; never add broad wildcard FQDNs just to get a 200.

## 18. Practice Case C — Proxy 407 Due to Unprivileged Service Account

### 18.1. Symptoms

From an admin terminal, `curl` through the proxy succeeds. The same URL from a systemd service reports:

```text
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Negotiate
```

### 18.2. Investigation

- Admin shell has different credentials/sessions from the service process.
- Service runtime may lack proxy env vars or the right credential provider.
- Tokens/Kerberos tickets/service accounts may be expired or unauthorized for the proxy.
- WinHTTP/browser settings differ from CLI settings on Windows.
- Proxies support varying auth schemes; never embed passwords in URLs.

Use proxy logs to verify the actual account, realm, failure reason, and timestamp. **Do not claim the origin API rejected the token based on a proxy 407.** After provisioning credentials properly via a secret manager, retest CONNECT and HTTP requests under the service account itself without printing credentials.

## 19. Practice Case D — HTTPS Proxy CA Fails, Origin CA Is Valid

### 19.1. Observations

The client must connect to HTTPS proxy `proxy.corp.example:8443`, yet reports TLS certificate verify failed **before CONNECT**. Running directly from an admin network shows origin TLS works normally; that does not resolve proxy trust.

### 19.2. Valid Test

```bash
curl -v \
  --proxy https://proxy.corp.example:8443 \
  --proxy-cacert proxy-root-ca.pem \
  --cacert origin-root-ca.pem \
  --connect-timeout 3 --max-time 12 \
  https://api.partner.example/health
```

If proxy certificate verification PASSes while origin verification FAILs after CONNECT, those are **two distinct verifiers**. Inspect hostname/SAN/CA at each TLS hop; with TLS inspection, verify the proxy-issued trust chain aligns with policy. Never use any insecure flag to replace root-cause remediation.

## 20. Practice Case E — TCP to Proxy Succeeds, Upstream Blocked by Firewall

### 20.1. Timeline

```text
10:12:00 Client TCP -> proxy established
10:12:00 CONNECT api.partner.example:443 requested
10:12:01 Proxy attempted TCP -> 203.0.113.50:443
10:12:04 Proxy reports upstream connect timeout / 504 (product dependent)

Client-side capture: only TCP to proxy
Proxy-side capture: SYN to 203.0.113.50, no SYN-ACK
Egress firewall from proxy subnet: DROP to 203.0.113.50:443
```

**Caution:** a typical CONNECT proxy sends `200 Connection established` only once the tunnel is established; if initial CONNECT never returned 200 and ultimately returned 504, do not describe it as "200 then 504" in the same handshake. Here, the upstream connect failure occurs **before** CONNECT completes; exact status depends on the proxy. If another proxy returns 200 before upstream actually connects, verify product-specific behavior.

### 20.2. Analysis

The client host reached the proxy; **the proxy's** egress to the origin is blocked. Do not edit firewalls on the client for the origin's source/dest if the client doesn't open that session. Rules checked must match **the proxy subnet/NAT public IP source and upstream destination**.

## 21. Practice Case F — Partner Allowlists Wrong Public Egress IP for Proxy

### 21.1. Data

An authorized direct test app exits to the Internet as `198.51.100.10` and is allowlisted by the partner. Production jobs go through the proxy with public egress `198.51.100.20`; the partner logs:

```text
src=198.51.100.20
dst=203.0.113.50:443
decision=deny
reason=source_ip_not_allowlisted
```

### 21.2. Remediation Approach

Cross-check proxy upstream sockets, NAT mappings, and remote firewall logs by tuple/time. If the proxy egress IP is part of design, coordinate with partner security to add the **exact approved address** rather than widening arbitrary CIDRs. Never suggest the app bypass the proxy to use the old IP.

A direct 200 result does not verify the production proxy path gets 200; those are two distinct public sources.

## 22. Practice Case G — NetworkPolicy Blocks DNS to Proxy Hostname

### 22.1. Symptoms

A pod enforces an egress policy allowing only TCP to proxy IP `10.30.0.8:8080`. The app configures the proxy by hostname `proxy.corp.example` and fails to resolve it.

Hypothetical logs:

```text
Application: lookup proxy.corp.example: no such host / i/o timeout
Pod DNS queries -> cluster resolver: dropped by CNI egress rule
Proxy access log: no request
```

### 22.2. Distinction

You cannot conclude the proxy failed to accept connections due to a listener fault when the app cannot resolve the hostname. Verify CNI policies **matching exact pod labels**, resolver/namespace, and designed DNS egress (such as UDP/TCP 53 to ClusterDNS). Another debug pod unselected by the policy may resolve normally; that does not refute the app pod's error.

After the owner adds the minimal DNS rule, test the app **through the proxy** with a real HTTP request; never open DNS to the open Internet.

## 23. Practice Case H — IPv6 Restricted While IPv4 Egress Works

### 23.1. Data

Hostname has A and AAAA records. Linux prefers IPv6 on one path, yet security policy allows only IPv4 to the proxy/origin.

```text
A:    api.partner.example -> 203.0.113.50
AAAA: api.partner.example -> 2001:db8:50::50
curl -4: HTTPS 200
curl -6: connect timeout
```

### 23.2. Bounded Conclusion

There is an issue on the **IPv6 path or endpoint**, not every access to the hostname. Inspect IPv6 routes, `ip6/nft inet` firewalls, DNS/AAAA, proxy behavior, and captures. Across a forward proxy, client IPv6 flags affect the client→proxy hop without necessarily forcing the proxy to use IPv6 to the origin. Record flows at the exact point.

Never disable IPv6 system-wide just because one endpoint fails; manage dual-stack policies and requirements deliberately.

## 24. Practice Case I — HTTP 403 from Application Gateway, Not Proxy

### 24.1. Context

Proxy auth and CONNECT succeed, and origin TLS verifies. After sending GET, the client receives:

```text
HTTP/2 403 Forbidden
X-Request-ID: req-42
```

Origin gateway logs show:

```text
request=req-42
client_public_ip=198.51.100.20
authn=success
authz=deny
reason=tenant_not_permitted
```

### 24.2. Analysis

Network egress, proxy tunnel, and TLS all worked sufficiently to send the request and receive an HTTP response. This is **HTTP application authorization** denying by tenant. Even if public IP can be a policy input, the explicit log gives a different reason.

Stop opening firewalls or changing NAT once evidence points to authz. Coordinate with application/identity owners and verify the right user/service scope.

## 25. Practice Case J — Rate Limiting Occurs Only During Peak Hours

### 25.1. Hypothetical Evidence

| Time Window | Requests via Proxy | Success | Proxy Deny/Quota | Egress Drops |
|---|---:|---:|---:|---:|
| 09:00–09:10 | 100 | 100 | 0 | 0 |
| 14:00–14:10 | 1,500 | 1,020 | 350 | 130 |
| 18:00–18:10 | 100 | 100 | 0 | 0 |

Numbers are illustrative, not measurements from a real system.

### 25.2. Analysis

Determine whether quotas apply per user, destination, connections per second, concurrent sessions, pps/bps, or proxy CPU. Peak-hour errors can stem from proxy overload, firewall policers, NAT port/state exhaustion, or origin rate limits. A bare "timeout" line cannot distinguish them.

Collect per-second counters, source identities, request rates, HTTP 429/403/502 logs if any, TCP retransmissions, and egress device stats. Never raise quotas or remove rate limits before reviewing SLOs, capacity, and impact on other tenants.

## 26. Practice Case K — HTTP/3 Incompatible with Mandatory Proxy Path

### 26.1. Symptoms

A browser attempts QUIC to the origin over UDP/443, while the network only permits web egress through a forward proxy supporting HTTPS/TCP CONNECT. HTTP/2/TCP via proxy works.

### 26.2. Proper Investigation

- Verify whether the browser actually tried QUIC or only used HTTP/2.
- Document the organization's HTTP/3/proxy policy and supported proxy types.
- If authorized, use a strict HTTP/3 client to test the UDP path directly, without treating blocked direct UDP as a bug if policy intentionally prohibits it.
- Measure fallback latency impact, selected protocols, and real requests.
- If HTTP/3 is required, propose a security-owner-approved architecture rather than using relays/tunnels to bypass.

**Conclusion:** TCP/443 via proxy succeeding while direct UDP/443 is blocked can be completely intentional by design; the question is whether the client/app falls back cleanly and whether policy meets business requirements.

## 27. Controlled Comparison Matrix

| Hypothesis | Prediction If True | Controls to Collect | Refuting Evidence |
|---|---|---|---|
| Mandatory proxy, app ignores it | App connects direct to origin and hits ACL DROP | Client socket/capture, firewall rules, test via approved proxy | App actually sends CONNECT to proxy |
| Wrong proxy auth | 407 before tunnel, proxy account rejected | Proxy logs by request/time | Proxy authenticates cleanly then denies destination |
| Proxy destination policy deny | CONNECT 403, hostname/port rule matches | Proxy rule ID, account, CONNECT authority | CONNECT 200 and origin HTTP 403 |
| Proxy upstream egress blocked | Client reaches proxy, proxy SYN to origin unanswered | Proxy-side capture, egress firewall counters | Proxy received HTTP response from origin |
| Partner denies public IP | Remote logs public source not allowlisted | NAT/proxy egress mapping and partner logs | Remote allowed source and logged HTTP tenant reason |
| CNI blocks DNS | Pod fails resolving proxy hostname, DNS flow denied | Pod DNS result, NetworkPolicy/CNI logs | DNS succeeds while proxy TCP is DROPPED |
| Missing IPv6 ACL | IPv4 OK, IPv6 times out to same origin | A/AAAA, routes, captures, and IPv6 firewall | Both IPv4/IPv6 transport OK, HTTP auth differs |
| Wrong HTTPS proxy TLS trust | TLS fails before CONNECT | Proxy cert/CA, TLS verbose output | CONNECT finished, error is in origin TLS |
| NAT/conntrack pressure | New-flow errors correlate with `insert_fail`/drops | State counts/counters and packets | State creates normally, proxy denies per policy |
| HTTP authorization deny | TLS/HTTP to origin OK, 403 with request ID | Authz logs, policy scope/tenant | No HTTP request reached origin |
| Proxy capacity limit | Errors scale with concurrency/quota | Per-account stats, latency/queue, and quota logs | Zero quota hits, firewall drops at another hop |

**Note:** a single test may refute one hypothesis without confirming another. When varying conditions, tabulate each run before synthesizing.

## 28. Misconceptions to Avoid

| Misconception | Why Dangerous or Wrong | Correct Practice |
|---|---|---|
| “TCP/443 is open so Internet HTTPS must work” | Proxy/TLS/HTTP policies have multiple layers | Test exact URL, CONNECT/TLS/HTTP, and logs |
| “Direct blocked means misconfigured firewall” | Network may require mandatory proxy | Verify approved egress architecture |
| “Proxy 407 means origin API lacks permissions” | 407 is proxy authentication | Check identity sent to proxy |
| “CONNECT 200 means API returned 200” | CONNECT only builds a tunnel | Check origin TLS and subsequent HTTP response |
| “HTTP 403 is always a network firewall” | May be proxy or API/WAF/authz | Identify status emitter and request ID |
| “`remote_ip` in curl is always the API IP” | Across a proxy, remote socket is the proxy | Check CONNECT/proxy upstream logs |
| “Client `--resolve` forces proxy's origin IP” | Proxy resolves hostnames independently | Check proxy DNS/edge |
| “Removing proxy to succeed is the fix” | Can violate egress security policy | Fix proxy config/policy via owner |
| “`-k` proves TLS is healthy” | Disables certificate verification | Use proper CA/hostname verification |
| “Allowing one origin IP suffices for CDN” | IPs rotate, A/AAAA has multiple addresses | Understand FQDN policies/DNS mechanics and provider |
| “`NO_PROXY` behaves identically in every runtime” | Pattern semantics vary | Verify real runtime behavior |
| “Empty iptables means no egress block” | CNI/cloud/eBPF/EDR/mesh may enforce | List all real boundaries |
| “Kubernetes NetworkPolicy blocks Internet for all pods” | Selectors, CNI, `hostNetwork`, and namespaces matter | Check exact selected pods and flow logs |
| “HTTP/2 works so QUIC must work” | QUIC UDP differs from TCP | Run approved strict HTTP/3 tests |
| “Firewall ACCEPT proves origin received packet” | Route/NAT/other hops/return path remain | Two-sided captures and remote logs |
| “One 200 request means fix is complete” | May hit wrong identity/edge or fail intermittently | Multiple runs from real source, requests, and SLO |

## 29. Egress/Proxy Diagnostic Report Template

```text
Incident: outbound HTTPS fails from batch runner
Window: 2026-12-08T10:05:00+07:00 to 10:15:00+07:00
Source: batch-runner-07, private IP 10.20.4.18
Namespace/subnet: apps-prod / 10.20.4.0/24
Target: https://api.partner.example/health
Resolved target IP: 203.0.113.50
Protocol: HTTPS / HTTP/2 over TCP
Approved egress design:
    HTTP forward proxy proxy.corp.example:8080 is mandatory
Application config:
    no proxy configured at initial test
Observed client socket:
    SYN 10.20.4.18:53142 -> 203.0.113.50:443
Corporate egress firewall:
    DROP rule WEB-OUT-PROXY-ONLY for direct TCP/443
Approved proxy test:
    TCP to proxy:8080 established
    CONNECT api.partner.example:443 -> 200 Connection established
    TLS origin certificate verified
    HTTP response status: 200, request-id: req-901
Hypothesis supported:
    App attempts a direct path that policy intentionally blocks
Not yet established:
    Whether all service instances have same proxy configuration
Corrective owner:
    Application/configuration owner with network security review
Validation:
    Deploy approved proxy configuration; test from real service account
    Check direct-deny rule unchanged, proxy CONNECT/TLS/HTTP success,
    multiple requests, latency and failure rate
Sensitive handling:
    No proxy password, bearer token, session cookie or TLS key in report
```

This is **hypothetical** data. In a real report, record exact tool versions, source interface/namespace, routes, rule IDs/counters, timezones and clock skew, post-NAT IPs, source of any 403/407, TLS verifier, and request IDs. Never copy raw proxy logs containing user access data or secrets; share only what the owner needs.

## 30. Practice Exercises and Answers

### Exercise 1 — Direct Timeout, Proxy HTTPS 200

An app sends direct SYN to the origin and hits firewall rule `PROXY-ONLY` DROP; via the approved proxy, CONNECT and TLS/HTTP PASS.

**Answer:** Direct traffic is blocked per policy; the app must use the mandatory proxy. Do not open inbound/outbound Internet arbitrarily.

### Exercise 2 — How Does 407 Differ from 401?

The proxy returns `407 Proxy Authentication Required` before CONNECT; the origin sees no request.

**Answer:** Proxy identity/credentials are missing or invalid; HTTP 401 from the origin API is a different layer. Check proxy auth logs and the actual account.

### Exercise 3 — Does CONNECT 200 Mean the API Returned 200?

**Answer:** No. CONNECT 200 normally reports that the tunnel is established; TLS to origin and HTTP request/response still follow. Inspect each stage.

### Exercise 4 — Only TCP SYN to Proxy Seen

The client captures TCP to `proxy:8080` and no SYN to `origin:443`.

**Answer:** Normal when using a forward proxy: the proxy creates the upstream connection. Investigate the proxy→origin hop at the proxy rather than expecting the client to SYN directly to the origin.

### Exercise 5 — Direct Test from Laptop Works, Production Pod Fails

**Answer:** Laptops and pods have different source IPs, namespaces, DNS, CNI, NAT, and proxies. Measure from the exact pod/identity and designed egress path rather than claiming "the network is fine for everyone."

### Exercise 6 — Proxy Returns 403 on CONNECT

Proxy logs `destination_not_approved` for the exact hostname/port and account.

**Answer:** The proxy's destination access policy denied it. Have the owner grant access through formal review or adjust the request to an approved hostname; do not loosen wide wildcards.

### Exercise 7 — Origin HTTP 403 After CONNECT/TLS

The API gateway returns a request ID and logs `tenant_not_permitted`.

**Answer:** TLS and the proxy path worked; this is the HTTP authz layer. Do not modify firewall rules for a 403.

### Exercise 8 — Which CA Does --proxy-cacert Verify?

**Answer:** It verifies the **HTTPS proxy's** certificate (when supported by the TLS backend); `--cacert` verifies the origin. Both hops must be checked separately.

### Exercise 9 — Unable to Resolve Proxy Hostname

CNI default-deny allows only TCP to the proxy IP, not DNS to ClusterDNS.

**Answer:** Check NetworkPolicy/CNI DNS egress and the pod's resolver; request DNS access to the approved resolver rather than opening public DNS on guesswork.

### Exercise 10 — A Record Works, AAAA Is Blocked

Client IPv4 succeeds while IPv6 times out.

**Answer:** Isolate IPv6 route/policy/endpoint instead of concluding all HTTPS is broken. With a proxy, check which hop uses IPv6.

### Exercise 11 — Partner Denies Non-Allowlisted IP

Direct public IP is `198.51.100.10`; proxy public egress IP is `198.51.100.20`. Partner allows only the direct IP.

**Answer:** Production traverses the proxy, so the partner sees the proxy's egress IP. Verify mappings and coordinate with the allowlist/egress owner; never bypass the proxy to reuse the old IP.

### Exercise 12 — Local Firewall ACCEPT Yet Still Times Out

**Answer:** ACCEPT at one hook does not prove packets cleared egress routes/NAT/proxy/remote ACLs and received replies. Capture on both sides of boundaries and read counters/logs.

### Exercise 13 — TCP 443 Works, HTTP/3 Fails

**Answer:** HTTP/3 typically uses UDP/443, where policies and client/proxy support differ from TCP. If authorized to test h3, use a supporting client and UDP capture; never rely on TCP connect to conclude.

### Exercise 14 — Should 0.0.0.0/0 Be Added to Egress Allowlists During Failures?

**Answer:** No. Opening all destinations increases security risk and destroys diagnostic precision. Identify source, destination, protocol/port, policy owner, and minimal rule.

### Exercise 15 — Is remote_ip from curl Alone Enough for an Allowlist Request?

**Answer:** Not if requests traverse proxies, load balancers, or multi-layer NAT. Determine the real public IP the partner sees and verify session mapping; `remote_ip` from `curl` may be the proxy.

### Exercise 16 — Proxy Auth Succeeds Yet CONNECT Still Returns 403

**Answer:** Authentication (who may use the proxy) PASSed; destination authorization (which host/port may be CONNECTed) can still deny. Read log reason/rule rather than changing passwords.

### Exercise 17 — NetworkPolicy Allows Egress to Proxy IP, Workload Still Fails

**Answer:** Check pod selector, CNI enforcement, required DNS, proxy port/protocol, egress gateway, source pod, and additional policies. Allowing the proxy IP does not guarantee resolver/identity/upstream health.

### Exercise 18 — TCP to Proxy Works, Proxy Upstream Returns 504

**Answer:** The proxy may have timed out connecting/reading upstream; inspect log reasons and captures/routes from proxy to origin. A 504 alone does not distinguish firewall vs. backend.

### Exercise 19 — Browser Works, curl Fails

**Answer:** Compare PAC/system proxy, `NO_PROXY`, DNS/DoH, TLS trust, HTTP version, and session auth. Browsers and `curl` are not guaranteed to use the same path.

### Exercise 20 — Time-of-Day Rate Limiting

Proxy quota hits spike during peak load while remote origin stays healthy from a control path.

**Answer:** Proxy quota/capacity is a strong hypothesis; measure concurrency/request rates, per-account policies, logs, and SLOs before proposing adjustments. Never disable quotas entirely.

## 31. Pre-Report Checklist

- [ ] Recorded exact **source process/pod/subnet**, source IP, namespace, identity, and timestamp.
- [ ] Confirmed whether egress is **mandatory proxy** or approved direct.
- [ ] Recorded URL, hostname, DNS A/AAAA, route, actual socket destination, TCP/UDP port, and HTTP version.
- [ ] Compared proxy env/app config/system/PAC/NO_PROXY of the **actual runtime**, not just an admin shell.
- [ ] Separated client→proxy and proxy→origin as two connections when using a forward proxy.
- [ ] Interpreted proxy `407`, CONNECT `403`, CONNECT `200`, and origin HTTP status accurately.
- [ ] Distinguished proxy CA, origin CA, TLS inspection, mTLS, and HTTP authorization.
- [ ] Identified **which boundary** evaluates source/identity/destination/protocol egress policies.
- [ ] Inspected routes, firewall hooks/priorities, state, counters, and **return paths**; did not conclude from one ACCEPT.
- [ ] For cloud/Kubernetes, verified exact subnets, SG/NACL, CNI, NetworkPolicy, and egress gateways.
- [ ] When suspecting FQDN allowlists, accounted for DNS caching/split DNS/CDN, IPv4/IPv6, and real proxy SNI/CONNECT behavior.
- [ ] When partners use allowlists, verified the **actual post-NAT/proxy public egress IP**.
- [ ] Collected captures or logs on both sides of the suspected blocking boundary; recorded timezone/tuple/request ID.
- [ ] For HTTP/3, distinguished UDP/QUIC from TCP/HTTPS and proxy support.
- [ ] Executed direct/bypass tests only when approved; avoided `-k` or wide allowlists.
- [ ] Separated conclusions into **observed**, **hypotheses**, **unproven**, **owner**, and verification tests.
- [ ] Post-approved fix, verified exact identity, proxy, TLS, HTTP/gRPC, SLOs, and zero excess permissions.

**Conclusion:** Egress policies are far more than an "allow TCP/443" rule. They can govern **who may exit, which proxy must be used, which hostnames/ports may be CONNECTed, which public source IP the destination accepts, and whether TLS/HTTP are permitted to proceed**. A failing direct request on a proxy-only network may be working by design, whereas a failing proxied request requires checking authentication, destination policy, upstream firewalls, CAs, or origin authorization. To isolate accurately, preserve source and security context, reconcile tuples/routes/DNS/proxy/CNI/cloud, read logs at the right boundary, and test competing hypotheses with controls. That is safe, evidence-based troubleshooting of destination access—instead of loosening firewalls or bypassing proxies on guesswork.
