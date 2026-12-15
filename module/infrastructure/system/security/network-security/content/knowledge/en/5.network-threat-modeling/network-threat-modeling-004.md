# Trust Boundaries and Data Flows in Network Threat Modeling

A network diagram may show firewalls, VPNs, subnets, and servers yet still miss crucial questions: **where does data travel from and to, who is permitted to send it, who can alter it, and at which step do trust assumptions change?** Two concepts—**data flow** and **trust boundary**—help answer those questions before choosing defensive controls.

This lesson belongs to the **Network Threat Modeling** chapter within **SECURITY_NETWORK_SECURITY**. Its goal is to use data flow and trust boundary models to analyze the attack surface, identify risks as traffic traverses multiple zones, and select segmentation, firewalls, VPN/ZTNA, connection authentication, DNS protection, IDS/IPS, and cloud infrastructure controls on a sound basis.

## 1. Two Core Concepts

### 1.1. What Is a Data Flow?

A **data flow** is a path of information exchange between two entities within the scope of the system under analysis. A flow may carry business data, authentication credentials, control commands, monitoring events, or backups.

Examples:

- A browser sends an HTTPS request to an API gateway.
- An API queries a database over a TLS connection.
- A service fetches token verification keys from an identity provider.
- An application ships logs to a centralized observability system.
- A server resolves service addresses via DNS; operations staff access systems over a dedicated management channel.

In a **Data Flow Diagram (DFD)**, flows are typically drawn as directed arrows labeled with the data name. A DFD depicts **logical processing and data transfer relationships**; it does not necessarily show every packet, physical hop, routing hop, or TCP detail.

A request and response can be drawn as two separate arrows if the distinction matters for threat analysis. Likewise, data read flows and write flows often need separation because their permissions and security impacts differ.

### 1.2. What Is a Trust Boundary?

A **trust boundary** is a boundary across which **trust level, control authority, identity, privilege, or data protection assumptions change**. Any data or action crossing that boundary must be evaluated against the receiving side's policy.

Common examples:

| Boundary | Change requiring attention | Security questions |
|---|---|---|
| Internet → reverse proxy/gateway | External source enters public reception point | Who is the sender? Are TLS, rate limiting, input validation, and monitoring in place? |
| Gateway → internal API | TLS may terminate; request enters another processing zone | Has the gateway authenticated the backend? Does the API enforce authorization independently? |
| API → database | Processing component permitted to read/write sensitive data | Does the service account have least privilege? Is data isolated across users/tenants? |
| Workload → SaaS/IdP service | Crosses to different organizational unit and governance | How are recipient identity, outbound data, and third-party dependency controlled? |
| Employee → management interface | Privileges escalate; system configuration can be altered | Are MFA, device authentication, privilege control, and action logging enforced? |
| Pod/service A → Pod/service B in same cluster | Distinct processes, identities, and business permissions despite shared network | Is each service authenticated and authorization checked per call? |

A trust boundary **is not synonymous** with a subnet, VLAN, VPC, firewall, or IP address boundary. One subnet can host workloads of differing trust levels; two systems on separate subnets may also belong to the same administrative domain. Network segmentation is **an enforcement mechanism**—it does not by itself prove that content or identity is trustworthy.

Assign explicit identifiers to each boundary, such as **TB1: untrusted source → edge**, **TB2: edge → application**, **TB3: application → data**. Every crossing of a TB requires defining acceptance conditions and verification methods.

### 1.3. Scoping to Avoid the Notion of "Absolute Trust"

No network zone is inherently safe in all contexts. "Trusted" in a diagram simply means **there is a concrete set of assumptions**: who owns the system, which identities exist, which operations are permitted, and what controls are deployed.

For instance, an API may trust a gateway to filter abnormal traffic yet must still **enforce object-level authorization itself**. A database may accept connections from an API without granting the API a database administrator account.

## 2. Elements of a DFD for Threat Modeling

An effective DFD describes at least four element types plus trust boundaries:

| Element | Suggested notation | How to recognize | Example |
|---|---|---|---|
| **External entity** | Rectangle | Party interacting with the system outside the chosen control scope | Users, IdP provider, API partners |
| **Process** | Process box | Receives and transforms data, makes decisions, or orchestrates | API, gateway, background job |
| **Data store** | Cylinder / storage symbol | Where state is persisted and retrieved | Database, object storage, session store |
| **Data flow** | Directed arrow | Type of information moving from source to destination | HTTP requests, SQL queries, logs, tokens |
| **Trust boundary** | Frame/enclosure around grouped elements | Point where trust assumptions and protection responsibilities change | Internet, edge, private workload, data zone |

An **asset** does not have to be a separate box: a customer record is an asset inside a data store and can also appear in an API response. Similarly, credentials can travel on a flow or reside in a secrets store.

When annotating a data flow, include:

1. **Source, destination, and direction:** who actively initiates the connection; who receives the data?
2. **Data type and sensitivity:** public data, personal data, trade secrets, tokens, keys, management metadata.
3. **Transport channel:** protocol, typical port, encrypted or not; where does TLS terminate?
4. **Identity and permissions:** user/service identity, authentication mechanism, permitted objects.
5. **Boundaries crossed:** where does the path cross administrative domains or trust assumptions?
6. **Enforcement and visibility:** firewalls, network policies, mTLS, API permission checks, logs, alerts, rate limits.

Information on **control flows** also matters: policy updates, privilege grants, and secret management can carry greater impact than a routine data query.

## 3. Running Example: Web Profile Management System

Assume a service allowing users to view their profiles. The system includes an external Internet browser, a public reverse proxy/WAF, an API in a private application zone, a database, a log store, and a third-party Identity Provider (IdP). This is an **illustrative architecture**, not a diagram of a live system.

### 3.1. Level 1 DFD

~~~mermaid
flowchart LR
    subgraph Z0["Outside system: user device"]
        U["E1: Browser"]
    end
    subgraph Z1["Edge / ingress zone (after TB1)"]
        G["P1: Reverse proxy / WAF"]
    end
    subgraph Z2["Private application zone (after TB2)"]
        A["P2: Profile API"]
    end
    subgraph Z3["Data zone (after TB3)"]
        D[("D1: Profile database")]
    end
    subgraph Z4["Telemetry zone (after TB4)"]
        L[("D2: Centralized log store")]
    end
    subgraph Z5["External identity provider (TB5)"]
        I["E2: Identity Provider"]
    end

    U -->|"F1: HTTPS / API request"| G
    G -->|"F2: HTTPS or mTLS / forwarded request"| A
    A -->|"F3: TLS / read & write profile"| D
    A -->|"F4: TLS / filtered events"| L
    U -->|"F5: HTTPS / login flow"| I
    A -->|"F6: HTTPS / metadata & public keys"| I
~~~

The boxes depict **trust domains selected for analysis**; TB codes mark boundaries where flows cross into those domains. Arrows crossing frame boundaries are candidates for boundary review; the gateway, API, and database still require security checks even when owned by the same organization.

The diagram omits responses, DNS, management systems, backups, and internal flows not immediately relevant to the initial example. During real threat modeling, omitted flows **must be reviewed and added whenever they affect assets and trust boundaries**.

### 3.2. Data Flow Inventory Table

| Flow | Source → destination | Content | Illustrative channel | Controls to confirm |
|---|---|---|---|---|
| **F1** | Browser → gateway | Login requests, cookies/tokens, profile view requests | HTTPS, typically 443 | Valid TLS, rate limiting, header/input validation, safe logging |
| **F2** | Gateway → API | Proxied requests, authentication context | Internal HTTPS or mTLS | Upstream identity verification, source restriction, anti-header-spoofing, API authorization |
| **F3** | API → database | Queries and profile records | DB protocol over TLS, DB port | DB server authentication, least-privilege DB account, data isolation, audit |
| **F4** | API → log store | Timestamps, request ID, status code, security events | TLS to collector | Avoid logging unneeded secrets/PII, log read permissions, availability |
| **F5** | Browser ↔ IdP | Login requests, redirects, authentication results | HTTPS | Callback anti-spoofing, `state`/`nonce` validation per OIDC flow, session protection |
| **F6** | API → IdP | Fetch metadata/public keys for token verification | HTTPS | Trust exact issuer, TLS verification, egress destination limits, key lifecycle management |

