# OSI and TCP/IP Models as an Incident Isolation Map

When a user reports "cannot access the app", that sentence only describes a **symptom**; it does not identify which layer is failing. Wi-Fi connectivity may be normal while the host cannot resolve domain names; DNS may answer properly while TCP is blocked; TCP may connect while TLS is rejected; or HTTP may reach the server yet the application returns error `503`. Diagnostic thinking means isolating each hypothesis with **observable evidence**, rather than changing DNS, disabling firewalls, or rebooting devices by guesswork.

This lesson belongs to the **Diagnostic Mindset** chapter of the **NETWORK_TROUBLESHOOTING** module: practicing a workflow to define symptoms and impact scope, inspect DNS, IP, routing, TCP, TLS, and HTTP, and then use measurement tools, packet analysis, and logs to isolate causes.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain the roles of the **7-layer OSI model** and **4-layer TCP/IP model** as two perspectives on the same communication flow.
2. Map a symptom to one or more layers worth checking, without confusing **where the error is seen** with the **root cause**.
3. Choose minimally invasive tests and correctly read outputs from `ping`, `traceroute`/`tracert`, `dig`, `Test-NetConnection`, `curl`, and packet capture tools.
4. Build an evidence chain from client to service, documenting the conclusion, confidence level, and next verification step.

## 2. What Are the Two Models Used For?

### 2.1. OSI: Dividing the Problem into Seven Observation Angles

OSI is a **reference model** that helps ask "at which function is communication failing?". Not every modern protocol maps rigidly to a single layer; mapping is a thinking tool, not a mandatory implementation rule.

| OSI Layer | Primary Function | Common Examples | Suggested Signs/Checks |
|---|---|---|---|
| **7 — Application** | Protocols and functions used by applications | HTTP, DNS, SMTP, SSH | HTTP status codes, DNS queries, application logs, reverse proxy logs |
| **6 — Presentation** | Data representation, encryption, decryption | TLS is often taught at this layer for intuition | Certificate errors, hostname verification, TLS handshake errors |
| **5 — Session** | Maintaining/tearing down logical sessions | Application session concepts, login sessions, connection reuse | Session expiration, re-login prompts, session management logs |
| **4 — Transport** | Process-to-process delivery via ports; TCP ensures order/reliability, UDP sends datagrams | TCP, UDP; QUIC runs over UDP | TCP SYN/SYN-ACK/RST, port connectivity, retransmissions |
| **3 — Network** | IP addressing and forwarding between networks | IPv4, IPv6, ICMP, routing | Source/dest IP, default route, traceroute, routing table |
| **2 — Data Link** | Frame transmission on local links | Ethernet, Wi-Fi, VLAN, ARP for IPv4 | Link status, MAC, VLAN, neighbor/ARP table, frame errors |
| **1 — Physical** | Signal transmission over physical media | Cables, fiber optics, radio waves, network ports | Loss of carrier, faulty cable, weak Wi-Fi signal, physical error counters |

**Note on Layers 5–7:** On the Internet, applications often handle many session and data presentation functions themselves. Having TLS in HTTPS does not mean every system literally has an "OSI Layer 6 device". HTTP cookies are an application feature even though they represent a session concept. QUIC integrates transport and cryptographic functions over UDP, so forcing it into a single OSI box causes confusion.

### 2.2. TCP/IP: Grouping Aligned with Real Internet Networks

| TCP/IP Model (4 Layers) | Commonly Taught OSI Equivalents | Isolation Question |
|---|---|---|
| **Application** | OSI 5–7 | Are domain name, TLS, HTTP, authentication, and service logic working? |
| **Transport** | OSI 4 | Are the right TCP/UDP protocol, right port, and right connection state in place? |
| **Internet** | OSI 3 | Do IP packets have valid source/destination addresses and a path to the destination? |
| **Link / Network Access** | OSI 1–2 | Does the device connect to the local network and pass frames to the next hop? |

OSI is convenient for **naming incident categories**; TCP/IP aligns closely with **operating protocols and devices**. Both models complement each other. For instance, an "HTTPS error" may belong to DNS, IP routing, TCP, TLS, or HTTP handling, rather than defaulting to a "Layer 7" fault.

### 2.3. What Steps Does an HTTPS Request Go Through?

Suppose a browser needs to open `https://app.example.test/health` (the `.test` domain in this lesson is for illustration only):

