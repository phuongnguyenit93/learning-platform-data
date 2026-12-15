# Trust Boundary Review: Examining Trust Boundaries in Security Design

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **trust boundary** and the objective of **trust boundary review** in *security design review*, distinguishing it from network segmentation, service boundaries, administrative boundaries, and resilience/failure domains.
2. Identify **actors, assets, data stores, processes, flows, identities, entry points, and trust zones** on architecture/data flow diagrams (DFD).
3. Enumerate every point where information or privileges cross a trust boundary and ask **"on what evidence does the receiver trust the data, identity, and privileges from the sender?"**
4. Analyze boundary threats: spoofing, tampering, repudiation, information disclosure, denial of service, and elevation of privilege; recognize confused deputy, IDOR/BOLA, replay, SSRF, and bypasses.
5. Review the adequacy of **authentication, authorization, input validation, data protection, secure transport, key/secret handling, auditing, error handling, and safe failure** on each crossing path.
6. Build a **trust-boundary register, review checklist, requirement/control mapping, review findings, and risk decisions** with clear owners.
7. Design **positive, negative, integration, and failure-path tests**, along with implementation/operational evidence to verify the design was executed.
8. Write **bounded assurance claims**, avoiding "secure" conclusions derived solely from unverified diagrams or configurations.

Within the **SECURITY_SECURITY_ASSURANCE** module, the goal is to build an **evidence-backed** way of evaluating whether a system meets security objectives—from risk analysis, requirements, and controls to testing, auditing, finding remediation, and continuous assurance. The **Trust Boundary Review** topic in the **Security design review** chapter centers on a high-impact architectural question: **Where do data or commands move from a domain with one set of trust assumptions to another, and what controls prevent the receiver from placing misplaced trust?**

> **Core principle:** A trust boundary is not a decorative line on a diagram. Every boundary crossing must carry a **security contract**: verifying the sender, checking authorization, validating data origin and integrity, scoping privileges, protecting transit, logging events, and failing safely when verification is not possible.

## 1. What Is a Trust Boundary?

A **trust boundary** is a point or zone where, as a data flow, invocation, session, token, or administrative privilege crosses it, **assumptions about trustworthiness and authority change**. The receiving component must not treat the sender's data/identity/control signals as valid merely because a connection was established or both components reside on the same network.

Example: A browser sends a request to an API. The browser can alter JSON, URLs, and headers. The API must verify identity, permissions, and data validity; it must not trust self-asserted `role=admin` or `tenantId=A` values from the browser.

Another example: A worker is granted permission to read multiple tenants from a database. The API gateway already checked that the user has export privileges, yet if the worker accepts an arbitrary list of object IDs without binding each object to a **verified tenant/owner**, the user can turn the worker into a **confused deputy**. Critical boundaries exist not only at `browser → API`, but also at **business request → privileged worker → data store**.

### 1.1. Key Distinctions to Remember

| Concept | Central Question | Example |
|---|---|---|
| **Trust boundary** | Where must identity, permissions, data, or assumptions be re-verified? | Client → API; workload → KMS |
| **Network boundary** | Which network/traffic is routed or filtered? | Public subnet → private subnet |
| **Service boundary** | Which component owns the API and responsibility? | Payment API → Refund Worker |
| **Data ownership boundary** | Who is allowed to access/modify a dataset or field? | Tenant A → Tenant B's data |
| **Administrative/control-plane boundary** | Who can alter policies, deployments, configs, and grants? | Developer account → production admin |
| **Failure/resilience boundary** | How far can errors, overload, or compromise propagate? | Dedicated cell or dedicated worker pool |
| **Compliance/legal boundary** | Where do data processing obligations or rights change? | Organization → data processor/vendor |

Two boundaries may overlap, but they are not synonymous. **A private network does not automatically make users/services trusted.** An mTLS service mesh can authenticate workload-to-workload connections yet **does not automatically enforce business permissions on individual invoices**. Separating a microservice behind a gateway does not guarantee every entry point passes through the same policy.

### 1.2. Boundaries Are Relationships, Not Just Servers

Trust boundaries can exist between:

- Regular users and privileged administrators.
- Two tenants sharing the same application/database.
- An authenticated request and a sensitive action requiring **step-up**.
- A workload and a token/secret passed to call another system.
- An API and an external vendor webhook, even when both use HTTPS.
- An application and a KMS/HSM with decrypt privileges.
- A CI/CD pipeline and the production deployment control plane.
- Externally sourced data and automated parsers/tools.
- Policy decisions and data-plane execution paths.

Not every boundary has a physical firewall. **Tenant ownership checks, object-level authorization, token audience validation, and schema validation** are likewise mandatory enforcement mechanisms at logical boundaries.

### 1.3. Purpose of the Review

Trust boundary review verifies that:

1. **Diagrams accurately depict the system**: complete actors, flows, and implicit dependencies.
2. **Every boundary crossing is identified** with transparent trust rationale.
3. **Claims about identity, scope, data origin, and policy** are enforced by appropriate controls.
4. **Threat scenarios** attach to specific crossing paths rather than product names alone.
5. **Failure/degraded behavior** does not bypass controls when dependencies fail.
6. **Evidence and tests** are sufficient to prove controls work within scope.
7. **Risks/gaps** have owners, decisions, and remediation/retest plans.

A good review can conclude a design **requires changes**. That is the value of early review: preventing vulnerabilities at the architectural stage before they become production incidents.

## 2. Preparing Inputs for Security Design Review

A system does not need to be running in production to be reviewed, but the architecture and assumptions must be sufficiently clear. Key inputs:

| Input | Required Content | What Happens If Missing? |
|---|---|---|
| **Business use cases** | Who does what, for what purpose, with what data | Cannot identify actions needing protection |
| **Security objectives** | Confidentiality, integrity, availability, traceability | Unknown success criteria |
| **Asset/data inventory** | Datasets, secrets, identities, logs, keys | Misses assets and leakage paths |
| **Data classification** | Public/internal/restricted per policy | Lacks protection requirements when data moves |
| **Architecture/DFD** | Processes, data stores, external entities, flows | Cannot see boundary crossings |
| **Deployment topology** | Accounts, regions, clusters, VPCs, endpoints | Easy to confuse logical with physical isolation |
| **Identity/authorization design** | AuthN, roles, ABAC, workload IDs, sessions | Easy to overlook privilege escalation |
| **Integration contracts** | Webhooks, queues, APIs, files, third parties | Unclear who verifies inputs and callbacks |
| **Cryptography/key design** | TLS, encryption, KEK/DEK, KMS scope | Hides key custody and unwrap boundaries |
| **Policy/risk baseline** | Approved standards, requirements, threat model | No benchmark for evaluation |
| **Known assumptions/changes** | Legacy paths, feature flags, exceptions | Claims exceed actual scope |

### 2.1. Checking for Missing Diagram Elements

A neat architecture diagram showing only "Frontend → API → DB" almost always lacks review details. Ask:

- Where do browser/mobile/third-party clients sit?
- Edge, API gateway, service mesh, sidecars, and direct service paths?
- Admin portals, debug endpoints, support tools?
- Queues, event buses, workers, cron jobs, batch exports, and webhooks?
- Object storage, caches, backups, log pipelines, and analytics?
- IdP, policy engine, device posture, KMS/secrets service?
- CI/CD, IaC, release signing, artifact registries, and admin consoles?
- Vendor processors and data residency boundaries?
- **Data return paths** and how downloads/exports are authorized?

Do not draw only the **happy path**. Data can flow through **retry queues, DLQs, caches, backups, temporary files, support tickets, and operator workflows** omitted from initial diagrams.

### 2.2. Scope and Trust Assumptions

Record clearly:

- **Scope:** system, components, environments, tenants, release/architecture version.
- **Assumptions:** e.g., IdP signs tokens using an approved protocol; KMS enforces key policies.
- **Dependencies:** which assumptions must be proven via config/test/provider evidence?
- **Out-of-scope:** with rationale and owner; never treat out-of-scope parts as secure.
- **Unknowns:** must be verified; never mark "trusted" just because no defect was spotted.

Example review note:

> "Payment API assumes object owner is retrieved from Payment DB; currently there is no evidence the worker uses the same source. The review concludes only on the API path and opens a finding for the worker path."

## 3. Drawing DFDs and Placing Trust Boundaries

### 3.1. DFD Elements

A **Data Flow Diagram (DFD)** uses:

- **External entity:** browser, mobile, vendor, operator, or out-of-scope service.
- **Process:** API, worker, policy engine, transformer, or gateway.
- **Data store:** database, object storage, cache, queue, backup, or log store.
- **Data flow:** request, response, event, file, secret, token, or control instruction.
- **Trust boundary:** zone where trust level, privileges, or verification responsibility changes.

A DFD is one perspective. Supplement with **sequence diagrams, C4/container diagrams, IAM graphs, deployment/account maps**, and real metadata; do not force every detail into a single chart.

### 3.2. Example: Multi-Tenant Invoicing Platform

Suppose **InvoiceHub** serves enterprises A and B, supporting invoice viewing and asynchronous CSV exports. It has a website, edge gateway, Invoice API, Export Worker, Queue, Database, Object Storage, and a notification vendor.

~~~mermaid
flowchart TD
    U["Browser / external subject"] -->|"request + token + object ID"| GW["Gateway / edge PEP"]
    GW -->|"verified request context"| API["Invoice API"]
    API -->|"read / ownership lookup"| DB[("Invoice database")]
    API -->|"authorized export job"| Q[("Job queue")]
    Q -->|"job event"| W["Export worker"]
    W -->|"read records"| DB
    W -->|"write export"| OS[("Export object storage")]
    W -->|"event"| V["Notification vendor"]
    OS -->|"authorized download"| DL["Download gateway"]
    DL --> U
    API --> IDP["Identity / authorization services"]
    W --> IDP
    API --> LOG[("Protected audit store")]
    W --> LOG
    DL --> LOG
~~~

This diagram does not yet draw formal boundaries; the next review step is **grouping components by responsibility/trust assumption domains** and labeling each crossing:

| Boundary ID | Crossing | What Is Challenged |
|---|---|---|
| **TB-01** | Browser → Gateway/API | Are client inputs and tokens authenticated and properly scoped? |
| **TB-02** | Gateway → Invoice API | If the gateway authenticates, does the service still need object authorization? |
| **TB-03** | Invoice API → Database | Does the service identity hold broad DB rights; are requests tenant-scoped? |
| **TB-04** | API → Queue → Worker | Can job metadata be forged, replayed, or go stale? |
| **TB-05** | Worker → Object Storage/Download | Are files restricted by recipient, tenant, expiry, and audited? |
| **TB-06** | Worker → Vendor | What data leaves externally; are webhooks/replies verified? |
| **TB-07** | Workloads → IdP/Policy | Do tokens, roles, and device/tenant attributes have sufficient freshness? |
| **TB-08** | Workloads → Audit | Who writes and who can alter/delete logs; what happens when audit is down? |

This is an **illustrative catalog**. Real reviews must map boundaries to **exact product flows** and may include KMS, CI/CD, backups, and admin/control planes.

### 3.3. Illustrating Trust Zones

~~~mermaid
flowchart LR
  subgraph EXT["External / lower-trust domain"]
    C["Browser / vendor client"]
  end
  subgraph EDGE["Edge domain"]
    G["Gateway: AuthN, request limits"]
  end
  subgraph APP["Application domain"]
    A["Invoice API: object AuthZ"]
    Q["Queue"]
    W["Worker: job scope recheck"]
  end
  subgraph DATA["Protected data domain"]
    D[("Tenant-scoped records")]
    O[("Export objects")]
  end
  C -->|"TB-01"| G
  G -->|"TB-02"| A
  A -->|"TB-03"| D
  A -->|"TB-04"| Q
  Q --> W
  W -->|"TB-03"| D
  W -->|"TB-05"| O
~~~

Do not infer from API and worker sharing an "Application domain" box that **the worker needs no authorization checks**. When a worker processes job metadata from a queue, tenant context can shift and the service account holds broad privileges, so **logical trust boundaries** still exist at `API → queue → worker` and `worker → DB`.

### 3.4. Both Outbound and Return Paths Matter

A request–response has at least two directions:

- Inbound request: **client input, user token, role, tenant ID, payload**.
- Outbound response: **PII, data fields, error details, pagination metadata, file links**.

Reviews must not stop at "request authenticated." Inspect **output authorization, redaction, information disclosure, cache headers, URL expiry, and error messages**. For example, an API might return HTTP 403 yet accidentally include another tenant's invoice title in the response body.

## 4. Method for Reviewing Each Boundary Crossing

### 4.1. Inspection Contract at Each Crossing

A practical approach uses the **I–A–D–P–E–F** questionnaire:

- **I — Identity:** Who is the actual sender? Which evidence authenticates them? Machine, user, and delegation on behalf of a user?
- **A — Authorization:** Is the action on the specific object/resource permitted? Privilege scope, tenant, delegation, purpose?
- **D — Data:** Where do data/tokens originate, are they intact and classified? Input validation, output filtering?
- **P — Protection:** Protection in transit and at rest: TLS/mTLS, key/secret scoping, encryption, quotas?
- **E — Evidence:** Are decisions, enforcement, correlation, policy versions, and audits observable?
- **F — Failure:** When authentication, ownership lookup, KMS, policy engine, or audit pipeline fails, is there **safe failure**?

Each question needs a **review outcome** (satisfied/gap/unknown/not applicable) and **evidence references**. Avoid marking PASS merely because a document states "TLS is enabled."

### 4.2. Identity and Authentication

Check:

1. How is **user identity** verified via IdP/session/token? Do tokens have valid issuer/audience/expiry/signature?
2. Is **workload identity** verified via mTLS, workload tokens, or another trusted mechanism? Are overly broad shared secrets/IP allowlists still used?
3. When a service calls on behalf of a user, how are **caller identity** and **end-user authorization context** bound together?
4. Can credentials be **replayed** or tokens reused from another environment/service?
5. When an account/role/key is revoked, within what timeframe do consumers update?
6. If the IdP is unavailable, does the system **skip verification** or use justified/freshness-bounded caching?

**TLS encrypts the channel** and may authenticate peers, yet does not prove a user is permitted to invoke a business operation. Checking only `userId` in JSON is not authentication.

### 4.3. Authorization and Privilege Boundaries

Ask:

- Who holds `invoice.read` versus `invoice.export`, `refund.approve`, or `key.decrypt`?
- Are **role-based** and **object-level/tenant authorization** distinguished?
- Is owner data verified from an authoritative source, or trusted from request headers?
- Can a workload with multi-tenant read privileges be abused as a **confused deputy**?
- Do admin/support roles have **break-glass**, step-up, JIT privileges, approvals, and auditing?
- **Separation of duties:** Can the creator self-approve a transaction?
- When roles/policies change, how are pending jobs and cached permits handled?

Examine both **control plane** and **data plane**: an admin able to edit policies across all tenants causes wide impact even if data-path APIs are tightly locked down.

### 4.4. Input Integrity and Parsing Boundaries

Every piece of data crossing a boundary must be assessed against a **data contract**:

- Schema, data types, ranges, sizes, and encodings.
- Unexpected fields, duplicate headers, ambiguous JSON, or parameter pollution.
- URL/path canonicalization, ID normalization, path traversal.
- File upload validation, content type, size, zip bombs.
- SQL/command/template injection and unsafe deserialization.
- SSRF via user-supplied URLs; function-based destination allowlisting and metadata endpoint protection.
- Replay, out-of-order messages, duplicate event IDs, and idempotency.
- Parser differentials across gateways, proxies, APIs, and backends.

Validation does not belong only at the edge. **Boundaries between queues and workers** or between APIs and third-party webhook parsers also require inspection, as payloads may be altered in transit or originate from lower-trust sources.

### 4.5. Data Confidentiality, Integrity, and Privacy

Determine:

- Which fields are public/internal/restricted? Are there PII, credentials, secrets, or keys?
- Is data **minimized** when crossing domains/vendors?
- Which channels use TLS or baseline-equivalent protections? Is endpoint identity verified?
- When stored/copied to queues, caches, exports, logs, or backups, are **classification and retention** preserved?
- For sensitive content, are encryption and key ownership properly scoped?
- Is tampering/replay prevented via signatures/MACs/context binding where appropriate?
- Can wrong-tenant, wrong-field, or unnecessary data be returned to clients?
- Are vendor accountability, contracts, and processing evidence established?

**Successful encryption** does not prove **correct access authorization**. A user permitted to decrypt another tenant's data remains a boundary failure even if AES executes flawlessly.

### 4.6. Auditing, Monitoring, and Accountability

A review must specify:

- Which events must be logged at ingress, decision, action, error, and admin change points?
- How are **request ID ↔ decision ID ↔ worker job ID ↔ object ID ↔ actual outcome** correlated?
- Do logs capture principal, scope, operation, time, outcome, and policy version while **excluding unnecessary secrets/PII**?
- Is the audit store protected from the executing principal and policy editors?
- When telemetry drops, is there a health alert/degraded status or silent drop?
- Are anomalous boundary crossings detected, such as cross-tenant access, unexpected privileged actions, or admin policy changes?

"Requests are logged" differs from **having evidence that requests were blocked or acted only on authorized data**.

### 4.7. Failure and Degraded Behavior

For each crossing, hypothesize:

1. Token validator/IdP timeout.
2. Authorization engine or ownership database unresponsive.
3. KMS unable to unwrap DEKs.
4. Queue/network delays causing retries/out-of-order delivery.
5. Audit pipeline disconnected.
6. Vendor callbacks duplicated, mis-signed, or expired.
7. Session revoked after job submission.
8. Failover to a region holding different policy/secret versions.

Require a **safe state** for every case. Never fail-open automatically when permissions cannot be verified; nor blindly fail-closed on every task while ignoring critical availability. Choose based on **risks, obligations, business invariants, and approved policy**, backed by tests and explicit limits.

## 5. Using STRIDE to Discover Threats at Trust Boundaries

**STRIDE** systematizes threat questioning. It does not replace asset inventories, domain expertise, or risk analysis. During review, use STRIDE as a **prompting set to avoid omissions**.

| STRIDE | Boundary Question | Scenario | Security Property / Control |
|---|---|---|---|
| **S — Spoofing** | Can the sender impersonate another identity? | Webhook spoofs provider, wrong-audience token | Authentication, signature/token validation, peer identity |
| **T — Tampering** | Can payloads/policies be modified? | Job event alters tenant; CI modifies artifact | Integrity protection, schemas, provenance, signature/MAC |
| **R — Repudiation** | Can actions be denied? | Admin alters policy while audit lacks actor | Protected audit, immutable/integrity controls, correlation |
| **I — Information disclosure** | Can data leak into the wrong domain? | Export worker returns another tenant's CSV | Object authz, scoping, redaction, encryption |
| **D — Denial of service** | Can one source exhaust resources? | Tenant sends oversized payloads to parser | Quotas, rate limits, timeouts, backpressure |
| **E — Elevation of privilege** | Can a lower-privileged actor abuse receiver privileges? | Confused deputy uses broad DB service account | Least privilege, delegated authorization, SoD |

### 5.1. STRIDE Example for Browser → Invoice API

- **Spoofing:** Token has forged signature or issuer; server must validate all token properties and bindings.
- **Tampering:** Client alters `tenantId` or `invoiceId`; API must resolve owner from DB and verify.
- **Repudiation:** User disputes exporting data; requires actor, action, time, decision, resource scope, and evidence.
- **Information disclosure:** API returns metadata of another tenant's invoice on denial; requires output/error review.
- **DoS:** Oversized payloads or high request rates; requires request limits and tenant-aware quotas.
- **Elevation:** Regular user invokes support/admin endpoints; requires role separation and privileged control plane.

### 5.2. STRIDE Example for Queue → Worker

- **Spoofing:** Unauthorized producer publishes job to queue; requires producer/workload identity and publish permissions.
- **Tampering:** Job body modifies resource IDs or adds out-of-scope fields; worker must not trust payload merely because queue is "internal."
- **Repudiation:** Cannot trace submitter to worker action; requires job ID, original principal, policy version, and protected auditing.
- **Information disclosure:** Worker holds broad DB privileges and exports without tenant checks; requires business authorization at the worker.
- **DoS:** Poison messages/endless retries stall the queue; requires bounded retries, DLQs, and rate controls.
- **Elevation:** Job instructs worker to perform privileged tasks on a user's behalf; requires delegation checks and restrictions.

### 5.3. Abuse-Case Analysis Beyond STRIDE

