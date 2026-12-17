# Checking NAT Gateways, Egress, and Per-Resource Connection Limits

## 1. Opening Scenario: Why Does Only One External API Time Out Under High Load?

An application in a private subnet calls `https://payments.example.test:443`. In the morning under light traffic, HTTP 200 is steady; during peak hours, thousands of workers open concurrent connections to the same IP/port and begin reporting `connect timeout`. DNS still returns the right IP, the default route points to the NAT gateway, and several other Internet services remain healthy. The operations team immediately suggests "recreating the NAT gateway" or "opening all outbound in the firewall."

However, the exact same symptom can arise from different layers:

- **No valid egress path:** wrong private subnet route, NAT gateway not ready, or invalid path from NAT to the Internet gateway/next hop.
- **Policy block:** security group, network ACL, cloud firewall, Kubernetes NetworkPolicy, egress gateway, or destination allowlist disallows the flow.
- **SNAT/NAT resource exhaustion:** no remaining translated source ports/mappings or hitting connection limits toward a specific destination, even though routes and firewalls remain valid.
- **Conntrack exhaustion on the node/VM/Pod:** the OS or CNI cannot track more flow state before requests ever reach managed NAT.
- **Idle timeout / stale connection:** a middlebox purges flow state, and the application reuses an old socket and hits resets or timeouts.
- **Destination or proxy overload:** the external API throttles connections/rate, backlog fills, or a load balancer closes ports or returns 429/503.

Without pinpointing the **first drop point**, opening firewalls or replacing NAT is guesswork that can even destroy evidence and cause downtime.

This lesson belongs to the **Cloud Networking** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is systematic diagnosis from symptoms and blast radius to DNS, IP, routing, TCP, TLS, and HTTP, combining packet captures, flow logs, and resource metrics **before altering infrastructure**.

### Learning Objectives

After this lesson, you will be able to:

1. Trace an egress path from a Pod/VM/private subnet through routes, policies, NAT gateways, and the Internet; pinpoint **where SNAT actually occurs**.
2. Distinguish managed NAT gateways, self-managed NAT instances/routers, cloud egress firewalls, L7 proxies, Kubernetes node SNAT, and IPv6 direct egress.
3. Explain SNAT mappings, **available source ports**, connection tracking, protocol-state timeouts, port reuse, and per-**destination IP:port:protocol** behavior.
4. Gather distinct evidence for routing faults, SGs/NACLs, NAT capacity, node conntrack, local ephemeral ports, MTU, DNS, TLS, proxies, and remote APIs.
5. Build a timeline and cross-checks from client/app, subnet/VPC flow logs, NAT metrics, and firewall logs to the server/proxy.
6. Interpret architectural metrics for AWS NAT Gateway, Azure NAT Gateway, and Google Cloud NAT without conflating quota/metric semantics across providers.
7. Choose low-impact tests, estimate capacity with headroom, reduce connection churn with sensible pooling/keepalive, and propose changes with approval/rollback.

> **Scope and Safety:** Hostname `payments.example.test` and IPs `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` are illustrative only and do not represent live endpoints. Read-only commands apply inside authorized accounts/clusters; tracing commands may require elevated privileges and reveal sensitive addresses/metadata. Never alter default routes, disable firewalls, delete NAT gateways, add public IPs, enable promiscuous captures, or flush conntrack in production on your own.

## 2. Definitions: Outbound Egress, SNAT, NAT Gateway, and Conntrack

### 2.1. Egress Is a Journey, Not a Single Resource

**Egress** is traffic leaving a workload source toward another destination—the Internet, SaaS, on-premises, another VPC/VNet, or a private service. Not every egress flow hits the Internet or NAT:

- Private subnets to the IPv4 Internet may require a NAT gateway.
- Private subnets to a VPC endpoint/PrivateLink/private service may take a **private route** without public SNAT.
- VPN/Direct Connect/ExpressRoute/Interconnect to on-premises may use private addresses through a transit hub.
- IPv6 may route directly with proper security policies; NAT64/DNS64 is a separate case.
- HTTP/HTTPS egress proxies, service-mesh egress gateways, or firewall appliances can add hops, change source IPs, or terminate TCP/TLS.

The first question is therefore **"which next hop does this request actually traverse?"**, not "does a NAT gateway exist in the VPC?".

### 2.2. SNAT Rewrites Source Address/Port So the Destination Can Reply

Example TCP connection:

~~~text
Before SNAT, workload in private subnet:
  10.40.2.21:51324 -> 203.0.113.40:443  TCP

After SNAT at egress boundary:
  198.51.100.12:42107 -> 203.0.113.40:443  TCP

Return flow before reverse translation:
  203.0.113.40:443 -> 198.51.100.12:42107  TCP

After reverse translation:
  203.0.113.40:443 -> 10.40.2.21:51324  TCP
~~~

NAT must record mappings and state to translate the return direction. Depending on cloud provider and architecture, **private→public address mapping, source ports, and NAT layer ordering** vary; a NAT gateway may have multiple private and public IPs, or a workload may undergo node-local SNAT before hitting cloud NAT.

**SNAT** rewrites source; **DNAT** rewrites destination; **PAT/NAPT** can also rewrite source ports. An egress flow from a Pod may undergo two SNATs: Pod IP → node IP, then node/private IP → public egress IP. In that case, track the **original tuple, post-node-NAT tuple, and public tuple**.

### 2.3. The 5-Tuple Is a Starting Point, Yet NAT Is Not One Global Port Table

An IP flow is typically identified by:

~~~text
(source IP, source port, destination IP, destination port, L4 protocol)
~~~

Source ports per IP are finite, yet **do not assume** a NAT gateway holds only "~65k connections total." Some NAT implementations can **reuse translated source ports when the destination tuple differs**, some **allocate port blocks per VM/Pod/address/destination**, and providers impose their own quotas. Effective limits depend on:

- NAT type and provider;
- Number of effective public/NAT IPs;
- Destination IP, destination port, and protocol;
- Port-allocation policy and number of sharing sources;
- Concurrent active flows, retention/timeouts, and reuse rules;
- Per-gateway throughput, packets-per-second, and connection-creation limits.

**Never hard-code one cloud's numbers when designing for another.** For capacity calculations, consult official quotas and metrics for your exact **gateway type, region, account, and timeframe**.

### 2.4. Conntrack Is Not the SNAT Port Pool

**Connection tracking** stores flow state so firewalls/NAT can decide which connection a packet belongs to. A Linux node may use `nf_conntrack` or CNI eBPF maps, whereas a managed cloud NAT gateway maintains **provider-operated state** that cannot be inspected with `conntrack -L` on a VM.

Two distinct failures:

~~~text
Node conntrack full:
  Pod -> node packet may be dropped before cloud NAT
  Gateway metrics may show no port allocation pressure

Managed NAT port allocation exhausted:
  Node flow state appears healthy
  Gateway shows allocation failures for affected destination/workload
~~~

If `nf_conntrack: table full` appears in node logs, do not rush to add an Elastic IP to the gateway without proving node drops are the cause. If the gateway reports allocation failures, do not rush to raise `nf_conntrack_max` on the node.

## 3. Three Common Egress Architectures and Their Exceptions

### 3.1. Private IPv4 Subnet to the Internet via Public NAT

~~~mermaid
flowchart LR
    A["VM / Pod<br/>10.40.2.21"] --> S["Private subnet route<br/>0.0.0.0/0"]
    S --> N["NAT gateway<br/>SNAT state/ports"]
    N --> R["Public egress route<br/>internet next hop"]
    R --> I["Internet API<br/>203.0.113.40:443"]
    I --> R --> N --> S --> A
~~~

This diagram is **logical** and does not claim NAT appears as a traceroute hop. For example, an AWS public NAT gateway usually sits in a public subnet needing public egress via an Internet gateway; Azure NAT Gateway **associates with a subnet**, and Google Cloud NAT is a distributed NAT service handled by the provider's network rather than a VM appliance on the datapath. Thus **configuration point** and **packet-processing point** do not always match diagram layout.

A NAT gateway typically handles outbound flows and replies, **not serving as an automatic public inbound endpoint**. Public ingress requires an LB/public endpoint and policies; never treat a NAT EIP as an address accepting inbound TCP to a VM.

### 3.2. Egress Through a Firewall/Proxy and NAT

~~~mermaid
flowchart LR
    P["Private VM/Pod"] --> RT["Route / CNI policy"]
    RT --> FW["Egress firewall appliance"]
    FW --> NX["NAT gateway / SNAT"]
    NX --> X["External API"]
    FW -. "Some architectures" .-> PR["HTTP CONNECT proxy"]
    PR --> X
~~~

If the app uses an HTTP proxy, the actual socket peer may be the **proxy IP**, not the origin server. Proxies can open separate TCP connections, resolve origin DNS themselves, maintain upstream pools, and carry different public egress IPs. Cloud NAT may see traffic only from the **proxy** rather than individual Pod sources.

Check proxy environment/PAC settings, route/firewall policies, and request logs before blaming the "NAT gateway."

### 3.3. Kubernetes Pod → Node SNAT → Cloud NAT

~~~mermaid
flowchart LR
    P["Pod<br/>10.244.2.17:51000"] --> C["CNI / kube-proxy / eBPF"]
    C --> H["Node IP<br/>10.40.2.21:42000"]
    H --> N["Managed NAT<br/>198.51.100.12:35000"]
    N --> B["SaaS API<br/>203.0.113.40:443"]
~~~

This is an **example with two SNAT stages**; not every CNI performs SNAT at the node. Some CNIs preserve Pod source IPs into the VPC or SNAT only non-cluster ranges, while some workloads use dedicated egress gateways/egress IPs. If the cloud NAT sees only **node IPs**, port capacity can be shared across many Pods per node; operators must inspect both **node conntrack/SNAT pools** and the gateway.

### 3.4. Intentional Bypasses: Private Endpoints and IPv6

- **Private endpoints:** storage/databases/provider APIs with private IPs via VPC endpoints/PrivateLink route privately without public SNAT. Seeing zero gateway metrics for such flows may be **expected architecture**.
- **IPv6 direct egress:** if workloads have IPv6 and Internet IPv6 routes/policies, they do not necessarily use IPv4 NAT; an egress-only gateway can allow outbound IPv6 without unsolicited inbound.
- **NAT64/DNS64:** IPv6-only apps reaching IPv4-only targets may use NAT64 and DNS64 per provider design, with different quotas/mappings from standard IPv4 public SNAT.
- **Peering/transit/private WAN:** routes to RFC1918 ranges may take VPC peering/transit gateway or private links instead of public NAT.

Never assume "all `0.0.0.0/0` goes through NAT" when special longest-prefix matches, IPv6 routes, policy-based routing, proxies, or virtual appliances exist.

## 4. A Flow Must Be Specified Down to `IP:port:protocol`

Before inspecting NAT metrics, lock down:

