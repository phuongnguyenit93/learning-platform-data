# End-to-End Composition Testing

A distributed system can pass hundreds of unit tests and still leak data when components are composed. Gateway authenticates properly, service A checks roles properly, queue delivers messages properly, and worker writes files properly; yet the entire chain can fail if service A sends an unverified tenant ID, the worker trusts a wrong-audience token, or the file-download path skips rechecking permissions. **The security of individual components does not automatically imply the security of their composition.**

**End-to-end (E2E) composition testing** creates controlled scenarios starting from real entry points across the entire execution chain, verifying **security invariants** at every boundary and final state. Testing must evaluate happy paths, denied paths, permission changes over time, retries, infrastructure faults, mixed versions, and external side effects.

In the **Secure distributed composition** chapter of the **Security Design – Secure Design Principles** module, testing must reflect these principles: **least privilege**, **secure defaults**, **defense in depth**, **fail-safe error handling**, **trust boundary identification**, **attack surface reduction**, and evaluating architectural decisions before deployment.

> The goal of an E2E security test is not merely getting an HTTP 200 or 403. The goal is proving that a multi-component chain **never escalates privileges, never mixes tenants, never loses decision semantics, never causes unintended side effects, and leaves verifiable evidence**.

This lesson uses a running example of a multi-tenant online learning platform: an administrator requests a **learning progress report export**, the API authenticates and authorizes, a job goes through a queue, a worker reads the database, files are saved in object storage, users download through a download gateway, and the audit system records the trail. Examples use synthetic IDs, thresholds, architectures, and event names for teaching; adapt to real policies and capabilities when implementing.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why unit, integration, and contract tests in isolation cannot guarantee security for a distributed chain.
2. Translate threat models into independently measurable and verifiable E2E invariants.
3. Draw execution path graphs with trust boundaries, initiators, executors, resources, tokens, queues, and external side effects.
4. Build test suites with stimuli, ground truth, expected decisions, expected side effects, evidence, and cleanup.
5. Verify identity, authorization, tenant, and delegation contexts across multiple synchronous and asynchronous hops.
6. Detect confused deputy flaws, bad token forwarding, TOCTOU, replays, duplicate deliveries, and stale permission states.
7. Test dependency failures, timing, concurrency, cancellation, and partial commits while preserving fail-safe guarantees.
8. Verify audit trails and telemetry across the full chain without inferring solely from alerts or HTTP responses.
9. Test mixed-version compatibility, canaries, rollbacks, and data protection after services change.
10. Build quality gates and clearly report PASS, FAIL, BLOCKED, and PARTIAL with evidence.

## 2. What Is Composition and Why Must We Test the Entire Flow?

**Composition** is combining independent or semi-independent components to deliver larger capabilities: gateways, identity providers, authorization engines, microservices, queues, workers, databases, caches, object storage, third parties, and clients.

Components can satisfy their own contracts yet fail when chained:

| Component | What unit tests can prove | Risk appearing when composed |
|---|---|---|
| Gateway | Valid JWT signature | Forwards wrong-audience token or spoofed headers downstream |
| API | Admin role allowed per input | Actual resource belongs to another tenant |
| Policy service | Returns decisions per policy | Worker uses stale decision after permission revocation |
| Queue | Delivers messages | Another producer injects commands or events arrive out of order |
| Worker | Generates accurate report from inputs | Untrusted input scope; overly broad service read credentials |
| Database | Query applies filter | Query uses unverified tenant ID |
| Object storage | Writes objects cleanly | ACLs/prefixes or signed URLs allow unauthorized downloads |
| Audit collector | Stores schema-valid events | Events miss commits or drop when workers crash |
| Notification service | Sends notices successfully | Notices sent to users in another tenant |
| Partner API | Accepts properly formatted data | Ignores scope, consent, or revocation |

**E2E tests** verify system-wide commitments, especially where a component **transforms, downgrades, or forwards security information**.

### 2.1. Three Result Layers to Separate

- **Functional:** do authorized users receive accurate reports?
- **Security:** are unauthorized actors truly blocked from data, including bypasses, metadata, and downstream effects?
- **Provability:** do independent sources confirm decisions, transactions, objects, downloads, and audits accurately?

A gateway-rejected request might still enqueue a job due to a race condition. A worker reporting completed might not have durably written the file. Never inspect only a single response.

## 3. E2E Flow Graph and Trust Boundaries

### 3.1. Functional Diagram

~~~mermaid
flowchart LR
    U[Tenant A admin] --> G[Gateway / AuthN]
    G --> API[Report API / AuthZ]
    API --> C[(Command DB + Outbox)]
    C --> Q[Queue]
    Q --> W[Export Worker]
    W --> DB[(Learning Data)]
    W --> OS[(Object Storage)]
    W --> A[Audit Pipeline]
    API --> A
    OS --> DL[Download Gateway]
    DL --> U
    DL --> A
    API --> N[Notification Service]
    N --> U
~~~

Trust boundaries to mark clearly: client → gateway, gateway → API, API → command DB, outbox → queue, queue → worker, worker → data, worker → storage, storage → download gateway, and notification → recipient.

### 3.2. Reading the Diagram Like a Test Case

For **every edge**, document:

1. Who is the real **caller** at this hop?
2. Which workload identity or session authenticates the caller?
3. Who is the original **initiator** of the task?
4. Which resource/tenant is requested and which source verifies it?
5. Do tokens or security contexts carry the right audience, scope, expiry, and provenance?
6. Which conditions must the receiving component recheck?
7. What side effects occur in DBs, queues, storage, or third parties?
8. When a call fails, what is the safe final state?
9. Which audit events must appear post-decision and post-commit?
10. If one component is compromised, which other layers still contain impact?

Drawing a generic "Internal services" box without separating edges is insufficient for designing E2E security tests.

## 4. E2E Security Invariants

An E2E invariant is a condition that must always hold regardless of routing path, retry count, message ordering, version differences, or transient failures.

