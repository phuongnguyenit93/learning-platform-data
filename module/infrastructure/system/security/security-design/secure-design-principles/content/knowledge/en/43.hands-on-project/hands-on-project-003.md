# Selecting Principles for Each Boundary

> **Chapter:** Comprehensive Hands-On Lab  
> **Module:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Objective:** Apply least privilege, secure defaults, defense in depth, and fail-safe error handling; identify trust boundaries, reduce the attack surface, and evaluate architectural decisions before implementation.

## 1. Problem Statement: Turning Security Principles into Architectural Decisions

In system design, statements like "apply least privilege," "encrypt connections," or "defense in depth" are generally true but insufficient for verification. A reviewer needs to know **which principle protects which boundary, against which scenario, where it is enforced, and what evidence verifies it**.

This lab places learners in the role of security architect for a multi-school online learning platform. The task is to select **secure design principles** for each **trust boundary**, prioritize principles with asset- and threat-based rationale, and translate them into controls and tests.

A **trust boundary** is any point where data, commands, or control pass between domains with different trust levels, authorities, or administrators. Boundaries are not limited to the firewall between the Internet and servers: they also exist between learners and instructors, between two tenants, between the API and database, between services and the broker, between CI pipelines and production, and between the secret manager and workloads.

One principle may apply across multiple boundaries; conversely, **not every boundary requires every principle equally**. Choose deliberately with justification rather than slapping security labels onto boxes as a formality.

### Post-Lab Capabilities

Learners will be able to:

1. Draw a data-flow diagram displaying all significant trust boundaries.
2. List assets, actors, data classifications, and sensitive operations crossing each boundary.
3. Identify attacker capabilities and invariant-violation hypotheses at each boundary.
4. Select secure design principles based on risk and enforceability.
5. Distinguish **principle**, **control**, **policy**, **implementation**, and **evidence**.
6. Place controls at the exact point of effect rather than relying solely on the perimeter.
7. Write negative tests, fault tests, and pre-release acceptance criteria.
8. Present and defend architectural decisions in an auditable design review.

## 2. Lab Structure and Deliverables

This lesson is an **end-to-end workshop** organized into phases:

| Phase | Central question | Deliverable |
|---|---|---|
| 0. Set assumptions | Whom does the system serve, and which assets matter? | Context + scope |
| 1. Map boundaries | Where do data/control cross boundaries? | DFD + boundary inventory |
| 2. Threats & invariants | What must never happen, and what can an attacker do? | Threat hypotheses + invariants |
| 3. Select principles | Which principles address the risks and why? | Principle–boundary matrix |
| 4. Design controls | How are they enforced at gateway, service, DB, IAM, queue, etc.? | Control contracts |
| 5. Verify | How do we prove valid paths work and unauthorized paths are blocked? | ALLOW/DENY tests + fault injection |
| 6. Review & prioritize | What is missing, how is it rolled out, and who owns it? | ADR, findings, rollout plan |

Final outputs should include **an architecture diagram with boundary IDs**, **a principle matrix**, **a security test suite**, and **a review decision**. A matrix cell is unacceptable if it merely states "HTTPS" or "uses JWT"; it must explain what it mitigates and where it could be bypassed.

### Lab Guardrails

Practice in an authorized environment with synthetic accounts, tenants, secrets, and data. Unauthorized-permission, replay, or network-failure scenarios must be simulated using fixtures and controlled fault injection. Do not use real data from other schools, and do not probe systems outside authorized scope.

## 3. Sample System: Multi-Tenant Online Learning Platform

Suppose the `LearningHub` application serves schools `school-a` and `school-b`. Core features:

- Learners sign in, view purchased courses, submit assignments, and download materials.
- Instructors grade assignments, publish grades, and view data for their assigned classes.
- School administrators manage members and permissions within their own tenant.
- A payment provider sends webhooks; upon valid payment, the system grants course access.
- Support handles account recovery and business exceptions.
- Reporting Worker aggregates metrics per school.
- CI/CD deploys services and database migrations into production.

### Deployment Components

| Component | Role | Sensitive resources |
|---|---|---|
| Browser/mobile | End-user-controlled client | Sessions, access tokens, returned data |
| API Gateway | Public ingress, TLS, preliminary auth, quotas | Tokens, routing, trusted headers |
| Identity Provider | Issues and verifies identities per contract | Signing keys, user identities, MFA |
| Course API | Reads courses and materials | Course metadata, entitlements, file authorization |
| Enrollment Service | Manages enrollments | Enrollment state, tenant, order references |
| Payment Webhook Adapter | Receives and verifies webhooks | Webhook signing secrets, payment events |
| Event Broker | Transfers messages between services | Topic ACLs, event payloads |
| Enrollment Consumer | Applies payment state to enrollments | Enrollment DB, inbox/dedupe |
| PostgreSQL | Stores multi-tenant business state | Learner records, permissions, and payment data |
| Object Storage/CDN | Distributes lectures/files | Private objects and signed URLs |
| Secret Manager/KMS | Manages secrets and signing/decryption privileges | Workload credentials and keys |
| Reporting Worker | Generates reports | Per-tenant projections |
| Admin/Support Console | Controlled administrative actions | User privileges, account recovery, exceptions |
| CI/CD Pipeline | Builds, deploys, schema migrations | Artifact trust, deploy identity, DB migration role |

### Sample Business Rules

An enrollment is activated only when there is a verified payment matching **order + tenant + student**, or an independently approved fee-waiver workflow. Learners in `school-a` must not read private data of `school-b`. Instructors may edit grades only for classes they are authorized to teach. Admin, batch, and consumer paths must never bypass these invariants.

## 4. Data Flow Diagram with Trust Boundaries

```mermaid
flowchart LR
  U["Browser / Mobile"] -->|B1 HTTPS| G["API Gateway"]
  G -->|B2 authenticated context| A["Course / Enrollment APIs"]
  I["Identity Provider"] -->|B3 tokens / JWKS| G
  A -->|B4 SQL| D[("PostgreSQL")]
  A -->|B5 signed URL / metadata| O[("Object Storage")]
  P["Payment Provider"] -->|B6 webhook| W["Webhook Adapter"]
  W -->|B7 internal event| Q[("Message Broker")]
  Q -->|B8 delivery| C["Enrollment Consumer"]
  C -->|B4 SQL| D
  R["Reporting Worker"] -->|B9 read-only projection| D
  S["Support Console"] -->|B10 admin operation| A
  M["Secret Manager / KMS"] -->|B11 scoped secrets / operations| A
  M -->|B11 scoped secrets / operations| W
  CI["CI/CD pipeline"] -->|B12 deployment| K["Runtime / Cluster"]
  K --> A
  K --> W
  K --> C
```

The diagram shows **primary flows**, not an asset inventory. The boundary between two tenants sits **inside** the API, DB, storage, cache, and reports, even without separate network lines in the drawing. Outbound traffic boundaries from services to external URLs or metadata services also require review even if not drawn in full.

### Reading Boundary IDs

- **B1:** user device and Internet → public gateway.
- **B2:** gateway → backend service, including direct-call and header-spoofing risks.
- **B3:** system receiving tokens/identity assertions from IdP.
- **B4:** workload → database, as well as tenant/owner boundaries inside the data.
- **B5:** API → object storage/CDN and private-content download permissions.
- **B6:** payment provider → webhook endpoint.
- **B7–B8:** adapter/broker/consumer and event publishing–processing permissions.
- **B9:** reporting workload → projection/data warehouse.
- **B10:** support/admin → privileged business operations.
- **B11:** workload → secret manager and key operations.
- **B12:** CI/CD, artifacts, and production runtime.

