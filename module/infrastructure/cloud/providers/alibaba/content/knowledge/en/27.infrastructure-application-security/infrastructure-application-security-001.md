# Threat Modeling for Applications on Alibaba Cloud

## 1. Why Is Threat Modeling Needed?

When deploying an application onto Alibaba Cloud, enabling HTTPS, configuring Security Groups, or using a Web Application Firewall (WAF) only addresses specific groups of risks. An API can still expose another customer's orders even when protected by WAF; a Kubernetes Pod can still read OSS data outside its scope if granted overly broad permissions; a backup can still be deleted by a compromised administrator account.

**Threat modeling** is a systematic activity aimed at identifying assets that need protection, how data and access permissions flow through the system, attack scenarios that may occur, risk levels, and verifiable controls. This is a security design and assessment task, not a vulnerability scanning tool or a standalone Alibaba Cloud product.

In the **`CLOUD_PROVIDERS_ALIBABA`** module, learners progress from accounts, access control, VPC, ECS, OSS, and databases to containers, serverless, events, monitoring, and cost. Threat modeling connects those components into a holistic security picture: who can access which resources, across which trust boundaries, where sensitive data resides, and what happens when one layer of defense fails.

After this lesson, learners will be able to:

- Draw a Data Flow Diagram (**DFD**) and identify the **trust boundaries** of an application on Alibaba Cloud.
- Apply **STRIDE** to identify threats against users, APIs, workloads, data, and the cloud control plane.
- Assess and prioritize risks using consistent criteria, clearly documenting assumptions and residual risks.
- Select appropriate defenses across RAM, VPC, ACK/ECS, OSS, RDS, WAF, Cloud Firewall, KMS, ActionTrail, and observability services.
- Translate the model into technical requirements, test scenarios, alerts, and an actionable backlog with assigned owners.

## 2. Scope, Assets, and Security Responsibilities

### 2.1. Starting from Business Objectives

Suppose an e-commerce platform running Java/Spring Boot on Alibaba Cloud allows users to sign in, view orders, and download invoices. Let us establish a set of assumptions so the model can be tested:

| Component | Lesson Assumption |
| --- | --- |
| Users | Access the application via a browser or mobile app; each order belongs to one tenant and one user |
| Entry point | HTTPS through WAF and Application Load Balancer (ALB) to the API |
| Compute | Spring Boot deployed in Container Service for Kubernetes (ACK), with workloads in private networks inside a VPC |
| Data | ApsaraDB RDS for MySQL stores orders; Object Storage Service (OSS) stores private invoices |
| Workload identity | RAM role and short-lived credentials via RAM Role for Service Account (RRSA) for ACK Pods when appropriate |
| Secrets | KMS Secrets Manager manages passwords and sensitive application information |
| Operations | CI/CD releases images; ActionTrail records control plane operations; Simple Log Service (SLS) receives application logs |

This is a **hypothetical reference architecture** and does not mean every Alibaba Cloud application uses all of the services above. With ECS, Function Compute, or Serverless App Engine, the workload name and permission-granting mechanism change, but the approach to analyzing assets, data flows, and trust boundaries still applies.

### 2.2. Listing Assets and Impact of Compromise

| Asset | Key Protection Requirements | Consequences of Failure |
| --- | --- | --- |
| Session tokens and customer identities | Authentication, integrity, lifetime limits | Impersonation, account takeover |
| Orders and personal data in RDS | Confidentiality, integrity, tenant isolation | Data leakage, order tampering, violation of data protection obligations |
| Invoices in OSS | Only the owner can read; objects cannot be modified without authorization | Invoice exposure or distribution of forged documents |
| RAM roles, STS tokens, database passwords | Least privilege and secret protection | Broad service access, privilege escalation |
| Images, manifests, and CI/CD pipelines | Provenance, integrity, release permissions | Introducing malicious code into production |
| APIs, RDS connectivity, and availability | Availability, resilience | Transaction disruption, revenue loss |
| Audit logs, backups, security configurations | Traceability, protection against unauthorized modification/deletion | Inability to investigate incidents, inability to recover data |