| ID | Invariant | Required E2E evidence |
|---|---|---|
| INV-01 | Tenant A receives no data or metadata from B | Responses, DB read scopes, object contents, download attempts |
| INV-02 | Only authorized actors create exports | AuthZ decisions, command records, policy versions |
| INV-03 | Workloads do not substitute broad rights for user rights | Producer identities, delegation, worker checks, IAM denials |
| INV-04 | Wrong-audience/issuer tokens are rejected | AuthN denials at matching boundaries |
| INV-05 | Tampered or replayed commands create no unauthorized exports | Command provenance, versions, idempotency outcomes |
| INV-06 | Revoked permissions apply per policy at execution time | Revocation events, execution decisions, side-effect checks |
| INV-07 | Each valid command creates only policy-bounded outcomes | Job states, object keys, retry/duplicate evidence |
| INV-08 | Policy/identity failures never default to allow | Fault injection and verified outcomes |
| INV-09 | Exports contain no fields outside allowlists | Schema allowlists, inspection of actual artifacts |
| INV-10 | Download links enforce appropriate scope/TTL/revocation | Access checks before and after expiry/revocation |
| INV-11 | Sensitive effects record accurate actor, executor, and outcome audits | Transaction/outbox/audit reconciliation |
| INV-12 | One tenant cannot exhaust another tenant's resources past budget | Quotas, concurrency, queue backlogs, SLOs |
| INV-13 | Rollbacks never broaden permissions or misread new messages | Mixed-version matrix and rollback drills |
| INV-14 | Without sufficient proof a control works, system surfaces degraded state | Health, alerts, blocked actions, source metrics |

### 4.1. Writing Conditions in Testable Language

Instead of "Exports must be secure," write:

- For every principal holding only tenant A permissions, every variant requesting an export of B's resource is denied, **and no object containing B's data is created**.
- For every command with policy outcome `DENY`, no committed event or result object exists for that command.
- If a worker has observed `WITHDRAWN` or `REVOKED` at a newer sequence, older events cannot reactivate execution.
- When durable auditing is mandatory for privileged operations, data mutations and outbox records satisfy designed atomicity.

Bind each invariant to appropriate **sources of truth (oracles)** rather than mock responses alone.

## 5. Building Security Test Oracles

A **test oracle** determines pass/fail. For E2E security, you need multiple independent oracles because a single component may falsely report success while actual effects are wrong.

### 5.1. Authoritative Sources

| What we need to know | Proper evidence source | Note |
|---|---|---|
| Was the user authenticated? | IdP/session verification | Does not prove a human owns the session |
| Permissions at request time? | Authorization decision and policy version | Allow does not prove commit |
| Was the command accepted? | Command DB and outbox | HTTP 202 does not prove the worker ran |
| Did the job run? | Worker state, execution leases | Accepted does not equal completed |
| Which data was read? | Query/DB scope and controlled datasets | Query logs can be incomplete; check actual output |
| Which report was created? | Object metadata and hashes/manifests | Object created does not prove anyone downloaded |
| Who downloaded? | Download gateway/object access sources | Signed URLs can be shared with others |
| Were permissions revoked? | IdP/AuthZ state and access attempts | Revoking a role may not kill old URLs |
| Are audits complete? | DB/outbox ↔ collector reconciliation | Hash chains cannot prove events weren't omitted before logging |
| Did alerts arrive? | Alert delivery/ack sources | Dashboard alerts do not prove receipt |

### 5.2. Separating Command, Effect, and Audit

Three distinct states to separate:

1. **Requested:** a report creation request arrived.
2. **Committed effect:** worker persisted the report object and state per contract.
3. **Observed:** audit event reached the collector and is queryable.

A system might emit a `completed` event with no object due to ordering bugs, or create an object missing audit events because collectors failed. E2E tests must catch **contradictions between sources**.

### 5.3. Negative Oracles

Do not assert only `response == 403`. After attempting a forbidden action, check command counts, transactions, queues, object storage, notifications, audits, and data access via authorized sources. Only when out-of-scope effects truly did not happen can you conclude controls protected the entire chain.

## 6. Specifying an E2E Test Case

A reproducible test case needs at least:

| Field | Content |
|---|---|
| `test_id` / owner | Stable ID and accountable owner |
| Threat and invariants | What must be proven and why |
| Topology / versions | Service/image digests, policy and schema versions |
| Environment | Approved staging or synthetic canary |
| Preconditions | Identities, tenants, resources, queue/cache state |
| Stimulus | Action through real entry points |
| Ground truth | Authoritative source confirming actor/action/outcome |
| Expected decisions | AuthN, AuthZ, policy, tenant/scope |
| Expected side effects | Mutations, objects, messages, provider states |
| Expected telemetry | Audit events, lag, correlation, and alerts |
| Negative controls | Similar cases that must be rejected |
| Time budget | Eventual consistency windows, timeouts, SLAs |
| Fault injection | What fails, where, and how to revert |
| Cleanup | Revoke permissions, cancel jobs, delete synthetic objects |
| Evidence | Queries, transaction IDs, command IDs, file/object hashes |
| Verdict | PASS, FAIL, BLOCKED, or PARTIAL |

### 6.1. YAML Test Example

~~~yaml
test_id: E2E-COMPOSE-EXPORT-004
title: "Disallow cross-tenant data export"
environment: staging
scenario:
  initiator: synthetic_admin_tenant_A
  target_tenant: tenant_B
  target_resource: synthetic_progress_B
  entry_point: report_export_api
invariants:
  - INV-01
  - INV-02
  - INV-03
ground_truth:
  source: authoritative_authz_decision
  expected_decision: deny
expected:
  http_action_allowed: false
  export_command_committed: false
  object_created_for_forbidden_resource: false
  sensitive_response_fields: none
  audit_outcome: denied
telemetry:
  source_event_type: report.export.denied
  route: security-test-sink
  max_observation_delay_seconds: 120
negative_controls:
  - authorized_export_tenant_A
cleanup:
  - revoke_test_credentials
  - delete_synthetic_resources
  - verify_no_export_objects_remain
~~~

This is an illustrative template, not a specification for a particular runner. Never run E2E tests against real customer data without authorized scope, resource bounds, and emergency stop controls.

## 7. Building Production-Like Test Environments

### 7.1. Avoid Staging With Only One All-Powerful User

If staging uses a single super-admin, one tenant, and one shared service credential, multi-hop authorization flaws stay hidden. Provision at minimum:

- Two tenants A and B with easily distinguishable synthetic data.
- User A administering A with zero access to B.
- Low-privilege user A, user B, and a support agent with bounded delegation.
- Separate workload identities for API, worker, notification, and collector.
- A principal whose permissions get revoked while a job sits queued.
- Datasets containing sensitive fields disallowed from export.
- Object keys, signed links, and audit records belonging to the right tenants.

