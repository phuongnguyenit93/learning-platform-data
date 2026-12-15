# Architecture Review: Evaluating Security Design and Building Assurance Evidence

## 1. What Is Security Architecture Review?

**Security architecture review** is a structured evaluation of how a system's components, identities, data, access privileges, and trust boundaries are designed to satisfy **security objectives**, **security requirements**, and identified risks.

It answers: **"Does the system design place security controls at the right locations, cover critical attack paths, and allow verification?"**

For example, a SaaS platform stores orders for multiple organizations in the same database. An architecture review does not stop at asking "Is the database encrypted?" but examines:

- Can User A use a valid token to read Tenant B's orders?
- Is the Tenant ID derived from a trusted identity or from a client-supplied header?
- Do export, queue, cache, and reporting flows preserve tenant boundaries?
- Do service accounts hold overly broad privileges or bypass database policies?
- Could a forged or replayed payment webhook alter transaction state?
- When the policy engine or identity provider fails, does the system fail-open?
- What design, implementation, and operational evidence will prove these decisions are effective?

Within the **SECURITY_SECURITY_ASSURANCE** module, architecture review is part of the chain:

**Business/asset → Threat/risk → Security objectives → Requirements → Architecture controls → Test/audit → Evidence → Assurance conclusion → Findings/remediation/retest.**

> **Principle:** an approved design does not mean production is secure. Architecture review primarily establishes basis for **design effectiveness**; code inspection, configuration checks, testing, and operations form subsequent layers of evidence.

### 1.1. Why Review Early?

A flawed decision at the architectural layer can propagate across dozens of services. If a system designs every worker to share the same administrative credential, a few unit tests late in the project cannot fix the root problem.

Early review helps:

1. Uncover incorrect trust assumptions.
2. Select identity and authorization models that can be consistently enforced.
3. Reduce blast radius when a component is compromised.
4. Separate genuine requirements from habitual technology choices.
5. Design observability and test points from the beginning.
6. Identify who owns controls, who accepts risks, and who evaluates evidence.
7. Document trade-offs so decisions can be reassessed when conditions change.

### 1.2. Architecture Review Is Not a Technology Checklist

An architecture with an API gateway, Kubernetes, mTLS, KMS, and WAF can still leak data across tenants. Reviewers must examine **whether controls enforce the right security properties at the trust boundaries needing protection**, rather than counting purchased tools.

A gateway validating JWTs does not automatically guarantee users are authorized to read individual orders. mTLS authenticates peers but does not authorize operations. Vault protects secret values at rest but may issue secrets to overprivileged workloads. A NetworkPolicy existing in a manifest does not prove the CNI enforces runtime traffic blocking.

## 2. Distinguishing Architecture Review from Related Activities

| Activity | Core Question | Evidence / Output | Limitations |
| --- | --- | --- | --- |
| **Architecture review** | How does the design control threats and meet requirements? | Design findings, decisions, verification plan | Does not prove implementation on its own |
| **Threat modeling** | Which entry points, assets, and trust boundaries can an attacker exploit? | Threat scenarios, abuse cases | Does not prove controls are effective |
| **Secure code review** | Does the code enforce security invariants and avoid defects? | Code findings, review records | May miss system-wide issues |
| **Security testing** | Does actual build/config behavior meet requirements? | Test cases and actual results | Covers only tested paths |
| **Cloud/config review** | Do IAM, network, runtime, and IaC match policy? | Config findings, runtime checks | Does not replace application authorization |
| **Compliance audit** | Are confirmed applicable obligations met? | Audit conclusions, gaps | Documentation alone does not prove controls operate |
| **Privacy review** | Are purpose, minimization, retention, and data subject rights protected? | Privacy risks, controls | Technical security alone does not cover all privacy aspects |
| **Architecture Decision Record (ADR)** | Why was this architectural option chosen? | Decision, options, rationale | An ADR is not a test result |

These activities **complement each other**. Threat modeling provides scenarios to guard against, architecture review decides how to protect, and security tests and operational reviews verify effectiveness.

### 2.1. Three Questions That Must Be Distinguished

- **Design effectiveness:** if implemented strictly as designed, is the control capable of addressing the threat?
- **Implementation effectiveness:** do code, IAM, RLS, network policies, and configurations faithfully realize the design?
- **Operating effectiveness:** during the assessed period and environment, does the control remain effective?

For example, a design specifying a tenant-scoped repository is sound; service unit tests may pass; yet if a production worker executes an unscoped query, overall assurance still has a gap.

## 3. When Is an Architecture Review Needed?

Review according to **risk and boundary impact**, rather than holding large meetings for every minor edit.

### 3.1. Key Triggers

- Launching a new system, product, public API, or service.
- Changing identity providers, authentication, authorization, or the tenant model.
- Migrating from single-tenant to multi-tenant or opening delegated/support access.
- Adding Restricted/Confidential data or new processing purposes.
- Adding caches, queues, data lakes, search/vector stores, AI/RAG, or reporting pipelines.
- Adding payment providers, webhooks, external integrations, or third-party processors.
- Changing network zones, cloud accounts/projects, clusters, or regions.
- Changing key management, secret distribution, or encryption trust boundaries.
- Adding privileged automation, CI/CD paths, or admin/control planes.
- Changing transaction workflows such as refunds, money transfers, provisioning, or recovery.
- After an incident/pentest/audit reveals recurring architectural flaws.
- Changes to confirmed applicable security standards, policies, or obligations.

### 3.2. Tiered Review Levels

| Review Level | Scope | Output |
| --- | --- | --- |
| **Lightweight** | Low-risk change introducing no new boundaries | Impact on changed controls and regression tests |
| **Focused** | A single service, data flow, or identity boundary | DFD/sequence, risks, design findings |
| **Full architecture** | New platform, multi-tenant, sensitive data, control plane | Architecture views, threat model, ADR, owners, gates |
| **Post-incident redesign** | Systemic root cause | Architectural remediation and cross-service retest |

The review tier must have a rationale. Do not skip reviewing a significant change merely because few lines of code changed.

## 4. Preparing Before the Review Session

### 4.1. Input Checklist

At minimum, there should be:

1. **Business context:** use cases, user journeys, assets, and impact levels.
2. **Review scope:** design revision, services, environments, inclusions, and exclusions.
3. **Data inventory:** data types, classification, owners, destinations.
4. **System context diagram:** actors, workloads, and vendors.
5. **Data Flow Diagram (DFD):** sources, sinks, data paths, trust boundaries.
6. **Identity model:** issuers, subjects, roles, machine identities, token propagation.
7. **Threat model/risk assessment:** scenarios, attack paths, and priorities.
8. **Security requirements:** control objectives, source, version, and applicability.
9. **Deployment/network view:** ingress, egress, IAM, clusters, data stores.
10. **Key sequences:** authentication, export, payment, admin, recovery.
11. **Alternatives/constraints:** latency, cost, delivery, operability.
12. **Existing evidence:** what was previously reviewed/tested and remaining gaps.