```text
User enters URL
       |
       v
Determine proxy/VPN and resolve name (DNS, cache, or hosts)
       |
       v
Select destination IP, source IP, network interface, and route
       |
       v
Transmit via local link, gateway, router, firewall, NAT...
       |
       v
Establish transport (usually TCP:443; HTTP/3 uses QUIC/UDP)
       |
       v
Authenticate and establish secure connection (TLS, if HTTPS)
       |
       v
Send HTTP request -> proxy/load balancer -> application
       |
       v
Receive HTTP response or error at a hop
```

With **HTTPS over TCP**, HTTP messages are protected inside TLS, carried in TCP segments, IP packets, and then link frames. With **HTTP/3**, HTTP runs over QUIC/UDP with no TCP handshake. DNS may come from cache, a hosts file, or DNS-over-HTTPS, so not every page load triggers a fresh UDP/53 query.

Some layers are terminated by intermediaries that open a separate connection: the browser talks to a proxy; a load balancer opens a new TCP/TLS connection to the backend. Therefore, **success on the client → proxy leg does not prove the proxy → application leg also succeeds**.

## 3. Locate the Problem Before Trying Tools

Record **five pieces of information** before running commands:

- **Measurable symptom:** exact message, error code, duration, start time, always failing or intermittent. "Cannot connect" should be made specific as `DNS_PROBE_FINISHED_NXDOMAIN`, `Connection timed out`, certificate error, `HTTP 502`, etc.
- **Impact scope:** one person or a whole room, one host or many hosts, one domain or all services, same VLAN/VPN/ISP or not.
- **Access path:** source IP, IPv4/IPv6, Wi-Fi/wired, VPN, proxy, CDN, DNS resolver, port, protocol, and URL/path.
- **Baseline comparison:** same service from another network, same host to other services, same VLAN with another host, DNS records before/after failure time.
- **Recent changes:** app release, certificate rotation, DNS record edit, ACL/firewall, route, VPN, proxy settings. These are clues, **not yet proof of cause**.

A short, practical recording form during troubleshooting:

| Item | Example Entry |
|---|---|
| Who/where/when | Staff in VLAN 20 at Office A; 09:10–09:30 |
| Exact target | `app.example.test:443`, path `/health` |
| Phenomenon | `curl` reports TCP timeout after 5 seconds |
| Control comparison | Same URL on another VPN connects fine |
| Existing evidence | DNS returns `10.20.8.15`; route goes via `10.10.0.1` |
| Still unknown | Whether SYN is blocked outbound or SYN-ACK is lost inbound |
| Next test step | Cross-check firewall logs and capture at both ends simultaneously |

**Rule:** Each test should distinguish between at least two hypotheses. If the outcome does not narrow down the question, pick another test.

## 4. Move Bottom-Up, Yet Flexibly by Symptom

There is no need to test all seven layers sequentially in every incident. Once `HTTP 503` is received, we know traffic reached an HTTP component; prioritize application and upstream logs over checking the client's cable. When a host fails to get an IP address, start at link, DHCP, and local network.

### 4.1. Layers 1–2: Is the Link Up and Can It Reach the Local Hop?

**Linux:**

```bash
ip -br link                  # interface UP/DOWN, link status
ip -br addr                  # addresses assigned on interfaces
ip neigh show                # known ARP/NDP neighbors
```

**Windows PowerShell:**

```powershell
Get-NetAdapter
Get-NetIPConfiguration
Get-NetNeighbor
```

Check whether the adapter has link, the right VLAN/SSID, and expected IP/netmask and gateway. On Wi-Fi, observe roaming, RSSI, interference, and disconnect counts; on Ethernet, inspect switch/port and error counters when authorized. A neighbor table showing `INCOMPLETE` or `FAILED` may suggest failure to reach the next-hop address, though it depends on timing and traffic.

**Cautious interpretation:** having link and an IP address **does not mean** Internet access works; failing to ping the gateway also **does not prove** Layer 2 is broken, because the gateway may block or rate-limit ICMP.

### 4.2. Layer 3: Source, Destination, and IP Path

**Linux:**

```bash
ip addr
ip route
ip route get 10.20.8.15
ping -c 4 10.20.8.15
traceroute 10.20.8.15       # if tool is available
```

**Windows PowerShell/CMD:**