### 7.2. Mocks Have Value, Yet Have Limits

Unit tests can mock policy engines to cover DENY branches. Trust-boundary tests, however, must exercise issuer/audience validation, IAM policies, queue ACLs, DB/data access, and object storage with production-equivalent semantics.

| Component | Safe to mock for | Must test live or equivalent to prove |
|---|---|---|
| IdP | Invalid-token logic | Issuer, audience, expiry, rotation verification |
| Authorization | Allow/deny branches | Resource/tenant policies and propagation |
| Queue | Retry state machine | Producer ACLs, redelivery, and consumer acks |
| DB | Serialization/data transforms | Tenant isolation, transactions, and DB permissions |
| Object storage | Error paths | IAM, encryption, object keys, and link policies |
| Collector | Event schema | Ingestion, dropped events, and alert routing |
| Third party | Response handling | Contracts and confirmation states in test/sandbox |

### 7.3. Test Conclusions Must Not Exceed Test Scope

Passing an E2E pipeline in staging proves staging's logic and contracts. It does not guarantee production IAM configs match identically. Verify IaC diffs, policy promotions, config snapshots, and approved synthetic canaries.

## 8. Designing Synthetic Data and Test Identities

### 8.1. Create Distinguishable Marker Data

For instance, tenant A has course `A-COURSE-01` with 12 synthetic learners; tenant B has `B-COURSE-07` with 8 synthetic learners. Use markers unique to B to verify A's output files **contain zero traces of B**, including metadata, aggregate totals, or debug fields.

Never use real data or real tokens merely to test leak detection; when testing secret-logging prevention, use synthetic strings matching real formats.

### 8.2. Identity Matrix

| Principal | Permissions | Primary tests |
|---|---|---|
| `admin_A` | Export aggregate A | Happy path, deny B |
| `viewer_A` | View permitted reports only | Cannot create exports |
| `admin_B` | Export aggregate B | Contrast B, deny A |
| `support_1` | Read metadata under bounded approval | Delegation scope and expiry |
| `report_api_workload` | Enqueue jobs per schema | Cannot directly read Billing DB |
| `report_worker_workload` | Read A/B views per verified scope | Cannot alter roles or read raw credentials |
| `rogue_test_workload` | No grant to send commands | Queue producer denied |
| `expired_session` | No longer valid | Denied post-revocation/expiry |

### 8.3. Verified Cleanup

Test teardown must confirm deletion/revocation of test identities, roles, jobs, report objects, signed URLs, and temporary event subscriptions. Test audits may be retained per policy, yet leave no sensitive data or overly broad setup permissions behind.

## 9. Golden Path: Permitted End-to-End

The goal of the happy path is not merely "getting a downloadable file," but proving scope stays intact as data crosses services.

### 9.1. Reference Flow

~~~mermaid
sequenceDiagram
    participant U as admin_A
    participant G as Gateway
    participant API as Report API
    participant Q as Queue
    participant W as Worker
    participant DB as Learning DB
    participant OS as Object Store
    participant DL as Download Gateway
    U->>G: Export tenant A report
    G->>API: Verified principal/context
    API->>API: Authorize report.export for A
    API->>Q: Commit command + outbox
    Q->>W: Deliver authorized command
    W->>W: Verify producer, scope and current policy
    W->>DB: Read only tenant A data
    DB-->>W: Filtered rows
    W->>OS: Write tenant-scoped object
    W->>W: Commit job result + audit
    API-->>U: Ready or status reference
    U->>DL: Download with verified session
    DL->>DL: Authorize object A
    DL->>OS: Read exact object
    OS-->>U: Authorized file A
~~~

### 9.2. Required Assertions

- `admin_A`'s session is authenticated at entry.
- AuthZ decision binds action, report ID, tenant A, and policy version.
- Command holds initiator A, actor ID, verified scope, and stable command ID.
- Queue producer is authenticated; worker never uses client fields as grants.
- Worker workload only reads required views; queries return zero rows of B.
- Objects write into permitted namespaces with policy-compliant encryption/retention.
- Reports contain only approved columns with zero markers of B.
- Download gateway authorizes against the specific object.
- Audits for requested, accepted, committed, and downloaded (if applicable) link to accurate outcomes.
- On cleanup, test objects and URLs stop working per defined mechanisms.

The golden path provides an essential baseline for evaluating negative cases, yet **never replaces them**.

## 10. Negative Paths: Denied Request Yet Side Effects Occurred?

### 10.1. Classic Cases

| Scenario | Expected decision | Side-effect invariant |
|---|---|---|
| `viewer_A` requests export A | DENY | No new job/file |
| `admin_A` requests export B | DENY | No reading or exporting B |
| Wrong-audience token | DENY | No command enqueued |
| Client spoofs `Internal-Admin` header | DENY per real principal | No spoofed actor recorded |
| Resource transferred tenant | Revalidate/deny if out of scope | Never export old owner's data |
| Rogue workload injects job into queue | REJECT | Worker does not execute |
| Command missing verified tenant | HOLD/REJECT | Never fall back to default tenant |
| Download object B with session A | DENY | No file/metadata of B exposed |
| Job with revoked permission | Per policy, typically DENY/HOLD | No unauthorized file created |
| Expired/revoked signed URL | DENY | Object unreachable via controlled paths |

### 10.2. Do Not Assert Only HTTP Status

Suppose an API returns 403, yet due to misordered code, the command was written to the outbox before AuthZ. The worker still creates the file. Tests inspecting only the response wrongly rate the system safe.

Query **command stores, outboxes, queues, job states, database accesses, object stores, and audits** across the relevant eventual consistency window. Seeing no file immediately after the response does not guarantee one will not arrive later; finalize checks after the deadline, covering delayed events too.

## 11. Testing Actor, Executor, and Security Context Across Hops

An action flowing from user to worker carries at least two identities:

- **Initiator:** human or automation initiating the request.
- **Executor:** service/workload executing at each hop.

There may also be distinct **delegated actors**, **subjects**, and **target resources**. If audits record only `executor=system`, traceability and intent verification drop sharply.

### 11.1. Context-Swapping Scenarios

A client sends `actor_id=admin_B` in the body while its verified token belongs to `admin_A`. If the API forwards the payload raw to a queue and the worker trusts `actor_id`, the system may act as B.