A passing submission must provide at least one **privilege-escalation/bypass scenario** and one **verifiable control** for each analyzed boundary.

## 5. From Trust Boundaries to Security Invariants

Before selecting principles, write a testable statement of what must never occur.

| Boundary | Minimum invariant |
|---|---|
| B1 | Requests lacking valid identity evidence cannot perform private operations |
| B2 | Callers cannot set trusted identity/tenant via spoofed headers or internal call paths |
| B3 | Tokens with wrong issuer, audience, signature, expiry, or revocation status are rejected per policy |
| B4 | A service account cannot read/modify objects outside its task or tenants outside its scope |
| B5 | Private files are downloaded only via verified permissions; URLs and caches never leak across tenants |
| B6 | Webhooks without verified authenticity/freshness never alter payment state |
| B7–B8 | Unauthorized producers/consumers cannot create enrollments; duplicate messages do not multiply effects |
| B9 | Reporting reads only approved data; never uses write credentials or accesses out-of-scope PII |
| B10 | Role/MFA/waiver operations are performed only by authorized actors with proper workflow and audit |
| B11 | Workload A cannot fetch or use Workload B's keys/secrets out of scope |
| B12 | Untrusted CI jobs cannot use production deploy privileges or alter runtime policies |

An invariant like "data must be safe" is insufficient. "A tenant A user cannot create grade records for a tenant B class via any API, import, or admin path" can be translated into tests and reviews.

### Three Dimensions to Define

- **Confidentiality:** who can read content or metadata?
- **Integrity:** who can change data, permissions, state, or policies?
- **Availability:** who can exhaust shared resources or trigger cascading failures?

Depending on the boundary, one dimension may dominate. For example, refund permissions demand very high integrity; a report with personal metrics requires confidentiality; public ingress requires resource limits as well.

## 6. Principle Set Used in This Lab

This is a practical working set, not a single universal standard. Different texts may use slightly different names; learners must interpret the actual behavior accurately.

| Code | Principle | Practical question |
|---|---|---|
| P1 | **Least privilege** | Does the principal have the minimal permissions needed for this action? |
| P2 | **Secure defaults / deny by default** | When policy/context is missing, does it default to ALLOW? |
| P3 | **Complete mediation** | Is every access and every path to an effect checked for proper permissions? |
| P4 | **Defense in depth** | If one layer fails, does an independent layer reduce the damage? |
| P5 | **Fail securely** | Do timeouts, malformed inputs, or dependency faults grant new permissions? |
| P6 | **Separation of duties** | Can the requester self-approve a sensitive action? |
| P7 | **Minimize attack surface** | Are there unnecessary ports, routes, permissions, data, or features? |
| P8 | **Trust-boundary validation** | Are data/evidence crossing a boundary authenticated, integrity-checked, and semantically validated? |
| P9 | **Compartmentalization / isolation** | If one tenant/workload is compromised, is the remainder isolated? |
| P10 | **Simplicity / least common mechanism** | Do shared components create bypasses or unnecessary complexity? |
| P11 | **Accountability and auditability** | Can actions be tied to trusted identities and decisions? |
| P12 | **Secure lifecycle / revocation** | Are permission/token/secret changes or revocations enforced on time? |

Multiple principles can apply simultaneously. For example, B4 may choose **P1 + P3 + P9** as primary and **P4 + P5 + P11** as supporting. Do not dump all P1–P12 into every cell without proving their effect.

## 7. Distinguishing Principle, Control, Implementation, and Evidence

This is the most critical part when writing decision documents.

| Level | Example at boundary service → DB |
|---|---|
| **Threat** | If Enrollment Service is compromised, attacker modifies the `payment` table |
| **Invariant** | Enrollment runtime has no permission to write payment data |
| **Principle** | P1 least privilege, P9 compartmentalization |
| **Control** | Dedicated DB account, `SELECT/INSERT/UPDATE` only on needed objects |
| **Implementation** | Role `enrollment_runtime` is not owner, narrow grants, no `BYPASSRLS` |
| **Test** | Using the exact runtime credential, attempt `UPDATE payment.transactions` |
| **Evidence** | `permission denied` and DB state unchanged; role metadata/version |
| **Residual risk** | Runtime can still read all rows in granted tables if row isolation is missing |

Stating "chose defense in depth because we used TLS" is inaccurate: TLS protects the transport, not an independent data layer or authorization. You must identify a second control capable of independently mitigating the same scenario.

### Example of a Strong Statement

> At B4, if the Enrollment Service account is compromised, an attacker must not be able to alter the payment table. Select **P1** and **P9** because per-service privilege separation limits blast radius; implement via DB roles without owner membership, granting only on the enrollment schema. Using the runtime identity to attempt a write query on the payment table must be denied by the database. Residual risk is a tenant authorization bug within permitted enrollment tables; address with P3 and row/resource controls.

## 8. How to Decide Which Principles Are Primary

Do not pick based on popularity. Use five criteria:

1. **Impact:** if the invariant breaks, does it cause financial loss, data leakage, takeover, or multi-tenant disruption?
2. **Attacker capability:** can a legitimate user, low-privilege producer, compromised workload, or operator reach this boundary?
3. **Enforcement point:** can the control block before side effects occur at this boundary?
4. **Independence:** if one control fails, does the remaining mechanism genuinely continue protecting?
5. **Operations:** can it be deployed, tested, rotated, audited, and rolled back without opening a bypass?

### Practical Prioritization Rules

- **Missing permissions or unproven identity:** prioritize P2, P3, P8.
- **Compromised credentials/services:** prioritize P1, P7, P9.
- **Data from untrusted zones:** prioritize P8, P3, and semantic validation.
- **Errors, timeouts, retries:** prioritize P5, P12, and idempotency controls.
- **Privileged administrative rights:** prioritize P1, P6, P11.
- **Shared scalability/dependencies:** consider P9, P10, P4, and quotas/bulkheads.
- **Multiple entry paths to one side effect:** place P3 where it cannot be bypassed.

A boundary may require controls beyond the enumerated principles. That is fine provided the rationale and tests are clearly stated.

## 9. Boundary Card Template for Learners

Use one template **per boundary**; do not merge paths with different attacker models onto one card.

```yaml
boundary_id: B4
source: enrollment-service
destination: postgres/enrollment-schema
assets:
  - tenant_enrollment
  - business_state
actions:
  - SELECT
  - INSERT
  - UPDATE
trust_assumption:
  - "workload identity has been verified"
attacker_capability:
  - "workload may be compromised"
invariant:
  - "runtime has no out-of-scope payment DDL/DML permissions"
principles:
  primary:
    - P1
    - P9
  supporting:
    - P3
    - P5
controls:
  - "dedicated non-owner DB role"
  - "resource/tenant authorization at service"
  - "row isolation per threat model"
negative_tests:
  - "runtime UPDATE payment => DENY"
  - "tenant A reads B => DENY"
evidence:
  - "DB role effective privileges"
  - "DB state before/after"
owner: "Enrollment team"
status: "proposed"
```

These fields are examples for a review document, **not a mandatory schema**. `status: proposed` in the sample refers only to the review card; it has nothing to do with lesson YAML state.

## 10. Boundary B1: Internet and Clients → API Gateway

### Assets and Attacker Capabilities

Clients control URLs, methods, queries, headers, bodies, request volume, and timing. Do not trust client-asserted claims about roles, tenants, device types, or UI validation results.

### Selecting Principles

