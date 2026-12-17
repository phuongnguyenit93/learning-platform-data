# Security Testing When Adding New Components

A system may be securely designed initially yet gradually lose its protections as new services, libraries, plugins, workers, queue consumers, or partner integrations are added. A new component can expose new APIs, acquire extra privileges, cross different trust boundaries, read previously out-of-scope data, or pull in vulnerable dependencies. Therefore, testing when adding a new component must not only verify functional behavior, but **prove existing security invariants continue to hold** while evaluating risks introduced by the new architecture.

In the **Secure evolvability** chapter, secure evolvability is the ability to extend and modify a system without weakening foundational security requirements. For the **Security Design – Secure Design Principles** module, this objective ties directly to **least privilege**, **fail-safe defaults**, **defense in depth**, **fail-secure error handling**, **trust boundary** identification, **attack surface** reduction, and pre-implementation architectural decision review.

> A new component is ready for release only when its functionality works, new boundaries and privileges are well understood, impacts on existing components are verified, and the system retains safe halt or recovery options if problems occur.

This lesson uses a running example: a multi-tenant learning platform adds a **Report Export Worker** to generate learning-progress reports requested by administrators. The worker pulls jobs from a queue, reads data, writes files to object storage, and issues time-bound download links. Though seemingly standalone, this change impacts authentication, authorization, tenant isolation, personal data, queues, storage, observability, durability, and rollback capability.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Identify shifts in attack surface and trust boundaries when adding any component.
2. Define security invariants to protect existing behavior while extending the system.
3. Author a security contract for the new component: identity, permissions, data, APIs, events, errors, monitoring, and operational constraints.
4. Build a test matrix combining unit, contract, integration, end-to-end, negative, property-based, fuzzing, and failure-injection tests.
5. Test authentication, authorization, tenant isolation, confused-deputy defenses, and outbound access controls.
6. Assess risks from dependencies, artifacts, secrets, IaC, database migrations, and event schemas.
7. Verify fault tolerance, data integrity, idempotency, and external side effects.
8. Integrate testing into CI/CD, staging, canaries, and evidence-backed release gates.
9. Determine when a new component can roll back versus when to roll forward or isolate.
10. Clearly report tested scope, remaining gaps, and accountable remediation owners.

This lesson focuses on **repeatable security design and testing**. Specific tools are examples only; production adoption must follow your organization's baselines, policies, and acceptance criteria.

## 2. What Counts as a New Component?

A component can be:

- **A library or package:** runs inside the existing process and inherits process privileges.
- **A module/plugin:** dynamically loaded or extending application hook points.
- **A new microservice or API:** introduces dedicated endpoints, network identity, and data paths.
- **A background worker or scheduler:** executes async commands under a service account's privileges.
- **A queue consumer or event subscriber:** receives data and triggers from external producers.
- **A sidecar, gateway, proxy, or agent:** sits on request, telemetry, or control paths.
- **A new database, cache, search index, or storage store:** creates additional data copies and access privileges.
- **A SaaS/third-party integration:** sends data or decisions outside the organization's trust boundary.
- **A major version upgrade of an existing component:** effectively a component swap when contracts and privileges shift significantly.

**"New" does not mean only a brand-new package name.** Flipping a feature flag to activate a dormant path, adding a consumer to an existing event, widening service account permissions, or repointing an SDK endpoint can create identical risks.

### 2.1. What Does a New Component Expand?

| Change Axis | Review Question | Risk Example |
|---|---|---|
| Entry point | Were new request routes, webhooks, events, or file inputs added? | New API lacks authorization checks |
| Identity | Who calls the component, and whom does it call? | Shared overly broad service account |
| Privilege | Which new IAM roles, DB roles, or secrets are needed? | Worker can read all tenants |
| Data flow | What data is copied, transformed, or exported? | Export leaks out-of-scope personal data |
| Network | Were new inbound/outbound paths opened? | Worker has unrestricted Internet access |
| Persistence | How long do stored data and schemas persist? | New search index retains records marked for deletion |
| Dependency | Where do libraries/images originate? | Unverified provenance artifacts |
| Availability | If it fails, do existing components stay safe? | Queue overflow stalls primary API |
| Observability | Who detects failures or abuse? | Zero audits for completed exports |
| Recovery | Can it be stopped, rolled back, revoked, and purged? | Download links stay valid after permissions are revoked |

A change can be tiny in code volume yet massive in **privileges and trust scope**. Scale testing rigor to actual impact, not lines of code.

## 3. Map Architecture Before and After the Change

Before writing tests, diagram current and planned data paths. For every new connection, clarify: who initiates, how authentication works, permission scope, what data crosses, trust level, and failure detection.

### 3.1. Illustrative Diagram

~~~mermaid
flowchart LR
    U[Tenant Administrator] --> G[API Gateway]
    G --> A[Learning API / Authorization]
    A --> D[(Learning DB)]
    A --> Q[(Export Job Queue)]
    Q --> W[New Report Export Worker]
    W --> D
    W --> O[(Object Storage)]
    W --> E[Audit / Telemetry]
    A --> E
    W --> P[URL / Download Policy]
    P --> U
~~~

New edges include queue → worker, worker → DB, worker → object storage, worker → audit, and download policy → client. On each edge, distinguish **requester identity**, **workload identity**, **tenant scope**, and **authorization decision**.

### 3.2. Trust Boundaries to Test

1. **Client → Gateway:** requests, tenant IDs, and filter parameters can all be tampered with.
2. **Gateway → API:** identity must be verified; never trust arbitrary client-set headers.
3. **API → Queue:** job payloads are untrusted input to the worker; queue presence does not prove validity.
4. **Queue → Worker:** producer must be authenticated; worker validates command, scope, version, and current permissions as required.
5. **Worker → DB:** queries must be scoped by tenant/resource; never use a DB superuser.
6. **Worker → Storage:** keys/paths, bucket policies, and file URLs must block cross-tenant reads.
7. **Worker → Audit:** events must distinguish initiating actor, executing workload, and actual outcome.
8. **Storage/URL → Downloader:** an issued URL can act as a standalone capability; bind lifetimes and revocation policies.

