# Writing a Security Design Decision Record: Practicing Verifiable Secure Architecture Decisions

## 1. Introduction: Why Must a Security Decision Be Recorded?

Imagine a SaaS product team preparing to launch **tenant-scoped customer data exports**. One engineer proposes authenticating at the API gateway; another wants to check permissions right inside the file-generating worker; operations worries policy service errors will stall exports; the data team wants broad read privileges to simplify queries.

In a meeting, everyone agrees to "use authorization and logging." Six months later, an incident strikes: an export job still completed even though the requester's permissions were revoked; the file remained downloadable via a signed URL for too long. On-call responders have no idea which alternatives the team evaluated, which risks were accepted, why permissions were not re-checked at worker execution, or what evidence originally proved the design safe.

A **Security Design Decision Record (SDDR)** captures a security-impacting design choice: documenting **the problem, scope, assets, assumptions, trust boundaries, threats, options, decision, rationale, residual risks, accountable owners, and verification plan**. It creates institutional memory so new engineers, reviewers, Security, and SREs understand not just *what was chosen* but *why*, *within what bounds*, and *when it must be revisited*.

An SDDR does not replace detailed design specs, threat models, ADRs, test plans, or operational runbooks. It **links** those artifacts at decision time and defines criteria to verify the decision was properly implemented.

Within the **Secure Design Principles** module, this comprehensive lab applies **least privilege, secure by default, defense in depth, fail secure, trust boundary definition, attack-surface reduction, and pre-deployment review**.

### Learning Outcomes

Upon completion, you will be able to:

1. Distinguish a Security Design Decision Record from requirements docs, general ADRs, and incident postmortems.
2. Define the **decision boundary**: what must be decided, what is out of scope, and who holds approval authority.
3. Express security goals as testable **security invariants**.
4. Sketch realistic trust boundaries, assets, adversaries, data flows, and threat scenarios.
5. Compare alternatives against uniform criteria, documenting trade-offs and rejection rationale.
6. Handle residual risks, exceptions, approval authority, expirations, and review triggers.
7. Tie decisions to **verification evidence, rollout gates, rollbacks, and recovery**.
8. Author a complete SDDR and evaluate it using checklists, rubrics, and change scenarios.

## 2. Lab Deliverables

During a hands-on session, learners must produce:

| Deliverable | Question answered | Passing bar |
| --- | --- | --- |
| An SDDR with ID, status, owner, date | Who is accountable and which version is active? | Complete, consistent metadata |
| Context, scope, and assumptions | What problem does the decision solve? | Explicit in-scope / out-of-scope |
| Data-flow + trust-boundary diagram | Where does data go and when do trust domains change? | Covers read, write, queue, storage paths |
| Threat/control mapping | Which attack scenarios must be stopped? | Assets, threats, controls, tests linked |
| At least three alternatives | Why is the chosen option superior? | Fair comparison on shared criteria |
| Concrete decision | Which layers enforce, and how do failures behave? | Enforcement points and security invariants |
| Risk/exception register | Which risks remain? | Severity, owner, due date, valid approval |
| Verification plan | How do we prove the design holds? | Positive/negative/fault tests and evidence |
| Rollout, fallback, rollback, recovery | What happens if the change fails? | Preserves security invariants |
| Review/approval and review triggers | Who approves and when to revisit? | Manageable decision lifecycle |

**Core rule:** a well-written SDDR that cannot be verified by tests or lacks an accountable owner **is incomplete**. An approved record likewise does not automatically prove the implementation is secure.

## 3. Distinguishing SDDR, ADR, Threat Model, and Security Assessment

| Document | Primary goal | Typical output | Relationship to SDDR |
| --- | --- | --- | --- |
| Product requirement | State user needs and behavior | Use cases, acceptance criteria | Supplies context and value to protect |
| Architecture Decision Record (ADR) | Record architectural choices and trade-offs | Context, options, decision, consequences | An SDDR can be a security-focused ADR |
| Threat model | Analyze assets, actors, attack paths | Data flows, threats, assumptions | Serves as input evidence for decisions |
| Security Design Decision Record | Record a security choice and verification criteria | Options, invariants, residual risks, release gates | Historical authoritative decision record |
| Security review finding | Record an identified flaw/gap | Severity, evidence, owner, remediation | May force fixes or supersede decisions |
| Implementation spec | Specify interfaces/configs/code in detail | API schemas, policies, migration steps | Implements the approved decision |
| Verification/test plan | Prove security properties | Assertions, test cases, evidence | Validates SDDR conditions |
| Incident postmortem | Learn from real incidents | Timeline, impact, root cause, actions | May trigger new/superseding SDDRs |

An SDDR should not contain thousands of lines of policy engine code. Instead, it documents **control objectives**, **enforcement boundaries**, contracts, success criteria, and links to version-controlled specs and tests.

## 4. When Should You Create an SDDR?

Small CSS tweaks or routine refactors do not warrant a record. An SDDR is particularly valuable when deciding:

- Changes to authentication, authorization, or identity propagation across service boundaries.
- Changes to public/private classifications, export rights, or cross-tenant access.
- Sending sensitive data to vendors, new regions, backups, analytics, or AI services.
- Secret storage, encryption, KMS/HSM usage, key rotation, or key recovery strategies.
- Adding caches, jobs, queues, webhooks, gRPC, or gateway-bypassing paths.
- Choosing fail-open vs. fail-closed, policy freshness, decision caching, timeouts/fallbacks.
- Adding admin capabilities, break-glass, privileged operations, or support tooling.
- Mandatory logging/auditing, retention, deletion obligations, and DR paths.
- Trade-offs between SLO/availability and a security control.
- Approving high-risk exceptions or substituting compensating controls.

### Narrowing the Decision Boundary

**Too broad:** "Secure design for the entire SaaS platform" — impossible to compare options or track what changed.

**Decidable:** "Where and when do we enforce object-level authorization for queued asynchronous export jobs in a multi-tenant system?"

Bundling unrelated decisions like key storage, tenant isolation, and data deletion into one record complicates reviews and superseding. Linked records can reference each other by ID; **in this lab, write one primary record** thoroughly.

## 5. Running Scenario: Invoice Exports in Northstar Ledger

We use the hypothetical **Northstar Ledger**, a multi-tenant invoicing SaaS. Each tenant has users in Viewer, Accountant, Export Manager, and Tenant Admin roles. Invoices contain PII, payment details, and partner information. A user may hold view rights on a group of invoices without automatically holding bulk export permissions.

### Business Need

Businesses want to export invoices as CSV files for reconciliation. Exports can take tens of seconds or minutes, requiring queues and background workers. User permissions may change **after a job is accepted and before the worker builds or delivers the file**.

### Debated Questions

1. Is checking permissions when the API receives the job sufficient?
2. Should `tenantId`, role, and invoice ID lists be placed directly in the queue message?
3. Should the worker use a service account reading all tenants to run faster?
4. If the Policy Service times out, should exports proceed using cached stale permissions or return an error?
5. When the requester's permissions are revoked mid-flight, may the export continue?
6. May an already-generated file be downloaded after the grant is revoked?
7. Which states must auditing record, and may auditing be skipped if the collector fails?
8. If a new policy rollout causes false denials, how do we roll back without opening permissions?

**Decision question for the sample SDDR:** *How will we design authorization checkpoints, data scoping, and file access controls so asynchronous exports can never escalate privileges or read cross-tenant data, even when dependencies fail or permissions change?*

## 6. Assets, Data Classification, and Accountability

| Asset | Sensitivity | Owner | Consequence if leaked/altered |
| --- | --- | --- | --- |
| Invoice records | Confidential, contains personal data | Data Platform/Billing | Financial and multi-tenant data exposure |
| Membership/roles/grants | Security-critical | Identity Platform | Unauthorized rights and tenant switching |
| Export job intent | Security-sensitive metadata | Billing Platform | Scope/owner tampering, forged jobs |
| Queue messages | Untrusted until verified | Platform/Billing | Replay, forged tenantId, injection |
| Export artifacts | Confidential, concentrated copy | Billing/Data Platform | Large-scale exfiltration |
| Pre-signed URLs/capabilities | Bearer capability | File Access Service | Out-of-policy downloads if leaked |
| Policy decisions/versions | Security-critical | Security/Identity | Fail-open, stale grants, policy drift |
| Audit events | Evidence-sensitive | Security Platform | Unable to investigate export operations |
| Backup/DR snapshots | Confidential, long-lived | Platform/SRE | Deleted data or stale rights resurrected |

### Key Principals and Boundaries

- **End user:** authenticated user holding roles and grants *per tenant*.
- **API workload:** authenticates requests, accepts intent, calls authorization.
- **Export worker:** processes jobs; never equates service identity with user rights.
- **Policy decision service:** holds authoritative grant data.
- **Database:** persists jobs, invoices, and results; enforces scoped roles and transactions.
- **Queue/broker:** transports job IDs; never acts as an authorization authority.
- **Object storage:** holds private files, enforces scope/retention and download access.
- **Audit pipeline:** stores key events with provenance and dedicated permissions.