- **P2 secure default:** new routes require an auth policy by default rather than accidentally being public.
- **P8 boundary validation:** enforce size, schema, HTTP method, content type, and credential verification.
- **P7 reduce attack surface:** expose only needed routes/ports; disable debug endpoints and unapproved method-override proxies.
- **P5 fail securely:** auth dependency failures never turn requests into authenticated.
- **P4 defense in depth:** backends still check granular permissions instead of trusting the gateway as the sole layer.

### Control Contract

The gateway can verify tokens, enforce TLS, limit rates/body sizes, and strip untrusted identity headers. The backend must distinguish **authenticated** from **authorized on the resource**.

One hazard: the gateway verifies a JWT, yet the service looks only at `X-User-ID`. If a secondary ingress leads directly to the backend or a client injects duplicate headers, identity can be spoofed.

### Tests

- Missing token, invalid signature/wrong audience/expired: DENY.
- Send self-declared `X-User-ID` and `X-Tenant-ID`: no privilege escalation.
- Call sensitive routes via secondary ingress or internal DNS: service still enforces controls or blocks access.
- Oversized payload/invalid JSON: rejected before side effects.
- IdP unavailable: does not auto-grant permissions; valid public endpoints may continue per policy.

## 11. Boundary B2: Gateway → Backend Service

### Why Is This Still a Trust Boundary?

Both gateway and service may run in the same Kubernetes cluster, yet the backend must not treat every internal-network request as authorized. A compromised pod, misconfigured ingress, or shared network can send direct requests.

### Selected Principles

**P3 complete mediation** requires the backend to check permissions per operation/resource. **P1** limits which methods a calling workload may invoke. **P9** uses mTLS/workload identity and network segmentation to reduce lateral movement. **P8** ensures delegated end-user context has a trusted source and audience.

### Identity Context to Distinguish

- **Workload principal:** which service is making the RPC?
- **End-user actor:** on whose behalf is the service acting, and is delegation evidenced?
- **Action:** read, update, refund, grant, delete...?
- **Resource:** concrete object, owner, and tenant?
- **Delegation:** does the token have the right audience/scope and lifetime?

mTLS proves workload identity against the chosen trust root; it **does not prove** the user is permitted to edit grades or issue refunds.

### Tests

A `reporting-worker` with a valid workload identity but lacking `enrollment:activate` permission calling an internal endpoint must be denied, despite having network connectivity. Also verify that a token issued for Course API is rejected at Payment API unless valid delegation applies.

## 12. Boundary B3: Identity Provider → Verifier and Policy

### Assets

Access tokens, issuer configuration, signing keys, sessions, refresh flows, and authentication decisions. A JWT with a valid signature can still carry the wrong audience or token type for this API.

### Selecting Principles

- **P8:** verify issuer, audience, signature, expiry, not-before, token type, and scope per contract.
- **P2:** tokens failing requirements are DENIED.
- **P12:** signing key rotation and token/permission revocation within defined validity bounds.
- **P5:** JWKS/IdP timeouts do not degrade into accepting arbitrary tokens.
- **P7:** minimize the number of trusted issuers/roots and allowed algorithms.

### Concrete Checks

| Scenario | Result |
|---|---|
| Valid token for Course API | Authenticated; still requires authorization |
| Valid signature but wrong audience | DENY |
| Wrong issuer | DENY |
| Expired or not-yet-valid token | DENY |
| Header choosing custom key URL outside trust policy | DENY |
| Key rotation within approved window | Policy-compliant tokens continue working |
| Unable to fetch new JWKS | Never trust unknown keys; verified cache used only per policy |

Do not paste real JWTs into test evidence. Use synthetic tokens in a sandbox and record assertions on decisions with safe metadata.

## 13. Boundary B4: Service → Database

This boundary determines the blast radius if runtime code or credentials are compromised.

### Selecting Principles

- **P1:** each service uses a separate DB account with only needed object privileges.
- **P9:** separate schemas/projections, RLS, or databases according to desired isolation level.
- **P3:** user/tenant/resource authorization at the service and/or data layer.
- **P4:** parameterized queries + grants + constraints/transactions.
- **P5:** permission denied, missing policy, or DB timeout never falls back to temporary admin rights.

### Distinguishing Account Privileges from Row Authorization

An `enrollment_runtime` account holding `SELECT` on `enrollments` can read many rows unless proper row limits exist. Table-level SQL grants **do not replace** business owner/tenant authorization.

```sql
-- Illustrative object-level grants; executed by an approved owner/admin.
GRANT USAGE ON SCHEMA enrollment TO enrollment_runtime;
GRANT SELECT ON TABLE enrollment.enrollments TO enrollment_runtime;
GRANT UPDATE (status, updated_at)
  ON enrollment.enrollments TO enrollment_runtime;

-- Do not grant schema owner/migration role membership to runtime.
-- Do not use GRANT ALL ON ALL TABLES to fix permission errors.
```

Review `PUBLIC` privileges, role memberships, owners, default privileges, `SECURITY DEFINER` views/functions, `BYPASSRLS`, and proxy backend roles. If RLS relies on a custom session variable `app.tenant_id`, understand that an account able to run arbitrary SQL can set that variable itself; never treat an app-set variable as proof against full app compromise.

### Tests

- Runtime can read/write valid authorized data.
- Runtime `UPDATE payment.transactions` or `DROP TABLE` must be denied by DB.
- Tenant A user cannot modify tenant B enrollments via API/import.
- Migration role is absent from runtime pods; CI never grants owner privileges to the application.
- Connection reuse A/B, transaction rollbacks, and RLS contexts do not leak across requests.

## 14. Boundary Between Tenant A and Tenant B

The boundary between two schools is a **logical boundary** spanning multiple components, not necessarily a dedicated network port.

### Selected Principles

- **P9 compartmentalization:** data and credentials are separated by tenant/workload according to risk.
- **P3 complete mediation:** every view/edit/export/search request checks ownership and sharing permissions.
- **P2 secure defaults:** records missing `tenant_id`/`visibility` never default to public.
- **P4 defense in depth:** app authz + scoped queries + RLS/constraints where appropriate.
- **P11 auditability:** privileged cross-tenant actions leave investigable records.

### Commonly Forgotten Bypasses

- List/search endpoints accepting a client-supplied tenant filter.
- CSV exports or batch reports.
- Cache keys containing only `documentId`, omitting tenant/context where needed.
- Guessable object storage URLs or mis-scoped signed URLs.
- Queue events trusting `tenantId` in the body alone.
- Support consoles holding broad privileges that skip tenant checks.
- Aggregated SQL views lacking tenant/group scoping.

### Tests

Use two synthetic tenants with distinct canaries. With principal A, attempt to read and modify IDs belonging to B via REST, export, cache, events, and admin; verify **no B data in responses or artifacts** and **no side effects on B**.

## 15. Boundary B5: Service → Object Storage/CDN

An API may enforce permissions strictly yet leave object storage public or signed URLs overly broad. This illustrates that **controls must cover every path to the asset**, not just the primary path.

### Selecting Principles

- **P3:** file download rights must be evaluated per object/resource before issuing URLs.
- **P1:** workloads hold only needed bucket/prefix and operation permissions.
- **P2:** new objects are private by default unless explicitly published via an approved workflow.
- **P7:** avoid accidental bucket listing or public ACLs.
- **P12:** signed URLs have bounded expiry and appropriate revocation/scope policies.
- **P4:** storage IAM + application authorization + audit.

### Control Contract

The API issues URLs only for objects within verified scope. Direct storage paths must have independent policies (private buckets/objects, signed URLs, or access mediation). Caches/CDNs must separate public from private content and prevent serving B's data to user A.

### Tests