If documentation is insufficient, reviewers may record **INSUFFICIENT_DESIGN_INFORMATION** instead of guessing that a data path "probably exists."

### 4.2. Architecture Views to Know

| View | Question |
| --- | --- |
| **Context** | Who interacts with the system, and who sits outside the trust zone? |
| **Component/container** | Which components are assigned which functions and privileges? |
| **DFD** | Where does data flow from and to, and across which boundaries? |
| **Deployment** | Where do processes, containers, VMs, networks, and secrets run/reside? |
| **Identity & access** | Which principal can perform which action on which resource? |
| **Sequence** | How do time-dependent steps, transactions, queues, and retries occur? |
| **Data lifecycle** | How is data created, stored, cached, searched, exported, backed up, and deleted? |
| **Control plane** | Who holds permissions to modify IAM, policies, deployments, vaults, and audits? |

Eight separate diagrams are not strictly required. What matters is having sufficient views to review **critical boundaries**.

### 4.3. Diagrams Must Carry Security Meaning

An effective DFD should document:

- Which data is transmitted and its classification level.
- Direction, protocol, and purpose.
- Principal or workload identity used in the flow.
- Authentication, authorization, and encryption points.
- External services and where data is stored.
- Boundaries across tenants, environments, networks, and control/data planes.
- Async paths and backup/logging flows, not only primary HTTP requests.
- Assumptions, version, and unrepresented scope.

An outdated diagram or one labeled "internal = trusted" is insufficient to support conclusions.

## 5. End-to-End Security Architecture Review Process

### Step 1. Define the Decision Needed

Is the review intended to authorize implementation, require a redesign, approve an option, or inspect a change? Record the review ID, owner, design version, risk tier, scope, and time window.

### Step 2. Walk Through Business Flows with the Engineering Owner

Describe normal operations, especially flows involving sensitive data and strong privileges. Ask:

- Which actor initiates the request?
- Who authenticates the actor?
- Which workload uses privileges to read/modify resources?
- If the request is invalid, who rejects it?
- What data is created or stored?
- What side effects occur through workers/providers?

### Step 3. Mark Trust Boundaries and Assets

Find crossings between client/gateway, user/resource authorization, workload/DB, internal/external providers, queue/worker, data/control plane, tenant A/B, staging/prod. Every crossing is a candidate location requiring controls.

### Step 4. Build Threat Scenarios

Use STRIDE, misuse cases, known incidents, and the risk register. Threats must specify **attacker capability, entry point, precondition, asset, impact**.

Example: User A holds a valid token, knows User B's order UUID, and sends a request to the order-read API.

### Step 5. Map Threats to Requirements and Controls

Record:

- Security requirement and source.
- Control enforced at an authoritative boundary.
- Defense-in-depth.
- Owner and dependencies.
- Failure behavior.
- Positive/negative/bypass tests to execute.
- Monitoring and recovery.
- Residual risk remaining.

### Step 6. Challenge Assumptions

Ask adversarial questions:

- What if a token/secret is exposed?
- What if a service account is compromised?
- What if events are duplicated, delayed, or reordered?
- What if a client spoofs a tenant/role?
- What if the policy engine times out?
- What if a cache retains stale permissions?
- What if a webhook lacks a signature or is replayed?
- What if an operator modifies their own policy?
- What if one tenant exhausts all resources?
- What if a backup restore brings back deleted data/credentials?

The goal is to find **failure modes and bypass paths**, not merely prove the happy path.

### Step 7. Compare Alternatives

Compare risk reduction, complexity, cost, latency, operational burden, testability, migration, rollback, vendor dependency, and blast radius. Document these trade-offs in an ADR.

### Step 8. Formulate Findings and Architectural Decisions

Do not write generic statements like "fix security." Each finding needs a threat, gap, owner, severity/risk, action, deadline, and closure evidence. For exceptions, record the approver, expiration, and residual risk.

### Step 9. Decide Design Gates and Verification Plan

A design can be **conditionally approved for implementation** while not yet cleared for release. Specify the tests, runtime evidence, code/config reviews, and audits required before release or before making an assurance conclusion.

### Step 10. Re-Review When Changes Occur

If the tenant model, data store, provider, token trust, cache, queue, network, or policy changes, impact analysis must be performed and affected parts re-reviewed. Do not rely indefinitely on an old design approval.

## 6. Review Process Flowchart

~~~mermaid
flowchart TD
    A["Design / Change request"] --> B["Scope + Owner + Risk tier"]
    B --> C["Gather DFD, assets, requirements"]
    C --> D["Map trust boundaries + threat scenarios"]
    D --> E["Evaluate controls and assumptions"]
    E --> F{"Design gaps or unresolved decisions?"}
    F -- "Yes" --> G["Findings / Alternatives / ADR"]
    G --> H["Revise design or bounded risk decision"]
    H --> D
    F -- "No" --> I["Conditional design approval"]
    I --> J["Verification plan: code, config, tests"]
    J --> K["Implementation and runtime evidence"]
    K --> L{"Requirements met with sufficient evidence?"}
    L -- "No / Unknown" --> M["Remediation, retest or collect evidence"]
    M --> K
    L -- "Yes" --> N["Assurance conclusion within scope"]
    N --> O["Monitor change, drift and incidents"]
    O --> B
~~~

Separate two conclusions: **design review PASS within scope** and **control effective per implementation/operational evidence**.

## 7. Reviewing via STRIDE and Trust Boundaries

STRIDE helps systematize questions:

| Threat Class | Review Question | Example |
| --- | --- | --- |
| **Spoofing** | Can a user, workload, or vendor be spoofed? | Fake payment webhook |
| **Tampering** | Can messages, permissions, states, or policies be modified? | Changing tenant in an event |
| **Repudiation** | Can actions be denied due to missing audit trails? | Refund without an actor |
| **Information Disclosure** | Can data leak through another path? | Cache returns Tenant B's order |
| **Denial of Service** | Can one actor exhaust quotas or queues? | Noisy-neighbor tenant |
| **Elevation of Privilege** | Escalating from user/service to admin/host? | Worker holds global DB admin credentials |

STRIDE is an aid, not proof that all threats have been found. Systems also require contextual review of business abuse, privacy, supply chain, insider threats, and recovery.

### 7.1. What Should a Trust Boundary Record Contain?

A boundary record should include:

- Boundary ID, source, and destination.
- Data types and classification.
- Trust assumptions.
- Caller identity and verification method.
- Authorization semantics and resource scope.
- Integrity, confidentiality, and replay controls.
- Failure behavior.
- Owner and monitoring.
- Threats, requirements, tests, and evidence references.

### 7.2. Confused Deputy

A service with broader privileges than its caller can be abused to execute an action the caller is not permitted to perform.

For example, a report worker has permissions to read all tenants; User A sends an event specifying Tenant B, and the worker generates B's report and gives the link to A. **Authenticating User A does not solve the problem**, because the worker used its own privileges beyond the user's scope.

Proper design requires the worker to process only **verified context** and enforce authorization at the resource boundary, alongside scoped workload permissions and auditing.

## 8. Identity, Authentication, and Authorization Lens

### 8.1. Identity Questions

- Which issuer issues user tokens and workload tokens?
- Are tokens verified for signature/proof, issuer, audience, expiry, and claims?
- Are self-asserted headers from clients trusted?
- Does service-to-service communication use distinct identities or shared credentials?
- Are session revocation and permission revocation semantics clear?
- Is support impersonation/break-glass scoped in privilege and duration?
- If the IdP is unavailable, which operations deny, hold, or degrade?
- Does each environment use separate identities/credentials?

### 8.2. Authorization Questions

- Where is subject–action–resource–context evaluated?
- How does function-level authorization differ from object-level authorization?
- Who verifies tenant membership and resource ownership?
- Is there any way to invoke services directly bypassing the gateway?
- Do workers, exports, search, and caches enforce the same invariants?
- Are permission changes between check and use handled?
- Can admin accounts bypass all policies?
- Does every policy decision emit audit metadata without leaking secrets?

### 8.3. Decision and Enforcement Points

Authorization can be separated into:

- **Policy Decision Point (PDP):** determines whether an action is allowed.
- **Policy Enforcement Point (PEP):** blocks/permits at the point of action.
- **Policy Information Point (PIP):** supplies identity, groups, ownership, and context.

If authorization is decided at the API but the report worker takes another route, an appropriate PEP is needed at the worker/data boundary. Do not rely solely on hiding UI buttons or gateway authentication.

## 9. Tenant Isolation and Data Access Lens

### 9.1. Isolation Models

| Model | Advantages | Risks Requiring Review |
| --- | --- | --- |
| Shared DB + tenant column | Efficient and simple | Queries/joins/bulk operations missing filters |
| Shared DB + RLS | Additional DB defense layer | Session context, bypass roles, connection pooling |
| Schema/database per tenant | Clearer boundary | Connection routing, migrations, credentials |
| Dedicated workload/account | Reduces some blast radius | Cost, shared admins, central pipelines, and drift |
| Hybrid | Tailored by risk tier | Inconsistent policies across tiers |

Separating databases does not guarantee security if a service account with the same credentials can access all of them or if tenant-to-DB routing is flawed.

### 9.2. Commonly Overlooked Paths

- Cached responses lacking tenant in the cache key.
- Search/vector indexes missing server-side tenant filters.
- Export files assigned links accessible to other users.
- Workers failing to revalidate or check message provenance.
- Analytics/reporting using overly broad service accounts.
- Backup restores mixing tenants.
- Support consoles holding global privileges without case-level authorization.
- Object storage prefixes separated while bucket policies remain overly broad.

### 9.3. Data Minimization and Privacy

Security architecture review should examine:

- Which data is necessary for each purpose?
- Is extra PII collected/transmitted through events and logs?
- How do retention/deletion work across caches, data lakes, and backups?
- Do data processors receive only the right fields under the right conditions?
- Does data used in analytics/AI pose re-identification risks?
- Does security evidence inadvertently create copies of sensitive data?

Specific privacy obligations depend on context and confirmed applicable laws; **do not assume consent is the legal basis for every processing activity**.

## 10. Network, Runtime, and Control Plane Lens

### 10.1. Network Trust

- Which workloads should public ingress reach?
- Do DBs/caches have unnecessary public endpoints?
- Is egress to the Internet or metadata endpoints restricted?
- Can a compromised pod call internal admin APIs?
- Is there default-deny ingress/egress or broad allow-all rules?
- Does mTLS protect peer identity while application authorization still applies?
- Are network policies protected against actors modifying labels/rules?
- Are there runtime connectivity tests, not just manifests?

### 10.2. Containers and Kubernetes

Points to inspect:

- Running privileged or with unnecessary host mounts/host networking?
- Non-root, capabilities, seccomp, and MAC per baseline?
- How broad are service account permissions for reading Secrets/RoleBindings?
- Does namespace isolation pair with RBAC, NetworkPolicies, and quotas?
- Can cluster admins cross tenant boundaries?
- Do images/runners hold production credentials?
- Are dedicated node pools/VMs needed based on risk?
- Do ResourceQuotas and backpressure limit noisy neighbors?

Containers typically share the host kernel and are not equivalent to VMs. Choose isolation based on the threat model and code trustworthiness.

### 10.3. Control Plane

The control plane manages permissions, configuration, and deployments; risks here are often higher than data-plane requests:

- Can a tenant admin create global roles?
- Does a staging CI pipeline have permission to deploy to production?
- Who reads secrets and who modifies vault policies?
- Who can delete audit logs of their own actions?
- Does break-glass have alerts, approvals, and post-use review?
- Is cloud administration separated by account/project?

If the control plane is compromised, data-plane controls can be disabled. Therefore, control-plane boundaries are a critical part of architecture review.

## 11. Data Protection, Encryption, and Secret Management Lens

### 11.1. Data Flows and Lifecycle

List databases, caches, queues, search/indexes, analytics, object storage, backups, snapshots, audits, and vendors. For each data flow, record:

- Data type and classification.
- Owner and purpose.
- Processing principal/workload.
- Encryption/authorization.
- Retention and deletion.
- Trust boundaries and destinations.
- Audit/monitoring and failure behavior.

A DFD showing only `browser → API → DB` can miss real leakage paths through debug logs or export workers.

### 11.2. Cryptography Review

Key questions:

- Where do TLS termination and encrypted paths occur?
- Are algorithms/modes/key lengths permitted by the applicable baseline?
- Which roles manage keys in KMS/HSM/vault?
- Who is authorized to encrypt/decrypt/sign?
- How do key rotation and revocation affect consumers?
- Does ciphertext have appropriate integrity/authentication?
- Can secrets enter source code, images, logs, or environment dumps?
- Can backups/restores resurrect old credentials?
- Is there separation between production and development keys?

Do not treat a specific algorithm or rotation interval as universally mandatory; reference the active standard/policy and version.

