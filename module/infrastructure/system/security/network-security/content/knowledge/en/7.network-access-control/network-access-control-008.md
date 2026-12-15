# Rules by Source, Destination, and Port in Network Access Control

When a user on a guest network attempts to access an internal database, network control devices must answer: **who is sending, where are they sending to, which protocol and port are used, and is that flow permitted?** In firewalls and Network Access Control (NAC in the broad sense), a standard representation is a rule based on **source, destination, protocol, and port**.

This is the foundation of the **Network access control** chapter in the **SECURITY_NETWORK_SECURITY** module. Understanding how to design and verify rules enables network segmentation, firewall/VPN configuration, IDS/IPS monitoring, reduced exposure of DNS and internal services, and secure policy across wired, wireless, and cloud infrastructure.

**Lesson objective:** upon completion, you will be able to decompose a connection into match fields, design least-privilege rule sets, explain return-traffic handling in stateful firewalls, recognize the impact of NAT and rule order, verify real network paths, and avoid misconfigurations that undermine segmentation.

## 1. What Questions Does a Network Access Rule Answer?

A **network access rule** specifies the conditions under which a policy enforcement device permits, denies, or logs traffic crossing a control point. One rule statement might read:

> Allow only application hosts in subnet `10.10.20.0/24` to establish TCP connections to database host `10.10.30.15` on destination port `5432`. All other connections to the database service must be denied per policy.

Illustrative rule:

| Attribute | Value | Meaning |
|---|---|---|
| Source | `10.10.20.0/24` | Host belongs to application subnet |
| Destination | `10.10.30.15/32` | One specific DB host |
| Protocol | TCP | Transport protocol |
| Destination port | `5432` | Target DB service port |
| Action | Allow | Permits traffic matching the rule |
| Direction | App → DB | Direction of the initial connection |
| Log | Enabled per policy | Provides verification and investigative evidence |
| Owner / purpose | App team / DB access | Explains why the permission exists |

The **10.10.x.x** addresses in this lesson are private RFC 1918 examples, not a live production system. `10.10.20.0/24` covers many addresses, whereas `/32` identifies a single IPv4 address. Granting access to an entire subnet may be necessary when multiple instances exist, though for a fixed workload an identity group or smaller IP set can be safer.

**Rules do not directly authenticate users.** IP/port rules determine network reachability. Allowing a packet to reach TCP/5432 **does not mean** the client has credentials to log into PostgreSQL or read data; application/DB authentication and authorization must still be enforced.

### 1.1. Distinguishing NAC, Firewalls, and Application Policies

- **NAC / 802.1X:** controls which device or identity may join a wired/Wi-Fi network; post-authentication, it may assign a VLAN, role, or ACL.
- **Network ACL:** a set of match conditions and actions enforced on switches, routers, firewalls, APs, or virtual networks.
- **Stateful firewall:** decides allow/block per policy and can track session state to handle return traffic.
- **Application / API gateway / service mesh:** can authorize by user identity, service identity, HTTP method, API path, or claims; these conditions cannot be inferred from IP/port alone.

Defense layers complement each other. A machine assigned to the employee VLAN by 802.1X can still be blocked from connecting directly to the DB by a firewall; the DB continues verifying application identity.

## 2. Anatomy of a Network Flow and the 5-Tuple

For TCP/UDP, a connection or flow is commonly described by a **5-tuple**:

~~~text
(source IP, source port, destination IP, destination port, protocol)

Example request:
(10.10.20.42, 52144, 10.10.30.15, 5432, TCP)

Example pre-NAT response packet:
(10.10.30.15, 5432, 10.10.20.42, 52144, TCP)
~~~

**Source IP** is the sender's address in the packet at the observation point; **destination IP** is the target address in the packet at that point. **Source port** and **destination port** distinguish initiator and target service ports in standard client–server connections. **Protocol** distinguishes TCP from UDP; TCP/53 and UDP/53 are distinct traffic types.

In a TCP connection:

1. The client chooses a source port, typically from an OS-managed ephemeral port range.
2. The client sends a SYN from source IP/source port to destination IP/destination port.
3. The server replies with SYN-ACK in the reverse direction.
4. If handshake completes and path components permit, subsequent packets in the session are exchanged.

~~~mermaid
sequenceDiagram
    participant A as App 10.10.20.42:52144
    participant F as Stateful firewall
    participant D as DB 10.10.30.15:5432
    A->>F: TCP SYN, dest 5432
    Note over F: Matches rule App → DB: TCP/5432
    F->>D: SYN
    D-->>F: SYN-ACK, dest 52144
    Note over F: Response matches permitted session
    F-->>A: SYN-ACK
    A->>F: ACK and session data
    F->>D: Forward if session valid
~~~

**Never assume a rule allowing TCP/5432 must specify source port 5432.** Outgoing connections generally use dynamic source ports, and inbound replies carry that dynamic port as their destination port. Swapping the two port columns is a common reason rules fail.

### 2.1. Source Port vs. Destination Port

For client-initiated traffic:

| Action | Typical Source Port | Destination Port | Why? |
|---|---|---|---|
| Client accesses HTTPS | Dynamic port, e.g., `52144` | TCP/443 | Client connects to web service |
| App accesses PostgreSQL | Dynamic port, e.g., `52145` | TCP/5432 | App connects to DB server |
| Workstation sends DNS query | Dynamic port, e.g., `52146` | UDP/53 or TCP/53 | Resolver listens on port 53 |
| Client accesses SSH | Dynamic port | TCP/22 | SSH server listens on port 22 |

