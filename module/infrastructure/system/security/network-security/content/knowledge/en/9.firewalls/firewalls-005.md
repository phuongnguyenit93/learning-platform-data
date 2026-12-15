# Ingress firewall: controlling traffic entering networks and services

A web service needs to accept HTTPS from Internet users, while the backend database should accept connections only from the API. Administrative servers should accept SSH only from an authorized operations network. If every source could connect to every port, a single misconfigured or vulnerable service could become an entry point into the entire system.

An **ingress firewall** is a mechanism that controls traffic **entering a protected boundary**: a host, network interface, subnet, security zone, workload, or application. It evaluates packets/connection flows against policy and decides whether to allow, deny, or log them. The chosen boundary determines which traffic counts as ingress.

In the **SECURITY_NETWORK_SECURITY** module, understanding ingress firewalls helps build defense in depth alongside network segmentation, VPNs, connection authentication, IDS/IPS monitoring, DNS protection, Wi-Fi, and cloud infrastructure. Ingress filtering narrows **network reachability**; permitting a connection does not mean the user is authenticated, the application is secure, or the data is protected.

After this lesson, you will be able to:

- Distinguish **ingress**, **egress**, and a connection's return traffic.
- Read rules by source, destination, protocol, port, state, and action.
- Explain differences between **stateful** and **stateless** firewalls, and between `DROP` and `REJECT`.
- Design **default deny / allowlist** policies for web, API, database, and management paths.
- Apply ingress filtering principles on Linux hosts, cloud security groups, and Kubernetes NetworkPolicy.
- Use logs, packet captures, and verification tables to determine whether a firewall is truly the cause of a connection failure.

## 1. Ingress is a traffic direction relative to a protected boundary

The concept of ingress makes sense only once you know **where you are standing to observe**. The same packet can be egress for one host and ingress for another:

```text
Client                 Internet/VPN          Web server
10.0.1.20:53010                                  10.0.2.15:443
    |                                                |
    |------ TCP SYN to 10.0.2.15:443 --------------->|
    |   client egress               server ingress   |
    |                                                |
    |<----- TCP SYN-ACK from 10.0.2.15:443 ----------|
    |   client ingress              server egress    |
```

On a **host firewall**, ingress is typically packets addressed to that host. On a **perimeter firewall**, ingress is packets crossing an interface from an external zone into a protected zone. In a **cloud security group**, it is connections entering the resource/interface attached to the group. A Kubernetes **NetworkPolicy Ingress** rule governs traffic arriving at selected Pods.

Do not assume from the word "inbound" that a packet always originates from the Internet. Traffic between two internal subnets, between cloud workloads, from a VPN, or from guest Wi-Fi can also be ingress to the receiving zone.

### 1.1. Ingress vs. egress and return traffic

| Traffic type | How to recognize | Example |
|---|---|---|
| **Ingress** | Entering the protected boundary | User connecting to load balancer HTTPS. |
| **Egress** | Leaving the protected boundary | API initiating an outbound call to a third-party service. |
| **Response/return traffic** | Replies belonging to an already-initiated connection or flow | Web server's SYN-ACK returning to the client that sent SYN. |
| **East–west traffic** | Communication between internal components | Frontend calling API, API calling database. |
| **North–south traffic** | Communication entering or leaving an environment or network region | Internet client accessing public web service. |

East–west and north–south describe architectural traffic directions and **do not replace** each boundary's ingress/egress definitions. An API → database call is egress at the API and simultaneously ingress at the database.

### 1.2. Identify exact policy enforcement points

```mermaid
flowchart LR
    U["Users"] --> P["Perimeter firewall / DDoS protection"]
    P --> L["Load balancer + WAF"]
    L --> A["API / Host firewall"]
    A --> D[("Database / Security group")]
```

Each point can enforce **its own ingress policy**:

1. The perimeter firewall checks whether external clients may reach public services.
2. The load balancer/WAF terminates and inspects HTTP(S) per supported capabilities.
3. The API's host firewall or security group allows only legitimate sources, typically the load balancer.
4. The database accepts flows only from authorized API sources on the exact protocol and port.

If inter-VLAN routing happens directly on a Layer 3 switch while the firewall sits only on the Internet edge, inter-VLAN traffic may **never traverse the perimeter firewall**. Ingress design must reflect **actual packet paths**, not firewall icons on a diagram.

## 2. Which fields does an ingress rule evaluate?

A typical rule may evaluate:

| Field | Example | Meaning |
|---|---|---|
| Source | `203.0.113.10/32`, `10.20.0.0/16`, SG/pod selector | Who is allowed to initiate flows to the resource. |
| Destination | `10.0.2.15`, subnet, or interface | Which resource is being protected. |
| Protocol | TCP, UDP, ICMP, ICMPv6 | Protocol matching the rule. |
| Destination port | TCP `443`, TCP `22`, UDP `53` | Expected listening service; port does not prove actual app. |
| Direction/zone | `WAN → DMZ`, `APP → DB` | Which boundary the flow crosses and in which direction. |
| Connection state | `NEW`, `ESTABLISHED`, `RELATED`, `INVALID` on supported platforms | New flow or packet belonging to a tracked connection. |
| Action | `ALLOW`, `DROP`, `REJECT`, log | How the firewall must handle the packet. |
| Priority/order | Rule `10` before rule `20`, system dependent | Which rule wins when multiple rules match. |