1. A requests a signed URL for B's file: DENY.
2. A probes B's object key directly: storage DENIES.
3. Expired URL fails after its deadline.
4. Cache/CDN warmed with B's data then requested by A: does not return B's content.
5. Client cancels request after API issues URL: verify TTL/revocation contract and classify risk.
6. Reporting workload cannot list/download the entire private bucket just to read one report.

## 16. Boundary B6: Payment Provider → Webhook

Webhooks arrive from the Internet, even if the payload resembles a valid event. Attackers can send forged requests, tamper with bodies, replay old messages, or induce timeouts.

### Selected Principles

- **P8 validation at trust boundary:** verify provider signature/MAC, raw payload, timestamp, event ID, and schema.
- **P2:** missing/unverifiable evidence never grants course access.
- **P5:** KMS/secret/verifier errors never skip signature verification.
- **P3:** before committing enrollment, reconcile order, tenant, and payment state against authoritative sources.
- **P12:** controlled webhook key rotation and event replay windows.
- **P1:** adapter only has permission to publish verified events, not issue refunds.

### Dangerous Scenario

```text
POST /webhooks/payment
  body: { eventType: "payment.settled", tenantId: "school-a" }

Handler:
  if (signatureVerifierTimeout) continue;
  broker.publish("payment.settled", body);
```

Here, **fail-open** turns a verifier outage into the ability to inject financially impactful events. Safe handling rejects or quarantines unverified messages per provider contract, applies bounded retries, and creates no side effects.

### Tests

- Bad signature / out-of-window timestamp: DENY.
- Duplicate event ID or multiple deliveries of the same event: no multiple activations.
- Valid payment yet mismatched order/tenant: no entitlement granted.
- Secret rotation within valid window: uses right key version; rejects revoked keys after cutoff.
- Compromised adapter lacks `refund` scope.

## 17. Boundary B7–B8: Broker → Consumer → Database

A broker often provides **a path to side effects that bypasses the gateway**. An account allowed to publish to a topic should not automatically be trusted to activate enrollments.

### Selected Principles

- **P1:** topic ACLs and per-producer/consumer permissions, plus event-type restrictions where supported.
- **P8:** envelope authenticating source, schema/version, tenant/resource context.
- **P3:** consumer re-verifies business invariants before writing to DB.
- **P5:** policy/payment errors do not auto-accept events.
- **P4:** broker ACLs + consumer authorization + DB transactions.
- **P11:** trace event ID, producer identity, decision, and operation ID.
- **P12:** idempotency/replay handling and retry policies.

### Desired Flow

```mermaid
sequenceDiagram
    participant W as Webhook adapter
    participant Q as Broker
    participant C as Consumer
    participant P as Payment state
    participant D as DB
    W->>W: Verify signature/freshness
    W->>Q: Authenticated event envelope
    Q->>C: Deliver (may be duplicate)
    C->>C: Verify producer, schema, tenant
    C->>P: Check settled payment
    P-->>C: Verified status
    C->>D: Atomic dedupe + invariant + state
    D-->>C: Committed / no-op
    C-->>Q: ACK after safe processing
```

This is an illustrative design: the event envelope must be produced over a trusted channel or with appropriate integrity/authenticity mechanisms. A "gateway verified" flag does not prove business state if another producer can emit the same event type.

### Tests

- Low-privilege producer sends unauthorized `payment.settled`: blocked or causes no effect.
- Tenant B event carrying forged `tenantId=A`: consumer does not trust raw payload.
- Retries, DLQ requeue, and duplicate deliveries: no duplicate entitlement grants.
- Consumer crash before/after DB commit: idempotent, no repeated side effects.
- Out-of-order `payment.refunded` after `payment.settled`: business state machine handles consistently.

## 18. Boundary B9: Reporting Worker → Per-Tenant Data

Reporting is often a non-interactive workload yet risks broad data access. Because it runs on schedules, it easily slips past standard HTTP testing.

### Selected Principles

- **P1:** read-only account scoped to approved views/projections.
- **P9:** separate schemas/buckets/report datasets and permissions per tenant.
- **P7:** disallow arbitrary SQL or full-table exports when unnecessary.
- **P3:** requester and tenant scope checked before job creation and at execution where required.
- **P11:** audit report requests, export outcomes, and download timestamps.
- **P5:** policy failures never fall back to tenant-unrestricted queries.

### Decisions to Document Explicitly

- Who is permitted to generate cross-tenant reports and with what approval evidence?
- Could aggregated data re-identify users when group sizes are too small?
- Do report files live in a separate bucket or share space with private course objects?
- What expiry, principal binding, or revocation policy applies to report download links?
- Can the job run under a service account with broader rights than the requesting user?
- If the data warehouse is slow, could the job drop scope filters to "run faster"?

### Tests

A `school-a` admin requests a report referencing a `school-b` resource. The system must exclude/deny out-of-scope data per policy and never create downloadable artifact B in a shared bucket. Run the test using the actual reporting DB role, not an administrator fixture for the read query.

## 19. Boundary B10: Support/Admin → Privileged Operations

Support may need to recover accounts or fix enrollment issues. This is where **separation of duties** has practical value.

### Selected Principles

- **P1:** support has only task-specific operations, not blanket permissions.
- **P6:** MFA resets, special grants, or large refunds may require independent verification / two-person approval based on risk.
- **P3:** admin APIs still check action, resource, tenant, and evidence.
- **P11:** record actor, approver, reason, scope, expiry, and outcome.
- **P5:** approval service failure never self-approves requests.
- **P12:** break-glass access has a TTL and is revoked after the incident.

### Example Workflow

```text
Support creates MFA change request
  -> verify account owner via approved procedure
  -> record reason + evidence reference
  -> independent approver approves if policy requires
  -> API checks permission + state + expiry
  -> controlled execution and audit
```

Never implement a `skipAuthorization=true` UI flag for "special handling," as such flags easily become permanent bypasses. A business exception should be a **distinct action** with explicit scope, authority, and test conditions.

### Tests

- Support missing MFA-change permission: DENY.
- Requester self-approves when policy forbids: DENY.
- Expired/revoked approval: DENY.
- Break-glass outside granted resource/tenant: DENY.
- Audit pipeline unavailable: behavior obeys mandatory audit policy rather than bypassing checks.

## 20. Boundary B11: Workload → Secret Manager / KMS

A secret manager keeps secrets out of source code, yet **does not automatically enforce least privilege** if every workload can read every secret.

### Selected Principles

- **P1:** per-workload identity, permitted only to read/Sign/Decrypt required keys.
- **P9:** segregate secrets by environment, service, tenant, or purpose where appropriate.
- **P12:** rotation/revocation, short-lived credentials, and versioning.
- **P2:** missing secret never falls back to a default password.
- **P5:** provider timeout never skips signature verification or falls back to an admin key.
- **P11:** audit secret access by principal/action/resource without logging secret bytes.

### Controls

Use workload identity or appropriate federation, TLS endpoint verification, IAM specifying exact secret paths/KMS operations, and minimized runtime caching per threat model. If a service only signs, prefer KMS `Sign` where feasible so plaintext private keys need not be distributed to workloads.

### Tests

- `enrollment-api` reads `enrollment/db`: ALLOW.
- `reporting-worker` reads `payment/refund-key`: DENY.
- Staging workload reads production secret: DENY.
- KMS timeout: webhook verifier does not skip signature checks.
- Revoked credential: new connections using the old key fail per policy.

## 21. Boundary B12: CI/CD → Production

Pipelines can alter code, secret references, IAM, DB schemas, and policies. If CI trust policies are misconfigured, an attacker need only control a pull request or over-privileged workflow.

### Selected Principles