These are common patterns. An application may pick a fixed source port; NAT may rewrite addresses or ports; peer-to-peer or certain server-to-server protocols may not fit a simple client–server model.

### 2.2. Not Every Protocol Has Ports

IPv4/IPv6 carry protocol/next-header values other than TCP and UDP. For instance, **ICMP and ICMPv6 do not use TCP/UDP-style source/destination ports**, using type/code fields instead. In ICMPv6, indiscriminate blocking can break Neighbor Discovery or Path MTU Discovery.

Therefore, when writing rules, distinguish:

- TCP/UDP: can match **ports or port ranges**.
- ICMP/ICMPv6: typically match by **protocol and relevant type/code**.
- Other protocols: match capabilities depend on platform and configuration; never assume all rules have a destination port.

## 3. Additional Fields Involved in Decisions

The trio of source, destination, and port is the core of this lesson, yet real firewalls often evaluate additional conditions.

| Attribute | Example | Effect | Risk When Misunderstood |
|---|---|---|---|
| Source CIDR | `10.10.20.0/24` | Defines source range | Grants an overly wide subnet |
| Destination IP/CIDR | `10.10.30.15/32` | Limits target asset | Targets wrong VIP/NAT IP vs. real server IP |
| L4 protocol | TCP, UDP | Distinguishes transport type | Allows TCP but forgets UDP, or vice versa |
| Destination port/range | `443`, `5432`, `8000–8010` | Restricts services | Port range broader than needed |
| Source port/range | Dynamic or fixed | Extra condition in some cases | Confusing source port with destination port |
| Direction | Inbound, outbound, ingress, egress | Flow direction relative to interface/object | Interpreting “inbound” from user's view rather than enforcing device's |
| Interface / zone | WAN, LAN, Guest, App | Selects policy attachment point | Rule placed on wrong interface or zone |
| Connection state | NEW, ESTABLISHED, RELATED, INVALID | State-based decisions per platform | Treating out-of-session traffic as valid reply |
| Identity / group | VPN users, workload identity | Binds decision to identity when supported | Treating IP as static identity under NAT/DHCP |
| Application | HTTP, DNS, SSH | L7 recognition on capable devices | Blindly trusting port number to identify application |
| Schedule / tags | Maintenance windows only | Restricts privileges by time/context | Temporary expanded access left behind post-maintenance |

**Direction note:** “Inbound” on a VM means traffic **entering the VM**; “ingress” on a Kubernetes NetworkPolicy means traffic **entering the target pod**; “inbound” on a firewall WAN port may mean **entering an interface**. Always read your platform's exact definition rather than applying a single convention universally.

### 3.1. CIDR and Breadth of Privilege

Common choices:

- **10.10.30.15/32:** one IPv4 address.
- **10.10.30.0/24:** the entire `10.10.30.x` network, much larger.
- **10.0.0.0/8:** the entire `10.x.x.x` private space; appropriate only with clear business justification.
- **0.0.0.0/0:** all IPv4 addresses matching; typically far too broad for admin and DB ports.
- **::/0:** all IPv6 addresses; IPv4 policies do not control IPv6 traffic.

Verify **the actual source IP arriving at the firewall**. If a host traverses NAT, a proxy, or a gateway, the enforcing device may see a translated source IP; rules matching the original IP will fail to match.

## 4. Rule Matching: How Is a Flow Processed?

A firewall or ACL evaluates packet/session attributes, identifies matching rules, and executes actions such as **allow**, **deny/drop**, **reject**, **log**, or specialized actions.

Conceptual example:

~~~text
Traffic reaches control point
        |
        v
Check zone/interface + session state
        |
        v
Match source IP, destination IP, protocol, port
        |
        v
Select rule per platform priority mechanism
        |
        +--> ALLOW: forward, optionally create state/log
        |
        +--> DENY / DROP: discard packet
        |
        +--> REJECT: deny and optionally send error reply
        |
        +--> No match: apply platform's default policy
~~~

Not every system evaluates rules identically:

- **Sequential ACLs / ordered firewalls:** many systems scan top-to-bottom and apply **first match**; earlier rules can shadow later ones.
- **Priority-based policy engines:** select rules by priority number, rule group, layer, or object type.
- **Cloud security groups:** typically allow-only rule sets without explicit deny rules inside the same group; evaluated as a union of allow rules, depending on provider.
- **Cloud network ACLs:** often support both allow and deny, ordered by rule number, and are typically stateless depending on platform.
- **Kubernetes NetworkPolicy:** policies selecting the same pod combine additively for ingress/egress allow permissions; never apply traditional ordered first-match firewall thinking.

**Always verify documentation and live configuration for your platform.** No single “first rule always wins” maxim holds across all firewalls, clouds, service meshes, and network policies.

### 4.1. Default Allow and Default Deny

When no specific rule matches, systems generally exhibit:

- **Implicit/default deny:** traffic not explicitly allowed is denied; standard goal for sensitive segments.
- **Default allow:** traffic is allowed unless explicitly denied; suits some scenarios but risks accidental exposure if poorly managed.

In a DB environment, **default deny + specific allow** is usually far easier to defend:

~~~text
ALLOW 10.10.20.0/24  → 10.10.30.15/32  TCP/5432
DENY  Any            → 10.10.30.15/32  TCP/5432
~~~

These lines are **pseudo-rules**, not runnable syntax for a product. Actual deployment must also consider session state, NAT, IPv6, other rules, and enforcement placement.

### 4.2. Rule Shadowing and Overlap

A rule can be **shadowed** if a higher-priority rule already matches the same traffic set:

~~~text
01 DENY  ANY               → DB         TCP/5432
02 ALLOW APP_SUBNET        → DB         TCP/5432
~~~

If the firewall uses first match, line 02 may never execute. Conversely:

~~~text
01 ALLOW ANY               → DB         TCP/5432
02 DENY  GUEST_SUBNET      → DB         TCP/5432
~~~

Line 01 nullifies line 02. Additional pitfalls include **overlap**, unused rules, stale IP objects, expired temporary exceptions, and ownerless rules. Always inspect precedence, match scope, and live execution evidence.

## 5. Stateful and Stateless: What Happens to Return Traffic?

This is one of the easiest areas to get wrong when designing source, destination, and port rules.

### 5.1. Stateful Firewalls

A **stateful** firewall tracks connection or flow state. Once **App → DB TCP/5432** is permitted, the firewall records the session and lets matching **DB → App** response packets pass without requiring new rules for every ephemeral port.

~~~text
Rule permitting new connection:
APP 10.10.20.42:any  ---> DB 10.10.30.15:5432 TCP

Return packet belonging to session:
DB 10.10.30.15:5432  ---> APP 10.10.20.42:52144 TCP

Stateful firewall: recognizes this as a response for an allowed connection.
~~~

Many platforms use states analogous to **NEW**, **ESTABLISHED**, **RELATED**, and **INVALID**, though exact support and details vary by system. `ESTABLISHED` state does not eliminate the need to verify routing, NAT, and initial policies.

### 5.2. Stateless ACLs

A **stateless** ACL evaluates each packet independently. To permit TCP App → DB and its replies, rules are typically needed for **both forward and return directions**, accounting for client ephemeral ports or hardware-supported flag/state fields.

~~~text
Forward direction:
APP_SUBNET : ephemeral  ---> DB_IP : TCP/5432

Return direction:
DB_IP : TCP/5432        ---> APP_SUBNET : ephemeral
~~~

Because ephemeral ranges vary by OS and configuration, verify actual port ranges or product capabilities before writing return ACLs. **Never open all ports to the DB just to “let responses through.”**

### 5.3. UDP and ICMP

UDP lacks a TCP three-way handshake. A stateful firewall may create a UDP flow state from an outbound packet plus a timeout to recognize expected responses, though timeouts and UDP tracking vary by product.

ICMP is typically handled by type/code and flow association (e.g., ICMP errors referencing an existing connection); you cannot simply “allow a reply port” because ICMP has no destination port concept.

**DNS example:** clients typically send UDP/53 queries to a resolver and fall back to TCP/53 when needed. Rules protecting DNS should cover **both UDP and TCP 53** if required by the service model. DNS over TLS or DNS over HTTPS uses different ports/protocols; filtering port 53 alone does not ensure all DNS queries go through managed resolvers.

## 6. Where Should Rules Be Placed to Take Effect?

A rule only controls traffic that **actually crosses its enforcement point**.

~~~mermaid
flowchart LR
    I[Internet] --> E[Perimeter firewall]
    E --> W[Public web / reverse proxy]
    G[Guest VLAN 50] --> F[Inter-zone firewall]
    S[Staff VLAN 10] --> F
    A[App VLAN 20] --> F
    F --> D[DB VLAN 30]
    V[VPN users] --> VF[VPN policy]
    VF --> F
    C[Cloud subnet / workload] --> CF[Cloud network policy]
    CF --> D
~~~

The diagram illustrates **policy enforcement points**; it does not assert every path shown is permitted in a real system. When deploying, verify topology, routes, asymmetric routes, and secondary connection paths.

### 6.1. Inter-VLAN / Inter-Zone Firewalls

If App and DB live in different VLANs and subnets, traffic usually requires L3 routing. Placing a firewall/ACL on the device performing inter-VLAN routing controls that traffic.

**Warning:** if two hosts sit in the same VLAN and talk directly at L2 without passing through the inter-VLAN firewall, rules on that firewall will not govern traffic between them. Host firewalls, distributed firewalls/microsegmentation, or tighter network segmentation are required.

### 6.2. VPNs and Post-Connection Access

A VPN provides network entry, not permission for every VPN user to access every service. For example:

- Regular VPN user: allowed to internal web apps on TCP/443.
- Admin group: allowed to jump host on TCP/22 per identity, posture, and policy.
- Neither group allowed directly to DB TCP/5432 except specific authorized workloads.

Check whether the firewall sees **pre- or post-decryption/NAT addresses**, and whether VPN identity/group information reaches the policy engine. Filtering by the entire VPN address pool without considering role can grant excessive access.

### 6.3. Cloud and Kubernetes

In the cloud, common enforcement points include **security groups**, **network ACLs**, managed firewalls, host firewalls, hypervisor policies, and load balancers. Statefulness, precedence, and direction differ by provider. A public endpoint permitted in a security group will still be unreachable without an appropriate route / Internet gateway.

