# Choosing Tools by Network Layer and Diagnostic Question

## Lesson Objectives

When a user reports "cannot access the application", opening a terminal and running a series of commands does not necessarily produce useful information. Each tool only observes **a portion of the path**; a successful result in one part does not prove the entire service is working, and a failed result often does not pinpoint which device caused the error.

In the **Diagnostic Toolkit** chapter of the **NETWORK_TROUBLESHOOTING** module, this lesson guides you on selecting measurements based on **the question to be answered**. The overarching workflow is to confirm the symptoms and scope of impact, check IP/routing, DNS, TCP, TLS, and HTTP, and then correlate packets and logs to isolate the root cause with evidence.

After this lesson, you will be able to:

- Choose **one or a few tools that distinguish between hypotheses**, rather than running every tool and guessing.
- Identify which layers have been verified and which layers still lack evidence.
- Correctly interpret the output of `ping`, `traceroute`, `ip route`, `Resolve-DnsName`, `dig`, `Test-NetConnection`, `nc`, `openssl`, `curl`, `tcpdump`/Wireshark, and logs.
- Design controlled comparison tests between a failing machine and a working machine, recording timestamps, actual IP addresses, ports, protocols, error messages, and conclusion boundaries.
- Create incident notes specific enough for others to repeat the measurement and verify hypotheses.

> **Working principle:** Start with the question "Which two possibilities do I need to distinguish?", then choose a test whose outcome differs between those two possibilities. Do not change DNS, routes, firewalls, VPNs, or application configuration simply because a single command just failed.

## 1. Using the Network Layer Model Purposefully

The layers in the table below form a **practical model**, not a rigid one-to-one mapping of each tool to an OSI layer. Protocol-wise, DNS is an application-layer service, yet it is checked before establishing a connection to a hostname; TLS sits above transport and below HTTP; HTTP/3 uses QUIC over UDP instead of TCP.

| Check Scope | Primary Question | Common Tools | What the Tool Does **Not** Prove on Its Own |
| --- | --- | --- | --- |
| Physical and local link | Is the interface up? Is the machine on the right Wi-Fi/VLAN? Is it communicating with the next hop? | NIC/Wi-Fi status, `ip link`, `Get-NetAdapter`, `ip neigh`, `arp`, switch/AP logs | Does not prove the Internet or target service is healthy |
| IP addressing and routing | Are IP/prefix/gateway appropriate? Which interface and route do packets take? | `ip addr`, `ip route get`, `ip rule`, `ipconfig /all`, `route print` | Route existence does not prove intermediate hops can forward traffic |
| IP reachability | Is there an ICMP reply? Which hops appear on the apparent path? | `ping`, `traceroute`, `tracert`, `tracepath`, `mtr` | Filtered ICMP does not mean TCP/HTTPS is broken |
| Name resolution | What A/AAAA/CNAME records does the domain return? Which resolver is used? | `dig`, `resolvectl`, `getent`, `Resolve-DnsName`, `nslookup` | Having an IP does not mean connectivity or the application works |
| Transport | Does the TCP handshake to the right IP:port succeed? | `Test-NetConnection`, `nc`, `ss`, `Get-NetTCPConnection`, SYN/SYN-ACK/RST capture | Open TCP 443 does not prove TLS and HTTP succeed |
| TLS/identity | Does the TLS handshake complete? Do SNI and certificate match the hostname? | `openssl s_client`, `curl -v`, proxy/ingress TLS logs | TLS success does not confirm HTTP or business operations |
| HTTP and application | Which request failed? Status, redirects, latency, backend, and request ID? | `curl`, DevTools, access/error logs, APM/tracing | HTTP 200 on the homepage does not prove login/checkout functions work |
| Packets and cross-layer telemetry | Did packets arrive at/leave the observation point? Where do the two ends disagree? | `tcpdump`, Wireshark, firewall logs, DNS, load balancer, OS, metrics | Not seeing a packet in one place does not prove it does not exist elsewhere |

