# VPC Endpoints and Accessing Services via PrivateLink on Alibaba Cloud

## 1. Context: Why Do We Need Private Service Access Points?

In an Alibaba Cloud system, ECS servers or Spring Boot apps running on ACK often need to call other services: internal APIs, OSS, event-processing services, or partner services. If the application goes through a public endpoint, the operations team must account for Internet egress, NAT/EIP, firewall policies, authentication, encryption, and resource exposure.

Alibaba Cloud **PrivateLink** lets a **service consumer** access an **endpoint service** (a shared service) through a **VPC endpoint** over a private network. With an **interface endpoint**, the consumer sees an entry point with a private IP address directly inside its own VPC; traffic sent to that entry point is forwarded by PrivateLink to the target service. As a result, a provider can expose an API to designated VPCs/accounts without assigning a public IP to that API.

This lesson belongs to the **VPC Networking Fundamentals** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Its content connects directly to designing secure, scalable infrastructure on Alibaba Cloud: VPC, vSwitch, ECS, OSS, RAM, load balancers, containers, serverless, observability, and cost control.

After this lesson, learners can:

1. Distinguish **VPC endpoint, endpoint service, and service resource**.
2. Explain traffic flows between a consumer VPC and a provider VPC, including across accounts.
3. Know when to use an **interface endpoint** versus considering gateway endpoints, peering, CEN, or NAT.
4. Design DNS, security groups, whitelists, application authentication, and multi-zone availability.
5. Build a hands-on model, verify with DNS/HTTPS, diagnose errors, and estimate PrivateLink costs.

> Scope note: Examples describe architectural mechanisms; console button names, supported service lists, regions/zones, quotas, and pricing schedules must be checked in your deployment account/region. Alibaba Cloud documentation updated in 2026 supports certain **cross-region** PrivateLink connections, though this does not mean every endpoint service or every region pair is supported.

## 2. Core Concepts to Understand

### 2.1. VPC and Service Entry Points

A **Virtual Private Cloud (VPC)** is a customer-configured virtual network in Alibaba Cloud. Inside a VPC, you place vSwitches, route tables, security groups, and resources such as ECS, load balancers, or databases. By default, separate VPCs cannot exchange network traffic with each other.

A **VPC endpoint** is an access-point object from a consumer VPC to a target service. With PrivateLink's **interface endpoint**, the system creates **Elastic Network Interfaces (ENIs)** inside selected vSwitches/zones and assigns IPs from the consumer VPC's private address space. Applications call the endpoint's DNS/IP rather than routing directly to servers in the provider VPC.

An **Endpoint service** is an object created by the provider to publish a service accessible over PrivateLink. For self-managed services, the endpoint service typically binds to a supported load balancer as its **service resource**.

### 2.2. Components and Responsibilities

| Component | Owned By | Primary Responsibility |
| --- | --- | --- |
| Service provider | API/service provider | Operates backends, load balancer, endpoint service, sharing rules |
| Service consumer | API/service caller | Creates endpoint in VPC, configures security groups, DNS, and clients |
| Endpoint service | Provider | Publishes service, service name, service resource, allowlist, and connection approval |
| Service resource | Provider | NLB, ALB, or CLB forwarding to backends; GWLB serves network appliances |
| Interface endpoint | Consumer | Creates private ENI/IP in selected vSwitches; serves as service entry point |
| Endpoint connection | Link between sides | Represents connection requests, approvals, and operational state |
| Endpoint DNS | Used by consumer | Domain name for apps to locate entry point; can be general or zonal |
| RAM / endpoint security group / ACL | Scoped to each side | Controls who can create objects and which traffic passes through |
| Applications and authentication | Both sides | TLS, tokens, business authorization, abuse prevention, audit |

**Core takeaway:** PrivateLink provides **an access path to a published service**. It does not turn two VPCs into a shared network where arbitrary IPs and arbitrary ports are reachable.

### 2.3. Visual Relationship

~~~mermaid
flowchart LR
  subgraph CA["Account A - Consumer"]
    subgraph VA["Consumer VPC"]
      APP["Spring Boot on ECS / ACK"]
      EP["Interface endpoint<br/>ENI + Private IP"]
      APP -->|"HTTPS / TCP"| EP
    end
  end
  subgraph PB["Account B - Provider"]
    ES["Endpoint service<br/>allowlist + connection approval"]
    subgraph VP["Provider VPC"]
      LB["NLB / ALB / CLB"]
      S1["API instance 1"]
      S2["API instance 2"]
      LB --> S1
      LB --> S2
    end
    ES --> LB
  end
  EP -->|"PrivateLink: private service connection"| ES
~~~

Both parties may belong to the **same account or two different accounts**. Across different accounts, the provider must authorize the consumer to use the endpoint service; knowing the endpoint service name alone is not enough for a connection to be accepted.

## 3. Distinguishing Easily Confused Endpoint Types

Alibaba Cloud offers several ways to privately access services. This chapter focuses on **PrivateLink interface endpoints**, while clarifying related options.