In Kubernetes, **NetworkPolicy** can filter ingress/egress by pod selector, namespace selector, ipBlock, and port if enforced by the network plugin. Never assume every cluster enforces NetworkPolicy or treats host-network pods, node traffic, and external egress identically.

## 7. Designing Sample Rules for a Segmented System

Suppose an enterprise has these zones:

| Zone | Illustrative Subnet / Endpoint | Role |
|---|---|---|
| **Staff** | `10.10.10.0/24` | Employee workstations |
| **App** | `10.10.20.0/24` | Application services |
| **DB** | `10.10.30.15/32` | Database |
| **Guest** | `10.10.50.0/24` | Guests / unmanaged devices |
| **Management** | `10.10.99.0/24` | Admin workstations, jump hosts |
| **VPN Admin** | `10.10.90.0/24` | Pool assigned to admin VPN sessions |
| **Internal DNS** | `10.10.1.53/32` | Internal resolver |
| **Public HTTPS endpoint** | `203.0.113.10/32` | Documentation IP for illustration; not a real endpoint |

The `203.0.113.0/24` range is **TEST-NET-3**, reserved for documentation. Drawing Internet ↔ this endpoint models rule analysis, not a target to test on the public Internet.

### 7.1. Defining Business Flows Before Writing Rules

Business assumptions:

1. External Internet users reach public HTTPS through a reverse proxy.
2. Employees use the internal web app on TCP/443.
3. The application calls PostgreSQL on TCP/5432.
4. Internal hosts use the managed DNS resolver.
5. Administrators with VPN and appropriate authorization reach the SSH jump host.
6. Guests cannot reach App, DB, or Management directly.

An example policy:

| ID | Source | Destination | Protocol / Dst Port | Action | Explanation |
|---|---|---|---|---|---|
| WEB-01 | Internet per policy | Public HTTPS `203.0.113.10` | TCP/443 | ALLOW | Public service via HTTPS termination |
| APP-01 | Staff `10.10.10.0/24` | App frontend (separately identified target) | TCP/443 | ALLOW | Employees access app |
| DB-01 | App `10.10.20.0/24` | DB `10.10.30.15` | TCP/5432 | ALLOW | Only application connects to DB |
| DNS-01 | Authorized clients/subnets | Resolver `10.10.1.53` | UDP/53, TCP/53 | ALLOW | DNS resolution per design |
| ADM-01 | VPN Admin `10.10.90.0/24` | Jump host in Management | TCP/22 | ALLOW | Operations over VPN |
| GUEST-01 | Guest `10.10.50.0/24` | App/DB/Management | Any | DENY | Isolate guest zone from sensitive zones |
| DB-DEFAULT | Any other | DB `10.10.30.15` | TCP/5432 | DENY | Do not expose DB to unlisted sources |
| DEFAULT | Any | Any | Per policy | DENY | Least privilege for new flows |

**This is a conceptual design table, not a rule list to paste verbatim into every firewall.** Replace “App frontend,” “Jump host,” and “Internet” with concrete objects/IPs; define DNS clients, business egress, and device-specific precedence. A dedicated Guest deny rule may not be strictly needed if default deny suffices, though it can help logging or explicit documentation depending on platform capabilities.

### 7.2. App → DB Flow

Suppose App at `10.10.20.42` opens a connection:

~~~text
Source:       10.10.20.42
Source port:  52844
Destination:  10.10.30.15
Dest. port:   5432
Protocol:     TCP

Rule DB-01: source in 10.10.20.0/24?   Yes
            dest is 10.10.30.15?       Yes
            TCP?                       Yes
            destination port = 5432?   Yes
            => ALLOW if no higher-priority rule blocks
~~~

In the reverse direction, if a stateful firewall records the session, TCP/5432 → 52844 replies can pass by state. If another stateless device sits on the return path, return rules on that device must still be verified.

### 7.3. Guest → DB Flow

Guest `10.10.50.27` attempts TCP/5432 to DB:

~~~text
Source: 10.10.50.27  ->  Destination: 10.10.30.15:5432 TCP

DB-01: source not in App subnet => no match
GUEST-01 / DB-DEFAULT: matches deny per policy
Expected outcome: connection is not established
~~~

Client symptoms such as **timeout**, **connection refused**, or drop logs depend on whether the firewall sends reject or drops silently, routing, and observation point. The security goal is **no permitted application session**, not forcing every client to see the exact same error message.

### 7.4. Staff → App and App → DB Are Two Independent Privileges

Allowing Staff to access the frontend on TCP/443 **does not automatically** let Staff access the DB on TCP/5432. When the application needs the DB, that permission belongs to the App → DB flow. This separates **trust boundaries**: user → application and application → data.

However, if the App is compromised, an adversary can leverage the already-permitted DB connection. Beyond firewalls, enforce **service authentication, least-privilege DB roles, secret protection, encryption, and data-access monitoring**.

## 8. Rule Evaluation Order and Practical Exceptions

### 8.1. Ingress / Egress Is Not Single-Sided

- **Ingress** typically refers to traffic entering a managed resource, interface, or zone.
- **Egress** typically refers to traffic leaving that resource, interface, or zone.
- For an App → DB flow, the exact same traffic can be **App egress** and **DB ingress**.
- Some infrastructures require both source egress policy and destination ingress policy to permit traffic, in addition to routes and intermediate controls.