### 11.3. A Vault Is Not the Whole Solution

A vault can protect secrets at rest while still allowing a workload with an overly broad token to read every secret.

Reviewers must examine identity, least privilege, dynamic credentials, rotation/revocation, auditing, bootstrap secrets, availability, connection pooling, and incident response.

## 12. External Integration, Webhook, and Async Processing Lens

### 12.1. Payment Webhooks

A webhook receives events from an external provider and updates order state. This is a critical trust boundary.

Questions:

- How is the sender verified—by signature/MAC or another trustworthy mechanism?
- Is integrity verified over the raw body and required metadata?
- Are timestamp/nonce/event ID and replay protection implemented appropriately?
- Are order, amount, currency, and tenant reconciled against server state?
- How are duplicate, out-of-order, and timed-out events handled?
- Are transactions/unique constraints in place to prevent duplicate business effects?
- Are signing secrets rotated/revoked?
- Do audits link provider events to orders and decisions?

IP allowlists can help but usually cannot replace full integrity checks and business mapping.

### 12.2. Queues and Workers

- Who is allowed to publish to topics/queues?
- How are event provenance and schemas verified?
- Is data in dead-letter queues retained too long or exposing PII?
- Do workers hold overly broad permissions?
- Do events carry trustworthy tenant/actor context?
- Can retries/replays re-execute payments/refunds?
- Are outbox/inbox patterns or idempotent processing used?
- Is there reconciliation with source state?
- When a consumer fails, can data be routed to the wrong destination?

Having an "idempotency key" does not prove exactly-once business effects if the key is not stored and checked atomically at the transaction boundary.

### 12.3. SSRF and Egress

A service that fetches user-supplied URLs can be abused to call metadata endpoints or internal admin APIs. Reviews must cover URL validation, redirects, DNS, IPv4/IPv6, proxies, egress firewalls, service identities, and privilege restrictions—not merely regex matching a few URL strings.

## 13. Availability, Recovery, and Operations Lens

### 13.1. Availability Threats

A single tenant or client can exhaust:

- API rate budgets.
- Database connections.
- CPU/memory or worker threads.
- Queue backlogs.
- Storage/temporary disk.
- External provider quotas.
- Caches or expensive queries.

Architecture review requires quotas, rate limits, backpressure, timeouts, load-shedding, circuit breakers, and resource isolation aligned with threats and SLOs.

### 13.2. Failure Modes

Examples:

| Failing Dependency | Failure Behavior to Define |
| --- | --- |
| Authentication/identity service | Deny/hold or degraded mode per requirements, never bypass |
| Authorization policy service | Do not emit out-of-scope data; alert and retry appropriately |
| Secret manager | Never fall back to hardcoded/default credentials |
| Queue | Do not lose business state or send uncontrolled duplicates |
| Payment provider | Timeout/reconciliation/idempotency; never treat unknown as success |
| Audit pipeline | Buffering/retry/blocking per operation and risk policy |
| Database | Do not serve another tenant's cached data; have a recovery plan |
| KMS/key service | Do not use weak plaintext fallback to keep processing |

There is no universal "fail-closed everywhere" answer for all use cases. Designs must define **protection obligations, availability requirements, and approved behavior**.

### 13.3. Backup/Restore and Incident Containment

- Are RPO/RTO approved by the business/risk owner?
- Are backups sufficiently encrypted, access-controlled, and isolated?
- Can a control-plane admin delete both backups and audit logs?
- Must restores replay data deletions/revoked states?
- Do restores preserve tenant boundaries, permissions, and integrity?
- Are recovery exercises tested with measurable outcomes?
- Can the system isolate a compromised service/tenant?

The existence of backups does not prove restores will succeed and preserve confidentiality/integrity.

## 14. Case Study: Multi-Tenant Orders API Architecture Review

### 14.1. Hypothetical Context

An e-commerce platform uses **Java/Spring Boot** to serve multiple organizational customers.

Components include browser/mobile, API gateway, identity provider, Orders API, shared PostgreSQL, Redis, outbox/event bus, report worker, private export storage, payment webhook receiver, vault, and audit pipeline.

Sensitive data: shipping addresses, contact emails, order values, and payment statuses.

Users: customers, tenant admins, support operators, and platform operators.

### 14.2. Data Flow Diagram

~~~mermaid
flowchart LR
    U["Browser / Mobile"] -->|"Authenticated request"| GW["API Gateway"]
    GW -->|"Verified identity context"| API["Orders API"]
    API --> AUTHZ["Authorization / Membership"]
    API --> DB[("PostgreSQL Orders")]
    API --> CACHE[("Redis Cache")]
    API --> OUT[("Outbox / Event Bus")]
    OUT --> WORK["Report Worker"]
    WORK --> FILES[("Private Export Storage")]
    P["Payment Provider"] -->|"Signed webhook"| HOOK["Webhook Receiver"]
    HOOK --> API
    VAULT["Secret Manager"] --> API
    VAULT --> WORK
    SUPPORT["Support Operator"] -->|"Scoped support access"| API
    API --> AUDIT[("Protected Audit")]
    WORK --> AUDIT
~~~

Trust boundaries:

- **TB-01:** Internet client → API gateway/backend.
- **TB-02:** authenticated principal → tenant/resource authorization.
- **TB-03:** Orders API → DB/cache using service privileges.
- **TB-04:** event producer → queue → worker/export storage.
- **TB-05:** external payment provider → webhook receiver.
- **TB-06:** support operator → tenant data.
- **TB-07:** workloads → vault/audit/control plane.

This diagram is an educational model, not a production assessment result.

### 14.3. Attack-Path-Based Review

| Threat ID | Attacker Capability | Attack Path | Impact |
| --- | --- | --- | --- |
| THR-ORD-01 | User A has valid token | Substitutes order ID B | Cross-tenant data disclosure |
| THR-ORD-02 | Can submit report request | Fakes tenant ID in queued event | Export of another tenant's data |
| THR-ORD-03 | Can send callback or replay | Fake/duplicate payment webhook | Incorrect state or amount |
| THR-ORD-04 | User loses permissions | Stale cache/session still allows | Unauthorized data access |
| THR-ORD-05 | Compromised worker | Service credential reads all tenants | Lateral movement / mass export |
| THR-ORD-06 | Tenant generates high load | Exhausts DB pool/queue | Availability incident |
| THR-ORD-07 | Overprivileged support user | Views tenants without a case | Excessive privileged access |
| THR-ORD-08 | Exposed CI credential | Deploys unauthorized artifact | Production compromise |
| THR-ORD-09 | Policy engine timeout | API fails open | Authorization bypass |