| Type | Mechanism | Typical Use Case | Notes |
| --- | --- | --- | --- |
| **Interface endpoint (PrivateLink)** | Private ENI/IP in consumer VPC; requests forwarded to endpoint service | Internal APIs, supported Alibaba Cloud services, partner SaaS | Has connection lifecycle, security layers, and PrivateLink fees |
| **Gateway endpoint** | Logical entry point tied to routing/service prefixes inside VPC | Accessing OSS where product supports it | **Not based on PrivateLink**; different service scope and policies |
| **Gateway Load Balancer endpoint (GWLBe)** | Connects to a GWLB-backed endpoint service; can act as route-table next hop | Steering traffic through security/packet-inspection appliances | Specialized for network appliances; does not replace normal API endpoints |
| **Reverse endpoint** | Allows authorized Alibaba Cloud services to access specific resources inside a user's VPC | Supported Alibaba Cloud product integrations | Initiation direction differs from standard interface endpoints |

Per Alibaba Cloud documentation updated in 2026, **gateway endpoints** currently serve OSS and support endpoint-policy configuration; **interface endpoints** support a wider range of services along with security groups, network ACLs, and additional networking capabilities. Do not refer to a gateway endpoint as a PrivateLink interface endpoint.

### 3.1. Comparing PrivateLink with VPC Peering, CEN, and NAT

| Solution | Connection Target | Typical Configuration Items | Best Fit When |
| --- | --- | --- | --- |
| PrivateLink interface endpoint | **A single service** or service group published under an endpoint service | Endpoint service, service whitelist, endpoint, security group, DNS, auth | Sharing an API with VPCs/partners with narrow scope |
| VPC peering | Networks of two VPCs | Peering, bidirectional routes, firewalls, non-overlapping CIDRs | Many flows need direct network-to-network access |
| Cloud Enterprise Network (CEN) | Multiple VPCs/networks in a connected fabric | Interconnect attachments and appropriate routing | Multi-VPC / hybrid architectures with broad routing needs |
| NAT Gateway/EIP | Outbound or inbound via NAT/Internet config | NAT rules, routes, EIP, security policies | Accessing the Internet or public services |
| PrivateLink + VPN/Express Connect | On-premises to an endpoint inside a connected VPC | On-prem → VPC path, DNS, secured endpoint | Data-center hosts need a service via a single private entry point |

**Key difference:** with an interface endpoint, the consumer app connects to the **private IP of an ENI inside its own VPC**. This reduces the need to route directly to the entire provider network and can work around overlapping CIDRs when sharing services. However, if traffic originates from on-premises or a third VPC to reach the VPC hosting the endpoint, the intermediate network path must still be designed and routed properly.

## 4. Service Access Flow via PrivateLink

### 4.1. Step-by-Step Request Processing

Suppose a Spring Boot app in VPC A calls a student API provided by VPC B.

1. **Provider** deploys the API on ECS/ACK behind a PrivateLink-supported load balancer.
2. Provider creates an **endpoint service**, attaches the load balancer as the service resource, configures the allowed consumer account list, and chooses whether manual connection approval is required.
3. **Consumer** creates an interface endpoint in VPC A, choosing the endpoint service name, zones/vSwitches, and security group.
4. Provider approves the connection request if manual approval is enabled. The endpoint and endpoint connection transition to active states.
5. Consumer app resolves the **endpoint DNS** to obtain the ENI's private IP inside VPC A.
6. Client opens a TCP/TLS session to the endpoint; PrivateLink forwards traffic to the service resource in VPC B.
7. Load balancer picks a healthy backend; provider app authenticates the request and executes business logic.
8. Response returns to the consumer over the established connection.

~~~mermaid
sequenceDiagram
  participant Client as Spring Boot - Consumer VPC
  participant DNS as DNS resolver
  participant EP as Interface endpoint / ENI
  participant PL as PrivateLink
  participant LB as Provider Load Balancer
  participant API as Backend API
  Client->>DNS: Resolve endpoint domain
  DNS-->>Client: Private IP of ENI
  Client->>EP: TCP/TLS connection
  EP->>PL: Forward traffic per endpoint service
  PL->>LB: Connect to service resource
  LB->>API: Forward request to backend
  API-->>LB: HTTP response
  LB-->>PL: Response
  PL-->>EP: Response
  EP-->>Client: Response
~~~

**DNS returning a private IP does not guarantee the request succeeds.** Endpoint connection state, security groups, NACLs, listener ports, health checks, TLS, and business access permissions must all be valid.

### 4.2. Regional Boundaries and Availability

In **same-region** deployments, the endpoint and endpoint service reside in the same supported region, while the two parties' resources reside in different VPCs. The provider needs active backends and service resources in the published zones; the consumer selects vSwitches in compatible zones.

Starting in **2026**, PrivateLink supports **cross-region** connectivity for eligible services and region pairs. Providers can publish permitted consumer regions; consumers enable the cross-region option when creating endpoints. For Alibaba Cloud services, the list of cross-region-capable products remains limited. Where disabled or unsupported, deploy within the same region or pick another interconnect model.

To improve availability:

- Configure service resources/backends across **at least two availability zones** when product and requirements allow.
- Provision endpoints across **multiple zones**, using vSwitches with enough free IPs for ENIs.
- Prefer the **general endpoint domain name** when cross-zone failover is needed; zonal domain names pin clients to a single zone.
- Configure meaningful health checks on the load balancer and app; test losing a backend or zone.
- Set bounded timeouts/retries and circuit breakers for critical APIs; ensure write operations are idempotent.

Do not assume PrivateLink prevents app errors or outages when the provider's entire backend/database fails.

## 5. Setting Up PrivateLink to Share a Self-Managed API

### 5.1. Lab Architecture

The training team operates a lesson-processing API in **Provider VPC**. Another dev team needs to call the API from **Consumer VPC** without assigning a public IP to the backend.

The values below are **illustrative examples**, not live account configurations:

| Component | Illustrative Value | Role |
| --- | --- | --- |
| Provider VPC | 10.20.0.0/16 | Hosts internal API |
| Provider vSwitches zone A/B | 10.20.1.0/24, 10.20.2.0/24 | Runs backends and load balancer |
| Spring Boot API | HTTPS on 443 via suitable ALB/NLB | Handles student requests |
| Endpoint service | Name assigned by PrivateLink | Publishes API |
| Consumer VPC | 10.30.0.0/16 | Hosts API-calling services |
| Consumer vSwitches zone A/B | 10.30.1.0/24, 10.30.2.0/24 | Hosts endpoint ENIs and workloads |
| Interface endpoint | Name and ID assigned by system | Private entry point in consumer VPC |
| Client | ECS/ACK Spring Boot | Calls API over HTTPS |

With standard PrivateLink, there is no need to add a route directly to `10.20.0.0/16` in the consumer VPC. Traffic goes to an ENI with an IP in the consumer VPC and traverses PrivateLink. The ranges above are chosen **non-overlapping for lab clarity**, not because PrivateLink requires both VPCs to have distinct CIDRs in every scenario.

### 5.2. Part A: Preparing the Service Provider Side

**Step 1 — Build the API.** Deploy the Spring Boot API on ECS/ACK in private vSwitches. Create a health endpoint and a mock test endpoint returning dummy data, e.g., `GET /api/v1/lessons/demo`. Real services must enforce application-layer authentication.

**Step 2 — Create the Load Balancer.** Choose an NLB/ALB/CLB compatible with PrivateLink in the target region and configuration. For HTTP/HTTPS APIs needing host/path routing, ALB may fit; for TCP or transport-layer needs, consider NLB. Add backends to the server group and configure listeners, certificates/TLS, and health checks.

**Step 3 — Create the Endpoint Service.** In the PrivateLink console, create an **Endpoint Service** and attach the prepared load balancer. Record the assigned **service name**, owner, region, zones, and service ports.

**Step 4 — Restrict Consumers.** Add permitted **Alibaba Cloud account UIDs** to the **service whitelist**. For cross-account access, this defines who can discover and initiate requests to the endpoint service. Enable **manual connection acceptance** when strict consumer control is required.

**Step 5 — Review Backend Security.** Expose only required listener flows, restrict backend access, keep RAM least-privileged, and enforce HTTPS and API auth. PrivateLink whitelists **do not replace** verifying caller business permissions.

### 5.3. Part B: Creating the Interface Endpoint on the Consumer Side

**Step 1 — Activate PrivateLink** if the account has not enabled the service; verify region/zones and quotas.

**Step 2 — Prepare VPC and vSwitches.** Create or select the consumer VPC; select at least one vSwitch—ideally two zones if HA is required—with free IPs for ENI creation.

**Step 3 — Prepare the Security Group.** Create a dedicated security group for the endpoint. Allow only subnets or workload sets needing the API to access the published port, e.g., TCP 443. Verify workload outbound rules and ACLs as well.

**Step 4 — Create the Interface Endpoint.** Choose the custom/partner service option (field names vary by console), enter the provider's **endpoint service name**, verify the service name, select VPC/vSwitches/zones/security group, and create the endpoint.

**Step 5 — Wait for Approval.** If auto-accept is off, the provider admin must approve the connection request. Verify statuses reach **Available** for the endpoint and **Connected** for the endpoint connection per service display.

**Step 6 — Record DNS.** Copy the system-generated endpoint domain name and configure the app to call the right hostname. If the API expects a specific `Host` header/SNI or TLS certificate tied to a custom FQDN, design DNS/TLS accordingly (Section 7) instead of disabling certificate checks.

**Step 7 — Test.** From an ECS inside the consumer VPC, test DNS, endpoint reachability, HTTP responses, API authorization, and traffic monitoring.

### 5.4. Two-Sided Setup Flow

~~~mermaid
flowchart TD
  P1["Provider: API healthy"] --> P2["Create suitable NLB / ALB / CLB"]
  P2 --> P3["Create endpoint service + whitelist"]
  P3 --> C1["Consumer: VPC, vSwitch, security group"]
  C1 --> C2["Create interface endpoint by service name"]
  C2 --> D{"Manual approval needed?"}
  D -->|"Yes"| P4["Provider approves"]
  D -->|"No"| C3["Confirm connection"]
  P4 --> C3
  C3 --> T["Test DNS + TCP/TLS + API"]
  T --> O["Monitor CloudMonitor, logs, cost"]