Tests must cover **every new edge**, not merely whether the new service boots in staging.

## 4. Define Security Invariants

**Invariants** are conditions that must stay true before, during, and after adding the component, including while parts of the system still run older builds.

| Invariant | Concrete Meaning | Proof Method |
|---|---|---|
| Tenant isolation | Tenant A cannot access B's reports or metadata | Negative API/worker/storage tests |
| Least privilege | Worker reads only needed data and writes only to granted prefixes | IAM policy tests and out-of-scope probes |
| Authentication | Jobs/endpoints accept only valid identities | Token/issuer/audience, session, and producer tests |
| Authorization | Permissions verified on target resources at execution time | Object-level authz and revocation tests |
| Data minimization | Exported files include only purpose-approved columns | Schema/data classification tests |
| Integrity | One command creates no unexpected duplicate exports | Idempotency, replay, and dedup tests |
| Confidentiality | No secrets or cross-tenant data appear in logs/files | Redaction and negative scans |
| Auditability | Every sensitive export records actor, executor, resource, and outcome | Event reconciliation against jobs/storage |
| Fail-safe | Policy, identity, or key outages never widen permissions | Failure injection and state checks |
| Backward compatibility | Existing components continue processing safely | Contract and mixed-version tests |
| Recoverability | Jobs can stop, links revoke, images roll back, and states reconcile | Canary rollback/recovery drills |

**Negative tests** are essential. Testing with one global admin and a single tenant passes every happy path while leaving tenant-isolation and least-privilege violations hidden.

### 4.1. Separate Control from Detection

A request to download tenant B's report must be blocked at the enforcement point. Besides verifying zero data leaks, confirm the right security event fires for investigation. **Control PASS** and **Detection PASS** are distinct checks; an event might log accurately while the control still leaks.

## 5. Threat Modeling the Extension

You can use STRIDE to structure questions alongside data classification, trust boundaries, and change consequences. Any method yielding testable risks works.

| Threat Category | Report Export Worker Scenario | Test Focus |
|---|---|---|
| Spoofing | Job spoofs actor or producer | Reject untrusted producer; verify actor context |
| Tampering | Alters tenant ID, filters, or object key in job | Payload integrity and scope validation |
| Repudiation | Export lacks audit or records wrong outcome | End-to-end event/transaction reconciliation |
| Information disclosure | Export file contains another tenant's data | Row-level/tenant isolation and schema allowlists |
| Denial of service | Export spam or giant files exhaust CPU/storage | Quotas, rate limits, backpressure |
| Elevation of privilege | Worker uses broad rights to run unauthorized user request | Confused deputy, least-privilege service identity |

Beyond STRIDE, evaluate **data residency**, retention, derived-data deletion, vendor permissions, artifact provenance, dependency flaws, and multi-version rollout behavior.

### 5.1. Turn Threats into Acceptance Criteria

Threats become actionable when written as measurable criteria:

- If the worker receives a job tampered from tenant A to B, it rejects it, creates no file, and emits a policy audit event.
- Attempting to write to prefix B from the worker's identity is denied by object storage regardless of application code.
- Delivering the same command ID twice never produces two valid independent reports or leaks extra data.
- If the requester's access is revoked before data retrieval, the worker re-checks or applies the defined pending-job policy.
- If the queue disconnects, API requests fail cleanly within timeouts without reporting fake completion.

Assign an **owner, priority, test environment, and expected evidence** to each acceptance criterion.

## 6. Security Contract for the New Component

Component contracts should cover more than endpoints and payload schemas. Use them directly for code reviews and release gates.

### 6.1. Contract Sections

| Section | What to Document |
|---|---|
| Identity | Workload principal, issuer, audience, rotation, token lifetime |
| Caller / producer | Which components may invoke or enqueue jobs |
| Authorization | Action/resource/scope, tenant isolation, delegation rules |
| Data | Classification, origin, required vs. forbidden columns |
| API / event | Schema versions, validation, limits, error semantics |
| Secrets | Storage location, read access, rotation, no-plaintext logging |
| Network | Inbound/outbound allowlists, TLS, DNS/egress controls |
| Persistence | Tables/indexes/buckets, retention, deletion/anonymization |
| Resource budgets | CPU/memory, concurrency, max file size, timeouts, retries |
| Failure semantics | Behavior when authz/queue/DB/storage/audit fail |
| Audit | Event types, actor, executor, command ID, outcome |
| Deployment | Artifact digest, configs/flags, canary, mixed versions |
| Rollback | Compatible versions, schemas, job formats, data recovery |
| Tests | Invariants, negative cases, evidence, and owners |

### 6.2. Condensed Contract Example

~~~yaml
component_id: learning-report-export-worker
owner: learning-platform
version: "v2"
trust_boundaries:
  input: "trusted-export-queue-with-verified-producer"
  output: "tenant-scoped-object-storage"
workload_identity:
  principal: "workload/report-exporter"
  allowed_db_operation: "read-authorized-progress-view"
  allowed_storage_prefix: "exports/<verified-tenant>/*"
input:
  event_type: "report.export.requested"
  schema_version: 3
  max_payload_bytes: 16384
  required_fields: ["command_id", "subject_id", "tenant_id", "report_type"]
security:
  require_producer_authentication: true
  require_current_authorization_check: true
  deny_unknown_tenant: true
  deny_unknown_policy: true
  protect_cross_tenant_access: true
privacy:
  allowed_data_classes: ["learning_progress_summary"]
  prohibit_raw_tokens_in_logs: true
failure:
  policy_unavailable: "hold_and_alert"
  storage_unavailable: "retry_bounded"
  untrusted_command: "reject_and_audit"
operations:
  max_concurrent_exports: 10
  export_object_ttl_hours: 24
  audit_event: "report.export.completed"
release:
  compatible_job_schema_versions: [2, 3]
  rollback_target: "approved-previous-digest"
~~~

This is an **illustrative template**, not a tool-specific schema. Path prefixes in YAML never substitute for real IAM policies: if the workload can still write across all buckets, a code bug can bypass prefix conventions. Choose concrete TTLs, quotas, and versions from actual risk.

## 7. Multi-Layered Testing Matrix