**Healthy lower layers do not imply healthy upper layers.** A machine with an IP address and successful gateway ping can still have broken DNS; open TCP 443 can still fail TLS; working TLS can still return HTTP 503; an HTTP 200 homepage can still fail login. Conversely, if TLS has negotiated successfully over TCP to the right IP and port, you already have evidence that the TCP path for that session was working at the time of measurement.

## 2. Turning Symptoms into Diagnostic Questions

First, agree on **a single reproducible operation**: for example, opening `https://api.example.com/health` or logging in via a test scenario. Hostnames like `example.com` and IPs in `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` in this lesson are reserved for documentation; when practicing, replace them with real values from systems you are authorized to test.

A minimal intake record should include:

| Field | Example Entry |
| --- | --- |
| Action and expected result | GET `https://api.example.com/health` returns 200 with expected check content |
| Actual result | Browser reports domain error, or curl `code=000`, or server returns 502 |
| Source | Windows laptop, Wi-Fi VLAN 20, with/without VPN/proxy, test account |
| Destination | Hostname, port, actual connected IP, HTTP method, and path |
| Timestamp | 10:15 UTC+7; continuous or intermittent failure |
| Control point | Another machine on the same network, or the same machine on another authorized network |
| Evidence | Commands used, exit code, stderr, HTTP status, request ID, and related logs |

**Do not change multiple variables in a single comparison test.** Comparing two machines requires keeping URL/account/network equivalent; comparing two networks requires keeping machine/account/URL fixed; comparing two IPs of an HTTPS service requires keeping the URL hostname, TLS SNI, and HTTP Host identical.

### First-Test Selection Table by Symptom

| Observed Symptom | Distinguishing Question to Answer | Priority Test |
| --- | --- | --- |
| Immediate disconnect upon plugging in cable/connecting Wi-Fi | Are the interface, IP address, and next hop correct? | Adapter status → address/gateway → routing table → ARP/NDP |
| Only domain name fails to work | Can the client resolve the name? Do DNS result and IP path differ? | Actual resolver → A/AAAA → test keeping hostname while forcing IP via `curl --resolve` |
| DNS succeeds but connection times out | Is SYN sent and SYN-ACK received? Is it taking the right route? | Route, TCP probe, firewall logs, packet capture at source/destination |
| Certificate error or TLS alert reported | Are TLS handshake and certificate name verification valid? | `openssl s_client` with SNI + hostname verification, `curl -v` |
| HTTP 401/403 | Did network connectivity fail or did an access policy deny it? | HTTP headers/status, auth/WAF logs, compare account and source IP |
| HTTP 502/503/504 | Is the proxy reaching the backend? Which backend and request ID failed? | Timed `curl`, reverse proxy/access/error logs, APM, and backend health |
| Intermittent failure | Does it depend on IP/CDN edge, region, version, time, or transport? | Repeat measurements with timestamps and actual connected IP, group logs/metrics |
| Only browser fails, curl succeeds | Does the browser use a different proxy/DoH/HTTP3/cookie/certificate store? | Browser DevTools, browser config, compare HTTP version/proxy/address |

One symptom can correspond to multiple causes. For instance, a timeout does not identify which exact firewall is blocking; 403 can come from the application, reverse proxy, or WAF; `NXDOMAIN` can be a valid DNS answer for a nonexistent name.

## 3. Tools for Checking Links, IPs, and Routing

### 3.1. Interfaces, Addresses, and Gateways

On Linux:

~~~bash
# Link status, IP addresses, and routes
ip -br link
ip -br addr
ip route
ip -6 route

# Route chosen by the kernel for a specific destination IP
ip route get 203.0.113.20

# In environments using policy routing/VPN
ip rule show

# Local ARP/Neighbor Discovery information
ip neigh show
~~~

On Windows PowerShell:

~~~powershell
Get-NetAdapter
Get-NetIPConfiguration
Get-DnsClientServerAddress
ipconfig /all
route print -4
route print -6
arp -a
~~~

**Questions derived from the output:**