~~~

## 6. Connecting from a VPC to Alibaba Cloud Services

PrivateLink also lets consumers access **PrivateLink-integrated Alibaba Cloud services**, not only self-managed services. The consumer creates an interface endpoint of type **Alibaba Cloud Service**, selects an available service in the region, and configures networking and permissions.

For example, **Object Storage Service (OSS)** offers PrivateLink in supported regions. Documentation shows service names formatted as:

~~~text
com.aliyuncs.privatelink.{RegionId}.oss
~~~

Here **RegionId** is the actual region identifier; this is a naming pattern reference, not a direct URL for calling OSS. Consumers must create the endpoint, use the system-provided **endpoint domain name**, and configure SDK/HTTP requests per OSS guidance for that endpoint type.

### 6.1. Example: Spring Boot Reading Materials from OSS Privately

~~~mermaid
flowchart LR
    subgraph VPC["Learning App VPC"]
      APP["Spring Boot / ECS"]
      VPCE["Interface endpoint for OSS"]
      APP -->|"OSS SDK, HTTPS"| VPCE
    end
    VPCE -->|"PrivateLink"| OSS["Alibaba Cloud OSS"]
    RAM["RAM role / Access policy"] -. "Authorizes actions" .-> OSS
    SG["Security group, ACL"] -. "Restricts network sources" .-> VPCE
~~~

To implement:

1. Create the VPC and vSwitches where the app runs; ensure OSS PrivateLink is supported in that region.
2. Create an OSS interface endpoint with appropriate security groups and zones.
3. Attach a RAM role/credential provider to the app with least-privilege read access to the required bucket/prefix (e.g., lecture materials).
4. If the product supports **custom endpoint policies**, further restrict principals, Actions, and Resources passing through the endpoint; also verify **OSS bucket policies** and other permission layers.
5. Configure the OSS SDK to use the endpoint; verify **Host formatting, request signing, bucket addressing, and TLS** per SDK/version docs.
6. Test permitted objects, out-of-prefix objects, delete actions, and behavior when an endpoint zone becomes unavailable.

**Key distinction:** NAT Gateway may not be needed for OSS flows over PrivateLink if all app requests route through the configured private endpoint. However, other dependencies such as OS updates, external APIs, or registry image pulls may still require separate outbound network design. Never conclude "the VPC needs no Internet" just because one service has an endpoint.

### 6.2. Do Endpoint Policies Replace RAM/Bucket Policies?

**No.** An endpoint policy is an extra restriction on requests traversing the entry point when supported; RAM policies govern identity permissions; bucket/resource policies apply at the resource level. Callers must satisfy all applicable control layers.

Per Alibaba Cloud documentation updated **June–October 2026**:

- Alibaba Cloud services supporting **interface endpoints** have a **default endpoint policy**.
- Support for attaching **custom endpoint policies** to interface endpoints is documented for **OSS** and **PAI - AI WorkSpace**; do not assume every service supports custom endpoint policies.
- For **user- or partner-created endpoint services**, custom endpoint policies of this type are not the supported mechanism; use whitelists, connection approval, security groups, and backend authentication instead.

When supported, JSON policy syntax must match the service's exact Actions and Resources. Never copy an OSS policy to another service without verifying recognized permissions.

## 7. DNS, TLS, and Access from Other Networks

### 7.1. Endpoint Domain Names

When an interface endpoint is created, Alibaba Cloud provides an endpoint-level domain name and, where applicable, zonal domain names. Illustrative format from docs:

~~~text
{endpoint-id}.{endpoint-service-id}.{service-region}.privatelink.aliyuncs.com
~~~

The endpoint domain resolves to the IPs of the ENIs inside the consumer VPC. Endpoint DNS records might be resolvable by resolvers outside the VPC, yet **resolving a private IP does not mean a network route exists to that IP**.

If the system supports **custom service domain names**, mapping a custom domain to an endpoint has specific scopes and prerequisites. PrivateZone scopes may apply only inside the endpoint's VPC; clients in other VPCs or on-premises need appropriate connectivity and DNS setup. Never create overlapping service DNS records without verifying DNS scope and endpoint support conditions.

### 7.2. TLS, Host Headers, and SNI

An HTTPS API typically validates **hostnames** via TLS certificates. When switching a client from `api.service.example` to an auto-generated endpoint domain name, the backend certificate may not match the hostname the client sends. Across ALB/NLB/CLB and TLS modes, decide:

- Does TLS terminate at the load balancer or pass through to the backend?
- Which domain name serves as the **stable API address** used by clients?
- Who manages the certificate matching that hostname?
- Does private DNS in the consumer VPC return the endpoint's IP as intended?
- Must the original **Host header and TLS SNI** be preserved for multi-domain routing?

