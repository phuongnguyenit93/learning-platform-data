# Distinguishing a Non-Listening Port from Firewall-Dropped Packets

## Learning Objectives

This lesson belongs to the **Hands-On Troubleshooting** chapter of the **NETWORK_TROUBLESHOOTING** module. The module trains a disciplined network troubleshooting workflow moving from symptom identification and blast radius to DNS, IP, routing, TCP, TLS, and HTTP; using measurement tools, packet analysis, and logs to isolate root causes **instead of changing configuration by guesswork**.

When an application fails to connect to `host:port`, two common explanations are:

1. **No process is listening** on the exact address, port, protocol, and network namespace.
2. **Packets are blocked by a firewall or network policy** before the connection completes.

While these two cases can produce different TCP outcomes, they **must not be mechanically equated** with `Connection refused` versus `Connection timed out`. A firewall can actively emit a TCP `RST` (`REJECT`), a router/NAT/LB can synthesize an `RST` on behalf of a backend, a host with a running listener can still fail to reply due to SYN backlog or return-path issues, and a process listening on `127.0.0.1` is not listening on the Pod or VM address.

After completing this lesson, learners will be able to:

- Explain TCP `SYN → SYN/ACK → ACK`, `RST`, retransmissions, and the differences between **connect refused**, **connect timeout**, **network unreachable**, and **HTTP/TLS failure**.
- Read and correlate **client tests, server listening sockets, two-sided packet captures, routes/ARP/ND, firewall counters, and flow logs** to pinpoint where packets stop.
- Identify a listener by **exact bind address, IP family, transport protocol, port, PID, and namespace**, rather than just checking process names.
- Distinguish **firewall DROP, REJECT with TCP reset, and REJECT with ICMP** as well as stateful vs. stateless policies across hosts, routers, cloud platforms, containers, and Kubernetes.
- Use `ss`, `nc`, `curl`, `tcpdump`, `tshark`, `nft`/`iptables`, `ip route`, and PowerShell in a controlled way to gather evidence without disabling firewalls.
- Analyze exceptions such as misconfigured NAT port forwarding, return-path drops, broken IPv6 `AAAA`, Docker published ports, Kubernetes `Service`/`EndpointSlice`/`NetworkPolicy`, load balancers/ingress, and service meshes.
- Build an **isolated Linux network-namespace lab** demonstrating three states—no listener, `DROP`, and `REJECT`—verified with PCAPs and logs, always including cleanup commands.
- State conclusions calibrated as **Observed / Inferred / Confirmed**, proposing remediations only with defined scope, approval, and appropriate security testing.
- Execute a 16-step runbook, solve counter-evidence scenarios, and complete exercises with answer keys.

> **Key takeaway:** An error returned by a client command only describes **what the client observed**. To claim "the server is not listening" or "a firewall blocked it," you must verify **the exact endpoint, the actual path, and the component generating the response or dropping the packet**.

## 1. Opening Scenario: One TCP Port, Three Outcomes

Suppose `api.example.test` resolves to `198.51.100.20` and a client attempts a TCP connection to port `8443`:

```text
Attempt A:
  client -> SYN 198.51.100.20:8443
  server -> RST,ACK
  client -> "Connection refused"

Attempt B:
  client -> SYN 198.51.100.20:8443
  ... SYN retransmissions, no reply visible at client
  client -> "Connection timed out"

Attempt C:
  client -> SYN 198.51.100.20:8443
  firewall -> RST,ACK (active TCP reject)
  client -> "Connection refused"
```

**Attempts A and C look identical to the client**, yet A may stem from the server kernel having no TCP listener, while C stems from a firewall `REJECT`. In B, packets may be dropped at a host or router, or fail due to bad routing, missing neighbor resolution, broken return paths, a down backend, a broken LB, or a misplaced PCAP.

**Investigation goal:** For an identified flow, answer three questions: (1) Did `SYN` leave the client? (2) Did `SYN` reach the interface/network namespace of the right server? (3) Who emitted `RST`/ICMP, or at which hop were packets dropped?

## 2. TCP Model and Port States

### 2.1. An "Open Port" Requires Specific Conditions

A TCP listener is a socket bound and listening on a specific combination of **network namespace + local IP/interface binding + port + protocol/IP family**. For example:

- `127.0.0.1:8443`: IPv4 loopback only within that namespace.
- `0.0.0.0:8443`: IPv4 wildcard, subject to routing, firewall, and namespace constraints.
- `[::1]:8443`: IPv6 loopback.
- `[::]:8443`: IPv6 wildcard; whether it accepts IPv4-mapped addresses depends on `IPV6_V6ONLY` and OS configuration.
- `10.20.1.15:8443`: only that address if properly bound.

Not seeing a listener via `ss` in the **host namespace** does not prove no listener exists inside a container/Pod namespace, or that a socket has not been passed via file descriptor from `systemd` socket activation.

### 2.2. TCP Three-Way Handshake

```mermaid
sequenceDiagram
  participant C as TCP client
  participant S as TCP server (listener)
  C->>S: SYN seq=x
  S-->>C: SYN, ACK seq=y ack=x+1
  C->>S: ACK ack=y+1
  Note over C,S: TCP established in state on both sides
  C->>S: TLS ClientHello or HTTP request follows
```

Completing a TCP handshake confirms **transport reachability to the listening socket** on that leg; it does not prove valid TLS trust or working HTTP/gRPC application routing.

### 2.3. No Listener: TCP Usually Replies with `RST`

On most TCP stacks, when a host receives a `SYN` addressed to one of its own IPs/ports with **no matching listening TCP socket** and no prior firewall policy blocking it, the kernel emits `RST,ACK`. The client typically receives `ECONNREFUSED` and displays `Connection refused`. However:

- Many firewalls/systems `DROP` before the kernel reaches the no-listener check.
- An LB, NAT device, or proxy can actively reset before traffic reaches the backend.
- A listening socket can reject/close due to policy, overload, shutdown, or later-stage resets.
- Certain security appliances synthesize `RST` packets spoofing the backend's source IP.

**Therefore:** `RST` proves *some component refused or reset the connection*, **not automatically** that the process is not listening.

### 2.4. `RST` at Connect vs. `RST` After Connection Establishment

| Timing | Example | What to check |
|---|---|---|
| `RST` immediately after `SYN`, no `SYN/ACK` | Connect refused or active reject | Server listener, firewall `REJECT`, LB/NAT |
| `RST` after `SYN`/`SYN-ACK`/`ACK` | Connection reset once established | Application close, proxy idle reset, TLS/HTTP failure, policy |
| `RST` mid-response | Midstream abort | Sender identity, seq/ACK, app/proxy logs |
| `RST` after long idle period | Expired keepalive/conntrack/LB idle | Connection pool lifetime, NAT state, stale socket |

Do not lump all of these under a single "port closed" cause.

### 2.5. No Reply: Timeout Does Not Automatically Mean Firewall

The client emits one or more `SYN` packets, sees no matching `SYN/ACK`, `RST`, or ICMP error, and hits a connect timeout. Possible causes include:

- Firewall `DROP` on client `OUTPUT`, transit/router `FORWARD`, host `INPUT`, or eBPF/CNI.
- Wrong/blackhole route, missing ARP/IPv6 ND, misconfigured tunnel/VPN, unreachable subnet.
- `SYN` reaches backend, but `SYN/ACK` never returns due to asymmetric routing, NACLs, or stateful conntrack.
- Backend is down or its interface is unreachable.
- LB blackhole/missing target, SNAT exhaustion, or wrong post-NAT destination.
- Capture filter error or wrong namespace—replies actually occurred elsewhere.
- `SYN` backlog/resource exhaustion or middlebox policy suppressing expected replies.

Do not treat `timeout=2s` in `nc` as an accurate measurement of OS `SYN` retransmission timing. Tool-level timeouts often abort TCP connect early.

## 3. `DROP` vs. `REJECT`: Firewalls Can Produce Both Timeouts and Refusals

### 3.1. `DROP`: Silently Discarding Packets per Rule

```text
Client                        Firewall                  Server
  SYN ------------------------> [DROP]
  SYN retransmit -------------> [DROP]
  ... connect timeout expires
```

If `DROP` occurs at an upstream router, server capture sees no `SYN`. If `DROP` happens on the host's `INPUT` chain, **a host ingress capture may still show the `SYN`** because packet capture taps occur before or outside certain filtering hooks. Concluding accurately requires knowing the capture tap point and Linux netfilter/eBPF hook ordering.

### 3.2. `REJECT`: Actively Sending an Error

```text
Client                        Firewall                  Server
  SYN ------------------------> [REJECT tcp-reset]
  RST,ACK <-------------------- [firewall-generated]
  client: Connection refused
```

A firewall may also `REJECT` with ICMP administratively prohibited or port unreachable depending on policy, yielding different client messages (network/host unreachable, permission denied, or connect error depending on OS stack). **Never infer firewall action type from an error string alone.**

### 3.3. Stateful vs. Stateless

- Stateful firewalls track connections and permit return traffic matching `ESTABLISHED/RELATED`, yet can still drop initial `SYN` or invalid flows.
- Stateless ACLs generally require explicit rules in **both directions**, including ephemeral return ports.
- Host-level `INPUT`, `OUTPUT`, and router `FORWARD` chains govern distinct datapaths.
- Cloud security controls carry distinct semantics: Security Groups, NACLs, NSGs, VPC firewalls, Kubernetes `NetworkPolicy`, WAFs, and service mesh authorization cannot be treated identically.

An `ACCEPT` in a flow log merely means **the policy at that observation point permitted the flow per that source's semantics**—not that the TCP handshake or HTTP call succeeded.

### 3.4. Why Port Scans Yield Only Observed Classifications

Scanning tools report labels such as `open`, `closed`, `filtered`, or `open|filtered` based on packet responses. These reflect **observations from one vantage point at one instant**, not a definitive inventory of processes, services, or firewall rules. Rate limiting, SYN cookies, IPS, reverse path filtering, or DDoS mitigation can alter responses for a given source.

## 4. Investigation Diagram by Observation Point

```mermaid
flowchart LR
  A["Client process<br/>curl/nc + logs"] --> B["Client kernel<br/>SYN, route, OUTPUT"]
  B --> C["Network path<br/>ACL/LB/NAT/router/VPN"]
  C --> D["Server ingress<br/>PCAP before filtering?"]
  D --> E["Host firewall/CNI<br/>INPUT/eBPF"]
  E --> F["TCP listener<br/>IP:port/netns/PID"]
  F --> G["TLS / HTTP / gRPC handler"]
  B -. "Capture A" .-> L["Correlate time<br/>tuple + sequence"]
  D -. "Capture B" .-> L
  F -. "ss / process logs" .-> L
  C -. "flow/policy logs" .-> L
```

The **start and end observation points** must align closely within the same incident window; capturing at the server after the fault ended does not refute an earlier firewall block of `SYN`. Before correlating PCAPs, normalize UTC/clock offsets and check whether NAT or proxies rewrote tuples.

## 5. Safe Preflight Before Testing Connectivity

### 5.1. Document the Exact Test Target

Practice example using documentation addresses:

```text
Hostname                : api.example.test
Resolved A               : 198.51.100.20
Resolved AAAA            : 2001:db8::20
Expected TCP port        : 8443
Client location          : VM-a / subnet-client / zone-a
Server location          : VM-b / subnet-backend / zone-b
Test protocol            : HTTPS/TCP (not UDP)
Expected app endpoint    : GET /healthz (read-only)
UTC time window          : 2026-12-08T02:10:00Z..02:12:00Z
Request / trace ID       : req-lab-03 (if HTTP layer reached)
Firewall change authority: NONE for read-only investigation
```

`198.51.100.0/24` and `2001:db8::/32` are documentation ranges, not live production endpoints. Only test authorized hostnames/IPs within approved probe counts; never scan port ranges or send traffic exceeding system limits.

### 5.2. Questions to Lock Down

1. Have you verified **DNS A/AAAA and the actual IP** seen by the failing client?
2. Are proxies, VPNs, LBs, service meshes, NAT, or port forwarding present?
3. Is port `8443` **TCP**, rather than UDP/QUIC?
4. Are you testing from the **exact client network, namespace, identity, and IP family**?
5. Are you investigating the current failure or logs from before a deployment?
6. Do you have permissions to inspect processes/listeners, firewalls, and packet metadata?
7. Do URLs, logs, or captures contain sensitive data needing redaction?
8. Could health checks or probes follow a different path than real user traffic?

### 5.3. One-Variable-at-a-Time Principle

A `curl --resolve` probe intentionally bypasses DNS; it compares **connectivity to a known VIP**, not production DNS health. Testing from a bastion bypassing the WAF takes a different path than customers and does not prove the client path works. Never generalize a single successful connect to all cohorts.

## 6. Client-Side Tests: Reading Results Without Overreaching

### 6.1. Linux/macOS: TCP Connect Tests

