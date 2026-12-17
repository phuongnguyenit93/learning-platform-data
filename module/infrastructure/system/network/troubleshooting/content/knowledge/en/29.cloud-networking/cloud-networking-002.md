# Distinguishing a Subnet with an Internet Route from an Externally Accessible Service

An engineer checks a cloud subnet's route table and sees `0.0.0.0/0 → Internet Gateway`. From that, they conclude an API running on a machine in this subnet is "already public, accessible to anyone." In reality, the machine may **not have a public IPv4 address assigned**, its security group may disallow inbound TCP/443, the application may only listen on `127.0.0.1:8443`, or an external load balancer may have no healthy targets. Conversely, an API running **on a VM in a private subnet** can still be accessed by Internet users **via an internet-facing load balancer or public reverse proxy**, even though the VM has no public IP at all.

The key distinction is **routability** versus **service reachability**. The subnet and route table determine which next hops an IP packet can be forwarded to. External access to a service also depends on **a public destination address and entry point, inbound/outbound policies, NAT/load balancers, port mappings, health, DNS, TLS, the application socket, and the return path**. An Internet route **does not automatically make every host in the subnet Internet-reachable**.

This lesson belongs to the **Cloud Networking** chapter, **NETWORK_TROUBLESHOOTING** module: practicing the workflow of identifying symptoms, scope, and observation points, and then using routes, DNS, TCP, TLS, HTTP, and packet/flow logs to **isolate the root cause** instead of altering firewalls, assigning public IPs, or moving VMs between subnets by guesswork.

> **Scope and Safety:** This covers general networking concepts alongside examples from AWS VPC, Azure Virtual Network, and Google Cloud VPC. Resource names, IPv6 capabilities, and administrative commands **vary by platform, region, and version**; confirm the provider's current documentation/definitions before making changes. Public addresses in examples use documentation-reserved blocks `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and IPv6 `2001:db8::/32`; do not use them as live endpoints. Only probe systems you are authorized to test, avoiding network scans or exposing services to the Internet. Flow logs and captures may contain sensitive metadata.

## 1. Learning Objectives and Diagnostic Questions

After this lesson, learners will be able to:

1. Distinguish a **public subnet as defined by a cloud**, a **default route**, a **public IP**, **Internet egress**, and a **service with an inbound path from the Internet**.
2. Trace **Internet client → public endpoint/LB → firewall/policy → backend → reply**, while identifying NAT, proxy, private connectivity, and dual-stack branches.
3. Read route tables, CIDRs, `0.0.0.0/0`, `::/0`, and local/peering/transit/VPN/default next hops under **longest-prefix match**; verify the return direction too.
4. Explain the differences among an **Internet Gateway**, **NAT gateway**, **egress-only Internet Gateway**, **internet-facing load balancer**, **private/internal load balancer**, public IP attached directly to a VM, and an endpoint fronted by CDN/WAF.
5. Cross-check **AWS security groups and network ACLs**, **Azure NSG/UDR**, **Google Cloud VPC firewalls/routes**, host firewalls, policy-as-code, and backend health without swapping semantics across providers.
6. Distinguish **DNS** failures, **missing TCP SYN**, **TCP refused/reset**, **TCP connect timeout**, **TLS name/SNI/CA** errors, **HTTP 403/404/502/503/504**, and application errors.
7. Use probes **from an authorized independent Internet client**, combined with logs, VPC/NSG flow logs, and reachability/configuration analysis to confirm **the exact source–destination–port–protocol–timestamp**.
8. Write an incident report containing hypotheses, falsifying evidence, and a post-change verification plan **without compromising security**.

### Five Questions You Must Answer Before Changing Configuration

- **In what sense is the service intended to be public?** All Internet clients, a set of partner IPs, an allowlisted CDN/WAF, or only VPN/PrivateLink/private endpoints?
- **What entry point do real clients actually call?** The VM's public IPv4/IPv6, a hostname/LB frontend, CDN, API gateway, or a proxy outside the VPC?
- **At which hops are routes and policies enforced?** Subnet, NIC/ENI, LB frontend, target group, VM host, container, Kubernetes Service, or a centralized firewall?
- **What are the real destination port and backend port?** Client TCP/443 may hit LB/443 and then the LB connects to backend TCP/8080—two independent TCP sessions.
- **Where does our verification stop?** DNS resolution, TCP handshake, TLS, HTTP response, backend application, or the full business transaction?

## 2. Three Easily Conflated Concepts: Internet Route, Public Address, Inbound Service

### 2.1. What Does a Default Route Mean?

In a route table, `0.0.0.0/0` (IPv4) or `::/0` (IPv6) is the **default route**, chosen when no more specific prefix matches the destination. For example, on a VPC platform:

~~~text
Destination       Next hop
10.20.0.0/16      local
0.0.0.0/0         igw-example
~~~

A route to an **Internet Gateway (IGW)** is typically a required routing condition for a directly public IPv4 resource in an AWS VPC to communicate with the Internet. By itself, however, it **does not assign a public IP**, **does not create a TCP listener**, and **does not open firewall rules**. In particular, a route table is an **outbound forwarding choice** for packets routed by that table; whether packets from outside are received and answered also depends on endpoints, policies, and connection state.

If a route table contains:

~~~text
Destination       Next hop
10.20.0.0/16      local
10.50.0.0/16      transit-gateway
0.0.0.0/0         nat-gateway
~~~

the subnet can still make **outbound Internet connections via NAT**, yet **has no path for new direct connections from the Internet to private VMs**. Do not call this subnet "public" merely because egress works.

### 2.2. A Public IP Is Not a Public Service

A resource with a public IPv4 or IPv6 address can be a destination to which the Internet sends packets, **if the cloud network and corresponding routes/policies support it**. However:

- Security groups/NSGs/VPC firewalls might not allow inbound TCP/443.
- The OS firewall may drop or reject packets.
- The process may not be listening, may listen on the wrong port, bind only loopback, crash, or not be ready.
- If DNS points to an old public IP, clients call the wrong target even though the VM has a new public IP.
- Return routes, asymmetric routing, firewall appliances, or NetworkPolicies may break the TCP handshake.
- Access may be restricted to a partner source range rather than "anyone on the Internet."

**Having a public IP** is an addressing/control-plane attribute; **service accessibility** is the result of an end-to-end test from the right source to the right port, protocol, and application.

### 2.3. A Public API Does Not Require Backend VMs to Have Public IPs

Common architecture:

~~~mermaid
flowchart LR
    C["Internet client"] --> DNS["Public DNS / CDN / WAF\nif used"]
    DNS --> LB["Internet-facing LB\npublic frontend TCP/443"]
    LB --> T["Private backend target\n10.20.2.25:8080"]
    T --> APP["Application\nHTTP/TLS/DB"]
    APP -. "Response" .-> LB
    LB -. "Response" .-> C
~~~

The backend sits in a private subnet and **has no public IP**, yet the service is exposed externally **through the public LB frontend**. The LB terminating TLS and opening a new connection to the backend is a common pattern; in L4 passthrough/TLS-to-backend modes, the handshake path and source info differ. When troubleshooting, **client→LB** and **LB→backend** are two separate legs requiring separate checks for ports, routes, policies, listeners, and health.

### 2.4. Quick Matrix: Having a Route Does Not Equal Having a Service

| State | Outbound Internet | Inbound from Internet to service | Explanation |
| --- | --- | --- | --- |
| Subnet has IGW route, VM has **no public IP**, no LB | May **not** use IGW for direct IPv4 | No direct public IPv4 endpoint for the VM | IGW route does not auto-assign an IP |
| Subnet routes IGW, VM has public IP, SG closes TCP/443 | Possible | TCP/443 **disallowed by SG** | Addressing and routes do not override policy |
| Subnet routes IGW, VM has public IP, SG allows TCP/443, app not listening | Possible | Cannot serve TCP/443 yet | Still requires socket/listener and host path |
| Private subnet routes NAT egress, VM has no public IP | Typically has NATed outbound | No direct unsolicited inbound via NAT | Outbound NAT gateway differs from frontend LB |
| Private backend behind internet-facing LB | Backend may not need outbound Internet | Can receive **traffic forwarded by LB** | Public endpoint lives on LB, not VM |
| Internal LB with private frontend only | Accessible from routed/permitted private networks | Not directly public to the Internet | DNS name may still resolve in private context |
| Public LB with unhealthy targets | Frontend may be reachable | Actual service may return errors/timeouts | Target health and backend port/path decide |
| IPv6 public address + `::/0` IGW route, inbound policy closed | Depends on route | IPv6 inbound service blocked | IPv6 does not need NAT, still needs policy |

**This table is a logical model**; cloud providers add specific source NAT, frontend/host networking, and forwarding behaviors. Do not copy AWS IGW routing assumptions verbatim onto Azure or Google Cloud, because they define public IPs, subnets, effective routes, and managed NAT differently.

## 3. Verifying Reachability as a Chain of Conditions

To conclude *an Internet client is permitted to access TCP/443 on an API*, at minimum you must verify the chain:

~~~text
Client has the right DNS / endpoint address
    ↓
Public endpoint (IP or LB/CDN/API gateway) exists and is reachable
    ↓
Inbound path/routing to the frontend is valid
    ↓
Perimeter/security policy allows the source CIDR, TCP/443
    ↓
Frontend LB listener / rule / target mapping is active (if present)
    ↓
Backend subnet route / security policy / host firewall is valid
    ↓
Backend process actually listens on expected address, port, and protocol
    ↓
TCP handshake / TLS hostname, CA, SNI, ALPN are valid
    ↓
HTTP/gRPC/application responds properly
    ↓
Return traffic to the client follows a valid path/state
~~~

An earlier layer can `PASS` while a later layer `FAIL`s. For instance, a correct DNS A record **only proves name resolution**; a valid TLS certificate does not prove the HTTP handler has database connectivity.

### 3.1. A Decision Flow from Source to Destination

~~~mermaid
flowchart TD
    A["Internet client cannot reach API"] --> B["Confirm hostname, protocol, port, source IP"]
    B --> C{"What is the real public endpoint?"}
    C -- "VM public IP" --> D["Public IP mapping, subnet route,\nSG/NSG/firewall and return path"]
    C -- "LB/CDN/API gateway" --> E["Public frontend, listener,\nLB rules, targets and health"]
    C -- "Private endpoint" --> F["Not direct Internet inbound;\ncheck VPN/peering/private DNS"]
    D --> G{"TCP handshake to right target?"}
    E --> G
    G -- "No" --> H["Flow logs, route/policy,\nSYN/SYN-ACK/RST and host listener"]
    G -- "Yes" --> I["TLS/SNI/CA/ALPN and HTTP/gRPC logs"]
    H --> J["Test falsifying evidence and fix under approval"]
    I --> J
~~~

**Never use "public subnet" as a substitute for verifying each step.** Additionally, if the organization intentionally allows only partner IPs, "arbitrary Internet clients cannot access it" may be **intended security policy**, not an outage.

## 4. AWS VPC: Public Subnet Is a Route Table Attribute, Not an Application Property

In the standard Amazon VPC model, a **public subnet** is a subnet with a route to an **Internet Gateway** for corresponding Internet traffic (e.g., `0.0.0.0/0 → igw-*`). A subnet without an IGW route—whose outbound traffic goes via a NAT gateway, TGW/VPN, or private route—is typically considered private by design. A subnet name `public-a` or tag `Tier=public` **is not proof**; inspect the route table **actually associated with the subnet**, including the main route table when no explicit association exists.

### 4.1. Common Two-Subnet Topology

~~~text
VPC 10.20.0.0/16
|
|-- Subnet A: 10.20.1.0/24 (public by route table)
|     Route 10.20.0.0/16 → local
|     Route 0.0.0.0/0    → Internet Gateway igw-example
|     Resources: internet-facing LB frontend, NAT gateway, public EC2 if any
|
|-- Subnet B: 10.20.2.0/24 (private application tier)
      Route 10.20.0.0/16 → local
      Route 0.0.0.0/0    → NAT gateway in subnet A (if IPv4 egress needed)
      Resources: EC2/container application 10.20.2.25:8080

