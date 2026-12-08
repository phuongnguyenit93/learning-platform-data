# Designing Public, Private, and Data Isolation Tiers on Alibaba Cloud

> **Chapter:** VPC Networking Fundamentals
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Context:** Learn how to build and operate applications on Alibaba Cloud—from accounts, authorization, VPC, ECS, OSS, and databases to containers, serverless, and event integration. Learners practice designing secure, scalable, observable, and cost-controlled infrastructure.

When deploying a Spring Boot API, client browsers must send HTTPS requests to the application; the application must access RDS and read/write objects in OSS; and servers may need to download updates or call an external Internet API. **Not every component needs a public address.** Good network design defines Internet entry points, internal paths, where data resides, and how to block flows outside requirements.

This lesson builds a **public (ingress) → private (application) → data (data isolation)** architecture on Alibaba Cloud VPC. The focus is on layering and verifying real connectivity, because naming a vSwitch `public` or `private` does not create a security boundary on its own.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain VPC, vSwitch, CIDR, Availability Zone (AZ), route table, Security Group, and Network ACL.
2. Distinguish *inbound from Internet* traffic from *outbound from VPC resources to Internet* traffic.
3. Plan two AZs with vSwitches for ingress, app, and data without overlapping CIDRs.
4. Select Internet-facing ALB, EIP, Internet NAT Gateway, IPv4 Gateway, and VPC endpoints for the right purposes.
5. Configure source–destination–port policies for ALB → ECS → RDS and OSS access.
6. Explain why the data subnet still requires IP whitelists, RAM/bucket policies, and identity controls.
7. Test **ALLOW** and **DENY** cases, identify causes when connections fail, and monitor operational costs.

## 2. Start from Traffic Flows and Protection Requirements

Suppose a system has a Spring Boot API on ECS, RDS MySQL storing transactions, OSS storing images, and ALB serving web traffic:

| Source | Destination | Port/Protocol | Requirement |
|---|---|---|---|
| Internet clients | ALB | HTTPS/443 | **Allow** |
| ALB | ECS API | TCP/8080 via internal network | **Allow** from valid backend source |
| Internet | ECS API directly | TCP/8080 or SSH/22 | **Deny** |
| ECS API | RDS MySQL | TCP/3306 via internal endpoint | **Allow** from valid application source |
| Internet | RDS | TCP/3306 | **Deny**; do not provision public endpoint |
| ECS API | OSS | HTTPS via private/internal endpoint | **Allow** per RAM and bucket policy |
| Unauthorized RAM principal | Private OSS bucket | `GetObject` | **Deny** |
| ECS API | External API, if needed | HTTPS/443 via SNAT | **Allow controlled outbound** |
| Other ECS outside app group | RDS | TCP/3306 | **Deny** |
| Operations staff | ECS | Dedicated admin channel | Only via authorized admin method |

Four layers must be evaluated separately: **addressing and routes**, **traffic filtering**, **identity authentication**, and **data permissions**. An ECS having only a `10.x.x.x` IP does not mean it cannot reach the Internet; an RDS with a private endpoint does not automatically deny every host in the VPC. Both depend on additional controls.

## 3. Core Concepts of Alibaba Cloud VPC

### 3.1. VPC, vSwitch, and Local Routes

- **VPC:** A **Region**-isolated virtual network with private address ranges, a vRouter, vSwitches, and route tables.
- **vSwitch:** A subnet belonging to **one AZ** of a VPC. ECS instances and supported resources receive private IP addresses allocated from the vSwitch.
- **Route table:** Determines the next hop to a destination CIDR; each vSwitch attaches to one route table. A system route table is created by default for the VPC, and custom route tables can differentiate paths.
- **Local route:** A system route enabling vSwitches in the same VPC to exchange private traffic when other control mechanisms permit.
- **Security Group (SG):** Virtual firewall attached to supported ECS/ENIs, inspecting inbound/outbound traffic; **stateful**.
- **Network ACL (NACL):** Network control at the vSwitch level for supported ENI scope; **stateless**.

**Key implication:** placing app ECS in `vsw-app` and RDS in `vsw-data` **does not automatically block** the app or other hosts in the VPC from reaching data. Local routes still exist. You must configure RDS whitelists, SGs, ACLs (where effective on the exact resource), and data access permissions.

