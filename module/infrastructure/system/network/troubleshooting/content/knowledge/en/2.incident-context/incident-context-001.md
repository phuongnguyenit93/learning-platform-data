# Specifying Source, Destination, Protocol, Port, and Time of Failure

## Learning Objectives

After this lesson, learners can:

- Turn a vague report such as "cannot access the system" into a verifiable and reproducible network incident description.
- Identify the **source, destination, protocol, source/destination ports, and timestamp** of a communication flow, even when DNS, NAT, VPN, proxies, or load balancers are involved.
- Distinguish between **observed**, **user-reported**, and **assumed** facts to avoid jumping to premature root-cause conclusions.
- Collect evidence using OS commands, connectivity checks, and logs; use that same context to collaborate across network, system, and application teams.

This lesson belongs to the **Incident Context** chapter of `NETWORK_TROUBLESHOOTING`. In the diagnostic workflow from symptoms to DNS, IP, routing, TCP, TLS, and HTTP, recording the right context is the first step. Without knowing where traffic originates, where it goes, and when the error occurs, results from `ping`, `curl`, `traceroute`, or packet captures are easily misinterpreted.

## 1. A Network Incident Must Be Tied to a Specific Communication Flow

Saying "the API is broken" is not enough to investigate. The same domain name can be accessed from different laptops, servers, containers, or network zones; DNS may return multiple IPs; an application may choose IPv4 or IPv6; and a path through a VPN/proxy can be completely different from a direct path.

For TCP or UDP, a flow identifier is commonly described using a **5-tuple**:

```text
(source IP, source port, destination IP, destination port, transport protocol)
```

Example on the client side:

```text
10.20.8.17:51730  ->  203.0.113.20:443  TCP
```

However, a 5-tuple is **not the entire incident context**. You also need to record the service name, the hostname used by the application, connection direction, observation point, timestamp, and symptoms. The same HTTPS connection might complete TCP, fail TLS, or receive HTTP 503; each case leads to a different investigation branch.

> The addresses `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` used in examples are documentation ranges. During hands-on practice, replace them along with `api.example.com` with real addresses/domain names in an environment you are authorized to test.

## 2. Five Mandatory Information Groups

| Group | What to record? | Why is it needed? |
| --- | --- | --- |
| **Source** | User/application, host or pod, source IP, network/VLAN/namespace, VPN/proxy, where the test was run | Pinpoint the exact traffic origin and applicable network policies. |
| **Destination** | Service name/FQDN, resolved IP **at the time of failure**, actual destination IP, environment, and path via VIP/LB if known | Avoid testing the wrong host or wrong backend due to DNS, load balancing, or CDN. |
| **Protocol** | IPv4/IPv6, TCP/UDP/ICMP; application protocol such as DNS, TLS, HTTP/1.1, HTTP/2, HTTP/3 if verified | Choose tests appropriate for the failing layer. |
| **Port** | Destination port and source port if observed; specify TCP or UDP | Filter the exact flow in firewall rules, logs, sockets, or packet captures. |
| **Time** | Full date and time, timezone/UTC offset, duration, failure window, frequency, and clock source | Correlate events across devices, gateways, load balancers, and servers. |

In addition to the five groups above, record **expected behavior**, **actual outcome**, **impact** (how many users, which networks, continuous or intermittent), and **evidence**. This information helps prioritize investigation, rather than replacing the five mandatory groups.

### 2.1. Source: Stand on the Exact Side Originating the Failure

A "client" may be a user's browser, a CI job, a container, a pod, a virtual machine, or a proxy connecting to downstream systems on the client's behalf. Record both the **logical identity** and the **network identity** of the source:

- Device/application name, version, or workload; for example `laptop-sales-07`, namespace/pod, or service account if relevant.
- IP of the interface actually sending packets, IP family (IPv4/IPv6), internal network, zone/VLAN/subnet; access method such as Wi-Fi, LAN, or VPN.
- Egress IP after NAT if evidenced, proxy address if the application goes through a proxy, and the location where the test is executed.

For example, a client has private IP `10.20.8.17`, but an Internet-edge firewall may only see a public NAT IP. **Do not infer** the post-NAT egress IP or source port from the private IP; cross-check the NAT device, egress logs, or measurements from the exact observation point.

With Kubernetes, running `curl` on a node is not equivalent to running it from a pod: network namespace, DNS, policies, and egress paths may differ. With a browser, you need to know whether the user is using a VPN, system proxy, or custom proxy configuration.

### 2.2. Destination: Distinguish Hostname, IP, VIP, and Backend

A request to `https://api.example.com/health` may follow this path:

```text
Application -> DNS -> proxy/egress -> VIP/CDN/LB -> backend -> service
```