```bash
# Only against owner-authorized host:port.
nc -vz -w 2 198.51.100.20 8443

# When nc is absent, curl against an actual HTTPS endpoint:
curl -v --connect-timeout 2 --max-time 5 \
  --noproxy '*' https://api.example.test:8443/healthz
```

`nc` implementations (OpenBSD, `netcat-traditional`, Nmap `ncat`) differ in flags, exit codes, and error messages; `-w 2` imposes an application-level wait limit rather than the OS TCP retry schedule. `nc -z` sends no HTTP, testing only TCP connect. `curl` proceeds to TLS and HTTP once TCP connects; a certificate error is **distinct** from `Connection refused`.

### 6.2. Pinning an IP While Preserving HTTP `Host` and TLS SNI

```bash
curl -v --connect-timeout 2 --max-time 5 --noproxy '*' \
  --resolve api.example.test:8443:198.51.100.20 \
  https://api.example.test:8443/healthz
```

`--resolve` instructs `curl` to dial the specified IP for that `hostname:port` while keeping the URL hostname for SNI and `Host`; this diagnostic test **consciously bypasses DNS**. Do not treat `curl https://198.51.100.20 -H 'Host: api.example.test'` as equivalent because SNI and certificate identity differ.

### 6.3. Distinguishing Common Client Outcomes

| Client observation | Layer reached | Next step |
|---|---|---|
| Immediate `Connection refused` on connect | TCP connect refused/reset, likely `RST` | Capture SYN/RST on both ends; `ss` listener; `REJECT` rules |
| `Connection timed out` | Connect did not complete before deadline | SYN/SYN-ACK/ICMP at client/server, forward/return policy |
| `No route to host / Network unreachable` | Local routing/neighbor or ICMP error | `ip route get`, neighbor table, ICMP/routing |
| `SSL certificate problem` | TCP usually reached a TLS endpoint | SNI, cert chain, trust, hostname; do not blindly edit firewall |
| HTTP `404`/`403`/`503` | HTTP response received from a component | L7 route/WAF/proxy/app logs, response origin |
| gRPC `UNAVAILABLE` | RPC reported unavailability | gRPC status/trailers, stream/proxy/backend logs |

**Refused does not prove no listener; timeout does not prove firewall drop.** Both are starting points for investigation, not final root-cause verdicts.

### 6.4. Checking DNS and IP Family

```bash
dig +short A api.example.test
dig +short AAAA api.example.test

# Only when both paths have authorized endpoints and testing is permitted.
curl -4 -v --connect-timeout 2 --max-time 5 \
  --noproxy '*' https://api.example.test:8443/healthz
curl -6 -v --connect-timeout 2 --max-time 5 \
  --noproxy '*' https://api.example.test:8443/healthz
```

If IPv4 is refused while IPv6 times out, they may hit two distinct endpoints with separate policies and listeners. Never generalize from IPv4 to IPv6, and never disable IPv6 on production because one test failed.

## 7. Server-Side: Verifying Listener IP, Port, and Namespace

### 7.1. `ss`: Actual Socket State on Linux

```bash
# Read-only: run inside the exact VM/container/namespace receiving traffic.
ss -lnt
ss -lntp
ss -lnt '( sport = :8443 )'
ss -lnpt '( sport = :8443 )'

# If inspecting an established connection:
ss -tn '( sport = :8443 or dport = :8443 )'
```

`-l` = listening, `-n` = numeric (no name resolution), `-t` = TCP, `-p` = process/PID (may be hidden without sufficient privileges). `ss` shows sockets **only in the namespace where it runs**; the host namespace may not show listeners inside a Pod or container network namespace. `ss` does not measure firewall allow/deny behavior.

Illustrative output:

```text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
LISTEN 0      128    127.0.0.1:8443      0.0.0.0:*     users:(("java",pid=1412,fd=91))
```

Here the JVM listens only on IPv4 loopback; external clients dialing `10.20.0.8:8443` will receive an `RST` / no listener (unless intercepted by a proxy, NAT, or firewall). **Fixing the bind address or service publishing** is the appropriate direction—not opening a Security Group to the whole subnet. Still verify whether the server has multiple IPs/namespaces, `systemd` socket activation, or a sidecar proxy listening on another leg.

### 7.2. Understanding Wildcard Addresses

```text
0.0.0.0:8443      TCP IPv4 wildcard listener in netns
127.0.0.1:8443    TCP IPv4 loopback only
10.20.0.8:8443    TCP IPv4 bound to specific address
[::]:8443         TCP IPv6 wildcard; IPv4-mapped depends on IPV6_V6ONLY
[::1]:8443        TCP IPv6 loopback only
```

The `LISTEN` address must match **the post-DNAT local destination IP**. If packets arrive for `10.20.0.8:8443` while the server binds `127.0.0.1:8443`, direct traffic will not reach the app. However, an L7 proxy in the same namespace may connect to loopback locally on behalf of clients, so confirm the topology.

### 7.3. A Running Process Does Not Guarantee a Listening Port

```bash
# Read-only, though command lines may expose secrets.
ps -ef | grep '[j]ava'
ss -lntp
```

A running Java process may have skipped binding due to configuration, be shutting down, listen only on a Unix domain socket, or have hit `Address already in use`. Even when a port has a listener, verify PID, process name, cgroup, and container identity; a proxy might hold that port.

### 7.4. Port Bound Under the Wrong Protocol

`ss -lntu` lists both TCP and UDP listeners on Linux; a UDP socket on port 8443 **will not serve TCP `SYN`**. Check application protocol in configs and tests: DNS UDP/53 differs from DNS TCP/53; HTTP/3 uses UDP/443 whereas standard HTTPS uses TCP/443.

### 7.5. `systemd` Socket Activation and Proxies

A `.socket` unit may listen on behalf of an application and pass the file descriptor upon arrival; seeing a listening PID does not guarantee the application request handler is ready. Similarly, a reverse proxy may listen on `0.0.0.0:8443` while the Java app binds `127.0.0.1:8080`. Always distinguish **frontend ports** from **upstream ports**.

### 7.6. When No Listener Appears in a Snapshot

An `ss` snapshot at 02:12 does not prove the port was not listening during an incident at 02:10; the process may have restarted. Cross-check deployment/restart logs, `systemd`/app startup events, LB health transitions, and packet data from **the same time window**. Never restart the app "to see if it starts listening again" before preserving evidence.

## 8. Packet Capture: Identifying Who Emits `RST` and Where `SYN` Travels

### 8.1. One Probe, Two Capture Points

On both client VM/container and backend VM/container, if authorized:

```bash
# Client: substitute real IP/port for the actual endpoint.
tcpdump -ni eth0 -p -s 128 -c 60 \
  'host 198.51.100.20 and tcp port 8443'

# Server: use the backend's actual source/destination tuple
# (differs from client tuple when NAT/proxy/LB exists).
tcpdump -ni eth0 -p -s 128 -c 60 \
  'tcp port 8443'
```

`tcpdump` requires capture privileges and captures potentially sensitive metadata. `-c 60` bounds packet count, **not duration if no packets arrive**; stop manually after the test. `-s 128` still captures IPs, TLS SNI, and initial payload bytes—do not treat it as fully anonymized. Verify interface, `netns`, and packet drops.

### 8.2. Typical `SYN`/`RST` Sequence When No Listener Exists

```text
02:10:04.100000 IP 10.10.1.15.51234 > 10.20.1.25.8443: Flags [S], seq 100
02:10:04.101200 IP 10.20.1.25.8443 > 10.10.1.15.51234: Flags [R.], ack 101
```

This pattern fits **no listening socket or active TCP reject**. If server ingress capture sees `SYN`, the server kernel emits `RST`, `ss` at the same time shows no listener, and no firewall `REJECT` counter matches, confidence in no-listener increases. If `RST` appears at the client yet never at the server capture, suspect a middlebox, LB, or firewall injecting `RST` along the path.

### 8.3. `SYN` Retransmissions When No Reply Arrives

```text
02:10:04.100000 Client -> Server SYN seq=100
02:10:05.120000 Client -> Server SYN seq=100 (retransmit)
02:10:07.160000 Client -> Server SYN seq=100 (retransmit)
... application timeout (illustrative)
```

Retransmission intervals above are illustrative and depend on TCP implementation, kernel policy, and tool timeouts. If the server capture sees `SYN` yet **no `SYN/ACK` or `RST` leaves the server**, investigate host `INPUT` filtering, `rp_filter`, local networking, or endpoint state. If the server **never sees `SYN`**, investigate upstream filtering, routing, or NAT, after verifying capture coverage.

### 8.4. TCP Handshake Succeeds, Then TLS or HTTP Fails

```text
Client -> Server SYN
Server -> Client SYN,ACK
Client -> Server ACK
Client -> Server TLS ClientHello
Server -> Client TLS Alert or handshake packets
```

Once `SYN`/`SYN-ACK`/`ACK` completes, **do not conclude the port was not listening at that moment**. TLS cert mismatch, SNI, ALPN, or mTLS fail after TCP connect; HTTP 403/404/503 also occur above transport. Never edit an `INPUT` firewall rule to fix a certificate SAN mismatch when the TCP listener is already accepting connections.

### 8.5. Finding `RST` with `tshark`

```bash
tshark -r /secure/incident/client.pcap \
  -Y 'tcp.flags.reset == 1 or tcp.flags.syn == 1' \
  -T fields -e frame.time_epoch -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport -e tcp.flags -e tcp.stream

tshark -r /secure/incident/client.pcap -q -z conv,tcp
```

`-Y` is a **display filter**, distinct from a `tcpdump` BPF capture filter. For IPv6, use `ipv6.src`/`ipv6.dst`. `tcp.stream` is only a per-file index, **not** a persistent connection ID across separate captures.

### 8.6. Identifying Firewall-Generated `RST`: Possibilities and Limits

An `RST` bearing the backend's source IP does not guarantee the backend kernel sent it: middleboxes can inject `RST` with spoofed source IPs. IP TTL, TCP options, IP ID, window size, and source MAC on the same broadcast segment serve as **correlating clues**, though NAT, overlays, and synthetic packets limit certainty. Pair server-side capture, firewall `REJECT` counters/logs, and path mapping.

### 8.7. Observation Limits on the Host

A host-interface PCAP normally taps packets before certain netfilter hooks; an incoming `SYN` dropped by `INPUT` may **still appear in `tcpdump`** even though the app never sees it. Conversely, XDP/TC/eBPF or hardware offloads can drop packets **before** the capture hook. State accurately "packet observed at point X" rather than "packet reached the socket."

## 9. Evidence Comparison Table for Three Core States

| Simultaneous observation | No listener, unfiltered | Firewall `DROP` | Firewall `REJECT` with TCP reset |
|---|---|---|---|
| Client TCP connect | Usually `ECONNREFUSED` | Usually timeout | Usually `ECONNREFUSED` |
| Client PCAP | `SYN` then `RST,ACK` | `SYN` retries, no reply | `SYN` then `RST,ACK` |
| Server ingress PCAP (host filtering) | `SYN` in and `RST` out | May see `SYN` in, no reply | May see `SYN` and firewall `RST` |
| `ss -lnt` | No matching listener | Listener may or may not exist; inconclusive | Listener may or may not exist |
| Firewall counters | No matching `DROP`/`REJECT` rule (if observed) | `DROP` counter/log matches flow | `REJECT` counter/log matches flow |
| Server app logs | Usually no HTTP request | Usually no HTTP request | Usually no HTTP request |
| Next action | Check process/bind/port/namespace | Locate exact policy/hook/return path | Review reject policy and security intent |

**Important caveat:** this table models **simple host-side configurations**. If an upstream router drops packets before the server, the server sees no `SYN`. If a reverse proxy or NAT emits `RST`, the backend never participates. If a firewall rejects via ICMP, the client may see something other than `Connection refused`. Never determine root cause from a single cell.

## 10. Narrowing the First Failing Point with Two Captures and Logs

### 10.1. Client/Server `SYN` Matrix

| Client sees | Server ingress sees | Server reply sees | Investigation direction |
|---|---|---|---|
| No `SYN` leaves client | No `SYN` | None | Client app/connect call, `OUTPUT`, route/neighbor, capture point |
| `SYN` leaves client | No `SYN` | None | Transit `DROP`, route, NAT/LB selection, server ingress interface/coverage |
| `SYN` leaves client | `SYN` arrives | None | Host firewall `INPUT`/XDP, `rp_filter`, local transport/namespace state |
| `SYN` leaves client | `SYN` arrives | `RST` leaves server | Listener mismatch or host `REJECT`; check `ss` and rule counters |
| `SYN` leaves client | `SYN` arrives | `SYN/ACK` leaves server | Return path blocked if client misses it; check ACL/NAT/conntrack |
| `SYN` leaves client | `SYN` arrives | `SYN/ACK` reaches client | TCP handshake healthy; move to TLS/HTTP if still failing |