**Never fix TLS errors by disabling certificate verification in an SDK or passing flags that skip cert checks.** For temporary internal domain testing, configure matching DNS and certificates or use test tools that preserve `Host`/SNI properly.

### 7.3. Access from On-Premises or a Third VPC

Suppose an enterprise connects its data center to the Consumer VPC via VPN Gateway or Express Connect. On-premises hosts can reach endpoints in that VPC if:

1. Valid network routes exist from on-premises to the endpoint ENI private IPs and back.
2. Security groups/NACLs allow the required sources and ports.
3. On-premises DNS resolves the endpoint hostname accurately; custom domains may require DNS forwarding/PrivateZone configuration.
4. The hybrid link has sufficient bandwidth, redundancy, and access policies.
5. Applications still authenticate and validate TLS certificates just as they do from ECS.

PrivateLink **does not establish** VPN/Express Connect for on-premises networks on its own. They are complementary layers: hybrid networking carries traffic to the VPC entry point; PrivateLink carries traffic from the entry point to the service resource.

## 8. Defense in Depth

### 8.1. Control Layers and Boundaries

| Control Layer | Managed Where? | What It Blocks |
| --- | --- | --- |
| RAM for PrivateLink | Consumer/provider accounts | Who can create/delete endpoints, endpoint services, edit whitelists, and manage connections |
| Service whitelist | Provider endpoint service | Which accounts may request service access |
| Connection acceptance | Provider endpoint service | Which endpoint connections are approved |
| Endpoint security group | Consumer | Which traffic sources/ports may reach endpoint ENIs |
| Network ACL | Associated vSwitch/VPC | Subnet-level inbound/outbound traffic per supported scope |
| Endpoint policy (if supported) | Consumer | Which principals/actions/resources may traverse the endpoint |
| Backend security | Provider load balancer and backends | Listeners, network policies, application protection |
| TLS and authentication | Producer/consumer apps | Encryption, server verification, client identity |
| Business authorization | Spring Boot API | Which client may read/modify specific data |

**One layer allowing traffic does not automatically make other layers allow it.** For example, even if the provider whitelists the consumer account, if the endpoint security group blocks TCP 443, clients cannot connect. Even when all network layers pass, the backend still needs to verify bearer tokens or equivalent app credentials.

### 8.2. Practical Security Rules

- Create a **dedicated security group for the endpoint** for independent governance and auditing; permit only identified workload/subnet sources on the exact port.
- Check **source egress** and **endpoint ingress**, plus NACLs and other policies. Avoid wide-open rules for all sources/ports without justification.
- For cross-account endpoint services, restrict allowlists by **account UID**, approve connections manually when needed, and log who approved them.
- Use **HTTPS/TLS or mTLS** per security requirements. PrivateLink traverses a private network, which is not a guarantee of end-to-end encryption without TLS.
- Keep backend APIs requiring **business authentication/authorization**; never treat a private IP as proof of a trusted caller.
- Never embed long-lived RAM AccessKeys in Spring Boot source code. On ECS, ACK, or compatible runtimes, evaluate RAM roles and temporary credentials.
- Restrict who can modify endpoints, endpoint services, load balancers, and DNS, as those changes alter paths or access scope.
- Enable auditing and alerts for whitelist edits, connection state changes, security groups, and backend resources.

### 8.3. Zero Trust at the API Layer

PrivateLink handles the **network path**, not which student may view which materials. For a course API:

~~~text
Spring Boot client
  -> PrivateLink endpoint (private network)
  -> provider load balancer (TLS / listener)
  -> Spring Boot API (JWT/OIDC or equivalent authentication)
  -> resource authorization check: courseId, tenantId, owner
  -> return only data within permitted scope
~~~

A student reaching the network endpoint must still be rejected by the backend if attempting to read another student's exam scores. Tenant isolation, rate limiting, request auditing, and business permission checks must still be enforced by the application.

## 9. Observability, Reliability, and Cost

### 9.1. What to Monitor

**On the consumer side:**

- Endpoint status, endpoint connection status, ENI count, and zones.
- DNS resolution outcomes, timeout rate, TCP reset errors, TLS errors, and backend HTTP errors.
- Endpoint traffic, bandwidth, client p50/p95/p99 latency.
- Changes to security groups, source routes, DNS, and RAM permissions.

**On the provider side:**

- Endpoint service status, consumer list, and pending connection requests.
- Load balancer listeners, backend health checks, connection counts, and 4xx/5xx errors.
- Application latency, ECS/ACK CPU/memory, thread pools, and database connections.
- Permission changes and capacity resilience when multiple consumers call concurrently.

**CloudMonitor** provides metrics/alerts for endpoints, endpoint zones/ENIs, and endpoint services; supported log services and flow logs help trace network paths. Verify exact metric names and quotas in your region before configuring alerts.

### 9.2. Multi-Zone Design and Failure Points

An endpoint can span multiple zones, yet the end-to-end path still depends on:

1. Consumer endpoint ENIs.
2. PrivateLink infrastructure and endpoint connections.
3. Provider service resources/load balancers.
4. Provider backend APIs, databases, caches, and dependencies.
5. DNS resolvers and client-to-endpoint links.