For TCP and UDP, the fields commonly identifying a flow are **transport protocol, source IP, source port, destination IP, and destination port** (the 5-tuple). In IPv6, address representation and certain headers differ from IPv4, though source/destination/protocol control principles remain similar.

### 2.1. Translating a rule into verifiable plain language

```text
Direction:   INGRESS
Source:      203.0.113.10/32
Destination: 10.0.2.15
Protocol:    TCP
Port:        22
Action:      ALLOW
Purpose:     SSH administration from VPN/bastion egress address
```

Interpretation: "Permit **new TCP connections** from `203.0.113.10` to `10.0.2.15:22` at this rule's enforcement point." It **does not state** that the source address authenticated a human user, that SSH is listening on the server, or that the client has login credentials. Those must be checked at subsequent layers.

Address `203.0.113.10` and ranges `192.0.2.0/24`, `198.51.100.0/24` here are documentation ranges. Private `10.0.0.0/8` IPs are likewise architectural examples, not real systems.

### 2.2. Ordered rules vs. merged rules

**No single rule evaluation model applies to all firewalls.**

- In many firewalls and ACLs, rules are evaluated by **order/priority**, where the first matching rule or highest-priority rule decides the outcome; shadowed rules may never execute.
- **AWS Security Groups** are **allow-only** rule sets; multiple SGs attached to one network interface contribute the union of permitted rules. There is no explicit deny in an SG to override another SG's allow.
- **AWS Network ACLs** evaluate sequentially by rule number and support allow/deny; they are stateless, so each direction must be configured separately.
- **Kubernetes NetworkPolicy** with multiple policies selecting the same Pod is also additive over allowed flows; standard NetworkPolicy has no absolute-priority deny rule.

Therefore, before writing a policy, know **which mechanism enforces it**, how rules evaluate, attachment scope, and behavior when no rule matches.

## 3. Stateful vs. stateless: a key distinction when reading ingress

### 3.1. Stateful firewalls

A **stateful** firewall tracks connection/flow state to recognize return packets belonging to an allowed connection. For TCP, it may track the 5-tuple, TCP flags, sequence/ACK numbers, and connection tracking depending on the product. For UDP, despite lacking a handshake, firewalls can track flows over a timeout window to recognize replies.

```text
Client:53010             Stateful firewall          Server:443
    | ---- SYN ------------> [allow new flow] ------------> |
    | <--- SYN,ACK --------- [state permits reply] <------- |
    | ---- ACK, data ------> [tracked connection] --------> |
```

When inbound TCP `443` is permitted to a web server, a stateful firewall usually permits **response traffic** back to the client without opening every client ephemeral port separately. Conversely, if the server attempts to **initiate a new connection** to the client, that is a separate flow evaluated against outbound/reverse policy.

Connection tracking features have timeouts, table limits, and platform-specific exceptions. With asymmetric routing, a stateful firewall may miss one direction and mishandle the connection.

### 3.2. Stateless firewalls

A **stateless** firewall inspects packets against rules without maintaining stateful connection tables. Consequently, forward and return packets may require **two independent rule sets**. For example, with a stateless network ACL:

```text
Client:53010  →  Server:443    TCP SYN
   server inbound: allow TCP destination 443

Server:443  →  Client:53010    TCP SYN-ACK
   server outbound: must allow replies to port 53010
```

Client **ephemeral port** ranges are **not identical constants across all operating systems**. Do not assume a single port range when designing stateless ACLs without checking actual endpoints and dependent services.

| Property | Stateful | Stateless |
|---|---|---|
| Flow/session awareness | Yes, within product mechanisms and limits | Does not track sessions statefully |
| Replies for allowed connections | Typically permitted automatically via state | Requires explicit return-direction rules |
| Cloud example | Security groups are a common example | AWS Network ACLs are a common example |
| Configuration risks | State expiration, wrong return path, state table exhaustion | Missing return rules, opening overly broad ports to fix timeouts |

**Stateful does not mean permitting all return packets unconditionally**: traffic must match an active tracked flow, fit within timeouts and device limits, and pass any other policies along the path.

### 3.3. `DROP`, `REJECT`, and logging

- **`DROP`** discards packets, typically without sending a response from the rule itself. A TCP client may retry SYN and time out.
- **`REJECT`** actively refuses with an appropriate response such as TCP RST or ICMP; applications may receive an immediate error such as `connection refused`.
- **`ALLOW`/`ACCEPT`** passes the packet through that enforcement point. This is only one prerequisite for a working service.
- **`LOG`** generates a record per product capability; typically paired with allow/drop/reject and rate-limited to prevent log flooding.

RST/ICMP packets can originate from a firewall, host, router, or application; seeing "refused" at a client **does not prove** which device generated it. Capturing at only one end may also miss packets due to capture filters, NIC offloads, or drops.

## 4. Ingress and the default-deny mindset

The **least privilege** principle permits only connections required for a defined purpose. Where a full policy can be applied to a zone or resource, the standard pattern is **deny new connections by default and add purposeful allows**, while preserving essential baseline network traffic.