Never inspect only one **allow** rule and assume the connection will succeed. Another deny rule, missing route, stateless return ACL, or failed application authentication can still stop the connection.

### 8.2. NAT Changes Addresses or Ports at Observation Points

**NAT (Network Address Translation)** can alter source IP, destination IP, source port, or destination port. Destination NAT example:

~~~text
Internet Client --> 203.0.113.10:443 (public VIP)
                 DNAT -> 10.10.20.10:8443 (backend)

Source and destination seen by firewall:
  - Pre-DNAT:  destination = 203.0.113.10:443
  - Post-DNAT: destination = 10.10.20.10:8443
~~~

A platform may match firewall rules against pre-NAT fields, post-NAT fields, or a hybrid; **NAT and filter order depends on product, chain, and processing path**. Always confirm using device docs, counters, logs, and packet traces. Never migrate rules across products merely by copying public/private addresses.

Similarly, **SNAT** can make the DB see the gateway/proxy IP instead of the original client IP. When many clients share one NAT IP, source-IP rules alone cannot distinguish users; an identity layer is required.

### 8.3. Dynamic IPs and FQDN Objects

In autoscaling, DHCP, container, serverless, or CDN environments, source/destination IPs change. Some firewalls support address groups, tags, workload identities, or FQDN objects, though DNS refresh, TTL handling, and policy enforcement vary.

If policy protects **a service**, target by role/workload/identity whenever the infrastructure enforces it reliably; if IPs must be used, maintain an update process and post-deployment checks. **An FQDN rule does not inherently equal verifying application identity via TLS.**

### 8.4. IPv6 Requires Matching Rules

Specifying only IPv4 `0.0.0.0/0` or `10.10.x.x` does not block IPv6 paths. On dual-stack hosts, manage IPv6 CIDRs, routes, and firewalls appropriately. `::/0` covers IPv6, not IPv4.

Beyond TCP/UDP, **essential ICMPv6** messages support network operation. Overly broad deny-all policies can break Neighbor Discovery or Path MTU. Reference the role of each ICMPv6 type and platform policies when writing rules.

## 9. An Easily Reviewable Rule Specification Format

Before translating policy into vendor-specific commands, document it in a **vendor-neutral format**:

~~~yaml
policy_id: "DB-01"
description: "Application allowed to connect to PostgreSQL"
owner: "team-application"
source:
  cidr: "10.10.20.0/24"
destination:
  cidr: "10.10.30.15/32"
protocol: "tcp"
destination_ports:
  - 5432
direction: "app-to-db"
connection_tracking: "stateful-if-supported"
action: "allow"
logging: "enabled-per-operations-policy"
expiry: null
justification: "Business flow App -> PostgreSQL"
verification:
  allowed_source: "10.10.20.42"
  denied_source: "10.10.50.27"
  target: "10.10.30.15:5432"
~~~

This is **policy-descriptive YAML**, not valid config for nftables, iptables, firewalld, Windows Firewall, or a cloud provider. Implementation requires mapping to the platform's policy model, ordering, syntax, state handling, and enforcement point.

### 9.1. Recording Rationale and Access Lifecycle

A well-governed rule needs:

1. **ID and owner:** person/team accountable technically and operationally.
2. **Justification:** which data flow is needed; why that port and source/destination scope were chosen.
3. **Duration:** permanent business privilege or time-bounded maintenance exception with expiry.
4. **Priority and placement:** which device/zone/policy holds the rule.
5. **Verification plan:** allowed test cases, denied test cases, and observation method.
6. **Logging and review:** which log fields, and cadence for auditing excess privileges.
7. **Rollback:** how to recover if the change blocks legitimate traffic.

Rules lacking an owner and review deadline easily persist long after the system changes.

## 10. Translating Requirements Into a Testable Rule Set

An effective design sequence:

### Step 1 — Inventory Assets and Data Relationships

Identify **which workload initiates**, **which workload listens**, and **which ports services need**. Document DNS, proxies, service discovery, databases, monitoring, backups, and required management flows.

Resist rushing to write **Any → Any Allow** just to get things working, as it hides poorly understood dependencies.

### Step 2 — Verify Actual Traffic Paths

Map routes, VLANs, VPNs, firewalls, NAT, load balancers, meshes, cloud policies, and host firewalls. Identify mandatory choke points. Check both forward and return paths, IPv6 paths, and intra-VLAN host-to-host traffic.

### Step 3 — Separate Flows by Purpose

If the same source needs HTTPS and DNS, write separate descriptive rules for clarity and auditing:

~~~text
ALLOW APP_SUBNET -> INTERNAL_API   TCP/443  # App calls API
ALLOW APP_SUBNET -> DNS_RESOLVER   UDP/53   # Standard DNS
ALLOW APP_SUBNET -> DNS_RESOLVER   TCP/53   # DNS over TCP when needed
DENY  APP_SUBNET -> DB_OTHER       TCP/5432 # Prevent using other DBs
~~~

These lines are illustrative. Source/destination breadth can be narrowed further using specific IP sets, object groups, or service identities.

### Step 4 — Select State Handling and Precedence

Confirm **stateful vs. stateless**, default action, rule order, object matching, and return-traffic handling. Across multi-device paths, one stateful firewall does not automatically resolve another stateless ACL.