~~~text
Incident ID / UTC timezone / client source:
Cloud/provider/account/project/subscription/region/zone:
VM/pod/node instance ID and subnet/interface IP:
Original source IP:port, after-node-SNAT tuple if any:
Destination FQDN, resolved A/AAAA, actual IP:port, TCP/UDP:
Proxy/VPN/egress gateway, Host/SNI, expected HTTP method:
Expected NAT gateway(s) per route and subnet:
Public egress source IP observed at destination if available:
Error: DNS NXDOMAIN, no route, TCP timeout, RST, TLS alert, HTTP 429/503:
Time window, N concurrent connections, connection rate/s, retries:
Authorized security policies read, prior remediation/restarts:
Evidence sources/permissions, log privacy/retention:
~~~

A SaaS hostname may return **multiple IPs** or sit behind a CDN; NAT port pressure toward one `destination IP:443` can differ from another. Having only a domain name in a ticket without the actual remote IP/port makes conclusions about **per-destination port allocation** error-prone.

### 4.1. IPv4/IPv6 Split and Actual DNS Used

~~~bash
# Only when authorized and these tools exist on the app host
getent ahosts payments.example.test
dig payments.example.test A
dig payments.example.test AAAA

# Check route to actual target IP without modifying routes
ip -4 route get 203.0.113.40
ip -6 route get 2001:db8:2::40
~~~

`dig` queries DNS directly and may differ from `getent`/app resolvers (NSS, hosts, caches, DoH/proxies). If the app uses an HTTPS proxy, cloud NAT may see TCP only to the proxy. `ip route get` predicts kernel routing inside the current network namespace and **does not show cloud subnet routing or NAT policies**.

### 4.2. Separate Direct TCP Checks from Application Status

~~~bash
# Illustrative URL; use an authorized endpoint in your environment
curl -sS -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'ip=%{remote_ip} code=%{http_code} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://payments.example.test/health'
~~~

The `time_*` values are **cumulative timestamps from transfer start**, not independent durations to sum. TLS/HTTP errors after TCP connect are not automatically NAT port exhaustion. `curl` may honor different proxy env vars from the app runtime; record actual `remote_ip`, noting if it is a proxy peer. Never use `-k` as a "fix," as it skips TLS certificate verification.

### 4.3. On a Windows Source VM

~~~powershell
# Read-only, run on the exact VM / source device
Get-NetIPConfiguration -Detailed
Get-NetRoute | Select-Object InterfaceIndex, DestinationPrefix, NextHop, RouteMetric
Get-DnsClientServerAddress
Resolve-DnsName -Name payments.example.test -Type A
Test-NetConnection -ComputerName payments.example.test -Port 443 -InformationLevel Detailed

# TCP state by PID without altering the network stack
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
~~~

`Test-NetConnection -Port` tests TCP connectivity, **not TLS or HTTP**. Running it from an admin laptop instead of the private-subnet VM changes source, route, and NAT, failing to represent the broken workload.

## 5. Verify Egress Routing Before Hunting for Port Exhaustion

### 5.1. Start from the Effective Route of the Exact Subnet/ENI

Questions to answer:

1. Which interface/subnet is the workload actually attached to? Does a Pod use node IP or VPC-native Pod IP?
2. Which IPv4/IPv6 destination IP did the app choose, and what is the longest-prefix-match route?
3. Does the default/explicit route point to a NAT gateway, private endpoint, transit gateway, Internet gateway, firewall appliance, or proxy?
4. Is the NAT resource **ready/available** per provider in the right region/zone/subnet? For zonal NAT, does traffic align with the right zone/routing design?
5. Is the NAT's own outbound path (public subnet/Internet gateway or provider equivalent) valid?
6. Where do return packets and translation state live?
7. Are there HA/alternate routes sending part of a subnet/nodes out a different gateway?
8. Did cloud route tables or route propagation change near the incident start?

If a route diverts into a blackhole or nonexistent next hop, **low NAT capacity metrics are normal** because traffic never reaches the gateway.

### 5.2. Linux Host Routes and Cloud Routes Are Two Separate Layers

~~~bash
# Read-only routes in the active host/network namespace
ip -br addr
ip -4 route show table main
ip -4 rule show
ip -4 route get 203.0.113.40

# IPv6 when the workload is dual-stack
ip -6 route show
ip -6 route get 2001:db8:2::40
~~~

A VM typically sees a default gateway on its virtual NIC rather than a "NAT gateway ID" in `ip route`. The gateway next hop is handled by cloud SDN via the subnet route table. **Host route success does not prove cloud egress routing or NAT address allocation is right.**

### 5.3. An RFC1918 Target Should Not Be Forced Through Internet NAT by Default

If a SaaS offers a private endpoint, a `10.80.0.0/16` route to a transit hub can beat `0.0.0.0/0` to NAT. Two HTTPS/443 services may use **one direct private path and one public SNAT path**; do not compare aggregate Cloud NAT metrics and blame NAT for both. Inspect the actual destination IP and longest-prefix rules.

### 5.4. Route Changes Mid-Incident

~~~text
10:00 subnet default route -> NAT-A (available)
10:03 deployment changes route -> virtual appliance
10:04 application connect timeout
10:06 rollback route -> NAT-A
10:07 application reconnect succeeds
~~~

With a timeline like this, focus on the route change/virtual appliance—there is no evidence of NAT-A port exhaustion yet. Gather route-change audit logs, effective route snapshots, flow logs, and client failures **before re-editing**; in emergency restoration, record the rationale and owner.

## 6. Security Groups, Stateless ACLs, and Egress Firewalls

### 6.1. Having a Route Does Not Mean Policy Permits It

A flow can be blocked at:

- VM/Pod local firewall / iptables / nftables / eBPF;
- Kubernetes NetworkPolicy or service-mesh egress policy;
- Cloud security group/NSG on the workload interface;
- Subnet/network ACL (sometimes **stateless**, requiring allowances in both request and reply directions);
- Firewall appliance, egress gateway, and destination allowlists;
- On-premises/private network firewalls;
- Remote SaaS/provider firewalls or IP allowlists.

**Which policies are stateful vs. stateless is product-specific**; do not treat every cloud like AWS security groups and AWS network ACLs. With stateless ACLs, ephemeral source ports on the return path must be permitted properly.

### 6.2. How Firewall Errors Differ from NAT Capacity Errors

| Observation | Points toward policy | Points toward NAT resources |
| --- | --- | --- |
| Only one source identity denied regardless of load | Yes | Less likely unless quota is per-source |
| Failures start alongside a rule rollout | Yes | Only if rollout changed routing/flows |
| Failures rise with concurrent connections to one dest | Check rate-limit policies | Possible port pressure/conntrack |
| CNI/firewall flow log shows explicit DENY | Strong | Does not mean NAT is full |
| NAT metric reports port allocation failures at same time/dest | Does not exclude parallel policy | Stronger |
| No SYN in NAT-side capture | Possibly dropped before NAT | Or wrong capture / never reached NAT |
| Backend returns HTTP 403/429 | L7/auth/rate-limit | Not a sign of SNAT port exhaustion |
| TCP connection established, TLS fails | TLS/mTLS/cert policy | NAT already allocated a mapping for that flow |

Base decisions on **timing, source tuples, verdicts, and quota metrics**; never open `0.0.0.0/0` across all security controls just because of a timeout.

### 6.3. Flow Logs Are Point-of-Capture Evidence, Not End-to-End Packet Captures

VPC/VNet flow logs are usually **aggregated records by flow/time window**, potentially sampled, and may omit individual packets, payloads, or inner/outer NAT tuples depending on capture point. `ACCEPT` at an interface means policy accepted traffic at that point; it **does not guarantee the NAT gateway allocated an SNAT port, the remote server received the request, or HTTP returned 200**.

If flow logs show `REJECT`, verify the exact ENI/instance, source/destination/port/time, and rule semantics; **do not treat every unlogged packet as dropped**, since logging coverage has limits.

## 7. SNAT Port Allocation: Capacity Is Not Simple HTTP Request Count

### 7.1. One Hot Destination IP Can Exhaust a Local Pool

Many clients call the same `203.0.113.40:443/TCP`. NAT needs unique translated tuples to route replies back to concurrent connections. If the provider limits **simultaneous unique-destination connections** or assigns fixed port blocks per VM, one "hot" destination can hit allocation failures while calls to another API succeed.

**Do not look only at total outbound bandwidth**: port exhaustion can occur at low throughput when tens of thousands of TCP sockets sit idle or churn rapidly.

### 7.2. Hypothetical Capacity Calculation with Headroom

Suppose a test design (purely hypothetical, **not a real cloud quota**) permits at most `Q = 40,000` concurrent translated connections to **one destination IP:port:protocol** per public egress identity. Measured load:

~~~text
Source worker replicas: 400
Average simultaneous TCP connections per replica to same destination: 120

Estimated concurrent connections = 400 * 120 = 48,000
Hypothetical per-egress-identity quota Q = 40,000
Required headroom target = 80% of Q = 32,000
~~~

Under these hypothetical numbers, **48,000 > 40,000**, indicating high exhaustion risk. Yet concluding in reality requires knowing:

- Do workers actually target the exact same destination IP:port through the same NAT public IP?
- Does the provider assign dynamic ports or per-VM limits?
- Does the NAT hold multiple public IPs with effective flow distribution?
- Are those sockets spread across multiple destination IPs or multiplexed via HTTP/2?
- Does mapping state/idle retention hold ports after the app closes them?
- Is a lower bottleneck hit first, such as node conntrack, per-source ephemeral ports, or an upstream connection cap?

Illustrative formula:

\[
C_{\mathrm{required}} \approx \sum_{w=1}^{N_{\mathrm{workers}}} C_{w,\mathrm{simultaneous}}(d,p,\mathrm{proto})
\]

For each destination, effective capacity is the **minimum** across quotas, mappings, pools, conntrack, throughput, and remote server limits; **you cannot simply multiply public IPs by a fixed constant across all clouds**.

### 7.3. Connection Reuse Helps, but Is Not "Keep Every Connection Forever"

HTTP/1.1 keep-alive, HTTP/2 multiplexing, gRPC channel reuse, and client connection pooling can reduce **TCP handshakes/SNAT mappings per request**. However:

- Oversized pools still hold idle sockets consuming NAT state;
- Long-lived connections can hit NAT idle timeouts or firewall/remote idle timeouts;
- HTTP/2 and gRPC streams still face server `MAX_CONCURRENT_STREAMS`, client limits, per-connection flow control, and backpressure;
- Multiplexing too many requests onto one connection ties fate to a single path/socket, requiring sound retries and circuit breakers;
- Servers may actively close idle connections, so clients must detect closures and reconnect safely.

Do not set infinite keepalives or aggressive heartbeats as a "port-exhaustion fix": that keeps mappings pinned longer and adds packets/charges.

### 7.4. Connection Creation Rate and Concurrency Are Two Distinct Problems

Example:

~~~text
Case 1: 20,000 long-lived TCP connections, 200 new connections/s
Case 2: 5,000 simultaneous TCP connections, 60,000 new connections/s
~~~