- Is the adapter `DOWN`, missing carrier, or not attached to the expected SSID/VLAN? Check the local link before investigating the backend.
- Is the machine missing its expected IPv4 address, or does it have an auto-assigned `169.254.x.x` address on a network requiring IPv4 DHCP? Check DHCP, VLAN, AP/switch, and manual config. A link-local address by itself is not always wrong, but it is abnormal if the system requires a DHCP-assigned address.
- Is the default gateway wrong or is there no route to the destination IP? Check interfaces, prefixes, VPN, and policy routes before blaming DNS.
- Does `ip route get` show the machine choosing an unexpected interface or next hop? Focus on routing/policy/VPN. Note that this is only **the local routing decision on the machine**, not proof that packets reach the destination.
- Is a neighbor stuck in `INCOMPLETE` state? There may be an ARP/NDP or next-hop link issue; observe packets and switch status rather than concluding from a single cache read.

Routing tables and interface details are **point-in-time snapshots when the command runs**. Multi-NIC machines, VPNs, or source-based policies can pick different routes per IP/application; record the exact source IP and destination IP under investigation.

### 3.2. What Do Ping and Traceroute Answer?

~~~bash
# Linux: ICMP Echo to gateway and test destination IP
ping -c 4 192.0.2.1
ping -c 4 203.0.113.20

# Path probing; install the tool if not present on the machine
traceroute 203.0.113.20
tracepath 203.0.113.20
~~~

~~~powershell
# Windows
ping -n 4 192.0.2.1
tracert 203.0.113.20
pathping 203.0.113.20
~~~

`ping` sends ICMP Echo; `traceroute` and `tracert` leverage TTL/Hop Limit along with intermediate device responses. The default probe method can differ across operating systems (UDP/ICMP); hops may not reply due to filters, rate limits, or router control-plane protection policies.

**Safe interpretation:**

- Gateway ping succeeds: ICMP replies were received from the gateway at measurement time; this does not prove DNS/TCP/TLS/HTTP.
- Ping to destination fails while HTTPS still works: completely possible when ICMP is blocked.
- One hop shows `*` while subsequent hops still reply: do not treat that hop as the failure location.
- `mtr` or traceroute shows packet loss at an intermediate hop while the final hop has zero loss: the router may be rate-limiting probe replies; do not use intermediate hop loss as evidence of transit data loss.
- Trace stops at a hop: a sign to investigate from multiple vantage points and router/firewall logs; not enough on its own to blame that device for the outage.

When suspecting MTU/PMTUD issues, check packet sizes and ICMP "packet too big/fragmentation needed" messages using appropriate OS tools and packet capture. VPN/tunnel MTU can be smaller than LAN MTU; **do not** lower MTU system-wide before proving its relationship to the symptom.

## 4. Choosing DNS Tools to Separate Naming from IP Paths

**Question:** Does the client receive the expected records for the hostname, from which resolver, and if we keep the hostname unchanged while selecting a specific IP, does the service work?

Linux:

~~~bash
# If the system uses systemd-resolved
resolvectl status
resolvectl query api.example.com

# Query A, AAAA, and CNAME through the resolver dig uses
dig +noall +answer api.example.com A
dig +noall +answer api.example.com AAAA
dig +noall +answer api.example.com CNAME

# Lookup result via the system resolver library on Linux
getent ahosts api.example.com
~~~

Windows:

~~~powershell
Get-DnsClientServerAddress
Resolve-DnsName api.example.com -Type A
Resolve-DnsName api.example.com -Type AAAA
Resolve-DnsName api.example.com -Type CNAME
~~~

**Classifying DNS responses:**

| Result | Meaning to Distinguish |
| --- | --- |
| A/AAAA present | Address information returned in query context; does **not** guarantee the IP is reachable |
| `NXDOMAIN` | Resolver reports the queried name does not exist from its perspective; could be accurate or due to split DNS/zone config |
| `NOERROR` without the requested record type | The name may exist, but not with the requested A or AAAA record |
| `SERVFAIL` | Resolver could not complete processing the query, possibly due to upstream, DNSSEC, zone, or internal issues |
| Timeout | No valid response received within the timeout: check path to resolver, firewall, overloaded resolver, and DNS transport |
| Different IPs by location | Could be CDN, split-horizon DNS, geo routing, or cache/TTL; does not prove an error on its own |