Internet user → public LB :443 → private EC2 10.20.2.25:8080
Private EC2 → NAT gateway → IGW → Internet (separate outbound flow)
~~~

This is a simplified **IPv4** example. A NAT gateway and an internet-facing LB may sit in the same public subnets yet serve **different purposes**; outbound NAT egress **does not replace** LB listener/target configuration for inbound traffic. A private backend may not even need a NAT gateway to serve requests via an LB, provided private paths and dependencies work.

### 4.2. When an EC2 Instance Needs Direct Inbound IPv4

Verify all of the following simultaneously:

1. **Public IPv4 or Elastic IP** attached to the exact network interface/instance and not changed during recreation.
2. Route table of the subnet containing the ENI has a route to the **IGW** for Internet destinations, without a more specific route or network control diverting the return path.
3. **Security group ingress** permits the right protocol, destination port, and policy-approved **source CIDR**; `0.0.0.0/0` is not mandatory.
4. Subnet **Network ACL** allows both requests and **reply ephemeral ports** in each direction if NACL is restricted.
5. **Host OS firewall**, application listening on the right local IP/port, and no iptables/nftables/container port mapping interference.
6. **Return path** and TCP state; if routers/appliances/Transit Gateway/VPN are involved, check asymmetry and more specific routes.
7. TLS/HTTP/application layers, once the TCP handshake succeeds.

**An EC2 VPC public IP mapping does not necessarily appear as an address directly assigned in `ip addr` inside the guest.** The cloud maps public IPv4 ↔ private IPv4 at the provider's network layer; do not conclude "AWS lost the public IP" simply because Linux `ip addr` only lists `10.20.1.25`.

### 4.3. Illustrative Read-Only AWS CLI Commands

~~~bash
# Assumes the right profile/region/account and IAM read permissions are granted.
# Confirm caller identity before interpreting results:
aws sts get-caller-identity

# Subnet and actual route table; replace placeholder IDs:
aws ec2 describe-subnets --subnet-ids subnet-EXAMPLE
aws ec2 describe-route-tables \
  --filters Name=association.subnet-id,Values=subnet-EXAMPLE

# If no explicit association exists: check the VPC's main route table.
aws ec2 describe-route-tables \
  --filters Name=vpc-id,Values=vpc-EXAMPLE

# Inspect network interface, public/private IP bindings, SGs:
aws ec2 describe-network-interfaces \
  --network-interface-ids eni-EXAMPLE

aws ec2 describe-security-groups --group-ids sg-EXAMPLE
aws ec2 describe-network-acls \
  --filters Name=association.subnet-id,Values=subnet-EXAMPLE
~~~

The IDs `subnet-EXAMPLE`, `vpc-EXAMPLE`, `eni-EXAMPLE`, `sg-EXAMPLE` **are not valid literal IDs**; replace them with assigned resources. These commands return internal metadata broader than strictly needed; note IAM permissions, account, region, CLI profile, and extract only relevant fields. Filtering route tables by association may **return no separate result** when a subnet uses the **main route table**: that **does not mean the subnet lacks routes**. Check VPC/main associations before concluding.

### 4.4. "Public Subnet" Does Not Guarantee Public Reachability

For example, the same subnet A contains:

~~~text
Resource 1: EC2-frontend
  Private IP 10.20.1.25
  Public IPv4 assigned
  SG ingress TCP/443 from approved client CIDR only
  App listens 10.20.1.25:443
  → Capable of accepting inbound from approved sources; still needs live test

Resource 2: EC2-worker
  Private IP 10.20.1.50
  No public IPv4
  SG no inbound app ports
  → No direct public IPv4 endpoint, even though subnet routes to IGW

Resource 3: Public LB
  Public frontend TCP/443
  Targets backend EC2 at 10.20.2.25:8080
  → Service can be public via LB while backend stays private
~~~

The difference depends on **each resource and each flow**. Never classify all workloads as public based solely on subnet association.

## 5. AWS: Stateful Security Groups vs. Stateless Network ACLs

In a standard VPC, a **security group (SG)** is a stateful filter attached to ENIs/supported resources; a **network ACL (NACL)** is a stateless filtering layer at the subnet boundary with numbered ingress/egress rules. When traffic is blocked, determine **which policy applies at which hop**; never use SG ingress as a substitute for checking NACL replies.

| Characteristic | Security Group | Network ACL |
| --- | --- | --- |
| Typical scope | ENI/instance/LB targets, SG-supported resources | Subnet |
| State | **Stateful**: reply traffic for permitted flows is tracked accordingly | **Stateless**: inbound/outbound must be permitted independently |
| Rules | Allow rules in standard SGs; no explicit deny like NACLs | Allow and deny, evaluated in rule order |
| Source/destination | CIDRs, SG references where applicable | CIDRs and port/protocol per rule |
| Service TCP replies | Usually no separate SG egress rule needed solely to allow replies to an allowed stateful inbound connection | Must inspect **outbound ephemeral destination port** and matching inbound destination port |
| Diagnosis | Which SGs attach to the **exact ENI at the exact layer**? | Which NACL attaches to the subnet; rule order and both directions? |

### 5.1. Example: TCP client:54000 → EC2:443

~~~text
Public client (198.51.100.40:54000)
    → EC2 public endpoint TCP/443

Ingress:
  Source 198.51.100.40:54000 → Destination EC2:443
  SG inbound TCP/443: must allow right source
  NACL inbound TCP/443: must allow if NACL restricts

Reply:
  Source EC2:443 → Destination 198.51.100.40:54000
  SG: stateful handling for established flow
  NACL outbound: must allow TCP destination 54000
~~~

**The client's ephemeral port range is not fixed to 54000.** In production with NAT/proxies/LBs, destination/source ports can change at each hop; compute the exact tuple on **both sides of NAT**. Opening only NACL outbound TCP/443 can still drop replies to the **client ephemeral port**. Conversely, opening all ephemeral ports broadly is not the default fix when policy requires narrow allowlists.

### 5.2. Two Connections When Traversing a Load Balancer

~~~text
Connection A: Internet client:54000 → public LB:443
Connection B: LB/private frontend → backend EC2:8080
~~~

Depending on LB type, health checks, and attributes, the **actual source IP seen by the backend** may be the LB IP or a preserved client IP at L3; `X-Forwarded-For` is an HTTP header subject to trust conditions, not the source IP of the TCP packet. Therefore, backend SGs/NACLs must match the **semantics of the actual LB in use**, rather than blindly writing "allow client public IP to backend:8080" or "always allow LB IP" without verification.

### 5.3. A Correct SG Does Not Mean the Process/Host Is Right

For example, SG allows inbound TCP/443 and NACL permits both request and reply, yet:

~~~bash
# Read-only on an authorized Linux instance:
ss -lnt
ip -4 route get 198.51.100.40
ip -6 route get 2001:db8::40

# Local firewall (when authorized to read):
sudo nft list ruleset
~~~

If the process only listens on `127.0.0.1:443`, packets arriving at the VM's **private interface** will not reach the loopback listener. If the process listens on `0.0.0.0:8443` while the LB target port is `8080`, `Connection refused` or health-check failures occur. Never open SG `0.0.0.0/0` to "fix" a bind/port mismatch.

### 5.4. If Logs Report REJECT, Did NACL/SG Definitely Block It?

VPC Flow Logs (when enabled) can report **ACCEPT/REJECT** per record and network interface/flow over an interval. However, flow logs are **aggregated telemetry** with uncaptured traffic types and coverage/latency limits; `ACCEPT` **does not prove TCP handshake or HTTP request success**, and `REJECT` must be matched to the right ENI, direction, source/destination/ports, timestamp, and semantics. A deny may come from SG or NACL depending on service logging; never identify a specific rule from a single log line without checking the policies.

## 6. NAT Gateway, Internet Gateway, and Egress-Only IPv6: Fundamentally Different

### 6.1. IPv4 NAT Egress Does Not Turn a Private Instance into a Public Server

Example AWS private subnet:

~~~text
Private subnet 10.20.2.0/24:
  10.20.0.0/16 → local
  0.0.0.0/0    → NAT Gateway in public subnet

NAT Gateway:
  Private IP in public subnet
  Public Elastic IP / public mapping for public NAT type
  Public subnet route 0.0.0.0/0 → Internet Gateway

Private VM:
  10.20.2.25, no public IPv4
~~~

The VM can open outbound TCP connections to Internet services; replies for **established outbound flows** map back through NAT. An Internet client **cannot arbitrarily initiate a new inbound TCP connection** directly to the VM via this outbound NAT Gateway. To expose an API to the Internet, consider a **public LB/API Gateway/reverse proxy** frontend with appropriate policies, never treating the NAT Gateway IP as the app's inbound TCP/443 address.

**Private** NAT Gateways and routing to transit/VPN have different semantics; do not equate every NAT device with public Internet egress. Moreover, `0.0.0.0/0 → NAT` only reflects next-hop intent; NAT health, the NAT subnet's route, and policies can still cause outbound failures.

### 6.2. IPv6 Does Not Depend on IPv4 NAT for Internet Connectivity

With a suitable global IPv6 address, the cloud can route IPv6 directly via an Internet Gateway when a `::/0` route is configured, while inbound access still depends on security policies. An **egress-only Internet Gateway** (in the AWS model) allows corresponding outbound IPv6 connections while **preventing unsolicited inbound Internet connections**. Thus:

| IPv6 route/endpoint (AWS model) | Typical behavior |
| --- | --- |
| Instance has IPv6 GUA + `::/0 → IGW` + valid inbound policy | **May** be inbound-reachable on the right IP/port/source; still needs listener |
| Instance has IPv6 GUA + `::/0 → egress-only IGW` | Primarily **egress-only**, not a direct public inbound server |
| Pod/VM only has IPv6 ULA/link-local | Not an Internet-routable v6 address by default |
| Public ALB/NLB with IPv6 frontend | Clients can use v6 to LB; backends can be v4/v6 depending on LB/target config |

**Never assume "IPv6 has no NAT so anyone can get in."** Routes, global addresses, security groups/NACLs, LB frontends, and listeners still govern access. Conversely, inbound IPv6 may be intentionally blocked even when outbound IPv6 works cleanly.

### 6.3. Dual-Stack Changes Observed Results

~~~text
api.example.test:
  A    203.0.113.20
  AAAA 2001:db8:100::20

Client 1: picks IPv4, TCP/443 OK, HTTPS/200
Client 2: picks IPv6, SYN timeout
~~~

This is not a reason to delete the AAAA record by default. Check **IPv6 endpoint ownership**, the `::/0` effective route, v6 SG/NACL CIDRs, LB IPv6 listeners/health, host IPv6 sockets, and the return path. DNS only returns addresses; it does not guarantee both families share equal reachability.

**Fixing IPv6 by disabling ICMPv6 goes in the wrong direction.** For PMTUD and Neighbor Discovery, IPv6 relies on appropriate control messages; blocking ICMPv6 Packet Too Big can stall large TLS/HTTP payloads even when small TCP SYNs succeed.

## 7. Load Balancers: Public Frontend and Private Backend Are Two Separate Paths

A public load balancer may be the application's sole entry point. When clients call `https://api.example.test`, the public endpoint belongs to the **LB/CDN/API Gateway**, not each backend. Therefore, do not inspect only the backend subnet's route table and declare the API "not public" or vice versa.

### 7.1. Five Layers That Must Be Distinguished