Sample policy logic:

```text
1. Allow already-tracked connections (established/related) where appropriate.
2. Allow infrastructure protocols required by the host and network path.
3. Allow authorized sources → exact services/ports.
4. Rate-limit logging for noteworthy denials.
5. Deny all remaining new connections.
```

This is a **logical framework**, not a literal rule order across every product. Some platforms apply implicit deny, some lack state tracking, and some evaluate highest priority first.

### 4.1. Build a matrix instead of opening ports by guesswork

| Source | Destination | Service | Desired decision | Justification |
|---|---|---|---|---|
| Internet | Public load balancer | TCP `443` | Allow | Serve public HTTPS. |
| Internet | Public load balancer | UDP `443` | Allow only if HTTP/3/QUIC is used | Do not assume UDP and TCP behave identically. |
| Load balancer | Private API | TCP `8080` | Allow | Defined upstream flow. |
| Internet | Private API | TCP `8080` | Deny | Prevent bypassing the frontend. |
| API | PostgreSQL | TCP `5432` | Allow | Only the API may call the database. |
| Internet, Guest Wi-Fi | PostgreSQL | TCP `5432` | Deny | Prevent direct access to data assets. |
| Admin VPN/bastion | Managed servers | TCP `22` or actual admin port | Allow from authorized sources | Controlled administration. |
| All other sources | Sensitive assets | Any unlisted new connection | Deny | Minimize exposure surface. |

Across multi-tier components, a **complete flow** requires verifying source egress, destination ingress, routing, NAT, DNS, host firewalls, and application listeners. If the API allows outbound access to the DB but the DB blocks the API's ingress, the connection still fails.

### 4.2. Segment by trust zone

```mermaid
flowchart TB
    Internet -->|TCP 443| LB["DMZ / Public LB"]
    LB -->|TCP 8080| App["APP / Private API"]
    App -->|TCP 5432| DB["DATA / Private DB"]
    Admin["Admin VPN / Bastion"] -->|Authorized admin port| Mgmt["MGMT / Management"]
```

Separating VLANs, subnets, VPCs, or VRFs organizes paths and limits blast radius, but **address segmentation alone does not create firewall rules**. If a Layer 3 device routes between zones, ACLs/firewalls must enforce the matrix at the right boundaries. Workloads in the same subnet/VLAN can talk directly without crossing another boundary firewall; when intra-zone isolation is needed, use host firewalls, microsegmentation, or equivalent controls.

### 4.3. Ingress for foundational services

Not every infrastructure port should be exposed to the Internet. Examples:

- **DNS:** for internal DNS servers, restrict UDP/TCP `53` ingress to authorized resolvers/clients. If a host only **queries external DNS**, that is host egress plus return traffic—never a reason to open inbound DNS to the Internet.
- **DHCP:** on networks with DHCP servers/relays, account for broadcast, relay agents, and interface scope; do not open UDP `67/68` on every host indiscriminately.
- **ICMP/ICMPv6:** needed for diagnostics and vital functions, especially **IPv6 Neighbor Discovery and Path MTU Discovery**. Blocking all ICMPv6 can cause subtle connectivity failures.
- **NTP, metrics, health checks:** allow only genuinely required sources/destinations. Load balancers may health-check applications on a port different from user traffic.

## 5. Designing ingress with NAT, proxies, VPNs, and multiple addresses

### 5.1. Destination NAT and port forwarding

Suppose an edge device receives traffic on `203.0.113.5:8443` and forwards it to server `10.0.2.15:443`.

```text
Client:53010 ---> Public:203.0.113.5:8443
                     |
                   DNAT
                     v
                 Server:10.0.2.15:443
```

Firewall rules evaluated **pre-DNAT** see the public address/port; rules evaluated **post-DNAT** see the private address/port. Processing order depends on OS, hooks, chains, and appliance architecture. **Do not apply a single NAT/firewall ordering assumption** across every network.

When troubleshooting, specify which address/port a rule sees at each processing stage. The service may not be listening on `8443` on the backend server at all, because `8443` exists only on the perimeter listener.

### 5.2. Reverse proxies and load balancers

A reverse proxy typically establishes **two independent connections**:

```text
Client 192.0.2.10:53010  -->  Proxy 203.0.113.20:443
Proxy 10.0.1.10:41000    -->  API   10.0.2.15:8080
```

At the API, the source IP may be the proxy/load balancer rather than the original client IP, depending on forwarding mode. If the API firewall permits only the original client IP while the backend sees the proxy IP, the policy is misconfigured. Conversely, trusting any `X-Forwarded-For` header unconditionally is equally wrong: application headers are trustworthy only when trusted proxies set or sanitize them properly.

**WAFs** inspect HTTP requests at the application layer; L3/L4 firewalls check addresses and transport fields. Many architectures deploy both because they mitigate different classes of risk.

### 5.3. VPNs and asymmetric paths

VPN packets have distinct outer tunnel addresses and inner client/server addresses. Ingress policy at a VPN endpoint may apply to the outer tunnel, while post-decryption policy applies to inner source/destination addresses. Map the flow accurately and check rules before and after decryption.