`dig`/`nslookup` may query a different resolver than the actual application. Browsers can use DNS over HTTPS (DoH) or their own cache; workstations have hosts files; proxies may resolve names on the proxy side. Therefore, when the browser and terminal disagree, verify **the resolution mechanism actually used by the failing application**.

### Properly Comparing "by Name" vs. "by IP" with HTTPS

Suppose DNS publishes the illustrative IP `203.0.113.20`. Commands:

~~~bash
curl -sS -o /dev/null -w 'http=%{http_code} ip=%{remote_ip}\n' --connect-timeout 4 --max-time 12 https://api.example.com/health

# Keep URL, TLS SNI, certificate verification name, and HTTP Host intact;
# only attempt to connect to an IP confirmed to belong to the service.
curl -sS -o /dev/null -w 'http=%{http_code} ip=%{remote_ip}\n' --connect-timeout 4 --max-time 12 --resolve 'api.example.com:443:203.0.113.20' https://api.example.com/health
~~~

If you call `https://203.0.113.20/health` directly, you have changed the hostname in the URL; the client may not send SNI for `api.example.com`, verifies the certificate against the IP, and sends the IP as the HTTP Host. The two requests are no longer equivalent. **Do not add `-k` to bypass certificate verification and then treat that result as proof that HTTPS is healthy.** When using a proxy, `--resolve` on the client may not control the IP the proxy connects to; cross-check proxy configuration and logs.

If the name lookup fails while `--resolve` succeeds on **the same machine, same network, and same URL**, suspicion of DNS strengthens. If one IP succeeds while another IP fails, check which address the client picks, CDN/edge/backend status, protocol, and connection policies; the fault is not necessarily in the resolver.

## 5. TCP: Is the Service Accepting Connections on the Right IP and Port?

**Question:** From the source machine, does a TCP connection to the specific IP:port complete the three-way handshake (`SYN → SYN-ACK → ACK`)?

Windows:

~~~powershell
Test-NetConnection api.example.com -Port 443 -InformationLevel Detailed
Get-NetTCPConnection -State Established
~~~

Linux:

~~~bash
# Requires netcat (nc); supported flags depend on the installed variant
nc -vz -w 4 api.example.com 443

# List TCP sockets and their states
ss -tan
~~~

| TCP Observation | What Can Be Inferred | Next Test |
| --- | --- | --- |
| TCP handshake succeeds | An active TCP path exists to the selected IP:port at measurement time | Test TLS, then HTTP and application operations |
| RST or `Connection refused` | A reply from the destination or an intermediate device rejected the session | Compare destination address, listener, ACL, proxy, and capture |
| Timed out | Handshake did not complete within the wait limit | Check routes, SYN/SYN-ACK via two-ended capture, firewall, NAT, packet loss |
| Sometimes succeeds, sometimes times out | May involve a specific IP/edge, unstable path, load, NAT, or load balancing | Repeat with timestamps, actual IP, source, and connection type |

`Test-NetConnection -Port 443` verifies **TCP**, not TLS certificates, HTTP, or **HTTP/3 over QUIC/UDP 443**. `nc -z` only attempts to open a socket without checking protocol content. Connecting to a hostname may pick A or AAAA; test IPv4/IPv6 separately if differing paths are suspected.

When a TCP connection times out, the client side may see SYN sent without receiving SYN-ACK. There is **insufficient basis** to blame the nearest firewall: packets could be dropped outbound, the destination might not respond, SYN-ACK could be lost on the return path, or NAT/routing could be asymmetric. To pinpoint it, compare captures at two points alongside relevant network logs.

## 6. TLS: Are the Handshake, SNI, and Certificate Correct?

When TCP 443 succeeds but curl or the browser reports a certificate error, **move to TLS inspection**:

~~~bash
# Use the hostname for SNI and certificate name verification.
openssl s_client -connect api.example.com:443 -servername api.example.com -verify_hostname api.example.com -verify_return_error -brief </dev/null

# You can inspect a connection to a specific IP while keeping SNI/hostname:
openssl s_client -connect 203.0.113.20:443 -servername api.example.com -verify_hostname api.example.com -verify_return_error -brief </dev/null

# Curl performs full HTTPS and displays handshake/error details
curl -v --connect-timeout 4 --max-time 12 https://api.example.com/health
~~~