| LB Layer | Example | Evidence to inspect |
| --- | --- | --- |
| **Scheme/exposure** | Internet-facing vs. internal/private | Whether LB frontend is designed as public or private-only |
| **Public frontend** | LB DNS/public IPv4, IPv6, or public VIP | DNS target, IP family, frontend subnet/routing |
| **Listener** | TCP/443, HTTPS/443, HTTP/80, or UDP/443 | Protocol, port, certificate, TLS policy, default action |
| **Routing rule/target group** | Host/path → target group → `10.20.2.25:8080` | Rules, target type, target port/protocol, health checks |
| **Backend path** | LB → private ENI/VM/container | Backend SG/NSG/firewall, routes, host listener, return path |

A **healthy listener** does not guarantee healthy target groups. A **healthy target** does not guarantee the rule for the client's hostname/path routes to that target group. At L7, `404` can come from a listener default rule, `403` from WAF/app, and `502/503/504` from the LB/proxy or backend; a status code **does not identify its emitter by itself**.

### 7.2. Example: Public ALB → Private Backend

~~~text
Internet client
  DNS: api.example.test → public internet-facing ALB
  TCP/443 → ALB listener HTTPS/443
  TLS certificate: SAN covers api.example.test
  Rule: Host=api.example.test, Path=/v1/* → target-group-orders

Target group:
  Target 10.20.2.25:8080, health /healthz HTTP/8080
  Target 10.20.3.26:8080, health /healthz HTTP/8080

Private subnets:
  Backend VMs have no public IPv4
  SG/backend policy permits real ALB source → TCP/8080
  App listens 0.0.0.0:8080 and serves /v1/*
~~~

If both backends are unhealthy, the frontend ALB may still accept TLS connections from clients while requests fail to be served properly. **ALB behavior when targets are unhealthy is not a fixed HTTP status**: it depends on state, rules, listeners, provider, and target selection/fail-open handling. Read **LB access logs, target health reason codes, and backend logs** before assuming "every failure returns HTTP 503."

### 7.3. Security Groups on Each Side of the LB

In an architecture with SGs for both LB and backend (AWS model):

~~~text
Client 198.51.100.40 → ALB/443
  ALB SG ingress: allow TCP/443 from approved client CIDR
  ALB SG egress: to backend/8080 per actual policy

ALB → Backend 10.20.2.25:8080
  Backend SG ingress: allow traffic from ALB SG or valid source
  Backend host firewall: TCP/8080 for LB path
  App: LISTEN on right IP/port

Return:
  SG stateful; NACL, routes, LB connection/state must still be valid
~~~

**Do not blindly allow Internet clients `0.0.0.0/0` directly to backend TCP/8080** if the architecture permits only the LB to reach backends. Nor should you substitute the client's public IP for the LB source across every LB type: the observed source address varies across **ALB/NLB, IP targets/instance targets, proxy protocol, and preservation settings**.

### 7.4. HTTPS on the Frontend Does Not Guarantee TLS on the Backend

An LB may:

- **Terminate TLS** at the frontend and use plaintext HTTP to the backend.
- Terminate TLS and **re-encrypt** TLS to the backend.
- **Pass through** L4/TCP TLS directly to the backend without decrypting.

These three modes require different checks: client↔LB cert and SNI, LB↔backend cert/hostname, mTLS policies, HTTP Host/`X-Forwarded-*` headers, health probes, and target protocols. A `certificate verify failed` error can occur **before** the LB contacts the backend or during **upstream TLS**; never blame the subnet route by default.

### 7.5. When the Backend Lacks Outbound Internet

A backend does not need Internet access itself to serve requests via an LB if all application dependencies run over **private networking**. However, if the backend must fetch packages, call OAuth, query public APIs, object storage, or external DNS resolvers outside the VPC, missing NAT/private endpoints/egress routes can cause **the app to return 5xx** even though inbound LB→backend works. Distinguish:

~~~text
Inbound: client → public LB → private backend
Outbound dependency: private backend → NAT/endpoint → external service
~~~

**An inbound business request failure can be caused by an outbound dependency**, yet it should not be fixed by assigning a public IP to the backend. Check request tracing, DNS, and dependency egress flow logs.

## 8. Google Cloud VPC: A Route to Default Internet Gateway Is Not Enough

In Google Cloud, VPCs/subnets and route semantics differ from AWS; the next-hop name **default internet gateway** frequently appears in default routes. Do not borrow AWS's "public subnet" concept to assume **every VM in that Google Cloud subnet has a public IPv4 address**. On GCP, external IPs attached to NICs/VMs, VPC firewall rules, Cloud NAT, Cloud Load Balancing, and organization policies govern the actual path.

### 8.1. A VM with a Default Route but No External IPv4

~~~text
GCP VPC: prod-vpc
Subnet: app-subnet 10.30.2.0/24
Route: 0.0.0.0/0 → default internet gateway (per config)

VM app-1:
  NIC internal IPv4: 10.30.2.25
  No external IPv4
~~~

Simply having this default route **does not create a direct public IPv4 endpoint** for the VM. For a VM without an external IP to call the IPv4 Internet, an appropriately configured **Cloud NAT** or another egress/proxy mechanism per design may be used. Cloud NAT primarily serves egress flows in typical models and **does not automatically act as an inbound TCP/443 frontend** for arbitrary clients.

### 8.2. Public Service via Google Cloud Load Balancing

~~~text
Internet client
  → external Application Load Balancer / public frontend IP
  → URL map / target proxy / backend service
  → VM instance group, NEG, or appropriate backend
  → private application listener / health checks
~~~

The **load balancer's frontend** can be public even when backend VMs have no external IPs. To diagnose, check **frontend IP and forwarding rule**, target proxy/URL map, backend service, backend endpoints/NEG/instance group, health, firewall rules, protocol/port, and application logs. **A default VPC route alone does not prove the cloud LB has a valid forwarding rule or healthy backends.**

Depending on the LB type (proxy vs. passthrough, global/regional, external/internal), the source IP seen by the backend and the datapath differ. Do not write firewall rules based on a source assumption before identifying the exact LB type. Health-check sources, proxies, and firewall priorities/target tags/service accounts must be verified for the actual LB type.

### 8.3. VPC Firewalls Differ from AWS SGs/NACLs

Google Cloud VPC firewall rules have **ingress/egress direction, target scoping, priority, allow/deny**, and may be subject to organization/folder/network-level policies; their semantics do not directly copy AWS security groups. A lower-priority allow rule may be ineffective if a higher-priority rule/policy denies traffic. Default rules also depend on the VPC (e.g., auto-mode/default network vs. custom VPC).

When TCP/443 times out:

1. Confirm the actual external public frontend: VM external IP or LB.
2. Pin down the VPC/subnet, network tags/service accounts, rule priorities, and effective firewall policy.
3. Cross-check external→frontend ports and proxy/health-check→backend ports **per LB type**.
4. Verify routes/firewalls/return paths and process listeners/backend health.
5. Use **VPC Flow Logs / Firewall Rules Logging / Network Intelligence Center Connectivity Tests** when enabled or authorized, accounting for telemetry scope and sampling.

### 8.4. Read-Only GCP CLI Examples

~~~bash
# Check current account/project to avoid reading the wrong project:
gcloud config list

# Commands need PROJECT/ZONE/REGION matching your resources:
gcloud compute networks list
gcloud compute networks subnets list
gcloud compute routes list
gcloud compute firewall-rules list
gcloud compute instances list
~~~

These are **read-only listing commands**; they can be denied by RBAC/IAM and may expose project/rule names if shared broadly. In large projects, filter by the exact VPC, subnet, NIC, region, and direction; do not treat project-wide output as proof a VM uses all listed routes/rules. Some cloud networking features use **policy hierarchies and dynamic routes**, so inspect the workload's **effective routes/policies**, not just the route list.

### 8.5. IPv6 on Google Cloud

IPv6 availability, address scope/type, prefixes, external/internal IPv6, routes, and firewalls depend on the VPC/subnet/VM config, load balancer, and product. Do not infer that a subnet having an IPv6 range gives every VM an **Internet-routable IPv6 listener**. Separate the LB/VM's **public IPv6 endpoint** from IPv6-only internal networking and verify DNS AAAA + firewall + response path for each family.

## 9. Azure Virtual Network: Internet Access, Public IP, NSG, and UDR Are Distinct Layers

In Azure, VNets/subnets have default/effective system routes and may include **user-defined routes (UDRs)**, virtual appliances, NAT Gateway, and load-balancing/gateway services. Calling an Azure subnet "public" under the AWS IGW definition is inaccurate: you must examine **Public IP resource associations**, **NSGs**, **actual NIC/subnet effective routes**, **load balancer/Application Gateway frontends**, and cloud policies.

### 9.1. Private VM + NAT Gateway Does Not Automatically Grant Inbound Internet

~~~text
Azure VNet: 10.40.0.0/16
App subnet: 10.40.2.0/24
VM app-1:
  Private IP 10.40.2.25
  No Public IP association

Subnet:
  NAT Gateway attached for outbound (typical IPv4 model)

Result:
  VM can have outbound Internet via NAT depending on routes/policies
  Internet clients have no direct public frontend to VM:443
~~~

An NSG inbound allow for TCP/443 on a subnet or NIC **does not assign a Public IP** and creates no listener. Conversely, a NAT Gateway association **is not an inbound load balancer**. Outbound behavior in Azure also depends on effective UDRs, firewall/security policies, and how the platform performs SNAT; never attribute all outward connections to NAT Gateway before checking actual routes.

### 9.2. Public Endpoints Can Be Load Balancers, Application Gateways, or Front Door

In Azure, an Internet-facing application may use:

- **Public IP attached to NIC/VM**: directly reachable when routes, NSGs, and host listeners allow.
- **Azure Load Balancer public frontend**: L4 forwarding rules, backend pool, health probes, NSGs, and host ports.
- **Application Gateway**: L7 listeners, HTTP settings, host/path rules, backend pools/health, and TLS.
- **Azure Front Door or edge services**: public DNS/edge frontend forwarding to origins over configured paths; origins may be private depending on features.
- **Private Link/private endpoint**: serves private connectivity, **not a public Internet endpoint merely because it has a DNS name**.

An investigation must ask **which resource's address** the client is calling. A completely private VM can sit behind a public LB backend pool; a VM with a Public IP does not become a public HTTP server if NSGs or the app block it.

### 9.3. Stateful NSGs, UDRs, and Effective Routes

Azure **Network Security Groups (NSGs)** are stateful, with inbound/outbound security rules, priorities, and default rules. NSGs can attach to subnets and NICs with combined effect; **an allow in one NSG does not override a deny in another NSG or policy layer**. UDRs can steer traffic to a **virtual appliance/firewall, VPN gateway, or other hop** depending on next-hop type; in that case the Internet path is not simply the "system default Internet route."

Example:

~~~text
VM app-1 internal IP: 10.40.2.25
NSG allow TCP/443 from 198.51.100.40/32
NIC has NO Public IP, no public LB frontend

=> Policy allow is only one condition.
   There is no direct inbound public endpoint from the Internet.
~~~

Another example:

~~~text
Public Application Gateway IP: 203.0.113.20
Listener HTTPS/443 valid
Backend VM app-1 10.40.2.25:8080
Backend health = Unhealthy

=> Client reaches frontend, but service is not served properly.
   Check health probe, host listener, backend NSG, UDR, and TLS/HTTP settings.
~~~

### 9.4. Read-Only Azure CLI Examples

~~~bash
# Confirm tenant/subscription/account:
az account show

# List VNets/subnets, NICs, Public IPs, and Load Balancers:
az network vnet list --output table
az network nic list --output table
az network public-ip list --output table
az network lb list --output table
az network application-gateway list --output table

# Read effective routes of a NIC after replacing group/NIC names:
az network nic show-effective-route-table \
  --resource-group rg-example --name nic-example
~~~

`rg-example` and `nic-example` are placeholders—**do not run them literally**. Effective routes in Azure may require the VM/NIC to be in an appropriate state, RBAC/Network Watcher, and resource support, so a tool/permission error does not prove routes are absent. Alongside effective routes, check **effective security rules/NSG, Connection troubleshoot/Network Watcher flow logs** when authorized and supported.

### 9.5. Azure IPv4/IPv6 Cannot Be Inferred from an IPv4 Route

A VM/LB may be dual-stack, IPv4-only, or use different IPv6 endpoint types. For IPv6, verify the **actual Public IPv6/IPv6 frontend**, DNS AAAA, v6 NSG/security policies, IPv6 routes, and whether the listener binds `[::]:443` or the proper v6 address. Default IPv4 outbound or an IPv4 NAT Gateway **does not prove** IPv6 inbound/outbound works. Do not apply `0.0.0.0/0` rules to IPv6 connectivity because that is an **IPv4 CIDR**.

## 10. Longest-Prefix Match, Effective Routes, and Return Paths

A route table is not a list picked at random. In IP routing, among matching routes, the **most specific prefix (longest-prefix match)** normally takes precedence first, followed by metric/priority or platform-specific mechanisms for equal routes. That means seeing `0.0.0.0/0 → IGW` **is not enough** to conclude traffic to every destination actually uses the IGW.

### 10.1. Example: A More Specific Route Beats Default

~~~text
Subnet route table (illustrative):
10.20.0.0/16       → local
198.51.100.0/24    → firewall-appliance
0.0.0.0/0          → Internet Gateway

Partner client: 198.51.100.40
~~~

Replies to `198.51.100.40` match **`198.51.100.0/24`** before `0.0.0.0/0`, so under the example's routing assumptions the return path goes **through the firewall appliance**, not the default IGW. If the appliance lacks a route/state or drops packets, the client can experience a TCP connect timeout even though the VM has a public IP and inbound allow.

**Do not assume all cloud route tables evaluate order/priority like Linux OS routing**; local/system routes, SDN encapsulation/policies, and managed resources exist. Separate configured route tables from **effective routes** on the real NIC/subnet/endpoint and verify how the platform selects the next hop.

### 10.2. The Return Path Must Be Valid

A TCP connection requires bidirectional exchange:

~~~text
Inbound:
  Client 198.51.100.40:54000 → Public Endpoint 203.0.113.20:443

Return:
  Public Endpoint 203.0.113.20:443 → Client 198.51.100.40:54000
~~~

If requests enter through LB/firewall A while replies exit through firewall B, the two devices may **not share state/conntrack**, causing drops or lost NAT translations. With managed cloud LBs, **observed addresses and return paths** may differ due to proxying or frontend SNAT; read datapath/provider-specific semantics before comparing both directions.

### 10.3. CIDRs and Source Addresses Change After NAT/LB

| Hop | Example 5-tuple | Policy to check |
| --- | --- | --- |
| Client → public LB | `198.51.100.40:54000 → 203.0.113.20:443/TCP` | Public listener, ingress source allowlist |
| LB proxy → private backend | `10.20.1.15:46000 → 10.20.2.25:8080/TCP` | Backend rules for **actual LB source** and backend port |
| Backend → LB reply | `10.20.2.25:8080 → 10.20.1.15:46000/TCP` | Backend egress/return state, NACL ephemeral |
| LB → client reply | `203.0.113.20:443 → 198.51.100.40:54000/TCP` | Frontend response path |

This is a **proxy LB illustration**, not a guarantee every ALB/NLB or GCP/Azure LB uses identical tuples. With source preservation or passthrough LBs, the backend source address may be the original client IP. If partner-CIDR inbound allowlisting is required, confirm whether policy is enforced **at the frontend or backend**, and avoid treating HTTP `X-Forwarded-For` as trusted data unless the header is strictly controlled.

### 10.4. Routes to VPC Peering/Transit/VPN Are Not Equivalent to the Internet

A subnet may use routes like:

~~~text
10.20.0.0/16 → local
10.70.0.0/16 → VPC peering / transit / private VPN
0.0.0.0/0    → corporate firewall via private transit
~~~

This path may provide **private connectivity to the corporate network** and Internet egress through a centralized firewall if designed to do so. However, you cannot look at the route and call the VM "direct Internet-facing." A service reachable from customer VPNs yet **unreachable from Internet clients without VPN** is working as designed for private access.

### 10.5. Network Confusion from CIDR Overlap

If a cloud subnet is `10.20.0.0/16` while an on-prem system also advertises `10.20.0.0/16` over VPN, routing may prefer the local route or conflict, causing timeouts from external networks. In another case, private DNS returns `10.20.2.25` to an Internet client that has no route to private CIDRs.

**Checks:** real DNS answers at the client, effective routes at source/destination, CIDR ownership, NAT/peering/Transit Gateway and policies, and packet captures/flow logs. Never change CIDRs or apply new default routes in production before understanding all dependent workloads.

## 11. Public/Private DNS and IPv4/IPv6: Correct Name Resolution Does Not Guarantee an Open Service

APIs are usually called by hostname. DNS resolves **hostname → address**, without checking routes, policies, listeners, LB target health, or TLS identity. Clouds can host **public DNS zones and private DNS zones** for the same hostname returning different addresses (split-horizon).

### 11.1. Split DNS Example

~~~text
Name: api.example.test

On internal VPC resolver:
  A → 10.20.2.25

On external public resolver:
  A → 203.0.113.20 (public LB)

Both answers can be correct simultaneously by design.
~~~

If an engineer runs `dig api.example.test` from a VM inside the VPC and sees a private IP, **that cannot be used as proof public DNS is wrong**. Query from an **external client/resolver outside the boundary** or the proper public authoritative zone, recording resolver IP, TTL, caching, source network, and record type.

### 11.2. DNS Observation Commands

~~~bash
# On an authorized client, query A/AAAA and CNAME if any:
dig +time=2 +tries=1 A api.example.test
dig +time=2 +tries=1 AAAA api.example.test
dig +time=2 +tries=1 CNAME api.example.test

# Record actual resolver and test environment:
cat /etc/resolv.conf

# If dig is unavailable:
getent ahosts api.example.test
~~~

`api.example.test` is an illustrative domain, not a live API. `getent ahosts` follows NSS/libc behavior (and may return duplicate lines) and does not fully replace an explicit DNS A/AAAA query. If a proxy is used, the client may **not resolve or connect directly** to the URL's IP; record proxy/environment settings.

### 11.3. DNS A/AAAA Creates Two Independent Paths

~~~text
Public DNS A:      203.0.113.20
Public DNS AAAA:   2001:db8:100::20

Client IPv4 → IPv4 frontend → backend: OK
Client IPv6 → IPv6 frontend → backend: TCP timeout
~~~

A dual-stack application may try IPv6 first or race IPv4/IPv6 depending on libraries and OS. Therefore "it works on my machine" does not refute v6 failures on other clients. Check **public IPv6 frontend, IPv6 effective routes, v6 SG/NSG/firewall, LB rules/listeners, target health/translation, and ICMPv6 PMTUD** separately.

If a cloud LB has a public IPv6 frontend while backends are IPv4-only, that **may be a supported configuration depending on LB type**; do not assume frontend and backend must use the same IP family. Check the product type/target-group family before changing anything.

### 11.4. DNS TTL and IP/Endpoint Lifecycle

A VM's public IP can change upon instance recreation if no static addressing mechanism is used; LB/frontend DNS can also rotate addresses per provider behavior. DNS TTL, local/resolver caches, and client connection pooling can leave some clients targeting old IPs. When a service "only fails after deploy," compare:

- A/AAAA/CNAME records in public/private zones.
- Current live public IPs/frontends/LB listeners immediately after rollout.
- TTL and resolver caches on failing clients.
- Client connection destination IPs in tcpdump/connection logs.
- Whether a proxy/CDN/WAF alters the endpoint or TLS host header.

**Do not lower TTLs or edit DNS records right away** without proving clients are targeting stale IPs. DNS changes have global scope and can slow recovery across distributed caches.

## 12. Separating TCP, TLS, and HTTP to Avoid Calling Every Failure a "Network Block"

An HTTPS request progresses through stages:

~~~text
DNS → TCP SYN/SYN-ACK/ACK → TLS ClientHello/ServerHello/certificate
    → HTTP request → LB/backend handling → HTTP/gRPC response
~~~

With HTTP/3/QUIC, transport runs over UDP with a different handshake from TCP; do not use TCP SYN checks as proof for QUIC/UDP.

### 12.1. Client Observations and Diagnostic Direction

| Observation | What is already proven | What to check next |
| --- | --- | --- |
| `NXDOMAIN`/no DNS record | Resolver does not supply the name for that query | Public/private zones, name typo, DNS delegation, resolver |
| DNS returns private `10.x` on Internet client | Resolver returns private target | Split DNS/policy, client VPN, and intended exposure |
| TCP connect timeout | TCP handshake did not complete from client's view | Endpoint IP, route/SG/NACL/NSG, listener, SYN/return path |
| TCP `Connection refused` | Client received refusal from an endpoint/middlebox | Listener/port, RST origin, reject rules, LB target |
| TCP established but TLS name mismatch | Transport connected, TLS identity mismatches requested name | SNI/SAN, cert/CA, endpoint/LB listener |
| TLS handshake timeout/alert | Failure during TLS stage or path | TLS logs, protocol/cipher/cert/ALPN, packet size/PMTU |
| HTTP `403` | Some component returned an HTTP denial | WAF, auth, application, LB rules; not a pure TCP drop |
| HTTP `404` | HTTP response received, route/path/host may mismatch | Host header, path rule, backend route |
| HTTP `502` | Gateway/proxy reports upstream error per its semantics | Target connection/TLS/protocol/backend log |
| HTTP `503` | L7 component unavailable to serve at that moment | Health, no backend, capacity, routing, application |
| HTTP `504` | Gateway timed out waiting on upstream per config | App duration, proxy timeouts, network between proxy/backend |
| HTTP `200` with business error | Transport and route delivered a response | App payload, dependencies, DB, and request trace |

**Status codes do not identify the sender without logs**: HTTP 403 can come from WAF, API gateway, or app; 502/503/504 can come from proxy LB or backend. Inspect response headers cautiously alongside access logs, request IDs, metrics, and the emitting component.

### 12.2. Testing from an Authorized External Client

~~~bash
# From an authorized external network outside the boundary (not the backend VM itself):
curl -v -4 --connect-timeout 3 --max-time 12 \
  https://api.example.test/health

# Check IPv6 separately if public DNS has AAAA and the client has a v6 path:
curl -v -6 --connect-timeout 3 --max-time 12 \
  https://api.example.test/health

# To test a specific public frontend IP while preserving SNI/Host:
curl -v --connect-timeout 3 --max-time 12 \
  --resolve api.example.test:443:203.0.113.20 \
  https://api.example.test/health
~~~

These URLs/IPs **demonstrate tool usage only** and are not real targets. `--resolve` tests a specific IP while the URL hostname still supplies HTTP Host/SNI/TLS hostname verification; do not use `-k`/`--insecure` to mask certificate failures. `--max-time` is **the client tool's own timeout threshold**, not an LB or network timer. If the environment uses a proxy, inspect `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY`, as `curl` may connect to the proxy instead of the target IP.

### 12.3. Checking the Listener on the Exact Backend

On an authorized Linux VM:

~~~bash
ss -lnt
ss -nto
ip -4 route get 198.51.100.40
ip -6 route get 2001:db8::40

# If containerized, also verify corresponding port/namespace mappings.
~~~

`ss -lnt` shows listening processes/sockets (addresses/ports depending on privileges), without proving LB target mapping, SGs/NACLs, or TCP reachability. `127.0.0.1:8080` is the **loopback of the application's namespace**, not a listener on the ENI's private IP. A server listening on `0.0.0.0:8080` can serve the private interface, provided firewalls and LB target ports also align.

### 12.4. TCP Connect Success Does Not Prove HTTP/TLS Success

Example:

~~~text
Client → LB TCP/443: SYN/SYN-ACK/ACK OK
Client → LB TLS: Certificate SAN lacks api.example.test
Outcome: TLS verify failed
~~~

Do not edit subnet routes or SGs once TCP to the right LB frontend is confirmed and the actual error is TLS identity. Conversely:

~~~text
Client → LB HTTPS/443: TLS OK
LB → backend private: SYN retransmits, target Unhealthy
Outcome: 5xx/timeout (depends on LB/controller)
~~~

Here, client-side connection success **does not rule out** subnet policy/route or listener errors on the LB→backend leg. You need **LB target health and backend flow evidence**, not just client-side `curl`.

## 13. Flow Logs, Reachability Analyzers, and Packet Captures: Reading Evidence Scope Properly

Clouds offer two complementary tool groups:

- **Configuration and expected-reachability analysis:** based on route tables, SG/NSG/VPC firewalls, LBs, ENIs, and policies. Results show **whether configuration forms a valid path under the tool's model**, not real packet/HTTP testing.
- **Observed traffic telemetry:** flow logs, firewall logs, LB access/health logs, host captures, and application traces. These reflect real traffic at covered points/times, though they may be **sampled, aggregated, delayed, or incomplete**.

### 13.1. Provider Tool Matrix (Verify Current Details Before Use)

| Platform | Config/path check | Supporting telemetry | Key limitations |
| --- | --- | --- | --- |
| **AWS** | VPC Reachability Analyzer; route table/SG/NACL/ENI descriptions | VPC Flow Logs, LB access logs/target health, CloudWatch metrics, host pcap | Reachability Analyzer is not an active ping/TCP test; Flow Logs omit HTTP payloads and may not capture all packets |
| **Google Cloud** | Network Intelligence Center Connectivity Tests, effective route/firewall/policy views | VPC Flow Logs, Firewall Rules Logging, LB logs/health, host capture | Analysis carries model assumptions/coverage; flow logs involve sampling/aggregation |
| **Azure** | Network Watcher connection troubleshoot/IP flow verify/effective route/security views where supported | VNet/NSG flow logs per product/region, LB/Application Gateway/Firewall diagnostics, VM capture | Names/log support evolve; effective rules do not equal live TCP/HTTP |

**Do not enable VPC-wide flow logging, full packet capture, or access PII-containing logs** without authorization: these changes carry cost, retention, and security implications. If logs were never enabled, never claim "there is no REJECT in the logs so the firewall allows it."

### 13.2. How Much Does One Flow Record Prove?

Simplified example:

~~~text
time=10:00:12Z
interface=eni-example
src=198.51.100.40:54000
dst=10.20.1.25:443
protocol=TCP
action=ACCEPT
packets=5 bytes=360
~~~

**Assuming source, destination, and actual sampling match**, an `ACCEPT` record shows matching traffic was logged at that point/direction/filter; it **does not prove** TCP SYN-ACK reached the client, TLS succeeded, or HTTP 200 returned. Host firewalls, application listeners, response paths, or proxy layers may still fail.

Another example:

~~~text
interface=eni-backend
src=10.20.1.15:46000
dst=10.20.2.25:8080
action=REJECT
~~~

Here, inspect the **backend ENI, SG/NACL/policy for the LB→backend flow**. Do not conclude Internet clients are blocked at the frontend from a backend deny record, and do not guess which rule denied it without checking effective rules.

### 13.3. Correlating Flow Logs with 5-Tuples and Transformations

A solid investigation records:

~~~text
Timestamp + timezone / aggregation window:
Cloud account/project/subscription, region, VPC/VNet, subnet, ENI/NIC:
Direction (ingress/egress), action/decision, log source:
Source IP:port, destination IP:port, transport protocol:
Client public tuple before LB/NAT:
Backend tuple after proxy/NAT:
Service/LB listener, target group/backend, health state:
Packet counts, byte counts, log sampling/coverage if known:
~~~

**Tuples after an LB do not necessarily match tuples before the LB.** Especially when an L7 reverse proxy opens a second TCP connection, you cannot link both flows by comparing exact source IP:port. Use request IDs/trace IDs, LB access logs, backend logs, timestamps, and routing/LB decisions.

### 13.4. VM Captures and What They Miss

On an authorized Linux VM/instance and exact interface:

~~~bash
# Example public client source and backend listener:
sudo tcpdump -ni eth0 -s 160 -c 100 \
  'host 198.51.100.40 and tcp port 443'

# If the VM is a private backend proxied by an LB on TCP/8080, filter by
# the actual LB/backend-side source tuple rather than the public client IP:
sudo tcpdump -ni eth0 -s 160 -c 100 \
  'tcp port 8080'

# View counters only without changing interface config:
ip -s link show dev eth0
ss -lnt
~~~

**On AWS EC2 with public IPv4, the guest sees the private IP on ingress packets** after provider mapping; setting a BPF filter `dst host 203.0.113.20` inside the guest and seeing zero packets **does not prove public traffic never arrived**. With a public LB/frontend, backend captures typically see the **LB/backend-side connection** rather than the raw client→public LB TCP SYN. Confirm capture vantage and NAT semantics first.

Further limits: `tcpdump` requires privileges, adds load, can drop packets, and NIC offloads (GRO/GSO/TSO/checksum) make segment sizes differ from the wire. Captures truncated with `-s 160` usually keep only initial headers and are **insufficient** for inspecting full TLS extensions/HTTP payloads; keep scope narrow and redact sensitive data.

### 13.5. Traceroute and ICMP Do Not Prove a Port Is Open

~~~bash
# Only on authorized networks/targets with bounded rate/time:
traceroute -n 203.0.113.20

# If using TCP mode where supported, verify syntax:
# Avoid concluding TCP/443 is blocked from '*' hops.
~~~

Cloud routers, LBs, and appliances may **not emit TTL Exceeded or ICMP Echo** even while forwarding TCP normally. An unresponsive traceroute hop does not mean a broken link; blocked ICMP Echo does not prove HTTPS/443 is blocked. Prefer **bounded connections to the actual port and logs**; traceroute provides supplemental context only.

## 14. 14-Step Diagnostic Workflow from Exact Source and Timestamp

1. **Define the symptom:** Who cannot connect, via which URL/IP/port, verbatim error, timestamp, and SLA; is it one client/ISP/region, IPv6-only, or everyone?
2. **Verify access contract:** Is the API meant to be public to all Internet clients, partner CIDRs, or private VPN/PrivateLink? Avoid treating an intentional deny as a bug.
3. **Lock down resources and cloud scope:** AWS account/region/VPC/ENI, GCP project/region/VPC/VM/LB, Azure subscription/resource group/VNet/NIC/LB; avoid reading staging instead of prod.
4. **Pick the right external vantage:** A real or synthetic client **outside the boundary** and in the allowlist—never use a VM inside the same VPC as a stand-in for an Internet test.
5. **Inspect public/private DNS:** A/AAAA/CNAME, resolver, returned IP, TTL; compare against live LB/frontend/VM IPs. Separate split-horizon views.
6. **Identify the actual frontend:** VM public IP or public LB/CDN/API gateway; public/internal scheme, TCP/UDP listener port, and certificate if HTTPS.
7. **Inspect effective routes/CIDRs:** subnet/NIC routes, default hop, more-specific routes, NAT/transit/VPN/IGW, and return path; check v4 and v6 separately.
8. **Inspect perimeter policies:** ingress source CIDR, destination port/protocol, SG/NACL/NSG/VPC firewall priority, LB security policy/WAF, and cloud firewalls.
9. **If behind an LB, check LB→backend:** target group/service/backend pool, actual IP/port/protocol, health probes, backend SG/NSG, and listener.
10. **Check host/container/process:** `ss`, host firewall, bind IP, Kubernetes Service/Ingress or Docker port publishing if used; startup/health logs.
11. **Run layered probes:** DNS → TCP/UDP connect → TLS identity → HTTP/gRPC request from the right source network; compare IPv4/IPv6 when dual-stack.
12. **Read telemetry for the exact tuple:** flow logs, LB access logs, VPC/NSG firewall logging, host packet captures, and app logs over the same timeline.
13. **Check falsifying hypotheses:** route overrides by CIDR, different backend selected, cached DNS IP, healthy LB listener with unhealthy targets, app dependency timeout, return-path asymmetry.
14. **Change only under approval:** propose a targeted change with owner, blast radius, and rollback; re-measure **from the exact external client/source CIDR, public endpoint, TCP/TLS/HTTP, error rate, and p95/p99**.

### 14.1. Per-Hop Decision Checklist

| Question | PASS evidence | If FAIL |
| --- | --- | --- |
| Does the client target the right public endpoint? | External DNS returns expected IP/frontend | Check public/private zones, stale records/proxy |
| Does the public frontend exist? | LB/VM Public IP/listener metadata valid at incident time | Check resource associations/lifecycle |
| Are route and return path valid? | Effective routes traverse right next hops; no more-specific surprises | Check IGW/transit/VPN/NAT, asymmetric paths |
| Does policy allow the right source/port? | Effective SG/NACL/NSG/firewall matches without higher-priority deny | Check ingress/egress and ephemeral replies |
| Is the LB target healthy? | Exact backend IP:port/protocol passes health check | Check probe path/Host, source policy, app bind |
| Is the backend socket right? | Listener binds right private IP/`0.0.0.0` and port | App startup/config/container/host firewall |
| Does TCP handshake succeed from client? | SYN/SYN-ACK/ACK or connect success | Two-sided flows/captures |
| Is TLS identity valid? | Cert SAN/SNI/CA/ALPN match | Certificate/hostname/proxy configuration |
| Does HTTP/gRPC transaction succeed? | Expected status/content/latency, request ID logged | App, upstream dependencies, retries/timeouts |

Do not jump straight to `tcpdump` if the problem is clearly **no public DNS record**; do not stop at DNS if `curl` already connected via TCP and received `503` from unhealthy targets.

### 14.2. Classifying Errors by Scope/Spread

- **Only one public client source cannot connect:** CIDR allowlist, ASN/geo/WAF, client proxy/VPN, IPv6 address, DNS cache/ISP routing.
- **All Internet clients cannot connect:** public endpoint/lifecycle, listener, SG/NSG/routing, LB health, or upstream outage; inspect layer by layer.
- **Clients inside VPC connect, Internet cannot:** private endpoint, public frontend, internet-facing scheme, source CIDR/return path, split DNS, or NAT/hairpin differences.
- **Internet inbound works, private backend cannot call external APIs:** outbound NAT/egress-only route, DNS resolver, dependency firewall, source NAT/policy; this is **a separate path**.
- **Only IPv6 fails:** AAAA/v6 frontend, `::/0` route, v6 SG/NSG CIDRs, ICMPv6 PMTUD, and v6 listeners.
- **Only large requests fail:** MTU/PMTUD, TCP retransmits, HTTP body limits/LB idle timeout, backend CPU or app; do not blame routing purely for size-dependent failures.

## 15. Twelve Typical Diagnostic Scenarios

### Case A — AWS Public Subnet Has IGW Route, EC2 Lacks Public IPv4

**Hypothetical symptom:** VM `app-1` in subnet `public-a` has route `0.0.0.0/0 → igw-...`. From another EC2 in the VPC, `10.20.1.25:443` works; from the Internet, `api.example.test` times out. The engineer concludes the IGW is broken.

**Facts:**

~~~text
Subnet route: 0.0.0.0/0 → IGW (present)
EC2 private IPv4: 10.20.1.25
EC2 public IPv4 / EIP: NONE
Internal client → 10.20.1.25:443: TCP OK
Public client → VM's public endpoint: undetermined
~~~

**Isolation:** There is **no direct public IPv4 endpoint** on the VM despite the subnet's IGW route. If DNS points to another public IP, verify ownership; if DNS returns `10.20.1.25`, Internet clients normally have no private route to it. Check architectural intent: should an **internet-facing LB** front the private backend, or is the VM approved for a public IP? **Do not self-assign an EIP and open SGs** to fix it, as that can violate security architecture.

### Case B — SG Allows TCP/443, Application Listens Only on Loopback

**Symptom:** EC2 has a public IPv4, IGW route, and SG ingress TCP/443 from the partner CIDR. Flow logs show no clear deny; client gets TCP refused. `ss -lnt` on the instance shows:

~~~text
LISTEN 0 128 127.0.0.1:443 0.0.0.0:*
~~~

**Isolation:** The process binds **only the guest loopback**. Public inbound traffic mapped by the provider onto the private interface is not served by a loopback socket. Verify the host firewall and the source of the TCP RST if confirmation is needed. Change the listen scope only if required: binding `0.0.0.0:443` widens exposure and must retain allowlist/host controls.

### Case C — Outbound NAT Gateway Works, Private API Mistakenly Called as Public

**Symptom:** A private EC2 can `curl` the Internet, so ops tries using the NAT gateway's Elastic IP as the inbound API address `https://NAT-IP:443`.

**Facts:** Private subnet route `0.0.0.0/0 → NAT`; VM has no public IP; no public LB/inbound port forwarding exists by design.

**Isolation:** Outbound NAT gateway serves **outbound flows and replies**. It does not expose arbitrary inbound TCP/443 to the VM. Passing an outbound test **proves nothing about inbound service exposure**. Identify a dedicated public frontend or keep the API private if required; never put the NAT IP into public DNS as if it were an LB.

### Case D — Public ALB Listener Works, Backend Target Port Is Wrong

**Symptom:** Public DNS points to an internet-facing ALB and the TLS certificate for `api.example.test` is valid, yet clients get HTTP 5xx. The ALB TCP/443 listener and host/path rule exist.

~~~text
ALB HTTPS listener: 443
Target group: HTTP target port 8080
Backend listener: 0.0.0.0:9090
Target health: Unhealthy (backend connection/probe failed)
~~~

**Isolation:** The public frontend path works up to the ALB; **backend port/listener mismatch** explains the unhealthy targets. Do not touch IGW or DNS; inspect target port, listener, health probe path/protocol, and backend SG inbound from ALB. Change the target or app port only according to the approved deployment contract.

### Case E — AWS NACL Blocks Reply Ephemeral Ports

**Symptom:** EC2 has a public IP and SG allows inbound TCP/443 from `198.51.100.40/32`; capture on the VM shows SYN arriving and SYN-ACK sent, yet the external client never establishes TCP.

~~~text
Client src port:     54000
Server dst port:       443
NACL inbound:       allow TCP destination 443
NACL outbound:      allow only TCP destination 443
Expected SYN-ACK:   server:443 → client:54000
~~~

**Isolation:** Stateless NACLs require an outbound rule matching **destination ephemeral 54000** (and the actual port range), whereas stateful SGs already permit replies. To attribute this to the NACL, verify rule priority, exact subnet association, and flow/capture/REJECT records; a firewall/appliance on the return path can also drop it. **Do not open `0.0.0.0/0` on all ports** as a reflex.

### Case F — Split DNS: Internal VM Sees Private API, Internet Client Sees Public LB

**Symptom:** Running `curl api.example.test` from a VM inside the VPC returns HTTP 200. Internet users still time out. The engineer says "the service is fine because the VM can curl it."

~~~text
Internal DNS A api.example.test: 10.20.2.25
Public DNS A api.example.test:   203.0.113.20
Internal VM curl → private backend: HTTP/200
Internet client → public LB frontend: timeout
~~~

**Isolation:** The two tests traverse **two different paths**. The internal test skips the public LB listener, public source allowlists/WAF, external DNS, and target rules. Probe from an authorized external source against the **public IP**, preserving the TLS hostname, and check LB logs/health. Do not alter the private backend for a public frontend fault.

### Case G — Source Allowlist Working per Policy After User Changes Public Egress IP

**Symptom:** An API serves only allowlisted partner CIDRs. The partner changes its ISP/VPN egress and now gets connect timeouts or WAF 403. Clients on old allowlisted IPs still connect.

**Isolation:** The client source IP **seen by the frontend** may be a NAT/proxy/VPN public address rather than the user's LAN address. Record the observed source in LB/WAF logs from the authorized user and compare against the active allowlist. If policy is denying correctly, this may **not be a cloud route outage**. Update the CIDR only after source verification and approval; never change it to `0.0.0.0/0`.

### Case H — More-Specific Route Steers Replies Through Another Firewall

**Symptom:** EC2 public IP and SG are right, and SYN reaches the VM. SYN-ACK never reaches the client. The route table has a default IGW plus `198.51.100.0/24 → firewall appliance`; client IP is `198.51.100.40`.

**Explanation:** Longest-prefix match selects **/24** over **/0** for the reply. The appliance may lack state/rules/NAT or a return path, dropping replies; run route analysis and captures on the appliance as authorized. **Do not delete the /24 route** just to test, as it may serve a mandatory partner route.