### 3.2. When Is a vSwitch Considered Public vs. Private?

In Alibaba Cloud, `public`/`private` generally describes the **intent and actual connectivity** of a segment:

- Do resources have public IPs/EIPs or Internet-facing endpoints?
- Does the route table have a path to the Internet, NAT, or an IPv4 Gateway?
- Are SGs, NACLs, listeners, and service policies open to the Internet?
- Are there public IPv6, DNAT, proxies, VPNs, or other external VPC connections?

In the model using an **IPv4 Gateway**, Alibaba Cloud documentation defines a *public vSwitch* as having a `0.0.0.0/0` route to the IPv4 Gateway, and a *private vSwitch* as lacking such a route. Private resources needing outbound access may have a route to an Internet NAT Gateway. This model **does not mean** every VPC has IPv4 Gateway enabled: in other configurations, EIP/public endpoint connectivity behaves differently.

Do not change routes or enable an IPv4 Gateway in a live VPC serving users without careful evaluation: activating the gateway changes Internet access mode and can break connectivity if misconfigured.

**Never classify by name alone.** An ECS in `vsw-private` that has an EIP, wide inbound rules, and a valid public path can still be reached directly. An ECS without an EIP yet covered by SNAT can **initiate outbound connections** without accepting Internet-initiated inbound connections.

## 4. Three-Tier Architecture for a Spring Boot Application

```mermaid
flowchart TB
    Client["Internet Client"] -->|"HTTPS :443"| ALB["Internet-facing ALB\nPublic ingress"]
    ALB -->|"TCP :8080 private"| AppA["ECS API Zone A\nPrivate application"]
    ALB -->|"TCP :8080 private"| AppB["ECS API Zone B\nPrivate application"]
    AppA -->|"TCP :3306 internal"| DB["RDS MySQL HA\nPrivate endpoint + IP whitelist"]
    AppB -->|"TCP :3306 internal"| DB
    AppA -->|"HTTPS + RAM role"| OSS["Private OSS bucket\nInternal/gateway endpoint"]
    AppB -->|"HTTPS + RAM role"| OSS
    AppA -->|"Outbound if needed"| NAT["Internet NAT Gateway\nSNAT + EIP"]
    AppB -->|"Outbound if needed"| NAT
    NAT -->|"HTTPS"| External["External API"]
    Admin["Administrator"] -.->|"VPN or authorized channel"| Manage["Private admin channel"]
    Manage -.-> AppA
    Manage -.-> AppB
```

The model defines clear boundaries:

| Tier | Components | Rules |
|---|---|---|
| **Public ingress** | Internet-facing ALB, HTTPS listener, TLS certificate | Expose only approved public ports/services |
| **Private application** | ECS/ACK workloads in private vSwitches | No EIP per backend; receive from ALB, communicate with data internally |
| **Data** | RDS inside VPC, private OSS bucket via endpoint | No public RDS endpoint; data controlled by IP, identity, and policy |
| **Management** | VPN/bastion/supported management solution | IAM/RAM, MFA, audit; no public SSH on all ECS instances |

ALB is chosen because the application handles public HTTP(S) traffic; if the workload is pure TCP or internal-only, consider NLB or an internal-facing load balancer. If using containers or serverless, replace ECS with the VPC connectivity mechanism supported by ACK, SAE, or Function Compute.

### 4.1. CIDR Allocation and Two AZs

Example plan for VPC `10.42.0.0/16`:

| AZ | Purpose | vSwitch Name | CIDR | Example Resources |
|---|---|---|---|---|
| Zone A | Public ingress | `vsw-ingress-a` | `10.42.0.0/24` | ALB zone attachment |
| Zone B | Public ingress | `vsw-ingress-b` | `10.42.1.0/24` | ALB zone attachment |
| Zone A | Application | `vsw-app-a` | `10.42.10.0/24` | ECS API A |
| Zone B | Application | `vsw-app-b` | `10.42.11.0/24` | ECS API B |
| Zone A | Data | `vsw-data-a` | `10.42.20.0/24` | Supported data resources |
| Zone B | Data | `vsw-data-b` | `10.42.21.0/24` | Appropriate HA data plan |
| Optional | Management | `vsw-mgmt` | `10.42.30.0/24` | Internal admin tools |