On Windows, `openssl` is only present if installed separately; use `curl.exe -v` or an equivalent TLS tool when OpenSSL is unavailable. When debugging, do not post raw `curl -v` logs if they contain cookies, Authorization headers, or sensitive data.

| TLS Error Group | What to Check |
| --- | --- |
| Certificate expired / not yet valid | System date/time, validity window, and endpoint certificate configuration |
| Certificate name mismatch | URL hostname, SNI, Subject Alternative Name (SAN), virtual host, and CDN/ingress |
| Untrusted CA chain | Intermediate CAs, client trust store, TLS-inspecting proxy, devices with internal certificates |
| Alert or handshake reset | Supported versions/ciphers, TLS policy, mTLS, SNI, middleboxes |
| TCP healthy, TLS fails on one IP/edge | Compare certificate config and TLS policy across endpoints using the same SNI |

TLS success only indicates the session could protect the exchange and passed certificate checks in that test. It does **not** prove the API returns valid data. Conversely, `openssl s_client` does not send an application HTTP request, so it cannot fully replace `curl`.

## 7. HTTP: Once Connected, Which Function Is Actually Failing?

**Question:** What status does the service return, after how long, from which IP, and for which exact method/path? If a user reports "cannot log in", testing a GET on the homepage is insufficient.

Linux/macOS:

~~~bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} ip=%{remote_ip} lookup=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  --connect-timeout 4 --max-time 15 https://api.example.com/health
~~~

Windows PowerShell:

~~~powershell
curl.exe -sS -o NUL -w 'status=%{http_code} ip=%{remote_ip} lookup=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' --connect-timeout 4 --max-time 15 https://api.example.com/health
~~~

Replace `/health` with an actual authorized test endpoint; do not assume every service exposes this path. Curl's timing fields are **cumulative times from the start of the request**: `time_connect` includes earlier stages, `time_appconnect` runs until TLS handshake completion, `time_starttransfer` until the first response byte, and `time_total` until the operation completes. To estimate a single phase, subtract the corresponding milestones and account for proxies/redirects if present.

`status=000` means curl has not received a valid HTTP status code; read **stderr and the exit code** to distinguish name resolution, connection, TLS, timeout, or other issues. By default, curl can exit with code 0 even when HTTP status is 404 or 503 unless fail flags are enabled; always record the HTTP status as well. If the application uses a 302 redirect, determine whether that redirect is expected; do not assume every 3xx is an error.

| HTTP Status / Symptom | Follow-Up Questions to Ask |
| --- | --- |
| 200 but operation fails | Is this the right endpoint/method and business payload? Did another JS/API call fail? |
| 301/302/307/308 | Where does it redirect? Is there a loop, hostname/port/scheme change, dropped cookie, or wrong callback? |
| 401 | Is this expected when unauthenticated, or is the token/SSO invalid/expired? |
| 403 | Which permission policy, WAF, source IP, mTLS, or tenant denied it? |
| 404/405 | Are URL/path right? Does the API support this method? `HEAD` may behave differently from `GET` |
| 429 | Is there a rate limit, quota, or IP/account limit? |
| 500 | Which backend raised the error, and have the request ID and stack trace been captured? |
| 502 | Which upstream did the reverse proxy/gateway get an error from? Check upstream connectivity and logs |
| 503 | Are any backends available, is the service overloaded/in maintenance, or did edge reject it? |
| 504 | At which leg did the gateway wait too long for upstream? Timeout policy or slow backend? |

Running `curl -I` typically sends **HEAD**; you cannot use HEAD to represent a login POST or a GET with identical business logic. If you must reproduce a POST, use an approved test environment/account and safe payload. Browser DevTools helps inspect subrequests, protocol, timing, and status; check the requests that actually fail rather than looking only at the initial HTML page.

## 8. Packet Analysis: Use When High-Level Commands Cannot Distinguish

**Question:** Do packets actually leave the source machine, reach the remote observation point, get a reply, and return? Packet capture lets you observe SYN/SYN-ACK/RST flags, DNS queries/responses, retransmissions, ICMP errors, and some TLS/QUIC metadata.