### Case I — GCP VM Has Default Internet Gateway Route but No External IP

**Symptom:** In GCP, a VM in a VPC has a default route with next hop default internet gateway, yet has no external IPv4 assigned. The on-call engineer assumes the VM already exposes TCP/443 to the Internet. Private-IP connections inside the VPC succeed.

**Explanation:** **A default route does not assign an external IP**; the VM lacks a direct public IPv4 endpoint. If the VM only needs outbound access, Cloud NAT or an egress proxy may fit; if it needs inbound, use a public LB/frontend or Public IP per design. Inspect VPC firewall priorities/targets and external frontend ownership rather than copying AWS IGW architecture onto GCP.

### Case J — Azure Public Application Gateway with Unhealthy Backends Due to NSG/UDR

**Symptom:** An Azure Application Gateway has a Public IP, HTTPS listener, and valid certificate. Backend VMs are all private. Gateway diagnostics mark backends unhealthy and health probes time out.

**Hypotheses:** Backend subnet/NIC NSGs disallow probe/backend traffic, a UDR steers traffic through a stateless/unsynchronized firewall, the app port/path is wrong, or the server is not listening. "Unhealthy" alone is insufficient to blame NSGs; check **health probe protocol/path/port**, effective routes/security rules, gateway logs, host listeners, and return path. The existence of a gateway Public IP does not prove HTTP is being served.