At minimum, capture the **FQDN requested by the application** and the **IP used in that specific attempt**. DNS A/AAAA records can return multiple addresses and vary by time, location, or resolver; a query run after the incident is not guaranteed to return the IP used when the failure occurred.

When investigating HTTPS, also distinguish:

- **TCP destination:** IP:port that the socket actually connects to.
- **TLS SNI:** hostname sent by the client in the TLS handshake (if present; may be obscured in some configurations).
- **HTTP Host or HTTP/2 `:authority`:** logical target name in HTTP.
- **Backend:** final processing host behind the proxy/load balancer, sometimes different from the public IP.

These values can differ in a proxy or gateway architecture. Record the values observed in logs/traces instead of assuming they are identical.

### 2.3. Protocol: Identify the Right Layer to Avoid Running the Wrong Test

| Observation need | What can be used | Things to note |
| --- | --- | --- |
| Standard HTTPS access | Destination TCP 443, then TLS and HTTP/1.1 or HTTP/2 | TCP reachability **does not prove** TLS and HTTP work. |
| HTTP/3 (QUIC) | Destination UDP 443 | Testing only TCP 443 may miss failures on UDP/443. |
| Traditional DNS | Usually UDP/53; may be TCP/53 | DNS over HTTPS (DoH) or TLS (DoT) uses different transport paths. |
| Testing with `ping` | ICMP or ICMPv6 | ICMP **has no TCP/UDP ports**; successful ping does not guarantee HTTP works, and failed ping is insufficient to conclude the service is down. |

Do not write vaguely "HTTPS port 443" if you do not yet know whether the connection actually uses TCP or QUIC/UDP. Similarly, `curl` reporting a certificate error is evidence at the TLS layer; an HTTP 502/503 is a response from the HTTP layer and does not automatically prove the network path is blocked.

### 2.4. Port: Record Both Sides and Traffic Direction

The **destination** port usually indicates the intended service, such as `TCP/443`, `TCP/22`, or `UDP/53`. The **source** port is usually dynamically assigned by the OS (ephemeral port), for example `51730`; each attempt may use a different port. When correlating firewall state, NAT translations, or packets, the source port helps match an exact connection session.

Always record the direction `client IP:source port -> server IP:destination port` along with the transport protocol. On the client side, `10.20.8.17:51730 -> 203.0.113.20:443 TCP`; after NAT, the server may see a different source tuple. If collecting logs from two locations, clearly note **pre-NAT or post-NAT** so they are not compared incorrectly.

For ICMP, record **type/code**, source/destination IPs, and time instead of ports; do not invent "port 0".

### 2.5. Time: Precise Enough to Correlate Logs

Record date, hour, minute, second, timezone, and **clock source**, preferring ISO 8601:

```text
Client attempt: 2026-12-08T09:42:17.350+07:00
Same time in UTC: 2026-12-08T02:42:17.350Z
Failure window: 2026-12-08T09:40:00+07:00 to 2026-12-08T09:48:00+07:00
Test duration: 15 seconds; 4/4 attempts timed out
```

"Yesterday around 9 AM" or "09:42" is insufficient to correlate logs across multiple systems. Record the **operation start time**, **error receipt time**, **latency**, **first/last failure time**, and retry timestamps. If intermittent, also record successful attempts for comparison.

Logs may use UTC, local time, or timestamps without a timezone. Check NTP/clock skew when client and server traces do not align; if a host is known to be off by ~90 seconds, record the offset explicitly and do not present timestamps as exact.

## 3. Collecting Context in a Verifiable Order

### Step 1 — Ask and Record Symptoms at the Exact Source

Before changing DNS, firewall rules, or routing, confirm: which user/application is failing, which network they are on, which endpoint they access, which HTTP method if relevant, the exact error, time, frequency, and scope of affected users. Request the verbatim error message or HTTP status **after masking sensitive data**.

Place a **failing** attempt alongside a **successful** attempt from the same source or a control source. Differences in IP, DNS resolver, VPN/proxy, IPv4/IPv6, or time can be key clues; do not assume two tests take the same path.

### Step 2 — Identify Addresses, DNS, and Routes as Seen from the Client

On Linux (replace placeholders with actual targets):

```bash
date --iso-8601=seconds
ip -br addr
getent ahosts api.example.com
dig +time=2 +tries=1 api.example.com A
dig +time=2 +tries=1 api.example.com AAAA
ip route get 203.0.113.20
```

`getent` shows the OS name-lookup perspective across multiple configured mechanisms; `dig` queries DNS directly, so the two results can differ when a host uses a hosts file, cache, or dedicated resolver. `ip route get` shows the route/interface and source address the kernel intends to use toward the chosen IP; it does **not** confirm the post-NAT IP, nor does it prove packets reach the server.