## 7. Data-Flow and Trust-Boundary Diagram

~~~mermaid
flowchart TD
    U["Tenant user"] --> GW["API gateway + validated identity"]
    GW --> A["Export API / PEP"]
    A --> PDP["Policy decision service"]
    A --> J[("Job DB + transactional outbox")]
    J --> Broker["Queue / untrusted delivery"]
    Broker --> W["Export worker"]
    W --> J
    W --> PDP
    W --> Repo["Tenant-scoped data access"]
    Repo --> DB[("Invoices DB")]
    W --> Store[("Private object storage")]
    U --> D["Download API / PEP"]
    D --> PDP
    D --> Store
    A --> Audit["Protected audit pipeline"]
    W --> Audit
    D --> Audit
~~~

### Boundary Identification

| Boundary | Data crossing | Must verify |
| --- | --- | --- |
| User → Gateway | Tokens, tenant, filters | Signature, issuer, audience, expiry; untrusted inputs |
| Gateway → API | Principal/claims | Peer identity; reject spoofed internal headers |
| API → PDP | Actor/action/resource/context | Active membership and export rights |
| API → Job DB | Job intent and scope | Bind tenant/actor/server-owned fields and commit |
| DB → Broker → Worker | Job ID, retry event | Source, idempotency, job record, deadline |
| Worker → PDP/Repo | Actor + tenant + classification | Reauthorization, scoped reads, and DB role |
| Worker → Storage | Files and metadata | Private bucket, encryption, TTL, owner/job binding |
| Download API → Storage | File identity/capability | Current permissions and file scope |
| All components → Audit | Event metadata | Schema, redaction, durability, integrity |

**Key takeaway:** queue messages and file keys are not permission proofs. The gateway does not cover jobs executed later; the worker needs its own checks.

## 8. Writing Security Invariants: Turning Slogans into Testable Statements

"Must have authorization" is unusable as an approval criterion. A security invariant must **always hold** for a defined behavior, even during system errors.

### Case-Study Invariant List

| ID | Invariant | Suggested verification |
| --- | --- | --- |
| INV-01 | Tenant A actor never exports Tenant B invoices | Cross-tenant negative E2E |
| INV-02 | Only principals with current export grants may create jobs | API authz deny/permit tests |
| INV-03 | Worker never trusts tenant/role inside broker payloads | Forged message / injected tenant test |
| INV-04 | Unprocessed jobs are blocked if permissions are revoked | Revoke-after-queue fault test |
| INV-05 | Worker never exports fields outside approved export schema | Schema/PII redaction tests |
| INV-06 | Unavailable/invalid policy never turns into PERMIT | PDP timeout/malformed test |
| INV-07 | Files are downloadable only by actors authorized at download time | Download-after-revocation test |
| INV-08 | Worker role cannot query another tenant's tables via broad privileges | DB grants/RLS negative test |
| INV-09 | Job retries never create uncontrolled new artifacts | Idempotency/duplicate event test |
| INV-10 | Export audits reflect requested, accepted, denied, completed, downloaded | Commit/outbox/collector fault test |
| INV-11 | Restores/replays never resurrect revoked rights/files or deleted data | Isolated recovery drill |
| INV-12 | No secrets or plaintext invoices appear in operational logs outside approved use | Log/trace scan with synthetic data |

In an SDDR, each invariant should carry an **owner, enforcement point, and acceptance evidence**. If you do not yet know how to test one, record it as a gap to close rather than assuming it passes.

## 9. Threat Scenarios and Writing Testable Assumptions

Assume an attacker is a legitimate user in tenant A permitted to view their own tenant's invoices **without export rights**, or a compromised workload capable of injecting queue messages.

| Threat ID | Scenario | Impact | Design defense |
| --- | --- | --- | --- |
| T-01 | BOLA: alter `tenantId`/`invoiceIds` on job creation | Tenant data leak | Server-bound job scope + PDP + scoped query |
| T-02 | Broken function-level authz: Viewer calls export directly | Exfiltration | Explicit export action, default deny |
| T-03 | Forged queue message carrying fake `tenantRef` | Broad worker execution | Worker loads authoritative job; validates producer |
| T-04 | Grant revoked while job is queued | Expired rights still execute | Recheck at execution and download |
| T-05 | PDP timeout falls back to allow | Opens access during outages | Fail secure + unavailable response |
| T-06 | Overly long-lived presigned URL | Downloaded post-revocation or shared | Short TTL, protected delivery, revocation strategy |
| T-07 | Worker holds DB wildcard | Single worker flaw hits all tenants | Least-privileged DB role, scoped access |
| T-08 | Audit collector fails when file is built | Missing exfiltration evidence | Durable audit contract/outbox |
| T-09 | Logs capture bodies/file URLs/tokens | Data copies and capabilities leaked | Allowlists/redaction/no-store |
| T-10 | Old backup restored | Revoked roles and deleted artifacts return | Replay revocations/deletions + recovery gate |

### Writing Clear Assumptions

**Testable assumption:** "Every export job is durably saved with backend-verified `tenantRef` and `actorRef`; the broker transmits only `jobId`; the worker does not execute if it cannot load that record."

**Weak assumption:** "The internal queue is trusted so the worker skips checks."

If an assumption becomes false due to changing queue providers, adding consumers, or altering the trust model, the SDDR must be re-reviewed.

## 10. Defining Evaluation Criteria Before Comparing Options

To avoid choosing options by personal preference, set weighted criteria or hard gates **before** looking at results:

| Criterion | Evaluation question | Type |
| --- | --- | --- |
| Tenant isolation | Can cross-tenant reads happen? | Mandatory |
| Default deny | Are missing grants, policy errors, or unknowns enforced? | Mandatory |
| Revocation freshness | Do revocations block queued/undownloaded jobs? | Mandatory per threat model |
| Audit integrity | Is there evidence of commit, completion, and download? | Mandatory for sensitive events |
| Least privilege | What is the blast radius of a compromised workload? | Risk |
| Reliability | Are retries, duplicates, queue lag, and timeouts handled properly? | Risk/operational |
| Complexity | How many policy points and mechanisms must be maintained? | Trade-off |
| Latency/throughput | Does it meet real business needs? | Trade-off |
| Migration | Can it roll out incrementally? | Trade-off |
| Observability | Can invariants be proven and drift detected? | Mandatory per objective |

An option failing a hard gate **cannot be rescued** by high performance or low cost scores. Total scores guide decisions only after all non-negotiables are met.

## 11. Three Design Alternatives to Consider

### Option A — Check Permissions Only When the API Accepts the Job

The API checks permissions on `POST /exports` and persists the job with `tenantId`. The worker trusts the job record and builds the file using a broad read service account. Downloads use issued links without re-checking.

**Benefits:** simple, high throughput, few Policy Service calls.

**Critical flaws:** permissions may be revoked after enqueue; broad worker privileges; downloads ignore current permissions. If INV-04 and INV-07 are hard gates, Option A fails.

### Option B — Check Permissions at Job Creation, Execution, and Download

The API verifies grants and persists a durable job binding actor/tenant/scope. The worker receives only the job ID, loads the original record, re-checks policy, and reads data through a tenant-scoped repository. Files stay private; the download API checks permissions before issuing a short-lived capability or proxying the file.

**Benefits:** shrinks stale-grant windows, isolates tenants across layers, separates per-action permissions, provides clean audit hooks.

**Trade-offs:** extra policy calls, state transitions, handling revocation after file creation, and handling policy outages.

### Option C — Delegated Short-Lived Export Capabilities

The API issues a signed capability bound to tenant, actor, action, scope, and expiry; the worker validates the capability and acts within bounds. Can combine with live checks at high-risk points.

**Benefits:** reduces direct runtime reliance on the PDP during worker execution; verifiable scoped decisions.

**Trade-offs:** pre-expiry revocation is complex; signing key management, replay, and clock skew; capabilities cannot imply immutable authority if policy demands immediate revocation.

Option C is **not inherently bad**. It fits tasks accepted as standalone obligations, yet here the requirement states **revoked grants must stop unfinished jobs**. Without revocation checks, Option C fails that requirement.

## 12. Comparison Table and Preliminary Decision

| Criterion | A: Check at enqueue | B: Recheck at execute/download | C: Delegated capability |
| --- | --- | --- | --- |
| Tenant isolation | Relies on worker scoping reads; currently weak | PEP + scoped repository/DB role | Scoped in capability, yet needs consumption guards |
| Immediate revocation | No | Can meet via current state/grants | Unassured while token remains valid |
| Policy unavailable | Risks running pre-granted jobs | Halts sensitive actions lacking decisions | May proceed under unexpired tokens; must review freshness |
| Least privilege | Worker role overly broad | Worker role constrained | Depends on capability + backing workload IAM |
| Auditing | Easy on request, weak at execution/download | Full decision/outcome points | Needs extra evidence on every consumption |
| Operational complexity | Low | Medium | Medium/high |
| Latency and throughput | Fewest PDP calls | More PDP calls | Fewer online PDP calls |
| Meets current hard gates | **No** | **Yes, if tests pass** | **Not yet, lacks revocation guarantee** |