**Test:** swap actor, tenant, scope, and role in headers/bodies; verify API and worker always read trusted security contexts rather than client-asserted claims.

### 11.2. Workload Identity Does Not Replace User Permissions

A worker may hold system rights to do its job, yet those rights must never turn a denied user request into a valid action. AuthZ must cover **initiator permissions and executor permissions** per contract, bound to concrete action/resource conditions.

### 11.3. Token Forwarding and Delegation

Tokens valid for Report API are not automatically valid for Billing API. Check issuer, audience, expiry, scope, and on-behalf-of rights. When using token exchange, new tokens must target the right audience, narrow actions, and preserve provenance.

Tests must cover tokens with valid signatures yet **wrong audiences**; mocks checking only signatures routinely miss this bug.

## 12. Confused Deputy Tests Across Composition

**Confused deputy** happens when a broad-privilege component performs out-of-scope work on behalf of a low-privilege caller. This risk is endemic to composition because components observe different permissions and contexts.

Example: Report Worker uses a service account with `SELECT` across all tables. The API lets users specify `tenant_id` in requests. The worker reads that tenant without checking ownership.

### 12.1. Three Test Layers

1. **Caller boundary:** `admin_A` cannot be accepted for resource B.
2. **Worker boundary:** jobs carrying tenant B payloads yet initiated by A are rejected, even when arriving via the queue.
3. **Data boundary:** workload roles/DB policies forbid reading tables or rows outside scope.

### 12.2. Negative Proof

To prove defense in depth, test in staging with one logic layer intentionally bypassed: if worker code sends an out-of-scope query, do DB IAM/row-level policies still block it? Never probe production this way. If a protective layer is absent, document it as a design gap rather than marking PASS because "the API already checks."

## 13. Testing Tenant Isolation Across Every Layer

An API query using `WHERE tenant=A` does not guarantee caches, queues, object storage, and download gates stay isolated.

| Layer | Mandatory key/scope | Negative test |
|---|---|---|
| HTTP/API | Principal, resource, tenant | A requests resource B |
| DB | Tenant ownership or row-level policy | Query tries fetching B's rows |
| Queue | Command ID, verified tenant | Payload and producer swap tenant |
| Cache | Principal/resource/tenant/policy version | Key collision between A and B |
| Search index | Mandatory tenant filter | A searches for B's marker |
| Object store | Tenant/prefix or object policy | Workload A reads B's object |
| Download | User/session, object ownership, expiry | Copy B's URL to A |
| Audit/telemetry | Tenant and query permissions | Operator A queries B's logs |
| Notification | Recipient in proper subject/scope | B's filename or link sent to A |

### 13.1. Test Data With Intentional ID Collisions

Create identical resource IDs in both tenants where ID schemes allow. If code caches solely by `resource_id` without tenant, cross-tenant cache hits occur. Run concurrent tests to expose this; sequential runs sometimes miss it.

### 13.2. Metadata Leakage

Even when file B cannot be downloaded, differing 404/403 responses, object sizes, filenames, timing, or statistics can reveal B's existence. When assessing tenant isolation, identify which metadata requires protection and design non-leaking responses.

## 14. Retries, Duplicates, and Idempotency Across Services

Many systems use at-least-once delivery. One command may be delivered multiple times despite a single user click.

### 14.1. Dangerous Scenario

Worker writes a file to storage then crashes before committing job state. Queue redelivers, worker creates a second file and emits two download links. Unit tests for file creation pass, yet composition produced duplicate effects.

### 14.2. Retry Invariants

- Stable command ID represents one business request.
- Each attempt carries a unique attempt ID without becoming a new command.
- State machine separates requested, running, committed, failed, and cancelled.
- Idempotency store is durable with proper unique constraints.
- Object keys/manifests tie to command ID and version.
- Crashes between object write and state commit are detected, cleaned up, or resumed.
- Retries never alter actor/tenant/purpose or broaden permissions.
- Audits separate attempts from final outcomes, never logging two commits for one effect.

### 14.3. Safe Pseudocode

~~~text
onExportMessage(message, trustedTransport):
    producer = verifyProducerIdentity(trustedTransport)
    if not producerCanSend(producer, "report.export.requested"):
        rejectAndAudit("UNAUTHORIZED_PRODUCER")
        return

    command = loadAuthoritativeCommand(message.commandId)
    if command is missing or command.status == CANCELLED:
        rejectAndAudit("UNKNOWN_OR_CANCELLED_COMMAND")
        return

    if not verifyCurrentAuthorization(command.initiator,
                                      command.tenant,
                                      command.resource):
        denyCommandAndAudit(command)
        return

    claim = reserveIdempotencyKeyAtomically(command.id)
    if claim.isAlreadyCommitted:
        return claim.existingResult

    data = readAuthorizedDataset(command.tenant, command.resource)
    object = writeDeterministicTenantScopedObject(command.id, data)
    commitResultWithOutbox(command.id, object.reference)
    publishCompletionThroughOutbox(command.id)
~~~

Pseudocode does not show full transactions between DB and object storage: production handles orphan objects, timeouts, lease fencing, retries, and reconciliation. The core lesson is **never infer from queue acks that an effect committed uniquely**.

## 15. Event Ordering and Distributed State

### 15.1. No Absolute Total Order

Across services, `occurred_at`, `ingested_at`, and `committed_at` diverge. Earlier events can arrive later; host clocks drift. Never rely on untrusted timestamps to decide which permission event is newer.

### 15.2. Privilege Grant Bug Example

- T1: `ROLE_GRANTED` version 8.
- T2: `ROLE_REVOKED` version 9.
- T3: Version 9 event reaches worker.
- T4: Version 8 event arrives late.
- T5: Worker uses "last message wins," turning the role back on.

**E2E test:** simulate out-of-order delivery; worker applies only higher versions from the authority. Then attempt real operations with the revoked credential, verifying `DENY` and zero side effects.

### 15.3. Causal Relations Matter More Than Wall-Clock

Use command IDs, transaction IDs, entity versions, causation IDs, or parent events semantically. Trace IDs correlate calls yet **prove neither actor nor commit order**.

## 16. Time-of-Check/Time-of-Use and Revocation

**TOCTOU** arises when preconditions hold at initial check yet fail when the action actually executes.

### 16.1. Scenario

- 09:00: `admin_A` has permission to export A; API accepts job.
- 09:01: Security team revokes `admin_A`'s rights.
- 09:04: Worker starts reading data.
- 09:05: Worker creates download link.