### 14.4. Design Controls for THR-ORD-01

Security objective: no order data of Tenant B is disclosed to unauthorized Principal A.

Controls:

1. Principal and tenant membership verified from a trusted identity source.
2. Object-level authorization before returning data.
3. Tenant-scoped repository queries.
4. RLS or data-layer policies if aligned with the threat model.
5. Caches/search apply the same tenant and permission scope.
6. Auditing and anomalous access detection.
7. Fail-safe behavior if principal/policy context is missing.
8. Negative tests across API, export, worker, and cache.

A valid JWT at the gateway only proves authentication; it does not guarantee authorization.

### 14.5. Design Controls for THR-ORD-02

- Producer emits events only after authorization.
- Tenant/actor context has provenance from a trusted service.
- Consumer verifies event source and binding to the resource.
- Worker holds a least-privilege role, not global admin by default.
- Export artifacts contain only authorized data.
- Download URLs/links have recipient scope and expiry.
- Retries/dead-letter queues preserve context and do not emit out-of-scope copies.
- Reconciliation and protected auditing are in place.

### 14.6. Design Controls for THR-ORD-03

- Verify signature/MAC and sender identity before side effects.
- Validate event ID/timestamp against replay policy.
- Map order/amount/currency to server-side transactions.
- Idempotency enforced atomically at the DB/state machine.
- Never transition an order from an invalid state merely because an event arrived.
- Audit outcomes, retries, and provider reconciliation.
- Revoke/rotate signing secrets on compromise.

The review must inspect the **exact trust boundary** and decision points rather than simply noting "signed webhook."

### 14.7. Conditional Review Conclusion

Example of a sound conclusion:

> The Orders API design may proceed to implementation on the condition that tenant context is verified from the identity source, repository/cache/worker enforce authorization consistently, webhooks enforce integrity and idempotent state transitions, and negative/integration tests run before release. Production auditing, rollback, and actual network IAM have not been assessed, so no conclusion is made regarding operating effectiveness.

This conclusion is far clearer than "Architecture approved: secure."

## 15. Java/Spring Boot: A Reviewable Security Design

### 15.1. Anti-Pattern: Confusing Authentication with Authorization

~~~java
// UNSAFE if caller is not checked for owner/tenant.
public OrderDto getOrder(UUID orderId) {
    return repository.findById(orderId)
            .map(OrderDto::from)
            .orElseThrow(ResourceNotFoundException::new);
}
~~~

An authenticated user may learn the UUID of an order belonging to another tenant. Hard-to-guess UUIDs are not a security control.

### 15.2. Tenant-Scoped Service

~~~java
public record VerifiedPrincipal(
        String subjectId,
        UUID tenantId,
        Set<String> permissions) {
}

public interface OrderRepository {
    Optional<Order> findByIdAndTenantId(UUID id, UUID tenantId);
}

@Service
public final class OrderQueryService {
    private final OrderRepository repository;
    private final OrderPolicy policy;

    public OrderQueryService(
            OrderRepository repository,
            OrderPolicy policy) {
        this.repository = repository;
        this.policy = policy;
    }

    public OrderDto getOrder(UUID orderId, VerifiedPrincipal caller) {
        // Principal must be constructed from trusted authentication and membership.
        policy.requireAllowed(caller, "orders.read", caller.tenantId());

        Order order = repository
                .findByIdAndTenantId(orderId, caller.tenantId())
                .orElseThrow(ResourceNotFoundException::new);

        return OrderDto.from(order);
    }
}
~~~

**Design conditions:**

- `VerifiedPrincipal` is constructed server-side after token verification, not bound directly from client JSON/headers.
- `OrderPolicy` enforces real action/resource/tenant rules, not a boolean supplied by the client.
- Query implementations and DB roles must be verified in practice.
- Workers/exports/caches must not bypass policy.
- Audit metadata reflects actor, resource, tenant, and decision.
- Special support privileges require case/scope/time/approval if policy demands.

This snippet is illustrative and does not prove a real system implements it properly.

### 15.3. Fail-Safe Behavior When Policy Service Fails

~~~java
public AccessDecision authorizeExport(
        VerifiedPrincipal caller, UUID tenantId) {
    if (caller == null || tenantId == null
            || !tenantId.equals(caller.tenantId())) {
        return AccessDecision.DENY;
    }

    try {
        return policyClient.evaluate(caller, "orders.export", tenantId);
    } catch (PolicyServiceUnavailableException ex) {
        audit.recordPolicyUnavailable("orders.export", tenantId);
        return AccessDecision.DENY;
    }
}
~~~

This is an **illustrative** failure behavior for Confidential exports under a deny-on-indeterminate policy. If specific availability requirements exist, an approved degraded behavior must be designed rather than falling back to admin privileges.

### 15.4. Complementary DB RLS Design

Design-level PostgreSQL example:

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_policy
ON orders
USING (
    tenant_id = current_setting('app.tenant_id', true)::uuid
)
WITH CHECK (
    tenant_id = current_setting('app.tenant_id', true)::uuid
);
~~~

Review questions:

- Does the application DB role have permission to bypass RLS?
- Is tenant context set from a trusted principal and **properly reset** when connections are reused?
- Does the app use transaction-local context rather than leaking session state?
- Do stored procedures or background jobs bypass RLS?
- Are there negative tests for queries, updates, bulk operations, joins, and connection pooling?
- Are admin/migration paths separated and reviewed?

RLS does not replace application authorization. If `current_setting` is missing or invalid, actual ORM/driver behavior and error handling must be verified.

### 15.5. Test Matrix Derived from Architectural Decisions

| Scenario | Outcome to Prove |
| --- | --- |
| A reads permitted order A | Success and accurate data |
| A reads order B | Deny / no data B |
| A sends B's tenant header | Does not alter effective permissions |
| A uses bulk export containing order B | Does not emit B's data |
| Policy engine unavailable | Does not fail-open |
| Cache holds tenant B response | A does not receive B |
| Worker receives spoofed-tenant event | Reject/quarantine |
| User membership revoked | Permissions do not persist beyond semantics |
| DB connection pool reused | Does not retain prior tenant context |
| Webhook invalid signature | Does not alter order state |
| Webhook duplicate/replay | Does not produce duplicate effects |
| Support without approved case | No cross-tenant access |

Tests must record build, environment, fixtures, and actual results; a test plan is not PASS evidence.

## 16. Comparing Options and Trade-Offs

Suppose there are three options:

- **A:** shared DB + application authorization.
- **B:** shared DB + application authorization + DB RLS.
- **C:** dedicated DB per tenant.