Depending on the login model, the application may also exchange authorization codes/tokens directly with the IdP. **Do not assume** the API calls the IdP on *every* request: many systems verify token signatures locally using cached downloaded public key sets.

To avoid blind spots, operations teams should add "less visible" flows: DNS resolution, time synchronization, software updates, secret distribution, health checks, log/metrics export, administrative access, backup and restore, partner data sync, and traffic during scaling/failover.

### 3.3. What Do Trust Boundaries Tie To?

- **TB1 — ingress:** user-controlled devices and browsers send data to the gateway; do not trust input data, filenames, self-asserted headers, or traffic merely because it arrived over HTTPS.
- **TB2 — gateway/API:** if the gateway terminates TLS, the gateway–API leg needs its own protection suited to the threat model. Accept identity headers only from trusted, properly configured proxies; the API must still check access permissions independently.
- **TB3 — application/data:** the API can have bugs or be compromised; DB connections need scoped permissions, query controls, and per-user/tenant data isolation.
- **TB4 — application/telemetry:** log contents may include sensitive data; the ingestion path and log read permissions are an independent attack surface.
- **TB5 — organization/third party:** verify exact domain, issuer, audience, certificates, and trust chains when consuming identity data; IdP dependencies also require failure-handling plans.

A single boundary can have **multiple flows** crossing it, and a single flow can cross **multiple boundaries**. When using proxies or a service mesh, document the TLS termination point, identity verification point, and allow/deny enforcement point.

## 4. Finding Trust Boundaries in a Real Architecture

Review using these indicators rather than relying on IP addresses alone:

### 4.1. Changes in Identity and Privilege Domain

Examples: unauthenticated browser → authenticated API; workload A → workload B using a different service account; standard employee → admin interface. For each step, determine **who issues identity, how it is authenticated, where permissions are checked, and how long it remains valid**.

Do not conflate authentication with authorization: a valid service account can still be unauthorized to access another data store.

### 4.2. Changes in Network Domain and Enforcement Points

Examples: guest Wi-Fi → employee network; Internet → DMZ; DMZ → private subnet; VPC A → VPC B; Kubernetes namespace A → B. At each point, ask whether **default deny**, allowed-flow lists, anti-source-spoofing, anomalous routing checks, and outbound limits exist.

A VPN encrypts the link to the VPN system; **traversing a VPN does not automatically grant all internal privileges**. Likewise, NAT and private IPs do not provide application authentication, data authorization, or encryption.

### 4.3. Changes in Administrative Authority and Responsibility

Examples: internal system → SaaS, corporate infrastructure → partner cloud account, workload → cloud management API, admin machine → firewall/controller. Pay attention to the **control plane** (where permissions, networks, keys, and resources are configured) versus the **data plane** (where business data flows). Control-plane access can affect many data flows simultaneously.

### 4.4. Changes in Data Protection State

Examples: TLS terminates at a load balancer, data is decrypted for processing, logs are exported across another network, files are stored in object storage or backed up to a second cloud account. Here, check confidentiality, integrity, retention requirements, and who can read the data.

**Check method:** for each arrow, assume the source is compromised or data is altered in transit. Can the receiving component still protect its assets? If not, that trust assumption must be logged as a risk.

## 5. Process for Building a DFD and Analyzing Threats

### Step 1 — Lock Down Scope and Assets

Write down explicitly which system is under review, what is out of scope, deployment environment (on-premise, cloud, Kubernetes, hybrid), legitimate actors, and data sensitivity levels.

Example assets: profile records, token signing keys, credentials, API availability, firewall configurations, cloud account admin rights. Record assumptions and unverified items; avoid concluding "private subnet = fully trusted."

### Step 2 — Draw a Context-Level DFD

In a **context diagram (level 0 DFD)**, represent the whole system as a single process and connect it to users, partners/IdP, and external systems. The goal is to capture **all inputs and outputs**; internal data stores are usually shown when decomposing the diagram, without diving into individual subnet configs.

Then decompose into a **level 1 DFD**: gateway, API, background jobs, database, log collector, secret manager, and essential systems. Break down further only if splitting helps uncover uncontrolled flows or boundaries.