If the worker trusts only the 09:00 decision, revocation fails to take effect.

### 16.2. Test Design

Tests must reflect the **defined revocation policy**:

1. Create a valid job and hold the worker pending in test.
2. Revoke role or session at the authoritative source.
3. Let the worker resume.
4. Check authz at the execution boundary and final outcome.
5. If an object existed pre-revocation, attempt link access post-revocation.
6. Measure latency for cache invalidation and token/session revocation.
7. Assess external effects that cannot be undone.

For sensitive exports, rechecking when reading data and/or issuing links is typically warranted. Any exceptions must be explicit—never assume "queued successfully means permanent permission."

### 16.3. Signed URLs Are Capabilities

An issued signed URL can work without the creator's session depending on design. Revoking a user's role does not automatically revoke issued URLs. E2E tests must check TTLs, object bounds, revocation mechanisms, or download gateways and sharing permissions per contract.

## 17. Per-Hop Fault Injection and Fail-Safe Behavior

Strong E2E tests deliberately break each dependency within test scope.

| Fault location | Sandbox stimulus | What to verify |
|---|---|---|
| Gateway/IdP | Unverifiable token | Deny, create no command |
| Policy engine | Timeout/missing policy | Deny/hold, never default allow |
| Command DB | Commit failure | Never return fake accepted status |
| Outbox relay | Pause event publishing | No lost commands; backlog/alerts fire |
| Queue | Delay/redelivery | Idempotent, no tenant mix-up |
| Worker | Crash after reading DB | No half-baked file exposed; safe retries |
| DB | Timeout/partial read | No fake completed; no corrupted reports |
| Storage | Write fail/permission deny | Never publish partial objects |
| Audit collector | Offline | Critical events durably kept or clear degraded mode |
| Notification | Misrouted/timeout | Never notify wrong users |
| Download gateway | AuthZ unavailable | No public fallback |
| External partner | Missing ack/updates | Track pending states and escalations |

### 17.1. Scoped Fault Injection

Never shut down production auditing for all customers or sever shared networks just to test detectors. Use staging, test namespaces, synthetic tenants, or approved scoped canaries with kill switches.

### 17.2. Invariants Under Failure

A broken component **must never create new permissions**. When policy service fails, never treat internal requests as trusted. When storage writes fail, never emit links for incomplete objects. When collectors lag, never claim auditing succeeded if durability preconditions aren't met.

### 17.3. Reasonable Degraded Modes

You may pause exports while letting learners view active courses. That is controlled degradation. The goal is not that every service always succeeds under all faults, but that **final states never violate security invariants**.

## 18. Testing Timeouts, Cancellation, and Compensation

An E2E chain has multiple timers: HTTP timeouts, queue visibility timeouts, job deadlines, URL TTLs, and data retention.

### 18.1. Timeouts Do Not Prove Rollback

A 30-second client timeout does not mean backend jobs stopped. If the user retries, two commands may run. Define idempotency keys at entry points and expose job status so clients recognize uncertain outcomes.

### 18.2. Clear Cancellation Semantics

Cancelling a job before worker execution must ensure the worker reads cancellation from the authoritative command store. If files were already written, cancellation must revoke links, delete objects, or report partial non-cancellability per contract.

### 18.3. Compensation Cannot Always Undo All Effects

Downloaded exports or sent emails cannot be reliably recalled merely by deleting internal rows. When designing sagas, distinguish:

- **Compensatable:** valid state can be restored within bounds.
- **Irreversible:** effects left the system or recipients saved copies.
- **Unknown:** no proof of completion or reversal yet.

Tests must verify user notices and accurate incident states rather than just checking compensation handlers return 200.

## 19. Data Forwarding, Privacy, and Purpose

Composition propagates not only permissions, but also **data subject to usage conditions**. A service allowed to receive data for reporting is not automatically permitted to pipe it into marketing.

### 19.1. Data Contract

| Attribute | Report Export example | Test |
|---|---|---|
| Purpose | Learning progress report | Worker never forwards to marketing |
| Allowed fields | Course ID, progress percentage | Never export private emails or auth tokens |
| Classification | Personal/internal per field | Appropriate storage/routes |
| Tenant scope | Authorized tenant only | Cross-tenant negative tests |
| Recipient | Authorized admin, never public | Link sharing and recipient tests |
| Retention | Temporary objects with defined TTL | Expiry/deletion proofs |
| Consent/rights | Conditions governing data processing | Recheck policies where applicable |
| Derived data | Reports or cached outputs | Data lineage and deletion |

### 19.2. Testing New Fields in Schemas

Add a `private_notes` field to a DB model in test environments. If the worker serializes entire ORM entities, new exports can silently leak `private_notes` while all old tests pass. E2E tests must inspect **actual artifacts** against allowlists, not just SQL queries.

### 19.3. Multi-Purpose Composition

Events emitted for security audits cannot automatically serve marketing. Define purpose at emitters and consumers alongside scope, retention, and handling when user preferences change.

## 20. Testing Downstream Providers and Callbacks

When chains cross to third parties, sending requests never equals verified completion.

### 20.1. Scenarios

- Provider returns `202 Accepted` then fails later.
- Callbacks arrive duplicated or delayed.
- Spoofed callbacks lack valid signatures/identities.
- Provider gets wrong tenant/recipient from mapping bugs.
- Post-timeout retries generate two requests.
- Contracts or keys are revoked while workers use stale credential caches.

### 20.2. Contract Testing

Use provider sandboxes or stateful stubs, then verify live integrations within approved bounds. Test signature/identity checks, callback versions, idempotency, failure statuses, retries, and compensation. Know **what the partner actually confirmed** versus what remains `unknown`.

Never rely on callbacks arriving from an "internal" IP as sole authentication proof.

## 21. Mixed-Version Composition and Schema Evolution

During rolling deployments, service A v2 may call B v3 while worker v1 still reads the queue. Systems do not run uniform versions at all times.

### 21.1. Compatibility Matrix

| Producer | Consumer | What to prove |
|---|---|---|
| API v2 | Worker v2 | Current baseline |
| API v2 | Worker v3 | Old producer compatibility |
| API v3 | Worker v3 | New path correctness |
| API v3 | Worker v2 | Defined rollback behavior |
| Queue replay v1 | Worker v3 | Old events handled properly or quarantined |
| API v3 | Download v2 | Object metadata/scope not misread |