**Preliminary decision:** select **B**, paired with database scoping, job state machine, idempotency, private storage, durable audits, and release gates.

This choice fits **Northstar Ledger's requirements and assumptions**, not every system universally. The record must state which conditions would force revisiting this decision.

## 13. Complete Sample SDDR — Header, Status, and Scope

Sections 13–29 form **one complete running SDDR example**. In real usage, place them in one version-controlled record; here they are split by block to explain how each part is written.

~~~yaml
id: "SDDR-EXPORT-008"
title: "Current authorization for asynchronous invoice exports"
system: "Northstar Ledger — illustrative"
status: "PROPOSED"
authors:
  - "Billing Platform — technical owner"
decision_owner: "Billing Engineering Lead"
security_reviewer: "Security Architecture"
business_risk_owner: "Data Product Owner"
reviewers:
  - "Identity Platform"
  - "Platform SRE"
  - "Privacy/Data Governance"
created_at: "2026-12-03"
last_reviewed_at: null
target_release: "export-v2"
scope:
  - "Export API, job state, worker, invoice read, file delivery, audit"
  - "Production and disaster-recovery execution paths"
out_of_scope:
  - "Redesign of the global Identity Provider"
  - "Choice of CSV data-format library"
links:
  threat_model: "THREAT-EXPORT-V2"
  api_contract: "EXPORT-API-V2"
  verification_plan: "TEST-EXPORT-SECURITY"
supersedes: null
superseded_by: null
~~~

**Important:** teams, IDs, dates, and versions are illustrative. Status **PROPOSED** reflects an exercise unapproved by real stakeholders, not a claim that any live system implements this design.

### Metadata Fields Never to Omit

| Field | Why it matters |
| --- | --- |
| Action-oriented ID and title | Easy to trace, link, search, and supersede |
| Status with clear semantics | Separates DRAFT, PROPOSED, ACCEPTED, REJECTED, SUPERSEDED |
| Decision owner | Accountable for the choice and implementation |
| Security reviewer | Evaluates invariants and threat coverage |
| Risk owner | Holds organizational authority to accept risks |
| Scope, environments, and versions | Prevents applying conclusions beyond reviewed bounds |
| Decision date and history | Determines whether assumptions remain valid |
| Supersedes/superseded_by | Preserves history without overwriting past reasoning |
| Evidence links | Connects verifiable tests and runtime results |

Never treat a record as approved merely because a reviewer name appears in metadata. An SDDR requires formal approval status and decision records from authorized signers.

## 14. Sample SDDR — Context and Problem to Decide

**Context.** Export jobs execute asynchronously because reading many invoices and generating files takes time. Users can lose grants while jobs wait. API and worker hold distinct workload identities; the broker guarantees at-least-once delivery. Export artifacts hold confidential data stored temporarily in object storage.

**Problem.** The current design checks permissions only on API intake, workers use overly broad DB read roles, and files remain downloadable via long-lived URLs. This fails to satisfy INV-01, INV-04, INV-07, and INV-08 when grants are revoked, queues lag, or messages are forged.

**Decision needed.** Define **authorization enforcement points, authoritative data sources, revocation semantics, data scopes, download enforcement, and failure contracts** across the export job lifecycle.

**Business drivers.**

- Authorized users must export data within service limits.
- Avoid holding HTTP connections open during file generation.
- Exclude other tenants' data and unpermitted fields from CSVs.
- When policy is unavailable, temporarily reject rather than exporting out of scope.
- Retain forensic evidence of who requested, executed, downloaded, or was denied.

**Non-goals.** Replacing the global IdP, selecting a CSV library, or solving general database performance.

Strong context contains **facts that make the decision meaningful**, not vague statements like "need better security."

## 15. Sample SDDR — Permission Model and Policy Contract

**Security objective:** every export initiation, file generation, and download capability issuance relies on verified principal, action, resource, tenant, and context.

### Action Taxonomy

| Action | Principal | Scope |
| --- | --- | --- |
| `export:create` | Human actor via API | Tenant, invoice filters, classification |
| `export:execute` | Worker acting on permitted job | Current actor, tenant, scope, and grant |
| `export:read_status` | Actor authorized to view job | Status without leaking unauthorized data |
| `export:download` | Human actor or approved delegate | Artifact and current export permissions |
| `export:cancel` | Authorized canceller | Scope and job state |
| `export:purge` | Lifecycle service per retention | Timely artifact deletion, legal hold |

### Policy Pseudocode

~~~text
evaluate(principal, action, job, context):
  if principal not authentically identified: DENY
  if action unknown or not explicitly granted: DENY
  if job missing, canceled, expired or tenant unknown: DENY
  if job.tenantRef != context.authorizedTenantRef: DENY
  if actor membership not currently active: DENY
  if current grant does not cover action and data scope: DENY
  if classification needs stronger assurance and it is absent: DENY
  if explicit block or current revocation applies: DENY
  if policy inputs/status untrusted or unavailable: INDETERMINATE
  return PERMIT bound to actor, action, job, tenant, scope, expiry
~~~

**Decision semantics:** only a valid PERMIT for the current request enables execution. DENY, NOT_APPLICABLE, INDETERMINATE, or UNAVAILABLE must never produce a sensitive side effect.

The worker's workload identity allows accessing the queue, DB, or Policy Service at the system level; it does not grant **user-level** rights over all invoices. Jobs must bind actor and tenant from authoritative sources rather than message-declared `actorId`.

## 16. Sample SDDR — Three Authorization Enforcement Points

### PEP-1: On API Job Creation

1. Authenticate access token against trusted issuer, audience, signature, and expiry.
2. Check export grant for actor, tenant, data classification, and scope.
3. Validate filters; cap row count and file size.
4. Generate job ID / `actorRef` / `tenantRef` from backend verified sources.
5. Persist job intent and outbox event inside one transaction.
6. Return 202 Accepted with ID only after durable intent commits.

### PEP-2: On Worker Execution

1. Broker sends only job ID and minimal correlation.
2. Worker verifies producer and blocks out-of-policy message replays.
3. Load job record from DB; never trust scope/roles in payloads.
4. Check job state, actor, tenant, scope, version, classification, and expiry.
5. Re-check **current export grant**; if revoked or unknown, read zero invoices.
6. Query via tenant-restricted repository and field allowlist.
7. Write private file per retention, update outcome, and audit with real context.

### PEP-3: On File Download

1. Authenticate requester and verify current rights to job/artifact/tenant.
2. Never expose object keys or out-of-scope download paths.
3. Proxy download with per-request authorization, or issue bounded capabilities if the revocation contract allows.
4. Audit grant issuance and observable download activity.
5. Deny if file expired/deleted, grant revoked, or policy unavailable.

**Limitation:** signed URLs with TTLs remain usable within that window after revocation. If the contract demands instant revocation, use a mechanism capable of reauthorization/revocation rather than overpromising beyond technological bounds.

## 17. Sample SDDR — Job State, Queue, and Idempotency

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Queued: Intent and outbox committed
    Queued --> Authorizing: Worker claims job
    Authorizing --> Running: Current permission verified
    Authorizing --> Denied: Revoked or invalid permission
    Authorizing --> AwaitingPolicy: Policy unavailable
    AwaitingPolicy --> Authorizing: Bounded retry
    Running --> Completed: Private artifact durably stored
    Running --> Failed: Confirmed failure
    Queued --> Canceled: Authorized cancellation
    Running --> Canceled: Safe cancellation and cleanup
    Completed --> Expired: TTL / retention
~~~

### Mandatory Properties

- Server-generated job ID binds actor, tenant, scope, classification, and policy version.
- Events may deliver more than once; the worker must be idempotent.
- Revoked/canceled jobs never resurrect via replay or retry.
- COMPLETED occurs only after the artifact is durably stored with proper permissions.
- `AWAITING_POLICY` is a deferred state, **not PERMIT**.
- Post-write cancellation requires artifact cleanup/isolation and audit.
- Timeouts after storing the file yet before outcome commit require reconciliation; never assume no file exists.

### Minimal Broker Message

~~~json
{
  "event_type": "export.job.ready",
  "event_id": "evt-40c1",
  "job_ref": "job-9f31",
  "schema_version": 1,
  "correlation_ref": "req-71aa"
}
~~~

The broker never carries plaintext invoices, bearer tokens, self-asserted roles, or unverified grants. The worker queries the authoritative job record and policy.

## 18. Sample SDDR — Least Privilege at the Data Boundary

| Principal | Required permissions | Excluded by default |
| --- | --- | --- |
| Export API | Create intent/outbox, read policy | Read all invoices or delete audits |
| Export worker | Claim job, read scoped invoices, create private objects | Database superuser or cross-tenant wildcards |
| Download API | Verify job, stream authorized files | List entire bucket and read arbitrarily |
| Policy service | Read grants and evaluation context | Modify invoices, self-issue grants |
| Lifecycle worker | Purge per retention | Grant download rights or read unnecessary contents |
| Audit collector | Append/forward events | Modify/delete history, read out-of-scope PII |