When return traffic takes a different path (**asymmetric routing**), a stateful firewall may miss one direction. That can cause connections to drop even when an ingress allow rule looks correct. Fix routing, NAT/conntrack, or asymmetric-state handling on the devices—do not just open extra ports.

### 5.4. IPv4 and IPv6 are separate scopes

`0.0.0.0/0` represents all IPv4; `::/0` represents all IPv6. A dual-stack server may be reachable over IPv6 even if operators audit only IPv4 inbound rules. Whenever policy mandates "admin access from VPN only," audit **both address families**.

Allowing TCP `443` does not implicitly allow UDP `443`. HTTP/3 runs over QUIC/UDP, whereas traditional HTTP/1.1 and HTTP/2 run over HTTPS/TCP. Open the exact protocols needed or configure client/server fallback as designed.

## 6. Example Linux host ingress firewall with nftables

Linux offers several firewall interfaces such as `nftables`, `iptables`, and higher-level managers. The example below illustrates **input filtering on a web server**; its goal is rule comprehension, not a drop-in production configuration for every host.

**Exercise assumptions:**

- The web server accepts HTTPS/TCP `443` from authorized public service sources.
- SSH/TCP `22` is allowed only from admin IPv4 address `203.0.113.10`.
- Tracked connection replies, loopback, and essential ICMP/ICMPv6 are permitted.
- Other new ingress connections are denied by `drop` policy.

Illustrative ruleset:

```nft
table inet ingress_training {
    chain input {
        type filter hook input priority 0; policy drop;

        # Local services and tracked connections.
        iifname "lo" accept
        ct state invalid drop
        ct state established,related accept

        # ICMP/ICMPv6 for network operations, especially IPv6 NDP/PMTU.
        ip protocol icmp accept
        meta l4proto ipv6-icmp accept

        # Administration only from approved address.
        ip saddr 203.0.113.10 tcp dport 22 accept

        # Public HTTPS (both IPv4 and IPv6 if the host listens on both).
        tcp dport 443 accept

        # Rate-limited logging for remaining packets.
        limit rate 5/second log prefix "ingress-denied: "
    }
}
```

**Scope and limitations of this example:**

1. `table inet` covers IPv4 and IPv6; `ip saddr 203.0.113.10` matches IPv4 only, so IPv6 SSH is not allowed by this rule. `tcp dport 443` has no IP filter and applies to both families where listening.
2. The `hook input` chain protects packets **destined for the Linux host itself**. If Linux acts as a router or forwarding firewall, you must configure `hook forward` and appropriate chains/NAT; `input` does not filter forwarded packets.
3. The ICMP/ICMPv6 rules here are broad to illustrate foundational protocols. Production systems may restrict specific ICMP types while preserving Neighbor Discovery and PMTU.
4. A table can coexist with other tables/chains; hook order, priorities, and existing rules determine overall behavior. You cannot read one snippet and conclude it overrides the entire active firewall.
5. `log` is rate-limited, after which packets still hit the `drop` policy. Production systems require retention planning, metrics, and safeguards against log flooding.

**Never apply directly to a remotely managed server without an out-of-band recovery console and access verification.** A mistake in source IP or interface can lock out the administrator.

Useful **read-only and syntax-check** commands:

```bash
# Check syntax of a configuration file you prepared;
# -c checks syntax only without applying rules.
sudo nft -c -f ingress-example.nft

# View the active ruleset.
sudo nft list ruleset

# List listening TCP/UDP sockets and PIDs (with sufficient privileges).
sudo ss -lntup

# Capture TCP traffic on relevant ports on an interface.
sudo tcpdump -ni eth0 'tcp port 22 or tcp port 443'
```

`nft -c` requires an existing file compatible with the installed `nftables` version. `eth0` is an illustrative interface name. Observing a listener and seeing SYN arrive at the host **does not prove** the firewall passed the request to the application; logs, conntrack, and multi-point captures may be needed.

## 7. Cloud ingress firewalls

When running cloud workloads, firewalls may be enforced by the platform rather than solely inside the OS.

| Environment | Typical mechanism | Key considerations |
|---|---|---|
| **AWS VPC** | Security Groups at ENIs, Network ACLs at subnets | SGs are allow-only/stateful; NACLs are stateless with ordered allow/deny rules. |
| **Azure VNet** | Network Security Groups (NSGs) | Priority-ordered allow/deny security rules applied per attachment scope; review default rules. |
| **Google Cloud VPC** | VPC firewall rules or firewall policies | Policies apply to resources/networks by priority and mechanism; check direction, target, source. |
| **Host/VM** | OS firewall | Can add an independent filtering layer alongside cloud policies. |

Defaults and features vary by provider; verify against the exact deployed service version and policy before operating.

### 7.1. AWS example: ingress to a private API

```text
sg-public-lb:
    ingress: TCP/443 from 0.0.0.0/0
    egress:  TCP/8080 to sg-api

sg-api:
    ingress: TCP/8080 from sg-public-lb
    egress:  TCP/5432 to sg-db

sg-db:
    ingress: TCP/5432 from sg-api
```

This design lets the public frontend serve clients while the API and database accept **new connections** only from the preceding workload tier. Real rules must align with SG reference support, VPC scope, managed services, health checks, DNS, and foundational connectivity. **SG references do not create routes** across VPCs and do not replace service-to-service authentication.