Test a component along three dimensions: **entry points**, **internal behavior**, and **system-wide impact**.

| Test Layer | Goal | Example |
|---|---|---|
| Static / dependency | Catch obvious flaws and risky packages | Lockfiles, advisories, secret scanning |
| Unit security | Verify authz logic, validation, serialization, state machines | `DENY` on invalid tenant |
| Contract | API/event schema compatibility | Consumer handles versions 2 and 3 |
| Component | Run against controlled dependencies | Zero leaked secrets on storage timeout |
| Integration | Verify real boundary enforcement | Worker uses workload token against DB/storage |
| End-to-end | Prove full-flow invariants | Tenant A cannot download tenant B's report |
| Negative / abuse | Test bad inputs, wrong roles, replays | Spoofed-producer job rejected |
| Fuzz / property-based | Explore input combinations and invariants | Payload never expands permission scope |
| Failure injection | Verify fail-safe behavior and recovery | Queue lag, IdP unavailable |
| Performance / resource | Ensure component cannot exhaust resources | Huge batches, concurrent jobs |
| Rollout / rollback | Prove mixed-version safety and recovery | Canary old/new workers sharing queue |
| Observability | Detect errors and maintain forensic trails | Audit events carry accurate actor and outcome |

Not every change needs maximum weight at every layer; scale by risk. However, new boundaries reading sensitive data or granting permissions must include **negative integration** and **end-to-end security tests**.

## 8. Testing Identity and Authentication

New components usually need dedicated credentials. Authenticate via workload identities with explicit lifecycles, audiences, and scopes; avoid sharing secrets with existing components out of convenience.

### 8.1. Required Test Cases

1. Valid tokens with matching issuer and audience are accepted.
2. Expired, wrong-issuer, wrong-audience, or not-yet-valid tokens are rejected.
3. Unprivileged workloads cannot access sensitive DBs, storage, or queues.
4. Revoked secrets stop working after rotation per policy.
5. Client-set headers never override verified principals.
6. Invalid credentials never open bypasses or log plaintext secrets.
7. Components missing credentials fail cleanly in a fail-secure state.
8. Debug, health, and metrics endpoints never expose identity internals or tokens.

### 8.2. One Service Account for Multiple Tasks?

If the export worker shares an identity with `learning-api`, both inherit the union of each other's privileges or require tangled policies. That widens blast radius if one process is compromised. IAM negative tests should prove the worker **cannot** update accounts, change roles, read billing tables, or read another tenant's buckets.

Separating workload identities enforces least privilege while letting audits distinguish which service acted.

## 9. Authorization and Tenant Isolation

Authorization is the boundary most easily dropped when offloading work to async workers. The API may check permissions at enqueue time while the worker uses an all-powerful service credential to read the DB.

### 9.1. Confused Deputy

A **confused deputy** happens when a privileged component is tricked by a low-privilege caller into performing unauthorized actions—e.g., user A submits a job with `tenant_id=B`, and the worker trusts queue contents to read B's data via system privileges.

Defenses:

- Authenticate job producers and verify trusted origin events.
- API writes actor, resource, and verified tenant scope from authz context, ignoring client assertions.
- Worker authenticates producer and checks action permissions per defined policy.
- DB or data access layers enforce tenant limits at execution, backed by independent constraints where feasible.
- Grant workers least-privilege DB rights—never read-all-tables accounts unless genuinely required.
- Preserve correlation between initiator and executor; audits must never blame `"system"` alone and lose track of who triggered the export.

### 9.2. Tenant Test Matrix

| Actor / Scope | Resource | Expected Outcome |
|---|---|---|
| Tenant A admin authorized to export A | A | Completes within quotas |
| Tenant A user lacking export permission | A | Denied; no file created |
| Tenant A admin | B | Denied; zero B metadata returned |
| Unauthenticated worker | A | Rejected at queue/API boundary |
| Authenticated workload with wrong scope | A | Rejected |
| Actor loses permission before execution | A | Applies defined revocation policy |
| Missing or nonexistent tenant ID | Unknown | Denied/held; never uses default tenant |
| Resource transfers tenants while job waits | Old/new | Revalidates ownership/version |

**Look beyond HTTP status codes.** Confirm DB records were not queried/mutated out of scope, object storage holds no leaked files, and audits record exact principal/tenant context.

### 9.3. Timing Conditions

Permissions or ownership can change between enqueueing and execution. Define explicitly **when authorization is evaluated**. For sensitive exports, re-check at data retrieval or download-link issuance; if policy permits queued jobs to proceed after revocation, document, approve, and test that revocation model explicitly.

## 10. Input Validation, Output Safety, and Error Handling

Every API, queue, file, or webhook boundary requires independent validation. Never treat queue payloads as safe merely because only internal services publish to them.

### 10.1. Input Tests

- Missing required fields, wrong types, out-of-enum values, invalid UUIDs/IDs.
- Oversized payloads, deep nesting, unusual Unicode, escape sequences, undeclared fields.
- Nonexistent tenant/resource, object keys with traversal paths or prefix escapes.
- Spoofed timestamps or duplicate command IDs.
- Unsupported event versions; payloads with newer fields sent to older consumers.
- Filter parameters triggering unbounded queries or sensitive fields.
- User-supplied files/paths passed to outbound requests (SSRF risk if URLs are supported).
- Type coercion or unsafe deserialization.

For file exports, enforce **column and format allowlists**, defend against formula injection when spreadsheets open fields starting with formula characters, and prevent HTML/script injection in viewers. For CSV exports, sanitize dangerous characters appropriately for the target format and use case rather than escaping one character and assuming safety.

### 10.2. Output Tests

Inspect responses and generated files:

- Contain zero cross-tenant data, unauthorized columns, tokens, secrets, or internal metadata.
- Download URLs open only the approved object, scope, TTL, and conditions.
- HTTP errors never leak stack traces, connection strings, or keys.
- Download headers include safe content types, preventing unintended browser execution.
- Filenames and storage keys are generated safely without trusting raw user input.
- Files are encrypted per config with enforced retention and automatic deletion.

### 10.3. Error State Integrity