The ranges above are illustrative, **not a default configuration**. Before creating them, verify there is no overlap with other VPCs, IDC/on-prem, VPN, or CEN/Transit Router, and ensure sufficient IPs for scaling. For ACK, calculate IP requirements for workers, Pods, ENIs, and rolling updates rather than mechanically using `/24`.

VPC is a Region-level resource, while vSwitch is a Zone-level resource. Two Zones reduce dependency on a single Zone outage, yet **do not automatically** make RDS or backends HA: you still need product configuration, health checks, instance count, replication, and failover.

## 5. Route Tables: Separating Inbound and Outbound Paths

### 5.1. Common Route Types

| Destination Route | Next Hop | Purpose |
|---|---|---|
| VPC vSwitch CIDRs | `Local` (system route) | Internal communication between subnets |
| `0.0.0.0/0` | Internet NAT Gateway | Outbound via SNAT for configured segments |
| `0.0.0.0/0` | IPv4 Gateway (when using this feature) | Internet access per public vSwitch pattern |
| On-prem or other VPC CIDR | VPN/peering/Transit Router per architecture | Multi-network private/hybrid connectivity |
| Supported cloud service destination prefix | VPC gateway endpoint / service route | Access OSS or private services as supported |

**Each vSwitch attaches to only one route table at a time**, though multiple vSwitches can share a single table. To give app and data different default routes, attach separate custom route tables to each group.

### 5.2. Sample Route Tables by Tier

| Route Table | vSwitches Using It | Example Default Route | Intent |
|---|---|---|---|
| `rt-ingress` | `vsw-ingress-a/b` | To IPv4 Gateway **if design enables IPv4 Gateway** | Internet-facing ingress |
| `rt-app` | `vsw-app-a/b` | To Internet NAT Gateway **if Internet calls are needed** | Application outbound via SNAT |
| `rt-data` | `vsw-data-a/b` | **Do not add** default Internet route | Avoid unnecessary public outbound |
| `rt-mgmt` | `vsw-mgmt` | VPN/NAT/private path per policy | Controlled management |

This table is an **architectural template** and must be adapted to how EIP/ALB/IPv4 Gateway operate in the actual account and Region. If IPv4 Gateway is not enabled, do not add a route pointing to a nonexistent gateway. Modifying `0.0.0.0/0` on the system route table can affect every vSwitch attached to it.

**Lacking a default route to the Internet is not enough to isolate data**: Local routes between vSwitches still exist, so policies on the data services themselves remain necessary.

## 6. Public Tier: Designing an Internet-Facing ALB

To serve API clients:

1. Create an **Internet-facing ALB** in the right Region, selecting two supported Zones/vSwitches.
2. Create an **HTTPS/443** listener and configure a valid TLS certificate for the hostname.
3. Create a server group containing the backend ECS instances at their private IPs and port `8080`.
4. Configure health checks against a suitable endpoint, such as `/actuator/health/readiness` (adjust for Spring Boot Actuator, access controls, and real health logic).
5. Allow ALB to reach backends via proper SGs/ACLs, checking exact source IPs or ALB SG reference support.
6. Enable logging/monitoring and application protection (authentication, WAF, rate limiting) as required.

An **Internet-facing ALB** is reachable both publicly and internally; an **internal-facing ALB** is reachable only over private networks. Public ALBs can incur instance, LCU, EIP, and Internet traffic charges. Backend ECS instances do not need EIPs to serve requests forwarded by ALB.

For backend APIs, never open `0.0.0.0/0:8080` merely because ALB health checks are failing. First determine how ALB sends requests to backends and adjust the exact SG/ACL/port.

## 7. Private Tier: Outbound via Internet NAT Gateway

Private ECS instances sometimes need to download updates or call external partner APIs. An **Internet NAT Gateway with SNAT** lets private sources share one or more EIPs for outbound traffic.

Logical steps:

1. Create an Internet NAT Gateway and attach EIPs matching required capacity/scale.
2. Create **SNAT entries** matching the source vSwitches or ECS instances—for example, `10.42.10.0/24` and `10.42.11.0/24`.
3. In custom `rt-app`, add route `0.0.0.0/0` with the NAT Gateway as next hop. For system route tables, inspect auto-added routes and current state.
4. Check SG outbound rules for HTTPS or approved destinations.
5. From the API ECS, verify egress IP; typically it shows the NAT's EIP.
6. Do not create SNAT entries for `vsw-data-a/b` if the data tier does not require Internet access.