### Step 5 — Pre-Deployment Check

Review at least two directions:

- **Positive:** can authorized sources reach the right service?
- **Negative:** are unauthorized sources or other ports denied?

Account for change scenarios: new workload IPs, DNS switching backends, VPN role changes, new IPv6 addresses, and older rules shadowing new ones.

### Step 6 — Controlled Deployment and Log Inspection

Deploy within approved scope, with an owner, observation window, and rollback ready. During critical policy changes, watch allow/deny hit counters/logs, app errors, and latency—not just “ping works.”

### Step 7 — Post-Change Verification

From both authorized and unauthorized sources, verify the **exact protocol/destination port** within approved scope. Correlate client outcomes with firewall logs, host logs, and application state.

## 11. Sample Test Suite: Proving Both Allowed and Blocked

Assuming the policy in Section 7 is deployed, with authorized test machines in the listed subnets, this table sets verification criteria:

| Test | Source | Destination | Protocol/Port | Expected | If Different, Inspect |
|---|---|---|---|---|---|
| T1 | App `10.10.20.42` | DB `10.10.30.15` | TCP/5432 | Network connection permitted | DB listener, route, firewall, NAT, auth |
| T2 | Guest `10.10.50.27` | DB `10.10.30.15` | TCP/5432 | Denied | Guest rule, alternate paths, ACL/switch |
| T3 | Staff `10.10.10.25` | DB `10.10.30.15` | TCP/5432 | Denied absent exception | Broader rule or shadowing |
| T4 | VPN Admin `10.10.90.10` | Jump host | TCP/22 | Allowed per role | VPN ACL, route, host firewall, SSH |
| T5 | Guest `10.10.50.27` | Jump host | TCP/22 | Denied | Inter-zone policy, guest Wi-Fi |
| T6 | App `10.10.20.42` | DNS `10.10.1.53` | UDP/53 and TCP/53 | Permitted per business flow | DNS server ACL, UDP timeout, TCP fallback |
| T7 | Unauthorized source | Internal App API | TCP/443 | Denied | Ingress tier, reverse proxy, alternate paths |

Use this table only with **owned or authorized test machines**; coordinate with operations in environments holding live data. A passing TCP port test proves connectivity at that moment; it **does not verify app auth**. Application privileges require separate testing.

### 11.1. Local Observation Commands

On Linux, administrators can **read state** without altering rules:

~~~bash
# See which processes are listening on TCP/UDP ports
ss -lntup

# See expected route to a private destination
ip route get 10.10.30.15

# View nftables ruleset (requires suitable privileges per system)
sudo nft list ruleset

# Systems using iptables can inspect filter chains
sudo iptables -S
~~~

These commands are examples for appropriate Linux environments. Enforcement rules may actually reside on switches, dedicated firewalls, Windows hosts, or cloud platforms outside these commands' visibility. **Do not alter rules mid-diagnosis without an operational plan.**

On Windows PowerShell, read firewall rules and listening processes:

~~~powershell
# List sample Windows Firewall rules
Get-NetFirewallRule | Select-Object -First 20 DisplayName, Direction, Action, Enabled

# Check local TCP listeners
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Test TCP connection to an authorized lab target
Test-NetConnection -ComputerName 10.10.30.15 -Port 5432
~~~

`Test-NetConnection` initiates a test TCP connection; run it only against authorized targets. In a Linux lab, tools like `nc` can be used if installed, while keeping timeout behavior and interpretation limits in mind.

### 11.2. States to Distinguish During Verification

| Observation | Possible Explanation | Additional Evidence to Inspect |
|---|---|---|
| TCP connects, app rejects login | Network path reached service, but app auth/authZ failed | Application logs, certificates, DB accounts |
| TCP timeout | Packet dropped, missing route, unresponsive service/device, packet loss | Firewall deny log, packet capture, route, listener |
| Connection refused | Target or intermediary likely sent RST | Listener, host firewall, NAT, destination IP |
| Allow rule counter stays 0 | Traffic misses rule, mismatch, no traffic yet, or counter unreliable on platform | Real source IP, NAT, rule priority, route |
| Deny rule counter rises for valid source | Higher-priority rule or other policy blocking | Policy order, zone, state, source object |
| SYN seen one way, nothing back | Reply blocked or taking another path | Stateless ACL, asymmetric routing, return route |
| Works on IPv4, fails on IPv6 | Listener/route/rule differs across address families | Socket binding, IPv6 firewall, DNS A/AAAA |

Never conclude “firewall blocked it” from a timeout alone. Observe at appropriate checkpoints and separate **no route**, **L1/L2 failure**, **L3/L4 filtering**, and **application-layer failure**.

## 12. Common Configuration Mistakes

### 12.1. Overly Broad Source

For example, **Any → DB TCP/5432 Allow** gets machines connected but erases segmentation boundaries. If only App needs DB, constrain source to the App subnet or a tighter workload group.

### 12.2. Overly Broad Destination

**App → `10.10.30.0/24` TCP/5432 Allow** opens that port across every host in the DB subnet even though the app only uses `10.10.30.15`. Use `/32` or specific identity/service groups whenever possible.

### 12.3. Wrong Protocol or Port

**Allow TCP/53** can break standard UDP/53 DNS queries. Conversely, **Any protocol** just to open one TCP service is overly broad.

