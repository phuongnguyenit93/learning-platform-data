# Security Group: Controlling Network Connections to Each Workload

In a system with web servers, API servers, and databases, components need to communicate with one another but should not share the same level of reachability. Internet users may access the HTTPS frontend; only the web tier should connect to the API; only the API should reach the database port. A **security group** is a common mechanism in cloud infrastructure for expressing these rules at the network traffic level.

In the **SECURITY_NETWORK_SECURITY** module on network defense layers, security groups act as an access control layer close to the resource. They coordinate with network segmentation, routing, network ACLs, firewalls, VPNs, IDS/IPS, DNS protection, application authentication, and traffic monitoring to form a secure architecture.

This lesson uses **AWS Security Groups** as a concrete reference model because it is the official feature name in AWS. Other providers have mechanisms with similar goals, though terminology, resource attachment, statefulness, defaults, and group-referencing capabilities may differ. For instance, Azure has **Network Security Groups (NSGs)** with prioritized allow/deny rules; Google Cloud provides **VPC firewall** policies. Never copy AWS behavior verbatim across every platform.

After studying this lesson, you will be able to:

- Describe how security groups control **inbound** and **outbound** traffic, and the differences between stateful and stateless, allow and deny.
- Design access between public, application, and database tiers following **least privilege**.
- Understand the differences among security groups, network ACLs, host firewalls, WAFs, and authentication/authorization mechanisms.
- Read IPv4/IPv6, CIDR, TCP/UDP port, and security group reference rules, and spot overly broad configurations.
- Diagnose service connectivity issues by combining rules, routing, listeners, DNS, flow logs, and packet captures.

## 1. What Is a Security Group and What Does It Protect?

A **security group (SG)** in AWS is a set of rules permitting inbound and outbound traffic for the associated network resource, typically attached to the **elastic network interface (ENI)** of workloads such as EC2 instances and certain managed services. For a connection to succeed, traffic must also traverse valid routes, satisfy other network policies, and reach an application ready to accept connections.

An SG is not an IP address, subnet, or VPN. It is a **communication-flow policy** enforced by the cloud network infrastructure within the service's supported scope.

```text
                         INTERNET
                             |
                    TCP 443 (HTTPS)
                             v
                  +-------------------+
                  | Public Load       |
                  | Balancer          |
                  | SG: sg-frontend   |
                  +-------------------+
                             |
                   TCP 8080 from SG frontend
                             v
                  +-------------------+
                  | Application/API   |
                  | SG: sg-application|
                  +-------------------+
                             |
                   TCP 5432 from SG application
                             v
                  +-------------------+
                  | PostgreSQL        |
                  | SG: sg-database   |
                  +-------------------+

No direct allow rules:
Internet ----------------------> API:8080
Internet ----------------------> Database:5432
```

The diagram illustrates control logic. Actual deployment also depends on whether the load balancer has a public endpoint, subnets, gateways, routes, database service settings, application configuration, and other policies.

### 1.1. Scope of Control

In AWS, an SG generally answers these questions:

1. **Which direction?** Traffic entering the resource (*inbound/ingress*) or leaving it (*outbound/egress*)?
2. **From/to where?** An IPv4 address, IPv6 address, CIDR range, referenced SG, or another supported target type.
3. **Which protocol?** TCP, UDP, ICMP/ICMPv6, or applicable IP protocol.
4. **Which port or ICMP type?** For example TCP `443`, TCP `5432`, UDP `53`, or corresponding ICMP type/code.

SGs operate primarily at the network and transport layers. They **do not decide** whether a user may view `/admin`, whether a token is valid, whether a TLS certificate is trusted, or whether a SQL query is authorized. Those belong to TLS, authentication mechanisms, IAM, applications, databases, WAFs, and corresponding control layers.

### 1.2. Security Groups Differ from 802.1X Network Access Control

The term *network access control* is also used for controlling devices/users **joining a network** (NAC), such as 802.1X authentication on switches or Wi-Fi. Cloud security groups solve a related but distinct scope: **how workloads already able to participate in the network are allowed to communicate with one another**. A device accepted by 802.1X can still be blocked by security group policies when calling an API or database in the cloud.

## 2. Key Characteristics of AWS Security Groups