Entries hold only for **the exact same flow/attempt and time window**. If client egress uses NAT, server-side source IP/port will differ; do not correlate by timestamp alone.

### 10.2. Three Vantage Points Separating Upstream vs. Downstream Firewalls

```text
Capture A: client after transport send
Capture B: router/firewall ingress (if authorized)
Capture C: backend ingress

A sees SYN, B sees SYN, C does not:
  suspect firewall B or path B->C; check policy/route/NAT.

A sees SYN, B does not:
  suspect A->B path or capture metadata error.

C sees SYN, C sees no RST/SYN-ACK:
  suspect host filtering or local stack behavior.

C sees SYN/ACK leave, A does not:
  suspect return path or stateful middlebox.
```

Managed cloud gateways or LBs rarely allow raw packet capture at B; substitute VPC/VNet Flow Logs, LB access/connection logs, firewall logs, and metrics, noting their limitations.

### 10.3. Capture Timestamps and NAT Mapping

If A and C run on hosts with clock offset, never subtract timestamps to claim a packet traveled backward in time. Record UTC, time-source metadata/uncertainty, TCP sequence/flags, and NAT tuples. A flow may undergo L4 SNAT tuple rewriting or L7 proxy termination creating a **new socket with fresh sequence numbers**; use proxy connection or request IDs to bridge the two legs.

### 10.4. When Only One Side Is Visible

With only a client-side PCAP showing `RST`, the most accurate statement is **"The connection was refused via reset at or along the path to the endpoint."** From there, request read-only backend `ss` and firewall logs to distinguish no-listener from `REJECT`. Never report "confirmed backend is not listening" without backend evidence.

## 11. Linux Firewalls: Inspecting Policy at the Right Hook Without Disabling Protections

### 11.1. Read-Only `nftables`

```bash
# Read-only inspection of current state; may require root.
sudo nft list ruleset
sudo nft -a list ruleset

# Inspect tables/counters if configured:
sudo nft list tables
```

`nft list ruleset` shows **rules at read time**, not necessarily what was active during an incident 30 minutes earlier if deployments ran. Correlate rule IDs/handles, config revisions, change events, and logs at matching timestamps.

### 11.2. `iptables`, Backend Modes, and `firewalld`/`ufw`

```bash
# Read-only, if host actually uses iptables-style compatibility.
sudo iptables -S
sudo iptables -vnL INPUT --line-numbers
sudo iptables -vnL OUTPUT --line-numbers
sudo iptables -vnL FORWARD --line-numbers
sudo ip6tables -S

# Read-only, if firewalld is installed and managing rules:
sudo firewall-cmd --state
sudo firewall-cmd --list-all

# Read-only, if ufw manages the firewall:
sudo ufw status verbose
```

Linux hosts may run `iptables-nft`, `iptables-legacy`, native `nftables`, `firewalld`, `ufw`, eBPF/XDP/TC, or overlapping layers. An empty `iptables -S` output **does not prove no firewall exists**. `firewall-cmd --list-all` covers only the active/selected zone; check zone/interface bindings and effective rules.

### 11.3. `INPUT`, `OUTPUT`, and `FORWARD`

- `INPUT`: traffic routed to a local socket of the host/`netns` (per iptables/nft datapath).
- `OUTPUT`: traffic originated by a local process.
- `FORWARD`: traffic routed/bridged across the host without targeting a local IP-layer socket.
- `PREROUTING`/`POSTROUTING` can apply DNAT/SNAT, altering addresses/ports before or after filtering.
- eBPF hooks and cloud/virtual network policies can operate outside the classic netfilter chain model.

Do not edit backend `INPUT` policy if packets are dropped by a transit router's `FORWARD` chain. Nor assume `FORWARD` is irrelevant simply because client and server sit on one node—container networking regularly traverses bridges and routing.

### 11.4. Firewall Counters: Properly Scoped Evidence

If a rule `drop tcp dport 8443 ip saddr 10.10.1.15` increments on each synthetic lab probe, that is **strong correlating evidence**. Yet aggregate counters can increment from unrelated traffic, reset on reload, or be shadowed by earlier rules. Match source, destination, port, chain, priority, and time window.

### 11.5. Never Use "Disable the Firewall and Retry" as a Default Step

Commands like `systemctl stop firewalld`, `ufw disable`, `iptables -F`, `nft flush ruleset`, disabling cloud Security Groups/`NetworkPolicy`, or opening `0.0.0.0/0` are **state-mutating actions** with large blast radius and security exposure. In production, propose only **a single narrowly scoped rule change** backed by authority, rollback, and negative security tests.

## 12. Routing, Next Hop, and Return Path: Firewalls Are Not the Only Answer

### 12.1. When `SYN` Never Leaves the Client

```bash
# Read-only in the exact client namespace.
ip -br address
ip route show
ip rule show
ip route get 198.51.100.20
ip neigh show

# If client uses IPv6:
ip -6 route show
ip -6 route get 2001:db8::20
ip -6 neigh show
```

`ip route get` reports the route lookup for the supplied parameters; applications may use policy marks, VRFs, specific source IPs, namespaces, or tunnels. Current lookups also do not guarantee historical routes. If next-hop neighbor resolution failed, no frame ever reached a downstream firewall—do not start by editing backend firewall rules.

### 12.2. An ICMP Unreachable Does Not Necessarily Come from the Server

```text
Client SYN ---> Router R (route missing)
Client <---- ICMP destination unreachable (Router R)
```

A tool may print `No route to host` even when the client has a default route, because an intermediate router emitted ICMP unreachable. Inspect the **ICMP source IP**, route, and timestamp; never assume the route error lives on the client.

### 12.3. Server Receives `SYN` Yet Client Times Out: Check the Return Path

```text
A:10.10.1.15:51234 -> B:10.20.1.25:8443 SYN
B:10.20.1.25:8443 -> A:10.10.1.15:51234 SYN,ACK
                          ^
                  Return path may differ
```

The backend has a listener and emits `SYN/ACK`, yet `SYN/ACK` traverses a stateless ACL or asymmetric path and gets dropped. The client sees identical `SYN` retransmissions to an inbound firewall `DROP`, even though **the failure point is different**.

**Check:** Two-sided PCAPs plus effective routes for the reply address/VRF, NAT state, asymmetric paths, and stateful firewall session logs. Do not re-open backend port 8443 when packets already arrived and replies already departed.

### 12.4. Linux Reverse Path Filtering (`rp_filter`)

A multihomed server can drop packets arriving on interface A if the reverse-path route back to the source fails kernel strict-mode policy. Inspect (without modifying) if authorized:

```bash
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.default.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter
ip route get 10.10.1.15
```

Effective behavior depends on interface settings, namespaces, kernel versions, and routing policy. Never set `rp_filter=0` on production as an ad-hoc test; consult the network owner on topology and security implications.

### 12.5. When Client and Server Share L2

Incomplete ARP, duplicate IPs, switchport/VLAN settings, or virtual NIC policies can stop `SYN` from arriving. Ping can fail under ICMP filtering even while TCP works. Check `ip neigh`/ARP and run selective ARP/ND captures; avoid ARP floods or clearing host caches just "to refresh."

## 13. NAT, Port Forwarding, and Conntrack: Tuples Differ at Every Hop

### 13.1. One Flow Can Have Three Destination Addresses

```text
Client C       : 10.10.1.15:51234 -> 198.51.100.80:8443
Public DNAT    : 10.10.1.15:51234 -> 10.20.1.25:8080
Backend socket : 10.20.1.25:8080
```

If an operator runs `ss -lnt '( sport = :8443 )'` on the backend and finds no listener, **that does not prove the backend is not listening**: DNAT may translate `8443 → 8080`. Identify the actual backend destination **post-DNAT**, and distinguish L7 reverse proxies (new connection) from L4 translation.

### 13.2. Source Addresses Can Change Too

```text
Before SNAT: C 10.10.1.15:51234 -> B 10.20.1.25:8080
After SNAT : G 10.30.1.5:60022  -> B 10.20.1.25:8080
```

A backend firewall rule allowing only `10.10.1.15` will **fail to match** the real post-SNAT source `10.30.1.5`. Conversely, source IP preservation varies by load balancer, product, and mode—never assume one default across all clouds.

### 13.3. Current Port Mappings Do Not Prove Incident-Time Mappings

Connection tracking entries expire and ephemeral ports are reused. A `conntrack` snapshot at 10:00 does not prove which tuple a flow used at 09:10. When authorized and installed:

```bash
# READ-ONLY, though output can be sensitive and large:
sudo conntrack -L -p tcp --dport 8080
sudo conntrack -S
```

Never run `conntrack -F` or `-D` for diagnostics; it disrupts active established connections. On hosts using eBPF datapaths or managed NAT instead of netfilter conntrack, these tables are incomplete.

### 13.4. SNAT Exhaustion Can Mimic a Backend `DROP`

If egress NAT fails to allocate a source port, the client sees a connect timeout or failure and the backend receives no `SYN`. Yet backend security rules are not at fault. Check NAT port allocation failures, new connection rates, per-destination limits, chosen egress paths, and cloud NAT logs at incident time. Never raise retries "to punch through the firewall" when NAT is exhausted.

### 13.5. Proper Conclusion When NAT Telemetry Is Missing

If the client sends `SYN` toward the VIP and the backend sees no `SYN`, without NAT/LB access or flow logs you can only state **packets were not observed at the backend**. Request additional instrumentation/tracing rather than blaming a cloud security group by default.

## 14. Docker/Container Networking: Host Listeners Differ from Container Listeners

### 14.1. Published Port vs. Container Port

```text
Client -> Docker host 198.51.100.20:8443
             |
       published port / DNAT / docker-proxy
             |
      container 172.18.0.3:8080
             |
      application socket 0.0.0.0:8080 (inside container netns)
```

If the container app binds only `127.0.0.1:8080` **inside the container**, standard port publishing to the container IP cannot reach the loopback listener. If it binds `0.0.0.0:8080` inside the container while host port `8443` is unpublished, clients hitting `host:8443` see refused/timeout depending on host firewall policy.

### 14.2. Read-Only Inventory

```bash
# Inspect only authorized containers; Docker API access can be highly privileged.
docker ps
docker port example-app
docker inspect --format '{{json .NetworkSettings.Ports}}' example-app
docker exec example-app ss -lnt
```

`docker exec` executes a command **inside the container**, even when running read-only `ss`; it requires permission, minimal images often omit `ss`, and installing debug packages into live production containers without approval is unsafe. Protect Docker API/socket credentials carefully.

### 14.3. Three Checks Never to Skip

1. Is there a listener on **container IP:8080** or only loopback?
2. Is Docker publishing host `8443` to container `8080/tcp` rather than `8080/udp`?
3. Do host firewall, NAT, `DOCKER-USER` (or `nft` backend), forwarding, bridge, and cloud firewalls permit the client source?

Never disable Docker network isolation or policies to test. A successful `curl localhost:8443` on the Docker host **does not prove** remote client reachability, because local routing, hairpinning, and firewall hooks differ.

### 14.4. Host Networking and Rootless Docker

Under `--network host`, app listeners reside in the host `netns`; rootless Docker/Podman relies on user-space networking and forwarding rather than rootful bridge NAT. Never apply a single `iptables` DNAT assumption to every container runtime; verify the actual mode and socket namespace.

## 15. Kubernetes: `Service` IP, `EndpointSlice`, and `NetworkPolicy`

### 15.1. A Pod→Service Request Crosses Multiple Hops

```text
Client Pod
  -> Service DNS (checkout.shop.svc.cluster.local)
  -> ClusterIP:8443
  -> Service translation (kube-proxy/eBPF)
  -> EndpointSlice backend Pod IP:8080
  -> CNI policies (egress/ingress)
  -> application listener inside Pod netns
```

`ClusterIP:8443` normally has **no process bound in `ss -lnt` on the node host**, because a Service VIP is implemented via dataplane translation rather than a local TCP listener. Concluding "`ss` shows no ClusterIP port → no listener" is wrong.

### 15.2. Read-Only `kubectl` Checks

```bash
# Example namespace and service confirmed by owner.
kubectl -n shop get svc checkout -o wide
kubectl -n shop describe svc checkout
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=checkout -o wide
kubectl -n shop get pods -l app=checkout -o wide
kubectl -n shop get networkpolicy
kubectl -n shop describe networkpolicy
```

`kubectl describe networkpolicy` on some CLI versions requires a resource name or `--all`/`--all-namespaces`; if usage fails, run `kubectl -n shop get networkpolicy -o yaml` per RBAC. YAML output exposes selectors, annotations, and IPs—share only what is necessary and never dump secrets or tokens.

### 15.3. Having Service Endpoints Differs from Having a Listening Pod