Case 1 stresses the **active mapping pool**; Case 2 stresses **new-connection rate, allocation/recycling, tracking churn, or remote accept rate**. Both can yield `connect timeout` yet require different metrics.

Monitor **concurrent mappings**, **new connection attempts/s**, **allocation failures**, **idle timeouts**, **packet drops**, **PPS**, **throughput**, and backend 429/503. Never diagnose port exhaustion from requests-per-second alone.

## 8. Distinguishing Three Commonly Conflated "Out of Ports/Connections" Failures

### 8.1. Client Ephemeral Source Port Exhaustion

On a VM/process, each outbound TCP socket requires a local endpoint. With many connections to the same remote IP:port, ephemeral ports, bind targets, or file descriptors can run out **before packets leave the host**.

Signs:

- App `connect()` returns local `EADDRNOTAVAIL` (Cannot assign requested address), `EMFILE`/`ENFILE` (file descriptor limits), or OS equivalents;
- Socket states and local port usage are very high, or the process binds a narrow fixed port range;
- No corresponding SYN appears in egress captures because failure occurs **before sending**;
- Cloud NAT gateway metrics show no allocation pressure because flows never reach the gateway.

OSes and APIs report errors differently; never treat `ETIMEDOUT` as definitive proof of local ephemeral exhaustion.

~~~bash
# Linux: read-only check of ephemeral range and TCP/socket state
cat /proc/sys/net/ipv4/ip_local_port_range
ss -s
ss -tan state established
ss -tan state time-wait
ulimit -n

# Count only when authorized and output won't add heavy load
ss -Htan state syn-sent | wc -l
ss -Htan state time-wait | wc -l
~~~

`ss -s` reports total sockets in the **current network namespace**, not necessarily just the failing process. Seeing many `TIME_WAIT` sockets alone does not prove ephemeral exhaustion: inspect destinations, ports, socket ownership/port ranges, and exact `connect()` errors. **Never tune `ip_local_port_range` or `tcp_tw_reuse` based on a single snapshot.**

### 8.2. Node/VM Conntrack Table Exhaustion

Linux kernel netfilter conntrack enforces a state-entry limit. Near full, new flows can be dropped or fail state tracking; CNI providers may also use eBPF conntrack maps alongside or instead of netfilter.

~~~bash
# On an authorized Linux node/VM: read-only counters and limits
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# Requires appropriate tools/permissions; avoid dumping all flow entries
sudo conntrack -S

# Kernel logs often record table-full messages if readable
sudo dmesg --ctime | grep -i 'nf_conntrack.*table full'
~~~

**Never run `conntrack -F`**, and do not blindly raise `nf_conntrack_max`: holding more state consumes RAM and can mask connection leaks. Running `conntrack -S` inside a Pod may not observe node-level CNI eBPF conntrack; Kubernetes often requires telemetry from the exact node/CNI. Nor is every NAT implemented via Linux iptables conntrack; managed cloud NAT state usually **does not appear** in host `/proc`.

Track `count/max` **over time**, `insert_failed`/drop counters, kernel logs, app SYN attempts, and CNI verdicts. If the node nears max while NAT gateway allocation failures stay flat, investigate the node path first.

### 8.3. Managed NAT Translated Port or Mapping Exhaustion

When the source sends SYN along the right route and the gateway receives the flow yet **cannot allocate a NAT mapping** for the destination, you may observe:

- Provider NAT metrics showing rising allocation errors/port exhaustion/drops in the exact window;
- TCP connect failures concentrated under high concurrency toward the same destination IP:port;
- Existing flows continuing to work while new connections fail;
- Failure rates dropping once load eases or egress IPs/resources are adjusted under approval;
- Destination or server ingress seeing no SYNs matching the failed attempts.

**Never rely solely on a metric's friendly name:** read whether the provider metric counts **failed attempts, dropped packets, created connections, active connections**, or allocated quota; align timestamps, NAT resource ID/subnet attachment, and destination breakdown.

### 8.4. Three-Layer Blocker Matrix

| Layer | "First failing" evidence | Measurement source | Remediation direction after verification |
| --- | --- | --- | --- |
| App/OS ephemeral port/FD | Local connect error, no SYN emitted | App logs, `ss`, OS counters | Pooling/reuse, reduce fan-out, process FD/socket design |
| Node/VM conntrack/CNI | SYN leaves Pod, dropped/`insert_fail` at node | Conntrack/CNI metrics, node logs/capture | Node/CNI capacity/policy, traffic distribution |
| Managed NAT gateway | Node sends cleanly, NAT allocation failure at exact gateway | Cloud NAT metrics/logging, flow/endpoint evidence | Reduce concurrent mappings, distribute egress resources/IPs, capacity plan |
| Proxy/egress firewall | Proxy upstream queue/ACL/limit | Proxy/firewall logs, metrics | Proxy pool/connection/allowlist policy |
| SaaS/backend | TCP RST, HTTP 429/503, server throttling | Server response headers, provider status, request ID | Backoff/rate limiting/contract/endpoint capacity |

A single flow can hit **multiple limits simultaneously**. Never blame cloud NAT as root cause if the OS returned `EADDRNOTAVAIL` before transmitting a packet.

## 9. TCP State, Connection Pooling, and NAT Idle Timeouts

### 9.1. SNAT Mappings Have Their Own Lifetimes

Managed NAT keeps mapping/flow state per protocol and state, and purges state when **idle long enough**. An application holding a TCP socket may believe the connection is `ESTABLISHED` while the NAT mapping has expired; packets sent after idle can be dropped, reset, or trigger retries depending on the product and timer behavior.

Example:

~~~text
T0  Client opens TCP through NAT -> server accepts
T1  HTTP request succeeds; client pool keeps socket idle
T2  NAT mapping expires after provider-specific idle timeout
T3  Client reuses old socket; write/read fails or times out
T4  Client opens a NEW connection; request succeeds
~~~

The takeaway is not "NAT always closes connections after exactly 5 minutes"; idle timeouts vary by **TCP vs. UDP, cloud resource, configuration, release, and flow state**. Check documentation/quotas, active configuration, and idle-timeout logs/metrics where available.

### 9.2. TCP Keepalive and Application Heartbeats Are Not Identical

- **TCP `SO_KEEPALIVE`:** kernel-sent keepalive probes when enabled and tuned in OS parameters; default intervals can be longer than NAT idle timeouts.
- **HTTP/2 PING / gRPC keepalive:** application-protocol heartbeats generating connection traffic; many servers/proxies enforce anti-ping-flood policies.
- **WebSocket/MQTT/application ping:** app-layer heartbeats, still subject to LBs/proxies and servers.
- **HTTP keep-alive:** simply reuses a TCP connection across multiple HTTP requests; it does not send heartbeats while completely idle.

**Do not enable aggressive keepalives** across thousands of connections just to suppress idle resets: it pins NAT mappings longer, increases CPU/bytes, and can violate server policies. Instead, set **client pool idle timeout < path idle timeout**, use graceful reconnects, backoff/jitter, and monitor actual open connections.

### 9.3. `TIME_WAIT` and Port Reuse

An app opening and closing sockets rapidly can accumulate many `TIME_WAIT` sockets on the client or trigger gateway mapping retention. Yet **`TIME_WAIT` managed by TCP endpoints** is not identical to provider NAT table timers across all clouds. You cannot take the host `TIME_WAIT` count and directly equate it to SNAT ports held in cloud NAT; check flow mapping policies, connection churn, and provider metrics.

### 9.4. HTTP/2 and gRPC Reduce Connections but Introduce Other Bottlenecks

Multiplexing 20,000 HTTP requests over 200 HTTP/2 connections instead of 20,000 TCP connections generally eases NAT mapping pressure. However, each connection enforces concurrent-stream limits, flow control, and upstream request queues. Too small a pool causes head-of-line queuing; too large a pool revives SNAT pressure. Measure **connections/s, streams/connection, p95/p99 latency, and timeouts** together.

### 9.5. Retry Storms Amplify Failures

~~~mermaid
flowchart LR
    E["NAT/egress new connect failures"] --> R["Client retries immediately"]
    R --> C["Connection attempts/s increases"]
    C --> P["Port/conntrack/proxy pressure rises"]
    P --> E
~~~

An initial allocation failure can trigger unthrottled retries, starving the pool further. Mitigation requires **exponential backoff + jitter, bounded retry budgets, concurrency caps, circuit breakers, and load shedding** aligned with idempotency semantics. Never blindly retry every POST/payment call, which can duplicate transactions.

## 10. Reading NAT Gateway Metrics by Provider

### 10.1. Questions Metrics Must Answer (Not Just a Metric Called "Connections")

| Question | Metric group needed | Cautious interpretation |
| --- | --- | --- |
| Are new requests reaching NAT? | New connection attempts/created, packet ingress | If 0, traffic may be taking another route |
| Is NAT failing to allocate mappings? | SNAT/port allocation failures, drops due to no resources | Correlate with source/dest and load |
| Are there many concurrent mappings? | Active connections, connection state, port usage | Not equal to HTTP requests |
| Are idle flows being purged? | Idle-timeout events/metrics, connection resets | NAT may not be the expiring hop |
| Is the data plane saturated? | PPS, BPS, max throughput, packet drops | Can saturate before port exhaustion |
| Which public IPs are in use? | NAT public IPs/addresses, translation logs, server-observed source | Affects egress allowlists and port partitioning |
| Is one destination hot? | Flow breakdown by destination IP:port/protocol if supported | Aggregate NAT metrics can hide hotspots |
| Is only one subnet/zone failing? | Route/subnet associations, per-gateway/zone metrics | Do not read metrics from a different gateway |

**Exact metric names, meanings, and units vary by cloud/version.** For example, "drop count" can have several causes; read the provider's metric definition and use flow/policy logs to confirm the reason. Default NAT dashboards often lack per-destination breakdowns; combine source/proxy/firewall logs with NAT telemetry.

### 10.2. AWS NAT Gateway: IDs, Routes, and CloudWatch

For an AWS VPC **public NAT gateway**, identify:

- NAT gateway ID, state, VPC/subnet/AZ or regional mode if supported, private/public IPs, and actual EIP associations;
- Private subnet route table selecting the gateway for IPv4 destinations; public NAT path to the Internet gateway;
- Security groups on **workloads/ENIs** and network ACLs on relevant subnets (a NAT gateway itself does not attach SGs like an EC2 instance);
- CloudWatch NAT Gateway metrics for the exact NAT gateway ID: e.g., **`ErrorPortAllocation`**, **`IdleTimeoutCount`**, **`PacketsDropCount`**, and connection/bytes/packets counters per current docs;
- VPC Flow Logs for relevant interfaces/subnets, plus CloudTrail/config history for route/NAT changes;
- Public egress IP observed by the remote API and current allowlist.

**Read-only** examples (replace placeholders with real authorized IDs and region):

~~~bash
# AWS CLI, makes no resource changes
aws ec2 describe-nat-gateways \
  --nat-gateway-ids nat-EXAMPLE \
  --region REGION