### 2.1. Allow-Only Model: No Explicit Deny Rules

AWS SGs use **allow** rules. If no rule matches a new connection, the traffic is not permitted by the SG. AWS SGs do not have `DENY` rules with higher priority than allow rules.

For example, inbound rules containing only:

| Protocol | Port | Source | Meaning |
|---|---:|---|---|
| TCP | `443` | `0.0.0.0/0` | Allows IPv4 to HTTPS. |
| TCP | `22` | `203.0.113.10/32` | Allows SSH only from one IPv4 management address. |

Having no inbound rule for TCP `5432` means **this SG does not permit new external connections to that port**, even if the database application is listening. However, another SG attached to the same ENI might have an additional rule; inspect the full set of attached SGs before drawing conclusions.

### 2.2. Stateful: Responses to Permitted Connections

AWS Security Groups are fundamentally **stateful**. When an outbound or inbound connection is permitted to initiate, return traffic belonging to that tracked connection is normally allowed back without declaring a separate symmetric rule for the return direction.

Example:

```text
Client 10.0.1.20:53000 → Server 10.0.2.15:443  SYN
  Server inbound SG allows TCP/443 from client

Server 10.0.2.15:443 → Client 10.0.1.20:53000  SYN/ACK
  Response belongs to tracked connection -> permitted back
```

This **does not mean** the server can open arbitrary new connections back to the client. Flows **initiated by the server** must still satisfy the server's outbound rules and the receiver's inbound rules (where applicable).

UDP lacks a TCP handshake, yet AWS still tracks UDP flows to handle return traffic. Flow tracking is subject to time, resource, and applicability limits; do not treat statefulness as permanent permission. Special connection-tracking scenarios, asymmetric paths, or policy changes must be verified against service documentation and live flows.

**Compared to stateless network ACLs:** if an ACL inspects both directions independently, you must explicitly add return rules, including *ephemeral ports* where appropriate. Do not add inbound ephemeral port ranges to an SG just because you see TCP clients using high source ports; responses for connections already allowed by the SG normally do not need such a rule.

### 2.3. Multiple SGs on One Interface: Union of Allow Rules

An ENI in AWS can have multiple SGs attached within service limits. Their allow rules are evaluated **as a union**: if any attached SG permits a new flow in the given direction, the SG layer does not block it.

```text
EC2 ENI
   ├── sg-web: inbound TCP/443 from Internet
   └── sg-admin: inbound TCP/22 from management network

Effective inbound permissions from both SGs:
   • HTTPS from Internet
   • SSH from management network
```

Thus, inspecting only `sg-web` and seeing no SSH rule does not prove the EC2 instance is unreachable via SSH: `sg-admin` might allow it. **There is no “deny SG” to override another SG that allows traffic.**

### 2.4. Default Rules Depend on SG Type and Creation Method

In AWS, a VPC's **default security group** has specific default rules, typically permitting traffic among resources attached to the same default SG and allowing broad outbound traffic. When creating a new SG, a typical configuration starts with **no inbound allow rules**, while outbound may be initialized with a broad allow by default. How defaults appear and are managed also depends on the console, API, and Infrastructure as Code tools; always **read the actual deployed rules** rather than relying on assumptions.

A Terraform/CloudFormation project may deliberately remove the default outbound rule so only specified outbound connections are permitted. When assessing security, evaluate **both inbound and outbound**.

## 3. Structure of a Rule

A rule can be described using the following fields:

| Attribute | Example | How to Read |
|---|---|---|
| Direction | `Inbound` / `Outbound` | Controls incoming connections or outgoing initiated connections. |
| Protocol | `TCP`, `UDP`, `ICMP`, `ICMPv6` | Protocol to match. |
| Port / Port range | `443`, `8080`, `5432`, `10000–10100` | Destination port of the initiated flow in the given direction; ICMP uses corresponding type/code. |
| Source / Destination | `10.20.0.0/16`, `203.0.113.10/32`, `::/0` | Address set allowed to communicate. |
| SG reference | `sg-application` | Allows endpoints belonging to the referenced SG within supported feature limits. |
| Description | `Allow HTTPS to public ALB` | Business purpose for auditing and operations. |