A `Ready` Pod does not guarantee the app binds its declared `containerPort`; `containerPort` is metadata and does not open a socket. A misconfigured Service `targetPort` forwards traffic to **a non-listening port**, yielding `RST` or a proxy reset. Pods missing from an `EndpointSlice` can stem from selectors or readiness probes rather than firewall blocks.

**Sequence:** `Service.port` → `targetPort` → `EndpointSlice` addresses/ports → target Pod IP/`netns` → `ss -lnt` → policy → packet path.

### 15.4. `NetworkPolicy`: Denies by Pod Selectors, Namespaces, and Direction

Kubernetes `NetworkPolicy` is a Kubernetes API resource whose **enforcement depends on the CNI plugin**. Egress isolation on a source Pod can cause timeouts even when the backend listens. Ingress isolation on a target Pod can cause client timeouts while host-level capture still sees incoming packets prior to CNI drops.

- Check namespace selectors, Pod labels, protocol/port, ingress, and egress.
- Inspect effective policies and CNI flow logs/drops rather than a single YAML rule.
- If a mesh is present, L7 authz/mTLS can reject even when `NetworkPolicy` allows.
- Never delete all `NetworkPolicy` objects to make `nc` succeed; use authorized synthetic tests scoped to source/destination under the security owner.

### 15.5. Pod DNS/Service Routing vs. Direct Pod IP

`curl` to a Pod IP may succeed while `ClusterIP` fails due to `kube-proxy`/eBPF, `EndpointSlice`, or `trafficPolicy`; conversely, direct Pod IP may fail while the Service routes to another healthy backend. Always **test the exact user path** rather than substituting direct tests for end-to-end evidence.

### 15.6. Sidecars and Service Meshes Add Connection Layers

Istio/Envoy/Linkerd/ambient meshes can intercept traffic; an app listening on `127.0.0.1:8080` behind a sidecar is not equivalent to a remote TCP listener, and Envoy maintains separate upstream connections. `curl` to a Service can receive an Envoy-generated 503 even though frontend TCP established. Before modifying `NetworkPolicy`, check proxy routes, upstream reset reasons, mTLS identity, and xDS state.

## 16. Load Balancers and Reverse Proxies: `RST` May Not Come from the Backend

### 16.1. L4 vs. L7 Behavior

- L4 LB/passthrough/forwarding selects a backend per flow, with or without SNAT/source preservation depending on the product.
- An L7 proxy **terminates** frontend TCP/TLS and initiates a separate upstream TCP/TLS connection; a client `SYN/ACK` from the LB proves the LB listener, not that the Java backend is listening.
- A WAF or HTTP ingress can return 403/404/503 after TCP/TLS completes—this is not a firewall packet `DROP`.

### 16.2. Client Connects to Frontend Yet Service Fails

```text
Client --TCP OK--> L7 Gateway --TCP refused--> Backend
                    |
                    +--> HTTP 502/503 to Client
```

The client never sees `Connection refused`; instead it receives an HTTP error from the gateway. Gateway logs may show upstream `connect() failed (111: Connection refused)`. **These logs describe two separate legs**; do not report "client port 443 has no listener."

### 16.3. LB Health Checks Are Configured Probes

A passing TCP health check can stay green while HTTPS hostname verification fails; HTTP `/ready` can return 200 while business APIs fail. Unhealthy status can stem from health-probe sources being blocked by firewalls or path/`Host` mismatches. Verify **the actual listener, rule, and target group** for the failing request before tweaking thresholds or ports.

### 16.4. Fail-Open, Draining, and Connection Reuse

Some LBs support fail-open/fallback when zero healthy targets remain, depending on product; never assume "0 healthy = guaranteed no forwarding." Draining a target does not always sever existing keepalive, HTTP/2, or gRPC streams immediately. Differing outcomes in the same window do not prove config propagation failed without inspecting connection lifecycles.

### 16.5. Client `RST` on a Public VIP Does Not Reveal the Backend Port

An LB may actively reset connections due to a disabled listener, connection limits, WAF policy, or unavailable backends depending on implementation. Compare LB frontend TCP telemetry against backend connection logs and target health; do not look for public port 443 in `ss -lnt` on a backend VM whose upstream runs on 8080.

## 17. Cloud Firewalls: SG, NACL, NSG, and VPC Firewalls

### 17.1. Policy Enforcement Architecture

| Platform | Example controls/policies | What to inspect |
|---|---|---|
| AWS | Security Groups, Network ACLs, VPC routes, NAT, ELB target health | Effective ENI/SG, NACL inbound/outbound/ephemeral ports, target source |
| Azure | NSG, UDR, Azure Firewall, Standard LB/App Gateway | Effective NIC/subnet rules, health probe source, return path |
| Google Cloud | VPC firewall policies/rules, routes, LB backend services | Target tags/service accounts, network tiers, health-check ranges |
| Cloud Kubernetes | `NetworkPolicy`/CNI + cloud VPC policy | Pod↔Pod, Node, Gateway, and post-SNAT source paths |

Do not assume every policy lives inside the VM OS. Cloud SG/NACL denies happen before the backend VM can ever capture `SYN`; conversely, host kernel `DROP` occurs after the virtual NIC saw the traffic.

### 17.2. AWS: Stateful SGs vs. Stateless NACLs

An EC2 instance with an SG allowing inbound TCP/8443 while its subnet NACL egress denies return `SYN/ACK` to ephemeral ports causes client timeouts even though the server received `SYN`. Check NACLs for **direction, source/destination CIDR, protocol, and port**—never read only inbound rules.

### 17.3. Azure: Effective NSG Rules and Routing

NSGs enforce stateful flow semantics, yet UDRs, NVAs, or Azure Firewall can break return paths; VM-local `ss` shows a listener while clients time out. `Test-NetConnection` on a Windows VM tests only from that VM, not the external client's source or gateway identity.

### 17.4. Google Cloud: Health Checker Sources and Backend Firewalls

Health checkers use specific source IP ranges, protocols, and ports depending on LB type. A backend might answer a direct SSH-tunnel test while LB health checks mark it unhealthy because the probe source is blocked. Never open the entire VPC; confirm exact health-check ranges/tags and backend data-traffic sources per product.

### 17.5. What Do Flow Log `ACCEPT` / `REJECT` Mean?

Flow logs may sample or aggregate traffic, recording policy verdicts at specific observation points without per-packet TCP flags or exact microsecond ordering. `ACCEPT` does not prove `SYN/ACK` or HTTP 200; `REJECT` must be correlated by rule, tuple, timestamps, and vantage point. Never claim "the flow log has no entry so the firewall never saw the packet" if logging was disabled, sampled, or attached to the wrong interface.

## 18. Windows: `Test-NetConnection`, Listeners, and Defender Firewall

### 18.1. Client TCP Connect Testing

```powershell
# PowerShell on an authorized client targeting the exact endpoint.
Test-NetConnection -ComputerName api.example.test -Port 8443 -InformationLevel Detailed

# To isolate IP families, test A/AAAA and target IPs separately.
Resolve-DnsName api.example.test -Type A
Resolve-DnsName api.example.test -Type AAAA
```

`TcpTestSucceeded: False` only shows the connect attempt failed; by itself it **does not distinguish** a closed port from a firewall `DROP`, routing fault, or proxy failure. Ping/ICMP tests can also be blocked independently of TCP.

### 18.2. Server Listener and Owning Process Inspection

```powershell
# Read-only on target Windows server.
Get-NetTCPConnection -State Listen |
  Where-Object { $_.LocalPort -eq 8443 } |
  Select-Object LocalAddress,LocalPort,State,OwningProcess

# Inspect port across all states for correlation.
Get-NetTCPConnection -LocalPort 8443 -ErrorAction SilentlyContinue

# Only after confirming exact PID from output above:
Get-Process -Id 1234
```

Port 8443 may bind `127.0.0.1` or `::1` rather than the adapter IP. `Get-NetTCPConnection` does not prove the firewall permits remote sources or LB paths. PIDs can also be reused after restarts; cross-check timestamps, process start times, and service identities.

### 18.3. Inspecting Effective Firewall Policy with Proper Privileges

```powershell
# Read profile states without disabling anything.
Get-NetFirewallProfile |
  Select-Object Name,Enabled,DefaultInboundAction,DefaultOutboundAction

Get-NetFirewallRule -Enabled True -Direction Inbound |
  Select-Object -First 50 Name,DisplayName,Action,Profile

# Once a specific rule is identified:
Get-NetFirewallRule -Name 'RULE_NAME' |
  Get-NetFirewallPortFilter

Get-NetFirewallRule -Name 'RULE_NAME' |
  Get-NetFirewallAddressFilter
```

Evaluating a Windows Defender Firewall rule requires checking **profile (domain/private/public), `LocalAddress`/`RemoteAddress`, protocol, port, interface, service/app constraints, and precedence**, including GPO/MDM-managed rules. `Get-NetFirewallRule` plus filter cmdlets does not prove a rule matched a live flow; use owner-enabled WFP events or policy evaluation tools.

### 18.4. Windows Event Logs and Packet Traces

Windows Filtering Platform logs, firewall logs, ETW/`netsh` traces, or packet captures help pinpoint drops, though capturing and changing audit settings require privileges, incur overhead, and record sensitive data. Never enable system-wide tracing or alter firewall policies just for a quick probe. When necessary, an authorized operator collects a **scoped trace in a maintenance window** and shares redacted output.

### 18.5. Windows Firewall and Upstream Devices

Windows Firewall and upstream appliances enforce policies differently from Linux `nftables`; never assume a profile defaults to `RST` or `DROP`. When `Test-NetConnection` returns `False` despite a live listener, use flow, capture, and event logs to confirm whether packets reached the NIC/stack or were blocked in transit.

## 19. IPv4/IPv6: Same Hostname, Two Separate Listeners and Policies

### 19.1. `::` Is Not Always Equivalent to `0.0.0.0`

An app binding `[::]:8443` may accept IPv4-mapped connections or only IPv6 depending on `IPV6_V6ONLY` and runtime settings. Conversely, binding `0.0.0.0:8443` never serves IPv6. Inspect actual bindings via `ss -lnt` and test explicitly from IPv4 and IPv6 clients.

### 19.2. TCP Reset/Timeout Over IPv6

IPv6 uses Neighbor Discovery / ICMPv6 rather than ARP. A TCP `SYN` to `2001:db8::20` lacking Neighbor Advertisement or an IPv6 route times out or errors unreachable even when IPv4 to `198.51.100.20` succeeds. Blocking ICMPv6 Packet Too Big can also stall TLS or large requests after TCP handshake—not a closed port.

```bash
ip -6 address show
ip -6 route get 2001:db8::20
ip -6 neigh show

# Test authorized IPv6 endpoint/port:
curl -6 -v --connect-timeout 2 --max-time 5 \
  --noproxy '*' https://api.example.test:8443/healthz
```

### 19.3. Happy Eyeballs and Fallback

Many clients race IPv6 and IPv4 using Happy Eyeballs with staggered timers. User-level success can mask a broken IPv6 path; `curl -4`/`curl -6` isolate families differently than default dual-stack behavior. Record **the actual IP family used per attempt** in app/socket logs; never blame a broken IPv6 packet on a successful IPv4 TCP connection.

## 20. UDP Has Neither TCP `SYN` Nor TCP `RST`

### 20.1. Fundamental Differences

TCP `connect()` runs a handshake. UDP `sendto()` transmits datagrams without needing a remote listener and has no `SYN`/`SYN-ACK`. If a UDP packet arrives with no listening socket, the kernel often sends **ICMP Port Unreachable** (unless filtered or rate-limited). Firewall `DROP` leaves the sender with no reply, yet **missing ICMP does not prove** a remote UDP port is filtered because ICMP may be suppressed or the app may simply not reply.

### 20.2. `nc -u -z` Is Not Equivalent to a TCP Connect Scan

For UDP, `nc -u -z` merely sends one or a few probes depending on implementation. Seeing no error or reply does not prove "port open." You need an application-layer exchange (e.g., DNS query/reply, QUIC handshake), server-side sockets/logs, and packet capture while accounting for ICMP policy.

### 20.3. When You Must Test UDP

- Identify the protocol: DNS UDP/53, NTP UDP/123, QUIC/HTTP3 UDP/443, or a custom UDP service.
- Send **a single valid application probe** to an authorized endpoint; never spray random payloads expecting replies.
- Compare UDP datagrams and ICMP responses on both ends in the exact namespaces.
- Inspect `ss -lnu` on the server plus host/cloud UDP firewall rules and counters.
- Distinguish UDP ICMP unreachable from TCP `RST`; do not apply the TCP table in Section 9 directly to UDP.

## 21. Isolated Lab: Objectives, Prerequisites, and Safety Rules

### 21.1. Practice Model

Create two Linux network namespaces on a **lab machine owned by or authorized for the learner**:

```text
lab-client (10.200.7.1/30)
    |
    | isolated veth pair (no external default route)
    |
lab-server (10.200.7.2/30)
    |
    +-- TCP 18080: initially NO LISTENER
    +-- TCP 18080: Python HTTP server LISTEN
    +-- still LISTEN, plus nftables DROP
    +-- still LISTEN, plus nftables REJECT tcp-reset
```

`10.200.7.1` and `10.200.7.2` are private lab addresses confined **inside the lab namespaces**. There is no default route to the Internet, and production port 18080 is untouched. This lets you confirm all three outcomes with independent evidence: socket state, TCP packets, and firewall rules.

### 21.2. Mandatory Prerequisites

- Linux lab VM/host with `iproute2`/`ip netns`, `ss`, `curl`, `tcpdump`, `nft`, and `python3` **pre-installed** in an authorized environment.
- `CAP_NET_ADMIN`/root to create namespaces/veth/rules and capture privileges (`CAP_NET_RAW` or equivalent) inside the lab.
- Never run on a production host or shared app namespace. Lab network namespaces and the `nft` table belong solely to this exercise.
- Use **two or three terminals**: one for HTTP server, one for client probes, one for packet capture. Stop processes with Ctrl+C before cleanup.
- Names `lab-client` and `lab-server` **must not already exist**. If present, confirm ownership and never delete someone else's namespaces.
- Many managed containers and rootless setups deny `CAP_NET_ADMIN`; if permission errors occur, **stop**—never attempt to bypass restrictions.
- Addresses, ports, and protocols are lab-only. When applying these skills to production, **use read-only checks only**, routing firewall edits through owners and change approval.

### 21.3. Initial State Check

```bash
# Read-only: if lab-client or lab-server already exists, stop.
sudo ip netns list
```

Never run `ip netns del` to "clean up" a namespace whose ownership you have not verified.

## 22. Lab Step 1: Create `veth` Pair and Observe a Non-Listening Port

### 22.1. Create Two Namespaces and a `veth` Pair (Lab Only)

```bash
sudo ip netns add lab-client
sudo ip netns add lab-server

# Interface names must fit within Linux IFNAMSIZ (15 visible characters).
sudo ip link add veth-lab-client type veth \
  peer name veth-lab-server

sudo ip link set veth-lab-client netns lab-client
sudo ip link set veth-lab-server netns lab-server

sudo ip -n lab-client addr add 10.200.7.1/30 dev veth-lab-client
sudo ip -n lab-server addr add 10.200.7.2/30 dev veth-lab-server

sudo ip -n lab-client link set lo up
sudo ip -n lab-server link set lo up
sudo ip -n lab-client link set veth-lab-client up
sudo ip -n lab-server link set veth-lab-server up
```

If any command fails partway through, stop and inspect only the objects you created; never create external bridges or routes to work around lab setup errors. `ip -n` requires an `iproute2` version supporting namespace targeting.

### 22.2. Verify IPs and Sockets

```bash
sudo ip -n lab-client addr show
sudo ip -n lab-server addr show

# Lab ICMP sanity check; do not use ping as proof of TCP.
sudo ip netns exec lab-client ping -c 2 -W 1 10.200.7.2

# Before starting the Python HTTP server:
sudo ip netns exec lab-server ss -lnt \
  '( sport = :18080 )'
```

`ss` should show no `LISTEN` line for port `18080` **inside `lab-server` at this point**. That supports no listener, though packet capture is still needed to observe how the TCP stack handles `SYN`.

### 22.3. Capture Packets and Test No-Listener

**Terminal S**: capture inside the server `netns` while running the test:

```bash
sudo ip netns exec lab-server tcpdump \
  -ni veth-lab-server -p -s 128 -c 20 \
  'host 10.200.7.1 and tcp port 18080'
```

**Terminal C**:

```bash
sudo ip netns exec lab-client curl \
  -v --noproxy '*' --connect-timeout 2 --max-time 4 \
  http://10.200.7.2:18080/
```

**Expected:** Client fails fast with `Connection refused`. Server capture sees `SYN` arrive and `RST,ACK` depart; server `ss` has no listener. Record seq/ACK, tuples, and timestamps.

**Falsifier:** If capture shows no `SYN` while the client still reports refused, verify the client dialed the right IP:port and the capture ran on the right interface and `netns` before concluding the server kernel emitted the reset.

## 23. Lab Steps 2–4: `LISTEN`, `DROP`, and `REJECT`

### 23.1. Step 2 — Start TCP/HTTP Listener

**Terminal HTTP** (leave running until Ctrl+C):

```bash
# Inside lab-server netns only; Python HTTP server is isolated from external networks.
sudo ip netns exec lab-server python3 -m http.server \
  18080 --bind 10.200.7.2
```

**Terminal C**:

```bash
sudo ip netns exec lab-server ss -lnt \
  '( sport = :18080 )'

sudo ip netns exec lab-client curl \
  -v --noproxy '*' --connect-timeout 2 --max-time 4 \
  http://10.200.7.2:18080/
```

**Expected:** Listener appears, client completes `SYN→SYN/ACK→ACK`, and receives an HTTP response (typically `200` for `/`, depending on working directory/permissions). If the Python server fails to start, fix the lab environment before proceeding; never test `DROP` against a non-listening app because you lose the control variable.

### 23.2. Step 3 — Add Firewall `DROP` While Keeping the Listener

Inside the **`lab-server` namespace**, create an `nft` table/chain dedicated to this lab:

```bash
sudo ip netns exec lab-server nft add table inet lab_filter

sudo ip netns exec lab-server nft \
  'add chain inet lab_filter input { type filter hook input priority 0; policy accept; }'

sudo ip netns exec lab-server nft add rule inet lab_filter input \
  ip saddr 10.200.7.1 tcp dport 18080 drop

sudo ip netns exec lab-server nft -a list chain inet lab_filter input
```

These commands are **not read-only** and run strictly inside an authorized lab. The rule matches `lab-client` source and TCP destination port `18080` in the host `INPUT` chain, dropping **new connection** attempts from `lab-client`. Never apply this to a production host firewall.

**Terminal C**:

```bash
sudo ip netns exec lab-client curl \
  -v --noproxy '*' --connect-timeout 2 --max-time 4 \
  http://10.200.7.2:18080/
```

**Expected:** `curl` connect times out; client PCAP shows `SYN` retries with no `SYN/ACK` or `RST`. Server ingress `tcpdump` **may still capture incoming `SYN`** prior to netfilter `DROP`; `ss` still shows **`LISTEN`**.

**Counters:** A bare `drop` rule without a `counter` expression does not automatically record per-rule packet counts. To count hits in the lab, create the rule with `counter drop` or use separate telemetry; never assume a counter incremented if counting was not enabled.

### 23.3. Step 4 — Replace `DROP` with `REJECT tcp-reset`

Flush only **the lab chain inside the lab namespace**, never touching the host firewall:

```bash
sudo ip netns exec lab-server nft flush chain inet lab_filter input

sudo ip netns exec lab-server nft add rule inet lab_filter input \
  ip saddr 10.200.7.1 tcp dport 18080 reject with tcp reset

sudo ip netns exec lab-server nft -a list chain inet lab_filter input
```

**Terminal C**:

```bash
sudo ip netns exec lab-client curl \
  -v --noproxy '*' --connect-timeout 2 --max-time 4 \
  http://10.200.7.2:18080/
```

**Expected:** Client receives `Connection refused` or TCP reset, while server `ss` **still reports `LISTEN`**. This demonstrates that `ECONNREFUSED` does not occur solely when no app is listening.

**Limitation:** Some `nft`/kernel combinations do not support `reject with tcp reset` in certain families or chains. If syntax errors occur, stop and consult documentation for that lab OS; never alter production firewalls to make a demo work.

### 23.4. Verification Table Across States

| State | Server `ss` | Client | Packet pattern | Lab conclusion |
|---|---|---|---|---|
| A: No Python HTTP, no rule | No listener | Refused | `SYN→RST` | TCP stack refused because no listener |
| B: Python HTTP, no rule | `LISTEN` | Connected / HTTP reply | `SYN→SYN/ACK→ACK` | Server serving over TCP |
| C: Python HTTP + `DROP` | `LISTEN` | Timeout | `SYN` retries, no reply | `INPUT` firewall dropped before socket |
| D: Python HTTP + `REJECT` | `LISTEN` | Refused | `SYN→RST` | Firewall actively rejected despite listener |

States A and D **can display the exact same client error string**. Only `ss` combined with `nft` rules/captures in the lab separates them.

### 23.5. Falsifier Check

If the server shows `LISTEN` and the lab `DROP` rule is present yet the client still gets HTTP 200, check source IP matching, verify the rule is in **the exact namespace**, inspect kernel/`nft` hooks, check whether the client reused an old keepalive socket instead of opening a **new connection**, and check rule evaluation order. Never escalate to "DROP all" because a narrow rule failed to match.

## 24. Lab Cleanup, Verification, and Translating Lessons to Production

### 24.1. Stop Processes and Delete Only Lab-Created Objects

1. Press **Ctrl+C** in the Python HTTP server terminal and any active `tcpdump` terminals.
2. Only after confirming `lab-client` and `lab-server` are **the two namespaces created by this lab session**, clean up the table and namespaces:

```bash
# Never run these commands on namespaces owned by others.
sudo ip netns exec lab-server nft delete table inet lab_filter

sudo ip netns del lab-client
sudo ip netns del lab-server

# Confirm only the lab namespaces were removed:
sudo ip netns list
```

Deleting a namespace holding `veth` endpoints instructs the kernel to clean up its attached interfaces, routes, and namespace-scoped rules. If `nft delete table` returns "not found" because the lab stopped early, inspect state and remove only your lab resources; never run `nft flush ruleset` on the host. If a lingering process still holds a namespace open, inspect running lab processes first; never kill all Python processes via `pkill -f python`.

### 24.2. Post-Lab Self-Check

- Can you distinguish **client-observed `RST`** from **server-kernel `RST` vs. firewall `RST`**?
- Why can server `ss LISTEN` coincide with client connect timeout during `DROP`?
- Why does `ss` showing no listener not prove `refused` if routing/backend never received `SYN`?
- If the server shows `SYN/ACK` departing yet the client times out, which hop do you investigate?
- If public port 8443 DNATs to backend port 8080, which port should `ss` check?
- Why does a `GET` returning 200 via `curl` not prove production auth or TLS if the lab used plain HTTP?

### 24.3. Never Copy Mutating Lab Commands to Production

The lab uses `ip netns add`, `nft add rule`, and `nft flush chain` to **intentionally** create faults in isolation. In production, stick to `ss`, `ip route get`, `nft list ruleset`, cloud flow/access logs, and bounded packet capture. Any firewall or routing edit must go through the owner with a ticket, pre-change baseline, narrow scope, rollback plan, and positive/negative validation.

## 25. Sixteen-Step Incident Runbook for "Cannot Connect to Port"

### Step 1 — Describe the Symptom for a Single Flow

Record hostname, actual A/AAAA IPs, source host/namespace, destination port, TCP vs. UDP, UTC timestamp, app error/exit code, and HTTP request ID if reached. Never ask "is the port open?" without specifying client source and protocol.

### Step 2 — Check Blast Radius

All clients or one subnet/ISP/VPN/AZ? IPv4 or IPv6? Only `/v2` or the entire host? One backend target or the whole LB? Identify a negative control (healthy client or target).

### Step 3 — Verify DNS and Effective Endpoint

Compare hostname resolution on the failing client against A/AAAA, proxy settings, DNS cache, LB VIP, NAT mapping, and chosen target. Record pre- and post-DNAT endpoints. Do not mechanically probe the public port on the backend host.

### Step 4 — Run a Bounded Connect Test

Use `nc` or `curl` with a short connect timeout from the right network/identity. Record refused/timeout/unreachable/TLS/HTTP, duration, source IP, and attempt count. Never scan thousands of ports.

### Step 5 — Read Routes and Neighbors from the Client

`ip route get`/`ip -6 route get`, source address selection, ARP/ND state, VPN/VRF, and local host `OUTPUT` policy. If `SYN` never leaves the interface, do not start by changing backend firewalls.

### Step 6 — Check Socket Listener in the Right Location

On the real server or container `netns`, inspect `ss -lntp` / Windows `Get-NetTCPConnection`; verify bind IP, post-DNAT port, transport, IP family, process identity, and time window. Host listener ≠ Pod listener.

### Step 7 — Capture on the Client Side If Authorized

Look for `SYN`, `RST`, `SYN/ACK`, ICMP, and retransmissions with exact tuples; record interface, `netns`, capture time, drops, and packet sequence. If the client sees `RST`, do not automatically claim no listener.

### Step 8 — Capture on Server Side / Inspect Flow Logs

Verify whether `SYN` arrives at the backend IP/namespace and whether the server emits `SYN/ACK` or `RST`. Where managed LBs forbid capture, inspect proxy, cloud flow/firewall logs, and request IDs.

### Step 9 — Pinpoint the `RST` Origin