### Case K — IPv4 Public Works, IPv6 Public Fails Due to Separate Policy

**Symptom:** Public DNS has both A and AAAA; `curl -4` from an external client gets 200, while `curl -6` hits connect timeout. The LB or VM declares an IPv6 frontend, yet the v6 inbound firewall lacks a TCP/443 rule, or `::/0` routes via an egress-only/non-inbound next hop.

**Isolation:** Test both IP families separately, verify public IPv6 ownership/frontends, v6 routes, `::/0` policy, IPv6 SG/NSG/VPC firewalls, and listeners/backends; check ICMPv6 PTB if only large payloads fail. IPv4 passing **does not validate** v6. Never delete AAAA as a knee-jerk reaction before evaluating dual-stack architecture and client impact.

### Case L — Internet Frontend OK, Backend Lacks Outbound Dependency Path

**Symptom:** A public LB accepts TLS and forwards requests to a private backend. The backend logs `OAuth token endpoint timeout`/`database connection failed` and returns 503. LB→backend SG ingress is valid; client TCP/TLS succeeded.

**Explanation:** The fault lies in the **backend dependency's outbound/private path**, not necessarily the inbound subnet. Inspect backend egress routes, NAT/private endpoints, DNS, firewalls, dependency endpoints, and logs. Never attach a public IP to the backend or open public backend ports to fix a dependency call. After fixing the path, verify the real business transaction rather than just `curl /health`.