Linux example, executed on an **authorized interface**; replace `eth0` with the actual interface:

~~~bash
# Inspect only part of each packet and cap packet count to limit excessive collection.
sudo tcpdump -ni eth0 -s 128 -c 80 'host 203.0.113.20 and (tcp port 443 or udp port 443)'

# Observe standard DNS over port 53, if used in this environment.
sudo tcpdump -ni eth0 -s 128 -c 60 'udp port 53 or tcp port 53'
~~~

Useful display filters in Wireshark:

~~~text
dns
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.analysis.retransmission
tcp.flags.reset == 1
tls
quic
http.response.code >= 500
~~~

**Do not over-infer from captures:**

- **SYN sent, no SYN-ACK seen at client:** you still need to observe at the firewall/destination and return path to pinpoint where it was lost; absence at one point does not identify the failing hop.
- **RST appears:** check direction and sender IP, NAT/proxy, and socket state. An intermediate device can forge RST on behalf of the destination.
- **No DNS seen on port 53:** the application may use DoH/DoT, resolver cache, proxy, or already-resolved names; do not claim "no DNS lookup occurred".
- **No HTTP seen in Wireshark:** HTTPS traffic is encrypted; `http.response.code` filters generally will not show TLS-encrypted contents without valid decryption. TLS 1.3 also encrypts much of the handshake/alerts after the initial exchange.
- **UDP 443:** may be QUIC/HTTP3; a successful TCP handshake does not mean a QUIC session succeeds.
- **Capture on the source host:** hardware/offloading or capture tap placement can show segment sizes/checksums different from packets actually on the wire.

Packet captures may contain internal addresses, domains, SNI, cookies, or business payloads if capturing unencrypted HTTP. Limit duration, interfaces, filters, size, and access; collect only within authorized scope and sanitize data before sharing. If saving pcaps, use approved storage locations; do not distribute capture data arbitrarily.

## 9. Logs and Metrics: Confirming Both Ends of the Path

Client-side tools show **what the user observes**; service-side logs and metrics show **how far the request got**. Correlate the two using timestamps (noting timezone), source/destination IPs, hostname, endpoint, and request/trace ID when available.

| Collection Point | Diagnostic Question | Example Signals |
| --- | --- | --- |
| DHCP, switch, Wi-Fi controller | Did the device join the right network, get a lease, and switch normally? | Lease failure, port down, VLAN mismatch |
| DNS resolver/forwarder | Did the query reach the resolver and receive an answer? | Query, rcode, upstream timeout, cache, DNSSEC |
| Router/firewall/VPN/NAT | How were source→destination packets permitted, routed, and translated? | Deny, route change, conntrack/NAT exhaustion |
| Load balancer/ingress/CDN | Did the request reach edge? Which backend did name/SNI/Host map to? | Edge ID, upstream connect/error, TLS alert, 502/504 |
| Backend/app/IdP | Is there a request/trace ID? Which policy and operation failed? | Exception, dependency timeout, 401/403, 500 |
| Synthetic monitor/RUM/APM | In which regions/networks/functions are errors occurring? | Error rate, latency, HTTP status, country/ISP, endpoint |

On Linux, `journalctl` applies when services log to the systemd journal; e.g., `journalctl -u nginx --since '2026-12-08 10:00:00'` only makes sense if an `nginx` unit exists and is the authoritative log source. For containerized or cloud apps, inspect logs where the service actually runs. Account for clock skew between client, proxy, and backend before concluding "no request arrived"; timezone differences and skewed clocks can cause you to search the wrong window.

**What logs do not prove:** No access log at the backend does not prove the client never sent a request; the request could have stopped at DNS, firewall, TLS, WAF, or proxy. A 502 at the proxy also is not enough to blame the backend completely: inspect upstream errors and the hops the request traversed.

## 10. Practical Workflow: Choosing the Next Measurement from Recent Results