Compare client/server captures, firewall `REJECT` policies/counters, proxy reset flags, and LB frontend/upstream telemetry. Never identify kernel origin solely from source IP when middleboxes exist.

### Step 10 — Check Forward vs. Return Path

If the server emits `SYN/ACK` yet the client never sees it, prioritize return routes, stateless ACLs, NAT/conntrack, and asymmetric stateful firewalls. If the server sees `SYN` with no reply, check `INPUT`/XDP/CNI/filter stacks.

### Step 11 — Inspect Effective Policy at the Exact Hook

Host `INPUT`/`OUTPUT`/`FORWARD`, `nft`/`iptables`/`ufw`/`firewalld`, K8s `NetworkPolicy`/CNI, cloud SG/NACL/NSG/VPC firewalls, WAFs, and service meshes. Verify rule match across flow, timestamp, and priority. Never disable firewalls to test.

### Step 12 — Inspect Connection and Application Layers

If TCP establishes, move to TLS SNI/cert/ALPN/mTLS, HTTP Host/path/status, gRPC trailers, backend health, and app logs. Never call HTTP 503 "port closed."

### Step 13 — Form Two Competing Hypotheses

For example, "backend not listening" predicts `SYN` reaches host, kernel sends `RST`, and `ss` shows no listener. "Firewall active `REJECT`" predicts `SYN` hits policy, firewall sends `RST`, and the listener may still exist. Choose a discriminating check rather than repeating `nc`.

### Step 14 — State Conclusions by Confidence Level

**Observed:** "Client `SYN→RST`; server `ss` shows no listener on 8443." **Inferred:** "No listener explains `RST` if `SYN` reached the host and no `REJECT` applied." **Confirmed:** when matching rule/counter/timestamps or policy logs, capture points, and controlled lab/canary checks rule out alternatives.

### Step 15 — Propose Owner-Approved Remediation with Guardrails

If no listener, app/service owner fixes bind/port/deployment. If `DROP`/`REJECT` by policy, network/security owner adds a **narrow allow rule** matching intended access. If route/NAT/LB, fix that hop and verify capacity/return state. Include rollback and zero security bypass.

### Step 16 — Post-Change Verification

Measure **TCP handshake + TLS/HTTP/gRPC business outcomes** from the right client cohort, SLO latency/errors, selected backend, and negative security controls. Watch idle timeouts, conntrack state, DNS TTLs, LB draining, and related zones; never close an RCA solely on `nc` reporting connected.

## 26. Twelve Diagnostic Scenarios with Counter-Evidence

### Scenario A — Server Process Running, Bound Only to Loopback

**Symptom:** Java process is up; `nc` from laptop to `10.20.1.25:8080` returns refused. On the VM itself, `curl http://127.0.0.1:8080` succeeds.

**Evidence:** `ss -lntp` displays `127.0.0.1:8080 LISTEN`, nothing on `10.20.1.25:8080`; `SYN` hits NIC and kernel emits `RST` with no host firewall `REJECT` match.

**Hypothesis:** Listener binds only IPv4 loopback; remote destination matches no listening socket.

**Counter-evidence:** If an official reverse proxy listens on `10.20.1.25:443` and proxies to loopback 8080, testing port 8080 directly from the laptop is **off-contract**, not a user-path outage.

**Action:** App/proxy owner confirms intended binding; adjust bind/port or expose via proxy per security policy—never open internal ports publicly to make an off-contract test pass.

### Scenario B — Firewall `REJECT` Causes Refused Despite Active Listener

**Symptom:** Server `ss -lntp` shows `0.0.0.0:8443 LISTEN`, yet client immediately receives `Connection refused`.

**Evidence:** `nft reject with tcp reset` matches client source and port 8443; firewall counters/trace logs align in flow/time, and client records `SYN→RST`. Server app logs show zero requests.

**Hypothesis:** Active firewall `REJECT` precedes listener, not a missing process.

**Counter-evidence:** If the rule matches only another source subnet or shows zero counter/log hits, inspect LB `RST`, listener lifecycle, or wrong destination IP.

**Action:** Security owner confirms intended policy. If the client should be allowed, propose a narrow allow rule with positive/negative tests; if unauthorized, `refused` is **correct behavior**, not a bug.

### Scenario C — Backend Not Listening, Yet Client Times Out Due to Upstream `DROP`

**Symptom:** Backend `ss` confirms port 8080 is not listening; client sees only `SYN` retries and timeout, no `RST`.

**Evidence:** Cloud firewall drops on the subnet before `SYN` reaches the VM; backend PCAP sees no `SYN`, and flow logs record `REJECT`/`DROP` for that tuple.

**Hypothesis:** **Two simultaneous issues**: transit policy drop and unstarted backend listener; client observes only the `DROP`, so timeout cannot prove "server is listening."

**Counter-evidence:** If the backend actually listens inside a container `netns` and NAT translates a different port, host `ss` checked the wrong endpoint; map destination first.

**Action:** Verify intended policy and deployment with owners; remediate each layer within scope without opening the firewall before backend/identity are ready.

### Scenario D — Server Receives `SYN` and Sends `SYN/ACK`, Yet Client Times Out

**Symptom:** Client TCP connect times out. Backend capture sees `SYN` arrive and `SYN/ACK` depart; `ss` shows `LISTEN`.

**Evidence:** Stateless NACL or return-path hop denies `backend:8443 → client:ephemeral-port`; asymmetric routing crosses a firewall lacking connection state.

**Hypothesis:** **Return-path** fault, not forward firewall `DROP` or closed port.

**Counter-evidence:** If server `SYN/ACK` never actually hit the wire due to XDP/queue/offload, host capture misleads; verify additional vantage points and capture quality.

**Action:** Network owner inspects effective routes, stateless outbound NACLs, and conntrack for minimal repair—never inflate TCP timeouts or open inbound SGs blindly.

### Scenario E — L4 DNAT Translates Public 443 to Backend 8443

**Symptom:** Client `nc` to `lb.example.test:443` connects. Backend `ss -lntp '( sport = :443 )'` returns empty. Operator prepares to report backend is not listening on 443.

**Evidence:** LB listener 443 forwards to `10.20.1.25:8443`; backend `ss` shows `0.0.0.0:8443`, and LB target health receives TCP handshakes.

**Hypothesis:** Operator checked **the wrong port at the wrong leg**; 443 is the frontend contract while 8443 is the backend port.

**Counter-evidence:** If the LB upstream target group actually forwards port 443 and the backend lacks a listener there, that would be a real misconfiguration; inspect LB selected upstream config.

**Action:** Document frontend→backend port mapping; test TCP/TLS/HTTP on both legs rather than exposing 443 on the backend by guesswork.

### Scenario F — Docker Container Binds Loopback While Host Port Is Published

**Symptom:** Docker host shows `0.0.0.0:18080->8080/tcp`, yet remote clients dialing `host:18080` get reset/502.

**Evidence:** Container app binds only `127.0.0.1:8080` inside container `netns`; port publishing forwards to container IP `172.18.0.3:8080`. Host forwarding reaches the container IP, finding no matching listener there.

**Hypothesis:** Container bind address mismatches published port forwarding, not a host-network block.

**Counter-evidence:** If container `ss` shows `0.0.0.0:8080 LISTEN`, investigate Docker DNAT, host `FORWARD` policy, rootless networking, or source firewall instead of loopback binding.

**Action:** App/container owner adjusts bind address per intended exposure while preserving host firewall restrictions; never run `--privileged` containers just to work around it.

### Scenario G — Kubernetes `Service` Has Endpoints Yet `NetworkPolicy` Blocks

**Symptom:** Client Pod calling `checkout.shop.svc.cluster.local:8443` consistently times out; direct calls from a Pod in the backend namespace succeed.

**Evidence:** Service maps `8443 → targetPort 8080`, `EndpointSlice` points to valid Pod IPs, backend `ss` shows `0.0.0.0:8080 LISTEN`. Egress `NetworkPolicy`/CNI on the client namespace denies the backend Pod selector; CNI drop logs match Pod identity, port, and flow time.

**Hypothesis:** Service and listener are fine, while client egress policy blocks traffic before reaching the Pod.

**Counter-evidence:** If CNI permits the flow and packets hit the backend returning `RST`, inspect listener IP family/port, Pod lifecycle, and `targetPort`; if the client failed DNS resolution, Pod→Pod policy is not the first suspect.

**Action:** Security/K8s owner adds a narrow allow rule matching namespace, selector, and port (or fixes the selector) under approval. Verify authorized clients pass while unauthorized Pods/namespaces **remain denied**.

### Scenario H — Cloud Security Group Allows Inbound While NACL Blocks Return Path

**Symptom:** EC2 backend `ss` shows TCP/8443 listening, SG ingress permits the source, yet client connects time out. Server capture records `SYN` in and `SYN/ACK` out.

**Evidence:** Subnet NACL egress or return route denies the reply tuple; VPC Flow Logs record corresponding `REJECT` entries in the window. Another instance in a different subnet works normally.

**Hypothesis:** Stateless ACL / return path fault, not missing listener or SG ingress deny.

**Counter-evidence:** If the client receives full `SYN/ACK` and fails during TLS handshake, the TCP return path worked for that handshake; inspect TLS/mTLS/certificates.

**Action:** Network/security owner corrects effective NACL + routing in the right direction without opening all ports; verify TCP, HTTPS, and negative controls afterward.

### Scenario I — IPv4 Refused While IPv6 Times Out

**Symptom:** `curl -4` to `api.example.test:8443` reports refused; `curl -6` times out. Default user requests sometimes succeed via fallback.

**Evidence:** `A` record points to an IPv4 VM with no listener; `AAAA` record points to an IPv6 VIP hitting firewall/ND/route `DROP`; captures show IPv4 `SYN→RST` and unanswered IPv6 `SYN` retries.

**Hypothesis:** Two separate issues across **two IP families**, not a single shared firewall rule.

**Counter-evidence:** If `curl -6` resolves through a different proxy or sends a different URL/Host, the two family tests are not controlled comparisons.

**Action:** Troubleshoot IPv4 listener and IPv6 path independently; never disable IPv6 fleet-wide. Inspect both A/AAAA resolution, actual selected addresses, and client fallback impact.

### Scenario J — L7 Proxy Accepts Client TCP Then Returns HTTP 503

**Symptom:** Mobile client connects over HTTPS and receives `503`, while Java backend `ss` shows no listener on `8080`.

**Evidence:** Ingress LB listener TCP/443/TLS passes; upstream logs record selected target `10.30.1.8:8080` connection refused, matching backend snapshot with no listener. The client receives an **HTTP response generated by the proxy**, not a TCP `RST` from the backend.

**Hypothesis:** Backend port 8080 is not listening or app is unready, causing proxy upstream failure while public port 443 stays open.

**Counter-evidence:** If backend logs show the request was handled and returned 503, it is not an upstream connect refusal; check response origin and trace ID.

**Action:** App/deploy owner restores listener/target readiness; inspect proxy-selected backends without modifying public client firewalls or TLS since frontend handshakes already pass.

### Scenario K — TCP Connect Succeeds, Then TLS Hostname Mismatch Fails

**Symptom:** `nc -vz` succeeds while `curl https://...` fails certificate verification. Operator wants to open more firewall ports to fix it.

**Evidence:** Full TCP `SYN→SYN/ACK→ACK` completes; TLS `ClientHello`/SNI reaches the endpoint, and the peer certificate SAN omits the URL hostname or the trust chain fails. Java logs `SSLHandshakeException` on that leg.

**Hypothesis:** Post-TCP TLS identity/trust issue, not a closed port or initial-`SYN` firewall `DROP`.

**Counter-evidence:** If TLS never starts because real requests time out at TCP connect, `nc` to a different IP or bypassing a proxy tested a different path; map the effective endpoint first.

**Action:** PKI/proxy/app owner fixes cert binding, SNI, or CA trust for the right hostname; **never** use `curl -k` or trust-all as TLS verification.

### Scenario L — UDP DNS Unanswered, Mistaken for "TCP/53 Closed"

**Symptom:** Client UDP/53 DNS queries time out; operator runs `nc -vz resolver 53`, sees refused, and concludes the DNS service is down.

**Evidence:** `nc -z` defaults to **TCP**, whereas the lab resolver serves only UDP/53; `ss -lnu` on the server shows the UDP listener and captures confirm UDP DNS traffic. A firewall policy may allow only one transport.

**Hypothesis:** Wrong transport tested; TCP refused does not prove UDP/53 is down.

**Counter-evidence:** If real UDP DNS queries also never reach the server, inspect UDP firewall/routing beyond port semantics; if TCP DNS is required (for large responses/zone transfers per policy), missing TCP support may be a separate requirement.

**Action:** Confirm the DNS UDP/TCP contract, test with `dig`/real DNS queries and authorized `tcpdump udp port 53`. Never open TCP/53 blindly or infer UDP firewall state from a TCP reset.