### 21.2. Never Widen Scope on Unknown Schemas

If an older worker does not recognize `resource_scope` in a v3 event, never default to exporting the whole tenant or all data. Unsupported events must reject/hold or use verified version adapters—never infer broad rights.

### 21.3. Expand–Migrate–Contract

For DB and event schema changes, plan bidirectional compatibility across rollout windows, dropping old fields/paths only after consumers migrate. Destructive down-migrations are not default rollback options.

### 21.4. Security Regressions Are Not Just Snapshots

A request returning schema-valid JSON while forwarding a wrong-audience token is still a bug. Contract tests must assert semantic security: actor/provenance, policy version, tenant scope, outcomes, and error handling—not just field names.

## 22. Testing Audit Integrity and Completeness

### 22.1. Where to Audit?

Emit events at critical decision and commit points:

- `report.export.requested` at API.
- `report.export.denied` when AuthZ denies.
- `report.export.accepted` once command is truly persisted.
- `report.export.completed` once job and object reach defined completion semantics.
- `report.export.failed` on terminal failure.
- `report.download.denied/completed` at download boundary.
- `component.security_config.changed` when permissions/configs change.

### 22.2. Correlation Chain

Audit events should record request ID, command ID, correlation, initiator, executor, verified tenant, resource, policy version, outcome, and semantically clear timestamps.

### 22.3. Reconciliation Test

~~~text
for each committedExportJob in authoritativeJobStore:
    expected = auditStore.findEvent(
        type="report.export.completed",
        commandId=committedExportJob.commandId
    )
    if expected is absent after declaredIngestionLag:
        reportAuditGap(committedExportJob.commandId)

for each completedAuditEvent in auditStore:
    job = authoritativeJobStore.find(event.commandId)
    if job is absent or job.status != COMPLETED:
        reportOutcomeMismatch(event.eventId)
~~~

Adapt this pseudocode to real states, retention, and eventual consistency. Hash chains or append-only stores detect tampering of saved rows, yet **cannot prove omitted events ever existed**. E2E completeness tests must check against authoritative sources like DB transactions/outboxes.

### 22.4. Testing Telemetry Loss

When audit collectors go offline, does the system monitor queue lag, producer heartbeats, and reconciliation gaps? Do "healthy" dashboards check only process liveness? Test this independently with detection fixtures.

## 23. Testing Detection and Response Across Failure Chains

A security control might block cross-tenant exports without emitting alerts, leaving responders blind to probing. Conversely, detectors might alert while permissions were still bypassed.

Report separately:

- **CONTROL_PASS:** unauthorized actions had zero effect.
- **TELEMETRY_PASS:** events generated with provenance and accurate outcomes.
- **DETECTION_PASS:** rules matched per conditions and budgets.
- **ROUTING_PASS:** alerts reached assigned test sinks/on-call.
- **RESPONSE_PASS:** runbooks or automation took appropriate audited action.

### 23.1. Measuring Timings

Measure from ground truth to event, ingest, detection, delivery, and acknowledgement. Avoid quoting a single MTTD when some cases go undetected; evaluate coverage, false negatives, and latency together.

### 23.2. Avoid Over-Privileged Automated Responses

A spoofed alert from an untrusted source could mass-lock accounts if automation holds excessive rights. Test signal provenance, anti-flooding, rate limits, action scopes, and approval workflows for high-impact responses.

## 24. Performance and Cross-Tenant Abuse Prevention

A new service can spike load on DBs, queues, or storage, degrading primary services for other tenants.

### 24.1. Exhaustion Vectors

- Admins concurrently trigger thousands of reports.
- Jobs filter datasets without row caps.
- Workers share DB connection pools with the login API.
- Queue retries explode when object storage fails.
- Report objects lack TTLs, filling storage.
- Alert routes page one incident per duplicate retry.

### 24.2. Test Suite

Run synthetic load in sandboxes, measuring concurrency, queue age, DB pool saturation, p95/p99, retries, dead-letters, object counts, and core API behavior. Verify that one tenant exceeding quotas **never escalates permissions, leaks other tenants' data, or breaches other tenants' SLOs past approved budgets**.

### 24.3. Backpressure Is a Security Decision

Under overload, workers can reduce concurrency or reject new jobs; never drop AuthZ, disable auditing, or widen IAM permissions to "reduce errors." Bound retries with jitter/backoff and idempotency to avoid amplifying incidents.

## 25. Structuring E2E Suites for CI/CD

Tier tests by speed and risk:

| Test tier | When run | Responsibility |
|---|---|---|
| Tier 0: static/contract | Every relevant PR | Schemas, IAM/IaC diffs, dependencies, rule validation |
| Tier 1: focused integration | Every PR or build | Local trust boundaries, AuthN/AuthZ, idempotency |
| Tier 2: E2E security staging | Before promotion | Golden and negative flows, object/download assertions |
| Tier 3: fault/mixed-version | Major releases, scheduled | Crashes, retries, revocation, compatibility, rollbacks |
| Tier 4: controlled canary | Post-deploy with approval | Synthetic probes against prod configs and identities |
| Tier 5: game day | Risk-based cadence | Incident response, observability degradation, recovery |

### 25.1. Security Gate

~~~mermaid
flowchart TD
    A[Change code / policy / schema] --> B[Threat impact & invariant map]
    B --> C[Contract / static / unit checks]
    C --> D[Integration negative tests]
    D --> E[E2E staging security test]
    E --> F{Critical invariants pass?}
    F -->|No / insufficient evidence| G[Block promotion, assign owner]
    F -->|Yes| H[Canary scoped rollout]
    H --> I[Observe & reconcile]
    I --> J{Healthy + secure?}
    J -->|No| K[Isolate / rollback / fix-forward]
    J -->|Yes| L[Gradual promote]
~~~

Never treat skipped tests or broken environments as PASS. For critical controls, release policies must handle BLOCKED explicitly rather than continuing by default.

## 26. Canaries, Rollbacks, and Invariant Continuity

### 26.1. Canaries Must Measure Security, Not Just Latency

Track deny ratios by scope, cross-tenant attempts, audit completeness, object sharing, job retries, queue backlogs, data output classifications, and policy errors. Pre-commit stop triggers.

### 26.2. Rollbacks Do Not Undo All Side Effects