### Illustrative Scoped Query

~~~sql
-- authorized_invoice_ids must be verified at the policy/resource layer.
SELECT invoice_id, issued_at, amount, currency, customer_ref
FROM invoices
WHERE tenant_id = :authorized_tenant_id
  AND deleted_at IS NULL
  AND invoice_id = ANY(:authorized_invoice_ids)
ORDER BY invoice_id
LIMIT :capped_limit;
~~~

A tenant predicate in SQL alone is insufficient if `authorized_tenant_id` is client-asserted or `invoice_ids` were not authorized. Restrict the DB role, and consider tenant RLS and scoped views for defense in depth.

**RLS also has limits:** owner/superuser or `BYPASSRLS` depending on DB, tenant context leaks across connection pools, queries via search/warehouses, and backups. It does not replace actor/action policies.

## 19. Sample SDDR — Storage, Encryption, TTL, and Revocability

**Decision:** export artifacts reside in private object storage with job owner, tenant, classification, version, expiry, and encryption policy. No public buckets or permanent links.

### Download Rules

For confidential data, select **Download API proxy re-checking permissions on every request** as the case-study baseline. Short-lived signed capabilities may be used where revocation lag is accepted and verified by business/risk owners.

Review conditions:

- Never allow callers to choose object keys/paths arbitrarily.
- File read permissions differ from bucket listing or artifact deletion rights.
- Enforce size limits, content types, retention, and lifecycle cleanup.
- Never log raw links/tokens or sensitive CSV contents.
- Caches/CDNs/browsers must never share private artifacts across principals.
- Support revoking **future downloads** per policy.
- Never claim ability to recall files users already downloaded to authorized devices.
- Restores must never re-expose expired/deleted files on download paths.

## 20. Sample SDDR — Auditing and Evidence Protection

Events must distinguish `REQUESTED`, `ACCEPTED`, `DENIED`, `AUTHORIZED_AT_EXECUTION`, `COMPLETED`, `DOWNLOAD_AUTHORIZED`, `DOWNLOADED`, and `PURGED` according to what is actually observable.

~~~json
{
  "schema_version": 1,
  "event_type": "invoice.export.execution",
  "event_id": "evt-4108",
  "occurred_at": "2026-12-03T08:20:00Z",
  "actor_ref": "user-21",
  "workload_ref": "export-worker-prod",
  "tenant_ref": "tenant-33",
  "job_ref": "job-9f31",
  "action": "export:execute",
  "decision": "permit",
  "policy_version": "policy-v18",
  "outcome": "completed",
  "artifact_ref": "artifact-f4d1",
  "correlation_ref": "req-71aa"
}
~~~

Never write invoice CSVs, detailed PII, signed URLs, secrets, or bearer tokens into audits; metadata itself needs classification, RBAC, and retention.

### Audit Contract

- Persist job intent and required audit/outbox inside the same transaction when commit-obligated.
- Retrying publishers and idempotent consumers; never collapse duplicate events into evidence of "no further operations."
- Apps lack rights to edit/delete original audits; storage enforces integrity/retention.
- Track queue lag, missing/invalid events, and synthetic canaries.
- When mandatory auditing fails, sensitive actions must never proceed silently; define a failure contract.
- Correlate API, worker, object storage, IAM, and job DB logs during investigations.

A `COMPLETED` event proves worker completion per contract, **not** that the user downloaded or opened the file. Emit separate events for downloads.

## 21. Sample SDDR — Timeouts, Dependency Failures, and Fail Secure

A record covering only the happy path is incomplete. Policy, DB, queue, KMS, and audit services can degrade independently; specify **when to deny, defer, retry, reconcile, or halt**, rather than flattening everything into a success/failure boolean.

| Scenario | Handling decision | What must be preserved |
| --- | --- | --- |
| Policy returns DENY | Do not create/execute/download out of action | Zero fail-open |
| PDP timeout or invalid response | Unavailable/AwaitingPolicy; do not proceed | Never grant privileges absent evidence |
| Membership revoked post-enqueue | Worker denies or halts job per policy | Revoked rights take effect |
| DB error pre-commit | Never return false accepted | Reflect actual transaction |
| DB commits yet API response drops | Idempotency key + status lookup | Zero duplicate jobs |
| Queue delivers duplicate | Worker checks job/version, idempotent | Zero unwanted duplicate artifacts |
| KMS cannot encrypt | Halt/isolate; never return plaintext file | Never downgrade protections |
| Mandatory audit sink fails | Buffer/block per approved guarantee; alert | Zero silent evidence loss |
| Object storage timeout post-upload | Reconcile using authoritative object/job ID | Never report false COMPLETED |
| Download policy service fails | Do not stream file | Never bypass PEP |

Timeouts, retries, circuit breakers, and bulkheads cap resources; **they do not decide authorization**. An OPEN circuit breaker on the PDP never authorizes switching to database admin credentials or unverified cached PERMITs.

### Client Contract

~~~text
POST /exports
  202 Accepted: job intent committed
  401/403: unauthenticated/unauthorized
  503: mandatory policy or dependency unavailable

GET /exports/{jobId}
  queued, running, awaiting_policy, denied, failed,
  completed or expired, per authoritative state

GET /exports/{jobId}/download
  streams only when current permissions are verified
~~~

Never assert "no file created" solely because the client received 504. If a side effect occurred yet the response was lost, reconcile instead of unconditionally retrying to build a new file.

## 22. Sample SDDR — Residual Risk Register

A strong record discloses risks **not completely eliminated**, avoiding phrases like "all risks mitigated."

| Risk ID | Risk | Assumed severity | Mitigation/controls | Owner & trigger |
| --- | --- | --- | --- | --- |
| R-01 | Download proxy may overload | Medium (availability) | Streaming, bulkheads, rate limits, SLO | Download team, pre-GA |
| R-02 | Grant revoked after worker began reading | High (privacy) | Recheck pre-file-commit, pre-download, mid-stream handling | Identity/Billing, pre-GA |
| R-03 | Authorized user retains external copy | Residual | Usage policy, retention, watermarks where appropriate | Data Governance |
| R-04 | Compromised worker still reads via DB role | High (blast radius) | Scoped grants, network/egress, audit, isolated role | Platform Security |
| R-05 | Degraded audit pipeline stalls exports | Medium (availability) | Durable outbox, runbooks, capacity | Security Platform |
| R-06 | Temporary files not purged on schedule | High per classification | Storage lifecycle + cleanup retries + audit | Data Platform |
| R-07 | Stale policy/cache causes wrong allow | High | Freshness bounds, revocation invalidation, negative tests | Identity Platform |

**Severities are illustrative.** Risk owners must rate based on impact, plausible likelihood, data scope, regulations, and detectability. A High risk can block release if policy mandates fixing before GA.

### Risk Acceptance Differs from Engineering Decisions

Decision owners pick and implement designs. Only an **organizationally authorized risk owner** can formally accept a residual risk per governance. An engineer cannot legitimize a cross-tenant flaw by setting status ACCEPTED.

The record must document:

- Risk ID and impact description.
- Data, user, environment, and time scope.
- Pre-/post-mitigation risk ratings if organizational methodology requires.
- Compensating controls (if any) and enforcement evidence.
- Approver, date, conditions, and exception expiry.
- Follow-up mechanism and re-evaluation triggers.

## 23. Sample SDDR — Verification Plan Linked to Invariants

| Invariant | Test | Evidence | Gate |
| --- | --- | --- | --- |
| INV-01 | Tenant A requests B's invoice via API and worker | Denied; zero B invoices in file | Mandatory |
| INV-02 | Viewer creates export; granted Manager creates export | Deny/permit under right policy version | Mandatory |
| INV-03 | Forge message holding unauthorized tenantRef/role | Worker rejects payload as authority | Mandatory |
| INV-04 | Revoke grant post-enqueue, pre-execute | Job denied/canceled, zero files | Mandatory |
| INV-05 | Add sensitive field to ORM | File projection excludes new field automatically | Mandatory |
| INV-06 | PDP timeout/invalid signature | Zero export side effects | Mandatory |
| INV-07 | Revoke pre-download, probe old link | Zero streams or out-of-scope capabilities | Mandatory |
| INV-08 | Worker role queries out of scope | DB access restricted per design | Mandatory |
| INV-09 | Repeat event/job ID multiple times | Single valid artifact, idempotent outcome | Mandatory |
| INV-10 | Collector offline, process crashes post-DB-commit | Durable audit per contract or system blocks | Mandatory |
| INV-11 | Restore snapshot pre-revocation/deletion | Replayed decisions, tenant/privacy gates pass | Mandatory if DR path changes |
| INV-12 | Inject synthetic secret/PII into error paths | Zero sensitive data in logs/traces | Mandatory |

### Evidence Bar