On Windows PowerShell:

```powershell
Get-Date -Format o
Get-NetIPAddress
Resolve-DnsName -Name api.example.com -Type A
Resolve-DnsName -Name api.example.com -Type AAAA
Test-NetConnection api.example.com -Port 443 -InformationLevel Detailed
```

`Test-NetConnection -Port` tests the ability to establish **TCP** to the target. A successful result does not verify TLS, HTTP, certificates, or the UDP path for HTTP/3. If a domain returns multiple IPs, record the IP selected for that test rather than only the DNS list.

### Step 3 — Reproduce the Application Request and Save the Output

From the exact failing host/network zone, when authorized to run the test:

```bash
curl -sS -v --connect-timeout 5 --max-time 15 -o /dev/null -w 'remote_ip=%{remote_ip} local_ip=%{local_ip} local_port=%{local_port} http_code=%{http_code} connect_s=%{time_connect} tls_s=%{time_appconnect}\n' https://api.example.com/health
```

Record timestamps before/after the command, exit code, `remote_ip`, `local_ip`, `local_port`, HTTP code, and error message. `time_connect` is the time until TCP connection completion; `time_appconnect` reflects when the TLS handshake completes when applicable, not the standalone TLS handshake duration. If the connection is not established, subsequent timing metrics may be 0 or meaningless.

`curl` can be affected by environment proxies, `NO_PROXY`, TLS version, and DNS resolution behavior. Record them if relevant. For authenticated APIs, avoid copying tokens, cookies, URLs containing personal data, or sensitive headers into tickets; `-v` may print headers that must be redacted before sharing. Do not disable certificate verification with `-k` just to make a test "succeed."

If you need to test a specific IP while keeping the hostname for TLS/HTTP, you can use:

```bash
curl -sS -v --connect-timeout 5 --max-time 15 --resolve api.example.com:443:203.0.113.20 https://api.example.com/health
```

This is an **intentional IP-pinned test**; clearly distinguish it from a normal DNS-based request, and do not use its result to claim all IPs of the service are healthy or unhealthy. If an HTTP proxy is present, verify that the test actually uses the intended IP rather than merely connecting to the proxy.

### Step 4 — Capture Sockets or Packets During Reproduction

Example on Linux:

```bash
sudo ss -tnp
sudo tcpdump -i any -nn -tttt -c 30 'host 203.0.113.20 and (tcp port 443 or udp port 443)'
```

`ss` lets you observe address/port pairs, socket states, and processes (depending on privileges and sampling timing). `tcpdump` requires appropriate privileges; restrict the IP, port, packet count, and duration to avoid over-collection. `-tttt` prints timestamps in the executing machine's timezone: you must record the timezone and capture point. Do not export or share payloads containing sensitive data when only headers/timing are needed.

With TCP, repeated SYNs with **no SYN-ACK seen at the capture point** indicate that the measuring host has not received a handshake reply. That evidence alone is **insufficient** to conclude which side's firewall is blocking: it could also be routing, NAT, an unresponsive destination, or the return path. Pinpointing where packets are dropped requires comparing observation points along the path.

If traffic traverses a load balancer, reverse proxy, or NAT, correlate hop-by-hop logs using timestamps, request ID/trace ID (if present), addresses/ports, and source/destination mappings. A connection from client to proxy and a connection from proxy to backend are **two separate flows**; do not match them using an identical 5-tuple.

### Step 5 — Correlate Evidence and Update Hypotheses

Use the small table below to guide the investigation; these are interpretations based on **collected evidence**, not absolute conclusions:

| Observed evidence | Next group to check |
| --- | --- |
| Name query returns no valid IP or resolver times out | Resolver, DNS configuration, records, path to DNS server, TTL/cache |
| Destination IP exists but no TCP handshake response received at source host | Routing, ACL/firewall, NAT, forward/return path, destination listening state |
| TCP establishes but TLS handshake fails | SNI, hostname, certificate chain, TLS policy, protocol compatibility, clock |
| TLS completes but HTTP returns 502/503 | Gateway/LB, upstream, application, health check, quota, or backend error |
| Only one network/VPN fails while others work | Split-horizon DNS, egress/NAT, source-based policy, network-specific routing or proxy |

## 4. Incident Context Report Template

Use a standardized template for tickets, on-call channels, or incident records. Any value without evidence must be marked **"unverified"** so recipients do not assume it was already checked.