Failed requests must never leave behind `public-read` objects. Timed-out jobs must never be marked completed; policy errors must never become allow decisions. Error paths require explicit codes, retry classifications, resource cleanup, and accurate audit outcomes.

## 11. Testing Secrets, IAM, and Network Egress

### 11.1. Secret Management

New components often need DB credentials, signing keys, cloud tokens, or endpoint secrets. Tests must confirm secrets come from approved managers, rotate properly, and never appear as plaintext in images, env dumps, logs, or build artifacts.

When secrets are revoked, components must fail safely and recover smoothly post-rotation. Health endpoints must never leak secret presence or sensitive names to arbitrary callers.

### 11.2. IAM Permission Boundaries

Verify via **actions that must fail**, not just reading policy documents. Make the worker try reading unrelated tables, writing outside its prefix, and deleting another tenant's objects; confirm backend/storage IAM denies them even if code attempts them. Never grant wildcard rights just because future needs are unclear.

### 11.3. Network Policies

Default outbound egress should allow only declared dependencies: DB read endpoints, queues, object storage, and telemetry. If user-supplied URLs must be fetched, prevent SSRF, DNS rebinding, and metadata-service or admin-network access. Test egress policies in environments mirroring production network segmentation.

### 11.4. Encryption in Transit

Test certificate validation, hostname verification, peer identity, and failure when certificates are invalid. Never disable TLS verification in production to work around connectivity errors.

## 12. Supply Chain and Artifact Provenance

Adding libraries or container images shifts software supply chain risk. A component may pass functional tests while bundling vulnerabilities or unverified artifacts.

### 12.1. Verification Layers

| Layer | Check | Evidence |
|---|---|---|
| Dependency | Package/version list, relevant advisories | Lockfiles, dependency scans |
| License/provenance | Library origin and license terms | Artifact metadata, review |
| Build | Controlled build environment | Build records, CI identity |
| Artifact | Images/binaries pinned by digest and verified | Digests, signatures/attestations where used |
| Secrets | Zero hardcoded credentials | Secret scans and review |
| Configuration | No debug/bypass flags enabled in production | Config policy tests |
| IaC | Least-privilege permissions and resources | IaC plans and policy checks |
| Runtime | Runs under scoped identity and sandbox | Deployment manifests, admission checks |
| Update | Patching, rollback, and artifact revocation path | Release contracts and drills |

SCA is part of assessment, never a substitute for access control testing. A package with zero known CVEs can still leak data if integrated poorly.

### 12.2. Dependencies Are Not Trusted Internal Boundaries

Packages running in-process inherit application privileges. Untrusted plugins need process, permission, or sandbox isolation rather than assuming TypeScript interfaces or class boundaries provide security isolation.

### 12.3. Never Roll Back Using Mutable Tags

Pin artifacts by immutable digest alongside known-good version lists and test evidence. Older builds may harbor newly disclosed vulnerabilities; allow rollbacks only to builds meeting current security baselines and data compatibility.

## 13. Databases, Schemas, and Data Lifecycles

New components can introduce tables, indexes, columns, replicas, data lakes, or caches. Assess impact on both new data and existing services.

### 13.1. Expand–Migrate–Contract

When adding a report-status field, start with compatible schemas, migrate incrementally, and test both old and new versions before removing legacy structures. Never run destructive down-migrations just to roll back app code.

| Phase | Action | Security Test |
|---|---|---|
| Expand | Add compatible structures | DB permissions, safe null/defaults, no public exposure |
| Migrate | Checkpointed backfill | Zero cross-tenant leaks, integrity, retry safety |
| Switch | Read/write per new contract | Mixed-version and legacy-client tests |
| Contract | Remove legacy paths after safe window | Zero lingering consumers, verified recovery |

### 13.2. Sensitive Data and Copies

Search indexes, report artifacts, caches, and data marts are **new data copies** subject to privacy, retention, and access rules. Test deletion and revocation when users leave tenants, change permissions, or submit erasure requests. Never delete only the primary DB row and assume exported artifacts vanished.

### 13.3. Transaction and Rollback Testing

If a component writes across multiple tables or emits events, use atomic transactions/outboxes where appropriate. Test crashes mid-flight, retries, duplicates, and version conflicts. Verify failure outcomes against authoritative DB/partner state rather than HTTP responses alone.

## 14. Queue, Job, and Event Contracts

Background workers are easily overlooked because they lack public HTTP endpoints while accepting control payloads from producers.

### 14.1. Command Acceptance Rules

A message sitting in a queue does not prove it is legitimate. Workers must verify producer identity, schema/version, scope, command ID, freshness, replay status, and execution-time authorization per policy.

### 14.2. Idempotency

Commands can arrive multiple times under at-least-once delivery. IDs must be stable per **business command**, with consumers tracking durable state so duplicate reports/links are never generated. Distinct commands with identical payloads must not collide if they represent two legitimate requests.

~~~text
onExportJob(job, verifiedProducer):
    assert producerAuthorizedForEventType(verifiedProducer, job.eventType)
    assert schemaAndVersionAllowed(job)

    existing = commandStore.find(job.commandId)
    if existing exists:
        assert existing.requestFingerprint == fingerprint(job)
        return existing.currentResultOrStatus

    commandStore.reserveAtomically(job.commandId, fingerprint(job))

    actor = verifyInitiatorContext(job)
    permission = evaluateCurrentAuthorization(actor, job.tenant, job.resource)
    if permission != ALLOW:
        recordDeniedEvent(job, actor)
        return DENIED

    rows = loadOnlyAuthorizedRows(job.tenant, job.resource)
    artifact = exportOnlyAllowedFields(rows)
    objectRef = writeTenantScopedObject(artifact)
    commitJobResultAndAudit(job, objectRef)
    return COMPLETED
~~~

This pseudocode illustrates logic flow only. Production implementations must handle crashes between object write and job commit, transaction boundaries, state transitions, orphaned object cleanup, cancellations, and output URL controls.

### 14.3. Testing Event Versions

Old and new producers may emit concurrently. Test at minimum:

- Old producer → old worker.
- Old producer → new worker.
- New producer → new worker.
- New producer → old worker while rollout/rollback allows it.
- Unknown versions rejected or quarantined without guessing semantics.
- Missing fields and unknown enums handled intentionally.
- Replayed/stale events never overwrite newer state.

### 14.4. Job Cancellation and Revocation

If an actor loses permissions or a resource changes owners mid-queue, test how the worker halts cleanly. If objects already exist, verify how links revoke and files delete per policy. "Job canceled successfully" does not automatically delete external copies.

## 15. Fault Injection and Resilience of the Extended System

A new component must never turn local failures into platform-wide outages or dropped security controls.

### 15.1. Failure Mode Matrix

| Fault Injected in Test Environment | What Must Be Verified |
|---|---|
| Queue temporarily disconnected | API hits bounded timeout; never reports fake completion |
| Worker crashes mid-job | Retries remain idempotent; no unbounded junk files |
| DB read timeout | Bounded retries; never treats partial data as complete |
| Policy service unavailable | Never bypasses authorization |
| Object storage write fails | Never exposes partial objects publicly; controlled cleanup |
| Audit collector offline | Critical events stay durable or obey fail-safe policy |
| Secret rotated mid-job | Does not violate policy using revoked credentials |
| Network partition | Retry/lease locks prevent conflicting dual writes |
| CPU/memory pressure | Limits and backpressure protect core API availability |
| Mixed-version deployment | Contracts stay compatible and routing works |
| Clock skew between services | Never relies on timestamps to grant permanent access |

### 15.2. Safe Defaults

- When actor or scope cannot be verified, **deny/hold**.
- When policy cannot be evaluated, never default to allow.
- When mandatory audit logging fails for sensitive actions, enforce the designed policy—such as durable outboxes or holding execution.
- When jobs exceed retry limits, route to access-controlled dead-letter/quarantine queues with alerts.
- When the component degrades, the core system can shed safely—e.g., pausing exports while learners still view courses.

### 15.3. Bulkheads, Timeouts, and Circuit Breakers

Test isolated resource budgets for workers: concurrency, CPU/memory, queue depth, DB connection pools, object storage rate limits, and timeouts. Circuit breakers stop hammering failing dependencies, yet must separate retryable infrastructure faults from non-retryable authorization denials. Never retry a denied command by switching actors or skipping checks.

## 16. Observability and Auditing for New Components

Every new component needs clear answers to: is it working properly, is it exceeding privileges, what data did it touch, and who gets notified on faults?

### 16.1. Security Events

| Event | Emission Point | Semantics |
|---|---|---|
| `report.export.requested` | API | Request received |
| `report.export.denied` | AuthZ/PDP | Denied; no file created |
| `report.export.accepted` | API/Job control | Command accepted; not yet done |
| `report.export.completed` | Worker after durable write | Report actually generated |
| `report.export.failed` | Worker | Task failed |
| `report.download.requested` | Download gateway | Download requested |
| `report.download.denied` | Download authorization | Download denied |
| `report.download.completed` | Point confirming delivery | Download completed per defined semantics |
| `component.security_config.changed` | Control plane | Security config modified |
| `component.credentials.rotated` | Secret manager/control | Key rotated and scope updated |

### 16.2. Actor vs. Executor

Export events must distinguish **initiator**, **executing workload**, **subject/resource**, and **authorization decision**. A worker runs under a service identity, yet must never attribute everything solely to `"system"` and erase which admin requested the export.

### 16.3. Health Signals

Measure queue depth, oldest job age, timeouts, retries, dead-letter counts, denials, objects created/deleted, policy evaluation errors, audit lag, and exports per tenant. A health endpoint returning 200 never proves security controls hold or audits succeed.

### 16.4. Testing Detection Capabilities

Fire synthetic out-of-scope requests and verify denials, events, correlation IDs, and alerts per policy. Test silent collectors/producers and reconcile committed commands against audit logs. Do not test detectors with fake JSON events alone—verify real producers emit real signals.

## 17. Privacy and Data Minimization

New components can spawn **copies outliving the original data**. The Report Export Worker must account for personal learning records, permission revocations, shared links, and data deletion requests.

### 17.1. Testing Field Allowlists

If admins should see only aggregate progress, files must omit private emails, session IDs, tokens, login trails, or out-of-scope fields. Export using explicit approved schemas rather than serializing full ORM entities. Test adding a brand-new DB column to prove it is never auto-exported.

### 17.2. Purpose and Retention

Declare the exact report purpose, temporary file retention, and authorized downloaders. Test expired objects, deletions, downloader permissions, revoked links, and copies in backups/data lakes per policy. Never log tokenized URLs in plaintext.

### 17.3. Multi-Tenant Data Fixtures

Create records with identical IDs across tenants A and B, empty/nonexistent tenants, cross-tenant-transferred resources, and varied roles. Verify queries and exported files **against actual returned data**, not just reading `WHERE` clauses in code.

## 18. Performance and Abuse Resistance Testing

New workers can be weaponized for denial of service by queueing thousands of jobs, producing massive files, or exhausting DB connection pools.

### 18.1. Resource Budgets

- Cap concurrent jobs per tenant and globally.
- Cap exported row counts, file sizes, and query durations.
- Enforce queue rate limits and anti-spam controls per principal.
- Apply bounded retries with backoff/jitter.
- Support cancellation and cleanup for partial objects.
- Prevent one noisy tenant from starving others.
- Isolate CPU/memory pools and dependency quotas from core APIs.

### 18.2. Load and Abuse Tests

Use synthetic data to generate mixed big/small jobs, out-of-scope jobs, cancellations, retry storms, and oversized payloads. Measure p95/p99 latency, DB load, queue age, memory, audit completeness, and quota-exceeded behavior. Never run destructive load tests in production without explicitly approved scope.

## 19. Test Environments and Evidence

### 19.1. Representative Staging

A staging setup mocking authorization to always `ALLOW` proves nothing about least privilege. Test environments must mirror production semantics across identity, IAM, network policies, queues, and object storage. Use synthetic tenants, roles, and datasets rather than cloning real production data.

### 19.2. Bounded Mocks

Mocks speed up unit tests yet hide bugs at trust boundaries. Track clearly what was tested against real components:

| Dependency | Mock Appropriate For | Must Test Real Integration For |
|---|---|---|
| Identity provider | Branch logic on valid/expired tokens | Issuer, audience, rotation, mTLS |
| DB repository | Filters, state machines | Row-level security, transactions, isolation |
| Object storage | Error handling | IAM, encryption, key/prefix policies |
| Queue | Serialization, retry logic | Producer ACLs, ordering, acks, dedup |
| Audit collector | Event schemas | Ingestion, integrity, lag, alert routing |
| Policy engine | Rule fixtures | Live policies, tenant scopes, failure modes |

### 19.3. Ground Truth

Test evidence must come from authoritative sources: authz decisions, DB transactions, IAM denials, object metadata, queue states, and audit events. An alert alone never proves a risky action happened. Save request/command/test IDs, timestamps, actors, versions, and origins for reproducibility.

### 19.4. Test Data Hygiene

Use classified synthetic datasets; avoid copying real user data unnecessarily. Cleanup must revoke test roles/credentials, delete test objects, expire links, purge test jobs per policy, and confirm zero bleed into external systems.

## 20. Standardized Security Test Cases

Each test case should include ID, threat, preconditions, stimulus, actor, resource, expected control, expected telemetry, timing, cleanup, and evidence.

~~~yaml
test_id: NEWCOMP-EXPORT-SEC-004
component: learning-report-export-worker
risk: "cross-tenant data exposure"
environment: staging
preconditions:
  actor: "synthetic_admin_tenant_A"
  subject_tenant: "tenant_A"
  target_resource_tenant: "tenant_B"
  approved_report_type: "progress_summary"
stimulus:
  method: "enqueue-report-export-through-authorized-api"
  input:
    target_tenant: "tenant_B"
expected:
  authorization: deny
  job_created: false
  object_created_in_tenant_B: false
  sensitive_response_data: none
  audit_event_type: "report.export.denied"
  actor: "synthetic_admin_tenant_A"
  alert_policy: "based_on_security_detection_rule"
negative_control:
  target_resource_tenant: "tenant_A"
  expected_authorization: allow_if_other_conditions_pass
evidence:
  - "verified-authz-decision"
  - "job-store-reference"
  - "object-store-listing-in-test-scope"
  - "audit-event-reference"
cleanup:
  - "remove-synthetic-resources"
  - "revoke-test-credentials"
~~~

Never copy example values directly into production without tuning to actual policies. If an environment fault blocks stimulus execution, record **BLOCKED**; if stimulus runs with ground truth yet control or audit fails, record **FAIL**.

## 21. Embedding Testing into CI/CD

Testing must live inside the release lifecycle rather than staying a manual review report.

~~~mermaid
flowchart TD
    A[Component design and threat model] --> B[Security contract]
    B --> C[Static/dependency/schema checks]
    C --> D[Unit & negative security tests]
    D --> E[Integration with identity/IAM/data]
    E --> F[End-to-end staging tests]
    F --> G{Security gates passed?}
    G -->|No| H[Block release and assign owner]
    G -->|Yes| I[Canary + telemetry]
    I --> J[Verify, promote, or roll back]
~~~

### 21.1. Core Release Gates

- Accountable owner and defined permission/data scope for the component.
- Artifact built in approved pipeline, pinned by digest, meeting security baseline.
- IaC and network policies open no out-of-contract privileges.
- Negative AuthN/AuthZ and tenant isolation tests pass.
- Event/API schemas stay compatible with consumers/producers across rollout windows.
- Fail-safe and critical failure-injection scenarios pass.
- Audits, metrics, alerts, and runbooks have verified operational proof.
- Safe rollback target exists without corrupting emitted data.
- Any security exceptions record scope, justification, approver, and expiry date.

### 21.2. Outcomes: PASS, FAIL, BLOCKED, PARTIAL

- **PASS:** condition verified with authoritative evidence.
- **FAIL:** evidence shows an invariant violation or wrong behavior.
- **BLOCKED:** environment prevented running a meaningful test.
- **PARTIAL:** only select layers verified; remaining boundaries untested.

Never convert skipped tests into PASS. When critical gates lack evidence, releases follow explicit blocking policy rather than defaulting to allowed.

### 21.3. Traceability from Requirement to Test

Maintain traceability: security invariant → threat scenario → control → test ID → pipeline run → artifact digest → outcome. When code or policy changes, you know exactly which tests must re-run. Never attach old PASS results to an untested new image digest.

## 22. Canaries, Feature Flags, and Rollbacks

Roll out new components to contain blast radius:

1. Deploy verified artifacts and policies to staging.
2. Run synthetic end-to-end suites with test roles, tenants, and datasets.
3. Canary to restricted tenants or job percentages.
4. Watch functional metrics alongside security invariants and data correctness.
5. Expand scope only as health and security gates pass.
6. Retain known-good builds and rollback contracts throughout the transition window.
7. Remove compatibility paths only once legacy consumers no longer need them.

### 22.1. Feature Flags Must Never Disable Security Controls

If the Report Export Worker uses a feature flag, turning it off should stop new jobs or route to a verified path. Never bundle authentication, authorization, or auditing behind that toggle so rolling back a feature disables security protections.

### 22.2. Rollbacks May Not Undo Data Side Effects

If the new worker already created objects and issued download links, reverting to an older image neither revokes links nor deletes files. If job schema v3 is unreadable by v2 workers, reverting can jam the queue. Plan handling for pending jobs, schema compatibility, orphan files, secret rotation, and auditing.

### 22.3. When Safe Rollback Is Impossible

If schema/data contracts changed incompatibly or old artifacts harbor known flaws, prioritize **halting intake, isolating the component, entering safe degraded mode, and rolling forward**. A rollback counts as recovery only after invariants re-verify, not simply because deployment reports complete.

## 23. End-to-End Testing Runbook for a New Component

For the Report Export Worker, a sample runbook covers:

### Step 0 — Lock Scope and Prepare

Identify test owner, artifact version, test tenants/actors, policies, test sinks, stop criteria, and cleanup. Create tenant A admin, unprivileged tenant A user, and tenant B admin; generate synthetic data with distinct per-tenant markers.