| Criterion | A | B | C |
| --- | --- | --- | --- |
| Cost and operations | Generally lower | Increases policy/session complexity | Increases DB count, migrations, connections |
| Defense-in-depth on app query bug | Fewer layers | RLS can block if role/context are sound | Isolated by DB, still carries routing risk |
| Credential blast radius | Large if role is broad | Depends on RLS and role | Can be smaller with separate credentials |
| Tenant routing | Query filter | Query + session context | DB routing must be accurate |
| Backup/restore | Requires tenant filtering | Requires considering RLS/recovery | Can be convenient per tenant but costly |
| Test complexity | API/query tests | Adds RLS/bypass/pool tests | Adds routing/admin/DB isolation tests |

No option is absolute. Choose based on data sensitivity, attacker model, operational capability, scale, and assurance expectations.

### 16.1. What Should an ADR Document?

- Decision ID and revision.
- Context, objectives, source requirements.
- Alternatives, benefits, risks, and limitations.
- Assumptions and verification methods.
- Decision/rationale.
- Control owner and risk owner.
- Implementation dependencies.
- Required tests, release gates, and evidence.
- Residual risk and exceptions.
- Re-evaluation triggers.

### 16.2. Do Not Relax Requirements by Renaming Solutions

If a mandatory requirement is "prevent cross-tenant data access," replacing "dedicated database" with "shared DB + RLS" is only valid if it meets the **required protection level** and is reviewed/approved within scope. Do not rewrite the requirement into "has a tenant column" just to pass on paper.

## 17. Findings and Remediation in Design Review

### 17.1. Gap Categories

| Finding Type | Example |
| --- | --- |
| **Design gap** | Export worker lacks an authorization boundary |
| **Requirement gap** | Data residency control objectives not defined |
| **Identity gap** | Client-supplied role is treated as trusted |
| **Isolation gap** | Shared service account across all tenants |
| **Data-flow gap** | Copies in analytics/backups unknown |
| **Control-plane gap** | Deployment runner reads production secrets unnecessarily |
| **Failure-mode gap** | Authz timeout leads to allow-all |
| **Availability gap** | One tenant exhausts the DB pool |
| **Ownership gap** | No owner for key revocation/downstream deletion |
| **Evidence gap** | No test/runtime verification for a claim |
| **Decision gap** | Residual risk lacks approval |
| **Architecture drift** | Actual deployment diverges from ADR/diagram |

### 17.2. Finding Record

A finding should contain:

- Stable ID, design revision, affected components.
- Threat/risk scenario and security requirement.
- Evidence of the current design.
- Gap and impact with explicit assumptions.
- Severity/risk rationale.
- Options and recommended architecture changes.
- Owner, due date, and approving role.
- Acceptance criteria and verification gates.
- Exception/residual risk if applicable.
- Retest or re-review and closure evidence.

### 17.3. Example Finding

**Finding ARCH-007:** report worker processes exports using a global DB credential and trusts an unverified tenant ID from the event.

**Risk:** an attacker can manipulate events to generate another tenant's report, creating a risk of wide disclosure.

**Remediation:** producer validates permissions, events carry provenance, worker checks tenant/resource binding, restrict DB role and download artifacts; test forged/duplicate/replayed events.

**Design closure:** updated DFD, ADR, requirements, and owner reviewed.

**Implementation closure:** tests and runtime/config evidence PASS on the exact build and environment. Never conflate the two levels.

### 17.4. Exceptions

Exceptions require an authorized approver, rationale, scope, expiration, verified compensating controls, removal plan, and re-review. An exception does not turn a missing control into an effective one and does not waive mandatory/legal obligations outside authority.

## 18. Architecture Review Record and ADR Template

~~~yaml
review_id: "SEC-DESIGN-REVIEW-DEMO-002"
module: "SECURITY_SECURITY_ASSURANCE"
title: "Orders API multi-tenant design review"
design_revision: "demo-v2"
status: "DRAFT"
scope:
  environment: "integration"
  services:
    - "orders-api"
    - "report-worker"
    - "payment-webhook"
  excluded:
    - "payment-provider-internal-platform"
assets:
  - "customer-order-data"
  - "payment-state"
data_classification: "CONFIDENTIAL_DEMO"
trust_boundaries:
  - "client-to-api"
  - "identity-to-tenant-resource"
  - "api-to-db-and-cache"
  - "queue-to-worker"
  - "provider-to-webhook"
threats:
  - "THR-ORD-01"
  - "THR-ORD-02"
  - "THR-ORD-03"
security_requirements:
  - "ARC-REQ-01"
  - "ARC-REQ-02"
  - "ARC-REQ-03"
decision:
  adr_id: "ADR-ORDERS-ISOLATION"
  option: "shared-db-with-app-authz-and-rls"
  status: "PENDING_APPROVAL"
  rationale: "Defense-in-depth with manageable operational cost"
open_assumptions:
  - "Tenant context is derived from verified identity"
  - "Application DB role cannot bypass RLS"
findings:
  - id: "ARCH-007"
    issue: "Worker trusts unverified event tenant context"
    state: "OPEN"
    owner: "Reporting Engineering"
verification_gates:
  - "cross-tenant-api-and-export-tests"
  - "rls-and-connection-pool-tests"
  - "webhook-signature-and-replay-tests"
  - "runtime-identity-and-iam-review"
design_effectiveness: "NOT_VERIFIED"
implementation_effectiveness: "NOT_VERIFIED"
operating_effectiveness: "NOT_VERIFIED"
assurance_conclusion: "INSUFFICIENT_EVIDENCE"
evidence_refs: []
risk_owner: "Orders Product Risk Owner"
reviewer: null
next_action: "Resolve design findings and execute tests"
~~~

This YAML is **illustrative** and not production-verified. Never put raw PII, credentials, or tokens in review artifacts.

### 18.1. An Auditable Review Report

- Executive summary with scope, version, and decision.
- Business assets, sensitivity, and architecture context.
- Diagrams/DFDs and trust boundary inventory.
- Requirements, threat scenarios, and source references.
- Control analysis and design alternatives.
- Findings, risk impact, and owners.
- Open assumptions, exceptions, and residual risk.
- Verification plan with acceptance criteria.
- Approvals, conditions, and review triggers.
- Exclusions, limitations, and evidence references.

## 19. Evidence and Security Assurance After Review

### 19.1. Evidence Types

| Evidence Type | Can Support Conclusion | Cannot Prove on Its Own |
| --- | --- | --- |
| DFD and ADR | Intended design and rationale | That code/runtime is correct |
| Threat model and requirements | Planned risk coverage | That all threats are mitigated |
| IAM/NetworkPolicy/RLS config | Policy declared or applied at check time | That no bypass exists |
| Code review | Control execution on certain paths | That all APIs/workers are sound |
| Positive/negative tests | Build behavior within test scope | All cases outside tests |
| Runtime audit and monitoring | Operation over a period | That all events are detected |
| Retest | Fix works in tested version and environment | Non-regression after future changes |