Supplement STRIDE with domain-specific abuse cases:

1. **IDOR/BOLA:** Swapping object IDs yet still receiving data.
2. **Cross-tenant confusion:** Client supplies tenant ID; backend trusts it without verification.
3. **Confused deputy:** Privileged service executes an operation lacking business authorization.
4. **SSRF:** Client provides a URL causing the service to call metadata/internal APIs.
5. **Mass assignment:** Payload includes extra fields altering owner, role, or approval status.
6. **Replay:** Events/payment callbacks replayed to trigger multiple state transitions.
7. **Stale authorization:** Role/tenant membership revoked while queued jobs/caches still permit.
8. **Token substitution:** Token valid for Service A used against Service B with wrong audience.
9. **Parser differential:** Gateway and backend interpret the same request differently.
10. **Policy/config compromise:** Admin/pipeline alters rules or secrets across environments.

Each abuse case must describe **precondition, attacker capability, crossing, expected forbidden behavior, likelihood/impact, and verification**, rather than merely listing vulnerability names.

## 6. Commonly Overlooked Trust Boundaries

### 6.1. Browser/Mobile ↔ Edge/API

This is the clearest boundary, yet reviews often stop too early.

Checklist:

- Are tokens/sessions fully verified: issuer, audience, expiry, signature, and revocation/freshness per policy?
- Does the API enforce **action- and object-level authorization**, not merely "logged in"?
- Can clients alter tenant, role, account, price, status, or risk fields?
- Are request sizes, file uploads, encodings, parsers, and rate limits controlled?
- Are cookies, CSRF protections, CORS, and browser security policies contextually sound?
- Can error responses, caches, and signed download URLs leak data?
- Do any endpoints bypass the gateway, such as debug ports or exposed internal hostnames?

### 6.2. API Gateway ↔ Internal Service

Common mistake: "The gateway already authenticated the request, so the backend needs no further checks."

Review:

- Does the backend **verify the calling source** and ensure identity/claims were protected in transit?
- If the gateway passes headers like `X-User-ID` or `X-Tenant`, can a client inject those headers and have them preserved?
- Is there assurance that only trusted gateways/services can set these headers?
- Does policy scope cover **direct internal APIs**, workers, admin paths, or gRPC?
- Are gateway/policy changes synchronized with service authorization?
- Are least-privilege mTLS/workload identities and resource-level authorization enforced?

**mTLS authenticates channels or workloads**, but does not replace user/delegation verification and object ownership. An internal service account can authenticate properly and still lack permission to export another tenant's data.

### 6.3. Service ↔ Database and Tenant Boundaries

Databases typically trust the service principal, yet that service principal often holds broad privileges. Here the review must verify **data access scope**:

- Do queries enforce tenant/owner constraints using authoritative data?
- Are row-level security or data-layer guards used where appropriate?
- Can the service skip checks via alternate code paths or direct DB access?
- What privileges do migrations and privileged admin scripts hold?
- Do batch queries or export APIs bound fields and volume?
- Do caches bind tenant/identity keys properly?
- Do DB credentials follow least privilege and separate prod/dev?

**Putting tenant ID in a WHERE clause** helps, but is insufficient if the ID comes from untrusted input or query builders have paths omitting the tenant filter. **Negative tests and authoritative sources of truth** are required.

### 6.4. API ↔ Queue ↔ Worker

This boundary is critical because messages **do not preserve session context** automatically:

- Producer identity, publish ACLs, and topic/queue scope?
- Do jobs carry correlation ID, submitter, tenant, action, resource scope, and authorization context?
- Do fields have integrity/authenticity and schema validation?
- Does the worker **recheck** upon job start as required by the use case?
- Do messages have retry/idempotency/replay protection when mutating business state?
- Does DLQ/retry storage hold PII/secrets longer than policy permits?
- Can consumers call KMS/DB with broad rights? Are service accounts separated by job class?
- When user permissions are revoked or object ownership changes, how are pending jobs handled?

Restricting queue publisher permissions does not replace **object authorization** when the worker executes.

### 6.5. Service ↔ Third-Party Webhook/API

Never trust data merely because it originates from a registered domain/vendor:

- Are endpoints and TLS peers verified without disabling certificate validation?
- Do webhooks verify **signatures/MACs** or provider-supported authentication strictly per specification?
- Is **replay protection** implemented using timestamps/nonces or event IDs per contract?
- Are idempotency and business state verified before committing?
- Is returned data schema/type-validated and treated as untrusted input?
- Who has permission to alter callback URLs, API keys, and vendor configurations?
- Are privacy/data-sharing scope, regions, retention, and incident notifications clear?
- When providers time out, are **unknown states** distinguished from confirmed failures to prevent double-charging?

**Never invent custom webhook signature schemes.** Use the provider's published mechanism, verify raw input bytes/canonicalization per spec, protect secrets and key rotation, and test invalid signatures, stale events, and duplicate events.

### 6.6. Workload ↔ KMS/Secrets Manager

Examine key-related trust boundaries:

- Which identities can encrypt/decrypt/sign/unwrap?
- Are application workloads separated from KMS administrators?
- Are key scopes partitioned by tenant/environment/dataset where appropriate?
- Can a "non-exportable key" still be abused as a **decrypt/sign oracle**?
- When KMS is unreachable, is there fallback to plaintext or a default key?
- Can secrets enter logs, images, CI variables, tickets, or crash dumps?
- Do backups/rotation/revocation have dependency mappings and restore tests?

Crypto boundaries require both **key custody** and **operation authorization**, not merely confirming "KMS is used."

### 6.7. Developer/CI/CD ↔ Production Control Plane

Administrative boundaries often carry a **larger blast radius than APIs**:

- Who can merge, build, sign artifacts, and deploy to production?
- Are pipeline permissions restricted when running from untrusted pull requests?
- Are secrets/runners/caches/artifacts shared between trusted and untrusted jobs?
- Do release artifacts carry provenance/digests and approvals?
- Is there separation of duties for changing policies, admin roles, and audit storage?
- Are IaC changes reviewed/tested and reconciled against effective configurations?
- Do emergency deploys/rollbacks carry identity, expiry, and evidence?

**A private repository does not protect production** if an automation token able to modify all infrastructure can be extracted through an untrusted build step.

### 6.8. Admin/Support ↔ User Data

Support may need data access for legitimate cases, yet holding a "support" role must not mean **unrestricted reading of all customers**:

- Are ticket/case references and purposes verified?
- Are privileges granted **JIT/time-bound**, scoped by tenant/action/fields?
- Are step-up authentication and independent approval required?
- Are masking/redaction applied appropriately?
- Is all privileged access audited and reviewed post-access?
- Do break-glass accounts have expirations, monitoring, and revocation procedures?

### 6.9. Logging/Analytics/Backups ↔ Other Data Domains

A restricted dataset may be protected at the API yet leak through:

- Access logs recording request bodies or bearer tokens.
- Analytics events collecting identifiers and unnecessary sensitive fields.
- Crash dumps or debug traces.
- CDC/replication to less-controlled data stores.
- Backup/recovery accounts with overly broad read privileges.
- Export files remaining accessible after user privileges are revoked.

Reviews must follow **data to all copies**, not stop at the source database. Evidence/log stores themselves constitute separate trust boundaries.

## 7. Inspecting Policy and Decision Boundaries

### 7.1. PDP and PEP

In Zero Trust/authorization architectures:

- **Policy Decision Point (PDP)** decides whether a request is permitted given policies/signals.
- **Policy Enforcement Point (PEP)** enforces the decision on the actual access path.
- **Identity providers, policy sources, and device/risk signals** serve as decision inputs.

Reviews must verify:

1. Does the decision request supply accurate **subject/action/resource**?
2. Which attributes originate from the client, and are they re-verified?
3. Are policy version and precedence clearly defined?
4. Which PEPs enforce decisions across APIs, workers, data access, and downloads?
5. Are there **bypass** paths avoiding the PEP?
6. Are obligations (redaction, auditing, field restrictions) applied?
7. If the PDP is unavailable/indeterminate, are requests handled safely?
8. When privileges are revoked, how are caches/jobs/issued tokens handled?

### 7.2. TOCTOU: Checking in One Domain, Using in Another

**Time-of-check to time-of-use (TOCTOU)** occurs when privileges/state are evaluated at time A, yet the action executes at time B after data or privileges may have changed.

Example:

1. 09:00: User has export permission; API creates job.
2. 09:10: Export permission is revoked.
3. 10:00: Worker picks up job, reads all data from DB, and creates file.

If security requirements demand permissions remain valid at execution time while the worker relies only on the 09:00 decision, the **API → queue → worker** boundary is uncontrolled.

Mitigations may include:

- Binding jobs to identity, tenant, action, resource IDs, and policy context.
- Rechecking upon job start and before delivery per policy.
- Bounded decision lifetimes and revocation propagation.
- Checking resource ownership inside transactions or via version checks.
- Canceling/quarantining outputs if permissions change per rule.
- Logging both decision outcomes and actual data access.

Do not claim every job must halt instantly on user logout; that depends on business rules and applicable obligations. Reviews must **lock down clear policies** and test against them.

### 7.3. Distinguishing Identity, Delegation, and Purpose

When Service A calls Service B on behalf of User U, three things require verification:

- Is **Service A** permitted to invoke Service B's API?
- Is **User U** permitted to perform the action on the specific resource?
- Is **Service A** **delegated to act on behalf of User U** for this action/scope?

Checking only mTLS between A and B misses the latter two questions. Checking only User U's token without authenticating A creates a service-caller spoofing path. A sound design states **on whose behalf, which scope, which expiry, which audience**, and which PEP enforces it.

## 8. Step-by-Step Security Design Review Process

### 8.1. Step 1 — Lock Scope, Objectives, and Version

Record:

- System/service, business flows, and environments.
- Diagram version, architecture decision record (ADR), release, or proposed change.
- Assets/data classifications and CIA/privacy/accountability objectives.
- System owner, security reviewer, data owner, control owner, risk owner.
- Dependencies/vendors, known gaps, and out-of-scope exclusions.

A review can only evaluate **a specific design**, not all future versions.

### 8.2. Step 2 — Walkthrough DFD and Deployment

Step through use cases sequentially:

1. **Happy path:** which nodes do data/requests traverse?
2. **Sensitive path:** admin actions, exports, approvals, payments, key operations?
3. **Asynchronous path:** queues, webhooks, batches, retries, and callbacks?
4. **Failure path:** timeouts, failovers, stale policies, KMS outages?
5. **Operational path:** CI/CD, admin, support, logs, backup/recovery?

For every arrow, record **source/destination, transport/protocol, payload/schema, caller identity, resource/action scope**. Never ignore "internal-only" flows.

### 8.3. Step 3 — Mark Trust Assumptions and Boundary IDs

Group within the DFD by:

- Who controls code, configurations, secrets, and policies?
- Who can create/modify data?
- Are there different authoritative sources and permission models?
- Is there separation between admin/control planes and the data plane?
- Are there different tenants, accounts, regions, vendors, or environments?

Assign stable IDs like `TB-01`, `TB-02`, and map flows. Do not treat every network hop as an identical boundary; **boundaries are defined by trust assumptions**, not router counts.

### 8.4. Step 4 — Threat Enumeration

At each crossing:

1. List assets, attacker capabilities, and security objectives.
2. Apply STRIDE and relevant abuse cases.
3. Identify what an attacker can **spoof, tamper with, read, delay, replay, or escalate**.
4. Identify assumptions requiring verification.
5. Assign risk scenario IDs and likelihood/impact using the organization's methodology.

Do not assign arbitrary numeric **risk scores** without an approved scale/baseline. Focus on **well-founded threat paths**.

### 8.5. Step 5 — Check Control Placement

For each threat scenario:

- Which control actually prevents/detects/corrects it?
- Is it positioned **before, directly at, or after the boundary**? Early enough to block side effects?
- Can the control be bypassed?
- Who can disable/bypass, alter policies, or grant exceptions?
- If dependencies fail, does the control continue or fail safely?
- Does the control protect the **actual resource** or merely check the endpoint?

Example: "Gateway AuthN" does not resolve cross-tenant reads at the worker. Control placement must be checked at **service/worker/data access**.

### 8.6. Step 6 — Translate Risks into Requirements and Acceptance Criteria

Example:

> **TB-AUTHZ-01:** Every request to read or export an invoice must verify the subject's permission for the specific action and invoice, based on an authoritative tenant owner; cross-tenant requests must be blocked before returning data or creating export files.

Acceptance criteria must include **positive, negative, bypass, and failure cases**:

- Tenant A user can read Invoice A per permissions.
- Tenant B user cannot read/export Invoice A by swapping IDs.
- Direct worker invocation cannot bypass controls.
- Ownership source timeout does not create an unverified permit.
- No out-of-scope files/data outputs are produced, and auditing records the decision.

### 8.7. Step 7 — Finalize Evidence Plan and Review Findings

Each requirement/control needs:

- Test methods: static/config inspection, integration, end-to-end, negative, fault-injection, operational sampling.
- Owner, deadline/trigger, and environment.
- Expected/actual artifacts: effective policies, logs, test results, contextual screenshots, resource states.
- Findings when controls/evidence are missing.
- Risk treatment: remediation, accepted risk, or justified out-of-scope with proper authority.

Never close a finding solely by editing a diagram. **Implementation evidence and retests** are required when claiming operating effectiveness.

### 8.8. Step 8 — Bounded Review Sign-Off and Change Tracking

Review outcomes may include:

- **APPROVED WITH EVIDENCE GAPS:** Design accepted subject to verification conditions; not yet concluding controls operate properly.
- **CHANGES REQUIRED:** Unacceptable design items needing fixes before the next gate.
- **RISK ACCEPTANCE REQUIRED:** Gap/risk requiring a decision from an authorized authority.
- **BLOCKED/UNKNOWN:** Missing DFD, ownership, or evidence to reach a conclusion.
- **APPROVED IN SCOPE:** Sufficient basis for the defined scope and review type.

These statuses are **illustrative examples**; organizations must standardize gating policies. Specifically, **approved design** does not mean **verified runtime security**.

### 8.9. General Process

~~~mermaid
flowchart TD
  A["Scope + assets + risk objectives"] --> B["DFD / control-plane walkthrough"]
  B --> C["Mark boundaries + crossing register"]
  C --> D["STRIDE + abuse cases per crossing"]
  D --> E["Control placement + trusted input checks"]
  E --> F["Security requirements + tests"]
  F --> G["Review findings and risk decisions"]
  G --> H{"Design evidence sufficient?"}
  H -- "No" --> I["Revise design / clarify assumptions"]
  I --> B
  H -- "Yes, in scope" --> J["Design sign-off with limits"]
  J --> K["Implementation + test + runtime evidence"]
  K --> L["Assurance review / retest"]
  L --> M["Change trigger / new flows"]
  M --> B
~~~

## 9. Trust-Boundary Register: Structured Documentation

### 9.1. Why Is a Register Needed?

A diagram with colored lines is not enough for auditing. A **boundary register** links:

**boundary ID → crossing → assumptions → risk scenarios → controls → acceptance tests → evidence → gaps → review decision**.

It also supports **impact analysis** when adding API routes, changing vendors, or migrating a service to another cloud account.

### 9.2. YAML Example

The template below is an **educational format**, not an official schema of any threat modeling tool:

~~~yaml
trustBoundaryReview:
  reviewId: SDR-INVOICE-TB-004
  reviewVersion: "1.0"
  status: design-review-in-progress
  system: InvoiceHub
  architectureReference: INVOICE-DFD-V3
  environmentScope:
    - staging
    - production
  scopeOwnerRole: Invoice Platform Owner
  securityReviewerRole: Security Architect
  riskOwnerRole: Invoice Business Risk Owner

  boundaries:
    - id: TB-04
      name: export-job-handoff
      source: invoice-api
      destination: invoice-export-worker
      transport: authenticated-message-queue
      trustAssumption: >-
        Queue payload is not by itself proof of business authorization.
      payload:
        - jobId
        - submittingPrincipalReference
        - tenantId
        - invoiceIds
        - requestedAction
      dataClass: restricted-metadata
      securityObjectives:
        - tenant-confidentiality
        - authorization-correctness
        - auditability
      identifiedThreats:
        - THREAT-JOB-TENANT-SPOOF
        - THREAT-JOB-REPLAY
        - THREAT-STALE-EXPORT-RIGHTS
      requiredControls:
        - authenticated-queue-producer
        - server-resolved-tenant-and-object-ownership
        - worker-authz-recheck-before-export
        - idempotency-and-replay-control
        - decision-to-output-audit-correlation
      failureBehavior: deny-or-quarantine-unauthorized-job
      requirementIds:
        - TB-AUTHZ-01
        - TB-EVENT-02
        - TB-AUDIT-03
      plannedTests:
        - TEST-CROSS-TENANT-JOB-REJECT
        - TEST-DIRECT-WORKER-BYPASS
        - TEST-REVOKED-ROLE-QUEUED-JOB
        - TEST-REPLAY-JOB-IDEMPOTENCY
      evidenceReferences:
        - EV-WORKER-EFFECTIVE-POLICY
        - EV-WORKER-TEST-RUN
      reviewResult: NEEDS_REMEDIATION
      openFindings:
        - FIND-WORKER-TRUSTS-CLIENT-TENANT

  knownLimitations:
    - Legacy support-export path not included in DFD yet
  approval:
    decision: PENDING
    decisionReference: null
    approvedByRole: null
~~~

### 9.3. Important Register Fields

- **source/destination:** specific enough to identify the boundary, not just generic "frontend–backend."
- **trustAssumption:** states what must not be trusted blindly and who owns verifying it.
- **payload/dataClass:** identifies which assets and data cross.
- **securityObjectives and identifiedThreats:** explain why controls are required.
- **requiredControls:** needed design outcomes with matching owners.
- **plannedTests:** test intent—**does not prove tests executed**.
- **evidenceReferences:** pointers to actual evidence where available, never confused with evidence itself.
- **reviewResult/openFindings:** expose gaps transparently.
- **knownLimitations:** never conceal paths absent from diagrams.

### 9.4. Anti-Pattern in Registers

Never write:

> "TB-04: API → Worker, TLS = enabled, Security = PASS."

Because **TLS at API → queue** answers nothing about producer identity, tenant ownership, revoked rights, payload tampering, replay, worker privileges, or data exports. PASS must correspond to **requirements + evidence + scope**.

## 10. Turning Review Findings into Testable Requirements

### 10.1. Example Control Matrix

| Boundary | Proposed Requirement | Control Implementation | Test / Evidence |
|---|---|---|---|
| **TB-01 Client → API** | Tokens with wrong issuer/audience/expiry must be rejected | Token validator, session policy | Token negative tests, configs, and runtime logs |
| **TB-02 Gateway → Service** | Requests must not self-assert verified headers | Trusted ingress identity, strip/rebuild headers | Header spoofing and direct-service tests |
| **TB-03 Service → DB** | Invoice access must match subject–action–resource–tenant | Object-level AuthZ, authoritative ownership | Cross-tenant tests, DB/output state |
| **TB-04 Queue → Worker** | Jobs must not use unverified tenants or expired permits | Worker rechecks, job integrity, identity binding | Tampered/replayed/revoked job tests |
| **TB-05 Export → Download** | Files delivered only to authorized recipients | Scoped download authorization, expiry | Wrong-recipient, stale-link tests |
| **TB-06 Vendor ↔ Webhook** | Forged/bad-signature/replayed callbacks must never commit | Vendor signature validation, idempotency | Invalid signature, replay, timeout/reconciliation |
| **TB-07 Workload → KMS** | Out-of-scope principals must not decrypt | Key policies, least privilege, auditing | KMS negative tests, key operation logs |
| **TB-08 Control plane → Prod** | Deployment/policy changes only via trusted approved workflows | Artifact provenance, change approvals, SoD | Wrong digest, unauthorized change tests |
| **TB-09 Workload → Audit** | Security events never silently dropped and exclude secrets | Protected auditing, buffering/alerts | Missing log/telemetry fault tests |

Each row must include **requirement ID, owner, environment, threshold/baseline reference, and verified status** in real practice. Sample tables do not prove systems pass.

### 10.2. Boundary Requirement Structure

Sentence template:

> At crossing **[TB-ID, source → destination]**, when **[subject]** sends **[action/payload]** to use **[resource]**, the receiving component **must [verify/restrict the action]** against **[approved policy and source-of-truth]** before **[sensitive action]**; if mandatory attributes are missing/invalid or a dependency fails, **[safe behavior]**, and outcomes must be recorded with **[evidence]**.