- **P1:** build/test identities have no production deploy or runtime-secret read permissions.
- **P6:** sensitive policy/DDL changes require approval and appropriate separation of duties.
- **P8:** verify artifact origin, integrity, and provenance before deploying.
- **P7:** minimize the number of credentialed jobs and production touchpoints.
- **P9:** isolate test/staging/prod environments and secret scopes.
- **P11:** audit commits, artifact digests, approvers, and deploy identities.
- **P5:** verification failure halts release; never skip signatures to "ship faster."

### Recommended Controls

- Build artifacts once in a trusted pipeline; sign or provide provenance via approved mechanisms.
- Never expose production secrets to untrusted fork PRs.
- Prefer short-lived workload federation/OIDC tightly bound to issuer, audience, repository/ref/environment.
- Separate runtime deploy privileges from database migration privileges; restrict DDL to reviewed schemas and jobs.
- Never allow pipelines to weaken policy checks or disable admission controls without authority.

### Tests

- A fork PR cannot obtain production cloud tokens.
- An artifact modified after build is rejected at deploy.
- Build pipeline lacks `kms:Decrypt` on runtime secrets.
- Migration jobs cannot run outside designated environments/roles.
- Rollback does not redeploy deprecated `allow-all` configs.

## 22. Additional Boundaries: Observability, Cache, and Backup

Beyond business flows, three auxiliary paths warrant review because they are often dismissed as "internal."

### Observability

**Assets:** logs, traces, metrics, crash dumps. **Risks:** tokens, course materials, PII, or tenant metadata landing where unauthorized people can read them.

- **P1:** restrict who can view logs on a need-to-know basis.
- **P7:** do not log raw request bodies, `Authorization` headers, or secrets.
- **P9:** partition sensitive data and retention by environment.
- **P11:** retain correlation IDs, policy decisions, and controlled audit events.
- **Tests:** inject synthetic canaries, upstream errors, and exceptions; ensure public responses/logs contain no secrets.

### Cache

**Assets:** query results, permission decisions, document contents. **Risks:** keys missing tenant/action/resource or expired ALLOWs remaining cached.

- **P3:** cache hits must not skip still-required authorization.
- **P2:** private data is never automatically cached at public layers.
- **P12:** permission TTLs/invalidation are explicitly defined.
- **P4:** API checks + key partitioning + storage ACLs.
- **Tests:** warm cache as user B, then call with same key as user A; zero B data leaked.

### Backup/Restore

**Assets:** database copies, object storage, and encryption keys. **Risks:** backup reader reads all data; cross-tenant mis-restores; unrevoked artifacts resurfacing.

- **P1:** dedicated backup/restore identity, separate from runtime accounts.
- **P9:** independent backup storage and key administration.
- **P6:** production restores require approval, avoiding single-person high-risk changes.
- **P11:** audit restores/exports, versions, and scopes.
- **Tests:** low-privilege identity cannot download backups; restoring tenant B does not inject data into A.

## 23. Summary Matrix: Which Principles Take Priority Where?

The matrix below is a **suggestion for the case study**, not a mechanical answer key for every system.

| Boundary | Primary principles | Supporting layers / rationale |
|---|---|---|
| B1 Client → Gateway | P2, P8, P7 | P5 auth error handling, P4 backend checks |
| B2 Gateway → Service | P3, P1, P9 | P8 context delegation, P4 network + service PEP |
| B3 IdP → Verifier | P8, P2, P12 | P5 when IdP/JWKS fails |
| B4 Service → DB | P1, P3, P9 | P4 queries/constraints, P5 on permission error |
| Tenant A ↔ B | P9, P3, P2 | P11 audit, P4 data controls |
| B5 Service → Storage | P3, P1, P2 | P12 signed URL expiry, P4 storage ACLs |
| B6 Provider → Webhook | P8, P2, P5 | P12 replay/rotation, P3 business checks |
| B7–B8 Broker → Consumer | P1, P8, P3 | P5 timeout, P11 event audit, P12 dedupe |
| B9 Reporting → Data | P1, P9, P3 | P7 reduce export paths, P11 trace |
| B10 Admin → Privileged API | P6, P1, P11 | P3 per-resource, P5 on approval failure |
| B11 Workload → Secrets | P1, P9, P12 | P2/P5 no unsafe fallback, P11 audit |
| B12 CI/CD → Runtime | P1, P6, P8 | P9 environments, P5 fail deployment |
| Observability | P7, P1, P11 | P9 data partitioning, retention |
| Cache | P3, P2, P12 | P4 independent permission/ACL source |
| Backup/restore | P1, P9, P6 | P11 traceability, P5 recovery control |

### How to Use It

Never grade a design by counting the number of P-codes listed. For instance, B6 with properly enforced HMAC verification, replay control, and payment business validation can outperform listing 12 principles without identifying where signatures are checked.

Every cell must lead to a **control contract** with an owner, policy, failure mode, and test. When resources are limited, prioritize boundaries where low-privilege attackers can cause severe impact and paths currently lacking controls.

## 24. Exercise 1 — Select Principles from Threat Hypotheses

For each hypothesis, select **up to three primary principles**, explain why, and specify one negative test.

| ID | Hypothesis |
|---|---|
| H1 | Client sets `X-User-ID` to impersonate another user's role |
| H2 | Tenant A user changes `courseId` to download B's material |
| H3 | Reporting Worker uses DB credentials with `DROP` rights on payment tables |
| H4 | Payment webhook lacks a valid signature yet adapter still emits event |
| H5 | `payment.settled` event is replayed twice and grants duplicate access |
| H6 | PDP does not respond; backend treats request as allowed |
| H7 | Support staff self-approves an MFA-change request they created |
| H8 | An untrusted PR runs with production deploy tokens |
| H9 | Signed URL for private file is issued via API yet bucket is also public |
| H10 | Permission cache keyed by user ID is reused for another tenant's resource |
| H11 | Refund worker's secret leaks via Enrollment API debug logs |
| H12 | Migration job runs under runtime account holding `GRANT ALL` |

**Grading:** answers must follow threat → invariant → principle → control → test, not merely list P-numbers. Candidates may choose different options from the suggested answer if they prove it mitigates the risk and aligns with the trust model.

## 25. Reference Solutions for Exercise 1

| Hypothesis | Suggested principles | Key control and negative test |
|---|---|---|
| H1 | P8, P3, P2 | Backend trusts only verified context; self-asserted headers grant no privileges |
| H2 | P3, P9, P4 | Resource-level authz + storage ACL; downloading B's document DENIES |
| H3 | P1, P9, P7 | DB runtime role reads projections only; `DROP payment` DENIES |
| H4 | P8, P2, P5 | Verify signature/freshness; verifier timeout publishes nothing |
| H5 | P3, P12, P4 | Idempotent inbox/unique business invariant; duplicate is no-op |
| H6 | P5, P2, P3 | `UNAVAILABLE` never equals `ALLOW`; DB state unchanged |
| H7 | P6, P1, P11 | Independent approval + step-up; self-approval DENIES |
| H8 | P1, P6, P8 | Untrusted CI lacks prod credentials; artifact provenance checked |
| H9 | P3, P2, P4 | Bucket private; direct unsigned download DENIES |
| H10 | P3, P12, P9 | Cache key includes principal/action/resource/context + TTL; A cannot view B |
| H11 | P1, P7, P9 | Workload lacks refund key, redact logs; canary does not leak |
| H12 | P1, P6, P9 | Separate migration/owner role; runtime DDL DENIES |

The solutions do not claim a principle implements a control by itself. For instance, P12 (lifecycle) fits H5, yet **transactional idempotency** is still required so duplicate events cause no side effects. Likewise, P8 does not solve BOLA if it checks only syntax and signatures while ignoring resource permissions.