**Both conditions are necessary:** a route pointing to NAT and an SNAT entry matching the source. If you add a new vSwitch later, SNAT entries may **not automatically** cover it, leaving the route in place while ECS instances still fail to reach the Internet.

**SNAT vs. DNAT:** SNAT handles connections **initiated from inside going outward**. It does not open a path for the Internet to initiate inbound connections to ECS. DNAT is a separate inbound mapping, created only when genuinely required and technically approved. For application HTTP(S), prefer ALB as ingress.

When used alongside **IPv4 Gateway**, NAT requires compatible configuration (such as NAT mode per product documentation) and private routes must point properly to NAT. Never enable IPv4 Gateway on a running VPC without testing its impact on all inbound/outbound paths.

## 8. Security Groups and Network ACLs: Two Different Scopes

### 8.1. Security Group for Application ECS

Security Groups (**stateful**) protect supported ECS/ENIs. When a session is permitted into an ECS, replies within that session are handled via connection state.

| Target | Direction | Protocol/Port | Expected Source or Destination | Objective |
|---|---|---|---|---|
| ALB | Inbound | TCP/443 | Internet to listener | Allow |
| `sg-app-api` | Inbound | TCP/8080 | ALB backend source confirmed per product | Allow |
| `sg-app-api` | Inbound | TCP/8080 | Other sources | Do not add rule |
| `sg-app-api` | Inbound | TCP/22 or 3389 | Internet | Do not add rule |
| `sg-app-api` | Outbound | TCP/3306 | RDS internal endpoint/appropriate IP | Allow |
| `sg-app-api` | Outbound | TCP/443 | OSS endpoint or approved API | Allow per requirement |
| `sg-app-api` | Outbound | Unrelated to workload | Other destinations | Restrict if policy permits |

The ALB backend source must be verified based on ALB type, forwarding configuration, and security-group reference support in that Region. Do not guess that the source IP is always the ALB vSwitch or client IP. Inspect logs/flows if needed.

If an SG already has a broad outbound `0.0.0.0/0` rule, **adding a narrow allow rule does not revoke the broad allow**. Review existing rules and all SGs attached concurrently to the resource.

### 8.2. Network ACL at the vSwitch Level

Network ACLs (**stateless**) apply to ENIs inside a vSwitch within supported service scope, using prioritized ingress/egress rules. Both **request and return traffic** must be allowed; for example, inbound TCP/8080 may need an outbound rule to the client's *ephemeral ports*. A misconfigured ACL return direction causes connection timeouts even when SGs allow it.

| Difference | Security Group | Network ACL |
|---|---|---|
| Scope | Supported ECS/ENI | ENIs in associated vSwitch |
| Stateful | Yes | No |
| Return traffic | Handled by state | Needs matching reverse rule |
| Purpose | Fine-grained workload control | Segment guardrail |
| Things to watch | Allow/Deny rules and multiple SGs | Priority, direction, return ports, ENI scope |

**Important NACL limitation:** according to Alibaba Cloud, NACLs do not directly control **RDS and CLB**, because those resources do not use ENIs within the NACL enforcement scope described above. NACLs also do not block traffic between ECS instances inside the same vSwitch the way a host-to-host firewall would. For RDS, use the service's **IP whitelist/VPC** and database authentication.

## 9. RDS Data Tier: Private Endpoint, IP Whitelist, SQL Accounts

To ensure RDS MySQL serves only the application:

1. Deploy RDS in the appropriate VPC and vSwitch/Zone per engine capabilities; choose an HA option when needed.
2. Use the RDS **internal endpoint**; do not create a public endpoint unless there is an explicit, approved requirement.
3. In the **IP whitelist**, allow only the API ECS private IPs or genuinely needed application source CIDRs—for example `10.42.10.0/24` and `10.42.11.0/24` in the lab.
4. When the system has a small number of hosts with stable IPs, use the specific IP set to narrow beyond the full CIDR.
5. Use least-privilege database users, TLS, secret management, and rotation per service capabilities.
6. For migration jobs, grant temporary paths and whitelists only for the responsible identity/resource, then revoke afterward.

The Spring Boot configuration example below uses **placeholders**; never put real passwords into files:

```yaml
spring:
  datasource:
    url: jdbc:mysql://<rds-internal-host>:3306/appdb?useSSL=true
    username: <USERNAME_FROM_SECRET_STORE>
    password: <PASSWORD_FROM_SECRET_STORE>
```

In real deployments, read sensitive values from a secret manager or protected environment variables and configure TLS verification per the JDBC driver/RDS certificate. **Whitelists do not replace SQL privileges** and cannot enable connections from sources lacking a route.

A TCP connection to RDS that succeeds followed by a rejected SQL login is a **database authentication/privilege** issue; timeouts usually require investigating DNS, routes, IP whitelists, and network policies first. Never open a `0.0.0.0/0` whitelist as a "quick fix."

## 10. OSS: Data in an Independent Service, Not Inside a vSwitch

**An OSS bucket does not reside inside a vSwitch like an ECS.** A bucket has a Region, endpoints, and ACL/RAM/bucket policy controls. When an application reads/writes OSS, both the **network path** and **data permissions** must be protected:

1. Set the bucket ACL to **private**; do not enable anonymous/public read outside approved requirements.
2. Grant application permissions via **RAM roles** and temporary credentials rather than root/long-term AccessKeys.
3. For ECS in the same Region, use the **OSS internal endpoint** where suitable and verify DNS resolves to the internal path.
4. In supported Regions, you can use a **VPC gateway endpoint for OSS**. Gateway endpoints inject a route to the service prefix into selected route tables and allow restriction via endpoint policies.
5. When restricting access to a single VPC, configure a **bucket policy** with the `acs:SourceVpc` condition and test from both allowed and disallowed sources.
6. Note that an explicit Deny in a bucket policy can even affect the bucket owner and backup/cross-account jobs; test on a lab bucket first.
7. Use HTTPS, server-side encryption, logging, and object/prefix permissions tailored to requirements.

**No NAT does not mean no OSS access.** Alibaba Cloud provides private paths to cloud services, internal endpoints, and gateway endpoints. Gateway endpoints for OSS are currently supported in specific Regions; check Region support before designing a dependency on them.