In AWS, an inbound rule's source is the initiator connecting to the resource; an outbound rule's destination is the target receiving connections from the resource. For connections passing through NAT, proxies, or load balancers, the address seen by a rule may **differ from the original user's IP**. Understand the datapath before choosing CIDRs or SG references.

### 3.1. Reading CIDRs and the Meaning of Ports

| Value | Scope | Quick Assessment |
|---|---|---|
| `0.0.0.0/0` | All IPv4 addresses | May fit public HTTPS; usually too broad for SSH/databases. |
| `::/0` | All IPv6 addresses | Separate IPv6 rule; do not forget to check in dual-stack systems. |
| `203.0.113.10/32` | One specific IPv4 (documentation example) | Suitable for a fixed office/management egress IP if authorized. |
| `10.20.0.0/16` | A large IPv4 network range | Should only be used if that entire network genuinely needs access. |
| `10.20.4.0/24` | A narrower IPv4 subnet | May fit a group of services in one subnet, though IP/subnet still does not guarantee app identity. |

`0.0.0.0/0` **does not include IPv6**; `::/0` is the corresponding broad IPv6 range. A rule for TCP `443` also does not automatically allow UDP `443` (used by QUIC/HTTP/3). Port numbers are purely transport metadata; an application could listen with a different service on that port, so authentication, encryption, and logging are still required.

### 3.2. Referencing SGs Instead of Static IPs

Suppose API instances autoscale. If the database inbound rule lists individual API IPs, the configuration must change every time instances scale. Instead, you can reference a group:

```text
sg-database:
  Inbound TCP/5432:
    Source = sg-application
```

Meaning: allow endpoints associated with the referenced source SG to access the database over TCP `5432`, within the connection scope and reference types supported by the platform. When a valid new instance launches with `sg-application` attached, the database rule needs no individual IP added.

**An SG reference is not application identity authentication.** Any workload attached to the source group with a valid network path becomes an authorized source under the policy. Permissions to edit SGs and attach SGs to resources must be restricted via IAM and governance processes. Referencing a group also does not automatically establish routing between VPCs; cross-VPC referencing support depends on connection type, features, and current AWS limits.

## 4. Designing Security Groups for Multi-Tier Architectures

Consider a system with a public load balancer, private API, and private PostgreSQL:

```mermaid
flowchart LR
    User[Internet users] -->|TCP 443| ALB[Public Load Balancer]
    ALB -->|TCP 8080| API[Application Instances]
    API -->|TCP 5432| DB[(PostgreSQL)]
```

Suggested flow-initiation rules:

| SG Attached To | Inbound for New Connections | Required Outbound in Primary Flow |
|---|---|---|
| `sg-frontend` (ALB) | TCP `443` from permitted user sources; may be `0.0.0.0/0` when truly public | TCP `8080` to `sg-application`. |
| `sg-application` (API) | TCP `8080` from `sg-frontend` | TCP `5432` to `sg-database`; add minimal other targets as needed. |
| `sg-database` (PostgreSQL) | TCP `5432` from `sg-application` | Only other initiated connections if genuinely required by functionality. |

Return traffic for permitted connections is normally handled via state tracking, without opening reverse inbound/outbound ports across the board.

### 4.1. Why Is This Intentional Segmentation?

- The Internet can only initiate connections to HTTPS at the public entry point; there are no direct rules from the Internet to the app or database.
- The API accepts application connections from the frontend rather than from the entire VPC.
- The database accepts TCP `5432` only from the authorized API workload group; Internet users have no direct connection path under this policy.
- As frontend/API tiers scale, SG-reference rules stay valid without depending on ephemeral IP addresses.
- Outbound traffic from workloads can also be narrowed, reducing the risk of contacting unapproved external systems.

This is **workload-role microsegmentation** at the network layer. Simply setting the right SGs is not enough to secure the API/database: you also need transit security (TLS where appropriate), authentication, authorization, secret protection, and logging.

### 4.2. Secondary Paths to Inventory

A simple three-tier diagram can overlook:

- Load balancer health checks to the API, using the port/path configured on the target group.
- DNS resolvers, time synchronization (NTP), certificate validation, and infrastructure services.
- Monitoring agents, logging, OS patching, secret managers, and artifact registries.
- Administrative access via bastion, VPN, Systems Manager, or authenticated admin mechanisms.
- API connections to cloud services via VPC endpoints, NAT, or proxies.
- Node-to-node or pod-to-pod traffic in Kubernetes/EKS environments or auxiliary service flows.

Strong outbound restrictions only work if **all legitimate flows are inventoried**. Over-blocking egress can prevent applications from resolving DNS, fetching secrets, reporting metrics, or sending notifications.

## 5. Infrastructure as Code Example with Terraform (AWS)

The following example describes the three SGs and required flows from the previous section using standalone rule resources. This is a **learning sample**; review health check, egress, IAM, networking, IPv6, and default-rule management requirements before applying to real systems.

```hcl
variable "vpc_id" {
  type = string
}

resource "aws_security_group" "frontend" {
  name   = "demo-frontend"
  vpc_id = var.vpc_id
}

resource "aws_security_group" "application" {
  name   = "demo-application"
  vpc_id = var.vpc_id
}

resource "aws_security_group" "database" {
  name   = "demo-database"
  vpc_id = var.vpc_id
}

# IPv4 users allowed to access HTTPS on the public frontend.
resource "aws_vpc_security_group_ingress_rule" "frontend_https" {
  security_group_id = aws_security_group.frontend.id
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  cidr_ipv4         = "0.0.0.0/0"
  description       = "Public HTTPS ingress"
}

# Frontend allowed to initiate connections to API on TCP/8080.
resource "aws_vpc_security_group_egress_rule" "frontend_to_application" {
  security_group_id            = aws_security_group.frontend.id
  ip_protocol                  = "tcp"
  from_port                    = 8080
  to_port                      = 8080
  referenced_security_group_id = aws_security_group.application.id
  description                  = "Frontend to application"
}

resource "aws_vpc_security_group_ingress_rule" "application_from_frontend" {
  security_group_id            = aws_security_group.application.id
  ip_protocol                  = "tcp"
  from_port                    = 8080
  to_port                      = 8080
  referenced_security_group_id = aws_security_group.frontend.id
  description                  = "Application from frontend"
}

# API only initiates database connections over TCP/5432.
resource "aws_vpc_security_group_egress_rule" "application_to_database" {
  security_group_id            = aws_security_group.application.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  referenced_security_group_id = aws_security_group.database.id
  description                  = "Application to PostgreSQL"
}

resource "aws_vpc_security_group_ingress_rule" "database_from_application" {
  security_group_id            = aws_security_group.database.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  referenced_security_group_id = aws_security_group.application.id
  description                  = "PostgreSQL from application"
}
```

Notes when reading the example:

1. `aws_vpc_security_group_ingress_rule` and `aws_vpc_security_group_egress_rule` are standalone rule resources in the Terraform AWS provider; choose provider versions compatible with your infrastructure codebase.
2. To truly restrict outbound traffic, inspect and remove **any default outbound rules or other rules** granting broad access in the effective configuration.
3. A `0.0.0.0/0` rule belongs only on an intentionally public frontend. Systems served behind a CDN, VPN, or internal network can restrict sources more tightly.
4. SG definitions **do not create** the VPC, subnets, routes, ALB, instances, PostgreSQL, or listeners; those components must be deployed and the SGs attached to the right ENIs/resources.
5. Truly necessary infrastructure flows must be added; if the app uses IPv6 or QUIC, evaluate matching rules instead of extrapolating from IPv4/TCP rules.

### 5.1. What Should Be Managed by IaC?

Put **SG definitions, rules, descriptions, ownership, and workload associations** into configuration management to gain peer review, history, and *drift* detection. Avoid long-lived manual rule edits in the console because it becomes hard to tell who opened `0.0.0.0/0` or why a port was added.

A change is not automatically safe just because it goes through Terraform; you must still review CIDR scopes, referenced SGs, inbound/outbound rules, change permissions, and application impact.

## 6. Security Groups Compared to Other Defense Layers