## 26. Exercise 2 — Designing Multi-Layer Authorization

Suppose user `student-a` in `school-a` sends a request to activate enrollment `enroll-b-17` belonging to `school-b`. The token is valid, yet the user has no rights to the resource.

### Service Guard Design

```typescript
type Principal = {
  userId: string;
  tenantId: string;
  scopes: ReadonlySet<string>;
};

type ActivateCommand = {
  enrollmentId: string;
  idempotencyKey: string;
};

async function activateEnrollment(
  actor: Principal,
  cmd: ActivateCommand,
): Promise<{ operationId: string }> {
  if (!actor.scopes.has("enrollment:activate")) {
    throw new Forbidden();
  }

  return db.transaction(async tx => {
    const enrollment = await tx.lockEnrollment(cmd.enrollmentId);
    if (!enrollment) throw new NotFound();

    // Resource scope comes from data loaded from a trusted source.
    if (enrollment.tenantId !== actor.tenantId) {
      throw new NotFound(); // conceal existence per agreed policy
    }

    const permitted = await policy.canActivate(actor, enrollment);
    if (!permitted) throw new Forbidden();

    const settled = await tx.hasVerifiedSettledPayment({
      orderId: enrollment.orderId,
      tenantId: enrollment.tenantId,
      studentId: enrollment.studentId,
    });
    if (!settled) throw new Conflict();

    const operation = await tx.reserveIdempotencyKey({
      tenantId: actor.tenantId,
      actorId: actor.userId,
      action: "enrollment:activate",
      key: cmd.idempotencyKey,
      requestDigest: digest(cmd),
    });
    if (operation.state === "CONFLICT") throw new Conflict();
    if (operation.state === "COMPLETED") {
      return { operationId: operation.id };
    }

    await tx.activateIfPending(enrollment.id);
    await tx.insertOutboxEvent({
      type: "enrollment.activated",
      enrollmentId: enrollment.id,
    });
    await tx.markCompleted(operation.id);
    return { operationId: operation.id };
  });
}
```

This is **learning pseudocode**, not a complete implementation. `Principal` must come from verified authentication, `digest` must be stable over the canonical command, the transaction must ensure concurrency safety, and policy decisions must remain consistent with business state. If the policy service times out, distinguish `UNAVAILABLE` from `DENY` and **never produce a new ALLOW**.

### Discussion Questions

1. Why is checking `scopes` insufficient if the enrollment belongs to another tenant?
2. Why is reading `tenantId` from the DB record stronger than trusting a body field?
3. If another worker activates enrollments directly from the broker, where does the invariant live?
4. If the DB commits and the HTTP response is lost, how does the client retry?
5. If the secret manager or policy engine times out, what is the safe behavior?
6. If an attacker runs arbitrary SQL using the service account, what remaining controls limit the blast radius?

## 27. Exercise 3 — Policy and Data in the Database

### An Unacceptable Initial Design

```sql
-- Anti-pattern: opening permissions to all tables in the business schema.
-- GRANT ALL ON ALL TABLES IN SCHEMA enrollment TO platform_app;
```

Redesign requirements:

- Runtime account is not schema/table owner.
- No DDL privileges or `BYPASSRLS`.
- `SELECT/INSERT/UPDATE` granted only on required objects/columns.
- Reporting uses a read-only account over approved projections.
- Migrations use a separate pipeline identity.
- If using RLS for tenants, state the threat model and how tenant context is protected.
- Test effective privileges, including inherited grants, functions, and default privileges.

### Role Inspection Sample

```sql
SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolbypassrls
FROM pg_roles
WHERE rolname IN ('enrollment_runtime', 'reporting_reader');
```

This query assists configuration review in PostgreSQL; it does not replace negative tests. If Runtime can invoke a `SECURITY DEFINER` function that writes payment records, lacking direct `UPDATE payment` **is insufficient** to conclude no bypass exists.

### Acceptance Criteria

Attempting to write to payment tables using the exact runtime account must DENY, user A attempting to manipulate row B via API must DENY, and legitimate use cases still succeed. Isolation strength under account compromise must be stated honestly: RLS relying on an arbitrary app-set context variable cannot be claimed to withstand arbitrary SQL execution under that same account.

## 28. Exercise 4 — Designing and Testing Network Segmentation

A `reporting-worker` service needs to read projections and send reports via an outbound service. It does not need access to payment secret stores or the payment DB.

### Illustrative NetworkPolicy

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: reporting-default-deny-egress
  namespace: reporting
spec:
  podSelector:
    matchLabels:
      app: reporting-worker
  policyTypes:
    - Egress
  egress: []