# Filters only explicit subnet associations; subnets using the main route table
# may not appear in this filter's results
aws ec2 describe-route-tables \
  --filters Name=association.subnet-id,Values=subnet-EXAMPLE \
  --region REGION
~~~

In CloudWatch, inspect available metrics in the account/region before pulling statistics:

~~~bash
# Discover published metric names for the exact gateway, read-only
aws cloudwatch list-metrics \
  --namespace AWS/NATGateway \
  --dimensions Name=NatGatewayId,Value=nat-EXAMPLE \
  --region REGION
~~~

Note that **`list-metrics` may not show metrics with no recent data points**. For older time windows, query `get-metric-data`/`get-metric-statistics` with the right range and granularity, checking for gaps. Some metrics report **Sum** of events per period rather than instantaneous connections; verify `Sum`/`Average` and period before comparing.

**Do not assert a rigid "55k quota" across every NAT type/IP/region**: AWS limits vary by destination/address/configuration and evolve over time. Check quotas for your exact NAT resource, noting public vs. private NAT, AZ/regional design, and active EIP/public IP count.

### 10.3. Azure NAT Gateway: Subnet Association and SNAT Ports

Azure NAT Gateway typically **attaches to a subnet** to provide outbound SNAT for sources in that subnet using associated public IPs/prefixes. Key questions:

- Which NAT Gateway does the effective subnet association point to? Do UDRs override traffic to a virtual appliance/firewall or private routes?
- Which NAT public IP/prefix resources are active, and which egress IP does the remote SaaS see?
- How do SNAT capacity and allocation rules behave across NAT gateway/public IP/destination/source workloads, timeouts, and active connections?
- Which Azure Monitor metrics for SNAT connections, packets/bytes, utilization/errors/idle state **actually exist on this resource**?
- Are NSG rules, UDRs, Azure Firewall/proxies, or remote allowlists blocking traffic?

**Read-only** command examples:

~~~bash
# Azure CLI; replace resource names for your subscription/region
az network nat gateway show \
  --resource-group rg-net \
  --name nat-egress

az network vnet subnet show \
  --resource-group rg-net \
  --vnet-name vnet-prod \
  --name subnet-private

# Fetch resource ID, then discover available metric definitions
NAT_ID=$(az network nat gateway show \
  --resource-group rg-net --name nat-egress --query id -o tsv)
az monitor metrics list-definitions --resource "$NAT_ID"
~~~

**Do not hard-code Azure metric names assuming AWS naming applies.** Inspect metric definitions, aggregations, and dimensions in the live subscription and build a timeline. If workloads route through Azure Firewall or an outbound proxy, traffic may **bypass NAT Gateway** even though the subnet associates with one; inspect effective routes first.

### 10.4. Google Cloud NAT: Per-VM Port Allocation and Distributed NAT

Google Cloud NAT is a distributed NAT service typically configured via Cloud Router/NAT config; Cloud Router serves as **control-plane configuration**, not necessarily a packet-forwarding appliance. Check:

- Region, Cloud Router, Cloud NAT config, subnet IP ranges, and NAT IP addresses;
- NAT allocation mode: static vs. dynamic port allocation, and **minimum/maximum ports per VM** where supported;
- Public IP pool, endpoint-independent mapping/options, and idle connection timeout/config;
- NAT logging/Cloud Monitoring metrics for allocated ports, port usage, dropped packets, error reasons, and translated connections;
- Exact source VM/GKE node(s), since NAT port resources can be constrained per VM/node;
- Routes/Cloud Firewall policies and Internet/private service paths.

**Read-only** examples:

~~~bash
# GCP CLI; use authorized real resource names/region
gcloud compute routers nats describe nat-egress \
  --router=router-prod \
  --region=REGION \
  --project=PROJECT_ID

# Inspect associated Cloud Router without altering config
gcloud compute routers describe router-prod \
  --region=REGION \
  --project=PROJECT_ID
~~~

**NAT logging may be disabled or omit successful packets/connections**; seeing no records does not prove flows bypassed Cloud NAT. Per-VM port allocation, NAT IP counts, and dynamic allocation must be evaluated **together**: total gateway quota and per-VM port blocks are distinct thresholds. Do not merge GCP per-VM allocation with AWS per-destination metrics into one generic formula.

### 10.5. Provider Comparison Matrix (Not a Quota Table)

| Dimension to check | AWS | Azure | Google Cloud |
| --- | --- | --- | --- |
| NAT resource identity | NAT gateway ID, subnet/route | NAT gateway, subnet association | Cloud NAT config + Cloud Router |
| Public egress IPs | Gateway EIP/public IP mappings | Public IPs/prefixes attached to NAT | NAT IP pool config |
| Routing checkpoint | VPC route tables + IGW for public NAT | Subnet association, effective routes/UDRs | VPC routes + NAT coverage |
| Connection/port capacity | Per gateway/IP/destination/protocol and quotas | SNAT port/public IP/gateway allocation | Port allocation per VM, NAT IPs |
| Observability | CloudWatch NAT metrics, VPC Flow Logs | Azure Monitor metrics, flow logs/NSG | Cloud Monitoring NAT metrics, Cloud NAT logs |
| Co-located policies | SGs/NACLs, AWS Network Firewall, proxy | NSGs, Azure Firewall/NVA, UDRs | VPC firewall rules, policies/service controls |
| Common trap | SG attached to VM is not a NAT SG | Subnet NAT association doesn't prove effective route | Cloud Router is not a packet-forwarding appliance |

All cells are **investigation pointers**, not fixed feature guarantees or limits across every SKU or release date. To state a root cause, record the **resource instance, effective config, metric definition, and flow evidence**.

## 11. Decision Flowchart: Missing Route or Exhausted Connection State?

~~~mermaid
flowchart TD
    A["App outbound timeout/refused"] --> B["Exact source, destination IP:port, protocol, time?"]
    B --> C{"DNS valid? proxy path clear?"}
    C -->|No| D["Resolver, A/AAAA, VPN/proxy, client context"]
    C -->|Yes| E{"Host and cloud effective routes have egress?"}
    E -->|No| F["Subnet route, NAT association, gateway state, firewall next hop"]
    E -->|Yes| G{"Policy/logs show DENY at source or egress?"}
    G -->|Yes| H["CNI/SG/NACL/NSG/firewall/mesh policy"]
    G -->|Unclear| I["Where do SYN/flow attempts reach?"]
    I --> J{"App local EADDRNOTAVAIL/FD errors?"}
    J -->|Yes| K["Local ephemeral ports/FD/pool"]
    J -->|No| L{"Node conntrack insert_failed/drop?"}
    L -->|Yes| M["Node/CNI conntrack limits and churn"]
    L -->|No| N{"Cloud NAT port allocation failures rising?"}
    N -->|Yes| O["SNAT pool/mapping per destination/source/IP"]
    N -->|No| P["Remote ACL, TLS/proxy/backend, capture gaps, idle timeout"]
    D --> Q["Hypothesis and falsifying test"]
    F --> Q
    H --> Q
    K --> Q
    M --> Q
    O --> Q
    P --> Q
    Q --> R["Narrowest change with approval, rollback, post-check"]
~~~

Decision nodes are directional; if a metric is unavailable due to permissions or disabled logging, record **UNKNOWN**, never assume "No." With managed cloud NAT, internal provider state cannot be observed via `tcpdump` on the VM; combine service metrics with remote-side logs.

## 12. Packet Captures and Flow Logs: Both Sides and Exact Tuples

### 12.1. Usable Observation Points

~~~mermaid
flowchart LR
    A["P1 app/Pod socket"] --> B["P2 node/VM egress"]
    B --> C["P3 cloud subnet/ENI flow logs"]
    C --> N["Managed NAT gateway<br/>metrics and logs"]
    N --> E["P4 external API<br/>ingress logs/capture"]
    E --> N --> C --> B --> A
~~~

Managed NAT gateways typically **do not expose a shell or NIC for running `tcpdump` inside**. You observe **pre-NAT** at the Pod/node/VM, **flow logs/metrics** in the cloud, and **post-NAT** at the target server/egress firewall when authorized. A packet capture on the VM **does not prove** cloud NAT allocated a translated port and forwarded the packet.

### 12.2. Bounded Source Capture

~~~bash
# Only on authorized machines and the right interface
# Do not assume eth0 if source uses VPN or Pod CNI
sudo tcpdump -ni eth0 -tttt -s 128 -c 150 \
  'host 203.0.113.40 and (tcp port 443 or icmp)'

# DNS and ICMP PMTUD if relevant
sudo tcpdump -ni eth0 -tttt -s 128 -c 150 \
  '(port 53) or (icmp or icmp6)'
~~~

Use `-c`, `-s`, and narrow filters to bound impact; remember filtering TCP/443 misses QUIC UDP/443, port 53 misses DoH/DoT, and private source IPs on a post-SNAT NIC may not match. Outer tunnels can also hide inner ports. Record interface/netns, start/stop times, clock accuracy, capture drops, and NIC offload limits.

### 12.3. Interpreting SYN/SYN-ACK at the Exact Hop

~~~text
Client before NAT:
10:00:00.000 10.40.2.21:51324 -> 203.0.113.40:443 SYN
10:00:01.000 10.40.2.21:51324 -> 203.0.113.40:443 SYN retry
10:00:03.000 10.40.2.21:51324 -> 203.0.113.40:443 SYN retry

Remote after NAT:
No matching translated SYN seen in same time window

Provider metrics:
NAT port allocation failures increased simultaneously
~~~

This combination **supports** NAT allocation trouble, yet still requires checking remote capture coverage, actual gateway/NAT IP, routes, and metric definitions. Missing remote SYN **alone** could stem from policy, wrong path, or filter mismatch.

If the remote sees SYN and sends SYN-ACK yet the client never receives it, check **reverse NAT/return routes/asymmetric paths/stateless ACLs**; port exhaustion does not adequately explain that.

### 12.4. Source Ports Often Change Multiple Times

~~~text
P1 original:
  10.40.2.21:51324 -> 203.0.113.40:443 TCP

P2 after Kubernetes node SNAT:
  10.40.0.15:60112 -> 203.0.113.40:443 TCP

P4 after managed NAT at remote server:
  198.51.100.12:42107 -> 203.0.113.40:443 TCP
~~~

Correlation requires NAT mapping telemetry, TCP timestamps/signatures, and request IDs. **Do not assume every managed NAT provider exposes per-flow mapping queries.** When many workloads share one public IP, the public source IP alone cannot identify the source Pod.

### 12.5. Flow Log `ACCEPT` Is Not End-to-End Success

An `ACCEPT` flow log at an ENI/subnet only means policy at that collection point permitted the flow; it does not prove the gateway had SNAT ports or that SaaS received the request. Rising NAT allocation metrics in the same hour must be verified against the **exact NAT resource, time, and destination load**. An HTTP 429 returned from the remote origin for one request shows that request crossed NAT to L7, while concurrent requests may still suffer NAT allocation failures.

## 13. Three Metric Sources That Must Be Correlated

### 13.1. Application/Client