~~~text
Specific symptom + URL/method + timestamp + control point
                    |
           Does the machine have valid link, IP, and route?
             | No → NIC / DHCP / VLAN / gateway / VPN / policy route
             | Yes
             v
           Does the hostname resolve properly?
             | No → resolver / split DNS / DoH / cache / proxy
             | Yes (or valid target IP tested)
             v
           Does transport connect to the right IP:port?
             | No → route / ACL / NAT / firewall / listener;
             |      analyze SYN, replies, and return path
             | Yes
             v
           Are TLS/SNI/certificate valid? (if using TLS)
             | No → chain / SAN / time / mTLS / policy / edge
             | Yes
             v
           Does HTTP return expected status/content/action?
             | No → proxy, backend, IdP, WAF, API, dependency
             | Yes → reproduce exact function, environment, and error window
             v
           Correlate logs, metrics, and tests from an independent healthy point
~~~

This diagram shows a typical verification order, **not a mandate to always start from the lowest layer**. If you already have an ingress log showing HTTP 503 for that exact request, you know the request passed several client-side steps and can begin analyzing upstream; no need to run ping first. When evidence is lacking, choose the cheapest, safest test that best distinguishes possibilities at the suspected boundary.

### Practice A: One Branch Can Only Reach the Service by Forced IP

**Hypothetical scenario:** Multiple machines in the Da Nang branch cannot reach `https://api.example.com/health`; Hanoi vantage points work normally.

1. `ipconfig /all` and `route print` on a failing machine show valid IP/gateway; this does **not** rule out DNS.
2. `Resolve-DnsName api.example.com` against the branch corporate resolver returns `SERVFAIL` repeatedly; the same name in Hanoi returns valid A/AAAA records.
3. On that exact failing machine, `curl --resolve 'api.example.com:443:203.0.113.20' https://api.example.com/health` succeeds with a valid certificate and expected business output.
4. Priority suspicion shifts to **the branch DNS resolver/forwarder or name lookup path**, rather than TCP/TLS/HTTP to IP `.20` in that test.
5. Check DNS logs, upstream, split zones, and the scope of affected VLANs; do not unilaterally change resolvers for the entire branch.

**Sample conclusion:** "At the Da Nang branch, the active DNS resolver returns SERVFAIL for the tested hostname; the same machine reaches the endpoint when keeping the hostname and forcing the service IP. Branch DNS/forwarder is suspected; the exact broken DNS component and scope across all apps are not yet concluded."

### Practice B: TCP 443 Works but TLS Fails

**Hypothetical scenario:** `Test-NetConnection api.example.com -Port 443` reports TCP success, but `curl.exe` returns a certificate name mismatch error.

1. Use `curl -v` or `openssl s_client -servername api.example.com -verify_hostname api.example.com` to see the actual certificate and verification failure.
2. Record `remote_ip` or the connected IP; compare against a healthy machine **using the same hostname and access path**.
3. If only one CDN/ingress IP returns the wrong certificate, inspect SNI config, certificate deployment, and virtual host mapping on that IP.
4. Do not use `-k` to bypass the error and declare it resolved.

**Sample conclusion:** "TCP to port 443 succeeded; TLS failed hostname verification, indicating a certificate/SNI issue at the recorded endpoint. No evidence of an HTTP application error yet because requests have not been sent successfully."

### Practice C: HTTP 504, Distinguishing Proxy from Backend

**Hypothetical scenario:** DNS, TCP, and TLS are normal; `curl` receives HTTP 504 after a recurring duration, and ingress logs show a request ID and upstream timeout.

1. Record the exact request ID, timestamp, edge/ingress IP, selected upstream, and response timings.
2. Check upstream logs: did the request reach the backend, was the backend slow to process, or could ingress not connect to the backend?
3. Check health/latency per endpoint, dependencies, and whether one backend/zone is overloaded; compare with successful requests at the same timestamp.
4. Distinguish **gateway timeout policy** from deeper causes of slowness; do not arbitrarily raise timeouts before knowing which layer is failing.

**Sample conclusion:** "DNS/TCP/TLS path to ingress responds; the specific request gets 504 and ingress logs an upstream timeout. Investigate the ingress→backend leg or backend processing using the request ID; root cause not yet determined."

### Practice D: Browser Fails While TCP Probe Succeeds