### 19.2. Evidence Quality

Evaluate relevance, completeness, correctness, freshness, traceability, integrity, repeatability, independence, protection, and limitations.

Required metadata:

- Control/requirement/threat ID.
- Design revision, build, config/policy version.
- Environment, tenant/role/resource fixtures.
- Test run, timestamp, expected/actual results.
- Reviewer and evidence reference.
- Findings, action owner, retest, and risk decision.
- Excluded paths and confidence level.

### 19.3. Conclusion Statuses

- **Design adequate for assessed scope:** design satisfies requirements within scope; implementation/testing still required.
- **Design gaps unresolved:** security design gaps remain to be fixed.
- **Implementation effective in tested scope:** corresponding code/config/test evidence exists.
- **Operating effective in assessed period:** sufficient periodic runtime evidence exists.
- **Partially effective:** partially met, gaps remain.
- **Insufficient evidence:** lacking sufficient basis.
- **Approved exception:** residual risk conditionally accepted; not a PASS.
- **Not applicable:** justified non-applicability.

Never claim "system is 100% secure." Conclusions must state scope, time, assumptions, uncertainty, and evidence.

## 20. Release Gates and Change Governance

| Gate | What Is Confirmed | What Cannot Be Inferred |
| --- | --- | --- |
| Requirements approved | Reviewed security criteria exist | Controls are implemented |
| Design approved | Architectural solution and review conditions exist | Build is tested |
| Implementation verified | Code/config/tests have PASS evidence in scope | Production is always safe |
| Release authorized | Open risks/findings handled per policy | No unknown vulnerabilities remain |
| Operating review | Runtime controls have evidence over a period | No new incidents can occur |

A gate may block release when mandatory requirements fail or evidence is incomplete. Never allow **SKIPPED**, **NOT_RUN**, or tool failures to count automatically as PASS.

### 20.1. Re-Review Triggers

- Changes to role/tenant trust.
- Changes to API, DB, cache, or queue.
- Adding a vendor/SDK/AI service.
- Changes to encryption/secret management.
- Changes to network/cloud account/cluster.
- Adding admin/CI/CD privileges.
- Incidents, audit findings, or repeated security bugs.
- Changes to confirmed applicable policies/standards.

Maintain versioning/traceability to know which parts of prior conclusions remain valid.

## 21. Architecture Review KPIs/KRIs

| Metric | What It Reflects | Limitations |
| --- | --- | --- |
| **Review coverage by risk tier** | Significant changes reviewed | Review does not equal passing |
| **Threat-control mapping coverage** | Material threats have controls | Threat model may be incomplete |
| **Open high-risk design findings** | Gaps needing priority | Severity depends on impact/context |
| **Open assumptions** | Premises requiring verification | Low count may reflect under-recording |
| **Verification plan coverage** | Design claims have tests | Test plan has no execution results yet |
| **Control owner coverage** | Someone is accountable | Named owner does not guarantee action |
| **Evidence freshness** | Tied to current design/build | Old reports can lose validity |
| **Post-release architecture defects** | Design flaws escaping to operations | Depends on detection coverage |
| **Drift findings** | Actual config diverges from design | Requires risk evaluation |
| **Finding remediation/retest time** | Capability to reduce risk | Ticket Done is not enough |
| **Expired exceptions** | Overdue exceptions | Exception is not a passing state |

**Hypothetical example:** 30 changes require mandatory review; 21 have recorded decisions, 5 are under review, and 4 are unreviewed. **Review decision coverage = 21/30 = 70%**. You cannot conclude the system is 70% secure. The 4 unassessed changes might be the highest-risk ones.

## 22. Roles and RACI

| Role | Responsibility |
| --- | --- |
| **Security architect/AppSec** | Review trust boundaries, requirements, threats, controls, and assurance plan |
| **System architect** | Diagrams, alternatives, decisions, and constraints |
| **Product/business owner** | Business flows, impact, and constraints |
| **Engineering owner** | Implement controls and remediation |
| **Identity/platform/cloud owner** | IAM, network, runtime, secrets, and control plane |
| **Data/privacy owner** | Classification, data lifecycle, privacy applicability |
| **SRE/operations** | Availability, monitoring, recovery, deployment |
| **QA/security tester** | Test strategy, negative/bypass/failure tests |
| **Risk owner** | Residual-risk decisions per authority |
| **Assurance/auditor** | Evidence quality, findings, independent conclusion |

Illustrative RACI:

| Activity | Architect | AppSec | Engineering | Platform | Risk Owner | Assurance |
| --- | --- | --- | --- | --- | --- | --- |
| Architecture/DFD | **A/R** | C | R | C | I | C |
| Threat mapping | R | **A/R** | C | C | C | C |
| Control design review | R | **A** | R | R | C | C |
| Fix findings | C | C | **A/R** | R if relevant | I | C |
| Verification plan | C | **A/R** | R | R | I | C |
| Approve residual risk | C | C | C | C | **A/R** | I |
| Independent evidence review | C | C | C | C | I | **A/R** |

RACI must be tailored to real organizational governance; never assume a role can waive mandatory obligations.

## 23. Common Mistakes

### 23.1. Reviewing Too Late

Choosing the wrong tenant model or identity architecture and discovering flaws just before release. **Fix:** review before implementation and on every material change.

### 23.2. A Diagram Without Trust Boundaries

Unclear where data and privileges cross boundaries. **Fix:** DFDs with actors, data, flow direction, identities, and boundaries.

### 23.3. Treating the Internal Network as Trusted

Compromised workloads can move laterally. **Fix:** workload identity, least privilege, app authorization, and network controls.

### 23.4. Conflating Authentication and Authorization

A valid token does not mean permission to read every object. **Fix:** resource-level checks and cross-tenant negative tests.

### 23.5. Forgetting Queues, Caches, and Exports

The API is sound, yet a worker uses admin credentials. **Fix:** review all execution paths and data sinks.

### 23.6. Writing Only "Encryption Used"

Unclear who can decrypt and where keys reside. **Fix:** key/secret access lifecycle and threat-based verification.

### 23.7. Neglecting CI/CD, Support, and the Control Plane

Broad admin or runner privileges can defeat data-plane protections. **Fix:** review privilege boundaries and audit integrity.

### 23.8. Missing Failure Behavior

Policy service failures default to allow. **Fix:** design deny/hold/degraded modes per risk and write acceptance tests.