An ENI can attach multiple SGs, whose allow rules are merged. Inspecting only `sg-api` is insufficient if another attached SG allows broad access. For default SGs/outbound rules, read **the actual rules present** rather than guessing from the name.

### 7.2. Security Groups vs. Network ACLs

Suppose client `10.0.1.20:53123` connects to server `10.0.2.15:443`:

- **Server SG:** ingress allow TCP `443` from authorized source; replies for the tracked connection are normally allowed back.
- **Server subnet NACL:** ingress allow TCP `443` as required; **outbound needs a rule** permitting reply packets to the client's ephemeral port.
- **Client subnet NACL:** egress for the connection to TCP `443` and ingress for replies to the ephemeral port, depending on path.

Widening a subnet ACL just to "fix" timeouts can break segmentation. Identify exact forward and return rules, realistic port ranges, and rule priorities.

### 7.3. What cloud ingress policies do not guarantee by themselves

An allow rule does not create a **public IP**, a route to an Internet Gateway, a healthy target group, a TCP listener, or valid DNS records. Similarly, `ACCEPT` in a flow log does not mean TLS or HTTP succeeded; it shows traffic was permitted at that logging scope within the service's capture limitations.

If an app sits behind a CDN, reverse proxy, load balancer, or VPN, the source seen at the backend may be **the intermediary's address**. Verify the live flow before choosing CIDR blocks instead of SG references or valid source IP lists.

## 8. Kubernetes: NetworkPolicy Ingress vs. Ingress resource

Kubernetes uses the word *Ingress* in two very different contexts:

- **`NetworkPolicy.spec.ingress`:** defines which sources and ports may connect **to selected Pods**, provided the CNI/network plugin enforces NetworkPolicy.
- **`Ingress` resource:** describes HTTP/HTTPS routing from outside to Services (host/path/TLS depending on the ingress controller). Creating an Ingress resource **does not establish a policy blocking unauthorized traffic**.

Suppose `frontend` and `api` Pods both run in namespace `production`. Allow only frontend Pods to connect to the API on TCP `8080`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-only-from-frontend
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

In this example:

1. The policy selects Pods labeled `app: api` in namespace `production`; it is not cluster-wide.
2. `from.podSelector` matches frontend Pods **in the same namespace only**. To permit Pods from another namespace, use appropriate selectors and structure, carefully understanding how `namespaceSelector` combines with `podSelector`.
3. Selected Pods become isolated for **ingress** and accept only traffic matching at least one allow rule, subject to network-implementation exceptions.
4. **NetworkPolicies are additive.** Another policy allowing all sources to the same Pods will broaden effective access beyond what this rule implies.
5. NetworkPolicy takes effect only if the **CNI/network plugin enforces it**. Traffic from nodes, `hostNetwork` Pods, or certain NAT scenarios can behave differently by environment.
6. The policy above **does not restrict egress** from the API or frontend; separate egress rules are needed to control outbound connections.

Default-deny ingress for Pods is commonly written as `podSelector: {}`, `policyTypes: [Ingress]`, `ingress: []`. In real deployments, add explicit allow policies for DNS, metrics, health checks, ingress controllers, service meshes, and required peers, testing applications before and after changes.

**Do not confuse network filtering with application security:** even if only frontend Pods can reach the API on TCP `8080`, the API must still authenticate and authorize requests, validate inputs, and protect data in case a frontend Pod is compromised.

## 9. L3/L4 ingress vs. L7 application controls

An IP/TCP/UDP ingress firewall answers: "Which sources can **reach an endpoint over transport**?" It does not inherently understand HTTP requests, usernames, or business logic.

| Control layer | Example | What it protects |
|---|---|---|
| L3/L4 firewall/ACL | `10.0.1.0/24 → 10.0.2.15:443 TCP` | Restricts IP, protocol, port, and state. |
| IDS/IPS | Analyzes traffic patterns/signatures at sensor points | Detects or blocks supported attack indicators. |
| TLS/mTLS | Certificates, encryption, mutual authentication | Protects transport channel and/or endpoint identity. |
| WAF/HTTP gateway | Blocks requests by path, method, headers, exploit patterns | Controls requests at the HTTP layer. |
| AuthN/AuthZ | OIDC, OAuth, sessions, RBAC/ABAC | Verifies identity and enforces action permissions. |
| DDoS mitigation/rate limiting | Volumetric filtering, service-capacity throttling | Reduces overload risk, usually upstream of servers. |

For example, the web firewall permits TCP `443` from the Internet, yet the WAF blocks requests to `/admin` from unauthorized sources. If TCP succeeds and the app returns HTTP `403`, check WAF/app logs; **do not conclude the TCP ingress firewall blocked the packet**.

A `401` or `403` is an application-layer response (when observed accurately), whereas a timeout prior to TCP handshake completion points to network, firewall, or listener issues. Troubleshooting should tie **symptoms to the last completed layer**.

## 10. Verifying ingress policies via scoped observation

Test only on authorized systems and networks. Before changing rules, define one **allowed flow** and one **prohibited flow** for comparison.

### 10.1. Recommended test matrix