```powershell
ipconfig /all
route print
ping 10.20.8.15
tracert 10.20.8.15
```

`ip route get` is especially helpful because it reveals the **interface, source IP, and next-hop** the host intends to use. Check VPN/split tunneling, valid source network, more specific routes overriding default routes, and IPv4/IPv6 differences. Paths can also be altered by NAT, policy routing, or firewalls.

`ping` tests **ICMP** reachability, not TCP/443. `traceroute`/`tracert` shows whether certain routers respond to TTL/hop-limit probes; `*` asterisks can appear when a device ignores probes, filters ICMP, or rate-limits replies. Traceroute stopping at a hop is **insufficient** to claim that hop causes the error; compare actual connection tests and telemetry from both ends.

### 4.3. DNS: Does the Target Name Resolve to the Expected Address?

DNS is commonly classified at the **Application layer**, even though a "server not found" result looks like a network connectivity failure.

**Linux/macOS (if tools are installed):**

```bash
dig app.example.test A
dig app.example.test AAAA
nslookup app.example.test
getent ahosts app.example.test   # common on glibc-based Linux
```

**Windows PowerShell:**

```powershell
Resolve-DnsName -Name app.example.test -Type A
Resolve-DnsName -Name app.example.test -Type AAAA
ipconfig /all
```

Answer these questions: **which resolver** received the query; are `A`/`AAAA` results right for the network and timing; how much TTL remains on the record; does internal VPN DNS differ from public DNS; is there `NXDOMAIN` (name does not exist), `SERVFAIL` (query failed to process), or timeout (no reply received)?

**Distinction:** `dig` queries DNS the tool's way; applications may use caches, hosts files, DNS-over-HTTPS, or other resolution mechanisms. Thus `dig` returning right **does not guarantee** the browser uses that IP. Conversely, testing `https://IP-address/` may fail even with good connectivity because HTTPS needs the **hostname for SNI and certificate validation**. With `curl`, `--resolve` lets you test a specific IP while preserving the hostname:

```bash
curl -v --connect-timeout 5 \
  --resolve app.example.test:443:10.20.8.15 \
  https://app.example.test/health
```

This test is only appropriate when you are permitted to connect directly to that IP; a configured proxy may alter the path. It **does not fix DNS** and does not prove all users follow the same route.

### 4.4. Layer 4: Test the Right Protocol and Port

For services running **HTTPS over TCP/443**, a more informative check than ping is a TCP handshake to the exact IP/port.

**Linux:**

```bash
nc -vz -w 5 10.20.8.15 443
curl -v --connect-timeout 5 --max-time 15 \
  https://app.example.test/health
```

**Windows PowerShell:**

```powershell
Test-NetConnection -ComputerName app.example.test -Port 443 -InformationLevel Detailed
curl.exe -v --connect-timeout 5 --max-time 15 https://app.example.test/health
```

In older Windows PowerShell, `curl` may be an alias for `Invoke-WebRequest`; use `curl.exe` to run the real curl binary. `nc`/`dig`/`traceroute` are not present on every Linux distribution; use authorized equivalent tools if missing.

Key outcomes:

| Sign | Reasonable Interpretation | Cannot Conclude Yet |
|---|---|---|
| TCP **SYN → SYN-ACK → ACK** | TCP handshake to the connection endpoint succeeded | Whether TLS, HTTP, or backend works |
| Repeated TCP **SYNs**, no SYN-ACK on client side | No handshake reply received; suspect routing, ACL/firewall, unresponsive host, or lost return path | Exactly which device is blocking |
| Receive TCP **RST** / "Connection refused" | A device/endpoint actively rejected or reset the connection | Whether RST came from target host or an intermediate device |
| TCP connects but reading data times out | Initial transport works; may be stuck at TLS, proxy, upstream, or application | That HTTP processed successfully |
| No UDP response | No reply received for the probe used | "UDP port is closed" if the protocol does not require a reply |

For HTTP/3, QUIC uses **UDP/443**; a TCP/443 test does not represent the entire HTTP/3 path. Likewise, connecting to a port does not prove the application protocol behind that port is valid.

### 4.5. TLS and HTTP: Connection Succeeds, Yet Request Still Fails

**TLS** checks certificate chain validity, trusted CA, domain/SAN, expiry and system time, SNI, and supported versions/ciphers. Test with:

```bash
curl -vI https://app.example.test/
openssl s_client -connect app.example.test:443 \
  -servername app.example.test -verify_return_error
```

`openssl s_client` tests TLS to the endpoint and reports certificate chain details; outcomes depend on the trust store and OpenSSL config on the test host. If the certificate is valid yet the app still fails, check HTTP and downstream logs. Sometimes an internal TLS proxy swaps certificates per organizational policy; verify against the actual path.

You may use `curl -k` **strictly for controlled diagnostics** to compare behavior when bypassing certificate validation, while explicitly noting that result **does not prove a secure connection** and `-k` must not become a permanent workaround.

**HTTP** confirms a server/proxy understood and replied to the request. Some indicators:

| Result | Next Diagnostic Step |
|---|---|
| `200` yet users still see wrong behavior | Check returned **content**, user session, URL, cache, JavaScript/dependent APIs; `200` does not guarantee business correctness |
| `301/302` loops or redirects to wrong host | Inspect redirect chain, hostname, proxy headers, and HTTPS configuration |
| `401/403` | Inspect auth, permissions, tokens, WAF/policy; do not jump to blaming transport |
| `404` | Verify path, application routing, virtual host, and deployed version |
| `429` | Check quota/rate limiting |
| `500` | Check logs/traces of the application handling the request |
| `502` | Check gateway/reverse proxy and upstream connectivity, protocol, and response |
| `503` | Check service status, maintenance, health checks, and resources |
| `504` | Check timeout between gateway and upstream, backend load, and latency |

**Do not over-infer from HTTP codes:** for instance, `502` can come from upstream closing the connection, a TLS mismatch between proxy and backend, or misconfiguration. The status code reveals **which component generated the reply**; afterwards, timestamped logs and request/correlation IDs are required to pinpoint the failing leg.

### 4.6. Look at Latency Too, Not Just Success/Failure

For an HTTPS request using curl:

```bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://app.example.test/health
```

These checkpoints are **cumulative times from the start of the measurement** in seconds, not five independent durations. For example, `time_appconnect - time_connect` approximates the TLS handshake duration on a new connection. Proxies, caches, connection reuse, and the underlying protocol can shift figures from expectations. Repeat measurements, note timestamps, and compare under identical conditions; measurements from a single host do not represent every user group.

## 5. Quick Mapping Table from Symptoms to Hypotheses

| Confirmed Observation | Check First | Next Evidence to Gather |
|---|---|---|
| Adapter reports `Disconnected`, no link | OSI 1–2 | Cable, switch port, Wi-Fi state, physical errors |
| Link up, but IP/gateway abnormal | OSI 2–3 and DHCP (application protocol serving IP assignment) | VLAN, DHCP lease, subnet mask, gateway, ARP/NDP |
| Domain does not resolve; direct IP works with matching protocol | DNS/application | Resolver, A/AAAA/CNAME, cache, split DNS, hosts |
| DNS right; repeated TCP SYN receives no answer | IP/transport, network policy | Bidirectional routing, ACL/firewall, source/target packet capture |
| TCP receives immediate RST | Transport/endpoint | Port listener, firewall mode, load balancer |
| TCP succeeds; TLS reports hostname mismatch/unknown CA | TLS | SNI, SAN, cert chain, trust store, system clock |
| TLS succeeds; HTTP returns `401` | Application | Credentials, session, authentication policy |
| HTTP returns `504` | Application/proxy and path to upstream | Proxy logs, backend latency, timeouts, and TCP between the two components |
| Only one VLAN/VPN fails | Layers 2–4 or network-dependent DNS/policy | Compare source IP, DNS, route, ACL, NAT, proxy against a working group |
| Only IPv6 fails, IPv4 fine | IPv6 path or IPv6 service | AAAA, IPv6 route, IPv6 firewall, server IPv6 listening state |

This table suggests a **starting point**, not a formula that "one fault = one layer".

## 6. Guided Practice: One Group Times Out Accessing an Internal App

**Simulated scenario:** `app.internal.test` is an internal HTTPS application. Users in VLAN 20 at Office A cannot open the page, while users on the management network access it normally. A Linux client in VLAN 20 has IP `10.10.0.25`, gateway `10.10.0.1`; expected service IP is `10.20.8.15`. The values, logs, and outputs below are **constructed for learning**, not real measurements.