| Mechanism | Typical Location/Target Protected | Stateful? | Key Differences |
|---|---|---|---|
| **AWS Security Group** | Supported ENIs/workloads in VPC | Primarily stateful | Allow-only, union across multiple SGs; close to resources. |
| **AWS Network ACL (NACL)** | Subnet boundary | Stateless | Has allow/deny, rule order, and separate bidirectional evaluation; requires ephemeral port handling. |
| **Host firewall** | VM/server operating system | Depends on OS and rules | Enforces directly on host; can bind policies to processes/services and addresses. |
| **Network firewall/NGFW** | Flows crossing the device's network point | Depends on product | Deep inspection, app filtering, IPS, deny rules; depends on path traversing firewall. |
| **WAF** | HTTP/HTTPS at application layer | Request-content based | Controls paths, headers, payloads, and HTTP attack patterns; does not replace SGs. |
| **IAM, authN/authZ** | Identities and service/resource permissions | Not a network firewall | Decides *who* can perform *which action* after an appropriate connection exists. |
| **VPN, mTLS** | Authenticated channel/session | Does not directly replace SGs | Protects connection, endpoint identities, and/or path; still requires access-scope policies. |

For example, if a subnet's network ACL allows all flows, a security group can still restrict ports reaching an API. If the SG allows TCP `5432` from the app but the database lacks account authentication, someone controlling an allowed app server can still try to access data. This shows that **network reachability differs from data access authorization**.

### 6.1. Why Doesn't a Security Group Replace a Private Subnet?

A subnet is considered private primarily because of its routing architecture and Internet reachability, not just its name tag. An SG limits permitted connections when traffic reaches an ENI, but it does not define routing or create address boundaries on its own. To ensure a database is genuinely non-public, verify all of:

- Whether the database has a public IP/public endpoint, and which network it belongs to.
- Route tables, Internet gateways, NAT, peering, transit gateways, or VPNs.
- SGs, NACLs, and firewalls at every segment along the path.
- Authentication, TLS, database permissions, and application connection policies.

A strict SG is necessary, but it is not the sole condition to declare a resource “private.”

## 7. Inbound/Outbound Rules and Common Design Mistakes

### 7.1. Overly Broad Inbound Rules

Rules to prioritize for review:

```text
Ingress TCP/22     source 0.0.0.0/0    # SSH from all IPv4
Ingress TCP/3389   source ::/0         # RDP from all IPv6
Ingress TCP/3306   source 0.0.0.0/0    # Public MySQL
Ingress TCP/5432   source 0.0.0.0/0    # Public PostgreSQL
Ingress ALL        source 0.0.0.0/0    # Open all IPv4 protocols
```

Not every `0.0.0.0/0` is wrong: a public frontend may need HTTPS from many networks. However, for administrative and database ports, restrict sources to an authorized bastion/VPN, workload SG, or management network. Moving SSH from port `22` to another port **does not replace** identity and source access controls.

### 7.2. Completely Open Egress

Allowing outbound to every destination can be convenient during testing, yet in sensitive environments it increases exposure if a workload is compromised and attempts to contact external systems. Egress allowlists narrow reachability, though they are harder to maintain when applications depend on external cloud services or changing hostnames/IPs.

When designing egress:

1. Inventory all connections **initiated by the workload**, without miscounting response packets belonging to tracked inbound connections.
2. Separate fixed targets by SG reference/CIDR and dynamic targets by service/prefix list or suitable egress controls.
3. Identify requirements for DNS, time sync, telemetry, OS updates, and cloud service API calls.
4. Consider VPC endpoints, egress proxies, or a DNS Firewall if SGs cannot express domain-based policies.
5. Test in an appropriate environment, monitor errors, and remove temporary rules once verified.

**Standard SGs filter by address/protocol/port, not arbitrary hostnames or HTTP URLs.** For DNS in AWS, certain traffic to the VPC-provided DNS resolver is not blocked by SGs in the way standard network traffic is; restricting domain queries may require mechanisms such as Route 53 Resolver DNS Firewall or tailored resolver designs.

### 7.3. Source Scope Not Matching Authorized Principals

If a rule allows `10.0.0.0/8`, that scope is vastly larger than a single application subnet. If it allows `sg-application`, every workload attached to that SG gains the permitted source access. In multi-team environments, restrict SG modification permissions, govern tags, protect deployments, and audit periodically.

**Naming an SG does not create trust.** A group named `sg-trusted` does not automatically verify identities or guarantee its workloads are trustworthy.