### Step 3 — Inventory Bidirectional Flows and Data States

Give each flow a unique ID, purpose, source/destination, protocol, port, sensitivity level, authentication, encryption, crossed boundaries, and owner. Separately list **management, backup, telemetry, DNS, sync, callback, and egress** flows.

Note that data received from partners may be **stored long-term** and later become untrusted input to another job. Threat modeling does not stop at the initial transmission.

### Step 4 — Mark Trust Boundaries and Assumptions

Group by control domain, identity, privilege, data classification, and encryption state transitions. Label TB1, TB2... and annotate **the policy that must be enforced** upon crossing.

A strong statement: "Only the gateway possessing service identity X may call the API over mTLS; the API validates user context and authorizes each profile." Saying "both sides are on the internal network" is not a sufficient security assumption.

### Step 5 — Generate Threat Scenarios Using STRIDE

STRIDE is a systematic questioning framework:

| Category | Questions for flow/boundary | Example close to the illustrative architecture |
|---|---|---|
| **S — Spoofing** | Can an attacker impersonate a source, server, or service account? | API trusts an `X-User-Id` header sent directly from the Internet |
| **T — Tampering** | Can data, routing, or configuration be altered without authorization? | Unprotected gateway–API leg on the network risks eavesdropping and tampering |
| **R — Repudiation** | Is there enough evidence tying actions to principals for investigation? | Profile deletion lacks identity and request ID logs |
| **I — Information disclosure** | Who can read sensitive data in transit, at rest, or in logs? | Session tokens written into a log system readable by many users |
| **D — Denial of service** | Which component, link, or dependency can be exhausted of resources? | Traffic spike exhausts database connections or IdP quota |
| **E — Elevation of privilege** | Can a limited identity gain broader privileges due to faulty checks or config? | API uses an admin DB account for profile-reading tasks |

STRIDE suggests **scenarios with concrete causes and consequences**, not a checklist where checking six boxes suffices. Combine with privacy, fraud, supply-chain dependency, and availability analysis depending on system type.

### Step 6 — Prioritize and Select Controls

For each scenario, record **exploitation conditions, affected assets, consequences, likelihood, existing safeguards, and residual risk**. You may use an Impact × Likelihood scale (High/Medium/Low) for prioritization, but record your rationale rather than treating scores as objective truth.

Prioritize issues that could expose bulk data, compromise administrative rights, or cause widespread outages. Tie each control to an **owner, configuration/test evidence, and completion criteria**.

### Step 7 — Verify and Update the Model

Reconcile the DFD against real configurations: ingress, egress, firewalls, security groups, network policies, DNS, certificates, IAM, endpoints, and logs. Use architecture reviews, authorization testing, configuration audits, and authorized incident drills.

Update the DFD when adding APIs, third parties, cloud regions, backup flows, authentication mechanisms, or changing TLS termination or authorization. A stale model that no longer reflects live deployment causes underestimated risk.

## 6. Sample Risk Register for Boundaries

A **risk register** links threats directly to exact flows and decisions needing verification:

| ID | Threatened point | Scenario and impact | Proposed controls | Verification method |
|---|---|---|---|---|
| **R01** | F1 / TB1 | Attacker sends high request volume overloading gateway or API (D) | Context-aware rate limits, quotas, DDoS protection, latency/error monitoring | Bounded load test and check alerts, block rates |
| **R02** | F2 / TB2 | External actor spoofs identity headers or calls API directly bypassing gateway (S/E) | Allow only gateway to call API; service auth; strip/overwrite untrusted headers; API authorization | Verify direct calls blocked and object-level auth enforced |
| **R03** | F2 / TB2 | Gateway terminates TLS; internal leg is sniffed/altered (I/T) | Upstream TLS/mTLS when threat model requires, cert verification, network policies | Check TLS config and peer identity, test invalid certificates |
| **R04** | F3 / TB3 | Compromised workload uses overly broad DB account to read many profiles (I/E) | DB least privilege, tenant isolation, business auth checks, outbound controls | Audit DB roles, test cross-account/tenant access |
| **R05** | F4 / TB4 | Tokens/PII appear in logs readable by external teams (I) | Filter/redact sensitive fields, restrict read permissions, proper retention | Sample log reviews and log-store access audits |
| **R06** | F5–F6 / TB5 | Issuer/audience or callback confusion causes wrong identity acceptance (S/E) | Verify issuer, audience, token signatures, callback/state/nonce per protocol | Test tokens with wrong issuer/audience and invalid callbacks |
| **R07** | Unmapped egress flow | SSRF or misconfig makes workload reach internal/cloud metadata endpoints (I/E) | Egress policy, app URL/destination validation, protect metadata service, least-privilege IAM | Review egress paths, workload permissions, and metadata config |
| **R08** | Unmapped admin channel | Compromised operator account alters firewalls/IAM across zones (E/T) | Phishing-resistant MFA where appropriate, least privilege, admin isolation, audit | Review management access paths and change logs |