Each test needs **artifact revision, policy revision, environment, principal, expected result, actual result, timestamp, and test-run reference**. Unit mocks prove single-function logic only—not runtime IAM, queue provenance, or DB grants.

**Evidence does not count as passing when:** tests were skipped, evidence is stale after relevant changes, staging differs in privileges from production, or tests assert only HTTP 403 while the worker still generated files.

### Controlled Fault-Injection Exercises

1. Submit valid export, then revoke rights before worker claims job.
2. Send duplicate job event 20 times to verify idempotency.
3. Induce PDP timeout and confirm zero files are created.
4. Let DB transaction commit then drop response to verify `UNKNOWN` state.
5. Expire an object then attempt download with the old link.
6. Interrupt the audit collector within an approved test scope and verify guarantees.

Measure business impact, queue lag, and recoverability; **never fault-inject sensitive production data outside authorized bounds**.

## 24. Sample SDDR — Rollout, Canaries, and Stop Conditions

~~~mermaid
flowchart TD
    A["Policy, data flow and review"] --> B["Code, IAM and DB grants"]
    B --> C["Negative and fault tests"]
    C --> G{"Mandatory gates pass?"}
    G -->|"No"| X["Block, remediate, retest"]
    G -->|"Yes"| S["Staging end-to-end exercise"]
    S --> K["Limited canary"]
    K --> H{"Security canaries and SLO pass?"}
    H -->|"No"| X
    H -->|"Yes"| P["Gradual production rollout"]
    P --> M["Runtime monitoring and review triggers"]
~~~

### Deployment Plan

1. Add job-state migrations, dedicated worker identity, least-privileged DB role.
2. Deploy PEPs at API, worker, and download with explicit policy versions.
3. Block or retire legacy workers with overly broad read paths.
4. Run invariant tests against matching builds and policies.
5. Scoped canary using synthetic or authorized data; track false permits and false denies.
6. Ramp traffic in waves; monitor queue lag, artifact counts, authz denials, audit delivery, and SLOs.
7. Revoke temporary migration rights/flags once stable.
8. Re-review if new tenant classes, DR regions, caches, or download routes are added.

### Stop Conditions

- Tenant A actor downloads invoice belonging to B.
- Revoked job still exports or allows out-of-policy downloads.
- PDP unavailability causes system PERMITs.
- Private object storage files become public or capabilities leak in logs.
- Runtime worker principal holds privileges exceeding approved bounds.
- Mandatory audits are lost while reporting success.

**Rollbacks must never roll back security invariants.** If a new policy blocks erroneously, pause exports temporarily or roll forward a reviewed policy—never revert to allowing all users.

## 25. Sample SDDR — Distinguishing Recovery from Rollback

**Application rollback** reverts images/configs to a previous version. **Data recovery** restores snapshots, queues, credentials, and policies. They are non-equivalent and carry distinct risks.

| Activity | Risk | Security gate |
| --- | --- | --- |
| Policy rollback | Old policy grants broader permissions | Disallow false permits; review permission diff |
| Worker binary rollback | Old/new workers use differing event schemas | Contract compatibility and default deny |
| Queue replay | Revoked or canceled jobs reprocessed | Verify current grants and job version |
| DB snapshot restore | Old memberships/grants resurrect | Reapply revocation/deletion records |
| Object storage restore | Expired/deleted files return | Retention/access checks before serving |
| DR failover | New region has differing IAM/KMS/routing | Identity and tenant-isolation canary |
| Emergency access | Broad break-glass persists post-incident | JIT expiry, audit, post-review |

### Concrete Recovery Plan

1. Verify source checkpoints, data, and policies are trustworthy.
2. Restore into an isolated zone where needed.
3. Reconcile post-checkpoint grants, revocations, deletion journals, and job states.
4. Verify policy engine, workload identity, KMS, and auditing operate.
5. Run cross-tenant, revoke-before-download, and replay-idempotency tests.
6. Reopen export traffic only after security gates pass.

Absent evidence of post-checkpoint revocations/deletions, never assume a snapshot is safe.

## 26. Sample SDDR — Consequences of the Decision

**Positive consequences:**

- Every sensitive step uses scoped privileges and reconciles against audits.
- Blocks stale grants for queued jobs and fresh downloads.
- A compromised worker struggles to read across all tenants if DB/IAM are properly restricted.
- Simplifies verifying links between actor, job, artifact, and policy decision.
- Establishes a uniform fail-secure contract across service boundaries.

**Negative consequences / costs:**

- Adds latency and Policy Service dependency at execution and download time.
- Must maintain job states, retries, idempotency, cancellations, and cleanup.
- Higher testing, observability, and on-call overhead.
- Download proxy may require substantial capacity/bandwidth.
- Migrations require running parallel policy versions and avoiding drift.

**Accepted trade-off in proposal:** accept added operational complexity and cost to uphold tenant isolation and revocation invariants. Valid only when owners endorse the goal and tests show acceptable service availability.

### Never Conceal Operational Impact

Security controls can introduce false denies and hurt legitimate UX when policies break. The SDDR must state how to monitor, fix, and hit SLOs, without turning availability goals into an excuse to drop authorization.

## 27. Sample SDDR — Approvals, Decision State, and Review Triggers

### Proposed State Workflow

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Proposed: Author ready for review
    Proposed --> Accepted: Required approvals recorded
    Proposed --> Rejected: Decision rejected with rationale
    Proposed --> Draft: Changes requested
    Accepted --> Superseded: Replacement decision accepted
    Accepted --> Deprecated: No longer applicable
    Rejected --> [*]
    Superseded --> [*]
    Deprecated --> [*]
~~~

### Who Must Sign Off?

- **Decision owner:** implementation plan, resourcing, and trade-offs.
- **Security Architecture:** invariants, threat/control mapping, fail-secure behavior.
- **Identity Platform:** authorization sources, revocation semantics, policy versions.
- **Data Governance/Privacy:** classifications, retention, deletions, and data scope.
- **Platform SRE:** SLOs, audit availability, retries/recovery, and DR gates.
- **Business risk owner:** authoritative exception acceptance where required.

This sample record is currently **PROPOSED**, not accepted. Running code successfully does not flip status on its own; proper sign-offs and release-gate evidence are required.

### Review Triggers

- Adding services/queues/GraphQL/CLIs or read paths bypassing PEPs.
- Changing tenancy models, data classifications, or roles/grants.
- Switching to signed URLs with different revocation mechanics.
- Changing the Policy Engine, cache freshness, KMS, or backup/DR topology.
- Detecting false permits, exfiltration incidents, audit tampering, or stale grants.
- New SDDR superseding this decision via explicit `supersedes` link.

**Never silently rewrite an approved rationale to make a different choice look original.** Maintain decision history / superseding records.

## 28. Sample SDDR — Executive Summary Format for Approvers

Reviewers often need a one-page overview before reading details. Sample summary:

> **Decision ID:** SDDR-EXPORT-008 — PROPOSED.  
> **Problem:** Asynchronous exports can exceed permissions when grants change, queues are forged, or files linger.  
> **Considered:** (A) authz at enqueue only; (B) authz at enqueue/execute/download; (C) delegated capabilities.  
> **Proposal:** Choose B, paired with scoped DB roles, private object storage, job idempotency, durable audits, and fail-secure handling.  
> **Residual risks:** policy load/latency, mid-stream revocations, worker compromise, artifact lifecycles.  
> **Pre-release conditions:** INV-01..INV-12 evidenced; zero false permits; authorized owners approve any exceptions.  
> **Not an approval:** all statuses, IDs, and sign-offs in this example are solely for learning.

Summaries **do not replace** context, threat models, options tables, or test plans. They prevent approvers from hunting through dozens of pages for the core choice.

## 29. Writing Rationale That Stands Up to Challenge

Strong rationale connects **requirements → threats → solution → trade-offs → evidence**.

### Weak Rationale

"Chose B because security is higher and the team already knows it."

### Verifiable Rationale

"Choose B because export permissions must hold at execution and download (INV-04, INV-07); Option A lacks post-enqueue checks, while Option C's capabilities leave stale-grant windows violating revocation requirements. B lets the worker load authoritative jobs, check current grants, and constrain DB scope. In exchange, we pay higher PDP load, policy-outage handling, and download proxying; those risks are tracked in R-01, R-05 and tested via TEST-EXPORT-SECURITY. The decision remains contingent on release-gate evidence and authoritative sign-off."

### Challenge Questions

1. Which rule disqualifies an alternative?
2. Is there another way to uphold the same invariants at lower cost?
3. What if an assumption about revocation or policy freshness proves false?
4. Can any component bypass the enforcement point?
5. Do effective production permissions match the diagram?
6. Who is accountable if a residual risk materializes?
7. When must the decision be replaced?

This is the level of reasoning security reviewers can audit and operators can rely on during incidents.

## 30. 90-Minute Workshop Flow

Timings below are **suggested facilitation guidelines**, not tool requirements.