```yaml
incident_id: INC-20261208-014
reported_symptom: "Cannot call API; curl reports Connection timed out"
expected_behavior: "GET /health returns HTTP 200 within 2 seconds"
observed_behavior: "Unable to establish TCP connection within 5 seconds"
impact: "4/4 attempts on laptop in VPN A network; external network not yet tested"
source:
  workload: "laptop-sales-07"
  location: "VPN A, Linux client"
  source_ip_before_nat: "10.20.8.17"
  source_port_observed: 51730
  egress_public_ip: "unverified"
destination:
  fqdn: "api.example.com"
  resolved_ip_at_test: "203.0.113.20"
  destination_port: 443
  ip_family: "IPv4"
  proxy_or_lb: "unverified"
protocol:
  transport: "TCP"
  application: "HTTPS expected; did not reach TLS"
time:
  start: "2026-12-08T09:42:17.350+07:00"
  end: "2026-12-08T09:42:22.350+07:00"
  client_clock_sync: "unverified"
evidence:
  - "DNS returned 203.0.113.20 at time of reproduction"
  - "Source-side tcpdump saw SYN retries, no SYN-ACK"
  - "No egress firewall/NAT logs collected yet"
next_check: "Correlate NAT/route and packets at egress point, then destination side"
```

The hypothetical example above allows others to reproduce the exact source/destination and see what remains unverified. It **does not assert** that the firewall blocked traffic. In practice, save the exact commands, tool versions, request/trace IDs, log files, or evidence paths per operational policy; avoid recording personal IPs, tokens, and user content unnecessarily.

## 5. Analysis Example: Two Failures with the Same URL but Different Failure Points

**Scenario A — TCP timeout.** At `2026-12-08T09:42:17+07:00`, a client on VPN `10.20.8.17:51730` attempts to reach `api.example.com`, which resolved to `203.0.113.20:443/TCP`. DNS returns an address, `curl` times out connecting; client-side capture sees multiple SYNs without SYN-ACK. At this point, we only know the failure occurs **before completing the TCP handshake at the source host**. The next step is to check routing and egress NAT, compare packet captures at both ends if possible, and check rules matching the exact 5-tuple and timestamp.

**Scenario B — HTTP 503.** Same client, FQDN, and TCP/443, but at `2026-12-08T10:05:03+07:00`, another attempt completes TCP and TLS and receives `HTTP 503` from the gateway. This cannot be described as "unable to connect to port 443" in the same sense as Scenario A. You must record the HTTP status, request ID, and timestamp; then inspect backend health, proxy logs, and application logs. Even though the URL is identical, the destination IP and backend still need to be recorded because DNS or the LB may have chosen a different target.

The key point is that **a good description does not guess the cause**. It separates what happened, which layer has evidence, and where the next measurement should be placed.

## 6. Common Reporting Mistakes and How to Fix Them

| Imprecise report | Actionable wording |
| --- | --- |
| "Server down since morning" | "Client in VPN A hit TCP timeout to `203.0.113.20:443/TCP`, 09:40–09:48 UTC+07, 4/4 attempts." |
| "Ping works so network is fine" | "ICMP echo responded; TCP/443, TLS, and HTTP connectivity unverified." |
| "Port 443 is already open" | "Verify rule by source, destination IP, **TCP/UDP**, connection direction, timestamp, and NAT/LB point." |
| "DNS is pointing correctly" | "At reproduction, client/resolver X returned A=`203.0.113.20`; also check AAAA and actual connected IP." |
| "Log at 9 AM" | "Log at `2026-12-08T02:42:17Z`, equivalent to `09:42:17+07:00`; confirm clock sync." |
| "No packets seen on server" | "Capture on interface Y with filter Z during window T saw no packets; correlate path and capture point." |

## 7. Self-Check Exercise

Someone reports that around "2 PM" they could not open an internal page over VPN, while a colleague in the office accessed it normally. Collect and rewrite the incident context **before proposing any DNS or firewall changes**.

1. Confirm the exact device, source IP, VPN type, FQDN/URL (with sensitive info masked), A/AAAA IP actually used by the application, and transport port/protocol.
2. Reproduce with full timestamps including UTC offset, record the error message, attempt count, time window, which TCP/TLS/HTTP stage failed, and clock source.
3. Record the observation point (VPN host, gateway, or backend), 5-tuple at that point, changes if NAT/proxy exists; take a successful sample from the office for comparison.
4. Mark facts as "verified" and "unverified", then propose **one next measurement** that distinguishes between two hypotheses—such as comparing DNS and actual destination across both networks or checking SYN at the VPN gateway.

**Completion criteria:** another engineer can read the record, know the exact **who/where -> which service/IP -> via which protocol and port -> when -> what was observed**, and repeat the test without guessing context. Only after collecting those facts should you isolate DNS, routing, TCP, TLS, or HTTP and decide whether any configuration change is needed.