Example for `TB-04`:

> **TB-REQ-04:** Export Worker must derive job execution authority from a verified job context and resource ownership from an authoritative source; before reading invoices, the worker must check tenant/object/action against active policy. Payloads containing another tenant's invoices or privileges revoked per rule must be rejected, produce no output, and emit an audit event linked to the job ID.

### 10.3. Acceptance Criteria Go Beyond HTTP Status

A test may see the API return `403`, yet the worker already created a file in object storage beforehand. In that case, **security objectives are not met**.

Verify:

- **Before:** No unauthorized data was read/written prior to the denial decision.
- **During:** No side effects occurred across queues, DB, KMS, or vendor paths.
- **After:** No files, messages, caches, or links carry out-of-scope data.
- **Audit:** Outcome, principal/resource refs, and version/correlation suffice for investigation.
- **Privacy:** Evidence does not accidentally hold real PII or secrets.

## 11. Writing Gherkin for Trust-Boundary Tests

Gherkin helps reviewers, developers, and QA align on **expected behavior**; real tests must be executed with synthetic fixtures and actual evidence stored. The scenarios below are illustrative.

~~~gherkin
Feature: Trust boundary enforcement for InvoiceHub

  Background:
    Given tenant A and tenant B have separate invoice records
    And resource ownership is resolved from the authoritative database
    And the approved access policy is deployed to the test environment

  Scenario: A forged tenant header cannot cross the client-to-API boundary
    Given user U belongs only to tenant B
    And invoice IA belongs to tenant A
    When U requests invoice IA with a forged tenant A header
    Then the API must not treat the header as authoritative ownership
    And no invoice IA content may be returned
    And the denied request must be auditable

  Scenario: An authenticated service cannot become a confused deputy
    Given exporter W has a valid workload identity and broad database access
    And requester U lacks authority for tenant A
    When U asks W to export tenant A invoices using a crafted job payload
    Then W must reject the unauthorized business operation
    And no tenant A export file may be created

  Scenario: A queued job must not rely on stale user privileges
    Given U submitted an export while authorized
    And the job is waiting in the queue
    And U's export privilege has been revoked
    When the worker begins processing the job
    Then the required authorization recheck must not grant stale permission
    And the job must follow the approved deny-or-hold behavior

  Scenario: Direct internal service access cannot bypass the gateway
    Given a caller has no approved workload identity or delegated authority
    When the caller invokes the invoice worker through an internal endpoint
    Then the call must be refused
    And no protected record may be read or exported

  Scenario: Malformed or tampered job metadata cannot change ownership
    Given an export job was authorized for invoice IA in tenant A
    When the queue message is modified to include invoice IB from tenant B
    Then the worker must reject the changed resource scope
    And the event and actual outcome must be traceable

  Scenario: Missing resource ownership cannot become an unchecked permit
    Given the worker requires ownership metadata from an authoritative source
    And that source is unavailable
    When a restricted export is requested
    Then the worker must not export data under an unverified permit
    And the degraded condition must be detected

  Scenario: A webhook with an invalid signature cannot mutate payment state
    Given the payment provider uses an authenticated callback protocol
    And the provider signature is invalid
    When a callback claims a payment is successful
    Then payment state must not change based on the unverified callback
    And the invalid attempt must be recorded safely

  Scenario: Replaying a valid webhook does not duplicate a transaction
    Given a valid provider event was previously processed
    When the same event is delivered again
    Then the system must recognize the duplicate according to policy
    And no second business effect may occur

  Scenario: A valid token for another audience cannot authorize this API
    Given an access token is validly signed for service X
    When the token is presented to the invoice API for service Y
    Then the invoice API must reject the unauthorized audience
    And no protected action may be performed

  Scenario: Audit pipeline failure does not silently remove accountability
    Given sensitive export operations require protected audit evidence
    And the audit pipeline becomes unavailable
    When an export is attempted
    Then the system must follow its approved safe audit-failure policy
    And the degraded state must be visible to the designated control owner

  Scenario: A presigned download link does not ignore recipient controls
    Given an export file belongs to tenant A
    And the approved link policy binds the file to a permitted recipient
    When a user from tenant B attempts to obtain the file
    Then the download path must not disclose the file to tenant B
    And the attempted access must be traceable

  Scenario: An unapproved deployment cannot alter production policy
    Given only approved release artifacts may change production policy
    When an unapproved artifact or principal attempts a policy update
    Then the change must be blocked before becoming effective
    And the event must appear in protected administrative audit evidence
~~~

### 11.1. Positive Tests Are Still Required

Negative tests do not replace testing **authorized users/workloads**:

- Valid user, tenant, action, resource → request processed within scope.
- Valid webhook → processes event with exactly one business effect.
- Approved admin → policy change executes with audit trail.
- During audit/KMS/vendor incidents → valid recovery paths operate per policy.

With only DENY tests, a system could appear "secure" simply by **rejecting every request**. Security design review must balance **security properties and business functionality**.

### 11.2. Independent Test Oracles

Never take the decision of the service under test as ground truth:

- Tenant ownership in fixtures is verified independently of headers.
- Business permission matrix is established beforehand, not inferred from PDP output.
- Actual DB/file state is inspected rather than trusting `success=false`.
- Webhook payloads/signatures are generated under controlled test scenarios.
- Evidence records test run, release, effective config, environment, and expected/actual results.

### 11.3. Different Testing Domains

| Test Type | What Must Be Proven |
|---|---|
| **Design review** | Boundaries and assumptions identified; control placement sound |
| **Unit/property test** | Validation/policy logic handles inputs and edge cases properly |
| **Integration test** | API–queue–worker–DB and vendor callbacks preserve scope |
| **E2E negative** | Attacker cannot bypass controls or create side effects |
| **Fault injection** | IdP/KMS/PIP/audit outages do not permit unsafe fallbacks |
| **Configuration review** | IAM/network/key policies and mTLS match effective config |
| **Runtime sampling** | Live requests in period carry audit/decision/enforcement evidence |
| **Recovery drill** | Failover/restore does not alter tenant, key, or audit boundaries |

Never run destructive tests, manipulate real production data, or simulate attacks outside authorized scope. Test environments may differ from production; document differences when drawing conclusions.

## 12. Evaluating Design and Implementation Evidence

### 12.1. Three Distinct Conclusion Levels

| Assurance Layer | What Can Be Claimed | Required Evidence |
|---|---|---|
| **Design effectiveness** | Design considers crossings and threats; controls are logically well-placed | DFD, boundary register, threat model, architecture decisions, requirements |
| **Implementation effectiveness** | Controls are implemented per design within scope/release | Effective config, code review, IAM/policies, deployment/version, integration results |
| **Operating effectiveness** | Controls actually operate over the assessed period/environment | Runtime logs, negative tests, admin access reviews, incident/drift records, sampling |

A design review can **pass on design** while lacking **operating effectiveness** evidence because the system has not yet deployed. Do not confuse missing production evidence with a design flaw, yet never claim production is secure before testing.

### 12.2. Boundary Evidence Package

A package may contain:

1. **DFD, deployment diagram, scope, version, and assumptions**.
2. **Boundary register** with crossings, data classes, identities, protocols, policies, and owners.
3. Risk scenarios/abuse cases and assessment results.
4. Security requirements, acceptance criteria, and design decisions.
5. Effective controls: AuthN/AuthZ, IAM, tenant data policies, TLS/KMS, secrets, queue ACLs, and audits.
6. Tests: positive, negative, direct-bypass, replay, fail-safe, and outcome verification.
7. Test run metadata: release, environment, fixtures, test versions, expected/actual.
8. **Decision + enforcement traces** linking request/job/object/output.
9. Review findings, exception/risk decisions, and remediation/retests.
10. Known limitations, unverified paths, planned follow-ups.

**Never place raw tokens, private keys, API secrets, recovery shares, or unnecessary PII in an evidence package.** Store identifiers/references and evidence with protected access and integrity.

### 12.3. Sample Review Decision Record

```yaml
securityDesignReview:
  id: SDR-INVOICE-2026-04
  system: InvoiceHub
  architectureVersion: DFD-INVOICE-V3
  scope:
    - client-to-api
    - api-to-worker
    - worker-to-database
    - export-to-download
  assessedStage: design
  reviewResult: CHANGES_REQUIRED

  summary:
    identifiedBoundaries: 8
    reviewedBoundaries: 8
    approvedDesigns: 5
    designGaps: 2
    pendingEvidence: 1

  findings:
    - id: FIND-001
      boundary: TB-04
      issue: worker-trusts-client-supplied-tenant-id
      requirement: TB-AUTHZ-01
      remediationOwnerRole: Export Worker Owner
      verificationRequired:
        - cross-tenant-worker-negative-test
        - verified-resource-ownership-review
      status: OPEN
    - id: FIND-002
      boundary: TB-05
      issue: download-link-not-bound-to-recipient
      remediationOwnerRole: Export Delivery Owner
      status: OPEN

  assumptions:
    - Identity-provider-token-validation-follows-approved-baseline
  limitations:
    - production-runtime-assessment-not-yet-performed
    - vendor-archive-path-outside-current-scope

  signoff:
    decisionOwnerRole: Security Design Authority
    approvedRiskExceptionReference: null
    designApprovedForBuild: false
```

This is an **illustrative template**, not a real review outcome. Numbers in the register are meaningful only when the boundary population is verified and each status is substantiated.

### 12.4. When Evidence Is Missing

If a party states "The gateway authenticates every request," reviewers can ask for:

- Inventory of routes, internal endpoints, and worker entry points.
- Actual token validation config (issuer/audience/expiry/algorithm restrictions).
- Negative tests for forged headers/direct internal invocations.
- Runtime logs correlating principal/request with protected actions.
- Policy/version/change history.

If unavailable, record **UNKNOWN / NEEDS_EVIDENCE**, never guessing PASS or FAIL. If bypass evidence exists, record **FAIL / finding**, distinguishing it clearly from untested paths.

### 12.5. Claim–Argument–Evidence–Limitations

Example:

> **Claim:** In the InvoiceHub design version DFD-INVOICE-V3, the client→API, API→worker, and worker→data boundaries have been identified along with planned controls to verify identity, tenant authorization, and prevent job replay.
>
> **Argument:** The boundary register defines trust sources and changing assumptions; the threat model covers spoofing, tampering, confused deputy, and stale authorization; requirements enforce controls at API/worker rather than the gateway alone.
>
> **Evidence:** Approved DFD, trust-boundary register, threat model, control placement review, and requirement IDs.
>
> **Limitations:** This is a **design** conclusion. There is not yet runtime evidence that the worker enforces authorization properly, that all entry points are protected, or that the vendor archive follows the same policy; implementation and operating tests are required.

Only when sufficiently scoped execution results exist should the claim expand to implementation/operating effectiveness. **Evidence determines claim strength**, not reviewer confidence.

## 13. Risk Prioritization and Review Decisions

### 13.1. Prioritizing Boundaries for Deep Inspection

Crossings typically warranting high priority:

- Turning **untrusted data into privileged instructions**.
- Escalating scope from **user privileges to service/admin privileges**.
- Moving **restricted** data to third parties, analytics, or download channels.
- Passing messages across **async queues** with delay/retry/replay.
- Modifying **IAM, KMS key policies, routing, or security controls** in the control plane.
- Crossing between tenants, accounts, environments, or regions.
- Interfacing with **vendors** outside direct administrative control.
- Financial actions, ownership changes, secret access, or large-scale personal data.

Never assign fixed severity solely because a crossing touches the "internet." Severity depends on assets, attacker capabilities, controls, exploitability, and business impact under an approved risk assessment methodology.

### 13.2. Distinguishing Finding, Risk, and Exception

- **Finding:** Specific gap against a requirement or evidence expectation.
- **Risk:** Scenario capable of causing harm, with likelihood/impact and control assessment.
- **Exception:** Authorized decision on a scoped/time-bounded deviation with compensating controls.
- **Assumption:** Premise used in reasoning that is not necessarily proven yet.

Never mark "accepted" merely because a developer agreed to fix it later. **Risk owner/approval authority** must be defined by actual governance.

### 13.3. Sample Issue/Finding

> **Finding:** `FIND-TB-04-001` — Export Worker trusts tenant ID from queue payload and uses a service account reading invoices system-wide.
>
> **Boundary/Threat:** `TB-04` and `TB-03`; tampering, confused deputy, cross-tenant disclosure.
>
> **Expected control:** Worker resolves authoritative ownership, checks user/delegation scope, and denies before reading/writing data.
>
> **Observed gap:** Design does not specify owner source; review found payload can be altered and worker uses the ID directly.
>
> **Impact:** A Tenant B user could induce a privileged service to read/export Tenant A if the invocation path is abused.
>
> **Owner/Action:** Export owner updates design, policy, and worker authorization; security QA adds bypass/negative tests.
>
> **Closure evidence:** Approved design diff, worker effective config/code, negative test runs, actual output verification, and independent retest.

### 13.4. Review Decision Matrix

| Condition | Review Result | Action |
|---|---|---|
| Clear boundaries/controls, sufficient design evidence | Design acceptable **within scope** | Record assumptions and implement tests |
| Critical bypass in design | Changes required | Fix control placement before gate |
| Missing data flows or ownership | Unknown/blocked | Gather diagrams/source-of-truth |
| Control exists but has not run | Implement/test pending | Retain verification gap |
| Test FAILS on sensitive data path | Finding/failed control | Triage, remediate, and retest |
| Approved exception exists | Exception tracked | Track expiration/risk; do not count as PASS |

## 14. Measuring Coverage and Quality of Trust-Boundary Reviews

### 14.1. Do Not Substitute Diagrammed Boundary Counts for Safety

Suppose an architecture has 25 **inventoried** boundary crossings:

- 16 crossings have full design reviews, requirements, control mappings, and test plans.
- 5 crossings are reviewed but lack ownership or evidence.
- 4 crossings have not yet been evaluated.

If review coverage is defined as fully reviewed crossings divided by inventoried crossings:

~~~text
Known boundary population = 25
Design review coverage = 16 / 25 = 64%
Reviewed with evidence/ownership gaps = 5
Not yet reviewed = 4
~~~

**64% is not the percentage of the system that is "secure."** It only states that 16/25 known boundaries have completed reviews under stated conditions. If the 25 boundaries omit direct DB access and legacy support exports, the denominator is incomplete. And if those 16 crossings were reviewed only on paper, **there is no basis to claim 64% of controls operate effectively**.

### 14.2. Useful Metrics

| Metric | What It Measures | Misinterpretation Risk |
|---|---|---|
| **Boundary population completeness** | Discovered crossings/flows vs. independent inventory sources | No guarantee every path was diagrammed |
| **Design review coverage** | Crossings with review records/control/risk mappings | Not a runtime security PASS |
| **Threat scenario coverage** | Crossings with relevant abuse cases | Many threat entries do not prove sound analysis |
| **Control owner coverage** | Controls with owners and requirements | Naming an owner does not prove control operates |
| **Testable requirement coverage** | Threat scenarios with acceptance tests | Existing tests might not run |
| **Verified boundary coverage** | Crossings with implementation + negative/failure evidence in scope | Environment- and release-dependent |
| **Bypass test coverage** | Entry points and internal paths probed directly | Gateway test does not cover backend |
| **Unknown high-risk paths** | Sensitive boundaries lacking data/evidence | Must not be counted as "compliant" |
| **Evidence freshness** | Tests/configs still match current release, policy, and data flows | Stale PASS results lose validity |
| **Open findings by risk** | Remaining gaps and remediation deadlines | Closed tickets do not prove remediation |
| **Change-triggered review rate** | Do architecture changes trigger reviews/retests? | Perfunctory reviews may miss defects |

### 14.3. Defining the Denominator Clearly

A coverage report should document:

1. Population sources: DFDs, API gateway/service registries, code/routes, queue inventories, cloud resources, data flows, vendor registers.
2. Inventory cutoff date and environment/release.
3. Counting rule for **one crossing** (e.g., one source→destination with one trust contract and action scope).
4. Exclusions, N/A items, and paths lacking information.
5. Separate percentages for **design reviewed**, **implemented**, **tested**, and **verified**.
6. Material risk-weighted gaps, not just counts.

Do not split one boundary into multiple identical rows just to inflate reviewed PASS counts, or lump multiple independent crossings into one row "API → backend" to hide unexamined paths.

## 15. Connecting Reviews to Secure SDLC and Continuous Assurance

### 15.1. When Is Review Needed?

Trust-boundary review is most valuable **before architectural decisions lock in**, yet must be repeated when the system changes:

- Adding API endpoints, webhooks, queue topics, workers, or data exports.
- Adding cloud accounts, regions, clusters, tenants, or environments.
- Migrating workloads to managed services or new vendors.
- Changing IdPs, token formats, authorization engines, roles, or delegation.
- Changing DB schemas/ownership mappings, data classifications, or retention.
- Changing KMS/key hierarchies, encryption-at-rest, or secrets access.
- Adding admin/support integrations and break-glass paths.
- Changing CI/CD, build runners, IaC, or production policies.
- Enabling feature flags that expose new ingress or bypass existing rules.
- Incidents, pentests, audit findings, or abnormal data access.

### 15.2. Lifecycle Review Gates

| Stage | Question | Required Output |
|---|---|---|
| **Discovery/design** | Are asset/flow/boundary inventories and risk scenarios ready? | DFD, register, threat model |
| **Architecture review** | Are control placement and requirements sound? | Review decisions, ADRs, gaps |
| **Implementation** | Are security invariants coded at the right crossings? | Code/config/IAM reviews, unit/integration tests |
| **Release gate** | Do negative/bypass/failure tests pass within release scope? | Test evidence, change approval, known risks |
| **Operations** | Do boundaries hold after drift/policy/vendor changes? | Runtime monitoring, access reviews, incidents |
| **Remediation** | Are findings fixed and retested? | Closed-loop evidence and residual risk |

### 15.3. Definition of Ready for a Design Review

Before the review session:

- DFD and scope/version are accessible.
- Sensitive data/asset inventory is sufficient to understand flows.
- Business use cases and threat assumptions have owners.
- Actors, API routes, async jobs, and vendor flows are listed.
- Identity/authorization/KMS/audit ownership is assigned.
- Missing elements are logged as questions/unknowns rather than assumed.

### 15.4. Definition of Done for Design Review

A review can be considered complete **for the design scope** when:

1. Identified crossings carry IDs and trust assumptions.
2. High-risk crossings have been evaluated against plausible threat scenarios.
3. Critical controls have locations, owners, and requirements.
4. No unaddressed/undecided architectural **bypasses** remain within gate scope.
5. Acceptance criteria, test plans, and evidence expectations exist.
6. Findings/unknowns/assumptions and risk decisions have accountable owners.
7. The conclusion explicitly states **design review**, without falsely claiming production verification.

Key point: **Completing a design review** and **achieving operational assurance** are two distinct outcomes.

### 15.5. Change Impact Analysis

When modifying a component, ask:

- Which data flows and boundary IDs change?
- Are there new trust sources, new privileges, or new objects?
- Are new users/tenants/vendors receiving data?
- Which controls shift position or lose effectiveness?
- Which test cases and evidence must be re-executed?
- Which risks/exceptions expire or become more severe?

Example: switching export storage to a different provider requires re-reviewing **KMS, signed links, recipient authorization, vendor contracts, retention, auditing, region, and download delivery**, not just swapping a storage URI.

## 16. Case Study: An Export Flow Crossing Multiple Boundaries

### 16.1. Context

InvoiceHub serves 200 businesses. Users log in via an IdP, select invoices, and request a CSV export; the API sends a job to a queue, and a worker reads invoices from the DB and writes a file to object storage. The gateway performs OAuth token validation; service-to-service connections use mTLS.

In the initial architecture, the development team believed **"Gateway and mTLS already protect the system."**

A security design review uncovered these assumptions:

1. The gateway only verifies the user is logged in and holds role `invoice_exporter`.
2. The API accepts `tenantId` from the JSON request without matching it against the invoice's tenant owner.
3. The job queue carries `invoiceIds` and `tenantId` unbound to a verified authorization decision.
4. Export Worker holds a DB credential reading all tables without tenant checks.
5. The download link does not verify the recipient after creation.
6. A user's role is revoked before the job executes, yet the worker does not re-evaluate.
7. Auditing only logs "Export requested," without linking invoice IDs or output files.
8. A support tool can invoke the worker directly using a privileged identity.

### 16.2. Boundary Mapping and Attacker Path