Deploying endpoints in two zones **is not enough** if the backend API runs only one instance in one zone or the database lacks HA. Test shifting load when a consumer or provider zone becomes unavailable, and check DNS caching and client reconnection behavior.

### 9.3. Cost Model

PrivateLink may charge **per endpoint instance zone-hour** plus **data transfer volume** through the endpoint. Cross-region connections can incur cross-region data transfer fees; for self-managed endpoint services, payer configuration may be chosen at service creation and is not easily changed afterward.

Conceptual cost model:

~~~text
PrivateLink estimate
  = (endpoint zones x billed hours x instance rate)
  + (bidirectional data GB x transfer rate)
  + cross-region transfer charges (if applicable)
  + load balancer / backend / logging / other network charges
~~~

This is a **rough management formula**, not an invoice or quote. Both upload and download data must be checked under bidirectional data metering; actual prices and fee items vary by region, product, and service updates.

When comparing **PrivateLink vs. NAT/peering/CEN**, estimate total cost: endpoint count, zones, consumer count, bidirectional traffic, load balancer fees, cross-region fees, hybrid links, logging, and operational overhead. PrivateLink simplifies networking for service sharing, though it is not automatically the cheapest option for every traffic volume.

## 10. Hands-On Testing and Troubleshooting

### 10.1. Preparing Test Commands

On an ECS in the consumer VPC, once you have the actual **endpoint domain name** from the console, test:

~~~bash
# Replace with the real endpoint name created; never include access tokens/secrets.
EP_HOST="vpce-example.service-example.region.privatelink.aliyuncs.com"

# 1. Verify domain resolution.
nslookup "$EP_HOST"

# 2. Verify TCP port opens from source network.
# Example using bash /dev/tcp; depends on shell support.
timeout 5 bash -c 'cat < /dev/null > /dev/tcp/"$1"/443' _ "$EP_HOST"

# 3. Verify HTTPS when hostname and certificate are compatibly configured.
curl --fail --silent --show-error --connect-timeout 3 --max-time 10 \
  "https://$EP_HOST/health"
~~~

**These are illustrative commands.** `EP_HOST` is not a real endpoint. If the provider's hostname/certificate differs from the auto-generated endpoint name, step 3 may return a TLS error even though networking works; test using the properly configured FQDN with TLS/SNI rather than disabling cert verification. `timeout` and port-testing tools depend on packages installed on the host.

A complete test should confirm **HTTP results and service identity**, not merely that TCP 443 opens. For authenticated APIs, also test both a valid token and a missing/insufficient-privilege token.

### 10.2. Reusable Test Matrix

| Test | How to Execute | Expected Result |
| --- | --- | --- |
| Endpoint exists | Check PrivateLink console/API | Endpoint status available |
| Connection approved | Check provider/consumer | Status connected / accepted |
| DNS works | Resolve endpoint FQDN from consumer ECS | Returns private ENI IP addresses per zone |
| Valid access | HTTPS call to API with valid app credentials | Business operation succeeds |
| Disallowed source | Call from outside permitted SG/ACL | Blocked per network policy |
| Unauthorized business role | Request another tenant's resource with valid token | 403 or corresponding rejection |
| Multi-zone recovery | Stop one backend/zone in test environment | Meets defined recovery time objective |
| Wrong port | Call port disallowed by listener/SG | Fails to connect |
| Monitoring | Inspect metrics/alerts under load | Metrics and alerts fire as designed |
| Cost | Sum endpoint zone-hours and transferred GB | Estimate and budget alerts active |

**Note:** Negative-source tests must be run inside a controlled test network. Never disrupt production services beyond authorized scope.

### 10.3. Layer-by-Layer Troubleshooting Table

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Cannot create endpoint | PrivateLink not activated, quota hit, unsupported region/zone | Check product availability and RAM permissions |
| Cannot find endpoint service | Wrong service name, consumer UID not whitelisted | Check service name and allowlist |
| Connection not Connected | Provider has not approved, rejected, service resource unhealthy, or billing/account issue | Check statuses on both sides |
| DNS fails to resolve | Client uses wrong name, wrong resolver, custom DNS unconfigured | Compare console-provided name; test VPC resolver |
| DNS returns private IP yet TCP times out | SG/NACL blocks, wrong port, unhealthy listener/backend, path to endpoint broken | Check ENI, source egress, endpoint ingress, load balancer |
| HTTPS reports invalid certificate | Host/SNI mismatches certificate | Fix DNS/TLS; do not disable verification |
| HTTP 401/403 | Missing/expired app token, business permission denied, cloud policy applied | Inspect auth logs, principal, Action, and Resource |
| HTTP 502/503/504 | Unhealthy backend, wrong target group/listener, upstream timeout | Check load balancer and API logs |
| Works from ECS yet fails from on-premises | Missing route/VPN/DNS forwarding/SG for on-prem sources | Check hybrid network path separately |
| Unexpected cost spike | Too many endpoints/zones, traffic surge, cross-region, auxiliary backends | Inspect billable items and bidirectional traffic |