| Phase | Minutes | Activity | Output |
| --- | ---: | --- | --- |
| Frame the problem | 0–10 | Lock decision question and out-of-scope | One clear decision question |
| Assets/trust boundaries | 10–25 | Inventory, data flows, principals, and assumptions | Diagram & boundary table |
| Threats/invariants | 25–40 | Pick key threats and write testable invariants | Threat-control map |
| Alternatives | 40–55 | Formulate at least three options | Alternatives table |
| Decision/risks | 55–65 | Rationale, residual risks, and owners | Decision + risk register |
| Verification/rollout | 65–80 | Select negative/fault tests and gates | Evidence plan |
| Peer review | 80–90 | Another group challenges/evaluates | Findings and revisions |

If working solo, wear two hats: write as author first, then switch to a skeptical reviewer who **disbelieves any claim lacking evidence**. Never declare tests passed while still drafting.

## 31. Fillable SDDR Template for Real Projects

The template below intentionally **provides no pre-filled conclusions**. Replace bracketed items with project facts, keeping "unknown" items visible so reviewers spot gaps.

~~~markdown
# SDDR-<ID>: <Short, specific decision question or title>

## Metadata
- Status: DRAFT / PROPOSED / ACCEPTED / REJECTED / SUPERSEDED
- Created / updated: <date>
- System / version / environments: <scope>
- Author / decision owner: <name or team>
- Security reviewer: <name or team>
- Risk owner and approvers: <names/roles>
- Supersedes / related ADRs: <IDs or none>

## Decision question
<One sentence specifying what mechanism must be chosen, for which objects/scope>

## Context and constraints
- Business objective: <why>
- Current design and problem: <facts>
- In-scope: <systems/data/flows>
- Out-of-scope: <explicit non-goals>
- Constraints: <availability, privacy, vendor, compliance, budgets>
- Assumptions: <source, owner, verification plan>

## Assets and trust boundaries
- Data classification: <assets>
- Principals / workloads / tenants: <identities>
- Entry points and data flows: <diagram link>
- Authoritative data sources: <identity, policy, resource>

## Threats and invariants
- Threat T-01: <actor, attack path, impact>
- Invariant INV-01: <must always hold>
- Enforcement PEP: <component and call site>
- Test/evidence: <case ID, expected outcome>

## Alternatives
| Option | Benefits | Risks / costs | Hard-gate result |
| --- | --- | --- | --- |
| A | ... | ... | ... |
| B | ... | ... | ... |
| C | ... | ... | ... |

## Decision
<Selected option and exact contract>
<Why selected; why each alternative was rejected or deferred>
<Behavior on missing/invalid/unavailable dependencies>

## Consequences and residual risks
| Risk ID | Impact | Severity | Mitigation | Owner | Due/expiry |
| --- | --- | --- | --- | --- | --- |
| R-01 | ... | ... | ... | ... | ... |

## Verification and acceptance
- Tests: <positive, negative, fault, concurrency, recovery>
- Evidence: <build/policy version, environment, test run>
- Blocking gates: <specific conditions>
- Unknowns: <what is not yet proven>

## Delivery and operations
- Migration / rollout: <steps and dependencies>
- Canary and monitoring: <signals>
- Stop conditions: <when to block>
- Rollback and recovery: <safe procedures and gates>
- Incident owner / runbook: <link>

## Decision lifecycle
- Review outcome and signatures: <pending/approved with evidence>
- Open actions: <owner, due, closure proof>
- Revisit when: <triggers>
- Decision history: <links to superseding records>
~~~

### Rules for Using the Template

1. Never flip status to ACCEPTED without genuine approval.
2. Never write "none" for threats, unknowns, or residual risks without review.
3. Never cite filenames or ticket URLs as evidence without verifying their contents.
4. Never place secrets, private keys, passwords, or real customer data inside an SDDR.
5. Never delete the out-of-scope section: separate "not applicable" from "not yet analyzed."
6. Never list a generic "team" owner if no one knows who owns and confirms the task.

## 32. Examples of Rewriting Vague Statements into Verifiable Decisions

| Weak statement | Problem | Replacement |
| --- | --- | --- |
| "Apply least privilege" | Unknown roles and permissions | "Export worker holds DB read scope solely for job-verified tenant; cross-tenant tested with actual runtime role" |
| "Use strong authentication" | Lacks trust contract | "Tokens require valid issuer/audience/signature/expiry; invalid tokens never create jobs" |
| "Fall back on error" | Easy fail-open | "PDP unavailable → job AwaitingPolicy or 503 response; zero invoices read" |
| "Log everything" | Risks logging PII/secrets | "Audit actor/action/tenant/job/outcome; exclude invoice bodies, secrets, and signed URLs" |
| "Backups keep us safe" | Unproven restores | "Pre-GA restore drill verifies revocations/deletions and authz gates" |
| "Cache for speed" | Cache can serve stale grants | "Decision cache bound to actor/action/resource/tenant + TTL; revoke-sensitive paths re-check" |
| "Enable RLS" | Unclear if bypasses exist | "App role lacks BYPASSRLS; live role test reads zero tenant B rows" |
| "Roll out gradually" | Missing stop conditions | "Canary halts on any false permit, public file, or mandatory audit event loss" |
| "Security approved" | Lacks provenance | "Approval record from authorized reviewer with date, scope, and exceptions" |
| "We'll fix tech debt later" | Zero accountability | "Risk R-04 assigned owner, deadline, mitigation, and specific closure test" |

### Testing a Statement with Three Questions

1. **Who/what?** Which principal, resource, action, scope, and boundary?
2. **When/outcome?** Which conditions yield PERMIT, DENY, unavailable, or commit?
3. **Evidence?** How can someone test or observe the design working as intended?

If a sentence answers none of the three, it is likely a wish rather than a decision.

## 33. Moving from Threat Models to Reviewable Test Cases

Never let a threat model stop at a risk table without verification actions.

### Traceability Linkage Sample

~~~text
Asset: Confidential invoice data
Threat: T-01 Cross-tenant export via forged tenant ID
Invariant: INV-01 No cross-tenant invoice inclusion
Control: PEP at API + worker, scoped DB role
Requirement: REQ-EXPORT-SEC-001
Tests:
  - TEST-001: tenant-A actor tries tenant-B invoice
  - TEST-002: forged queue tenant in duplicate event
  - TEST-003: worker DB principal queries tenant-B
Evidence:
  - build revision and policy version
  - test environment/principal/expected result
  - actual DB/file/audit outcomes
Release gate: All mandatory tests pass
~~~

### Cases That Must Be Tested

| Layer | Positive | Negative | Fault/concurrency |
| --- | --- | --- | --- |
| Identity | Valid-tenant manager | Viewer/non-member/suspended user | Expired token, IdP unavailable |
| Policy | Valid grant | Unknown action, wrong scope | PDP timeout/invalid version |
| API | Valid input filters | Mass-assigned actor/tenant, oversized request | Crash after commit |
| Broker | Valid job ID | Forged event, wrong producer | Duplicates, out-of-order |
| Worker | Right-invoice file | Read invoice B | Revoked mid-processing |
| DB | Scoped query | Unauthorized tenant row | Connection-pool tenant-context leak |
| Storage | Authorized private file | Public/read via wrong actor | Partial upload, stale object |
| Download | Current grant | Revoked role, expired file | Policy unavailable mid-stream |
| Audit | Accurate outcome | Event injection / PII in logs | Collector outage/backlog |
| DR | Clean restore | Restore revoked permissions | Replay and reconciliation |

### Assertion Quality

A test checking **only HTTP 403** can miss a file already written to storage. Better assertions verify:

- Response contains zero unauthorized data.
- Zero forbidden side effects occurred in DB, queue, storage, or providers.
- Audit recorded denial/unknown accurately without sensitive data.
- Unauthorized tasks did not continue silently via another worker.
- Results reflect the exact principal and policy revision of the target deployment.

## 34. Writing an Evidence Plan Instead of "Will Test"

An **evidence plan** answers who produces evidence, in which environment, when, and how validity is checked.

~~~yaml
requirement_id: "INV-04"
objective: "Revoked export grant blocks a queued job"
test_id: "TEST-EXPORT-REVOKE-001"
method: "integration-fault-test"
environment: "staging-prod-parity"
principal_fixture: "export-manager-tenant-A"
scenario:
  - "Create valid export intent"
  - "Pause worker before authorization"
  - "Revoke grant in authoritative policy store"
  - "Resume worker"
expected:
  job_state: "denied"
  artifact_created: false
  secret_or_pii_leak: false
  audit_outcome: "denied"
evidence_required:
  - "Build and policy revision"
  - "Test-run ID and timestamps"
  - "Job DB state and storage verification"
  - "Audit event correlation"
owner: "Billing Platform"
gate: "blocking"
~~~

This is an **illustrative plan**, not executed test results. Record PASS/FAIL and link real evidence only after execution.

### Evidence Expiry

A test passing yesterday can lose validity today when changing:

- Job schemas, worker code, API routing, or action mappings;
- IAM, DB roles, RLS, Policy Service, or revocation models;
- Tenant classes, data classifications, or providers;
- Caching or signed URL schemes;
- Sources of truth for memberships;
- DR regions or audit pipelines.