These IDs and control levels are **analytical examples**, not actual risk assessment results. Add columns for **owner, priority, remediation status, verification date, and residual risk** in the team's work tracker.

### Writing a Sufficiently Specific Threat Scenario

Instead of writing "risk of API hack," describe:

> When the API permits direct connections from any workload in the VPC and accepts `X-User-Id` without source authentication, a compromised internal workload can forge another user's identity and read profiles without authorization.

From this description, you can identify:

- **Starting point:** a workload able to reach the internal API.
- **Boundary crossed:** from the source workload's domain into the API's decision domain (TB2).
- **Asset:** user profiles.
- **Trust failure:** the API treats a source-supplied header as verified information.
- **Controls:** service-to-service authentication, accept identity context only via designed channels, object-level authorization at the API, and restrict internal flows.
- **Evidence:** requests lacking verified identity or targeting another user's ID are rejected; logs are sufficient for investigation.

## 7. Turning the Model into a Network Defense Architecture

### 7.1. Segmentation and Flow Filtering

For each trust boundary, start from **legitimate communication needs**, then apply policies where they can be enforced:

| Layer | Common controls | Notes |
|---|---|---|
| Enterprise network | VLAN/subnet, firewalls, ACLs, VPN/ZTNA, NAC where appropriate | Clearly define access paths among users, guests, operations, and production |
| Cloud infrastructure | VPC/VNet, subnets, security groups, network ACLs, route tables, private endpoints | Configure per allowed flow; stateful/stateless differences depend on control type and platform |
| Container/Kubernetes | Suitable NetworkPolicy/CNI, ingress/egress rules, identity/service mesh if used | NetworkPolicy works only where supported by network plugin; does not replace API authorization |
| Application layer | Authentication, authorization, input validation, quotas | Protects data even if an internal workload is compromised |
| Transport channel | TLS/mTLS, certificate verification, key/certificate management | Check TLS termination points, cert rotation, and post-decryption trust boundaries |

For example, for F3 allow only the API identity/workload to connect to the designated DB port; forbid direct DB access from the Internet or unrelated workloads. However, **a network allowlist does not replace DB account roles and query permissions**.

### 7.2. Defending Inbound, Outbound, and Internal Traffic

- **North–south traffic:** traffic entering from outside or leaving the system; focus on DNS, ingress, egress, WAF, gateways, proxies, and outbound controls.
- **East–west traffic:** exchanges among internal workloads; identify service-to-service calls, granular privileges, and anomalous lateral spread traffic.
- **Management/control-plane traffic:** cloud, firewall, cluster, IAM, and secret configurations; require management paths with strong identity, privilege controls, and independent auditing.

A WAF or IDS/IPS can detect/block certain suspicious traffic patterns; **it does not guarantee** blocking syntactically valid requests that violate business authorization. Intrusion detection also depends on observation placement, decryption/analysis capability, and alert quality.

### 7.3. DNS and Outbound Connections Are Data Flows

DNS typically precedes HTTP/API access and can be a source of routing divergence or queried-domain leakage. When modeling, record **who uses which resolver, whether arbitrary DNS is blocked, whether record changes are monitored, and how target certificates are verified**. DNSSEC can protect DNS data authenticity when properly deployed; it **does not replace HTTPS/TLS** or guarantee the target service is uncompromised.

For workload egress flows, specify permitted destinations (IdP, package repos, partner APIs), outbound data types, and target identities. Egress controls can narrow communication to sensitive endpoints or unapproved services, but must be paired with URL/redirect checks and workload permissions.