~~~mermaid
sequenceDiagram
  participant U as User tenant B
  participant G as Gateway
  participant A as Invoice API
  participant Q as Export queue
  participant W as Export worker
  participant D as Invoice DB
  participant O as Export storage
  U->>G: Export invoice IA (owner tenant A)
  G->>A: Valid user token, exporter role
  Note over G,A: Gateway AuthN passes, object AuthZ missing
  A->>Q: job(tenant=B or forged A, invoice=IA)
  Q->>W: Async job delivery
  Note over Q,W: Unverified job authorization context
  W->>D: Read invoice IA with broad DB principal
  D-->>W: Sensitive tenant A fields
  W->>O: Write CSV export
  O-->>U: Download link may be shared
~~~

The diagram depicts **a hypothetical attack path**, not a live proof-of-exploit. Reviews identify risks from the design and require authorized testing for verification.

### 16.3. Crossing-by-Crossing Analysis

| Boundary | Flawed Assumption | Consequence | Design Fix |
|---|---|---|---|
| **TB-01 Browser → API** | Exporter role suffices to export any invoice | Role is unbound to tenant/object | Resolve resource owner, check action |
| **TB-02 API → Queue** | Jobs from API are always trustworthy | Unverified tenant/scope in payload | Bind authorized scope + schema, producer identity |
| **TB-03 Worker → DB** | Workload mTLS and credentials are enough | Confused deputy reads DB broadly | Worker enforces business AuthZ, least privilege |
| **TB-04 Worker → Storage** | Generated files are automatically safe | Output contains wrong-tenant data | Validate fields/records + ownership before write |
| **TB-05 Storage → User** | Having a link entitles download | Link leaked/read by wrong user | Scoped delivery authorization and expiry |
| **TB-06 Support → Worker** | Internal support identity is always valid | Direct gateway bypass | Separate support policy, JIT approvals, and worker PEP |
| **TB-07 API/Worker → Audit** | Logging "requested" proves correct behavior | Actual data output unknown | Decision–job–file correlation and protected logs |

### 16.4. Remediation Plan

**API design:** Enforce object-level authorization based on authoritative owners; never trust tenant headers/JSON. Separate read/export/approve.

**Job contract design:** Jobs carry job ID, submitter reference, action, resource scope, verified tenant, policy/version context, and expiry or recheck trigger. Producers are authenticated and queue ACLs restricted.

**Worker design:** Workers never treat payloads as authorization proof; verify context origin and recheck policy at execution. Resource data and policies enforce tenant scope.

**Storage/delivery design:** Write only authorized data. Download gateway or link issuance checks recipient, scope, and expiry per policy; protect files at rest.

**Support design:** Separate privileged paths, enforce approved cases/purposes, JIT/review, and independent logging.

**Recovery/audit:** When queues/jobs are delayed, roles are revoked, or audit is down, enforce safe failure and clear job states; reconcile outputs against decisions.

### 16.5. Post-Implementation Test Suite

1. Tenant B user cannot export Tenant A invoices using real/guessed IDs.
2. Forged headers, job payloads, or tenant metadata cannot alter policy outcomes.
3. Direct worker invocation by an unauthorized principal is blocked.
4. Delayed export jobs after role revocation are handled per policy.
5. Worker DB privileges cannot cross tenant scope.
6. CSV files contain only authorized fields and records.
7. Downloads by wrong recipients or expired links are blocked.
8. Duplicate jobs do not create unauthorized duplicate outputs.
9. On ownership lookup timeout, the worker does not self-permit.
10. Decision logs correlate request, principal, job, resource, file, and actual outcome.

### 16.6. Appropriate Review Conclusion

Upon initially uncovering the flawed design:

> **Claim:** Security design review has identified the primary trust boundaries of the InvoiceHub export flow and uncovered potential bypass paths around object-level authorization.
>
> **Argument:** `API → Queue → Worker → DB` and `Worker → Storage/Download` transition from user context to privileged service context, yet the design does not demonstrate binding business permissions to individual objects.
>
> **Evidence:** DFD version, boundary register, policy/API contracts, worker permission model, and design review findings.
>
> **Limitations:** Insufficient evidence regarding actual data exposure or post-fix operating effectiveness. Do not conclude all tenants were compromised; inspect production logs and run authorized tests.
>
> **Action:** Assign owners, prioritize by risk, revise design, implement negative tests, and track through retest and evidence review.

After remediation, the claim may be elevated to **implementation/operating assurance** once appropriate evidence exists, while still noting scope, version, assessment window, and untested paths.

## 17. Common Mistakes When Reviewing Trust Boundaries

| Mistake | Why Is It Flawed/Incomplete? | How to Improve |
|---|---|---|
| Drawing one "trusted zone" around the entire backend | Internal services still hold distinct scopes/identities | Inspect logical and administrative boundaries |
| Equating a private network with trusted | Compromised workloads and lateral movement can occur | Authenticate workloads and authorize every operation |
| Treating mTLS as sufficient for object authorization | mTLS does not determine user–resource privileges | Bind user/delegation and check object scope |
| Reviewing only browser → gateway | Workers, storage, admins, and vendors introduce other paths | Complete DFD and flow inventory |
| Inspecting requests while ignoring responses | Sensitive fields can return in the wrong place | Output filtering, redaction, download review |
| Trusting client-asserted tenant/roles | Attackers can alter attributes | Authoritative sources, integrity binding |
| Using a shared service account with full DB rights | Confused deputy and wide blast radius | Least privilege, job-level authorization |
| Assuming all queue messages are trustworthy | Payloads can be tampered, stale, or replayed | Producer ACLs, schemas, integrity, rechecks |
| Writing only "TLS enabled" at a crossing | Peer, cert, domain, and actions remain unverified | AuthN/AuthZ/data/audit/failure contract |
| Omitting CI/CD/control plane | One admin/build token can alter every security policy | SoD, provenance, approvals, and drift detection |
| Ignoring backups/logs/analytics | Data leaves the source into other domains | Data lineage, classification, and copy inventory |
| Failing to test fail-open on dependency outages | Timeouts can turn into permits | Define safe failure, fault injection |
| Omitting assumptions and unknowns | Scope gets misread as complete | Review records with limitations and owners |
| Applying STRIDE mechanically as a checklist | Misses domain logic or real attacker paths | Abuse cases, business invariants |
| Forcing one control everywhere | Fails to balance risk and purpose | Apply approved policies per crossing |
| Overlooking privilege escalation via support | Support access has broad reach | JIT/case binding/step-up/auditing |
| Counting boundary lines instead of risk coverage | Quantity does not prove effectiveness | Threat–control–test–evidence mapping |
| Reading diagrams without checking configs | Design and reality can diverge | Verify effective policies/routes/IAM/SDKs |
| Closing findings upon code merge | Runtime and side effects remain untested | Evidence-backed retests |
| Claiming "Zero Trust secure" from one review | Lacks scope, timeframe, and proof | Claim–argument–evidence–limitations |

## 18. Role Assignments and Preparing the Review Session

### 18.1. Essential Roles

| Role | Value in Review |
|---|---|
| **System/solution architect** | Owns architecture, DFDs, options, and design decisions |
| **Security architect/reviewer** | Leads threat analysis, boundary controls, and security requirements |
| **Application/service owner** | Explains API/worker paths, identity, error handling, and implementation feasibility |
| **Data owner** | Confirms resource classification, tenant/ownership, fields, retention |
| **Identity/access owner** | Confirms IdP/PDP/PEP, token scopes, revocation, privileged access |
| **Platform/SRE/cloud owner** | Explains networking, KMS, IAM, CI/CD, logging, resilience |
| **Third-party/vendor owner** | Explains integration responsibilities, data sharing, and vendor evidence |
| **Risk owner** | Accepts or treats risks within authority |
| **QA/security assurance** | Translates design claims into test/evidence plans and assesses limits |
| **Audit/independent reviewer** | Independently evaluates evidence sufficiency within assigned scope |

### 18.2. Sample Review Session Agenda

1. **Context:** Business purpose, material risks, release/change, and scope.
2. **Architecture walkthrough:** Use cases and data flows, not static diagrams alone.
3. **Boundary identification:** Actors, identities, data, control plane, vendors, and boundaries.
4. **Threat analysis:** STRIDE/abuse cases on high-impact crossings.
5. **Control review:** Control placement, fail-safe behavior, authorization, and data protection.
6. **Verification:** Required tests, runtime/config evidence, unknown paths.
7. **Decisions:** Required changes, risk/exception authority, owners, and retest dates.
8. **Summary:** Bounded design conclusion, updating the register and version.

**The review facilitator** does not need to turn the meeting into a line-by-line code inspection. Yet never accept statements like "the service mesh handles it" without defining **which control, where, protecting which crossing, and who will prove it works**.

### 18.3. Example ADR Decision

> **ADR: Recheck export authorization at worker execution**
>
> **Context:** Export jobs can sit in the queue for a long time; user privileges and resource ownership may change after request submission.
>
> **Decision:** The worker re-verifies subject/action/resource/tenant from authoritative sources before reading restricted invoices; job metadata does not grant authority on its own.
>
> **Alternatives:** Check at API only; export tokens with TTL; capability binding with revocation. Options evaluated against threat model/operational cost.
>
> **Consequences:** Adds dependency on policy/ownership services and latency; reduces stale-permit and confused-deputy risks in return.
>
> **Failure behavior:** When mandatory conditions cannot be verified, hold/deny the job per policy; produce no file.
>
> **Verification:** Negative cross-tenant, revoked queued job, ownership-source outage, direct worker invocation, and protected audit traces.
>
> **Revisit triggers:** Changes to queue, permission model, export ownership, or data classification.

## 19. Practical Exercises

### Exercise 1 — Identifying Boundaries from a Diagram

A system comprises Browser, API Gateway, Order API, Payment API, Redis, PostgreSQL, Kafka, KMS, CI/CD pipeline, and a shipping vendor.

**Requirements:**

- Draw a DFD and mark at least **six trust-boundary crossings**.
- For each crossing, record source/destination, data class, principal, action, and trust assumption.
- Distinguish logical boundaries from network boundaries and failure domains.
- Identify **two commonly overlooked indirect data flows**.

**Self-check criteria:** Do not lump every service inside a private subnet into one "trusted" group needing no verification. Include at least one control-plane boundary and one vendor boundary.