An SDDR should state **retest triggers** rather than a single arbitrary expiry date across all control types.

## 35. Translating SDDRs into Automated CI/CD Checks

An SDDR does not require machines to parse prose to be useful. Critical decisions map cleanly to machine-checkable gates.

### Control Gates

- Every export route must declare a valid action; routes missing actions are blocked.
- Export worker images run solely under approved workload identities.
- Production IAM diffs introduce no out-of-policy wildcards.
- Unit/contract/integration tests for INV-01..INV-12 link to test IDs.
- Zero secrets/capability URLs appear in test logs/traces.
- Zero policy fallbacks return PERMIT when unavailable.
- Artifact storage remains private under runtime policy.
- Whenever code/policy changes affect an invariant, evidence invalidates or triggers retesting.

### Quality Gate Pseudocode

~~~typescript
type GateResult = {
  requirementId: string;
  critical: boolean;
  state: "PASS" | "FAIL" | "UNKNOWN" | "STALE" | "SKIPPED";
};

function mayPromote(results: GateResult[]): boolean {
  const critical = results.filter((r) => r.critical);
  if (critical.length === 0) return false; // No reliable inventory yet.
  return critical.every((r) => r.state === "PASS");
}
~~~

This snippet merely illustrates the idea. Production gates must check requirement-list completeness, event provenance, build/policy binding, and write permissions over results; an attacker must never be able to flip PASS in a JSON file to bypass the gate.

### Do Not Rely Solely on Overall Code Coverage

95% line coverage does not prove 100% security-control coverage. A test can execute an authorization function without ever asserting DENY for an unauthorized actor. SDDRs must explicitly call out **security properties, entrypoints, negative/fault tests**, and unverified gaps.

## 36. Peer Review: Structured Dialogue Script

During review, the author presents the **decision question, invariants, selected option, and evidence gaps** before walking through full diagrams.

Reviewers may ask:

1. *Which source supplies actor and tenant at the worker?*
2. *What if a broker message's `tenantRef` is tampered with?*
3. *What if the grant is revoked after job creation yet before export completion?*
4. *If Policy Service times out, can the processor still read partial invoices?*
5. *If a download link was already issued and stays live, how effective is real revocation?*
6. *Do any GraphQL, CLI, direct DB, search, backup, or support tools skip the PEP?*
7. *Which DB role runs in production, and have negative tests run under that exact role?*
8. *Who can edit/delete audits or force-change a COMPLETED export's state?*
9. *Can a post-DR replay resurrect a canceled job?*
10. *Which cheaper alternative was rejected, and what evidence justified rejecting it?*
11. *Inside this record, what is an assumption, what has tests, and what is currently UNKNOWN?*
12. *Who holds authority to accept a high-risk exception if fixes miss release?*

### Recording Review Outcomes

| ID | Finding or open question | Severity | Owner | Closure evidence |
| --- | --- | --- | --- | --- |
| F-01 | Revocation between Running and Completed untested | High | Billing | Fault test + artifact verification |
| F-02 | Worker DB grants not audited from production runtime | High | Platform | Effective-permission audit + negative test |
| F-03 | RTO when Policy Service is unavailable unmeasured | Medium | SRE | Load/fault drill and SLO report |
| F-04 | Missing rule to expire links when jobs are canceled | High | File Access | Download revocation test |

Disagreements do not all need instant resolution. Log **OPEN** items with owners and due dates; never mark ACCEPTED on an option carrying unresolved blockers without an authorized handling decision.

## 37. Independent Exercise: Secret Management Decision for a Webhook Verifier

A strong lab requires learners to **make decisions independently**, not merely copy the sample SDDR.

### Problem Statement

A system receives payment webhooks across three regions. The webhook verifier needs a secret/key to validate signatures. Currently, instances read one shared secret from an environment variable injected by CI/CD at deploy time. Rotation requires restarting all services; some legacy instances still run old versions. Security audits record only when CI reads the secret, with no visibility into which version is distributed to runtime.

**Mandatory invariants:**

- Reject webhooks with invalid signatures/algorithms, stale freshness, or wrong key scope.
- Compromising one region must not trivially expose keys across all versions/environments.
- Never write plaintext keys, tokens, or webhook secrets into logs/traces.
- Support rotation/revocation and identifying instances still holding old keys within design bounds.
- Secret Manager/KMS failures never trigger a signature-bypass verification path.
- Recovery and DR paths never resurrect revoked credentials.

### Three Initial Options

A. Keep one shared secret in environment variables across all instances; restart to rotate.

B. Each workload uses its identity to fetch granted secret versions with an agent cache and audited distribution; the verifier supports controlled overlap windows.

C. Provider uses asymmetric signatures; verifiers need only trusted public verification keys and version/rotation policies, storing zero shared secrets per instance.

### Tasks

1. Identify assets, principals, trust boundaries, and provider technical constraints.
2. Write at least six threat scenarios.
3. Write at least eight testable invariants / acceptance tests.
4. Compare A/B/C across blast radius, availability, rotation, auditing, and migration cost.
5. Select an option **with explicitly stated assumptions**; if the provider lacks C, log that constraint rather than dismissing C arbitrarily.
6. Specify failure behavior for unavailable KMS/manager, unknown versions, and stale caches.
7. Design secret-free auditing and verification that instances rotated cleanly.
8. Define three release gates and three review triggers.

There is no single universally "correct" choice of B or C. Option C is viable only if the provider genuinely supports asymmetric signing and trusted key distribution is verified. Option B must address caching and revocation paths. Option A is simple yet may violate blast-radius or attribution requirements.

## 38. Reference Solution Hints for the Independent Exercise

### Representative Threats

| Threat | Example control |
| --- | --- |
| Forged webhook | Signature verification with right algorithm/issuer, raw body, replay controls |
| Shared key leaked on one instance | Separate per-scope identities/versions and rotation |
| Cache serves revoked key | Bounded freshness, agent invalidation, and negative tests |
| CI leaks secret | Runtime distribution, log allowlists, no plaintext |
| Downgrade on KMS failure | Fail secure; never skip verification |
| Key rotation breaks all traffic | Reviewed and tested overlap windows |
| Cross-region misuse | Region/workload scoping and provider constraints |
| DR restores old keys | Revocation journal, restore security gate |

### Option Evaluation Criteria

- If the provider supports asymmetric signatures and trusted public key distribution, **C can cut down where shared secrets live**; still validate key rotation, endpoint origins, and replay.
- If shared secrets are mandatory, **B improves attribution and scoping** over A, provided manager reads are audited separately from local cache usage.
- If startup relies on the manager, define deadlines, cache TTLs/rotations, and unavailability handling; **never** default signature checks to always true.
- An option with "fewer dependencies" that embeds secrets in images, debug logs, or build artifacts can increase total risk.

### Sample Conclusion

"Assuming the provider does not yet support asymmetric signatures, select B with per-workload identity, versioned secrets, bounded agent caching, and gradual rotation. Reviewers must verify cross-service permissions, old-version revocation, cache refresh, zero plaintext logs, and manager-unavailability recovery. Revisit this SDDR if the provider adds C or the key-compromise threat model changes."

This is a **conditional conclusion**, not a decision for live production infrastructure.

## 39. Advanced Exercise: When Security Goals Conflict with Availability

**Scenario:** Policy Service occasionally lags 3–5 seconds. The product owner demands exports never stall, proposing caching PERMITs for 24 hours even after grants are revoked. Security demands revocations affect all unfinished jobs.

### Analysis Using the SDDR Method

1. Availability goal: can we wait for policy, bounded-retry, or display pending status?
2. Invariant: at which exact point must revocation take effect? *Immediately upon revocation commit*, *before artifact creation*, or *before download*?
3. Actor/tenant/resource: does the cache key capture full context and prevent cross-tenant reuse?
4. Control: might signed policy snapshots fit low-risk actions while falling short for confidential exports?
5. Dependencies: can we scale capacity, cut tail latency, embed a local authorization library, or safely replicate the decision store?
6. Alternatives: pause exports while PDP is down, defer/retry, or delegated short-lived capabilities paired with revocation checks.
7. Verification: fault tests for offline PDP and mid-flight revocation.
8. Risk acceptance: who holds authority to accept residual risk and under what conditions?

**Conclusion under given requirements:** a 24-hour cached PERMIT violates the revocation invariant. Unless another design satisfies both SLO and security, the SDDR must flag the conflict and choose degrading/queueing or **blocking the decision**—never silently weakening the invariant to protect a KPI.

## 40. Grading with a 100-Point Rubric