## 27. Four Reasoning Exercises from PCAP and Policy

### 27.1. Exercise A — Three Clients, One Backend on TCP/8443

**Simulated data:**

```text
Client A -> Backend: SYN
Backend -> Client A: RST,ACK
Backend ss: no listener on destination IP:8443
Host firewall: no matching REJECT rule
----------------------------------------------------------------
Client B -> Backend: SYN
Backend ingress capture: SYN observed
Backend ss: 0.0.0.0:8443 LISTEN
Host nft INPUT: rule ip saddr B tcp dport 8443 drop
----------------------------------------------------------------
Client C -> Backend: SYN
Client C <- RST,ACK
Backend ingress capture: no SYN for C in same window
Transit firewall: REJECT tcp-reset for C -> Backend:8443
```

**Question:** Do A, B, and C share the same root cause?

**Solution:** No. A matches **no listener**, B matches **host `DROP`** despite an active listener, and C matches **transit active `REJECT`**. Identical `refused` errors on A and C do not imply the same `RST` origin. Concluding A still requires verifying capture point, IP family, namespace, and timestamp; C requires matching transit policy/logs to rule out LB-generated `RST`.

**Counter-check:** If port 8443 actually runs inside a container namespace with DNAT port translation, A inspected the wrong local endpoint. If B's firewall rule matches a different source, verify real policy matching.

### 27.2. Exercise B — Four Vantage Points Locating First Failing Boundary

```text
Client capture:   SYN leaves 10.1.1.5:50110 -> 10.2.2.8:9443
Firewall ingress: same SYN observed
Firewall egress:  no SYN observed
Backend capture:  no SYN observed
Firewall logs:    DROP rule tcp dport 9443 from client subnet matched
Backend ss:       10.2.2.8:9443 LISTEN
```

**Question:** Fix app bind port or firewall?

**Solution:** The listener already exists; packets stop inside the firewall with a matching rule. **First failing boundary** is the firewall/forward path in the simulated data. Recommend security/network owner review policy and add least-privilege allow if authorized, with change control and negative testing. Do not raise HTTP timeouts or open unrelated public ports.

**Limitation:** Capture points and timestamps must be confirmed for the same packet/flow; if the firewall egress capture dropped packets or NIC offload interfered, "no `SYN` observed" alone is inconclusive.

### 27.3. Exercise C — Blocked Return Path

```text
Client 10.1.1.5:52200 sends SYN -> 10.2.2.8:8443
Backend sees SYN; emits SYN,ACK.
Client sees no SYN,ACK; retransmits SYN.
NACL entry denies reply towards 10.1.1.5:52200.
Backend ss: LISTEN.
```

**Question:** Is the failure outbound or return path?

**Solution:** **Return path** per simulated data; the server already responded. Changing bind addresses or adding host `INPUT` allow rules will not fix `SYN/ACK` dropped on return. Address stateless outbound ACLs, return routes, NAT/conntrack, and path symmetry. Afterward, verify client receives `SYN/ACK`, completes `ACK`, succeeds TLS/HTTP, and unauthorized flows remain blocked.

### 27.4. Exercise D — Insufficient Evidence to Select a Cause

```text
Observed from client only:
  3 SYNs to 198.51.100.20:443, no response.
No server-side capture.
No LB/firewall flow logs.
Unknown DNS cache, NAT mapping and target selection.
```

**Question:** Can you conclude firewall `DROP`?

**Solution:** **No.** This only shows a client-side connect timeout / no reply. Candidate causes include routing, neighbor resolution, firewall, NAT, LB, server down, return path, and capture gaps. Next discriminator: identify actual endpoint/LB route, obtain server-side capture or firewall flow logs, and inspect listener state in scope. Never make changes based solely on 3 client `SYN`s.

## 28. Investigation Report and Handoff to Application / Network / Security

### 28.1. Single-Flow Report Template — Firewall `DROP` Case

The entries below are **simulated data only** for practicing evidence-backed reporting. Do not treat them as live production measurements.

```text
INCIDENT ID           : HANDS-ON-NET-DEMO-003
Module                : NETWORK_TROUBLESHOOTING / Hands-On Troubleshooting
Window UTC            : 2026-12-08T02:10:00Z..02:14:00Z
Client source         : 10.10.1.15:51234 / VM-client / zone-a
Destination DNS       : api.example.test
Resolved VIP          : 198.51.100.80 / A record
Selected backend      : 10.20.1.25:8443 / VM-server / zone-b
Transport             : TCP/8443
Proxy/LB/NAT mapping  : VIP:8443 -> backend:8443 (confirmed by LB logs)
Client error          : connect timeout after configured 2s
Client PCAP           : SYN 3 attempts in capture window; no response
Server ingress PCAP   : same SYN reaches backend eth0
Server egress PCAP    : no SYN,ACK or RST emitted for matched flow
Server socket state   : 0.0.0.0:8443 LISTEN, process=api
Host policy           : nft input DROP matched client 10.10.1.15 TCP/8443
Rule identifier       : input-rule-17 (illustrative)
Firewall counters     : per-rule match observed in controlled lab window
Time synchronization  : clocks aligned within +/-20ms (illustrative)
Capture quality       : interfaces/filters verified; drops=0 (illustrative)
Observed              : SYN ingress + listener + matching DROP rule
Inferred              : Host input firewall prevents completion
Alternative checked   : no upstream RST, NAT mapping/route verified
Unknown               : other client cohorts, long-term rule history
Current user impact   : Client cohort A cannot TCP connect to this route
Mitigation proposal   : Security owner review narrow allow for authorized flow
Non-goals             : No all-sources/all-ports, no firewall disable
Change authority      : approval required; investigator read-only
Pre-change snapshot   : policy version, rule handle, effective endpoint
Positive verification : TCP handshake, TLS verify, HTTP health + business route
Negative verification : unauthorized source continues to be blocked
Rollback trigger      : security negative test fails or new cohort impacted
Post-change metrics   : connect success, 5xx, p95, errors by region/target
Evidence handling     : sanitized logs/PCAP, ACL, retention policy
```

### 28.2. Report Template When No-Listener vs. `REJECT` Remains Unresolved

```text
Observed:
  Client SYN -> RST,ACK in 2ms at captured interface.
Missing:
  Server-side listener state from incident window.
  Server-side packet capture.
  Firewall REJECT counters/logs.
  Load balancer reset/connection telemetry.
Conclusion:
  TCP connect refused/reset was observed at the client.
  Exact RST origin and whether backend listener existed remain UNKNOWN.
Next discriminator:
  Compare server ss + ingress/egress PCAP and effective firewall rule
  at the same UTC window; verify NAT/LB target mapping.
Do NOT claim:
  "Backend port was definitely not listening."
```

### 28.3. Hierarchy of Claims

| Level | Accurate example | Overstated example |
|---|---|---|
| **Observed** | "Client `SYN→RST`; server `ss` snapshot shows no listener on 8443." | "Firewall is unrelated." |
| **Inferred** | "No listener could explain `RST` if `SYN` reached host with no `REJECT`." | "Server kernel definitely sent the `RST`." |
| **Confirmed** | "`SYN` enters server; port 8443 not `LISTEN` at that time; server emits `RST`; no firewall `REJECT` match; path verified." | "Every refused error across the system is no-listener." |

### 28.4. Quality Checklist Before Publishing Root Cause

```text
[ ] Source and destination both identify actual client/target
[ ] DNS A/AAAA, proxy/VPN, LB selected target and NAT tuples mapped
[ ] TCP vs UDP protocol and exact public/backend ports distinguished
[ ] Client connect error, timeout and timing recorded without guessing
[ ] Server listener IP/port/family/netns/process at incident window checked
[ ] Client SYN/RST/ICMP events captured on confirmed interface
[ ] Server ingress/egress evidence or equivalent provider logs obtained
[ ] Firewall rule stage: INPUT/OUTPUT/FORWARD/eBPF/cloud identified
[ ] DROP vs REJECT action and rule identity/time match verified
[ ] Return route/conntrack/stateless ACL checked when SYN,ACK missing
[ ] Packet capture quality, offload and clock offsets assessed
[ ] Existing HTTP2/keepalive connections not conflated with new connect
[ ] Alternative hypotheses and falsifying observations documented
[ ] No production firewall disable, bulk port scan or conntrack flush
[ ] Security owner/approval/narrow change/rollback recorded
[ ] Positive TCP/TLS/HTTP and negative unauthorized tests planned
[ ] User-visible SLO and affected cohort measured after mitigation
[ ] Sanitized evidence and retention/access controls applied
```

### 28.5. Concise, Evidence-Backed Operational Summary

```text
During UTC window 02:10-02:14, client cohort A hit connect timeouts
to backend 10.20.1.25:8443. We verified SYN arriving at the backend
interface and an active LISTEN socket, with no SYN,ACK or RST reply;
an nft INPUT rule with action DROP matched the flow with concurrent
counters/logs. There is no evidence of "backend not listening" in this
window. Recommend security owner review a narrow allow rule for the
authorized source. No config changed yet. Post-change validation requires
TCP handshake, TLS/HTTP on the affected route, and negative tests from
an unauthorized source.
```

This statement is valid only if **every simulated data point was actually measured** in that environment. If any component is missing, downgrade the claim to Inferred or Unknown.

## 29. Mistakes to Avoid

- **"Refused = definitely no listener."** Firewall `REJECT tcp-reset`, L4/L7 proxies, and LBs also emit resets.
- **"Timeout = definitely firewall `DROP`."** Routing, neighbors, return paths, NAT/LB, dead backends, and capture gaps all cause timeouts.
- **"An `RST` with server source IP = sent by server kernel."** Middleboxes can synthesize source IPs and sequence numbers.
- **"No `RST` = firewall drop."** Capture could be on the wrong interface/filter, or `SYN` never left the client.
- **"`RST` after 60 seconds = port closed at connect."** Could be an idle reset on an `ESTABLISHED` connection.
- **"An ICMP unreachable = server firewall reject."** Could originate from an intermediate router.
- **"Host `ss` shows no listener = container is not listening."** Network namespaces are separate.
- **"Server `LISTEN 127.0.0.1:8443` = remote VIP 8443 is open."** Loopback listeners do not serve remote IPs directly.
- **"Server `[::]:8443` always accepts IPv4."** Depends on `IPV6_V6ONLY` and runtime settings.
- **"UDP port listening means TCP is listening too."** Transports are independent.
- **"`nc -u -z` succeeded means UDP port is definitely open."** UDP lacks a `SYN` handshake, and absent ICMP is not proof.
- **"`curl -k` returned 200 means HTTPS path is healthy."** Bypassing cert verification invalidates TLS validation.
- **"`nc` connected means business HTTP works."** Only proves TCP connect to an endpoint.
- **"Ping succeeded means TCP/8443 is permitted by firewall."** ICMP policy is separate from TCP.
- **"Ping failed means server is down."** ICMP may be blocked or rate-limited.
- **"Same hostname means clients use the same IP."** A/AAAA, split DNS, caches, and CDNs vary IPs.
- **"`curl --resolve` succeeded means public DNS is right."** That test intentionally bypassed DNS.
- **"IPv4 listener OK means IPv6 listener OK."** Address families and source policies differ.
- **"`ip route get` shows every process's path."** Marks, VRFs, `netns`, and source bindings can differ.
- **"Checking forward rules is enough; no need to check return rules."** Stateless ACLs, conntrack, and asymmetric paths break return traffic.
- **"Security Group allow proves NACL allows too."** Cloud controls enforce at independent layers.
- **"Empty `iptables` means no firewall exists."** Native `nft`, eBPF, or cloud policies may enforce instead.
- **"`nft DROP` rule exists means all packets are dropped."** Chain priority, match criteria, timestamps, and counters must be checked.
- **"Rule counters stayed zero means the flow never hit it."** The rule may lack a `counter` expression, logging may be off, or another rule matched first.
- **"Server `tcpdump` sees `SYN` means the app received it."** Capture often taps before `INPUT`/XDP/CNI filtering.
- **"No `SYN` in server `tcpdump` = 100% never reached VM."** Capture drops, wrong interface, timestamp skew, offload, or wrong `netns` explain omissions.
- **"`tcp.stream=7` in two files refers to the same socket."** Stream index is local to each file.
- **"TCP `ACK` = HTTP 200 and database commit."** TCP `ACK` only confirms bytes arrived at the TCP stack.
- **"TLS/HTTP 403/404/503 = port closed."** Receiving an HTTP response means an endpoint answered at L7.
- **"LB listener 443 = backend listens on 443."** Upstream ports frequently differ.
- **"Client TCP to LB succeeded = backend TCP connect succeeded."** L7 proxies open separate upstream legs.
- **"Cloud flow log `ACCEPT` = TCP handshake finished."** Flow logs sample/aggregate and do not replace PCAPs.
- **"Pod `Ready` = `Service`/`NetworkPolicy`/Envoy are fault-free."** Each layer operates independently.
- **"ClusterIP absent from host `ss` = Service port closed."** Services use dataplane translation, not local host sockets.
- **"Published Docker port = app binds container IP."** It may bind only loopback.
- **"Port-forward DNAT exists while backend doesn't listen on public port = bug."** Backend can listen on a different `targetPort`.
- **"Open `0.0.0.0/0` briefly to test faster."** Creates a high-blast-radius security bypass.
- **"Disable firewall to isolate `DROP`."** Drops security guardrails and destroys scene evidence; use an isolated lab namespace instead.
- **"Flush conntrack to clear timeouts."** Severs all live active connections.
- **"Restarting the app is a read-only check."** Mutates process/socket state and erases evidence.
- **"Without capture permission we can't investigate."** `ss`, LB/flow logs, counters, and policy inventories remain available.
- **"One success is enough to mark fixed."** Verify affected cohorts, user outcomes, and negative security tests.
- **"Sending a raw PCAP with TLS data isn't sensitive."** Metadata, SNI, client IPs, and plaintext legs remain exposed.
- **"Increase connect timeout to prove a firewall exists."** Longer timeouts do not locate the drop point.
- **"No HTTP `request_id` means `SYN` never arrived."** TCP/TLS can fail before HTTP handlers generate request IDs.