Track DNS lookups/actual IPs, connect attempts/s, concurrent TCP connections, socket open/close rates, `EADDRNOTAVAIL`/`EMFILE`/`ETIMEDOUT`/`ECONNRESET` errors, pool idle/active counts, HTTP/2 streams, retries, HTTP 429/503/504, p95/p99 latency, node/pod/replica, and proxy context.

You cannot infer per-destination NAT exhaustion from system-wide HTTP error totals; group by **destination IP:port, source node/VM, NAT gateway, region, and time**.

### 13.2. Node/VM and CNI

Measure conntrack `count`/`max`, `insert_failed`/drops, eBPF conntrack map occupancy if applicable, socket `SYN-SENT`/`TIME-WAIT`, ephemeral ranges, SNAT/masquerade rules, CNI drop verdicts, NIC errors, throughput/PPS, and Pod churn. If nodes exhaust conntrack while managed NAT allocation metrics stay normal, flows may be dropping **before the gateway**.

### 13.3. Managed Cloud NAT

Attach to every metric:

~~~text
NAT resource ID, region/zone:
Gateway public IP pool and subnet associations:
Metric name AND provider definition:
Dimensions and statistic: Sum/Average/Max:
Period/granularity and timezone:
Missing samples versus confirmed zero:
Port allocation mode, limits and quotas in effect:
Change history and competing flow volume:
~~~

Event-count metrics like **error counts** must use `Sum` over an appropriate window—never treat `Average` as an instantaneous utilization rate. Aggregate metrics can mask a single hot destination, so pair them with per-destination source flow logs or telemetry.

### 13.4. Remote API

If authorized: observed remote egress IP, firewall/allowlist, TCP SYN/connection acceptance, SaaS rate limits, HTTP 429/503/`Retry-After`, TLS/SNI/ALPN, request IDs, and server logs. A retry storm can **simultaneously** exhaust NAT mappings and trip remote rate quotas.

## 14. Limits Beyond Source Port Count

### 14.1. Throughput and PPS

NAT gateways and network tiers enforce throughput, packets-per-second (PPS), scaling, or packet-drop limits. High-rate small packets can hit PPS at low BPS, while bulk backups can hit BPS with few TCP connections. Match metrics against exact product/SKU limits; 1-minute averages can conceal sub-second microbursts.

**Adding public IPs does not always scale PPS/BPS linearly.** If the bottleneck is VM NIC, proxy CPU, node softirq, or remote rate limits, adding NAT IPs targets the wrong layer.

### 14.2. New Connections/s vs. Concurrent Connections

A batch job opening/closing TCP/TLS per HTTP request generates thousands of allocations/sec with few active sockets. Long-lived sockets hold high occupancy with low churn. Measure attempts/s, active mappings, allocation failures, idle timeouts, and remote accept rates—not just requests-per-second.

### 14.3. Resource Allocation Can Apply Along Multiple Axes

- **Per destination tuple:** a single hot SaaS `IP:443`.
- **Per source VM/node/Pod:** provider allocates translated port blocks.
- **Per gateway/public egress IP:** multiple workloads share one pool.
- **Per region/zone/resource SKU:** distinct quotas and capacities.
- **Per node/VM conntrack:** local state table ahead of the gateway.
- **Per upstream proxy pool:** proxy hits connection/concurrency limits.

Verify **exactly which cap was reached**. Scaling out replicas can open even more connections and worsen SNAT pressure.

### 14.4. Middlebox Idle-Timeout Chain

~~~text
Client -> node conntrack -> cloud NAT -> egress firewall
       -> remote LB -> remote proxy -> API
~~~

Whichever hop has the shortest idle timeout can drop state before the app pool's idle lifetime expires. If failures occur only after a consistent idle gap and **new connections succeed**, inspect FIN/RST sources, timeout configs, TCP/app keepalives, and retries. Never assume cloud NAT has the shortest timeout.

### 14.5. Egress IP Allowlists, Remote Rate Limits, and DNS

SaaS providers may allowlist public NAT IPs. HA failover or adding a public IP can introduce an **unallowlisted source**, causing TCP resets, TLS failures, or HTTP 403s depending on remote security. HTTP 429 is typically an API quota/rate limit, not proof of translated port exhaustion. An API returning multiple A/AAAA records can spread workloads across **multiple egress routes**; verify actual IPs and transport.

### 14.6. IPv6, NAT64, and PMTUD

Dual-stack apps preferring AAAA may route over IPv6 directly bypassing IPv4 NAT; NAT64 serving IPv6-to-IPv4 carries its own quotas. When TCP handshakes succeed yet large payloads stall, check MTU/PMTUD, tunnel overhead, ICMP Packet Too Big, and TLS record sizes; never blame SNAT ports for every upload stall.

## 15. Layer-by-Layer Connection Error Differentiation Table

| Error / symptom | Possible causes | Evidence needed |
| --- | --- | --- |
| DNS `EAI_AGAIN`/NXDOMAIN | Resolver, split DNS, cache | Server/rcode query, actual A/AAAA |
| `Network is unreachable` | Local route/interface/policy | `ip route get`, effective subnet route |
| `EADDRNOTAVAIL` | Local ephemeral source IP/port/bind | Socket ports, syscall errno, OS limits |
| `EMFILE`/`ENFILE` | File descriptor exhaustion | Process/system FD counters |
| Many `SYN-SENT`, no SYN-ACK | Firewall, NAT, asymmetric return, remote | Client capture, gateway metrics, server ingress |
| Rising NAT allocation metric | Managed SNAT mapping resource | Resource ID, metric semantics, flow/time |
| Node conntrack `insert_failed` | Node resource pressure | Kernel/CNI counters, logs |
| TCP RST/refused | Listener, middlebox, remote policy | Directional capture, remote logs |
| Idle socket reset | NAT/LB/proxy/server idle timeout | Close source, idle duration, TCP state |
| TLS cert error | CA, SNI, system clock, interception | TLS verify/chain, proxy context |
| HTTP 429 | SaaS/account quota | Response headers, provider rate limits |
| HTTP 403 | Auth, WAF, public egress IP allowlist | Remote security/app logs |
| HTTP 502/503/504 | Proxy/backend/upstream resource | Per-hop logs/TTFB/request ID |
| UDP/443 fails, HTTP/2 TCP OK | QUIC/UDP policy, NAT/MTU | Actual UDP flow and fallback |
| Only one zone fails | Route, NAT resource/availability, policy | Per-zone IDs/effective routes/metrics |
| Only one node fails | CNI/node conntrack, per-source ports | Node-local and gateway data |

One error string can arise from multiple layers, especially `connect timeout` and `connection reset`. **Never infer root cause solely from the word "network" in an exception.**

## 16. Boundary-Based Diagnostic Workflow with Stopping Conditions

### Step 1 — Lock Down Source and Destination

Record VM/Pod instance, subnet/zone, actual destination `IP:port/protocol`, source node/namespace, request ID, and time. For multi-IP DNS/CDNs, group by destination IP rather than FQDN alone. If a proxy is used, the actual remote peer may be the proxy.

### Step 2 — Inspect Effective Routes and Policies

Check host routes + cloud subnet routes/NAT associations, gateway state/public egress IPs, and SG/NSG/NACL/CNI/firewall policies. If a route is blackholed or an explicit DENY is logged, stop at that boundary—do not rush to test NAT port pressure.

### Step 3 — Check Local Resources Before Cloud NAT

Inspect app syscall errno, process FDs, local ephemeral range, and socket states; on Kubernetes, check node conntrack/eBPF map occupancy and node masquerade. If local failures happen **before SYN is emitted**, cloud NAT is not the first point of failure.

### Step 4 — Check Exact NAT Metrics and Quotas

Select the actual source NAT resource ID/zone. Pull allocation failures, active/new connections, idle timeouts, packet drops, and PPS/BPS; compare against concurrent sockets per source/destination and the provider's port-allocation model. **Missing metrics or permissions mean `UNKNOWN`, never default to 0.**

### Step 5 — Prove the Drop Boundary with Source + Cloud + Remote

- Client sends SYN, remote sees no translated SYN: check routes, policies, NAT allocation, capture coverage.
- Remote sees SYN-ACK leave, client misses it: check reverse translation, return routes, stateless ACLs.
- TCP established, TLS fails: check cert/SNI/proxy/mTLS.
- HTTP 429/503: pivot to remote/provider API throttling or upstream health.
- Fails only after idle: measure connection idle lifetime, FIN/RST, and reconnect behavior.

Do not launch broad traces before framing falsifiable hypotheses.

### Step 6 — Form Two Falsifiable Hypotheses

~~~text
H1: NAT gateway lacks ports for 203.0.113.40:443/TCP.
Expected: allocation failures at same timestamp/gateway,
          new TCP fails under concurrency, existing flows can survive,
          node conntrack/local sockets not full.
Falsify: reliable provider metric shows no failures,
         app errors occur locally without SYN,
         or remote returns explicit HTTP 429 for failing requests.

H2: Remote SaaS allowlist denies a new public egress IP.
Expected: gateway port metrics healthy, deny events tied to new public IP,
          source zones/gateways using other allowlisted IPs succeed.
Falsify: remote accepts this IP for same target/protocol,
         or strong gateway allocation failure evidence appears instead.
~~~

**Falsification requires telemetry with adequate coverage.** Missing logs or metrics cannot refute H1/H2.

### Step 7 — Change One Variable Group and Re-Measure

Choose the narrowest change with owner/approval, canary/rollback, cost/egress-IP-allowlist review, and test plan. Re-measure using the exact same source/gateway/dest/protocol/load: allocation failures, TCP success, HTTP success, errors, latency, node counters, and remote responses. A single passing `curl` 200 does not prove intermittent failures are gone.

## 17. Mitigations After Confirming the Limit Type

### 17.1. Managed NAT Port Allocation Pressure

1. **Reduce fan-out and churn:** bounded pools, HTTP/2/gRPC reuse where suitable, backoff/jitter, and retry budgets; avoid unbounded idle pools.
2. **Distribute load legitimately:** across multiple gateways/egress IPs or destinations if provider/API contracts and HA design allow.
3. **Scale resources per model:** add IPs, adjust port-allocation settings/quotas, or partition subnets/zones only when metrics verify the need and approval is granted.
4. **Preserve security controls:** egress allowlists, TLS/Host, cloud cost, route precedence, audit, and rollback.
5. **Canary and post-check:** verify new-connection success, source public IPs, and falling port failures at equivalent load.

Never assume adding one IP doubles capacity if the product allocates ports per source/destination differently.

### 17.2. Node Conntrack or eBPF Map Exhaustion

Inspect node memory, table `count`/`max`, CNI identity, churn, connection timeouts, and per-node load. Throttle retry storms/balance load first; raise limits only with sizing and approval. Never run `conntrack -F` or flush iptables in production, as it severs live flows.

### 17.3. Client Ephemeral Port / File Descriptor Exhaustion