## 8. Troubleshooting: Is the SG the Cause?

Scenario: an API in a private subnet cannot reach PostgreSQL on TCP `5432`. Avoid jumping to blame the SG immediately: a timeout can stem from SGs, NACLs, routes, listeners, DNS, database settings, or return paths.

### 8.1. Inspection Sequence

```mermaid
flowchart TD
    A[API cannot connect to DB] --> B{Does domain resolve to right IP?}
    B -- No --> C[Check DNS, endpoint, split-horizon]
    B -- Yes --> D{Do route and network path to DB exist?}
    D -- No --> E[Check subnet routes, VPN/peering/TGW]
    D -- Yes --> F{Source egress TCP/5432 and dest ingress SGs right?}
    F -- No --> G[Fix rules to minimal needed source/dest]
    F -- Yes --> H{Do NACL and other firewalls allow both ways?}
    H -- No --> I[Check ACL order, both directions, ephemeral ports]
    H -- Yes --> J{Is DB listening on that IP/port?}
    J -- No --> K[Check listener and database config]
    J -- Yes --> L[Check timeouts, TLS, auth, DB logs, and network flow logs]
```

For access through a load balancer/proxy, split **client → LB/proxy** and **LB/proxy → backend** into two separate flows. Frontend inbound being allowed does not guarantee frontend outbound and backend inbound are right.

### 8.2. Distinguishing Common Symptoms

| Observation | Likely Related To | How to Verify |
|---|---|---|
| TCP `connect` timeout; client repeats SYN without seeing SYN-ACK | SG, NACL, route, unresponsive host, return path, or capture missing packets | Cross-check ENI-attached SGs, VPC flow logs, routes, and dual-ended captures. |
| Immediate TCP RST received | No listener or component actively rejecting | Check port/bound process, host firewall, proxy, and destination-side packets. |
| TCP handshake succeeds, TLS fails | TLS version, SNI, CA, certificate/mTLS | Client/server logs and TLS config; SG already permitted initial transport flow. |
| TCP/TLS succeeds, HTTP `403` | WAF, authZ, API policy, or application | Check WAF/API/identity logs; do not blame SG blocking. |
| Intermittent connectivity | Load balancer health, differing pod/instance SGs, asymmetric routes, connection limits | Identify exact backend/ENI per attempt; compare rules and logs. |
| IPv4 works, IPv6 fails | Missing IPv6 rules, IPv6 routes/endpoints, or listener | Check `::/0`/IPv6 CIDRs, AAAA records, routing, IPv6 NACLs. |

### 8.3. Read-Only AWS CLI Commands to Inspect Configuration

These commands use the AWS CLI with appropriate profile/region and read permissions. Replace illustrative IDs with values from systems you are authorized to inspect.

```bash
# Read inbound/outbound rules of an SG.
aws ec2 describe-security-groups \
  --group-ids sg-0123456789abcdef0 \
  --query 'SecurityGroups[].{Id:GroupId,Ingress:IpPermissions,Egress:IpPermissionsEgress}'

# Identify which ENIs have the target SG attached.
aws ec2 describe-network-interfaces \
  --filters 'Name=group-id,Values=sg-0123456789abcdef0' \
  --query 'NetworkInterfaces[].{Id:NetworkInterfaceId,IP:PrivateIpAddress,Groups:Groups,Description:Description}'

# Read details of each rule currently in the SG.
aws ec2 describe-security-group-rules \
  --filters 'Name=group-id,Values=sg-0123456789abcdef0'
```

Do not read just one line in the console and jump to conclusions. For an ENI, examine **all attached SGs** and their rules; verify exact destination IP, protocol, and direction. AWS Reachability Analyzer can assist with configuration path analysis for supported cases, but it does not replace live application connectivity tests.

### 8.4. Reading VPC Flow Logs Accurately

VPC Flow Logs record traffic at the configured VPC/subnet/ENI observation scope, typically showing source, destination, port, protocol, and `ACCEPT` or `REJECT`. Keep in mind:

- `ACCEPT` indicates traffic was permitted at the flow log's evaluation scope; it **does not prove the application read the request or authenticated successfully**.
- `REJECT` shows traffic was denied per the capture mechanism, yet **does not necessarily pinpoint which exact SG rule** caused it; NACLs or other conditions may be involved.
- Flow logs have aggregation intervals and capture/logging limitations; they are neither a packet-by-packet trace nor the sole source for verifying TCP state.
- Application logs, flow logs on the exact ENI, routes, and endpoint captures (when authorized) are still needed.

### 8.5. Why Does It Still Time Out When the SG Allows Traffic?

Even when inbound/outbound SGs permit traffic, other layers can block it:

- Route table has no path to destination, or the subnet has a forward route without a return route.
- Stateless NACL denies one direction, especially return ports.
- Service `bind` is on loopback `127.0.0.1` instead of the private IP.
- Process crashed, port is not listening, or DB is configured to accept only specific users/addresses.
- Wrong IP selected after NAT, public/private DNS mix-up, VPN tunnel, or IPv6 target.
- Proxy/LB opens a new connection from a different source than the one allowed in your SG.
- TLS/authentication error or application timeout after TCP succeeds.

The SG is one hypothesis to test along the path, not the default explanation for every failed connection.

## 9. Using Security Groups in Threat Modeling

Consider the threat: a container in the API tier is exploited. The attacker gains code execution with the ability to send traffic from that workload's network namespace. Security groups still help restrict **permitted connection targets**, but cannot replace patching, container least privilege, and data protection.

| Asset / Flow | Threat | Network Control | Complementary Layer |
|---|---|---|---|
| Internet → API/private DB | External attacker tries direct access | No public ingress rules to API/DB; proper subnet/route design | WAF/ALB, TLS, authN/authZ. |
| Frontend → API | Compromised frontend calls API unlawfully | Open only required API port from frontend SG | Service-to-service tokens, mTLS, app authorization. |
| API → Database | Abusing app privileges to read data | DB ingress only from API SG on single DB port | DB auth, least-privilege roles, audit logs, encryption. |
| API → Internet | Data exfiltration or malware C2 | Restrict egress to actual needs; proxies/VPC endpoints where suitable | EDR, logging, DNS security, architectural DLP. |
| Administrator → servers | Exposed SSH/RDP, brute force | Restrict admin sources via VPN/bastion/controlled admin tools | MFA, SSH keys/identity, IAM, session audit. |

Key point: **an SG reference describes a workload's network membership, not whether that workload has been compromised**. If the API is hijacked, it can still connect to the DB on its permitted port. Therefore, **defense in depth** still requires service-to-service authentication and authorization, intrusion monitoring, and data policies.

### 9.1. Change Control and Drift Detection

A sound operational process usually includes:

1. **Owner and purpose** for every SG/rule, documented in standard descriptions/tags.
2. **Pre-change review:** source/destination scope, protocol, port, IPv4 and IPv6 coverage, attached SGs.
3. **Automated detection of broad rules:** e.g., SSH/RDP/DB from anywhere, unjustified outbound all, or rarely used SGs still attached.
4. **Change audit trails:** who added, modified, or deleted rules; AWS environments can use CloudTrail and suitable policy assessment tools.
5. **Post-change verification:** verify permitted flows still work and disallowed flows are blocked at the right measurement points.
6. **Reclaim temporary rules:** never let a debugging shortcut become a permanent vulnerability.

When modifying security groups in live environments, account for tracked connections and datapath behavior; do not assume every existing connection drops or persists identically across all scenarios.

## 10. Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| “SG A has no inbound `5432` rule, so the DB is safe.” | Must inspect **all SGs attached to the exact ENI**, outbound rules, routes, and DB authentication. |
| “A deny rule in SG B will block an allow from SG A.” | AWS SGs are allow-only; allow rules across SGs on the same interface are unioned. |
| “Must open inbound ephemeral ports for outbound connection responses.” | With typical stateful SGs, tracked connection responses need no separate inbound rule; stateless NACLs are different. |
| “`0.0.0.0/0` allows IPv6 too.” | IPv4 and IPv6 are declared separately; `::/0` is the broad IPv6 scope. |
| “Security group allows port `443`, so HTTPS is secure.” | Port is only transport; TLS, certificates, auth, and app config must be verified. |
| “Configuring the SG alone makes the service reachable.” | Also depends on routes, NACLs, host firewalls, listeners, DNS, endpoints, and target network. |
| “SGs reference each other, so the app authenticated identity.” | SG references evaluate endpoint membership, not service/user authentication. |
| “Two VPCs with SG references can automatically talk.” | Group references do not create routes or VPC connectivity; cross-VPC support depends on features. |
| “Flow log `ACCEPT` means the HTTP request succeeded.” | Network logs do not prove TLS/HTTP outcomes or application logic. |
| “AWS Security Groups work identically to Azure NSGs or GCP firewalls.” | Purpose is similar, but rule structure, priorities, deny support, scope, and defaults differ. |