**Step 1 — Confirm scope and name resolution:**

```text
$ dig +short app.internal.test A
10.20.8.15

$ ip route get 10.20.8.15
10.20.8.15 via 10.10.0.1 dev eth0 src 10.10.0.25
```

**Conditional conclusion:** the host has the expected source IP and route, and DNS returns the published IP. We do not yet know if packets reach the destination; we cannot rule out return routing or ACLs yet.

**Step 2 — Test transport on the right port:**

```text
$ nc -vz -w 5 10.20.8.15 443
nc: connect to 10.20.8.15 port 443 (tcp) timed out
```

TCP/443 did not complete the handshake from the test host. Do not replace certificates or tweak HTTP yet, because TLS/HTTP have not actually been tested over this connection.

**Step 3 — Capture packets on the client side while repeating the test:**

```bash
sudo tcpdump -ni eth0 'host 10.20.8.15 and tcp port 443'
```

```text
09:15:01  10.10.0.25.54120 > 10.20.8.15.443: Flags [S]
09:15:02  10.10.0.25.54120 > 10.20.8.15.443: Flags [S]
09:15:04  10.10.0.25.54120 > 10.20.8.15.443: Flags [S]
```

The client **transmitted SYNs** but observed no SYN-ACK at this capture point. Interim diagnosis: issue along the path/TCP flow control or destination before handshake completion. To pinpoint where packets drop, ask the administrator to correlate:

- Capture on the destination server or load balancer interface: does SYN arrive? If it arrives, is SYN-ACK sent back?
- Firewall logs/counters matching source IP, dest IP, protocol TCP, port 443, timestamp, and zone; is there a deny policy?
- Return routing back to `10.10.0.25`, inter-VLAN ACLs, NAT, and server listener status.
- Control test to the same IP/port from the working management network to identify differences **by source**.

**Step 4 — Suppose additional evidence appears:** firewall logs report traffic from VLAN 20 to `10.20.8.15:443` was denied by a policy; meanwhile, destination capture sees no SYN from VLAN 20. Only then is there sufficient basis to propose the admin review and fix the **exact approved rule**, followed by re-verifying TCP handshake, TLS, and HTTP. If the firewall allows the packets, keep examining return routes and policies at other hops; never default to blaming the firewall from three SYN lines alone.

**Step 5 — Verify after change:** re-run the same commands, record handshake timings and HTTP status, also test from the control group, and check logs. Close the incident only when **the actual user business request succeeds**, not merely when `ping` works.

### Contrasting Scenario: DNS and TLS

Suppose two hosts on the same network can reach `10.20.8.15:443`, yet `app.internal.test` fails on only one host. Check hosts files/cache, resolver, and `A`/`AAAA` on both machines; use `curl --resolve` to see if binding the hostname to the IP makes HTTPS succeed. If hostname transport works yet `curl` reports `certificate verify failed`, focus on chain/CA, SAN, SNI, and the client's clock. **Do not alter routes or turn off firewalls just because of a generic "cannot access" message.**

## 7. Reading Packet Captures and Logs Properly

When end-to-end tests are insufficient to locate **where packets are lost**, capture at meaningful points and compare timestamps. Only capture systems and traffic flows you are authorized to inspect; avoid collecting or sharing cookies, tokens, or payloads containing sensitive data.

**tcpdump examples:**

```bash
# Observe TCP/443 and UDP/443 (possibly QUIC) to a specific IP
sudo tcpdump -ni eth0 'host 10.20.8.15 and (tcp port 443 or udp port 443)'

# View traditional DNS queries on the chosen interface
sudo tcpdump -ni eth0 'port 53'
```

Useful Wireshark display filters: `tcp.flags.syn == 1`, `tcp.analysis.retransmission`, `dns`, `tls`, `quic`, `http`. The `dns`/`port 53` filters will not reveal DNS queries encrypted via DoH/DoT in the same way. TCP captures can still display handshakes and retransmissions even when HTTPS payloads are encrypted.