The three **CIA** attributes are commonly used to define impact: *Confidentiality*, *Integrity*, and *Availability*. Depending on the application, traceability, privacy, and limits on unexpected costs caused by unauthorized access or attack traffic should also be included.

### 2.3. Shared Responsibility Model

Alibaba Cloud is responsible for protecting the underlying infrastructure within the scope of the services provided. Customers remain responsible for designing and configuring security for their data, identities, networks, code, and workloads. The exact division depends on the service model:

| Layer | Examples of Application / Operations Team Responsibilities |
| --- | --- |
| Identity and permissions | MFA for administrators, avoiding daily use of the root account, least-privilege RAM permissions, workload identity management |
| Network | VPC/vSwitch design, Security Groups, ALB ingress paths, outbound routes, network segmentation |
| Workload | Patching code and dependency vulnerabilities, image protection, runtime configuration, RBAC and NetworkPolicy for ACK when supported |
| Data | Classification, encryption, OSS/RDS policies, per-tenant access control, backup and recovery |
| Monitoring | Enabling required logs, sufficient retention, alerting, log read access control, and incident response drills |

**Note:** Managed services do not automatically guarantee that APIs enforce authorization properly, buckets are non-public, roles are not overly broad, or secrets are not written to logs.

## 3. Drawing a Data Flow Diagram and Marking Trust Boundaries

### 3.1. A DFD Describes Data Flows, Not Just Network Connectivity

A DFD should include four groups of elements: external entities (customers, CI/CD systems), processes (WAF, API, workers), data stores (RDS, OSS, logs), and data flows annotated with protocol, identity, and direction. A flow `API → OSS` must specify **which identity the API uses to read which object**, not merely state that an HTTPS connection exists.

```mermaid
flowchart LR
    USER["Customer / browser"]
    CICD["CI/CD system"]

    subgraph EDGE["Boundary 1: Internet entry point"]
      WAF["WAF"]
      ALB["ALB - HTTPS ingress"]
    end

    subgraph VPC["Boundary 2: VPC and private workloads"]
      API["ACK Pod - Spring Boot API"]
      DB[("RDS MySQL - orders")]
    end

    subgraph CLOUD["Boundary 3: Data and identity services"]
      OSS[("Private OSS - invoices")]
      RAM["RAM / STS / RRSA"]
      KMS["KMS Secrets Manager"]
    end

    subgraph OPS["Boundary 4: Operations and observability"]
      SLS[("SLS - application logs")]
      AUDIT["ActionTrail - API audit"]
    end

    USER -->|"F1: HTTPS + access token"| WAF
    WAF -->|"F2: Inspected HTTP(S)"| ALB
    ALB -->|"F3: Request to API"| API
    API -->|"F4: Authenticated SQL"| DB
    API -->|"F5: Read/write object"| OSS
    API -->|"F6: Obtain short-lived credentials"| RAM
    API -->|"F7: Retrieve secrets"| KMS
    API -->|"F8: Application logs"| SLS
    CICD -.->|"F9: Release version"| API
    RAM -.->|"Supported management/API events"| AUDIT
```

The diagram illustrates **analytical boundaries**; it does not assert that WAF, ALB, RAM, KMS, OSS, and ActionTrail reside in the same subnet, nor that network traffic flows directly along every arrow. In real deployments, you must supplement this with network diagrams, endpoint configurations, TLS termination points, NAT/egress paths, actual routing, and required permissions. ActionTrail records supported cloud API event types; **business logs from Spring Boot must be collected separately**.

### 3.2. Where Should Trust Boundaries Be Placed?

A **trust boundary** appears whenever data, identity, or privileges cross from one control domain to another. For the example above, check at least:

1. **Internet → WAF/ALB:** requests and tokens from users are untrusted; they can be forged, sent at excessive rates, or contain malicious payloads.
2. **ALB → ACK API:** WAF filters part of the traffic, but the API must still authenticate, authorize, and validate input data. Verify whether any direct path to the origin can bypass WAF.
3. **API → RDS/OSS:** the workload identity must only perform necessary operations; data must be isolated per user/tenant and transmitted over an appropriate channel.
4. **Pod → metadata service, RAM/STS, KMS:** code inside a Pod can be exploited; never assume every Pod has node-equivalent permissions or can read all secrets.
5. **CI/CD → cluster and cloud account:** the build and release process is a separate trust domain; leaked deployment keys or infrastructure-change permissions can lead to full environment compromise.
6. **Production → logging and backup systems:** someone with permission to modify workloads should not implicitly have permission to delete evidence or backups.