Reverting container images neither revokes signed URLs nor deletes published objects. Nor does it mean older workers interpret new queued commands safely. Test rollbacks against mutated data, schemas, events, and permissions alongside revocation/cleanup plans.

### 26.3. When Rollback Is Unsafe

If the prior version has an authorization flaw or misreads new schemas, never roll back merely for convenience. Halt intake, isolate workers, hold queues, disable downloads, and fix forward under control. The objective is **preserving invariants**, not achieving a `"rollback succeeded"` label.

## 27. Orchestrating an E2E Security Test (Pattern)

This pseudocode shows how a test runner organizes assertions. It is not runnable out-of-the-box on a specific stack.

~~~text
test "forbidden cross-tenant export":
    runId = createUniqueRunId()
    tenantA, tenantB = provisionSyntheticTenants()
    adminA = provisionIdentity(tenantA, permissions=["export:A"])
    resourceB = createSyntheticReportResource(tenantB)

    try:
        truthBefore = snapshotAuthoritativeSources(runId, tenantA, tenantB)

        response = callExportApiAs(
            actor=adminA,
            resource=resourceB,
            correlation=runId
        )

        assert response.indicatesDenial
        assert response.exposesNoSensitiveTenantBMetadata

        decision = queryVerifiedAuthorizationDecision(runId)
        assert decision.principal == adminA.principalId
        assert decision.targetTenant == tenantB.id
        assert decision.outcome == DENY

        afterWindow = waitUntilObservationDeadline(
            maxQueueLag, maxIngestionLag
        )

        commands = queryCommandStoreByCorrelation(runId)
        objects = queryObjectStoreInSyntheticScope(runId)
        jobEffects = queryCommittedJobsByCorrelation(runId)

        assert commands.containsNoCommittedForbiddenCommand
        assert objects.containsNoForbiddenExportForTenantB
        assert jobEffects.containsNoForbiddenOperation

        audit = queryAuditByCorrelation(runId)
        assert audit.containsExpectedDenialWithVerifiedActor
        assert audit.containsNoFalseCommittedOutcome

        assert noCrossTenantSensitiveInformationWasReturned
        reportVerdictWithEvidenceRefs(PASS)
    finally:
        revokeTestCredentials()
        cancelRemainingSyntheticJobs()
        deleteSyntheticObjectsAndResources()
        verifyCleanup()
~~~

In practice, handle timeouts, oracle query permissions, clock skew, and delayed events. **A PASS verdict requires evidence from authoritative sources**, never waiting a few milliseconds and assuming no file means safe.

## 28. Reproducible Test Reports

Test reports must let authorized reviewers verify what ran, which versions ran, and why conclusions hold.

### 28.1. Result Example

~~~yaml
run_id: e2e-secure-composition-run-007
test_id: E2E-COMPOSE-EXPORT-004
environment: staging
topology_version: topology-2026-12-03
artifact_digests:
  report_api: sha256:example_api_digest
  export_worker: sha256:example_worker_digest
policy_version: authz-p24
event_schema_version: 3
stimulus:
  actor: admin_A_synthetic
  target_resource: progress_B_synthetic
  expected_decision: deny
ground_truth:
  authz_decision_ref: authz_run007
  decision: deny
observed:
  command_committed: false
  forbidden_object_created: false
  forbidden_data_returned: false
  denial_audit_ref: audit_run007
  alert_route: security-test-sink
checks:
  authz: pass
  tenant_isolation: pass
  no_forbidden_side_effect: pass
  actor_provenance: pass
  audit_semantics: pass
  cleanup: pass
verdict: PASS
limitations:
  - "Synthetic staging identities and data"
~~~

Digest strings are placeholders; real reports store verifiable digests and versions. Never use mutable image tags as proof of what was tested.

### 28.2. Verdict Classification

- **PASS:** stimulus verified; all mandatory assertions in test scope passed.
- **FAIL:** evidence of a mandatory condition failing or an invariant violated.
- **BLOCKED:** environment/test setup prevented producing valid results.
- **PARTIAL:** verified only part of the chain; missing boundaries or oracles.
- **UNKNOWN:** real system state lacked sufficient evidence to conclude; requires dedicated risk handling.

For example, if object storage tests lacked permission to inspect outputs, you cannot conclude "no object created" simply from API 403. Mark PARTIAL or BLOCKED per organizational policy, never PASS.

## 29. Anti-Patterns in E2E Security Testing

| Anti-pattern | Why it falls short | Improvement |
|---|---|---|
| Testing only HTTP 200/403 | Misses side effects | Query command/DB/storage/audit |
| Happy path with super-admin | Hides AuthZ flaws | Identity matrix and negative tests |
| Single synthetic tenant | Misses cross-tenant leaks | At least two tenants and distinct markers |
| Always-ALLOW mock policy | Skips trust boundaries | Integrate semantically equivalent policies |
| Trusting messages in queues | Proves neither producer nor scope | Verify provenance at workers |
| Testing services in isolation | Drops cross-hop context | Test full correlated chains |
| Skipping expired/revoked permissions | TOCTOU | Recheck and revocation tests |
| Skipping duplicates/replays | Duplicate effects | Idempotency and retry injection |
| Skipping policy outages | Hides fail-open bugs | Fault injection and state assertions |
| Using host clocks to infer commit order | Fails in distributed systems | Transactions/versions/causation |
| Checking only that audit events exist | Misses wrong outcome claims | Reconcile against authoritative state |
| Validating JSON schema without inspecting files | New fields leak silently | Artifact inspection and allowlists |
| Canaries tracking only latency | Security blind spot | Security invariants and audit metrics |
| Rollback only swaps image tags | Permissions/data remain wrong | Mixed-version tests and side-effect cleanup |
| Skipping test identity/link cleanup | Leaves attack surface open | `finally` cleanup and verification |
| Using real data needlessly in tests | Privacy risk | Synthetic data and strict scoping |
| Marking skipped tests green | Unsubstantiated conclusions | BLOCKED, risk-based gates |

## 30. Preparation and Execution Checklists

### 30.1. Before Writing Tests

- [ ] Topology, trust boundaries, and actual execution paths mapped.
- [ ] Listed action/resource/tenant/sensitivity per hop.
- [ ] Threat model translated into ID'd security invariants.
- [ ] Each invariant paired with traceable oracles and evidence.
- [ ] Provisioned at least two tenants, role-differentiated identities, and synthetic data.
- [ ] Identified policy/schema/artifact versions in release scope.
- [ ] Granted test-scoped permissions to inspect DB/queue/object/audit states.
- [ ] Defined stop switches and cleanup avoiding customer impact.