```

This policy acts as a **default-deny egress** rule for selected pods, if supported by the CNI and no other allow policy applies. Real deployments must add narrow allow rules for DNS, reporting projections, identity, and report delivery destinations. NetworkPolicies are additive across all matching policies; inspect other rules, `hostNetwork`/mesh configurations, and actual enforcement.

### Mandatory Questions

- Which DNS, KMS, telemetry, and webhook outbound paths are legitimate for the workload?
- If egress is DENIED yet the HTTP API still returns data, is data authorization still enforced?
- If a pod is compromised, is there a path to the Kubernetes API or metadata endpoint?
- Can a low-privilege actor modify workload labels/namespaces?
- After policy rollout, how are functional canaries and DENY connectivity tests run?

**Reading YAML alone is insufficient.** Test live connectivity, policy engine/CNI enforcement, and service IAM. A `connection refused` may just mean nothing is listening at the destination, not that the policy blocked it.

## 29. Exercise 5 — Designing Fault Injection to Prove Fail-Secure

A principle is valuable only with evidence **along failure branches as well**. Build the matrix below and decide how to observe side effects.

| Fault | Boundary | Risk of failure | Safe outcome |
|---|---|---|---|
| IdP/JWKS timeout | B3 | Accepting unverified tokens | No unverified new identities accepted |
| PDP timeout | B2/B4 | `catch { return true }` | No actions granted without ALLOW |
| KMS cannot provide HMAC key | B6/B11 | Skipping signature validation | Unverified payment events not published |
| DB deadlock before commit | B4 | Partial write or duplicate retry | Rollback / idempotent retry, invariants preserved |
| Broker publish failure | B7–B8 | DB commits yet event is lost | Transactional outbox/retry |
| Duplicate event arrival | B8 | Double entitlement grant | Dedupe + business invariant |
| Stale permission cache | Tenant boundary | Revoked permission still granted | Honor revocation TTL/invalidation |
| Secret manager timeout | B11 | Falling back to admin password | No self-escalation; safe retry |
| Invalid CI artifact signature | B12 | Deploying untrusted code | Release rejected |
| Approval service error | B10 | Self-approval or skip | No out-of-policy privilege changes executed |
| Reporting DB unavailable | B9 | Export drops tenant filter | Fail or retry, zero tenant leakage |
| Audit pipeline failure | B10 | Skipping mandatory audit requirement | Durable write or halt operation per policy |

### How to Test

For each fault, determine:

1. Did the fault occur **before** or **after** the side effect?
2. Is there an "unknown commit" state? How is the client instructed to retry?
3. Are any caches or pre-verified decisions still valid?
4. What is the HTTP outcome? Does the response leak sensitive details?
5. Are DB rows, outbox, broker, objects, and audit in expected states?
6. Does the handling unduly impact legitimate users?

There is no need to cause DoS or break live services to practice. Use fault injection in an authorized environment and document test limitations.

## 30. Exercise 6 — Threat-to-Principle Traceability

To avoid choosing principles by gut feeling, build a traceability table:

| Threat ID | Asset / attacker | Boundary | Invariant | Principle | Control / owner | Test evidence |
|---|---|---|---|---|---|---|
| T-01 | Forged token from client | B1/B3 | No spoofed identity | P8, P2 | Verify issuer/audience/signature; IAM team | Wrong-audience token DENY |
| T-02 | User A reads B's file | Tenant/B5 | No cross-tenant leak | P3, P9 | API PEP + private bucket; Course team | A downloads B DENY |
| T-03 | Compromised workload | B4 | No payment writes | P1, P9 | DB grants; Database team | `UPDATE payment` DENY |
| T-04 | Forged webhook | B6 | No unpaid grants | P8, P5 | Webhook verifier; Payment team | Invalid signature emits no event |
| T-05 | Event replay | B8 | No duplicate side effects | P12, P4 | Idempotent consumer; Enrollment team | Duplicate event is no-op |
| T-06 | External PR in CI | B12 | No prod changes | P1, P8 | Build/deploy IAM; Platform team | Untrusted PR prod DENY |

This matrix is not paperwork to fill out mechanically. Every new finding or architectural change should trace from threat to control and test. If an owner or evidence for a critical control is unknown, record **NEEDS_EVIDENCE** rather than assuming PASS.

## 31. Reviewing Emergency Scenarios and Exceptions

Real systems face customer emergencies, DB maintenance, or config rollbacks. This is where "temporary" changes frequently shatter multiple boundaries.

### Rules for Exceptions

- Valid business justification and risk-owner approval.
- Bounded identity, action, tenant/resource, and expiration.
- Never override hard security invariants like signature verification or cross-tenant isolation rules.
- Step-up authentication / dual control where risk demands.
- Sufficient audit logging for investigation without leaking secrets.
- Automatic expiration, revocation procedure, and post-closure testing.
- Never enable `disableAuth`, `skipTenantCheck`, or `allowAllOnError` as routine operational fixes.

### Rollback Is Not Downgrade

If an authz rollout breaks legitimate clients, halt the canary, fix the policy, issue explicit valid grants, or restore UI behavior. Never revert to code allowing every user to download private files. A rollback may restore legacy functionality yet must preserve established security invariants.

## 32. Verification Plan from Unit to Runtime

### Unit and Policy Tests

- Default DENY behavior when policies/claims are missing.
- Schema, issuer/audience, and tenant/resource logic checks.
- Per-action permissions: read differs from update/delete.
- Decision cache keys and expirations.
- State machine/idempotency and conflict handling.

### Integration Tests

- HTTP calls across gateway and direct backend paths.
- Distinct workload identities across RPC, DB, and secret manager.
- Broker ACLs with low-privilege producers; DLQ/retries.
- DB roles/tables/functions/RLS, interleaved tenant requests on connection pools.
- Direct storage access, signed URLs, caches/CDNs.
- Secret rotation and old-credential revocation.

### End-to-End / Fault Tests

- Validly paying learner receives course access exactly once.
- Cross-tenant learner cannot view materials, grades, or enrollments.
- Authorized support acts within approval; unauthorized callers are blocked.
- Unavailable IdP/PDP/KMS/payment creates no unauthorized side effects.
- Duplicate events, post-commit crashes, and retries uphold invariants.
- Controlled load from one tenant does not break promised isolation/quotas.

### Post-Deploy Verification

Inspect policies in runtime, not just declarative files: confirm effective roles/grants, enforced NetworkPolicies, secondary ingresses, secret grants, CI trust policies, and policy versions across every instance. Verify whether deploys updated both the data plane and control plane.

## 33. Boundary Evaluation Scorecard

Use a scorecard to align review teams and avoid an unsubstantiated feeling of being "secure enough."

| Criterion | 0 — Missing | 1 — Partial | 2 — Evidenced |
|---|---|---|---|
| Clear trust boundary | Source/destination unknown | Diagram exists, misses secondary paths | Callers, data, and alternate paths cataloged |
| Measurable invariant | Vague statement | Invariant exists, hard to test | Concrete ALLOW/DENY and side-effect conditions |
| Justified principles | Name-dropped principles | Preliminary rationale | Explicit threat–invariant–principle linkage |
| Properly placed controls | UI/perimeter only | Service controls, missing other paths | Enforced across all effect-producing paths |
| Least privilege | Wildcard accounts | Some restricted privileges | Effective privileges verified |
| Fail secure | Errors may ALLOW | Handlers exist, no fault tests | Timeout/failure tests uphold invariants |
| Defense in depth | Single layer | Multiple interdependent layers | Independent layers proven to limit blast radius |
| Verification | Positive tests only | Isolated negative tests | Integration/fault/side-effect tests |
| Ownership | No owner | Owner without deadline | Owner, deadline, drift monitoring |
| Residual risk | Ignored | Generic risks noted | Specific risks, scope, and plans |

Maximum score is 20 per boundary in this example. **Never use total points to excuse a critical vulnerability**: one broken invariant on a public path can block a release even if all other cells score full marks. The scorecard is a communication aid, not a replacement for risk-based decisions.

## 34. ADR (Architecture Decision Record) Template

An architectural decision needs enough detail for others to audit when the system changes.

```markdown
# ADR: Authorization and Controls at B4 (Enrollment Service → DB)

## Status
Proposed

## Context
Service handles multiple tenants. Current runtime account holds overly broad privileges.

## Security invariants
- Runtime never writes to payment schema.
- User A never alters tenant B enrollments.
- Payment and enrollment state remain consistent on commit.

## Principles
- P1 Least privilege: narrow account privileges.
- P3 Complete mediation: check action/resource.
- P9 Compartmentalization: separate permissions by schema/tenant.
- P5 Fail securely: timeouts never grant new permissions.

## Decision
Use dedicated runtime role, parameterized SQL, service-layer authorization,
DB constraints/transactions, and row isolation aligned with threat model.

## Rejected alternatives
- GRANT ALL for easy deployment: excessive blast radius.
- Gateway-only checks: fails to cover event consumers and SQL layer.

## Evidence required
- Role effective privileges.
- Cross-tenant DENY test; DB unchanged.
- DB/policy outage test; zero side effects.
- Positive test proving valid activation still works.

## Owner, rollout, residual risk
Owner: Enrollment + Database teams.
Per-tenant canary, scoped permissions, monitor permission denials.
Residual risk: SQL injection could still read granted rows if row isolation is weak.
```

The ADR structure is a review template; team names, risks, and tests must reflect the actual system. An **untested** decision must not be marked `Status: Approved` simply because prose was written.

## 35. Capstone Lab: Map From Scratch

Without peeking at Section 23's suggested matrix, solve the following problem:

### Architectural Change

LearningHub adds a feature: school admins can upload a CSV containing learner IDs and courses to batch-grant course access. A worker processes the file in object storage, checks payment conditions, and updates enrollments. Files may contain thousands of rows, including wrong-tenant rows, duplicates, nonexistent learners, and formatting errors.

### Business Requirements

- Only a school's admin may create batches for that exact school.
- Paid course access must never be granted without settled payment evidence or an approved scholarship exception.
- Other tenants' data must never be read, modified, or leaked in error reports.
- A bad row must not expand the batch into out-of-scope privileges.
- Retries after worker crashes must not create duplicate enrollments.
- Completed jobs produce a sanitized error report containing no secrets or out-of-scope data.

### Tasks

1. Draw a DFD from browser → admin API → object storage → queue → batch worker → DB/payment → report.
2. Mark at least **six boundaries**, including the tenant boundary and runtime → secret manager.
3. For each boundary, choose **two or three primary principles** and explain why.
4. Write three invariants covering tenant isolation, payment, and duplicate side effects.
5. Specify authorization policies for upload/admin, object storage, queue producer, worker, and database.
6. Pinpoint where tenant context is verified so a `tenantId` inside the CSV cannot grant authority.
7. Design transactions/idempotency per row or whole batch per contract.
8. Propose an error-report format avoiding enumeration and PII leaks.
9. Define behavior when DB, PDP, payment, or broker is unavailable.
10. Write at least eight ALLOW/DENY/fault tests verifying side effects.
11. Write an ADR listing two rejected options and why.
12. Define sufficient conditions to allow canarying on one test tenant.

### Technical Hint

```mermaid
flowchart LR
  A["Admin"] -->|Authn / tenant role| API["Batch API"]
  API -->|Restricted upload| S[("Private Object Storage")]
  API -->|Authorized job command| Q[("Queue")]
  Q --> W["Batch Worker"]
  W -->|Read restricted object| S
  W -->|Validate payment / entitlement| P["Payment/Policy"]
  W -->|Atomic update + dedupe| DB[("Enrollment DB")]
  W -->|Sanitized result| R[("Result Storage")]
  API -->|Authorized download| R