For each flow, additionally record: **source → destination**, protocol, data, identity/role, existing controls, owner, and configuration evidence. This information helps prevent missing secondary access paths such as internal APIs, cron jobs, webhooks, management consoles, or third-party systems.

## 4. Analyzing Threats with STRIDE

**STRIDE** provides six perspectives for questioning each process and data flow. A single scenario can belong to multiple categories simultaneously; STRIDE is an analytical prompt checklist rather than a guarantee of finding every vulnerability.

| Category | Questions to Ask | Alibaba Cloud Examples | Control Direction |
| --- | --- | --- | --- |
| **S — Spoofing** | Who can impersonate a user, Pod, service, or administrator? | Stolen JWT; leaked RAM user AccessKey; workloads sharing a single identity | Token authentication and verification, MFA for human accounts, RAM roles and short-lived STS, per-service-account RRSA |
| **T — Tampering** | Who can alter requests, objects, images, configurations, or logs? | CI/CD pushing a replaced image; overwritten OSS invoice; trusted client-side price parameter | Write permission and integrity checks, release approval workflows, image inspection, OSS policies, server-side price validation |
| **R — Repudiation** | Can we prove who did what and when? | A RAM role modifies a Security Group or deletes a bucket without logs retained long enough | ActionTrail, application logs with correlation IDs, synchronized time, log access management and retention |
| **I — Information Disclosure** | Where can sensitive data leak out? | OSS allowing public read; IDOR on `/orders/{id}`; secrets printed to logs | OSS Block Public Access, per-tenant authorization, encryption, log redaction, least privilege |
| **D — Denial of Service** | Which resources can be exhausted by traffic or expensive operations? | HTTP flood; queries exhausting RDS CPU/connections; overloaded job queues | Layered Anti-DDoS/WAF, rate limiting, timeouts, quotas, pool limits, autoscaling, and load testing |
| **E — Elevation of Privilege** | Can a lower-privileged identity gain higher privileges? | Pod reading node credentials; CI role allowed to modify RAM; regular user calling admin APIs | RRSA, tight RAM scoping, Kubernetes RBAC, admission policies, CI/CD privilege separation, API authorization checks |

There is no one-to-one mapping between threats and security products: **WAF does not fix object-level authorization flaws**, encryption does not replace access control, and ActionTrail does not replace application audit logs capturing business decisions.

### 4.1. Example: Decomposing an Attack Chain

Consider the endpoint `GET /api/orders/{orderId}`. An attacker signs in with a valid account for tenant A, guesses an `orderId` belonging to tenant B, and sends a request. If the application only checks that the caller is authenticated and queries the order by `id`, it may return tenant B's data (**Broken Object Level Authorization / IDOR**). HTTPS and WAF cannot determine order ownership.

Analysis chain:

1. **Entry point:** F1/F3, request carrying a valid token.
2. **Boundary:** external user → API → another tenant's data in RDS.
3. **Asset:** transaction and personal information of tenant B.
4. **Attacker capability:** holds a normal account, modifies `orderId`, sends multiple requests.
5. **Adverse outcome:** order disclosure; if the endpoint supports modification, integrity can also be compromised.
6. **Mitigation:** derive `tenantId` from the authenticated identity; filter data by both `orderId` and `tenantId`; enforce authorization on **every** read/write operation; test cross-tenant access.

The Java/Spring Boot example below illustrates enforcing authorization at the query layer. `AppPrincipal`, `OrderRepository`, and `OrderDto` are application-defined types:

```java
@GetMapping("/api/orders/{orderId}")
public OrderDto getOrder(
        @PathVariable UUID orderId,
        @AuthenticationPrincipal AppPrincipal principal) {

    // tenantId comes from the authenticated identity, not from client query/body.
    Order order = orderRepository
            .findByIdAndTenantId(orderId, principal.tenantId())
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

    return OrderDto.from(order);
}
```