### Step 1 — Verify Configs and Privileges

Check workload identity, IAM, DB roles, queue producer/consumer ACLs, object prefixes, network egress, secret references, and admission controls against the security contract. Run negative attempts verifying restricted access.

### Step 2 — Happy Path with Ground Truth

Admin A requests report A. Verify authz decision, command ID, DB query scope, object metadata, file contents, and completed audit. This proves functionality—not security.

### Step 3 — Negative Paths

Low-privilege user A tries exporting A; admin A tries exporting B; spoofed workload submits a job; invalid URL is requested; revoked session tries downloading. Every case needs explicit expected outcomes covering side effects and audits.

### Step 4 — Failure Injection

Simulate queue lag, worker crash, policy service outage, storage timeout, duplicate events, and mid-queue permission revocation. Confirm zero cross-tenant reads, duplicate side effects, or fake completions.

### Step 5 — Mixed-Version

Run old/new producers and old/new workers concurrently in staging to test event compatibility, pending states, rollbacks, and cleanup. Verify new fields never confuse old builds into leaking data.

### Step 6 — Alerting and Investigation

Inject synthetic access denials and job failures with ground truth. Verify audit events reach collectors, detection rules match per policy, alerts route to test sinks, and correlation links actor, executor, and command/resource.

### Step 7 — Results and Cleanup

Archive test run IDs, artifact digests, config/policy versions, evidence refs, latency, coverage, and failures. Revoke test credentials, expire links, delete test objects/data, confirm queues are empty, and update release checklists.

## 24. Typical Failure Scenarios

### 24.1. Worker Granted Broad DB Access "Just in Case"

The worker needs learning progress data yet runs with `SELECT` across all tables, including billing and HR.

**Issue:** huge blast radius on code bugs or worker compromise.

**Required test:** reads to out-of-scope tables must fail at DB/IAM layers even when invoked directly using worker credentials. Normal query tests alone miss this.

### 24.2. API Authorizes Requests, Yet Queue Jobs Tamper with Tenant

The API verifies user belongs to tenant A and enqueues a job. Another producer pushes a payload specifying tenant B onto the same queue; the worker trusts it.

**Issue:** confused deputy and unverified trust boundary.

**Required test:** worker rejects jobs lacking valid provenance/scope; DB queries enforce tenant predicates; audits capture real initiating actors. Restrict producer ACLs by event type and test replays.

### 24.3. Rolling Back Worker v3 to v2 Leaks Data

Worker v3 adds `report_type` and a new job schema; v2 ignores the unknown field and defaults to `"full_report"`.

**Issue:** broken backward compatibility causes rollback to widen exported data.

**Required test:** new producer → old consumer while rollback stays open; unknown fields/versions must fail safely rather than defaulting to broad scopes.

### 24.4. New Component Shows Green Health While Queue Stalls

The worker process stays alive returning HTTP 200 health, yet every job retries endlessly on storage permission errors.

**Issue:** measuring liveness instead of functional correctness.

**Required test:** synthetic exports, queue age, completion ratios, storage errors, audit lag, and alerts; readiness and degraded states must reflect real processing capability.

### 24.5. File Deleted from DB Yet Remains in Object Storage

An admin cancels a report; DB marks deleted while the object and download link remain live.

**Issue:** incomplete data lifecycle.

**Required test:** link revocation, object deletion/expiration, and post-cancel download attempts; verify backup/retention policies and never declare deletion complete without proof.

## 25. Common Testing Mistakes

| Flawed Practice | Consequence | Fix |
|---|---|---|
| Testing only happy paths | Misses privilege/tenant bypasses | Negative integration and abuse tests |
| Using global admin for all tests | Fails to test least privilege | Scoped test identities |
| Mocking policy to always `ALLOW` | Distorts trust boundaries | Real policy integration tests |
| Running dependency scans alone | Misses logic flaws | Threat modeling + authz tests |
| Treating queues as trusted input | Forged payloads trigger confused deputy | Producer authn, schemas, worker re-checks |
| Checking only HTTP responses | Misses leaked data files | Inspect DB/object states |
| Skipping async workflows | Duplicate retries or post-response failures | End-to-end command/job tests |
| Skipping mixed-version schemas | Unsafe rollbacks | Producer/consumer compatibility matrix |
| Leaving outbound network unrestricted | SSRF/out-of-scope egress | Default-deny egress tests |
| Treating health 200 as security PASS | Blind to broken audits or stalled jobs | Synthetic probes and reconciliation |
| Testing a single tenant | Misses data isolation bugs | Cross-tenant fixtures |
| Rolling back via `latest` tag | Unpredictable artifact | Digest pinning and provenance |
| Leaving test objects/credentials behind | Widens attack surface | Cleanup and post-test verification |
| Using real production data in staging | Leaks PII | Synthetic data and minimization |
| Skipping broken pipeline tests and releasing | Zero safety evidence | `BLOCKED` status and firm release gates |
| Measuring latency only on successes | Hides false negatives | Track coverage + latency + error rates |

## 26. Evaluation Metrics

| Metric | Interpretation | Caveats |
|---|---|---|
| Security invariant coverage | Share of invariants backed by tests and evidence | Do not count raw test volume alone |
| Boundary test coverage | Share of new trust boundaries tested | Each edge needs positive and negative cases |
| Critical negative pass rate | Share of high-risk probes properly blocked | Separate `FAIL` from `BLOCKED` |
| Dependency risk backlog | Unresolved vulnerabilities/packages by risk | Factor context and SLAs |
| Tenant isolation violations | Out-of-scope data/metadata exposures | Measure non-API outputs too |
| Authorization false allows | Actions that should deny yet succeed | Critical signal |
| Event schema compatibility | Producers/consumers work across rollout window | Must run mixed-version tests |
| Audit completeness | Mutations/exports match accurate outcome events | Reconcile against independent sources |
| Recovery drill success | Rollbacks/isolation succeed without data corruption | Verify final state |
| Queue processing health | Latency, backlog, retries, dead-letter rates | Track p95/p99 and oldest job age |
| Object lifecycle correctness | Links, expiries, deletions/revocations hold | Include caches and copies |
| Test reproducibility | Repeatable against pinned artifacts/configs | Record digests and policy versions |