### Summary: Same Timeout, Different Remediation Paths

| Case | Could Internet route exist? | What is missing/wrong | Priority hop to check |
| --- | --- | --- | --- |
| A | Yes | No direct public VM endpoint | Public IP/frontend ownership |
| B | Yes | App listens only on loopback | OS socket/host firewall |
| C | Yes (egress NAT) | NAT rejects unsolicited inbound | Egress vs. public frontend |
| D | Yes | Wrong LB target port/unhealthy | LB→backend |
| E | Yes | NACL reply ephemeral rule | Return path/NACL |
| F | Yes on one path | Internal and public DNS take different paths | Client DNS/vantage |
| G | Yes | Source CIDR not permitted | Ingress allowlist/WAF |
| H | Yes (default IGW) | More-specific route steals reply | Effective route/appliance |
| I | Yes (default gateway route) | No external IP/frontend | GCP external endpoint |
| J | Yes (public gateway frontend) | Backend NSG/UDR/health issue | App Gateway→VM |
| K | IPv4 yes | Separate IPv6 frontend/policy | v6 route/SG/AAAAs |
| L | Yes (inbound LB) | Backend outbound dependency fails | Backend egress/app trace |

## 16. Read-Only Hands-On Practice: Verifying Outside-In

This exercise uses a **hypothetical cloud system**. When practicing in a real environment, only inspect resources and probe TCP/HTTPS on authorized endpoints; do not run bulk IP/port scans, expose public access, or create VMs, LBs, or firewall rules. **Record the timestamp and cloud scope** before every measurement.

### 16.1. Step 1 — Record Access Scope and Investigation Target

~~~text
Investigator:
Cloud provider / account-project-subscription / region:
Application resource (VM/ENI/NIC/Pod) and ID:
Subnet/VPC/VNet, CIDR, route table association:
Client entry point (VM public IP or LB/CDN/API Gateway):
Hostname URL and port, TCP/UDP, IPv4/IPv6:
Authorized Internet client source, public source CIDR:
Policy requirement (public-all / partner-only / private-only):
Verbatim symptom and time window:
~~~

Do not collect API keys or passwords to fill out the worksheet. If a user says "I can reach it from inside the VPC," record that only as an **internal connectivity observation**; compare against external observations separately.

### 16.2. Step 2 — Identify the Exact Cloud Resource and Applied Routes

On AWS, inspect:

~~~bash
# Run only after confirming read IAM permissions and region/account:
aws sts get-caller-identity
aws ec2 describe-subnets --subnet-ids subnet-EXAMPLE
aws ec2 describe-route-tables \
  --filters Name=vpc-id,Values=vpc-EXAMPLE
aws ec2 describe-network-interfaces \
  --network-interface-ids eni-EXAMPLE
aws ec2 describe-security-groups --group-ids sg-EXAMPLE
~~~

**AWS checklist:** subnet association/main route table, default/other destination prefixes, IGW/NAT/TGW/endpoint next hops, public/private IPs on ENI, SG ingress/egress, subnet NACL ingress/egress, and LB scheme/listener/target health if applicable.

On Google Cloud, inspect:

~~~bash
# Read-only; confirm project/region to avoid reading the wrong project.
gcloud config list
gcloud compute instances list
gcloud compute routes list
gcloud compute firewall-rules list
gcloud compute forwarding-rules list
~~~

**GCP checklist:** VPC/subnet, effective next hop/default route, VM external IP (if direct), Cloud NAT association if egress-only, external/internal forwarding rules/LB frontend, VPC firewall rules/priorities/target scoping, and backend health.

On Azure, inspect:

~~~bash
# Read-only, within the exact authorized subscription:
az account show
az network vnet list --output table
az network nic list --output table
az network public-ip list --output table
az network lb list --output table
az network application-gateway list --output table
~~~

**Azure checklist:** Public IP association or gateway frontend, subnet/NIC NSG rules, UDR/effective routes and next hop, NAT Gateway for outbound per model, LB probes/rules/backend pool or Application Gateway listeners/HTTP settings/health.

If IAM/RBAC denies a command, record **"insufficient read permissions"** instead of escalating privileges or assuming "the resource does not exist." Large-scale cloud listing commands can return many resources; filter by exact ID/region during execution to avoid recording unrelated data.