### 10.4. Sequential Diagnostic Principles

When a request fails, move from the easiest-to-verify layer inward:

1. Check **endpoint service and endpoint connection** (exists, allowed, connected).
2. Check **DNS** (hostname, resolver, and private IPs).
3. Check **network reachability** (source, SG, NACL, port, LB, and routes if arriving from another network).
4. Check **TLS/SNI** (hostname and certificate).
5. Check **HTTP/gRPC/application protocol** (Host header, path, token, business permissions).
6. Check **backends** and dependencies (health, database, logs, timeouts).
7. Measure **latency/throughput** and zone failover once requests work functionally.

Never resolve errors by opening `0.0.0.0/0` on all ports or temporarily turning off TLS in production. Every security change must be tied to a hypothesis, test scope, and tightening step after verification.

## 11. Key Architectural Decisions

### 11.1. When Should You Choose PrivateLink?

**Scenario A — Sharing APIs across accounts.** One team operates a "course-catalog" service in a platform account; multiple app accounts must call the API without seeing the entire provider network. Choose **interface endpoint + endpoint service**, giving each consumer a managed endpoint with independent access controls.

**Scenario B — ECS/ACK calling OSS.** The application needs to read objects without routing traffic over the Internet. Compare **OSS interface endpoint via PrivateLink** and **OSS gateway endpoint** based on security requirements, network compatibility, endpoint policies, and costs. They are two distinct mechanisms.

**Scenario C — Legacy on-premises system calling cloud service APIs.** The enterprise already has VPN/Express Connect to a VPC. Create an interface endpoint in that VPC, configure routes and DNS from on-premises to the endpoint, and protect the API with TLS and authentication.

**Scenario D — Many applications needing broad network-to-network communication.** If the requirement is routing to numerous hosts/networks across both VPCs, **VPC peering/CEN** may fit better than PrivateLink, since PrivateLink targets specific published services.

### 11.2. Common Misconceptions

**"PrivateLink is a VPN between two VPCs."** False: an interface endpoint provides a service entry point, not general bidirectional IP routing.

**"Using a private IP means data is already encrypted."** False: private paths reduce Internet exposure, yet TLS/mTLS and key protection are still required.

**"The provider whitelisted the account, so every app in the consumer VPC can call the API."** False: security groups, connection acceptance, associated policies, and API business authorization still apply.

**"DNS returning a private IP proves the connection is healthy."** False: you must verify TCP/TLS/API and backend health.

**"Every VPC endpoint is created the exact same way."** False: interface, gateway, reverse, and GWLBe have different mechanisms and product scopes.

**"PrivateLink only works within a single region."** No longer true in all cases since Alibaba Cloud introduced cross-region capabilities in 2026; check support by product, region pair, and account terms.

**"PrivateLink has no data transfer fees."** False: endpoint instance and data transfer fees can apply, alongside cross-region or related service charges.

**"A multi-zone endpoint guarantees the application is HA."** False: backends, LB, DNS caches, databases, and other dependencies still matter.

## 12. Comprehensive Design Exercise

### 12.1. Prompt

You are a cloud engineer responsible for a learning platform on Alibaba Cloud:

- A Spring Boot backend **lesson-api** runs in the platform team's VPC without a public listener, serving internal applications.
- Two different teams run applications in their own VPCs; one belongs to a **different Alibaba Cloud account**.
- Applications need to call `HTTPS GET /api/v1/lessons/{id}`.
- The audit team requires tracking who was granted connections, access logs, and the ability to revoke one consumer without impacting the other.
- Operational goals include minimizing disruption during a single availability zone failure and monitoring network costs.

### 12.2. Proposed Architecture

| Requirement | Component / Approach |
| --- | --- |
| Expose only lesson-api | Endpoint service attached to lesson-api's LB |
| Isolated entry point per consumer | Create an interface endpoint inside each consumer VPC |
| Manage cross-account links | Account-UID service whitelist and manual connection approval |
| Restrict caller sources | Least-privilege endpoint security groups and ACLs |
| Do not grant data access from network access alone | Token auth / mTLS if needed, plus student/tenant authorization |
| Protect availability | Multi-zone deployment for backends, LB, and endpoints where supported |
| Track access and costs | CloudMonitor, app/audit logs, resource tags, and cost reports |
| Revoke one consumer | Terminate its endpoint connection/permissions; update SG and app credentials |

### 12.3. Deliverables

1. Diagram producer/consumer, endpoint service, endpoint ENIs, LB, and backends.
2. Document assumptions for region, zones, LB type, ports, TLS, DNS, and authorized principals.
3. Build a security group table: which sources are permitted into endpoint TCP 443?
4. Describe step by step how to provision a connection and how to **revoke** one consumer.
5. Propose at least four tests: valid API call, disallowed network source, denied app permission, and single-zone failure.
6. Explain how to monitor endpoint data transfer, connection state, and backend errors.
7. Compare why PrivateLink is better or worse suited than VPC peering for this requirement.