## 30. Self-Assessment Exercises with Answers

### Exercise 1 — TCP Without a Listener

Client `SYN` hits IP:8443, server ingress capture sees `SYN` and kernel sends `RST`, `ss` shows no listener on that IP:port, and no firewall `REJECT` matches. Primary conclusion?

**Answer:** **No matching TCP listener** on the server per evidence provided. Record namespace, IP family, timestamp, and reset origin; do not extrapolate to other IPs/ports.

### Exercise 2 — `DROP` With an Active Listener

Server `ss -lntp` shows `LISTEN 0.0.0.0:8443`. Client retries `SYN`; server PCAP sees incoming `SYN` with no reply; `nft INPUT drop` rule matches source/port/time. Enough to prioritize the firewall?

**Answer:** Strong evidence for **host firewall `DROP` before the socket**. After the owner applies a narrow rule, verify TCP/TLS/HTTP and unauthorized negative tests; never wipe all rules.

### Exercise 3 — `REJECT` Causing Refused

A server listener exists, yet `nft reject with tcp reset` matches the packet. Client reports refused. Is there a contradiction?

**Answer:** No. The firewall generates a TCP `RST` despite the existing listener. Client error strings alone cannot separate no-listener from active reject.

### Exercise 4 — `RST` Source IP

Client PCAP shows an `RST` whose source IP matches the backend. Did the backend kernel definitely send it?

**Answer:** No. A transit firewall or LB can synthesize `RST`. Require backend ingress/egress capture, proxy/firewall logs, flow mappings, and rule counters.

### Exercise 5 — `RST` After Handshake

Client completes `SYN`/`SYN-ACK`/`ACK` and sends TLS bytes before receiving `RST`. Was the port closed at connect?

**Answer:** Not for that established connection. Investigate TLS/proxy/app resets, idle policies, TCP sequences, and timing; the port accepted TCP connect during the handshake.

### Exercise 6 — Connect Timeout

`nc -vz -w 2` reports timed out. Can you conclude a firewall `DROP` rule is active?

**Answer:** No. Tool timeout only tells you connect did not finish within the budget. Gather client/server packet evidence, routes/neighbors, NAT/LB state, return path, and policy logs.

### Exercise 7 — Server Sends `SYN/ACK`

Backend capture shows `SYN` in and `SYN/ACK` out, yet client never sees `SYN/ACK`. What do you check first?

**Answer:** Return route, stateless ACLs, NAT/conntrack, and asymmetric firewall state—not app listener or backend `INPUT` rules.

### Exercise 8 — Loopback Binding

Process binds `127.0.0.1:8080`, and remote probe to `10.20.1.25:8080` gets refused. Should you open inbound SG port 8080 first?

**Answer:** No. If intended clients connect directly, app binding or forwarding is mismatched; verify intended security architecture with the owner. Opening an SG never turns a loopback socket into a remote listener.

### Exercise 9 — IPv6 Binding

`ss` shows only `0.0.0.0:8443 LISTEN`. Does that prove IPv6 `[2001:db8::20]:8443` is served?

**Answer:** No. That is an IPv4 wildcard; verify IPv6 listener/mapping, IPv6 routing, ND, and firewall separately.

### Exercise 10 — UDP Port 53

`nc -vz resolver 53` returns refused, while UDP `dig @resolver example.test` gets an answer. Is that contradictory?

**Answer:** No. `nc -z` defaults to TCP; UDP and TCP DNS have independent sockets and policies. Never infer UDP DNS failure from a TCP refusal.

### Exercise 11 — What Does TCP `ACK` Mean?

Client sees a TCP `ACK` for HTTP request bytes. Does that prove the backend database committed?

**Answer:** No. TCP `ACK` confirms bytes reached the TCP receive state per protocol; it does not prove HTTP handling or transaction commit completed.

### Exercise 12 — NAT Port Translation

Public endpoint `198.51.100.80:443` DNATs to `10.20.1.25:8080`. Backend `ss` shows no 443, only `8080 LISTEN`. Which backend port is right?

**Answer:** **`8080`** per mapping. Frontend contract 443 and backend listener 8080 are normal. Inspect effective LB/NAT config rather than opening 443 on the backend by guess.

### Exercise 13 — Docker Binding

Docker publishes `host:18080→container:8080`, yet the container app binds only `127.0.0.1:8080`. Why do remote calls fail?

**Answer:** DNAT/proxy targets **`container IP:8080`**, not container loopback; the socket does not match the destination address. Have the app owner bind the container interface or use the intended proxy architecture.

### Exercise 14 — Kubernetes `Service`

Kubernetes Service `ClusterIP:8443` does not appear in host `ss -lnt`. Does that mean the Service port is closed?

**Answer:** No. Services rely on dataplane translation; inspect `Service.port`/`targetPort`, `EndpointSlice`, Pod listener, CNI policy, and client source.

### Exercise 15 — `NetworkPolicy`

Pod B listens on TCP/8080 and same-namespace clients connect, while Pod A in another namespace times out. What should you check?

**Answer:** `NetworkPolicy` ingress/egress and CNI effective enforcement/selectors, DNS/service routing, and source identity; do not alter the listener since an authorized cohort already connects.

### Exercise 16 — L7 Proxy 502

Client connects over TCP/443 and receives HTTP 502; gateway logs "upstream connect refused" to `backend:8080`. Which port actually refused?

**Answer:** **Backend upstream TCP/8080** on the gateway→backend leg. Client frontend TCP/443 works. Investigate selected target, socket bind, and `REJECT` on the backend leg.

### Exercise 17 — Cloud SG and NACL

AWS SG inbound allows 8443. Stateless subnet NACL outbound denies responses toward client ephemeral ports. Can the client time out?

**Answer:** Yes. Stateful SGs do not override stateless NACL rules. Check both directions and effective network paths for exact client/server tuples.

### Exercise 18 — Flow Log `ACCEPT`

Cloud flow log records `ACCEPT` for a `SYN` flow. Does that prove the server process is listening and returning HTTP 200?

**Answer:** No. Flow logs reflect policy verdicts/telemetry in that scope; they do not confirm TCP `SYN/ACK`, TLS, or HTTP/app outcomes.

### Exercise 19 — Capture Quality

Server-side `tcpdump` shows no `SYN`, yet you captured on an interface outside the real ingress path and suffered packet drops. Can you conclude transit firewall `DROP`?

**Answer:** No. Verify capture point/`netns`, NAT/overlay, BPF filter, clocks, and drop counts. Absence only carries weight when coverage is verified.

### Exercise 20 — Rule Counter

`nft INPUT` contains `ip saddr A tcp dport 8443 drop` with no `counter` expression. `nft list` shows no incrementing counter. Does that prove the rule never matched?

**Answer:** No. A rule without `counter` does not track hits automatically; check effective action or authorized scoped telemetry in a lab. Never equate an absent metric with non-match.

### Exercise 21 — Client `SYN` Only

Client PCAP shows three `SYN` retransmissions with no reply. No server capture or NAT/LB selection info is available. What confidence level applies?

**Answer:** **Observed: connect did not complete at the client**; cause **Unknown**. Next discriminator: obtain actual backend selection/tuple, server-side capture or flow logs, and listener/policy state.

### Exercise 22 — Lab Cleanup

After testing `nft DROP`/`REJECT` inside `lab-server`, an engineer suggests running `sudo nft flush ruleset` on the host to clean up. Is that right?

**Answer:** No. That wipes the entire host firewall and is dangerous. Delete only `inet lab_filter` **inside `lab-server`**, stop lab processes, and delete only the two namespaces created for this lab.

### Exercise 23 — Positive and Negative Verification

Network owner adds a narrow allow for authorized service `A→B TCP/8443`. Client A connects and gets HTTPS 200; unauthorized client C also connects. Is recovery complete?

**Answer:** **No.** The failing negative security test proves over-permissive exposure. Halt or roll back per plan, tighten scope to the exact CIDR/identity/port, and retest both authorized success and unauthorized denial.

### Exercise 24 — Unproven Troubleshooting

A developer raises connect timeout from 2s to 30s and restarts the server; requests switch from timeout to success. Does that prove a firewall `DROP` was the root cause?

**Answer:** No. Restarting may create a new listener, refresh NAT/LB targets, reset connection pools, or alter routes; longer timeouts mask transient delays. Require before/after evidence, single-variable isolation, time windows, listener/capture/firewall logs, and competing hypotheses.

## 31. Summary Decision Tree

```mermaid
flowchart TD
  A["Client cannot connect to host:port"] --> B["Verify DNS A/AAAA, TCP/UDP,<br/>namespace, proxy, NAT/LB"]
  B --> C{"Did client TCP SYN leave the right interface?"}
  C -->|No| D["Route/neighbor/OUTPUT,<br/>client app and capture point"]
  C -->|Yes| E{"What did client receive?"}
  E -->|RST| F["Server ingress/egress PCAP<br/>ss listener and REJECT logs"]
  E -->|No reply| G["Server ingress capture<br/>forward vs return path"]
  E -->|SYN/ACK| H["TCP connected:<br/>move to TLS/HTTP/gRPC"]
  F --> I{"Listener exists on right IP:port/netns?"}
  I -->|No| J["No listener is candidate;<br/>verify exact RST origin"]
  I -->|Yes| K["Firewall REJECT, LB/proxy reset,<br/>process/stack behavior"]
  G --> L{"Did server see SYN?"}
  L -->|No| M["Transit route/firewall/NAT/LB<br/>or capture gap"]
  L -->|Yes| N{"Did server emit SYN/ACK or RST?"}
  N -->|No| O["INPUT/eBPF/CNI filtering,<br/>stack/namespace state"]
  N -->|Yes| P["Return path, conntrack/NACL<br/>or active reset"]
  D --> Q["Gather evidence and test counter-evidence"]
  J --> Q
  K --> Q
  M --> Q
  O --> Q
  P --> Q
  H --> Q
  Q --> R["Observed / Inferred / Confirmed<br/>propose narrow owner-approved fix"]
  R --> S["Positive TCP/TLS/HTTP test<br/>+ negative security verification"]
```

**Six key takeaways:**

1. **A non-listening port** typically triggers a TCP reset when `SYN` reaches the host unfiltered; however, `Connection refused` can also come from firewall `REJECT`, LBs, or proxies.
2. **Firewall `DROP`** typically leaves the client with no reply and a connect timeout; however, timeouts also stem from routing, neighbors, NAT, return paths, overload, or wrong capture points.
3. **`LISTEN` state must be verified on the exact IP, port, protocol, IP family, and network namespace.** Host ports, container ports, Kubernetes Service ports, and backend `targetPort`s often differ.
4. **Correlate client/server PCAPs, routes, firewall rules, and socket metadata** by exact flow and UTC window. Neither a single `RST` source IP nor a lone `ss` snapshot resolves every incident.
5. **Do not confuse TCP connect with TLS/HTTP business success.** `SYN/ACK` does not validate SNI/certs, API authorization, or gRPC status.
6. **Labs may induce `DROP`/`REJECT`; production must never disable protections to guess.** Propose only narrow, owner-approved changes with rollback, positive flow tests, and negative security tests.

**Conclusion:** To **distinguish a non-listening port from firewall-dropped packets**, follow **client symptom → verify destination/transport → check listener in exact namespace → two-sided PCAP for `SYN`/`RST`/`SYN-ACK` → correlate policy and forward/return paths → confirm reset origin or drop point with independent evidence**. Only remediate once the failing layer is isolated and tested against falsifiers; **never alter network config or disable firewalls by guesswork**.