## 11. Applied Exercises

### Exercise 1: Identifying an Overly Broad Rule

An EC2 database currently has inbound `TCP 5432` from `0.0.0.0/0`. The API runs on instances with SG `sg-api`. Only the API should reach the database. How should you change it?

**Hint:** If the connectivity architecture supports SG references, replace DB inbound with `TCP 5432` from `sg-api`, review all SGs attached to the DB ENI, API outbound rules, NACLs, routes, and DB authentication. If references are unsupported across the path, consider the tightest corresponding CIDR after confirming the true source IP. Remember to check IPv6 as well.

### Exercise 2: Explaining Stateful Responses

An API server is allowed to initiate TCP `5432` to the DB. The DB's SG has no separate outbound rule for random client ports. Why can responses still return?

**Hint:** The connection was allowed by the SG and its state is tracked by the infrastructure; response packets belonging to that connection are normally permitted. Do not confuse this with stateless NACLs that inspect both directions independently.

### Exercise 3: Cannot Connect Despite SGs Looking Correct

The API has outbound TCP `5432` to the DB's SG, and the DB has inbound TCP `5432` from the API's SG, yet `connect` times out. What evidence do you need before editing the SGs?

**Hint:** Check which SGs are attached to the actual ENIs, destination IP/port, DNS address, routes, bidirectional NACLs, DB listener, OS firewall, TCP SYN/SYN-ACK, and flow logs. Confirm whether packets even reach the DB before editing rules if missing allow evidence is found.

### Exercise 4: Evaluating Two Different Flows

A frontend can send requests to the API, but the API cannot initiate a new connection to a monitoring service. Can you rely on the frontend's outbound rules to conclude the API has enough permissions?

**Hint:** No. Separate each ENI, SG, direction, and connection type. The API initiates a new flow, so it needs its own matching outbound rule along with the network path and target policy.

### Exercise 5: Threat Modeling a Compromised API

An attacker gains command execution inside the API, while the DB only allows the API's SG. Does the database SG automatically protect against all unauthorized queries?

**Hint:** No. The API workload is an authorized network source and can still call the database. You must enforce DB authentication/authorization, least-privilege roles, auditing, query limits, and monitoring.

## 12. Pre-Production Security Group Checklist

- [ ] Correct resource/ENI and the **complete set of attached SGs** have been inspected.
- [ ] Every inbound rule has a specific **source, port, protocol, and purpose**; no arbitrary broad SSH/RDP/DB rules remain.
- [ ] Egress has been inventoried: API, database, DNS, NTP, telemetry, infrastructure, and required cloud services.
- [ ] IPv4 and IPv6 rules evaluated independently; HTTP/3/UDP checked if used by services.
- [ ] SG references used within supported scope; permissions to attach/modify SGs restricted via IAM.
- [ ] Routing, subnets, NACLs, host firewalls, VPN/NAT, load balancers, and DNS align with policy.
- [ ] TLS/mTLS, authN/authZ, secrets, and application protections reviewed separately.
- [ ] Rules have owner, description, review schedule, change audit log, and temporary-rule expiry mechanisms.
- [ ] Tested that **permitted** flows work and **unauthorized** flows are blocked from proper measurement points.
- [ ] Flow logs/metrics and investigation procedures are in place for alerts or failed connections.

Security groups are simple yet high-impact tools: they turn “frontend may call API, API may call DB” into verifiable, auditable network rules. Effective protection requires combining **minimal source–destination pairs, proper stateful filtering, network segmentation, application authentication, and continuous monitoring**.