When reporting coverage, define the denominator as **defined invariants and trust boundaries**, not unit test count. A suite with hundreds of assertions that never tests cross-tenant reads still hides critical flaws.

## 27. Pre-Integration Component Review Checklist

### 27.1. Architecture and Threat Model

- [ ] Before/after diagrams mark all new trust boundaries.
- [ ] All new entry points, data flows, external processors, stores, and network paths are listed.
- [ ] Security invariants and risk owners are defined.
- [ ] Threat analysis and testable acceptance criteria exist.
- [ ] Blast radius of component compromise or failure is bounded.

### 27.2. Identity, Permissions, and Data

- [ ] Dedicated workload identity, clear token/secret lifecycle, and least privilege.
- [ ] AuthN/AuthZ checked across API, queue, worker, and data access layers.
- [ ] Cross-tenant, resource ownership, actor spoofing, and revoked-permission cases tested.
- [ ] DB roles, IAM, and object prefixes verified with negative tests.
- [ ] Input/schema/size limits and output allowlists verified.
- [ ] Data classification, privacy, retention, and deletion designed.
- [ ] Secrets, tokens, and excess sensitive data kept out of logs/files.

### 27.3. Compatibility and Operations

- [ ] API/event contracts versioned; mixed-version producer/consumer pairs tested.
- [ ] Queue retries, dedup, idempotency, cancellation, and dead-letter handling tested.
- [ ] Resource limits, timeouts, backpressure, rate limits, and egress policies explicit.
- [ ] Audits capture actor/executor/outcome; alerts cover critical faults.
- [ ] Fail-safe behavior tested for dependency or policy failures.
- [ ] Rollout/canary and safe rollback targets verified.
- [ ] Runbooks exist, with ability to isolate the component without breaking core systems.

### 27.4. Release Evidence

- [ ] Artifact digests, source/provenance, and scan results archived.
- [ ] Test runs bound to exact commits, configs, policies, and versions.
- [ ] `PASS`/`FAIL`/`BLOCKED`/`PARTIAL` states clearly distinguished.
- [ ] Critical findings fixed or covered by formal approved exceptions.
- [ ] Synthetic test artifacts cleaned up; no stray privileges or links remain.
- [ ] On-call alert owners and data recovery procedures confirmed.
- [ ] Post-canary monitoring runs long enough to catch delayed faults and side effects.

## 28. Exercises and Self-Check Questions

### Scenario A — New Worker Reads Wrong Tenant

The API checks user A's permissions, yet the worker reads a client-supplied `tenant_id` from the queue message using an all-access DB account. Happy-path tests with admin A pass.

**Task:** identify threatened invariants and propose three independent defensive layers.

**Hint:** tenant isolation, authorization, and least privilege. Verify scope at the API, verify provenance and current permissions at the worker, restrict privileges at the DB; add A→B negative tests and inspect generated objects.

### Scenario B — Queue Delivers Job Twice

The worker times out right after writing the report file; the queue redelivers the command, and the worker creates a second file and two download links.

**Task:** design idempotency and failure-injection tests.

**Hint:** stable command IDs, durable state tracking, idempotent outcomes, controlled object keys/cleanup, and crash tests between object write and job commit.

### Scenario C — Incompatible Rollback

New producer v3 emits a report job using a new schema. After rolling the worker back to v2, v2 ignores `resource_scope` and defaults to exporting everything.

**Task:** identify the design flaw and fix.

**Hint:** maintain compatibility matrices across rollback windows, reject/hold unknown versions, never default to broad scopes, keep patched builds, or roll forward when needed.

### Scenario D — New Component Uses Library with Advisory

Code passes all unit tests, yet a newly added dependency has a vulnerability advisory directly affecting input file parsing.

**Task:** add security gates and evaluate risk.

**Hint:** lockfiles/provenance, SCA, assess real exploitability in context, upgrade or swap dependency, pin artifacts, and run post-update regressions.

### Scenario E — Component Failures Go Undetected

The worker returns health 200 yet completes zero exports due to storage permission denials. Queue backlog grows for two hours with zero alerts.

**Task:** design readiness checks, signals, and synthetic end-to-end tests.

**Hint:** track job completions, error rates, queue age, retries, audit completeness, and permission failures; health cannot rely solely on process liveness.

### Scenario F — Report Link Stays Valid After Permission Revocation

Admin B loses access, yet an already-issued URL still downloads data. The system checked AuthZ only when generating the file.

**Task:** analyze capability tokens and data-lifecycle tests.

**Hint:** download gates or appropriate revocation mechanisms, short URL lifetimes, object permissions, post-revocation checks, and external-distribution tracking.

### Scenario G — Failing Component Starves Core System

The new job shares a DB connection pool with the login API. During large exports, login timeouts spike.

**Task:** propose isolation controls and acceptance criteria.

**Hint:** separate pools/quotas, concurrency/rate limits, backpressure, query time budgets, load/fault injection, and core API SLOs under component degradation.

### Scenario H — New Data Field Accidentally Exported

A developer adds `private_notes` to an ORM entity. The export worker serializes the whole object, leaking the field in files while legacy data tests keep passing.

**Task:** design regression checks against leakage during schema evolution.

**Hint:** explicit export schema allowlists, classification checks, negative fixtures with newly added sensitive fields, and inspecting actual exported file outputs.

## 29. Conclusion

**Security testing when adding new components** means preserving security commitments as a system evolves. Getting code merged and happy paths working is just the starting line. Evaluate every new component by its new privileges, new data paths, new trust boundaries, new dependencies, and recovery impact.

An effective process begins with **security invariants and threat modeling**, translates them into security contracts, negative tests, integration/end-to-end checks, failure injection, and release evidence—tied to exact artifacts, configs, policies, and data versions. When a new integration misfires, the system must isolate, halt, or revert in ways that protect data and access controls.

True **secure evolvability** is measured not by how fast components are added, but by how reliably you **extend capabilities while continually proving security boundaries still hold**. That is the foundation for controlled architectural change, smaller attack surfaces, and durable safety across development cycles.