Tune process connection pooling, close lifecycles, concurrency, bind behavior, and FD management. Adjust ephemeral ranges/limits only after confirming syscall errors, metrics, and a capacity plan; raising limits can mask connection leaks.

### 17.4. Idle-Timeout Mismatch

Measure idle durations, NAT/LB/proxy/app timeouts, and FIN/RST events; tune pool max idle lifetime, sensible keepalive/heartbeats, or reconnect-on-stale. Never enable ultra-frequent pings that pin millions of mappings unnecessarily.

### 17.5. Route / Policy / Remote IP Allowlist Misconfiguration

Fix the exact next hop/rule/allowlist under approval; never open all-egress or disable firewalls. When egress IPs change, coordinate SaaS allowlists and verify recovery across all affected zones/nodes.

### 17.6. Remote HTTP 429/503

Honor API quotas/`Retry-After` headers when present, reduce rate, apply backoff/jitter, and coordinate with the backend owner. **Increasing NAT capacity will not fix remote 429s** and can drive even more load into the backend.

## 18. Ten Real-World Investigation Cases: Identify the Exact Limit Before Fixing

### Case A — Private Subnet Route Pointed to Wrong Next Hop After Deploy

**Symptom:** VMs in subnet `private-a` cannot reach Internet HTTPS; VMs in other subnets of the same VPC work normally.

**Data:** VM `ip route get` shows a valid default virtual gateway; cloud effective subnet route changed from NAT gateway `nat-a` to an unavailable virtual appliance. NAT `nat-a` metrics show zero increase in connection attempts during the window; client sends SYN, remote sees nothing.

**Inference:** The first broken hop is the **cloud route/next hop**, not SNAT port exhaustion. Gather route-change audit logs, resource state, and source subnet associations, comparing pre-/post-deploy timestamps. For emergency restoration, update the route under approval with a rollback plan. **Do not add NAT IPs** when traffic never enters NAT.

### Case B — Stateless Network ACL Blocks Return Ephemeral Ports

**Symptom:** A VM sends SYN to TCP/443 yet never completes the TCP handshake, even though an outbound/443 rule allows it.

**Data:** Source capture sees SYN; server ingress sees translated SYN and returns SYN-ACK. The cloud NACL on the response-receiving subnet lacks a rule permitting ephemeral destination ports on the return leg under **stateless** semantics; the stateful security group already allows the connection.

**Inference:** **Return-path ACL** is a strong hypothesis rather than NAT allocation failure (since the remote received the translated SYN). Verify rule order, source/dest ranges, port mappings, inbound/outbound directions on that subnet, and provider logs. Open only the exact ephemeral range/flow with policy approval—never open all ingress.

### Case C — AWS Public NAT Gateway Exhausts Ports Calling One SaaS IP

**Symptom:** 600 worker Pods in the same zone call `203.0.113.40:443/TCP`; new connection failures spike at high concurrency while existing connections continue transferring data.

**Data:** Private subnet routes through the right NAT Gateway, destination IP stays fixed during testing, and node conntrack is not full. CloudWatch metric `ErrorPortAllocation` spikes in the exact interval/gateway; remote ingress sees no new SYNs matching failed attempts. Calls to other APIs with different destination IPs succeed.

**Inference:** Strong evidence for **SNAT port allocation pressure on the gateway/destination path**, though metric definitions and sample frequency must still be checked. Measure actual connections/worker, retry rate, active NAT IPs, and current quotas. Prioritize reducing connection churn/pooling/concurrency first, then consider additional NAT capacity/EIPs or routing distribution under approval. Never quote a single fixed quota number for every gateway SKU.

### Case D — Google Cloud NAT Single VM/Node Exhausts Allocated Ports

**Symptom:** In a GKE or VM fleet, only one node experiences outbound TCP timeouts when a batch job spikes; other nodes sharing the same Cloud NAT remain healthy.

**Data:** Cloud NAT uses a port-allocation mode with min/max per VM; one node runs many Pods/flows to the SaaS, and allocation/usage metrics or NAT logs show pressure/drops on that VM. Node conntrack is not full, and sibling nodes have headroom.

**Inference:** Likely a **per-VM NAT port allocation limit** rather than overall gateway failure. Read Cloud NAT config, currently allocated ports, NAT IP pool, per-VM metrics, and actual source NAT mappings. Reduce hot-node fan-out or tune allocation/scaling per provider guidance and approval. Never treat Cloud Router as a dataplane router to run `tcpdump` on.

### Case E — Azure Subnet Associates with NAT Gateway, Outbound Routes to Firewall

**Symptom:** An operator adds a public IP to Azure NAT Gateway suspecting SNAT exhaustion, yet the app still times out; the remote API sees an Azure Firewall/NVA egress IP.

**Data:** The subnet has a NAT Gateway association, yet effective routes/UDRs steer destination traffic through a firewall/virtual appliance; the firewall has a per-rule deny or proxy pool bottleneck. NAT Gateway metrics do not reflect the failing flow.

**Inference:** **NAT association does not replace verifying the actual path.** Inspect UDRs/effective routes, NSGs, firewall connections/translations, remote observed egress IP, and traffic sources. Fix the firewall path or policy rather than adding unused NAT IPs.

### Case F — Kubernetes Node Conntrack Fills Before Managed NAT

**Symptom:** A group of Pods on a K8s node repeatedly reports TCP timeouts during aggressive job retries, yet provider NAT allocation metrics remain flat.

**Data:** CNI/host logs report conntrack insertion failures, `nf_conntrack_count` hugs `nf_conntrack_max`, outbound SYNs leave Pods yet never reach the node egress boundary after policy/NAT; Pods on other nodes succeed.

**Inference:** The bottleneck is **node/CNI conntrack**, not managed NAT. Inspect Pod churn, connections/s, CNI map limits, and memory; prioritize curbing retries, connection reuse, load spreading, and capacity planning. Never flush conntrack on a live production node, as it can sever active flows.

### Case G — Single Application Process Exhausts Ephemeral Ports or FDs

**Symptom:** A process on a host rapidly creates TCP connections to the same proxy; app logs show `EADDRNOTAVAIL` and occasionally `EMFILE`. Gateway metrics are normal.

**Data:** `ss` reveals numerous sockets/`TIME_WAIT`, local ephemeral port range or process FD usage hits its ceiling, and connection failures happen **before any SYN** appears in captures. Other processes on the same VM keep working.

**Inference:** Separate **local ephemeral source ports** from **FD caps** via the exact errno and limits; both can occur together. Fix connection lifecycle/reuse and pooling, measuring before tuning OS limits. Adding NAT IPs does not create local file descriptors.

### Case H — gRPC Stream or Pooled HTTP Resets After Idle Period

**Symptom:** The first request after a service sits idle for a long period hits a timeout/reset, while the immediate follow-up opening a new TCP socket succeeds; continuous traffic never fails.

**Data:** The app pool retains sockets for long durations while nodes/NAT/proxies enforce differing idle timeouts; NAT idle-timeout metrics or proxy FIN/RST logs rise during matching intervals. Client `ESTABLISHED` state before retry does not guarantee middleboxes still hold the mapping.

**Inference:** Prioritize **stale pooled connections / idle-timeout mismatch**; do not call it port exhaustion absent allocation errors. Tune pool max idle lifetime, reconnect/backoff, and sensible keepalives—avoid constant rapid pings that hold millions of unnecessary NAT mappings.

### Case I — Egress Public IP Changes After Failover, SaaS Allowlist Unupdated

**Symptom:** Workloads in only one zone calling an enterprise API receive HTTP 403 or connection rejects after an HA event. Public NAT gateway is healthy with normal allocations.

**Data:** Remote API logs see a new public source IP `198.51.100.13`, whereas the allowlist contains only `198.51.100.12`; requests from the old IP succeed. The failover timeline matches the start of errors.

**Inference:** The failure lies in the **remote source-IP allowlist**, not NAT gateway port exhaustion. Coordinate with SaaS/network security to update the allowlist, keep TLS/auth policies intact, and re-test across all zones/egress IPs; never disable firewalls or pin all traffic to a single zone without evaluating HA.

### Case J — IPv6/QUIC Does Not Use the IPv4 NAT Path Like HTTP/2

**Symptom:** Browsers intermittently hang before falling back, whereas `curl --http2` over TCP/443 always succeeds. IPv4 NAT Gateway metrics are stable.

**Data:** Browsers connect over UDP/443 to AAAA/IPv6 or via QUIC; IPv6 default routes/policies or UDP egress firewalls block that path, while fallback HTTP/2 TCP/IPv4 traverses IPv4 NAT and succeeds.

**Inference:** A **healthy IPv4 NAT Gateway** does not mean QUIC/IPv6 is healthy. Test the actual protocol, DNS A/AAAA, UDP/443, ICMPv6 PMTUD, IPv6 routes, and QUIC fallback. Fix policies/paths for that traffic class instead of resetting IPv4 NAT.

### 18.1. What These Cases Have in Common

Every case begins by recording **source, destination, timestamp, transport, expected route, and actual route**. Conclusions stem from the **first boundary showing failure evidence**, not from resource names printed on a cloud diagram. Infrastructure can have a NAT gateway, firewall, and mesh proxy simultaneously while a request traverses only a subset of them.

## 19. Ten Practice Exercises with Worked Solutions

### Exercise 1 — Using Math to Check Single-Destination Port Exhaustion Risk

Suppose a test design has a **hypothetical** quota `Q = 30,000` concurrent translated connections per public egress identity to one destination tuple. There are `240` workers, each holding `150` simultaneous TCP connections to `203.0.113.40:443/TCP`. Set a maximum headroom target of 75% of quota.

**Question:** How many connections are needed, and by how much does it exceed the quota and headroom target?

**Solution:**

\[
C=240\times150=36\,000
\]

\[
C_{\mathrm{target}}=0.75\times30\,000=22\,500
\]

Thus 36,000 **exceeds the hypothetical quota by 6,000** and exceeds the headroom target by 13,500. For a real diagnosis, verify actual mapping distribution, NAT IP pools, and provider quotas; this result is a **modeling exercise**, not an AWS/Azure/GCP quota. Do not propose merely adding IPs before knowing allocation rules.

### Exercise 2 — Why Not Use 65,535 as the Total NAT Connection Cap?

A gateway serves 10,000 connections to destination A:443 and 10,000 connections to destination B:443 from one public IP. Someone says "the max total is ~65,000 so 45,000 remain."

**Answer:** Flawed methodology. Port allocation can depend on **destination tuple, protocol, source VM, quotas, and port reuse rules**. The same translated port can often be reused across different destinations if the product allows, or the provider assigns per-source blocks. You cannot calculate remaining capacity simply by subtracting `65,535 - 20,000`. Inspect provider quotas, port-usage metrics, and actual topology.

### Exercise 3 — Identifying Original/Translated Tuples Across Double SNAT

~~~text
Pod:     10.244.3.17:50122 -> 203.0.113.40:443
Node:    10.40.0.15:61224 -> 203.0.113.40:443
Remote:  198.51.100.12:43014 -> 203.0.113.40:443
~~~