### 7.4. Cloud and Wireless Networks

In the cloud, a workload typically has both **network permissions** (which endpoints it can call) and **IAM permissions** (which infrastructure APIs or resources it can read). Both must be assessed together. A workload in a private subnet with an overly broad role can still cause major impact.

For Wi-Fi networks, boundaries between guest devices, employee devices, and internal systems matter more than SSID names. Check network separation, device/user authentication, internal access limits, and AP management channels. **Having a Wi-Fi password does not mean every device on the network is trustworthy.**

## 8. Documenting Data Flows in Testable Form

Beyond diagrams, you can store an illustrative flow record as follows:

~~~yaml
flowId: F2
source: EDGE_GATEWAY
destination: PROFILE_API
purpose: Forward profile view request
protocol: HTTPS
destinationPort: 8443
dataClasses:
  - request_metadata
  - user_context
trustBoundary: TB2
sourceIdentity: gateway_service
requiredControls:
  - Verify upstream certificate and identity
  - Accept only authorized sources
  - Distrust client-supplied identity headers
  - API verifies access permission for each profile
monitoring:
  - TLS handshake failures
  - unauthorized access attempts
  - request ID and access outcome
owner: application_and_platform_team
~~~

This is merely an **exchange template in architecture documentation**; field names and ports are illustrative values and do not represent a real configuration. A DFD stays healthy when flow IDs in the diagram match firewall configs, IAM/NetworkPolicy rules, monitoring parameters, and the risk register.

## 9. Boundary Analysis Practice Exercise

**Scenario:** A retail system has an API in a private subnet, a private database, and an image processor running in a cluster. Users upload images via a gateway; the image processor fetches a user-supplied URL to retrieve supplementary images. Both the API and the image processor share a single cloud role permitted to read object storage containing invoices.

Answer for yourself:

1. Which components/flows must be added to the level 1 DFD?
2. Which trust boundaries does the user-supplied URL cross?
3. Why is placing the processor in a private subnet insufficient to protect object storage?
4. Which network, identity, and application controls should be prioritized?
5. Which monitoring signals can help detect anomalous activity?

**Comparison hints:**

- Add flows **browser → gateway → API → object storage/queue → image worker**, **image worker → external URL**, **worker → invoice object storage** (if permitted by role), logs, and cloud metadata; annotate trusted/untrusted data.
- The user's URL is untrusted input; when the worker calls the destination, execution crosses from **externally controlled content** into **the workload's network reachability and identity**. This requires checking **SSRF**, redirects, DNS resolution, and connections to internal/metadata addresses.
- Separate cloud roles among the API, worker, and invoice data; remove worker read permissions on the invoice bucket, enforce egress policies, validate and restrict target URLs as needed, limit content size/type, and bound processing resources.
- Monitor requests to unusual destinations, denied object storage access, role/policy changes, anomalous DNS, fetch rates, and worker resource utilization. Restrict privileges and test denied paths within an authorized environment.

## 10. Architecture Review Checklist

- [ ] Scope, assets, actors, and external systems are clearly documented.
- [ ] DFD covers ingress, egress, east–west, management, DNS, logs, and backups where relevant.
- [ ] Each data flow has direction, source/destination, data type, protocol, identity, permissions, and owner.
- [ ] Every transition of trust domain, administrative authority, or TLS state is marked with a trust boundary.
- [ ] Subnet/private IP/VPN/WAF is never used as the sole reason to trust a request.
- [ ] Authentication and authorization exist on the receiving component itself, especially APIs and data stores.
- [ ] Firewalls, security groups, network policies, IAM, and egress policies are checked against allowed flows.
- [ ] Flows carrying tokens, secrets, personal data, and logs have appropriate access restrictions.
- [ ] Each significant threat scenario has impact, mitigations, an owner, and a verification method.
- [ ] The model is updated whenever architecture, permissions, or data paths change.

**Remember:** a **data flow** shows where data and privileges move; a **trust boundary** shows where assumptions must change and controls must be enforced. Network threat modeling delivers value when both connect to specific assets, testable attack scenarios, and evidence from real configurations.