| Test source | Destination/port | Expectation | Evidence to collect |
|---|---|---|---|
| Valid Internet user | Public LB TCP `443` | Connection and HTTPS succeed | Client TLS/HTTP output, listener, gateway logs. |
| Internet user | Private API TCP `8080` | Cannot connect directly | Policy/routing/flow logs along actual path. |
| Authorized API | DB TCP `5432` | TCP and DB auth succeed | Client app logs, SG, DB logs. |
| Guest Wi-Fi | DB TCP `5432` | Denied | Firewall deny log and captures at measurement points. |
| Valid admin VPN | Host SSH TCP `22` | Reaches SSH, still requires login | VPN identity, rule, and auth logs. |
| Unlisted source | Host SSH TCP `22` | Blocked | Firewall log or expected connection response. |

A lone `ping` does not prove TCP `443` is allowed or blocked, since ICMP can follow a separate policy. Similarly, `curl` failing can be caused by DNS, TLS, or HTTP even when the TCP handshake succeeded.

### 10.2. Tracing a TCP connection

```text
T0 Client → Server: SYN
T1 Server → Client: SYN,ACK
T2 Client → Server: ACK
T3 TLS ClientHello / application data
```

If the client retransmits SYN without receiving SYN-ACK/RST, possibilities include dropped packets, missing routes, unresponsive host, blocked return path, or incomplete captures. Compare **two capture points**:

- **SYN at client, no SYN at server:** investigate between client and server across routes/VPN/NAT/firewalls; do not guess which hop dropped it yet.
- **Server sees SYN and sends SYN-ACK, client does not see it:** check return path, stateful tracking, and NAT.
- **Server sees SYN and sends nothing:** check local ingress firewall, TCP stack, listener, and host resources.
- **TCP 3-way handshake succeeds then app fails:** move to TLS, proxy, WAF, authentication, and application logs.

### 10.3. Logs to correlate

- Firewall logs: timestamp, rule ID, action, source/destination, protocol/port, interface/zone, connection ID if available.
- Cloud flow logs: allow/reject verdicts and 5-tuple within resource scope; mind aggregation windows, missing fields, and service limits.
- Host sockets/conntrack: listening ports, tracked flows, TCP errors.
- Load balancer/WAF logs: observed source, target/backend, TLS errors, HTTP status, application rules.
- IDS/IPS: port scan, brute-force, DoS, or other alerts; correlate with packets and asset context rather than treating every alert as a confirmed breach.

Logs can contain internal addresses, identifiers, and sensitive metadata. Collect only within authorized scope and enforce access controls and retention limits per policy.

## 11. Troubleshooting ingress firewalls

### 11.1. Symptom-based diagnosis

| Symptom | Primary hypotheses | Next step |
|---|---|---|
| TCP `connect` timeout, repeated SYN | Drop, missing route, dead target, or broken return path | Verify source/destination, firewall/flow logs, dual-end capture. |
| Immediate TCP RST | No listener, or host/middlebox actively rejecting | Identify RST sender; inspect listeners, policies, and logs. |
| TCP succeeds, TLS fails | Certificate, SNI, protocol version, mTLS, or TLS middlebox | Client/server TLS logs; do not alter allow rules over handshake errors. |
| TLS succeeds, HTTP `403` | WAF, application, or authorization policy | Inspect WAF/auth/app logs and proxy–backend leg. |
| HTTPS works on IPv4, fails on IPv6 | Missing IPv6 rule, route, listener, or NDP/ICMPv6 | Check A/AAAA, `::/0`, IPv6 bindings, and IPv6 firewall rules. |
| One backend works, another fails | Differing SG/host policy, listener, or failed health check | Inspect per-ENI/pod/instance config and deployment state. |
| App breaks vaguely after default-deny | Omitted DNS, DHCP, ICMPv6, admin, health checks, or monitoring | Reconcile live flows against matrix; check stateful/egress dependencies. |
| Flow log `ACCEPT` yet client times out | Failure downstream of log point or on return path | Check real packets, app listener, TLS, return path, and other policies. |

### 11.2. Evidence-based isolation workflow

```mermaid
flowchart TD
    A["Record source, destination, port, protocol, timestamp"] --> B{"DNS and IP path correct?"}
    B -- No --> C["Fix DNS/route/VPN/target after verification"]
    B -- Yes --> D{"Listener active on endpoint?"}
    D -- No --> E["Check app, bind IP, port, and host"]
    D -- Yes --> F{"Ingress rules permit at all points?"}
    F -- No --> G["Identify missing policy, check rule priority and scope"]
    F -- Yes --> H{"Return traffic has path and permission?"}
    H -- No --> I["Check stateless ACL, NAT, state tracking, asymmetric routing"]
    H -- Yes --> J["Inspect TLS, auth, WAF, proxy, and application"]
```

Order may vary depending on visibility—you cannot always inspect listeners on a remote endpoint directly. The goal is moving from vague symptoms to clear per-layer verification.

## 12. Common ingress configuration mistakes

### 12.1. Opening management ports to all sources

```text
Ingress TCP/22    source 0.0.0.0/0    # SSH open to all IPv4
Ingress TCP/3389  source ::/0         # RDP open to all IPv6
```