**Question:** Which source correlates with the cloud gateway resource? Will filtering remote ingress for `10.244.3.17` find the request?

**Answer:** Cloud NAT likely sees **node source `10.40.0.15:61224`** after node SNAT, not the Pod source. Remote ingress sees **public IP `198.51.100.12:43014`**. Filtering remote ingress by private Pod IP will return empty results. Correlate per-stage mappings, timestamps/TCP signatures, and request IDs; do not treat these as three separate flows when NAT mappings tie them to the same connection.

### Exercise 4 — Local Ephemeral Shortage vs. Managed NAT Shortage

~~~text
App connect(): EADDRNOTAVAIL
Source capture: no SYN for failed attempts
NAT allocation metric: zero for same interval with valid coverage
ss: many sockets to the same remote tuple
~~~

**Answer:** Prioritize **local ephemeral bind/source ports** (or app bind policy), as the failure happens before packet transmission. Check OS ephemeral range, socket states, process FDs, local IP bind, and app pooling/retries. Do not add NAT IPs first. **A zero metric is meaningful only when coverage, resource ID, and time match.**

### Exercise 5 — Node Conntrack Full While NAT Metrics Stay Normal

~~~text
Node: nf_conntrack_count ~ nf_conntrack_max
Kernel/CNI: insert_failed or table full warnings
Provider NAT errors: no increase
Other nodes: connections work
~~~

**Answer:** Node/CNI state pressure is the strong hypothesis; capture at Pod→node egress and inspect CNI counters and flow-specific errors. Cloud NAT may never receive the new flows. Investigate churn/retries, memory/limits, and workload placement. Never run `conntrack -F` in production.

### Exercise 6 — Does Flow Log `ACCEPT` Prove Connection Success?

~~~text
VM ENI flow logs: ACCEPT for 10.40.2.21 -> 203.0.113.40:443
Client: connect timeout
Remote server: no SYN seen
Provider NAT: port allocation error increased
~~~

**Answer:** `ACCEPT` only shows the flow was not denied at **that specific logging point**; it does not confirm NAT mapping or delivery. Concurrent port allocation errors support a NAT issue, yet you must still verify routes, remote capture coverage, and exact NAT resource. Never use ACCEPT to claim the backend is intentionally dropping packets.

### Exercise 7 — Stateless Return ACL

Remote server received the translated SYN and sent SYN-ACK. Client received no SYN-ACK; an inbound subnet ACL blocks destination ephemeral ports.

**Answer:** NAT successfully created a translation at least for the new SYN, making **return-path stateless ACL** a stronger hypothesis than port allocation exhaustion. Inspect ACL rule order/ranges, routing/asymmetry, and actual pre-/post-NAT ephemeral ports. Open only the authorized ports/ranges with approval rather than opening all ingress.

### Exercise 8 — How Idle Timeout Differs from Allocation Failure

~~~text
Request after 12 min idle: first operation reset
Immediate reconnect: HTTP 200
NAT allocation errors: none
Idle timeout events: correlate with period
~~~

**Answer:** Prioritize **stale socket mapping / idle timeout** at NAT/LB/proxy/server; check FIN/RST origin and idle-time budgets. Tune pool idle lifetime, reconnects, and sensible keepalives rather than adding public IPs first.

### Exercise 9 — One Zone Changes Egress IP After Failover

Zone A uses `198.51.100.12`, which is in the remote SaaS allowlist. Zone B fails over to `198.51.100.13`, not yet allowlisted; remote returns 403.

**Answer:** NAT may be healthy; the failure is **remote policy on the public source IP**. Verify the observed remote source IP, IAM/API auth, remote allowlist, and change timeline; coordinate updating the list. Do not blame 403 on NAT quotas or DNS by default.

### Exercise 10 — Building a Non-Disruptive Production Verification Plan

Ticket: "During peak hours, 15% of HTTPS calls to a SaaS fail. We have AWS NAT Gateway, Kubernetes, an Envoy egress gateway, and a proxy using connection pooling. No permission to change routes/firewalls."

**Solution — Twelve Steps:**

1. Identify source Pod/UID/node/namespace and exact client behavior.
2. Record FQDN, A/AAAA, actual `IP:443/TCP`, and Proxy/Host/SNI.
3. Collect request IDs and errors split by DNS/connect/TLS/HTTP.
4. Inspect app pool size, active/idle connections, retries, and new attempts/s.
5. Check Pod→node SNAT policy and actual source node IP.
6. Read node conntrack `count`/`max` and insertion/drop telemetry per permissions.
7. Inspect Envoy egress proxy downstream/upstream pools, queues, and statuses.
8. Inspect cloud effective subnet routes to verify whether traffic actually uses NAT or proxy.
9. Pull exact NAT gateway ID and CloudWatch port/allocation/drop/idle metrics.
10. Correlate remote SaaS logs/public egress IP and HTTP 429/503 if available.
11. Formulate H1/H2 with falsifying measurements, noting gaps/permissions.
12. Propose low-impact remediation: canary retry/pool limits or capacity change with owner/approval/rollback; re-measure under matching load/endpoint.

**Failing answer:** saying "open the entire SG, restart NAT, and raise timeouts until errors stop." A reset can erase evidence without solving the allocation/resource bottleneck.

## 20. Dashboards and Alerts Before Users Hit Failures

A good egress dashboard places side by side **application errors/connection attempts**, **VM/Pod/node conntrack and local ports**, **managed NAT gateway allocations/throughput**, and **remote API responses/allowlists**.

~~~mermaid
flowchart LR
    A["Application<br/>errors, retries, pools"] --> B["Node/VM<br/>sockets, conntrack, CNI"]
    B --> C["Cloud NAT<br/>port allocations, active, PPS/BPS"]
    C --> D["External API<br/>403/429/503, allowlist"]
~~~

### 20.1. Essential Metrics and Dimensions

| Layer | Group by | Representative metrics |
| --- | --- | --- |
| App | Workload/version, source zone, actual destination IP:port, protocol | New connect errors, pool occupancy, retries, HTTP statuses, latency |
| Node/VM | Node/zone, source identity, CNI path | Conntrack count/max/`insert_failed`, socket FDs/ports, drops |
| Managed NAT | Provider/resource ID, region/zone, public egress IP | Port allocation failures, active flows, idle timeouts, PPS/BPS, packet drops |
| Proxy/firewall | Proxy ID, upstream, rule/source identity | Upstream connect errors, policy rejects, queues, 502/503 |
| Remote API | SaaS account/endpoint, observed public source IP | TCP acceptance, allowlist denies, HTTP 429/403/5xx |

Never attach Authorization tokens or request URLs holding sensitive data to metric labels. When a SaaS CDN rotates IPs, retain both FQDN **and actual remote IP**, balancing cardinality, retention, and cost.

### 20.2. Alerts Tying Symptoms to Resources

- Connect timeout rate rising by source-zone-destination alongside NAT allocation failures.
- Node conntrack insert failures or utilization hitting guardrails; NAT gateway metrics may stay normal.
- Rising new connections/s and retry fan-out, high proxy pending upstream requests.
- PPS/BPS or drops near product limits, interpreted with exact metric definition/aggregation.
- Egress public IP/route/NAT association changed recently while remote SaaS allowlist lags behind.
- Errors isolated to IPv6/QUIC or one node/zone while IPv4 TCP stays healthy.

**Distinguish zero from missing data:** `0` = sample confirmed zero; `N/A` = no sample; `DENIED` = lacking permissions; `STALE` = outdated sample. Rising allocation errors are an **early warning**, not automatic proof of user impact; rising app timeouts with zero gateway errors still require checking alternate paths and coverage.

## 21. Capacity Planning: Count What Is Actually Consumed

### 21.1. Concurrent Connections per Destination

With `N` replicas, each holding an average of `c` simultaneous connections to **one specific destination**, estimate:

\[
C_{\mathrm{expected}}=N\times c
\]

Workloads hitting multiple destinations must track a vector:

\[
\boldsymbol{C} = \{C(d_1,p_1,\mathrm{TCP}),\,C(d_2,p_2,\mathrm{TCP}),\,\ldots\}
\]

The sum \(\sum C\) can hide **one hot destination**. Track **new connection attempts/s, active mappings, idle mappings, gRPC streams, and HTTP requests** simultaneously so requests/s is never mistaken for connections.

### 21.2. Headroom and Burst Factor

Once provider/resource/config effective capacity `Q` is verified and utilization target `h` is selected, the target condition is:

\[
C_{\mathrm{peak}} < h Q
\]

`h = 0.75` is an **illustrative operational assumption**, not a provider SLO/quota. Include traffic from **all workloads sharing the gateway**, retry storms, HPA scale-outs, batch schedules, v1/v2 rollout overlap, and mapping retention. Zone failovers can shift sources onto a single gateway, so verify **N-1/zone-failure capacity**.

### 21.3. Do Not Overlook Throughput, PPS, and New-Connection Rates

Gateways also face bandwidth, PPS, connection-creation/allocated-port rules, and remote API limits. High-rate small-packet jobs can hit PPS before BPS; high-throughput backups with few connections can hit BPS. Port-capacity formulas do not capture every bottleneck. Watch short bursts, as 1-minute averages mask several seconds of saturation.

### 21.4. Safely Distributing NAT IPs/Gateways

Options may include:

- Adding NAT/public IP resources **where supported by the provider and proven to improve allocation efficiency**;
- Partitioning workloads/subnets/zones across HA egress resources to avoid single hotspots;
- Using private endpoints for private-service traffic where architecture fits;
- Reducing app fan-out/retries, tuning connection pools and HTTP/2 reuse;
- Verifying SaaS IP allowlists, regions, route precedence, cloud charges, and TLS policies before changing public egress IPs.

**Adding an IP does not automatically double usable ports.** Quotas can apply per VM, destination, port block, or total gateway; verify metrics after canarying.

### 21.5. Bounded and Authorized Load Testing

Never launch tens of thousands of TCP connections against external third-party SaaS without permission and contract alignment. Use a **team-owned test endpoint**, bound concurrency/rate/duration with clear stop conditions, and run in staging/isolation when feasible. Measure app connect timeouts, gateway allocation errors, node conntrack, PPS/BPS, remote acceptance, HTTP latency, and mapping recovery time post-test.

## 22. Safe Changes, Canaries, and Rollback

### 22.1. Pre-Change Prerequisites

Confirm:

1. **Root cause hypothesis** and verified vs. missing evidence;
2. **Component owner**: app pool, node/CNI, NAT resource, firewall, proxy, route, or SaaS;
3. **Impact scope**: how many workloads, zones, and public source IPs share the gateway;
4. **Approval and security impact**: IP allowlists, Internet egress, private routes, mTLS;
5. **Cost and operations**: public IPs, NAT data processing, logging, egress pricing;
6. **Canary/rollback**: test subnet/replica, stop criteria, impact on live connections;
7. **Before/after proof**: exact same destination/protocol/source/load with sample counts and timestamps.

### 22.2. Do Not Change Multiple Variable Groups Simultaneously