### 23.9. Treating Diagrams/Configs as Runtime Evidence

Manifests define policies, yet deployment is wrong or bypassed. **Fix:** effective configs + runtime negative tests.

### 23.10. Rubber-Stamp Reviews

Findings lack owners, tests, and deadlines. **Fix:** conditional decisions, actions, and verification gates.

### 23.11. Not Comparing Alternatives

Choosing solutions by tool preference. **Fix:** ADRs with trade-offs, rationale, and residual risks.

### 23.12. Overclaiming Scope

Reviewing one service and declaring the entire platform compliant. **Fix:** state components, design revision, environment, exclusions, and uncertainty.

### 23.13. Failing to Re-Evaluate on Change

Adding a provider/cache/AI retrieval while relying on old conclusions. **Fix:** impact analysis and re-review triggers.

### 23.14. Letting Reports Leak Data

Architecture diagrams, secret examples, and log traces may contain sensitive information. **Fix:** protected evidence, redaction, synthetic data, and retention.

## 24. Practical Architecture Review Checklist

- [ ] Review ID, design revision, scope, environment, and owners exist.
- [ ] Business assets, risk tier, and data classification are identified.
- [ ] System context, DFD, and trust boundaries exist.
- [ ] Identity/authorization and privileged actor views exist.
- [ ] Covers HTTP, queue, worker, cache, search, export, and vendor paths.
- [ ] Data lifecycle, backups, logging, and analytics are defined.
- [ ] Threat scenarios specify attacker capability and impact.
- [ ] Security requirements and sources/rationale exist.
- [ ] Each significant threat has a control or risk decision.
- [ ] Principal and token trust are checked at appropriate boundaries.
- [ ] Object-level and tenant authorization are clearly designed.
- [ ] Distinct workload identities, least privilege, no default admin.
- [ ] DB/cache/search/worker preserve proper data scope.
- [ ] Events/webhooks have provenance, integrity, replay/idempotency controls.
- [ ] Network ingress/egress, SSRF, and metadata/control endpoints are reviewed.
- [ ] Container/VM/Kubernetes isolation aligns with threats.
- [ ] CI/CD, artifacts, secrets, and production privileges are reviewed.
- [ ] Crypto/key management and data-at-rest/in-transit have clear baselines.
- [ ] Fail-safe behavior exists when identity, policy, vault, or audit fails.
- [ ] Auditing/detection and evidence protection are present.
- [ ] Quotas/rate limits, resilience, and recovery objectives exist.
- [ ] Alternatives and trade-offs are recorded in an ADR.
- [ ] Open assumptions and design findings have owners, severities, and due dates.
- [ ] Exceptions have proper approval, expiration, and compensating controls.
- [ ] Each claim has appropriate positive, negative, bypass, and failure tests.
- [ ] Verification gates are tied to build/environment/config revisions.
- [ ] Design approval is separated from implementation/operation evidence.
- [ ] Change/re-review triggers and traceability exist.
- [ ] Conclusions document scope, confidence, exclusions, and residual risk.

Checklists only organize the review; **they do not replace security tests or assurance evidence from the real system**.

## 25. Practical Exercises

### Exercise 1 — Drawing Trust Boundaries

Given a system with browser, gateway, Orders API, Redis, PostgreSQL, payment provider, report worker, and support console: draw a DFD, identify at least five boundaries, and document one threat and one control per boundary.

### Exercise 2 — Challenging Cache Design

An architect proposes a cache key containing only the order UUID because IDs are unique. Analyze why UUIDs do not replace authorization, how to apply tenant/permission scoping, invalidation, and testing.

### Exercise 3 — Webhooks

A provider retries payment events. Design signature validation, source mapping, atomic idempotency, out-of-order handling, auditing, and negative tests.

### Exercise 4 — Findings

A report worker uses admin DB credentials and a client-supplied tenant ID. Write a finding including threat, evidence, impact, owner, remediation, risk decision, acceptance criteria, and retest.

### Exercise 5 — ADR

Compare shared DB + app authorization, shared DB + RLS, and dedicated DB per tenant across risk, cost, operability, blast radius, and testing. Write a conditional recommendation rather than an absolute claim.

## 26. Self-Check Questions

1. How does security architecture review differ from threat modeling and code review?
2. Why is design approval insufficient to conclude production is secure?
3. What documents are needed before an architecture review session?
4. What risks might be missed if a DFD omits queues or backups?
5. Which fields should a trust boundary record capture?
6. Why is an internal network not proof of authorization?
7. How can a valid JWT be used to exploit BOLA?
8. How does confused deputy arise in a report worker?
9. How can cache/search break tenant isolation even when DB queries are scoped?
10. When does DB RLS provide defense-in-depth, and when can it be bypassed?
11. Why does mTLS not replace service-level authorization?
12. How does a NetworkPolicy manifest differ from runtime evidence?
13. What control-plane and CI/CD risks need review?
14. How can a secret manager pose a risk if workload roles are too broad?
15. What integrity and replay controls do webhooks require?
16. Why does an event ID not guarantee exactly-once processing on its own?
17. Which security objective is affected when one tenant exhausts DB connections?
18. How must encryption reviews examine key owners and decrypt permissions?
19. How does a design gap finding differ from an evidence gap finding?
20. Why does risk acceptance not turn a control into effective?
21. What must an architecture with fail-safe behavior demonstrate?
22. How should a good ADR explain alternatives and trade-offs?
23. When is re-review mandatory?
24. Does 70% review decision coverage mean the system is 70% secure?
25. Which tests are required to verify Orders API tenant isolation?
26. How do you prove a report worker cannot send Tenant B's file to User A?
27. Can restoring from backup corrupt credential or tenant states?
28. What metadata should be attached to review evidence?
29. Who approves residual risk and who verifies implementation?
30. If AI/RAG is added to a multi-tenant SaaS, which boundaries require review?

## 27. Summary

**Architecture review** is the process of evaluating whether a system's structure, identities, data flows, and trust boundaries contain sufficient protective mechanisms against threats and satisfy security requirements. A valuable review requires **business context, DFDs, threat/risk mapping, control ownership, design alternatives, failure modes, a verification plan, and clear findings**. Reviewers must examine **authentication, object-level authorization, tenant/data isolation, cache/async flows, network/runtime, external providers/webhooks, CI/CD/control plane, cryptography, secret management, monitoring, and recovery**. Within the **SECURITY_SECURITY_ASSURANCE** module, review results primarily support **design effectiveness**; concluding that controls truly work requires **implementation tests, runtime evidence, audits, remediation, and retests**. Every conclusion must specify scope, design revision, assumptions, evidence, residual risks, and triggers for re-evaluation when the system changes.