### 16.3. Step 3 — Separate Public and Private DNS

From an **authorized external client**:

~~~bash
date -Is
dig +time=2 +tries=1 A api.example.test
dig +time=2 +tries=1 AAAA api.example.test
dig +time=2 +tries=1 CNAME api.example.test
~~~

From an **internal VM** (if authorized), repeat the same queries and note the resolver; **do not** assume results must match when split DNS exists. Compare the records against the cloud's currently reported Public IPs/frontends, not merely resource names.

### 16.4. Step 4 — Check TCP/TLS/HTTP by Exact IP Family

~~~bash
# External IPv4 client:
curl -4 -v --connect-timeout 3 --max-time 12 \
  https://api.example.test/health

# External IPv6 client (if AAAA exists and client has a v6 path):
curl -6 -v --connect-timeout 3 --max-time 12 \
  https://api.example.test/health

# To test a specific frontend IP while still validating TLS hostname:
curl -v --connect-timeout 3 --max-time 12 \
  --resolve api.example.test:443:203.0.113.20 \
  https://api.example.test/health
~~~

All hostnames/IPs above are examples, not real endpoints. **Never use `curl -k`**. If the app lacks `/health`, use a safe, authorized GET path that triggers no unintended transactions; an HTTP `404` on a missing path does not equal a TCP timeout. Watch out for proxy environment variables, client VPNs, DNS caching, IPv6 preference, and timeouts imposed by `curl` itself.

### 16.5. Step 5 — If Behind an LB, Separate the Two Legs

The **client→LB** leg:

- Frontend public IP/DNS, listener port/protocol, ingress source CIDR, and WAF.
- TLS handshake/SNI/hostname; do LB access logs record the request?
- HTTP routing host/path, action/target group/backend service.

The **LB→backend** leg:

- Target private IP:port/protocol, target type, health probe port/path/Host.
- Backend SG/NSG/VPC firewall/NACL; actual source seen by the backend.
- OS listener, app logs, and reply path.

Example:

~~~text
Client→LB:
  TCP/443 PASS
  TLS certificate PASS
  LB access log request ID exists

LB→backend:
  Target group 10.20.2.25:8080 Unhealthy
  Backend ss: LISTEN 0.0.0.0:9090

Tentative conclusion:
  Frontend reachable; backend port mapping appears mismatched.
  Need to confirm target/probe config and desired application port.
~~~

Do not probe **LB public IP:8080** when the client contract is `:443`; backend ports are not automatically exposed on the frontend. If targets are healthy yet HTTP still fails, the health path may test only part of the app; a real request trace is required.

### 16.6. Step 6 — If Direct-to-VM, Inspect Process/Host

~~~bash
# On the assigned Linux VM; observe-only:
date -Is
ip -br address show
ip route show
ss -lnt
ss -nto

# If authorized, check host firewall:
sudo nft list ruleset

# Only capture within approved scope:
sudo tcpdump -ni eth0 -s 160 -c 100 'tcp port 443'
~~~

Compare the `0.0.0.0:443` or private ENI IP:443 listener against route/SG/NACL settings. **Guest Linux does not necessarily see the provider's public IPv4 mapping**, so inspect cloud ENI metadata alongside packet captures. Seeing no SYN in a capture does not automatically prove the cloud firewall dropped it: the filter, interface, or source/endpoint may be wrong.

### 16.7. Step 7 — Correlate Logs by Timestamp

~~~text
T0  10:00:00.000 External client starts DNS
T1  10:00:00.020 Client gets public frontend IP
T2  10:00:00.050 Client attempts TCP SYN
T3  10:00:03.050 Client reports connect timeout

LB access log: no request (no HTTP request seen; insufficient to prove no SYN)
Cloud flow logs: ACCEPT seen on ingress? source/dst/port?
Backend host pcap: SYN seen? at which interface/target?
Application log: request ID? (may be absent if TCP never established)
~~~

Do not take a 5-minute flow log bucket and claim SYN was dropped at exactly `10:00:00.050`; record aggregation windows and sampling. When two devices have clock skew, do not subtract timestamps directly to calculate one-way latency.

### 16.8. Step 8 — Write a Falsifiable Conclusion

**Example of a sufficiently cautious conclusion:** "Public DNS returns the expected frontend `203.0.113.20` and an external client completes TLS to the LB; the LB reports backend `10.20.2.25:8080` unhealthy while the VM listener is only on `:9090` at that same timestamp. Suspected target-port/health-definition mismatch; no evidence that the subnet IGW route is faulty."

**Examples of invalid conclusions:** "There is an Internet route so the cloud firewall must be broken" or "internal curl works so the public API must be healthy." These statements ignore endpoints, policies, and observation paths.

## 17. Quick Self-Assessment Table with Answers

| Question or fact | Answer and reasoning |
| --- | --- |
| AWS subnet has `0.0.0.0/0 → IGW` | Proves VM has a public IP? **No** |
| VM has public IPv4 | TCP/443 service definitely open? **No**, still needs policy/listener/return |
| AWS private VM routes `0.0.0.0/0 → NAT` | Permits unsolicited inbound TCP? **No**, typically egress |
| NAT gateway has an Elastic IP | Can use EIP as an arbitrary public API frontend? **No** |
| Private VM without public IP behind public ALB | Can API be public? **Yes**, via ALB if listener/backend/policy are valid |
| ALB listener HTTPS/443 | Backend must listen on port 443? **No**, target can be :8080 |
| ALB target healthy | Proves every HTTP endpoint works? **No**, health checks only specific criteria |
| AWS SG allows inbound TCP/443 | NACL automatically allows ephemeral replies? **No**, NACL is stateless |
| NACL allows inbound TCP/443 and outbound TCP/443 | TCP reply to client port 54000 definitely passes? **No**, check reply destination port |
| Stateful SG | Needs separate SG outbound rule for replies to valid inbound flows? **Usually no**, stateful tracking permits responses |
| SG allows source `198.51.100.0/24` | Public client IP `203.0.113.40` allowed? **No** under that rule |
| Routes `198.51.100.0/24 → firewall` and default IGW | Reply to `198.51.100.40` picks **/24**, not /0 |
| Internal DNS A = `10.20.2.25`, public DNS A = `203.0.113.20` | DNS definitely wrong? **No**, may be intended split-horizon |
| Internal VM curls private endpoint OK | Public Internet path definitely OK? **No**, different path |
| Public AAAA exists, IPv6 inbound SG missing | IPv4 OK makes v6 OK? **No** |
| AWS `::/0 → egress-only IGW` | Direct unsolicited inbound IPv6 allowed? **Usually no** |
| Google Cloud default route to default internet gateway | VM automatically gets external IPv4? **No** |
| GCP Cloud NAT for outbound | Automatically publishes inbound API? **No** |
| Azure NAT Gateway attached to subnet | VM automatically gets a public listener? **No** |
| Azure NSG allows TCP/443, VM lacks Public IP/LB | Direct Internet endpoint exists? **No** |
| Public Application Gateway has frontend IP | Backend necessarily healthy? **No** |
| VPC Flow Logs action ACCEPT | HTTP 200 guaranteed? **No**, TCP/TLS/L7 remain |
| Flow Logs have no records | Can assert traffic never occurred? **No**, check logging enabled/sampling/coverage |
| Reachability Analyzer says config path is reachable | Is it an active TCP handshake? **No**, it is configuration analysis |
| TCP connect refused | Always a cloud firewall drop? **No**, could be RST from listener/middlebox |
| TCP established, TLS SAN mismatch | Should edit subnet route? **No**, check identity/SNI/cert |
| HTTP 503 from LB/proxy | Proves IGW is broken? **No**, check backend/health/logs |
| Traceroute shows `* * *` hop | Path definitely broken? **No**, ICMP may simply not reply |
| VM guest does not show public IPv4 in `ip addr` | AWS lost the public IP? **Do not assume**, check cloud mapping |
| Public LB has a DNS name | LB definitely Internet-facing? **No**, check scheme/frontend and private DNS |
| External client uses proxy/VPN | IP seen by cloud may differ from laptop IP? **Yes**, check observed source |
| Security policy allows partner IPs only | Non-allowlisted client blocked could be intended design? **Yes** |
| Backend outbound dependency times out | Can cause public HTTP requests to return 5xx? **Yes**, separate inbound and egress |

## 18. Scenario Exercises with Solutions

### Exercise A — Internet Route Exists, Yet VM Is Not Public

**Prompt:** AWS VPC `10.20.0.0/16` has subnet `10.20.1.0/24` with routes:

~~~text
10.20.0.0/16 → local
0.0.0.0/0    → igw-EXAMPLE

VM app-1:
  Private IP 10.20.1.25
  Public IPv4: none
  SG ingress: TCP/443 from 198.51.100.0/24
  App: LISTEN 0.0.0.0:443
~~~

Partner `198.51.100.40` wants to call the VM directly from the Internet. Can we conclude TCP/443 will succeed? What is the first obstacle to check?

**Solution:** **No.** A VM in a subnet with an IGW route, matching SG source, and a listening socket **still lacks a direct public IPv4 address** for the partner to target. Determine the designed public frontend: is a public IP/EIP assigned to the VM, or is there a separate internet-facing LB/API gateway? If the backend is meant to be private, reframe the check as **LB frontend → private backend** instead of assigning a public IP to the VM. Only after that check NACLs, reply routing, and TLS/HTTP.

### Exercise B — Analyzing Ephemeral Ports and Stateful/Stateless Behavior

**Prompt:** A TCP client at `198.51.100.40:54000` sends SYN to an AWS public VM `203.0.113.20:443`. SG ingress allows TCP/443 from the client, NACL inbound allows TCP/443, and NACL outbound allows only TCP destination port 443. VM capture sees SYN enter and SYN-ACK leave, yet the client times out.

Write the reply tuple and explain why the NACL outbound rule is insufficient.

**Solution:**

~~~text
Inbound:  198.51.100.40:54000 → 203.0.113.20:443
Reply:    203.0.113.20:443   → 198.51.100.40:54000

NACL outbound destination port of reply: 54000 (not 443)
~~~

A stateless NACL evaluates the **reply's destination port** and corresponding rule priorities/CIDRs. A stateful SG normally permits replies for permitted connections. Confirm the **actual source/destination at the provider/guest stages**, NACL association, and flow logs/rejects; in architectures with NAT/LB, tuples may be translated. Never open all egress ports without control.

### Exercise C — Public ALB Frontend Healthy, Target Unhealthy

**Prompt:** Public DNS points to an internet-facing ALB; frontend TLS succeeds. Target group `orders` uses HTTP/8080, yet the backend process listens on TCP/9090. Health probe `GET /ready` on port 8080 times out, and the ALB returns 5xx. An engineer wants to set `0.0.0.0/0 → IGW` on the backend subnet.

Evaluate that choice and state the next checks.

**Solution:** **There is no evidence the backend route needs an Internet IGW** to serve the ALB over a private path. Frontend→backend is targeting the wrong **port 8080 vs. listener 9090**; health probe timeouts make sense here. Verify the desired target port, backend host listener, backend SG/NSG/NACL for ALB→backend, health path/protocol, and app logs. Only adjust the target port or service config after approval, and re-verify health **as well as HTTP requests from an external client**. Never make a private backend public to fix it.

### Exercise D — Split-Horizon DNS Creates Two Separate Paths

**Prompt:** `api.example.test` resolves to `10.20.2.25` on the VPC private resolver and `203.0.113.20` (public LB) on public resolvers. An engineer runs `curl` from an EC2 inside the VPC and gets HTTP 200, while Internet users get connect timeouts. Can we assume the backend is fine and only the user's ISP is at fault?