### 10.1. Example RAM Policy to Read Images from OSS

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:ListObjects",
      "Resource": "acs:oss:*:*:demo-app-private-data"
    },
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:demo-app-private-data/images/*"
    }
  ]
}
```

This example allows listing objects in the sample bucket and reading only objects under `images/`. **Restricting `GetObject` by prefix does not mean `ListObjects` is restricted to the same prefix**; if needed, add the appropriate condition per OSS documentation. The policy does not restrict VPC source on its own, so bucket/endpoint policies are still needed for network-source requirements.

When the OSS console shows `AccessDenied` while the SDK reads objects fine, the console may simply lack auxiliary API permissions to list buckets; find the exact action rather than granting `oss:*`.

## 11. Three-Tier Lab Deployment Procedure

**Preparation:** an authorized Alibaba Cloud Region and account, a RAM identity with appropriate permissions, a new VPC `10.42.0.0/16` (if no network conflict), approved lab budget, an external client machine for testing, and one or two ECS instances for internal testing.

### Step 1 — Create VPC and vSwitches

1. Open **VPC console → VPCs → Create VPC**.
2. Name it `vpc-app-lab` with CIDR `10.42.0.0/16`; record Region and VPC ID.
3. Create six vSwitches per the table in Section 4.1; confirm AZs, CIDRs, and assignable IP counts.
4. Apply lab tags and plan cleanup steps afterward to avoid ongoing charges.
5. Do not assign EIPs to application ECS instances or RDS.

### Step 2 — Create Route Tables and NAT if Needed

1. Inspect the **system route table** and automatic VPC `Local routes`.
2. Create custom `rt-app` and `rt-data` if different outbound paths are needed; associate them with the right vSwitches.
3. Do not add a default Internet route to `rt-data`.
4. If outbound is required, create an Internet NAT Gateway + EIP, configure SNAT for the two app vSwitches, and route `0.0.0.0/0` from `rt-app` to NAT.
5. Before touching IPv4 Gateway, confirm whether the architecture requires it and assess impacts on all existing routes/public endpoints.

### Step 3 — Create Private ECS and Public ALB

1. Create two ECS instances in `vsw-app-a/b` without assigning direct EIPs/public IPs.
2. Attach `sg-app-api` and deploy an HTTP application on `8080`.
3. Create an Internet-facing ALB across two supported Zones with a server group containing the private ECS instances.
4. Configure an HTTPS listener, TLS, and health checks.
5. Allow ALB's actual backend source to TCP/8080; verify backends become healthy.
6. Use a private management channel instead of opening SSH to the Internet.

### Step 4 — Create Data Services and Restrict Sources

1. Create RDS in the VPC using an internal endpoint and whitelist only the app source.
2. Create a private OSS bucket, attach a RAM role to the workload, and set resource-scoped policies.
3. Configure the SDK/application to use the OSS internal endpoint or gateway endpoint per Region and requirement.
4. Never store database passwords, AccessKeys, or STS tokens in `application.yml`, Git, or logs.

### Step 5 — Set Up Monitoring and Availability

1. Monitor ALB listener/backend health, API access logs, and ECS metrics.
2. Monitor NAT/EIP, RDS connections, and OSS error codes in CloudMonitor or suitable tools.
3. Use ActionTrail for resource configuration changes; consider VPC Flow Logs for supported ENIs/vSwitches.
4. Configure RDS HA and multi-AZ backends per SLA targets; **two data vSwitches alone do not make the DB HA**.
5. Track costs for ALB, EIP, NAT, RDS, logs, and cross-Zone/cross-Region transfer if applicable.

## 12. Real-Path Verification Matrix

An architecture is verified only when testing both **valid actions** and **denied access**.

| Case | Source | Target / Action | Expected Result |
|---|---|---|---|
| T1 | Internet | ALB HTTPS/443 | **ALLOW** |
| T2 | Internet | ECS API private IP / port 8080 | **DENY** or no public path |
| T3 | ALB | ECS API TCP/8080 and health check | **ALLOW**, backend healthy |
| T4 | ECS API | RDS internal endpoint TCP/3306 | **ALLOW** |
| T5 | Another lab ECS outside whitelist | RDS TCP/3306 | **DENY** / timeout |
| T6 | Internet | Public RDS endpoint | Does not exist / not provisioned, **DENY** |
| T7 | ECS API with RAM role | Authorized OSS `GetObject` | **ALLOW** |
| T8 | Other unauthorized principal | Private bucket `GetObject` | **DENY** |
| T9 | App ECS | External HTTPS API via SNAT | **ALLOW** if permitted by design |
| T10 | Data ECS without public IP/egress route | External Internet connection | **DENY** |
| T11 | Internet | SSH/22 on ECS API | **DENY** |
| T12 | Simulated Zone A backend outage in lab | ALB continues serving Zone B | **PASS** if full HA and health checks are configured |

Use independent test sources and state conditions clearly. For T10, ensure the test machine has no alternate routes, EIP, proxy, or public IPv6 path. Perform T12 only in an authorized lab with a recovery plan.

### 12.1. Verification Commands from Linux ECS

```bash
# Inspect private IP and routes on ECS
ip -brief address
ip route

# Check DNS resolution of RDS internal endpoint
getent hosts <rds-internal-host>

# Check TCP to RDS (does not verify SQL auth)
nc -vz -w 3 <rds-internal-host> 3306

# Check internal API at actual endpoint
curl --connect-timeout 5 -I http://<app-private-ip>:8080/actuator/health/readiness

# Run only if subnet is designed for Internet outbound via NAT
curl --connect-timeout 5 https://ifconfig.me
```

Interpret results layer by layer:

- DNS returning an IP does not prove TCP will succeed.
- `nc` succeeding does not prove MySQL login succeeds.
- HTTP 401/403 is an application authorization response, different from a TCP timeout.
- `curl ifconfig.me` when egressing via SNAT usually returns the NAT's EIP; run only in environments permitted outbound access.
- There is no need to attempt connecting directly to `10.42.x.x` from the Internet if the VPC has no corresponding public path.

### 12.2. Lab Report Template

```text
VPC / CIDR: vpc-app-lab / 10.42.0.0/16
Ingress: Internet-facing ALB / HTTPS 443
App: vsw-app-a + vsw-app-b / ECS without EIP
Data: Private RDS + app whitelist / private OSS + RAM role
NAT: SNAT for app only if needed
T1/T2/T3/T4: ALLOW / DENY / ALLOW / ALLOW
T5/T6/T7/T8: DENY / DENY / ALLOW / DENY
T9/T10/T11: Per design / DENY / DENY
T12: PASS if HA plan tested
Deviations: source → destination:port, route, SG/NACL, whitelist, policy, logs
```

Never save passwords, MFA codes, STS tokens, AccessKeys, personal data, or customer data in lab reports.

## 13. Fix Faults by Layer Instead of Opening All Permissions

| Symptom | Causes to Rule Out |
|---|---|
| Website DNS does not reach ALB | DNS record, hostname, listener, certificate, layer-7 protection |
| ALB returns `502/503` | Unhealthy backend, wrong port, SG/ACL, app error, health check |
| Private ECS cannot reach Internet | Missing `0.0.0.0/0` → NAT, missing SNAT entry for new vSwitch, outbound SG |
| NAT works yet ECS is publicly reachable | EIP/DNAT or another public path exists; SNAT does not create inbound |
| App times out connecting to RDS | Wrong internal endpoint/Region/VPC, IP whitelist, DNS, or route |
| Opened NACL yet RDS still unreachable (or reachable when blocked) | NACL does not directly control RDS; check service IP whitelist |
| OSS `AccessDenied` | RAM role, bucket/endpoint policy, explicit Deny, object ARN, SourceVpc |
| OSS goes over Internet despite private app | SDK using public endpoint, wrong DNS or Region |
| Connection to another VPC times out | Overlapping CIDRs, missing bidirectional routes, CEN/VPN/peering, SG |
| App has route yet TCP times out | SG/NACL, NACL missing return traffic, backend not listening |
| Zone B gets no traffic when Zone A fails | Only one backend, missing health check, missing resource/data HA |

**Investigation method:** source/destination/port → DNS/IP → route → Security Group/NACL → RDS/OSS/RAM controls → application logs. Opening `0.0.0.0/0` in an SG or RDS whitelist to mask symptoms can create a larger vulnerability than the original fault.

## 14. Design Mistakes and Cost Pitfalls

1. **Assuming renaming a vSwitch to "private" is enough.** Must check routes, EIPs, ALB/DNAT, SGs, ACLs, IPv6, and endpoints.
2. **Assuming a data subnet without a default route is completely isolated.** Local routes inside the VPC still allow traffic; data-layer access controls are needed.
3. **Placing both backends and data in one vSwitch.** Hard to apply guardrails and separate by AZ; many environments require clearer segmentation.
4. **Opening SSH/3389 directly to ECS.** Increases Internet attack surface and hinders auditing; use RAM/MFA-protected management channels.
5. **Confusing stateful SG with stateless NACL.** Can accidentally drop return packets, causing backend timeouts.
6. **Attaching EIPs to every backend.** Unnecessary with ALB and NAT; expands attack surface and can raise costs.
7. **Enabling overly broad OSS `Deny` policies.** Can lock out backup jobs and admin actions; test on a lab bucket first.
8. **Measuring HA solely by creating two vSwitches.** Requires at least two active backends, RDS HA/failover, and proper routing.
9. **Ignoring public egress and multi-AZ costs.** ALB, EIP, NAT, traffic, logging, backups, and cross-AZ/cross-Region data transfer can all generate charges.
10. **Neglecting long-term CIDR governance.** Overlapping VPC/IDC CIDRs hinder VPN/CEN/peering and can force network redesigns.

## 15. Capstone Exercise

**Scenario:** A team deploys an Internet-facing Spring Boot API, stores transactions in RDS, stores images in OSS, and occasionally calls an external payment API. Requirements include surviving a single ECS/Zone failure, restricting database connectivity, and auditing Internet traffic.

**Tasks:**

1. Draw **Internet → HTTPS ALB → private ECS → private RDS / private OSS**, plus NAT for outbound.
2. Plan CIDRs in VPC `10.42.0.0/16` across two AZs and three tiers, explaining reserve ranges.
3. Build route tables for ingress/app/data, clearly stating both with and without IPv4 Gateway models.
4. Specify SG rules for ECS and, if using NACL, include return paths.
5. Provision RDS with a private endpoint and whitelist only the app source CIDR; create a least-privilege database user.
6. Provision a private OSS bucket, a prefix-scoped read/write RAM role, and a Region-appropriate private endpoint.
7. Design SNAT only for ECS needing Internet access and ensure the data tier has no Internet access.
8. Execute the T1–T12 verification matrix in an authorized lab, explaining any deviations from expected results.
9. Identify single points of failure, the multi-AZ plan, and a cost source breakdown covering ALB/EIP/NAT/data/logs.

**Deliverables:** architecture diagram, CIDR table, route tables, SG/NACL/whitelist rules, OSS permissions, ALLOW/DENY matrix, and cost control checklist. Redact account IDs and sensitive info in configuration screenshots.

**Pass criteria:** Internet enters only via ALB; API ECS has no direct public IP; RDS exposes no public endpoint; OSS is private and accessed only by valid identities; SNAT supports outbound only as needed; at least one deny case is verified at each relevant tier.

### Self-Check Questions

1. **Do two vSwitches in the same VPC with different CIDRs automatically block each other?** No. Local routes still exist; SGs, data-service controls, and other safeguards are required.
2. **Can an ECS without an EIP reach the Internet via SNAT?** Yes, if routes, SNAT entries, and outbound policies match.
3. **Does SNAT allow the Internet to initiate direct calls into ECS?** No; that requires a purposeful ingress/public listener or DNAT.
4. **Why not rely on a vSwitch NACL as the sole firewall for RDS?** NACLs apply to ENIs within supported scope, not directly to RDS; VPC/IP whitelists and DB privileges must be used.
5. **Which data vSwitch does an OSS bucket belong to?** None in the way an ECS does; OSS is an endpoint-accessed service governed by ACLs and policies.
6. **Without a `0.0.0.0/0` default route, is the data tier guaranteed to be fully isolated?** Not yet. VPC local routes and private paths can still allow access.
7. **If the API reads RDS fine yet Internet clients cannot reach the app, where should you look?** DNS, ALB listener/health check, ALB → ECS path, and SGs.
8. **What if a NAT route exists yet the API cannot reach the Internet?** Could be a missing SNAT entry, outbound SG, or route table attached to the wrong vSwitch.

## 16. Official Alibaba Cloud Documentation

The links below detail features and settings by Region/version. Cross-reference them before production deployment:

1. [VPC — VPCs and vSwitches](https://www.alibabacloud.com/help/en/vpc/vpc-and-vswitch): Region/Zone hierarchy and network addressing.
2. [VPC — Plan networks](https://www.alibabacloud.com/help/en/vpc/vpc-network-planning): CIDR planning, private/public design.
3. [VPC — VPC route tables](https://www.alibabacloud.com/help/en/vpc/vpc-route-table/): system/custom routes, Local, IPv4 Gateway, NAT.
4. [VPC — Internet access for VPC resources](https://www.alibabacloud.com/help/en/vpc/public-network-access/): EIP and IPv4 Gateway models.
5. [NAT Gateway — Use an Internet NAT gateway](https://www.alibabacloud.com/help/en/nat-gateway/user-guide/use-internet-nat-gateway-for-public-network-access): route and SNAT configuration.
6. [VPC — Access control](https://www.alibabacloud.com/help/en/vpc/access-control): Security Groups and NACLs.
7. [VPC — Network ACL overview](https://www.alibabacloud.com/help/en/vpc/network-acl-overview): stateless rules, resource/ENI limits.
8. [ALB — Change the network type](https://www.alibabacloud.com/help/en/slb/application-load-balancer/change-the-network-type-of-an-alb-instance): Internet-facing and internal-facing ALB.
9. [VPC — Private access to Alibaba Cloud services](https://www.alibabacloud.com/help/en/vpc/vpc-connection-to-cloud-service): OSS gateway endpoint and PrivateLink.
10. [OSS — Permissions and access control](https://www.alibabacloud.com/help/en/oss/user-guide/permissions-and-access-control-overview): private buckets, RAM, and bucket policies.
11. [OSS — Bucket policy](https://www.alibabacloud.com/help/en/oss/user-guide/oss-bucket-policy): `acs:SourceVpc` condition and network controls.
12. [RDS — Network isolation](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-sql-server/network-isolation): example of private endpoint and whitelist mechanisms; check the actual MySQL engine documentation when deploying.

**Remember:** Public/private is the **result of addressing, routes, and connectivity policies**; a vSwitch is a subnetting unit, while data isolation requires **RAM/DB permissions and service-native controls**. Always test both Internet → ALB → app and app → RDS/OSS/NAT to confirm the three-tier design is enforced.