If the browser negotiates HTTP/3/QUIC on UDP 443 while `Test-NetConnection` only tests TCP 443, the two results can differ without contradiction. Check the actual protocol in DevTools, DNS/proxy/DoH, and browser policies. Where authorized, compare tests over HTTP/2 on TCP vs. HTTP/3 on QUIC under identical conditions; if only QUIC fails, focus on UDP 443, network policies, or edge HTTP/3 support rather than automatically blaming DNS.

## 11. Creating a Handover-Ready Chain of Evidence

During incident investigation, technical notes should state **which question, which test, what result, what can be inferred, and what cannot yet be inferred**. Short template:

~~~text
Timestamp/timezone: ...
Measurement source: machine, OS, source IP, interface, VLAN, VPN, proxy, network/ISP
Logical target: hostname, URL, method, path, business action
Connection target: actual IP, IPv4/IPv6, port, transport (TCP/UDP)
Symptom: verbatim error, HTTP status, or failed action
Control point: different source or same source changing one variable

Question 1: ...
Tool/command and flags: ...
Result: exit code, stderr, IP, status, timestamp/log/trace ID
Assessment and limits: ...

Question 2: ...
Tool/command and flags: ...
Result: ...
Assessment and limits: ...

Provisionally confirmed scope: ...
Priority hypothesis: ...
Not yet verified: ...
Next measurement step, owner: ...
~~~

Example of a strong evidence sequence:

- **Observation:** Testing the same URL from two vantage points: one gets DNS SERVFAIL, the other resolves and completes HTTPS.
- **Distinguishing test:** At the failing point, keep the hostname and force the verified service IP using `curl --resolve`; TLS/HTTP succeed.
- **Bounded inference:** The DNS branch at the failing point is the priority suspect; do not conclude "global DNS failure" without checking other resolvers and regions.
- **Next step:** Check resolver logs, upstream, and impact scope by site/VLAN for the same hostname within the same time window.

Do not paste raw tokens, cookies, Authorization headers, passwords, MFA codes, or customer data into tickets. If packet captures or detailed logs are needed, follow organizational permissions and retention policies. A clear chain of evidence helps network, systems, and application teams collaborate without making guesswork configuration changes.

## 12. Self-Check

**Question 1.** `ping api.example.com` fails, yet `curl https://api.example.com/health` returns the expected result. Is this a contradiction?

**Explanation:** No. ICMP Echo can be filtered while TCP 443/TLS/HTTP work normally. The curl result on the actual endpoint carries more direct weight when the symptom involves HTTPS.

**Question 2.** `Resolve-DnsName` returns two IPs; `Test-NetConnection` by name succeeds; the browser still intermittently times out. What should you do?

**Explanation:** Record the actual IP chosen on each attempt, distinguishing IPv4/IPv6, proxy/DoH, and transport. Repeat `curl` logging the actual IP and test `--resolve` against each IP to detect if failures are isolated to one edge/path.

**Question 3.** `Test-NetConnection -Port 443` succeeds, but the browser reports a certificate error. Has healthy TLS been proven?

**Explanation:** Not yet. TCP connects; use a TLS tool with SNI and hostname verification to inspect the certificate and handshake.

**Question 4.** A client-side capture shows SYN sent repeatedly with no SYN-ACK seen. Can you conclude the gateway firewall is blocking it?

**Explanation:** Not yet. Correlate captures and logs at other points, including outbound path, destination, and return path. SYN-ACK could also be lost on the return path.

**Question 5.** The API returns 503, yet `curl` exits with code 0. Is the measurement tool broken?

**Explanation:** Not necessarily. By default, curl can complete the HTTP exchange and exit 0 when receiving HTTP 4xx/5xx. Always record `http_code` and inspect the response body/business outcome.

**Practice exercise:** Choose an authorized test endpoint and a healthy control machine. Record six observations: (1) IP and route, (2) DNS A/AAAA, (3) transport/IP:port, (4) TLS if HTTPS, (5) HTTP status and timings, (6) relevant logs or packet capture if needed. For each observation, write one sentence on **what has been verified** and one sentence on **what cannot yet be concluded**. Completion criteria: choose the next test based on evidence and identify a specific suspect boundary before making any configuration changes.