To make this snippet secure in practice, Spring Security must be configured to validate JWT/session tokens, ensure `principal` is trustworthy, and handle finer-grained ownership rules if business roles require it. Testing must verify: same-tenant access succeeds with proper permissions; cross-tenant access fails; expired sessions are rejected; and no alternative access path bypasses the `tenantId` condition.

### 4.2. Attacks from a Pod to Cloud Resources

Suppose an attacker exploits a remote code execution vulnerability in an API Pod. If Pods can use the ECS node's credentials with broad permissions, the attacker can call OSS, RDS, or management APIs outside the application's intended scope. During modeling, always evaluate **what permissions a compromised Pod can obtain**, not just the HTTP user's permissions.

On ACK, **RRSA** binds a Kubernetes service account to a RAM role to obtain short-lived STS tokens, enabling per-Pod/service-account permissions. You must verify proper RRSA configuration, trust policies, role permissions, and metadata access paths; RRSA alone does not fix overly privileged containers or vulnerabilities in application code.

### 4.3. OSS Data Leakage Due to Misconfiguration

An invoice bucket set to `public-read` or given an overly permissive bucket policy can allow unauthenticated downloads. The model must account for configuration changes over time, not just the initial creation state.

Reduce this risk by keeping buckets private, enabling **Block Public Access** at the appropriate scope, granting scoped read/write permissions to the application role, using time-limited signed URLs when sharing is required, encrypting data, and checking for configuration drift. For temporary signed URLs, consider expiration time, allowed operations, and potential URL leakage via logs or browser history; signed URLs do not re-check user permissions after issuance.

## 5. Scoring and Prioritizing Risks

A useful model must drive decisions. You can use a 1-to-5 scale for **Likelihood (L)** and **Impact (I)** with the simple formula `Risk = L × I`. This is a **qualitative numeric scale for comparison**, not an exact probability or loss estimate. The team should agree on criteria and explicitly document assumptions.

| Score | Likelihood (L) | Impact (I) |
| --- | --- | --- |
| 1 | Requires highly improbable conditions or breaking multiple layers | Minor impact, fast recovery |
| 2 | Unlikely under current configuration | Limited impact on a single component |
| 3 | Feasible scenario under realistic conditions | Significant disruption or partial data exposure |
| 4 | Easy to exploit with common access / clear weakness | Multiple customers or critical services affected |
| 5 | Nearly direct attack path, very weak controls | All sensitive data, production environment, or core operations at risk |

Example convention: **1–4 low**, **5–8 medium**, **9–14 high**, **15–25 very high**. Very high risks should be remediated before release or have an approved risk acceptance decision; organizational processes may define different thresholds. **Impact does not automatically disappear just because one defensive layer is added**: after implementing controls, re-evaluate exploitability and actual blast radius.

### 5.1. Illustrative Risk Register

The items below are **hypothetical examples for learning**, not scan results from a real Alibaba Cloud account:

| ID | Flow / STRIDE | Scenario and Consequence | L × I | Priority | Controls and Acceptance Evidence |
| --- | --- | --- | --- | --- | --- |
| T01 | F1/F3 · S/I | Tenant A user reads tenant B's order via IDOR | 4 × 5 = **20** | Very high | API filters by tenant identity; cross-tenant integration tests all fail |
| T02 | F6 · E/I | Compromised Pod uses node credentials to read multiple buckets | 4 × 5 = **20** | Very high | RRSA and RAM policy restrict to required bucket/prefix; out-of-scope calls are denied |
| T03 | F5 · I | Invoice bucket configured as public | 3 × 5 = **15** | Very high | Block Public Access, private ACL, configuration scan, and anonymous read fails |
| T04 | F1/F4 · T/I | Unsanitized input leads to SQL injection | 3 × 5 = **15** | Very high | Parameterized queries/JPA, validation, injection tests, and code review |
| T05 | F9 · T/E | CI/CD token leaked; attacker releases malicious image | 3 × 5 = **15** | Very high | Least-privilege deploy permissions, branch and runner protection, image signing/verification; privilege escalation attempts blocked |
| T06 | F1 · D | HTTP flood or heavy requests exhaust threads and RDS connections | 4 × 4 = **16** | Very high | Rate limiting, WAF/Anti-DDoS as needed, timeouts, quotas, and load/limit testing |
| T07 | F2/F3 · I/E | Origin or internal port directly exposed to Internet, bypassing edge controls | 3 × 4 = **12** | High | Review ALB, Security Groups, routes, and endpoints; external network testing |
| T08 | F8/audit · R | Insufficient logs to trace who changed permissions or read data | 4 × 3 = **12** | High | ActionTrail for required cloud events; supplemental business logs; retention and investigation query checks |
| T09 | F7/F8 · I | DB password or token written to application logs | 3 × 4 = **12** | High | KMS Secrets Manager, sensitive field filtering, log tests, and Logstore access control |