Changing NAT IP, default route, node conntrack limits, and app retry policies at once might make timeouts vanish, yet **proves no root cause** and complicates rollback. During emergencies when multiple changes are unavoidable, capture a minimal baseline and document why isolation was impossible. In routine troubleshooting, change the smallest group possible, canary, and measure side effects.

### 22.3. Actions Not to Use as First Diagnostic Tests

~~~text
Do not run without an authorized change plan:
- Delete or recreate managed NAT gateway
- Replace default routes for entire private subnet/VPC/VNet
- Disable firewall, NSG, SG, NACL, CNI or egress security controls
- Flush node conntrack or iptables/nftables state
- Restart all CNI agents or egress gateway proxies
- Change public egress IP without remote allowlist coordination
- Disable IPv6 or UDP/QUIC cluster-wide just to mask one path
- Run unbounded traffic generators against third-party SaaS
~~~

Changing NAT IPs/routes can cause **ongoing TCP connections to lose translation state**, widening disruption beyond the original outage. Never delete a gateway just because a metric shows missing samples; logging lag or another policy may have blocked traffic.

### 22.4. Before/After Measurement Template

~~~text
BEFORE (UTC window):
  Source workload/Pod/node/zone, NAT resource and public IP:
  Destination actual IP:port/protocol, Host/SNI:
  Concurrent connections, new attempts/s, retry rate:
  NAT allocation failures, conntrack errors, PPS/BPS:
  TCP connect success, HTTP success/429/503, p50/p95/p99:

CHANGE:
  Exact object/config/version, owner, approval, canary and rollback:
  Impact to route, source public IP, firewall and SaaS allowlist:

AFTER (comparable window):
  Same source/dest/protocol/load and sample count:
  NAT failures, node counters, app success/timeout, latency:
  Other services/zones and long-lived connections:
  Unknowns and follow-up:
~~~

With CDN/DNS load balancing, destination IPs can change between windows; record differences before claiming "NAT errors dropped by X%" from aggregate metrics alone. One HTTP 200 `curl` after a restart does not prove intermittent failures are resolved.

## 23. Misconceptions That Commonly Lead to Wrong NAT Fixes

| Misconception | More accurate statement |
| --- | --- |
| "Private subnet outbound always goes through NAT." | Private endpoints, transit/VPN, and direct IPv6 can bypass it |
| "Host has a default route so the cloud NAT path is valid." | Verify subnet effective routes and NAT association |
| "A NAT gateway exists in the VPC so the workload uses it." | Check routes/proxies/source subnet and observed remote egress IP |
| "NAT has a public IP so inbound is open automatically." | Outbound SNAT does not create public ingress |
| "Source port is 16-bit so the gateway maxes at ~65k total connections." | Port reuse/quotas can vary by destination/source/IP/provider |
| "One NAT IP always has the same 55k limit." | Verify exact product/resource/quota/destination semantics |
| "Adding a public IP always doubles capacity." | Depends on allocation rules, per-VM quotas, and other bottlenecks |
| "NAT port exhaustion makes all destinations fail together." | A hot destination can fail while other destinations stay healthy |
| "Cloud NAT metrics at 0 prove egress is healthy." | Traffic may bypass NAT, data may be missing, or drops happen pre-gateway |
| "Flow log ACCEPT means the remote server received SYN." | Only a policy verdict at the flow-log capture point |
| "No remote SYN seen means NAT ran out of ports." | Routes, ACLs, capture coverage, or remote filtering can also cause it |
| "The remote will see the private Pod IP." | Double SNAT through node and gateway can rewrite IP/port twice |
| "Node conntrack is full so add a NAT EIP." | The node may drop packets before they ever reach cloud NAT |
| "`EADDRNOTAVAIL` means the cloud gateway is out of ports." | Usually a local bind/source failure before SYN leaves |
| "Many `TIME_WAIT` sockets on host means provider NAT is out of mappings." | Local TCP state differs from provider NAT retention |
| "HTTP 429 is a sign of SNAT exhaustion." | Usually an API rate quota; L7 already received the request |
| "HTTP 403 means a Security Group blocked it." | Could be auth/WAF/SaaS egress IP allowlist |
| "TCP Established means TLS/HTTP works." | Cert/SNI/mTLS/proxy/backend can still fail |
| "Client socket ESTABLISHED means NAT still holds state." | Middlebox idle timeout may expire before the client realizes |
| "TCP keepalive fixes every idle reset." | Timers/policies/connection pools must align |
| "More retries always raise success." | Retry storms amplify SNAT/remote pressure and side effects |
| "HTTP/2 reuse cuts connections so monitoring isn't needed." | Streams/pools/upstream quotas still carry limits |
| "Cloud Router is a VM performing NAT dataplane." | Google Cloud NAT has a distributed data plane |
| "Azure subnet NAT association means all traffic uses NAT." | UDRs/effective routes/firewalls/private routes still govern |
| "AWS NAT Gateway has an SG like a VM." | SGs attach to workload ENIs; NAT paths involve NACLs/other policies |
| "Healthy IPv4 NAT means IPv6/QUIC is healthy." | Address family and transport take separate paths |
| "Adding replicas definitely fixes outbound timeouts." | Port/conntrack load can rise with fan-out |
| "One `curl` 200 after reset suffices to confirm RCA." | Must match path/time/load with multiple samples and metrics |

### 23.1. Self-Check Rule Before Stating Root Cause

A conclusion needs the **exact NAT resource**, **source/destination/port/protocol**, **time window**, **local/node state**, **routes/policies**, **provider metric definitions**, and **remote-side evidence**. If any major source is absent, label **VERIFIED / LIKELY / UNKNOWN** honestly by evidence strength—never fill gaps with guesses.

## 24. NAT Gateway and Egress Investigation Worksheet Template

~~~text
Incident ID / severity / owner / time zone:
Cloud provider/account/subscription/project, region and zone:
Source Pod/VM/node/instance ID, subnet/ENI, original source IP:
Application/FQDN, actual destination IP:port/protocol:
DNS resolver, A/AAAA, proxy/egress gateway, Host/SNI:
Original 5-tuple, post-node-SNAT 5-tuple if any:
Cloud effective route for destination, gateway next hop:
Managed NAT ID/state, subnet association, effective public IP(s):
IPv6/NAT64/private endpoint/VPN bypass possibilities:
Security groups/NSGs/NACLs/firewall/CNI/mesh verdicts:
Client connect errno, process FD, ephemeral range:
Connections by destination, active/idle pool, new attempts/s:
Node conntrack count/max and insertion/drop metrics:
Provider NAT capacity model/quota/IP allocation at incident time:
NAT metrics with definitions, units and aggregation period:
Allocation errors, active/new connections, idle-timeout counts:
Packets drops, PPS/BPS, performance capacity:
Flow logs coverage and ACCEPT/REJECT sample status:
Source packet capture, remote ingress visibility:
Original/translated/outer tuple mapping and timestamps:
Remote public egress IP seen and SaaS allowlist:
Remote TCP acceptance, TLS alerts, HTTP 429/403/503/504:
App request IDs, retry attempts, response times:
IPv4 vs IPv6 and TCP vs UDP/QUIC behavior:
Clock quality; sample gaps, permission errors, absent metrics:
First confirmed good boundary and first failing boundary:
H1 and supporting/falsifying evidence:
H2 and supporting/falsifying evidence:
Conclusion VERIFIED/LIKELY/UNKNOWN, unresolved gaps:
Proposed targeted remediation, owner, approval and rollback:
Before/after same source, destination, load and time windows:
Evidence access/redaction/retention and follow-up monitor:
~~~

### 24.1. Example of a Verifiable Conclusion

> "Between 10:05–10:13 UTC, workload `payments-client` in subnet `private-a` opened many TCP connections to one target `203.0.113.40:443` via NAT gateway `nat-a`. Node conntrack showed no insertion failures, and cloud routes/policies were unchanged. Provider NAT metrics showed port allocation failures rising alongside new connection attempts, while server ingress missed part of the new SYNs. **SNAT allocation pressure is a strong hypothesis** for new connections; per-destination port-allocation model and remote capture coverage remain to be confirmed. Propose canarying reduced fan-out/retry bursts and re-measuring metrics and client success before increasing NAT IP capacity."

This reporting style preserves the **distinction between strong evidence and absolute proof**—never attributing every error to NAT before separating HTTP 429, proxy timeouts, or alternate routes.

### 24.2. Example Requiring "Insufficient Evidence"

> "Workload `orders-worker` reports HTTPS timeouts. The VPC has a NAT gateway, yet the app uses an HTTP proxy and effective subnet routes are unverified. No NAT metrics exist in the investigated window, leaving unclear whether the gateway is bypassed or logging is absent. **Insufficient evidence to conclude SNAT port exhaustion.** Next step is verifying the actual socket peer/proxy path, route next hop, and remote public source IP."

An **UNKNOWN conclusion paired with the next measurement** beats a root cause built on missing evidence.

## 25. Summary: Evidence Before Adding NAT Capacity

- **Egress is a flow's path**, not the name of a resource. Verify IP/route/subnet, policies, private endpoints, proxies, and IPv4/IPv6 before blaming NAT.
- **SNAT rewrites source IP/port and maintains return state.** A Pod connection may undergo node SNAT followed by managed cloud NAT; 5-tuples differ across observation points.
- **SNAT ports are finite, yet there is no single universal 65k connection ceiling.** Capacity varies by destination IP:port:protocol, source VM/node, egress IPs, region, and provider allocation mode.
- **Separate three resource-exhaustion layers:** local ephemeral ports/FDs, node conntrack/CNI, and managed NAT port allocation. Never add public IPs to cure local `EADDRNOTAVAIL`.
- **Concurrent connections, new-connection rate, PPS/BPS, and idle timeouts** are all independent limits. Design pooling, reuse, retries, and backoff for actual load and target policies.
- **AWS, Azure, and Google Cloud have distinct resource/route/metric models.** Check quotas for the exact product/version/config rather than treating similarly named metrics as identical units.
- **Flow log `ACCEPT` does not prove HTTP success.** Correlate client sockets/captures, node/CNI and NAT metrics, remote ingress, and request logs.
- **Never lump NAT errors with DNS/TLS, SaaS 429/403/allowlists, or IPv6/QUIC.** They can produce identical UI symptoms while failing at entirely different points.
- **Capacity planning needs headroom and failover margin**, since HPAs, rolling deployments, and retry storms can concentrate mappings onto a single gateway or target.
- **Every change requires evidence, an owner, approval, canary, rollback, and before/after comparison.** Never flush conntrack, alter routes, delete NAT, or disable firewalls to guess the cause.

**Final rule:** Before concluding "the NAT gateway ran out of ports" or "egress is blocked," answer: **"which flow from which source to which IP:port:protocol, traversing which egress resources, stopped at local sockets, node conntrack, route/policy, SNAT allocation, return path, or remote API—and what evidence proves that boundary?"** Only once the first failing boundary is isolated should you remediate that exact resource and re-measure under control.