### 12.4. Confusing Source Port With Destination Port

A rule matching only client source port 443 will block most normal HTTPS connections because browsers select dynamic source ports. When documenting rules, clearly separate source port and destination port columns.

### 12.5. Forgetting Return Traffic on Stateless ACLs

Allowing App → DB TCP/5432 while blocking DB → App ephemeral ports breaks sessions. Verify device type and rule direction before finalizing return-path configs.

### 12.6. Rules Shadowed or Overridden by Other Policies

In ordered systems, a deny before an allow blocks valid flows; a broad allow before a deny renders the deny useless. In cloud systems, the union of allow rules can grant broader access than expected.

### 12.7. Ignoring NAT and Proxies

Pre-SNAT sources differ from what downstream firewalls see; pre-DNAT destinations differ from post-DNAT backends. Proxies also open new connections from their own IP, causing user-IP policies not to match.

### 12.8. Overlooking Paths Bypassing the Firewall

Two hosts in the same VLAN, a peering route, a site-to-site VPN, or a cloud management path may bypass the intended filter point. Real segmentation depends on **actual paths and enforcement points**, not just zone diagrams.

### 12.9. Missing Equivalent IPv6 Rules

Dual-stack apps may remain reachable over IPv6 even if you only wrote IPv4 rules. Confirm whether IPv6 is active, check Internet/internal routes, and apply equivalent policies when needed.

### 12.10. Temporary Rules Becoming Permanent

During incidents, broad diagnostic rules are often added without owners or expiry dates, turning into lasting segmentation gaps. Exceptions require rationale, scope, approver, expiration, and revocation verification.

### 12.11. Trusting Ports Alone to Identify Applications

TCP/443 usually carries HTTPS, yet other apps can run on 443; some services use non-standard ports or tunnel through permitted ports. L3/L4 filtering must be paired with app authentication, policy-approved TLS inspection, proxies, DNS policies, or service identity for higher assurance.

## 13. Threat Modeling Network Access Rules

In threat modeling, an **allow** rule is a graph edge showing reachability to a service from a source set, provided traffic actually traverses that rule and no other control blocks it.

~~~mermaid
flowchart LR
    G[Guest endpoint] -->|TCP/5432 denied| F[Inter-zone policy]
    A[App workload] -->|TCP/5432 allowed| F
    F --> DB[(Database)]
    DB -.DB Auth.-> AUTH[Data privilege limits]
    V[Admin VPN] -->|TCP/22| J[Jump host]
~~~

An adversary who compromises an App host can still use the **legitimately permitted App → DB path**. Proper rules remain a necessary defense layer, though they cannot block all abuse from an authorized workload. Ask:

1. Where is the adversary positioned: Internet, Guest, Staff, App, VPN, or Cloud IAM?
2. To what degree does the adversary control source IP or true identity? Can IP spoofing happen on that segment? Is anti-spoofing or NAC enforced?
3. Is there a path to the firewall or backend? Are there alternate paths?
4. Which rules permit flows toward the asset, on which protocols/ports? Stateful or stateless?
5. Is service authentication enforced after network access is permitted?
6. Can the adversary modify the firewall policy, security group, or routes themselves?
7. Are logs, IDS/IPS, and incident response in place for anomalous connections?

**Limit of IP allowlists:** if all App instances share `10.10.20.0/24`, compromising one instance lets an adversary reach the DB via the App → DB policy. You need DB-side controls (dedicated accounts, least privilege, encryption, audit), workload hardening, and tighter segmentation.

**Control-plane example:** a compromised cloud account with permission to edit security groups can open new paths even when the data plane previously blocked them. Thus IAM least privilege, MFA, guardrails, and configuration auditing are part of network access control beyond L3/L4.

## 14. Interactions With DNS, VPN, IDS/IPS, Wi-Fi, and Cloud

| Technology | How Source–Destination–Port Rules Relate | Limitations to Remember |
|---|---|---|
| **DNS** | Allow only authorized clients to query resolver UDP/TCP 53; control resolver egress | DoH/DoT use other channels; DNSSEC is not a firewall |
| **VPN** | Post-tunnel sources belong to VPN pool or identity group; rules restrict target resources | Joining VPN does not grant full LAN access |
| **IDS/IPS** | Observes allowed/denied flows; detects scans, unauthorized access, lateral movement | IDS sees only where sensors/telemetry exist; does not decrypt TLS automatically |
| **Wi-Fi/NAC** | 802.1X/SSID/VLAN assigns initial network zone; ACLs constrain Guest, IoT, Staff | MACs can be spoofed; VLANs alone do not replace identity/auth |
| **Cloud security group** | Controls inbound/outbound per interface/workload per provider features | Stateful, rule aggregation, and object types vary by cloud |
| **Cloud network ACL** | Can filter subnet traffic in both directions | May be stateless and require ephemeral port rules depending on cloud |
| **Kubernetes NetworkPolicy** | Matches pod/namespace/IP/port for ingress and egress | Enforcement depends on CNI and traffic type; differs from first-match firewalls |
| **Service mesh / mTLS** | Separates network reachability from service identity | Allowing TCP/443 does not prove valid service identity |
| **Host firewall** | Restricts listeners on the host itself, even for intra-VLAN peers | Must align with network policy to avoid confusing mismatches |