These rules warrant immediate review whenever servers lack a genuine requirement for public administration. Restrict access via VPN/bastion/authorized admin stations; require keys, MFA/identity, and session logging. Moving SSH from port `22` to an obscure port **does not replace** source controls and authentication.

### 12.2. Opening "allow all" to fix connection timeouts

If an API cannot reach a DB, a temporary `any → any` rule hides the cause while opening attack surface. Verify DNS, routing, NAT, SG/NACL, stateful return traffic, DB listener, and auth via logs/captures first. If a temporary exception is unavoidable, define **source, destination, port, expiration, and owner**, then revoke it once tested.

### 12.3. Checking ingress while ignoring egress

A flow **permitted at the destination's ingress** still fails if source egress is blocked, or if a stateless device blocks return packets. On stateful firewalls, replies to tracked connections usually need no new rule; on stateless ACLs, return paths must be configured explicitly. Never open broad ephemeral port ranges on a host just because you see dynamic source ports.

### 12.4. Forgetting IPv6, UDP, or foundational protocols

Allowing TCP `443` does not permit QUIC/UDP `443`. Restricting `0.0.0.0/0` does not govern IPv6 traffic. Blocking all ICMPv6 breaks Neighbor Discovery/PMTU; blocking needed DNS causes apps to fail with "host not found" before sending a single SYN.

### 12.5. Enforcing rules at the wrong point in the path

Behind an LB/ingress controller, the backend sees the proxy's source IP rather than the client's; with DNAT, destination IP/port change; with VPNs, outer and inner addresses differ. Placing policy on a gateway outside the real path has zero effect. Confirm **actual flow and enforcement point** before assuming a policy protects the system.

### 12.6. Treating port filtering as authentication

Permitting ingress `10.0.2.0/24 → DB:5432` restricts only a network IP range. A compromised host inside that subnet can still try accessing the database. Require DB authentication/authorization, TLS, least-privilege roles, auditing, and host hardening. SG references, VLANs, IP allowlists, or Pod labels never prove end-user identity.

## 13. Operational scenarios

### Scenario A: public web works, private API is directly reachable

**Current state:** Public LB opens TCP `443`; the private API has an internal IP and permits TCP `8080` from the entire subnet/VPC. Another workload outside the frontend flow in the same network can call the API directly.

**Issue:** The API is exposed beyond its intended trust boundary; frontend controls can be bypassed.

**Remediation:** Restrict API ingress to the exact authorized SG/proxy source/workload, or the smallest verifiable CIDR. Check backend visibility post-NAT, frontend egress, health checks, and API authentication. Test from both valid and invalid sources to confirm.

### Scenario B: database connections time out after adding a NACL

**Symptoms:** API sends SYN to TCP `5432`; SGs on both sides look correct; after modifying a subnet NACL, the client sees only SYN retransmissions.

**Hypothesis:** The stateless NACL is missing an allow for outbound packets or return traffic to the API's ephemeral port. Misconfigured routing, host firewall, or destination port are also possible.

**Verification:** Check NACLs on **both source and destination subnets** by direction, rule order, and port; inspect packets at the server; check flow logs and routes. Add only the minimal required scope once confirmed, avoiding opening all ports by default.

### Scenario C: SSH lost after enabling default deny on Linux

**Symptoms:** Console access still works, but SSH from the admin workstation times out immediately after applying the firewall.

**Hypothesis:** The TCP `22` ingress rule omitted the actual source IP (possibly a NAT/VPN IP) or chain order/priority prevented the allow rule from applying.

**Verification:** Use an authorized out-of-band console to inspect `nft list ruleset`, listeners, and logs; verify actual source IP. Restore admin access, test changes in a safe environment, and ensure rule deployments have a rollback mechanism.

### Scenario D: Kubernetes NetworkPolicy allows frontend, yet another Pod reaches the API

**Symptoms:** `api-ingress-only-from-frontend` exists, yet non-`frontend` Pods can call the API.

**Hypothesis:** Another broad NetworkPolicy also selects the API; label/namespace selectors do not match intent; the CNI does not enforce policies; or specific traffic has implementation exceptions.

**Verification:** Inspect every NetworkPolicy selecting API Pods, actual labels, namespaces, CNI support, and live traffic paths. **A narrow allow never overrides a broad allow** when policies are additive.

### Scenario E: users receive HTTP `403` despite port `443` being open

**Symptoms:** TCP and TLS succeed; gateway logs show HTTP `403`.

**Inference:** L4 ingress allowed the connection to reach the responding component; the denial occurred at the WAF/authZ/app layer or proxy policy. **Next step:** use request ID, URL/path, client identity, and WAF/app logs to locate the responsible rule/logic. Do not open additional TCP ports to resolve `403` without network error evidence.

### Scenario F: IPv4 HTTPS succeeds while IPv6 times out

**Symptoms:** DNS returns both A and AAAA records; many clients prefer IPv6 and fail.

**Verification:** Check IPv6 routes, IPv6 ingress rules, IPv6 listener bindings, IPv6 NACL/host rules, ICMPv6/PMTU, and dual-end captures. Decide explicitly whether the system **intentionally supports IPv6** or is publishing stale AAAA records, then fix the right layer.

## 14. Threat modeling and ingress change control