**Solution hint:** Since only one API needs exposure, using an endpoint service scoped to `lesson-api` avoids opening network routing to the whole provider VPC. Each consumer has its own endpoint and security group; the provider controls whitelisting and approval. To revoke, sever the network connection/permissions while also invalidating consumer credentials at the API layer if needed. Tests must verify both network and application layers enforce rules properly.

## 13. Checklist and Self-Assessment Questions

### 13.1. PrivateLink Production Readiness Checklist

- [ ] Identified use case and chosen exact endpoint type (interface, gateway, GWLBe, or reverse).
- [ ] Verified region/zones, supported services, quotas, and cross-region limits.
- [ ] Provider backend has LB/listener/health checks compatible with the endpoint service type.
- [ ] Service whitelist lists only genuinely authorized consumers, with approval controls as needed.
- [ ] Consumer endpoint uses verified vSwitches, ENI IPs, and security groups.
- [ ] DNS, FQDN, TLS certificates, SNI, and `Host` headers are aligned.
- [ ] Tested permitted sources/ports and disallowed sources.
- [ ] RAM/endpoint policies/bucket policies and business permissions reviewed per product.
- [ ] HA design covers consumer endpoint, PrivateLink, provider LB, and backends.
- [ ] CloudMonitor/logs/audits/alerts and incident owners configured.
- [ ] Estimated zone-hour instance fees, bidirectional GB transfer, cross-region, and auxiliary service costs.
- [ ] Prepared runbooks to revoke consumers, update DNS, roll back configs, and delete unused endpoints.

### 13.2. Review Questions

1. Distinguish **endpoint service** and **interface endpoint**: who creates each and what is its role?
2. Why can PrivateLink share an API without routing the entirety of both VPCs?
3. In a cross-account architecture, what do the provider's service whitelist and connection acceptance accomplish?
4. Why does an interface endpoint still need a security group and the backend app still need authentication?
5. How do the endpoint domain name and zonal domain name differ in availability options?
6. Why might a consumer VPC resolve endpoint DNS yet fail to connect from on-premises?
7. How do an OSS gateway endpoint and an OSS interface endpoint via PrivateLink differ?
8. Do custom endpoint policies apply to every partner-created custom service?
9. Is PrivateLink always confined to a single region? What conditions must be checked?
10. When an API returns 503, which layers should be checked before modifying security groups?
11. Which cost components determine PrivateLink billing?
12. Why does deploying an endpoint in two zones not guarantee the whole system survives a single-zone outage?

**Answer hints:** (1) Provider creates endpoint service; consumer creates interface endpoint with private ENI/IP. (2) Traffic targets one published service entry point without broad network routing. (3) Controls which accounts may request access and which connections are accepted. (4) Private connectivity does not replace network policy or business authorization. (5) General domain supports cross-zone selection and failover; zonal name pins to one zone. (6) Missing routes/DNS forwarding or security group rules. (7) Gateway endpoint is OSS's non-PrivateLink gateway/prefix mechanism; interface endpoint uses ENIs with different billing/filtering. (8) No; custom policy support is limited to specific services. (9) No, yet region pairs, endpoint service support, and service type must be verified. (10) Connection state, DNS, LB listener, backend health, and app logs. (11) Zone x hours, bidirectional GB transfer, cross-region fees, and auxiliary components. (12) LB, app, database, or DNS may still be single points of failure.

## 14. Official References

PrivateLink capabilities evolve over time; before designing for production, check Alibaba Cloud's latest documentation and support lists:

- [What is PrivateLink?](https://www.alibabacloud.com/help/en/privatelink/what-is-a-private-network-connection) — use cases, cross-VPC/cross-account service sharing, and cross-region capabilities.
- [How it works](https://www.alibabacloud.com/help/en/privatelink/working-principle) — interface endpoints, endpoint services, ENIs, DNS, states, and high availability.
- [Share your service](https://www.alibabacloud.com/help/en/privatelink/share-your-service/) — provider and consumer setup steps, whitelists, and connections.
- [Access Alibaba Cloud services](https://www.alibabacloud.com/help/en/privatelink/create-and-manage-endpoints/) — interface endpoints to Alibaba Cloud services, security groups, endpoint policies, DNS.
- [Endpoint policies](https://www.alibabacloud.com/help/en/privatelink/security-and-compliance/endpoint-policy) — supported policy scope for endpoints.
- [Alibaba Cloud services that integrate with PrivateLink](https://www.alibabacloud.com/help/en/privatelink/aliyun-services-that-integrate-with-privatelink) — supported service catalog and conditions.
- [VPC private access to Alibaba Cloud services](https://www.alibabacloud.com/help/en/vpc/vpc-connection-to-cloud-service) — comparing gateway endpoints and PrivateLink.
- [PrivateLink billing](https://www.alibabacloud.com/help/en/privatelink/private-link-billing-description) — billable components.

Mastering **VPC endpoints and PrivateLink** enables designing private service flows, strictly scoping access surfaces, protecting Spring Boot APIs, connecting cleanly to OSS and cloud services, and maintaining observability, availability, and cost control on Alibaba Cloud.