### Exercise 2 — STRIDE for a Payment Webhook

The Payment Provider invokes a webhook to report successful transactions. An attacker can send requests to the same endpoint and replay old callbacks.

**Requirements:**

- Analyze STRIDE at `Provider → Webhook API`.
- Define authentication/integrity, replay/idempotency, and business state verification.
- Write requirements preventing forged callbacks and double processing.
- Propose negative tests for invalid signatures, duplicate events, expired events, and malformed payloads.
- List evidence required to conclude the webhook path is protected.

**Self-check criteria:** Do not treat HTTPS as sufficient to authenticate webhook content; verify against the provider's actual authentication contract.

### Exercise 3 — Confused Deputy in an Export Worker

An Export Worker can read all tenants in the DB. A user has permissions only in Tenant B yet can submit an invoice ID belonging to Tenant A via the API.

**Requirements:**

- Diagram the attacker path `browser → API → queue → worker → DB → export storage`.
- Pinpoint which crossing converts **user privileges** into **service privileges**.
- Write requirements verifying resource ownership and job delegation.
- Design at least **four tests**: authorized, cross-tenant, direct worker invocation, and stale queued job.

**Self-check criteria:** Inspect actual file/DB state, not only status codes; worker tokens do not replace business authorization.

### Exercise 4 — Reviewing Token Forwarding

Service A receives an access token from the client and forwards the exact token to Service B. B checks only the signature, not audience/scope. An internal route allows calling B directly.

**Requirements:**

- Identify spoofing/elevation and token substitution risks.
- Propose an appropriate delegation/token-exchange or binding model if required by the architecture, validating audience/expiry/action.
- Specify PEPs at A, B, and the data layer.
- Design tests for validly signed tokens with wrong audience, missing scopes, and direct routes.

**Self-check criteria:** Do not equate "valid JWT" with "authorized to call every API."

### Exercise 5 — SSRF from a Document Parser

A service takes a user-submitted URL and downloads the file for parsing. The service has network reachability to metadata services and internal admin APIs.

**Requirements:**

- Mark the trust boundary `user URL → server egress`.
- Identify reachable internal endpoints/network zones.
- Propose destination restrictions, URL canonicalization, DNS resolution checks, redirect handling, egress policies, and resource limits in the design.
- Write **authorized** negative tests for internal addresses and redirect-to-internal.

**Self-check criteria:** Do not rely on `https://` string prefixes or superficial domain allowlists as full proof; enforce egress controls.

### Exercise 6 — CI/CD and Control-Plane Boundaries

A pipeline runs tests for external pull requests while configured with a production deployment token on the same runner.

**Requirements:**

- Analyze actor/trust boundaries across **untrusted contributions, build runners, artifact registries, and production**.
- Identify privileges needing separation, secret exposure paths, artifact provenance, and approvals.
- Write security requirements for release integrity and preventing untrusted PRs from accessing production credentials.
- Specify config evidence/negative tests and remediation options.

**Self-check criteria:** Clearly separate merge, build, signing, deploy, and audit/control-modification privileges.

### Exercise 7 — Vendor Model and Data Boundaries

A customer-behavior analytics vendor receives events via API and returns risk scores. The organization uses risk scores to approve transactions.

**Requirements:**

- Evaluate the outbound data boundary for data minimization/classification/retention.
- Evaluate the inbound score as an **untrusted external signal** requiring source, signature/identity, freshness, range, and failure handling.
- Raise questions regarding contractual accountability, data retention, logging, and vendor outages.
- Write a design claim and **limitations** if vendor evidence is missing.

**Self-check criteria:** A vendor returning "low risk" is neither absolute authorization nor proof of verified identity.

### Exercise 8 — Missing KMS and Audit Pipeline

KMS is occasionally unavailable; during outages, the application plans to write plaintext export files to "avoid blocking customers." Meanwhile, when the audit pipeline fails, the worker plans to drop logs.

**Requirements:**

- Pinpoint `app → KMS`, `worker → storage`, and `worker → audit` boundaries.
- Classify confidentiality/accountability/security invariants.
- Write a safe-failure contract aligned with approved obligations.
- Design fault-injection tests proving no unauthorized plaintext fallback and no silent audit loss.

**Self-check criteria:** Never sacrifice confidentiality or auditing through an unauthorized fallback merely to boost availability.

### Exercise 9 — Scoring Reviews and Writing Assurance Claims

A review covers 25 known boundary crossings: 16 are fully reviewed, 5 lack evidence/owners, and 4 are unreviewed. A legacy admin endpoint is not yet inventoried. The project team proposes writing "Trust boundaries 100% passed."

**Requirements:**

- Calculate design review coverage against the known population.
- Explain why you cannot conclude the entire system is secure.
- Write **Claim–Argument–Evidence–Limitations** matching the actual state.
- Create findings, owners, requirements to discover the legacy endpoint, and re-review triggers.

**Self-check criteria:** Never fold unknowns/exceptions into PASS; distinguish design review from operating effectiveness.

### Exercise 10 — Designing an End-to-End Review Session

A new architecture includes a mobile client, IdP, API gateway, tenant-aware service, queue, worker, database, KMS, notification vendor, and support admin portal. No security review has occurred yet.

**Requirements:**

- Prepare **agenda, participants, DFD, and trust-boundary register**.
- Select the five highest-risk crossings and explain their prioritization.
- For each crossing, write one threat scenario, requirement, candidate control, and evidence plan.
- Select three negative tests and one fault-injection scenario.
- Provide decision categories, owners, re-evaluation dates, and bounded sign-off.

**Self-check criteria:** The review must output **actionable decisions**, not merely diagrams and checklists.

## 20. Trust Boundary Review Checklist

### 20.1. Objectives and Scope

- **Objective:** Are assets, business functions, data types, and security objectives clear?
- **Architecture version:** Are DFD/topology/release locked and assigned an owner?
- **Flows:** Are happy paths, admin, batch, queue, vendor, backup, logging, and failure flows included?
- **Population:** Were API routes, queues, cloud resources, and integrations cross-checked for missing flows?
- **Exclusions:** Are out-of-scope/unknown areas documented with assigned owners?

### 20.2. Boundaries and Identity

- **Trust assumptions:** Does each crossing describe what is trusted vs. untrusted?
- **Identity:** Are user, workload, administrator, and delegated callers verified against appropriate sources?
- **Tokens:** Are issuer, audience, expiry, signature, scope, and revocation checked?
- **Internal paths:** Are mTLS/private networks not mistaken for authorization?
- **Tenant boundaries:** Are ownership/resource scopes resolved from authoritative sources?
- **Authorization:** Do PEPs check action/object/field along the actual execution paths?
- **Admin plane:** Do actors altering policies/deployments/configs/secrets have proper privileges and SoD?
- **Bypass:** Are there direct invocation paths to APIs/workers/DB/storage skipping checks?

### 20.3. Data Integrity, Confidentiality, and Inputs

- **Payload provenance:** Are source, schema, signature/MAC, or token bindings verified where required?
- **Validation:** Are client/queue/vendor inputs treated as untrusted and re-validated?
- **Replay/idempotency:** Are webhooks, jobs, payments, or retries protected against duplicate business effects?
- **Parser/SSRF:** Do URLs, file uploads, deserialization, and redirects have appropriate safeguards?
- **Data minimization:** Are only necessary fields sent across vendor/analytics boundaries?
- **Transport protection:** Do TLS/mTLS and certificate validation adhere to baselines?
- **Storage/crypto:** Are data classification, key/secret scopes, and copies assessed?
- **Output:** Do responses, export files, errors, caches, and signed links prevent cross-tenant leakage?

### 20.4. Auditing, Failure, and Recovery

- **Audit:** Are events with principal/action/resource/outcome/version and correlation protected?
- **Audit permissions:** Can the executing principal illegally delete/modify logs?
- **Telemetry failure:** Is logging loss detected and handled per policy?
- **PDP/IdP/KMS outage:** Do outages avoid rule-violating authorization/crypto fallbacks?
- **Async/TOCTOU:** Are delayed jobs, revoked permissions, and ownership changes rechecked appropriately?
- **Resilience:** Do quotas, timeouts, bounded retries, and rate limits protect high-risk boundaries?
- **Failover:** Across region/account shifts, are identities, keys, and policies still verified?
- **Incident:** Are containment, key/token revocation, review, and evidence preservation defined?

### 20.5. Assurance and Governance

- **Threat model:** Do crossings have STRIDE/abuse cases with attacker capabilities?
- **Requirements:** Do threats map to testable security requirements and acceptance criteria?
- **Control placement:** Are controls properly placed with no bypasses?
- **Owners:** Are business/system/security/data/vendor/control/risk owners assigned?
- **Tests:** Are positive, negative, direct bypass, failure/revocation, and E2E effects planned?
- **Design evidence:** Are DFDs, boundary registers, decisions, and assumptions complete?
- **Implementation evidence:** Is there linkage to effective configs/code/policies and releases?
- **Operating evidence:** Are runtime logs, test results, and periodic reviews present?
- **Findings:** Are gaps, severities, owners, risk decisions, and remediation/retests stored?
- **Claims:** Are conclusions bounded strictly to evidenced scope, version, environment, and timeframe?
- **Continuous review:** Are triggers defined for new APIs, queues, vendors, tenants, data flows, or policies?

## 21. Summary

When reviewing a trust boundary, the effective question is not "is there a firewall here?" but rather:

1. **Who** sends the request/data, and what identity proof is verified?
2. **What are they permitted to do** on which resource/tenant/action, per which source of truth and policy?
3. **Where does data travel**, and where could a party spoof, tamper with, copy, or replay it?
4. **Which control** checks right before sensitive operations, and can it be bypassed via another path?
5. **When a dependency fails**, does the system preserve security invariants or accidentally fail-open?
6. **What evidence** proves design, implementation, and operating behavior, and what limits remain unassessed?

**Key takeaway:** **Trust boundary review** is the examination of **trust assumptions across every data and privilege flow**, establishing appropriate requirements and controls to prevent spoofing, tampering, disclosure, privilege escalation, and incident propagation. In **security design review**, an accurate boundary diagram is step one; in **security assurance**, control effectiveness can only be claimed when **the design is reasoned, no unaddressed bypass paths exist, tests verify actual outcomes, and evidence is trustworthy within the disclosed scope**. Every gap needs an owner, treatment decision, and retest whenever the system changes.