| Criterion | Max points | High-score criteria |
| --- | ---: | --- |
| Decision question, context, and scope | 10 | Tightly bounded decision; clear assumptions and out-of-scope |
| Assets/data classification/trust boundaries | 15 | Complete data flows, principals, storage, and entrypoints |
| Threat scenarios and security invariants | 20 | Mapped to impacts with testable assertions |
| Alternatives and rationale | 15 | At least three options compared on uniform criteria and hard gates |
| Concrete decision and fail-secure behavior | 15 | Enforcement points, identities, error semantics |
| Residual risks/owners/approvals | 10 | Unhidden risks, real owners, and due/expiry dates |
| Evidence, tests, rollout, and recovery gates | 10 | Negative/fault tests with explicit expected outcomes |
| Clarity, lifecycle, and traceability | 5 | ID, version, status, review triggers, and history |
| **Total** | **100** | **Never substitutes for mandatory security conditions** |

### Interpretation

- **90–100:** record is ready for decision review, pending real evidence and approvals.
- **75–89:** sound structure yet needs open gaps closed before finishing review.
- **60–74:** missing several threat–control–test links or major trade-offs.
- **Below 60:** rewrite context, decision boundary, or verifiability.

This is a **training rubric**, not a risk-approval engine. Even scoring 98, a record permitting cross-tenant exports on PDP timeout still fails the security gate.

## 41. Anti-Patterns That Render an SDDR Useless

| Anti-pattern | Symptom | Remediation |
| --- | --- | --- |
| Overly broad decision | "Secure all APIs" | Pick one data path, privilege, or trust boundary |
| Decision lacking alternatives | "We will use technology X" | Include at least two viable options plus status quo |
| Preference-based rationale | "X is simple, Y is hard" | Ground in invariants, evidence, and cost |
| No attack path | Only says "hackers might access" | Specify actor, entrypoint, trust boundary, resource, impact |
| No out-of-scope | Conclusions over-applied everywhere | List unevaluated systems/tenants/environments |
| "We have auth" suffices | Omits object-level authorization | Specify actor–action–resource–tenant–context |
| Undefined fallback | Lets requests pass on policy error | Specify DENY/UNAVAILABLE and safe deferral |
| Ignores background workers | Inspects API gateway only | Inspect all entrypoints and queue consumers |
| Happy path only | Lacks negative/fault tests | Test denies, revoked roles, timeouts, replays, restores |
| "Drew RLS, done" | Live DB role untested | Test effective grants and negative queries |
| Counts unit tests only | Runtime policies/storage untested | Gather integration/end-to-end evidence |
| Arbitrary "accepted" risks | No authorized approver | Named risk owner, scope, expiry, and formal approval |
| Omits trade-offs | Promises peak speed and absolute safety | State latency, cost, complexity, and residual risks |
| No revision control | Quietly edits ACCEPTED records | Create new revision or superseding decision |
| Treats tools as evidence | "Bought SIEM/KMS/WAF" | Test control objective at execution paths |
| Links lacking evidence | Empty tickets or stale test runs | Link current test runs, artifacts, policy revisions, and outcomes |
| Omits recovery | Restores resurrect old rights | Reapply revocations/deletions; verify gates |
| Marked ACCEPTED immediately | Fabricated approval | Conduct review and record real sign-offs |

### A Concise SDDR Can Still Be Strong

Not every decision needs dozens of pages. For smaller scopes, a **2–4 page** record with clear context, alternatives, decision, consequences, and testable gates often beats bloated boilerplate. Decisions involving sensitive data, multiple boundaries, high privileges, or independent dependencies deserve deeper coverage.

**Quality lies in decisiveness and verifiability**, not page count.

## 42. Pre-Review Submission Checklist

### A. Goals and Scope

- [ ] Clear, actionable decision question.
- [ ] Records ID, owner, reviewer, status, scope, and version.
- [ ] Distinguishes facts, assumptions, constraints, and unknowns.
- [ ] Includes business objectives, non-goals, and out-of-scope.
- [ ] Names relevant assets, classifications, environments, and tenant classes.
- [ ] Includes trust-boundary/data-flow diagram covering queues, caches, storage, and DR where applicable.

### B. Threats and Invariants

- [ ] Threat scenarios specify concrete actors, attack paths, assets, and impacts.
- [ ] Security invariants are testable assertions.
- [ ] Least privilege and effective permissions clearly defined.
- [ ] Secure by default and fail secure cover missing, invalid, and unavailable cases.
- [ ] Defense in depth does not rely solely on one gateway/middleware.
- [ ] All key entrypoints—API, worker, CLI, file delivery, and recovery—addressed.
- [ ] New attack surfaces and bypass paths reviewed.

### C. Alternatives and Decision

- [ ] Lists genuinely viable options alongside status quo.
- [ ] Compares against a shared set of criteria and hard gates.
- [ ] Documents why each option was chosen, rejected, or deferred.
- [ ] Decision specifies enforcement points, principals, resources, scopes, and policy semantics.
- [ ] Covers trade-offs in latency, availability, complexity, cost, and operations.
- [ ] Residual risks include owners, severities, mitigations, and expirations where needed.
- [ ] Zero self-approved critical/high exceptions outside governance.

### D. Evidence and Operations

- [ ] Traceable chain: threat → invariant → control → test → evidence.
- [ ] Negative/fault tests cover revocations, timeouts, replays, and bypasses.
- [ ] Evidence ties to current build/policy/environment/principals.
- [ ] Stale/skipped/unknown tests never marked passing.
- [ ] Auditing/logging includes provenance, retention, and zero excess secrets/PII.
- [ ] Includes rollout, canary, stop conditions, rollback, and recovery gates.
- [ ] Defines review triggers for topology, identity, or classification shifts.
- [ ] Approvals and lifecycle state reflect genuine decisions.

## 43. Reviewer Sign-Off Template: What Was Actually Approved?

A good review record separates **technical feedback, conditions, and risk approval**.

~~~yaml
review_record:
  sddr_id: "SDDR-EXPORT-008"
  reviewed_revision: "revision-under-review"
  system_environment_scope: "production + DR export-v2"
  security_review_outcome: "CHANGES_REQUIRED"
  findings:
    - id: "F-01"
      issue: "Revoke during Running not verified"
      severity: "high"
      owner: "Billing Platform"
      closure_evidence: "fault-injection test and storage check"
    - id: "F-02"
      issue: "Worker effective database grants not measured"
      severity: "high"
      owner: "Platform Security"
      closure_evidence: "runtime grants and negative query"
  risk_acceptance:
    requested: false
    authorized_approver: null
    expiry: null
  next_review_trigger: "findings closure + retest"
  approval_record: null
~~~

This is an **illustrative unapproved review**, not real approval. It transitions to APPROVED/ACCEPTED only after findings close with evidence and authorized signers confirm.

### Separate Three Commonly Confused Milestones

1. **Design accepted:** the architecture may be implemented under specific conditions.
2. **Implementation verified:** the concrete code/policy/runtime version passed required tests and gates.
3. **Production operationally accepted:** rollout has monitoring, runbooks, and accountable owners; zero approved-scope blockers remain.

One milestone does not automatically satisfy the other two. In particular, an accepted design does not prove every service updated or every tenant received the right policy.

## 44. Final Submission Prompt: SDDR for Your Study System

To complete this lab, pick **one** problem from your hypothetical or exercise system:

1. Authorization for a multi-tenant export/download API.
2. Secret management and credential-read auditing across microservices.
3. Fail-secure policies during Policy/KMS Service outages.
4. Operational support privileges (break-glass) and evidence handling.
5. Database recovery guaranteeing deleted data does not resurrect.

**Submission requirements:** an SDDR following Section 31's template, including a trust-boundary diagram, at least three options, a threat–control mapping table, at least six testable invariants, five negative/fault tests, a residual-risk register, and rollout/recovery gates. Mark anything unconfirmed as **UNKNOWN + owner + verification plan**, never fabricating data.

### Self-Checking Your Output

Put yourself in the shoes of a newly onboarded engineer:

- Would you understand why this choice was made?
- Would you know where access is allowed and where it must be denied?
- Could you write a privilege-escalation test without guessing the author's intent?
- Would you know who decides if an unhandled exception arises?
- Would you know when to halt a canary if false permits appear?
- Would you know when the record expires and who updates it?

If all six questions have concrete answers backed by verification paths, the record achieves its goal of **communicating a verifiable decision**.

## 45. Conclusion

**Writing a Security Design Decision Record** turns security principles into **accountable architectural choices**. A strong SDDR never stops at "chose B": it documents **which assets are protected, against which threats, at which trust boundaries, why B beats A/C under stated criteria, what risks remain, and what must pass before production**.

In Northstar Ledger, the record establishes that export permissions must be checked at **enqueue, execute, and download**; queue messages grant no authority; workers require least-privileged data access; policy errors must fail secure; private files and audits require consistent contracts; and restores never resurrect revoked grants or files. The selected option holds only within **documented scope and assumptions**, while design acceptance and verified deployment remain two distinct milestones.

Remember three questions whenever authoring or reviewing a decision: **Which invariants does this choice protect? Which alternatives were evaluated and why rejected? What evidence proves the decision still holds when the system, permissions, or dependencies change?** Answering with a clear record, owners, tests, and lifecycle is how **Secure Design Principles** move from slogans into running architecture.