When threat modeling, ask: "Who can **initiate a connection** to which asset, over what path, and what happens if one component is compromised?"

| Asset | Threat | Ingress control | Additional controls |
|---|---|---|---|
| Public web | Port scanning, HTTP exploit attempts | Expose only required public services | WAF, TLS, patching, rate limiting, DDoS protection. |
| Private API | Bypassing frontend to call API directly | Allow only valid LB/proxy/workload sources | Service auth/mTLS, input validation, auditing. |
| Database | Unauthorized access from Internet or other subnets | Allow only application sources on DB port | DB roles, TLS, secret management, monitoring. |
| SSH/RDP | Brute force and admin credential compromise | Allow only authorized VPN/bastion sources | MFA, SSH keys/identity, session recording. |
| Internal DNS service | Unauthorized queries or exploitation | Restrict DNS clients/resolvers | DNS access policy, resolver logs, DNS security. |

A rule change workflow should include:

1. **Asset and owner:** which service the rule serves, why ingress is needed, and lifetime.
2. **Flow evidence:** source/destination IPs or SG/Pod selectors, protocol, port, NAT/proxy locations, and actual endpoints.
3. **Scope review:** is the source too broad; does the rule affect IPv6, UDP, or other VLANs/namespaces?
4. **Review and audit:** manage via versioned config/IaC where appropriate; retain rule ID, author, and justification.
5. **Controlled deployment:** safeguard admin access, prepare rollback, assess impact on active connections and availability.
6. **Bidirectional verification:** execute defined allow and deny tests, verify logs, and never rely solely on "the service looks up."
7. **Post-change monitoring:** rising denials may indicate mis-scoping or scanning traffic; evaluate before altering rules.

## 15. Self-check exercises

**Question 1.** A server opens only inbound TCP `443`. A client connects over HTTPS successfully. Must all ephemeral ports be opened inbound for the server to send replies?

**Hint:** On a stateful firewall, replies belonging to tracked connections are normally allowed; no new inbound rule for all ephemeral ports is needed. On a stateless NACL, return traffic must be explicitly configured along the path.

**Question 2.** A database SG allows inbound only from `sg-api`, yet another instance still reaches the database. What should be checked?

**Hint:** Other SGs attached to the same ENI, source membership, NAT/proxy paths, SG reference support, and the effective union of allow rules. SG references also do not replace DB authentication.

**Question 3.** The TCP handshake to the load balancer completes and the client receives HTTP `403`. Is the firewall ingress rule definitely the cause?

**Hint:** Not necessarily. Identify which component returned `403`, check WAF/authorization/app logs, and inspect the request ID. L4 ingress already allowed the connection to reach an HTTP responder.

**Question 4.** After enabling a NACL deny, the client sees SYN retransmissions while the server receives SYN and sends SYN-ACK. Give two hypotheses.

**Hint:** Return traffic may be blocked by a NACL/firewall or asymmetric routing; alternatively, the client capture point may not reflect packets properly. Compare captures at both ends and logs along the return path.

**Question 5.** Why might `podSelector` in a Kubernetes NetworkPolicy be insufficient to restrict all sources?

**Hint:** Multiple policies additively combine allows, the CNI must enforce policies, and certain traffic types have implementation-specific exceptions. Check every policy selecting the Pod and real network paths.

**Question 6.** Why does a working HTTPS TCP `443` rule sometimes still leave browsers timing out when HTTP/3 is enabled?

**Hint:** HTTP/3 uses QUIC/UDP `443`. Check endpoint HTTP/3 support, UDP ingress/egress rules, and client fallback behavior; do not blindly enable UDP on every service if unneeded.

## 16. Secure ingress firewall deployment checklist

- [ ] Correctly identified the boundary (host, subnet, VLAN, gateway, ENI, Pod, proxy) and enforcement point.
- [ ] Documented a **source → destination → protocol/port → purpose → action** matrix for new connections.
- [ ] Default deny applied appropriately for platform capabilities; exceptions have clear justification.
- [ ] Verified stateful/stateless behavior, return rules, return routes, NAT/VPN/proxies.
- [ ] Addressed IPv4 and IPv6, TCP and UDP, and essential ICMP/ICMPv6.
- [ ] SSH/RDP, databases, and admin services accept only authorized sources; public exposure covers only required services.
- [ ] Where multiple SGs/NetworkPolicies/ACLs exist, audited the **effective combined policy**.
- [ ] Host firewall, listener, bind address, SG/NACL, routing, and app policies are consistent.
- [ ] WAF, TLS/mTLS, authentication, and authorization are enforced at appropriate layers.
- [ ] Sufficient logs and flow metrics exist for investigation, with sensitive data protection and log rate limiting.
- [ ] Tested from both **authorized** and **unauthorized** sources, including application-level checks.
- [ ] Assigned rule owners, review cadence, rollback plans, and expiration schedules for temporary exceptions.

**Key takeaway:** An ingress firewall answers **"who may initiate connections to where, using which protocol and port?"** Good design requires least-privilege policies at the right boundaries, understanding stateful return traffic, and verifying both network paths and application protections. Combined with segmentation, VPNs, IDS/IPS monitoring, and authentication, ingress filtering forms an effective layer in a secure network architecture.