```

Be sure to distinguish **checking once at job creation** from **checking before side effects when the worker executes**. Admin privileges, file ownership, or payment states can change between the two steps; freshness policies must be defined and tested.

## 36. Reference Solution for the Capstone Lab

### Boundaries and Principles

| Boundary | Primary selection | Control |
|---|---|---|
| Admin → Batch API | P3, P8, P2 | Verify admin tenant/resource; missing scope DENIES |
| API → Private Storage | P1, P3, P9 | Tenant-scoped upload key, private bucket, pipeline malware/format validation |
| API → Queue | P1, P8, P11 | Authenticated producer, job envelope integrity, audit |
| Queue → Worker | P3, P8, P5 | Worker accepts jobs only from allowed issuers, re-checks invariants |
| Worker → Payment/Policy | P3, P5, P12 | Verified payment/approval; timeouts grant nothing |
| Worker → DB | P1, P3, P4 | Narrow runtime DB role, transactions, row/tenant scope |
| Worker → Result Storage | P1, P9, P7 | Sanitized results, retention, and admin-scoped download |
| Workload → Secrets | P1, P9, P12 | Scoped identity, no hardcoded fallbacks |

### Three Minimum Invariants

1. **Tenant invariant:** every processed row must belong to the verified tenant bound to the job and authoritative DB records. Tenant IDs inside the CSV carry no independent authority.
2. **Payment invariant:** every activated enrollment must correspond to a settled payment matched on order/tenant/student or a valid scholarship exception.
3. **Idempotency invariant:** reprocessing the same job/row does not double-activate or emit duplicate business events beyond chosen semantics.

### Mandatory Tests

- Admin A uploads valid file A: ALLOW; exact expected row count.
- Non-admin user creates batch: DENY.
- Admin A submits CSV containing row B: row rejected, DB B unchanged.
- Signed upload URL used out of scope: DENY.
- Low-privilege producer emits job: DENIED at broker/consumer.
- Worker receives job lacking auth context: unprocessed.
- Unsettled payment or payment service outage: no access granted.
- Worker crashes mid-transaction: retry creates no duplicates.
- Same job/key with different file digest: conflict, not overwritten.
- Error report contains no sensitive data from B.
- Secret manager timeout: worker never falls back to admin credentials.
- Revoked permission cache: honors defined freshness rules.

### Acceptance Criteria

Zero cross-tenant side effects, zero unapproved enrollments, zero duplicate processing; legitimate users retain a working import path and receive results. Evidence includes trace IDs, before/after DB snapshots, event counts, IAM/DB grants, and policy versions in the test environment. Boundary owners sign off on their respective scopes.

## 37. Common Mistakes When Doing This Lab

### Choosing a Principle Without Specifying Where It Is Enforced

> "Use least privilege at the API."

This lacks account/role, action/resource, and enforcement location. Be concrete: `reporting_reader` has `SELECT` only on approved aggregate views; `UPDATE enrollment` tests must DENY.

### Assuming the Internal Network Is Unconditionally Trusted

A pod can be compromised or a service can call the wrong API. NetworkPolicy and mTLS are necessary layers, yet do not replace resource-level authorization.

### Using Principles as Independent Checkboxes

"We have defense in depth because we use both JWT and TLS" is insufficient. Those two layers address different threats; explain what the second layer still stops when the first fails.

### Checking Only HTTP Responses

An API can return `403` after the DB already committed. Verify side effects, outbox, cache, object storage, and notifications.

### Forgetting Batch, Admin, and Event Paths

The gateway may be sound while an import worker holds broad write privileges. Start from protected effects and trace **every path capable of producing them**.

### Using Fail-Open to Improve UX

A PDP/KMS failure is not proof the user holds permissions. Availability must rely on valid caches, safe fallback policies, or retry guidance—never skipping checks.

### Grading by Number of Principles

A matrix cell listing ten principles with no tests is worse than one listing two principles with an exact enforcing control and verification evidence.

### Omitting Residual Risk

No single control eliminates all threats. Reviewers must note remaining risks, such as compromised runtime credentials or broad SQL reads across granted tables.

## 38. Submission and Review Checklist

- [ ] Identified assets, actors, data classifications, and sensitive business operations.
- [ ] DFD includes boundary IDs, direct, async, administrative, and operational flows.
- [ ] Each boundary lists source, destination, trust assumptions, and attacker capabilities.
- [ ] Invariants state what is forbidden at each protected effect.
- [ ] Principles are chosen with threat- and risk-based rationale, not meaningless lists.
- [ ] Clearly distinguishes principle, control, implementation, and evidence.
- [ ] Each control has enforcement point, owner, default behavior, and failure mode.
- [ ] Authentication is not confused with resource-level authorization.
- [ ] Workload identity is not confused with end-user delegation.
- [ ] Tenant/owner checks use real resources rather than client-declared values.
- [ ] Backends, consumers, imports, reports, and admins enforce matching invariants.
- [ ] DB roles/IAM/secrets are restricted and verified with negative tests.
- [ ] Public/private data, signed URLs, caches, and logs are properly differentiated.
- [ ] Webhooks/queues verify origin, integrity, replay, and idempotency.
- [ ] Transactions preserve atomicity, error handling, and ambiguous-commit states.
- [ ] Fault tests cover unavailable IdP/PDP/KMS/DB/broker/approval.
- [ ] ALLOW tests ensure valid business workflows still function.
- [ ] DENY tests verify zero side effects, not merely HTTP status codes.
- [ ] Security observability exists without logging unneeded tokens/secrets/PII.
- [ ] CI/CD, backups, and break-glass paths are evaluated.
- [ ] Scorecard/ADR captures owners, evidence, residual risks, and deadlines.
- [ ] No `allow-all` paths opened to work around compatibility or rollback bugs.
- [ ] PASS/FAIL/NEEDS_EVIDENCE verdict aligns with critical invariants.

## 39. Key Takeaways

**Selecting principles for each boundary** is the practice of converting "secure design" philosophy into concrete, testable decisions. First understand **which assets are protected, who can cross boundaries, which effects must be prevented, and what can fail**. Only then select least privilege, secure defaults, complete mediation, defense in depth, fail securely, separation of duties, compartmentalization, and other applicable principles.

A design holds value only when every principle connects to **an enforced control in the right location**, **an accountable owner**, **explicit failure behavior**, **positive and negative tests**, and **evidence of real side effects**. No security boundary is safe merely because it is labeled "internal" or drawn in a diagram. Ultimately, the design must prove authorized users complete their work, unauthorized users cannot bypass controls, and a failing or compromised component does not automatically collapse the system's trust boundaries.