| Observation Pattern | Cautious Inference |
|---|---|
| Multiple SYNs, no SYN-ACK on client | Packet loss outbound/inbound or target unresponsive; need additional capture at target hop |
| SYN reaches server, server sends SYN-ACK, client does not see it | Focus on return path, NAT, asymmetric routing, return-path firewall |
| Full TCP handshake, TLS alert appears | Inspect alert type, certificate, SNI, versions/ciphers on both ends |
| HTTP `502` response from reverse proxy | Locate request ID in proxy logs and backend logs; client capture does not reveal backend cause |
| High retransmissions and rising RTT | Inspect packet loss, congestion, Wi-Fi, MTU, and path; do not conclude cause from one sign |

**Three things to align when comparing logs:** timestamps (with timezone and clock skew), IP/port pairs with traffic direction, and request/trace IDs if available. With NAT/proxies, addresses seen at each end may differ. "No packets seen" can also result from capturing on the **wrong interface**, wrong filter, NIC offloading, timing, or routing branch; it is not automatically proof the packet never existed.

## 8. Common Reasoning Traps

1. **"Ping failed means the network is broken."** ICMP may be blocked; test the actual TCP/UDP port and application.
2. **"Ping works means the service is healthy."** ICMP echo measures neither TLS, service ports, nor HTTP status.
3. **"DNS returned the right IP, so DNS cannot be involved."** Applications might use another resolver/cache or choose IPv6 over IPv4.
4. **"Accessing HTTPS by IP fails certificate validation, so the server is down."** SNI and the certificate's hostname still matter; test with the right hostname.
5. **"Traceroute shows asterisks, so that router drops traffic."** Devices may ignore probes while forwarding application traffic normally.
6. **"TCP port open means the API is fine."** A reverse proxy may accept connections while upstream is broken; verify paths and response contents.
7. **"Error appears at Layer 7, so the cause must be at Layer 7."** `502`/`504` can originate from TCP, DNS, or TLS **between proxy and backend**.
8. **"Changing multiple settings at once is faster."** Destroys the evidence chain, makes it hard to tell which change worked, and complicates safe rollback.

## 9. Practice Exercises and Suggested Answers

**Exercise A.** A host receives an IP and can ping its gateway; `dig` returns `NXDOMAIN` for the exact app name, while other services work. What do you check first?

*Hint:* verify spelling of the hostname and internal/public zone; inspect the host's configured resolver, search suffix, VPN/split DNS, cache, and authoritative DNS records. Do not treat successful gateway ping as proof the app works.

**Exercise B.** `Test-NetConnection` reports `TcpTestSucceeded: True` on port 443, yet `curl` reports certificate hostname mismatch. Which layer should be prioritized and what should be tested?

*Hint:* TCP completed to the terminating endpoint, so focus on TLS: hostname, SNI, certificate SAN, virtual host, TLS proxy, and host clock. Do not recommend disabling certificate checks as a "fix".

**Exercise C.** Users receive `HTTP 504` from the gateway, while users on another network receive `200`. Can you conclude the client-side router is broken?

*Hint:* not yet. The client already received an HTTP response from the gateway. Compare routes/proxies by network and inspect gateway logs, upstream connectivity, timeouts, upstream DNS, and backend latency; the gateway may route differently by region/source.

**Exercise D.** Client capture shows repeated SYNs without SYN-ACK. What minimum data do you need before proposing an ACL change?

*Hint:* timestamps, source/destination IPs/ports, bidirectional routes, firewall and destination captures/logs, rule matches/counters, and a control test from a working source. Repeated SYNs only prove the client has not received a TCP reply at the observation point.

## 10. Checklist for Completing an Isolation Session

- [ ] Have a **measurable** symptom description, timestamp, and impact scope.
- [ ] Have an actual path diagram: client, DNS, VPN/proxy, gateway, LB, upstream (as applicable).
- [ ] Have at least one **control comparison** clarifying the difference between working and failing cases.
- [ ] Selected tests matching the real protocol: DNS, IP, TCP/UDP, TLS, HTTP.
- [ ] Every key claim is tied to a command, log, or packet capture, not inferred from a vague message.
- [ ] Recorded open hypotheses and the next test to distinguish them.
- [ ] If config changes are made, have confirming evidence of cause, change owner, and post-fix verification.
- [ ] Final result verified at the **functional level the user needs**, not just ICMP or "port open".

**Key takeaway:** OSI/TCP/IP are **mental maps for choosing where to observe**. Use them to ask "what evidence confirms a leg succeeded, and where does the next leg begin to fail?". A solid conclusion always states verified facts, remaining unknowns, and how to test the next hypothesis.