Risks need **owner, due date, status, evidence, residual risk, and approver** when entered into a real backlog. If immediate remediation is not possible, record compensating controls, expiration period, and re-evaluation conditions; do not delete a risk entry simply because a ticket was created.

### 5.2. Example of Verifiable Risk Reduction

For **T02**, assume initially `L=4`, `I=5` because a Pod can obtain broad permissions and access many resources. After isolating the service account with RRSA, scoping the RAM policy to the exact OSS bucket/prefix, blocking unnecessary credential paths, and testing permissions from inside the Pod, the team might assess `L=2`, `I=3`, leaving `6/25` (medium) **if evidence demonstrates that the blast radius of affected data is genuinely reduced**. If maximum impact remains 5, the residual score is `2 × 5 = 10` (high). Document the rationale for changing each value to avoid arbitrary risk scoring.

## 6. Mapping Threats to Alibaba Cloud Controls

Defense in depth combines **preventive, detective, responsive, and recovery** controls. Service selection depends on deployment region, edition, actual architecture, and cost; verify current availability and configuration before implementation.

| Attack Surface | Typical Controls | Specific Verification Needed |
| --- | --- | --- |
| Public HTTP/API | WAF, HTTPS/TLS configuration, gateway or application rate limits, Anti-DDoS by threat level | Origin cannot be accessed via alternate paths; WAF rules take effect; API still performs its own authentication/authorization |
| Network connectivity | Private VPC/vSwitch, Security Groups restricting ports/sources, Cloud Firewall when Internet/NAT/VPC flow control is needed | DB ports not open to Internet; egress scoped as needed; actual traffic paths follow policy |
| Users / administrators | RAM / CloudSSO where appropriate, MFA, role separation of duties, least-privilege custom policies | Root account not used for daily operations; no unnecessary static AccessKeys; `Action/Resource/Condition` reviewed |
| ACK Pods / ECS | Kubernetes RBAC, dedicated service accounts, RRSA for ACK, appropriate ECS instance roles, hardening, and image scanning | Pods only obtain their own permissions; workloads do not run with abnormal privileges; images follow a controlled pipeline |
| OSS data | Private ACL, Block Public Access, bucket/RAM policies, encryption, and time-limited signed URLs | Anonymous reads fail; permissions restricted to required bucket/prefix; public configuration does not recur |
| RDS data | VPC connectivity, restrictive whitelists/SGs, low-privilege DB accounts, TLS and encryption as required, backup/restore | API does not use admin DB accounts; database not exposed to Internet; restore tests executed |
| Secrets and keys | KMS / Secrets Manager, short-lived STS tokens, rotation processes | No hardcoded AccessKeys; no secrets in logs; roles only read application-specific secrets |
| Host / container runtime | Security Center and vulnerability management workflows, runtime alerts | Protection agents/mechanisms active on required assets; alerts triaged by owners; edition limits verified |
| Audit and configuration changes | ActionTrail, SLS, Cloud Config, log/backup protection mechanisms | Critical events captured, retained sufficiently, alerts fired on unexpected policy/bucket/SG changes |

Important limitations to keep in mind:

- **WAF** inspects HTTP/HTTPS traffic and helps block malicious requests; WAF lacks the business context to decide whether customer A is allowed to view order B.
- **Cloud Firewall** focuses on traffic control and intrusion detection at network boundaries; it does not replace application authorization or Security Groups.
- **RAM policies** govern operations on cloud resources; cross-tenant permissions to view or edit orders must be enforced in the application and/or data tier.
- **ActionTrail** records management activities and supported data events. According to Alibaba Cloud documentation, management events can be queried by default for 90 days; **data events are not collected by default** and require configuring an appropriate trail. For longer retention or centralized analysis, configure delivery to SLS/OSS and check scope/cost.
- **SLS application logs** should include request ID/trace ID, safely handled actor or tenant ID, authorization outcomes, and sensitive events; strictly avoid logging plaintext passwords, tokens, or unnecessary personal data.
- **Cloud Config** helps detect configuration drift on supported resources, but detection and remediation workflows must still be deployed, assigned, and tested.

## 7. Turning the Model into Testing and Operations

A threat model is only valuable when each key control has **acceptance criteria** and **evidence**. You can directly link risk IDs to test cases, IaC configurations, alert rules, and accountable owners:

| Risk | Test / Verification | Evidence to Retain |
| --- | --- | --- |
| T01 — cross-tenant read | Use tenant A's token to access tenant B's `orderId`; expect denial, including invoice download and update endpoints | Integration/API test results, commit hash, and tested endpoints |
| T02 — over-privileged Pod | From a test Pod with the target service account, attempt to read an allowed OSS prefix and a disallowed prefix | `AccessDenied` output, RAM policy, RRSA/Kubernetes service account config |
| T03 — public OSS | Check ACL, bucket policy, and Block Public Access; request an object URL without credentials | Failed anonymous read output, configuration evidence, and drift check rules |
| T05 — pipeline | CI account attempts to modify policies or deploy into an unapproved environment | Denial evidence and release protection rules |
| T06 — overload | Run authorized load tests with quotas, timeouts, and bounded DB connections | p95/p99 latency, error rate, connection pool metrics, saturation point, rollback procedure |
| T08 — missing audit | Use a test account to perform a controlled Security Group change and look up the corresponding event | ActionTrail event, alert delivered to on-call, detection latency |

For attack or load testing, use **authorized environments and scopes**, avoiding traffic that could impact production systems. The goal of this lesson is to prove controls operate correctly, not to perform exploitation against unmanaged resources.

### 7.1. Suggested Release Criteria

A release modifying APIs, IAM, or sensitive data flows should meet at least:

1. The DFD and affected boundaries are updated; new flows have assigned owners.
2. Very high threats are remediated or covered by a valid, time-bound risk acceptance decision.
3. Tests cover authentication, resource/tenant authorization, workload cloud permissions, and data configurations.
4. Logs, alerts, runbooks, and recovery verification exist for high-impact scenarios.
5. Changes to IAM, Security Groups, bucket policies, or endpoints are reviewed as security changes with recorded review evidence.

### 7.2. When Must the Threat Model Be Updated?

There is no need to redraw everything on every commit. Re-evaluate the affected parts when adding public APIs, integrating new webhooks or third-party providers, changing IAM roles/RRSA, migrating ECS to ACK, storing new data types in OSS/RDS, opening cross-VPC connectivity, modifying CI/CD pipelines, or after a significant incident. Small architecture-driven reviews are typically far more effective than a massive document that is rarely updated.

## 8. Hands-On Exercise: Threat Modeling an Invoice Download API

**Context:** `GET /api/invoices/{invoiceId}/download` authenticates the customer, looks up the invoice in RDS, and provides a download of the PDF stored in OSS. The API runs in ACK; the team plans to return a temporary signed URL.

Follow these steps in order:

1. **Define scope and assets:** username, tenant, invoice ID, object key, token, signed URL, PDF, audit logs, and OSS access permissions.
2. **Draw a minimal DFD:** `Browser → WAF/ALB → API → RDS`, `API → OSS`, `API → RAM/STS`; mark the Internet, workload, data, and identity boundaries.
3. **Create at least six STRIDE threat scenarios:** session spoofing, swapping `invoiceId`, guessing object keys, URL leakage via logs, STS credential abuse, bulk download requests; add file tampering or audit loss if relevant.
4. **Score risks:** state assumptions regarding ID predictability, authentication mechanism, role permissions, and invoice disclosure impact; rank the top three items to fix first.
5. **Design controls:** verify invoice ownership in RDS using the authenticated identity; sign URL only after authorization; short TTL; private bucket / Block Public Access; read-only role scoped to the exact prefix; avoid logging URLs containing tokens.
6. **Verify:** account A requesting B's invoice must fail; direct unsigned object access must fail; Pod cannot read out-of-scope prefixes; expired URLs cannot be reused; logs contain no signed URLs or plaintext secrets.

**Deliverables** include a DFD with named flows, a risk register with ID/score/owner, a control-to-test mapping table, and a residual risk list. Sample entries can follow this format:

```text
ID: INV-01
Asset: Tenant B's invoice PDF in OSS
Boundary: User A -> API -> RDS/OSS
STRIDE: Information Disclosure / Elevation of Privilege
Scenario: API checks login but skips invoiceId ownership check
L=4, I=5, Score=20 (very high, assumed)
Controls: Tenant-scoped DB query, private OSS, least-privilege STS role
Evidence: Integration test shows A cannot download B's invoice; anonymous OSS access denied
Owner: Backend + Cloud Security
Residual risk: Re-evaluate after testing and verifying actual configuration
```

**Self-check questions:** If the API already checks `tenantId` before signing the URL, but the signed URL has a 24-hour TTL and is written into access logs, what data exposure paths remain? What happens if a Pod is compromised even though end-user IAM is strict? Why must `ActionTrail` and application logs be designed together? Answers must specify **assets, attack paths, boundaries, controls, and evidence**, rather than just listing product names.

## 9. Common Pitfalls

- **Drawing only network topology:** missing permission flows, tokens, secrets, tenants, CI/CD, and the data plane; add identity and data annotations to every arrow.
- **Treating security products as the default answer:** WAF, Cloud Firewall, or Security Center do not replace business-logic controls, IAM configuration, and application testing.
- **Considering only Internet attackers:** overlooking insiders, leaked credentials, compromised pipelines, compromised Pods, and third-party integrations.
- **Writing "use encryption" without stating who can decrypt:** describe KMS permissions, data read permissions, rotation, and recovery flows.
- **Scoring risks without owners or evidence:** makes it impossible to confirm risk reduction or re-verify when configurations change.
- **Assuming default auditing is sufficient:** check event types, service scope, retention duration, and traceability of business actions.

## 10. Official References

The following resources help verify actual service behavior prior to deployment; features, editions, and support scope may change over time:

1. [Alibaba Cloud RAM — Best practices for identity and access control](https://www.alibabacloud.com/help/en/ram/product-overview/best-practices-for-identity-and-access-control).
2. [ACK — Use RRSA for pod-level access control](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-rrsa-to-authorize-pods-to-access-different-cloud-services).
3. [Alibaba Cloud WAF — What is WAF?](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/product-overview/what-is-waf).
4. [Alibaba Cloud Cloud Firewall — Product overview](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/product-overview/what-is-cloud-firewall).
5. [Alibaba Cloud OSS — Block Public Access](https://www.alibabacloud.com/help/en/oss/user-guide/block-public-access).
6. [Alibaba Cloud KMS — Secret management](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/secret-management-overview).
7. [Alibaba Cloud ActionTrail — What is ActionTrail?](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail).
8. [Alibaba Cloud Security Center — What is Security Center?](https://www.alibabacloud.com/help/en/security-center/what-is-security-center).
9. [Alibaba Cloud Cloud Config — Compliance packages overview](https://www.alibabacloud.com/help/en/cloud-config/latest/compliance-packages-overview).

The expected outcome of threat modeling is a **traceable chain: asset → flow/trust boundary → threat → risk level → control → verification evidence → owner**. When that chain is maintained alongside architectural changes, the team can make grounded security decisions throughout the entire Alibaba Cloud application lifecycle.