In practice, many incidents stem not from a single rule, but from **cross-layer inconsistency**: security group permits yet host firewall blocks; VPN pushes routes yet ACL denies; guest network is isolated from DB yet an admin port is accidentally public; or IPv4 is filtered while IPv6 lacks equivalent policy.

## 15. Case Exercises With Suggested Answers

### Case 1 — App Fails to Connect to Database

The operations team has the rule:

~~~text
ALLOW source=10.10.20.0/24 destination=10.10.30.15/32
      protocol=tcp destination_port=5432
~~~

App `10.10.20.42` cannot connect to the DB.

**Question:** Can you immediately conclude the rule is wrong?

**Hint:** not yet. Check routing between App and DB, DB listener, host firewall, stateful/stateless handling, rule precedence, NAT, return path, DNS if App uses a hostname, and DB login permissions. One allow rule does not guarantee all remaining layers permit the connection.

### Case 2 — Stateless Firewall Fails to Reply Over HTTPS

An ACL allows:

~~~text
Client 10.10.10.25:any → Web 10.10.20.10:443 TCP
~~~

The web server is listening and sees incoming SYNs, yet the client cannot complete the connection.

**Question:** what assumption is missing?

**Hint:** inspect the return-direction rule **Web:443 → Client:ephemeral TCP**, reverse routes, and other ACLs. If the ACL lacks state tracking, permitting the outbound request does not automatically permit the return reply.

### Case 3 — Allow Rule Broader Than Deny Rule

Ordered ACL:

~~~text
10 ALLOW ANY             → 10.10.30.15 TCP/5432
20 DENY  10.10.50.0/24   → 10.10.30.15 TCP/5432
~~~

**Question:** Will Guest traffic be blocked by Rule 20?

**Hint:** if the device uses sequential first-match, Guest traffic hits Rule 10 first and is permitted; Rule 20 has no effect for that traffic. Narrow Rule 10 and order priorities according to the product.

### Case 4 — Fixed Public IP Rule, Yet Backend Remains Unreachable

A client connects to `203.0.113.10:443`, which NATs to `10.10.20.10:8443`. Operations added a rule allowing destination `203.0.113.10:443` at an inspection point positioned after DNAT.

**Question:** why might the rule fail to match?

**Hint:** post-DNAT, that device/chain may see destination `10.10.20.10:8443`. You must verify enforcement placement and exact NAT/filter order; never assume public-IP rules match everywhere.

### Case 5 — Cloud App Compromised, Yet Segmentation Rule Was Accurate

The DB allows TCP/5432 only from the App's security group. One App instance is compromised and the attacker uses that instance's DB credentials.

**Question:** is this evidence that the network rule was useless?

**Hint:** no. The rule fulfilled its role of limiting **which workload group can connect**. The residual risk lay within the authorized workload and app/DB privileges. Enforce per-workload authorization, secret rotation, hardening, audit, and data-access controls.

### Case 6 — Unstable DNS Operation

The Staff subnet is permitted to query the internal resolver on **UDP/53** only. Small queries succeed, while certain cases requiring DNS over TCP fail.

**Question:** how should the policy be updated?

**Hint:** if the resolver and business use require DNS over TCP, add a scoped rule for **TCP/53** alongside UDP/53 for the right source/destination, and check listeners, routes, and DNS policies; never open **Any TCP port** to work around it.

## 16. Pre- and Post-Deployment Rule Review Checklist

- [ ] Business requirement clearly specifies **source → destination → protocol/destination port**.
- [ ] Source is restricted to the tightest appropriate IP/CIDR, zone, workload, or identity.
- [ ] Destination is narrow and uses the exact pre-/post-NAT address seen at the enforcement point.
- [ ] **Source port** and **destination port** are clearly distinguished.
- [ ] TCP/UDP, ICMP/ICMPv6, and both IPv4/IPv6 are covered where used.
- [ ] Verified that the enforcing device/policy actually sits on the traffic path.
- [ ] Confirmed **stateful/stateless** behavior and return-traffic handling.
- [ ] Checked rule order/priority, shadowing, broader rules, and default action.
- [ ] Verified rules cannot be bypassed via intra-VLAN traffic, VPN, peering, or other cloud paths.
- [ ] Checked interaction with host firewalls, security groups, network ACLs, and NetworkPolicy where present.
- [ ] Executed **allowed** and **denied** tests from proper source points.
- [ ] Verified outcomes from at least two angles when needed: client and enforcement-point logs/counters.
- [ ] Evaluated post-network application authorization, TLS/mTLS protection, and secrets.
- [ ] Recorded owner, rationale, review date, exception expiry, logging, and rollback plan.
- [ ] Re-verified after modifying rules, routes, VLANs, VPNs, DNS, or deploying new workloads.

## 17. Conclusion

A rule by **source, destination, and port** concretely expresses an access boundary: **which source may talk to which destination, using which protocol and port**. Rule quality depends on accurate IP/identity sets, enforcement placement, rule priority, stateful/stateless handling, NAT, IPv4/IPv6 coverage, and verification on live networks.

In a secure architecture, L3/L4 rules must coordinate with **network segmentation, 802.1X/NAC, VPNs, DNS policies, firewalls, IDS/IPS, workload/cloud hardening, TLS, and application authentication**. The ultimate objective is retaining only business-necessary paths, backed by clear evidence of both permitted connections and blocked connections.