**Solution:** **Not yet.** The two addresses represent **two different targets/paths**. Internal `curl` proves the private path worked at that moment, whereas the public LB frontend could lack a listener, block the source via policy, have stale public DNS, or differ in routing or backend targets. Test from an allowlisted external source to the **public endpoint** preserving the URL hostname for SNI; check LB frontend/access logs, target health, SG/firewall, and return path. Never blame the ISP before measuring hops and policies.

### Exercise E — Longest-Prefix Match Makes the Return Path Asymmetric

**Prompt:** A route table has:

~~~text
10.20.0.0/16    → local
198.51.100.0/24 → appliance-A
0.0.0.0/0       → IGW
~~~

Internet client `198.51.100.40` sends TCP SYN to the public VM; the VM sends SYN-ACK, which the client never receives. Which route is selected for the **reply destination**, and what must be verified?

**Solution:** Destination `198.51.100.40` matches **/24**, which is more specific than /0, so it routes through `appliance-A` assuming that table is effective. Verify actual effective routing, appliance state/NAT/ACLs, and the return path. A stateless/stateful appliance that did not see the inbound SYN may drop the reply or lack a NAT session. Do not delete the /24 route by guesswork—it may be a required partner route.

### Exercise F — NAT Egress Works, Yet Inbound Internet Does Not Exist

**Prompt:** A private VM has `10.20.2.25` and a default route to a public NAT Gateway. From the VM, `curl https://example.test` (assumed to be a live lab endpoint) succeeds. The VM has no public IP and no frontend LB. An operator says: "The machine reaches the Internet, so you can send webhooks from the Internet straight to the NAT Gateway EIP." Is that correct?

**Solution:** **Incorrect** for a standard outbound NAT Gateway. Replies to outbound connections are correlated by NAT state, whereas a **new unsolicited inbound connection** has no rule/frontend mapping to the private VM. Webhooks need an intentional public endpoint/ingress (LB/API Gateway/proxy) or an agreed private connectivity alternative. Do not publish a NAT EIP as a webhook URL when the NAT gateway is not a service frontend.

### Exercise G — IPv4 Reachable, IPv6 Blocked

**Prompt:** Public DNS has:

~~~text
A    api.example.test → 203.0.113.20
AAAA api.example.test → 2001:db8:100::20

External curl -4: HTTPS/200
External curl -6: TCP connect timeout
~~~

The service frontend declares both IPv4/IPv6. List at least four appropriate checks.

**Solution:** (1) Whether DNS AAAA matches the **current live IPv6 public endpoint** or is stale; (2) effective IPv6 route `::/0`, IGW/egress-only/gateway per platform; (3) IPv6 SG/NSG/VPC firewall CIDRs/source TCP/443 and v6 host/LB listeners; (4) LB IPv6 rules/target health/backend mapping, plus v6 packet captures/flow logs in both directions. If only large payloads hang after the TCP handshake, check **ICMPv6 Packet Too Big/PMTUD**—do not label every v6 timeout an MTU issue.

### Exercise H — Azure NSG Allows, Yet Public IP Is Missing

**Prompt:** An internal Azure VM `10.40.2.25` has an inbound NSG allow for TCP/443 from `198.51.100.40/32`. Its NIC has no Public IP, and the VNet has no public LB/Application Gateway targeting the VM. Should you create a broader NSG rule so the partner client can connect?

**Solution:** **No**. An inbound allow rule does not create a public destination endpoint. First confirm the approved architecture: does the partner need VPN/private access or a public LB/API gateway? If a public service is required, deploy a proper frontend with explicit policies and security rather than opening NSG `Internet→Any`. If private access is intended, check private routing/DNS/VPN instead of adding a Public IP.

### Exercise I — An ACCEPT Log Does Not Mean the App Responded

**Prompt:** An AWS flow log on the backend ENI records `ACCEPT` for an LB:46000 → VM:8080 flow; the client gets HTTP 504; the backend access log has no matching request ID. Is there enough evidence to say the cloud network is fine and app code is broken?

**Solution:** **Not yet.** Flow ACCEPT is only an observation at that layer/measurement point—it does not confirm TCP handshake, TLS, HTTP request arrival, or reply. Check LB logs and target health, host `ss` listener, SYN/SYN-ACK/ACK captures between LB and backend, and app/proxy logs. Also account for log sampling/aggregation and matching request IDs to the exact flow; do not blame app code when proxy/backend network timeouts remain possible.

### Exercise J — Outbound Dependency Path Causes Inbound HTTP Error

**Prompt:** Public client TCP/TLS to Application Gateway/ALB succeeds, and backend logs show the HTTP request arrived, yet calling a public OAuth endpoint hits a DNS timeout; the private backend subnet has no NAT route or appropriate private egress. Should you change the LB listener and assign a public IP to the backend?

**Solution:** **Not as a first step.** The inbound leg worked well enough for the backend to receive the request; the fault lies in the **backend dependency's egress/DNS**. Check DNS resolvers, backend effective routes/egress NAT/private endpoints, security policies for the dependency, and application timeouts. Add only the required/least-privilege egress; never expose inbound public access to the backend.

### Exercise K — Frontend Port 443 Differs from Backend Port 8080

**Prompt:** Internet clients call `https://api.example.test:443`, and the LB targets `10.20.2.25:8080`. The private VM's SG allows only TCP/443 from the LB SG, while the application listens on 8080. Why does an SG "allowing HTTPS" still fail to serve the backend?

**Solution:** In proxy mode, the LB **initiates a backend connection to TCP/8080**, so a backend SG allowing only TCP/443 **does not match the backend destination port**. Verify the real source per LB type, port/protocol 8080, target group health, and app listener. "HTTPS" is the frontend protocol and does not force the backend to share the same port/cipher. Never open port 8080 to the public Internet; allow only from the LB/designed source.

### Exercise L — Conclusion After a Full Test

**Prompt:** An allowlisted partner client calls `api.example.test`. DNS returns the right public LB; TCP/443 establishes, and the TLS certificate SAN matches. The LB rule selects healthy backend `10.20.2.25:8080`, HTTP/200 returns, yet the JSON body is missing fields due to a database dependency timeout. An engineer concludes "the Internet path is clear, yet the application still has an error." Is this conclusion accurate?

**Solution:** **Much better grounded**, because DNS, TCP, TLS, LB routing, backend response, and app body were verified end to end for a single transaction. Still, "the Internet is clear" applies only to **that client source, IP family, timestamp, URL/port, and request**—it does not speak for all clients/regions/versions. Record the request ID, server trace, and dependency latency, focus on fixing the app/DB timeout, and leave network policies untouched absent evidence of a network fault.

## 19. Investigation Report Template for Internet Service Reachability

This template helps separate **a subnet with an Internet route** from **a service permitting a specific Internet source to connect**. Record details aligned to the real request's time; cloud resources, public IPs, health, and DNS can change mid-incident.

~~~text
Incident ID, investigator, timestamp and timezone:
Symptom, URL/FQDN/port, HTTP status and latency:
Scope: public client IP/CIDR, ISP/VPN/proxy, IPv4 or IPv6:
Security requirement: public-all, partner allowlist, or private-only:
Cloud provider, account/project/subscription, region, environment:
VPC/VNet/subnet/NIC/ENI IDs, resource labels, and workload owner:
Route table association and effective routes, CIDR/next hop:
Public frontend: VM public IP, internet LB, CDN, WAF, API gateway:
Ingress/egress policy: SG, NACL, NSG, VPC firewall, rule priority:
Public DNS A/AAAA/CNAME, private DNS, TTL, and source resolver:
Frontend listener/protocol/port, certificate/SNI, HTTP Host/path:
LB rule/target group/backend pool, IP:port/protocol, health result:
Backend private IP/host listener, OS firewall/container mapping:
NAT/SNAT/DNAT/proxy transformations and per-hop 5-tuples:
Return path, more-specific routes, ephemeral ports, and state policy:
IPv6 address, ::/0 next hop, ICMPv6/PMTUD if relevant:
Client DNS/TCP/TLS/HTTP or UDP/QUIC evidence and timestamps:
Cloud flow logs/firewall logs: action, direction, aggregation, sampling:
LB access/health logs, request ID, backend application trace:
Capture points/filters/packet drops/offload and clock sync:
What is proven; unconfirmed hypotheses; falsifying checks:
Missing info: IAM, logging disabled, missing tools, telemetry gaps:
Lowest-impact next test and owner:
Approved change, security/blast radius, rollback:
Post-fix: external client in allowlist, IPv4/IPv6, TCP/TLS/HTTP:
Error rate, p95/p99, outcome, and deny check for unauthorized source:
~~~

### Layered Conclusion Example

**Observation:** "Public DNS returns the expected frontend; an allowlisted external client completes TLS to LB/443. The LB logs a request ID and routes to the target group."

**Location under investigation:** "Target `10.20.2.25:8080` reports unhealthy, while the backend process only listens on `:9090`. No evidence shows the Internet route to the frontend is broken."

**Hypothesis and falsification check:** "Suspect target-port mismatch; compare deployment config, health probe/port, backend SG, and TCP SYN on the private listener before proposing a change."

**Decision:** "Modify only with owner/approval and rollback. Re-verify from the external client, confirm TCP/TLS/HTTP, and preserve private-backend/allowlist policies."

### Pre-Closure Incident Checks

| Condition | Acceptable result |
| --- | --- |
| Right access subjects | Authorized client sources connect successfully; unauthorized sources remain blocked by policy |
| Right public endpoint | Public DNS/VM public IP/LB frontend matches approved architecture |
| Bidirectional paths | Routes and policies allow requests **and** replies, including NACL ephemerals or appliance state |
| Right listener/backend | Frontend listener and target health valid; backend IP:port/host firewall exact |
| Right protocol | TCP/UDP, TLS certificate/SNI, HTTP/gRPC responses verified on real path |
| Right IP-family coverage | If both A and AAAA are published, IPv4 and IPv6 tested separately |
| Comparable time and load | Re-measured under conditions comparable to failure: source, URL, request size, p95/p99 |
| No security boundary erosion | No public IP assigned to backend, no opening all sources/ports or disabling firewalls unnecessarily |
| Missing data explicitly noted | Never claim end-to-end PASS solely from a route/SG config snapshot |

## 20. Key Takeaways

**A subnet with an Internet route does not mean a service is externally accessible.** A `0.0.0.0/0` or `::/0` route defines a default next hop—it does not assign a public IP, open firewalls, create a socket listener, or guarantee healthy LB targets. In AWS, a public subnet is commonly identified by a **route to an IGW**, yet **each VM/resource** still needs proper addressing/endpoints, policies, and a return path. Google Cloud and Azure have distinct default/effective routes, public frontends, NAT, and firewalls/NSGs; do not copy subnet naming rules across providers.

**Outbound and inbound are two separate problems.** NAT Gateway, Cloud NAT, or Azure NAT Gateway in typical models let private resources initiate **outbound connections** and receive replies; they do not automatically act as public API ingress. A backend in a private subnet without a public IP can still serve the Internet **via a properly configured public LB/CDN/API Gateway**, with frontend→backend IP:port, health checks, and policies verified independently.

**Policies always bind to exact source, destination, protocol, port, and traffic direction.** Stateful AWS Security Groups differ from stateless Network ACLs; NACLs may require outbound ephemeral ports for replies. Azure NSGs, GCP VPC firewalls, and policy hierarchies have their own semantics. An `ACCEPT` record does not prove TCP handshake or HTTP 200; a public DNS A/AAAA record does not prove service health; an HTTP 503 does not prove the Internet Gateway is down.

For reliable diagnostics, follow the chain: **confirm public/private requirements → pick an authorized external client → confirm DNS and real public endpoint → verify effective routes and return path → verify security policies → separate LB frontend from backend → inspect TCP/TLS/HTTP and logs/packets per hop → seek falsifying evidence → make approved changes → re-verify both security and business behavior**. Without evidence matching the exact flow and timestamp, **never assign public IPs, open `0.0.0.0/0`, disable WAF/firewalls, or alter routes by guesswork**.