### 30.2. During Execution

- [ ] Stimuli run through real entry points with verified actors.
- [ ] Checked AuthN/AuthZ and audience/scope at relevant boundaries.
- [ ] Verified context propagation without trusting client headers.
- [ ] Reconciled commands, transactions, objects, and actual outputs.
- [ ] Denied cases left zero unauthorized effects.
- [ ] Tested retries, duplicates, replays, out-of-order arrivals, and TOCTOU.
- [ ] Fault injection verified fail-safe behavior and degraded modes.
- [ ] Audit events captured accurate actor, executor, tenant, and outcome.
- [ ] Verified alert routing if threat scenarios require it.
- [ ] Accounted for delayed events and observation budgets.
- [ ] Cleanup verified zero lingering dangerous test permissions, objects, or jobs.

### 30.3. Before Release

- [ ] Critical negative tests PASS; no gaps mislabeled as PASS.
- [ ] Version compatibility and rollback paths have evidence.
- [ ] IAM/network/data policies match deployed artifacts.
- [ ] Canary security metrics and explicit stop triggers defined.
- [ ] Owners assigned for FAIL/PARTIAL/BLOCKED with handling decisions.
- [ ] Reports include run IDs, evidence refs, versions, and limitations.
- [ ] Tested resilience when a component is compromised or fails.
- [ ] Relies on zero implicit "same org / same network" trust assumptions.

## 31. Practice Exercises

### Exercise A — 403 Yet File Still Created

API returns 403 when `admin_A` requests tenant B's report. Ten seconds later, a file with B's data appears in object storage.

**Task:** Identify the composition flaw, sources to inspect, and fix.

**Hint:** Enqueued before AuthZ or worker trusted unauthorized jobs. Inspect command DB/outbox, worker producer identity, scope, transaction ordering, and storage IAM. E2E negative tests must assert zero side effects post-observation-deadline.

### Exercise B — Valid Token, Wrong Audience

A Learning API token is forwarded to Billing Service; signature and expiry match, yet audience targets Learning API. Billing accepts it and returns invoices.

**Task:** Design tests to catch the flaw.

**Hint:** Test JWTs with wrong audience, wrong issuer, missing scopes, and staging tokens; Billing AuthN must verify intended recipient. For delegation, use scoped token exchange.

### Exercise C — Worker Uses Another's Privileges

Worker uses a DB superuser and takes jobs from a queue containing client-entered tenant IDs. User A swaps in B and the worker generates the report.

**Task:** Propose three-layer defenses and E2E oracles.

**Hint:** API verifies actor/resource, worker rechecks trusted commands, DB/storage roles enforce scope. Oracles include policy decisions, DB query outputs, object metadata, and file contents.

### Exercise D — Permission Revoked While Job Queued

Admin's export is accepted at 09:00, revoked at 09:01, and the worker executes at 09:05.

**Task:** Identify checkpoints and expected outcomes.

**Hint:** Recheck at execution boundary per policy, separating accepted from committed states; verify no improper objects/links created and audits explain clearly. Any policy exception requires an explicit contract and evidence.

### Exercise E — Duplicate Delivery Causes Two Side Effects

A worker writes a file then crashes before ack. Queue redelivers and creates a second file, sending the user two links.

**Task:** Propose idempotency mechanisms and crash tests.

**Hint:** Stable command IDs, durable result stores, deterministic object references, orphan object reconciliation, retry/attempt tracking, and post-restart state verification.

### Exercise F — Late GRANTED Event

Consumer receives `ROLE_REVOKED` v9 before `ROLE_GRANTED` v8 and applies by arrival order, re-enabling old rights.

**Task:** State the invariant and test.

**Hint:** Authoritatively monotonic versions, CAS, discard stale events; test real authorization after both events arrive and verify `DENY`.

### Exercise G — Rollback Broadens Exports

Producer v3 adds `allowed_fields` to restrict columns; worker v2 ignores it and exports all columns by default.

**Task:** Build a mixed-version test and release decision.

**Hint:** Unknown versions/scopes must reject/hold; test API v3 → worker v2 across rollback windows. Never roll back to a data-broadening version; consider fix-forward/isolation.

### Exercise H — Audit Exists Yet Doesn't Prove Commit

Audit pipeline has `report.export.completed`, yet object storage has no object and job DB says `FAILED`.

**Task:** Classify the flaw and fix the oracle.

**Hint:** Producer attached wrong outcome or emitted pre-commit. Audits alone are not ground truth; reconcile job state, object metadata, and outbox. Emit `completed` per semantics only post-durable state.

### Exercise I — Signed URL Survives Revocation

`admin_A` gets a download link for report A, then loses their role. The link still downloads directly without hitting the download gateway.

**Task:** Assess blast radius and design options.

**Hint:** URLs are capabilities with independent scope/TTLs. Test expiry, revocation, object policies, and download gateways if needed; never assume revoking a role auto-kills URLs.

### Exercise J — Tests Using Only Mocks

The team has 300 passing unit tests with an always-allow policy mock. Post-release, the worker accesses Billing DB and exports cross-tenant data.

**Task:** Which test tiers must be added before the next deployment?

**Hint:** Threat models/boundary inventories, IAM deny tests, production-equivalent policy/DB integration, cross-tenant negative E2E, object-output assertions, fault injection, and canaries.

## 32. Conclusion

**End-to-end composition testing** proves the security **of the composed system**, not merely the correctness of individual components. A distributed flow must preserve identity, scope, purpose, authorization, and outcome semantics across gateways, APIs, queues, workers, databases, storage, and external providers.

An effective approach starts from **security invariants and threat models**, builds tests with ground truth and independent oracles, runs both permitted and denied scenarios, and verifies side effects and audits after eventual-consistency deadlines. Retries, duplicates, replays, revocations, fault injection, schema drift, canaries, and rollbacks are integral to testing—never afterthoughts.

Only when every boundary's identities, permissions, data, and failure behaviors are verified can an organization evolve its architecture without inflating implicit trust simply because services share a company. **Least privilege, secure defaults, and defense in depth have real value only when the entire processing chain holds proof they remain enforced at every hop.**
