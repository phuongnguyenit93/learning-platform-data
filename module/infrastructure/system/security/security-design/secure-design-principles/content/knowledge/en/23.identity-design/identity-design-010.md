# Designing Auditable Identity

## Learning Objectives

After this lesson, you will be able to:

- Explain what **auditable identity** is and how it differs from merely having login or storing access logs.
- Design identifiers that are **stable, unique within a defined scope, and independent of display names** for users, services, workloads, sessions, credentials, and jobs.
- Distinguish **initiating actor**, **authenticated principal**, **executing identity**, **delegated/on-behalf-of identity**, **affected target**, and **authorization decision point**.
- Build event models answering: **who did what, to which resource, under what authority, when, from where, what was decided, and whether the actual effect occurred**.
- Design audit flows across APIs, policy services, queues/workers, databases, storage, and control planes without losing identity context at trust boundaries.
- Protect **integrity, availability, queryability, and privacy** of audit trails without logging tokens, secret keys, or unnecessary sensitive data.
- Analyze concurrency, retries, timeouts, duplicate events, log ordering, and cases where business commits succeed while audit writes lag.
- Build threat models, positive/negative test matrices, acceptance criteria, and operational plans for auditable identity architectures prior to deployment.

## 1. What Is Auditable Identity?

**Identity design** defines how a system **identifies and authenticates** users, workloads, devices, or other actors. **Auditability** is the ability to reconstruct a security-relevant action from evidence that is **trustworthy, sufficiently complete within scope, linked, and resistant to unauthorized tampering**.

An identity designed for auditing must answer:

> Who actually initiated this change? Which identity authenticated? Which service executed it? What action was requested? Which policy allowed or denied it? Which object and state were affected? Does the system hold evidence of the final outcome?

This differs from a line like `User admin updated record`, because `admin` might be a shared role and `record` leaves the asset unknown. An `HTTP 200` log does not prove a database commit succeeded or an async job completed either.

**Auditable identity design** combines three pillars:

1. **Attributable identities:** trustworthy identifiers issued, verified, lifecycle-managed, and properly distinguishing subjects.
2. **Decision context:** who was allowed to act, whether acting on someone else's behalf, and which permissions/actions/resources/contexts were evaluated.
3. **Verifiable evidence:** events emitted, persisted, correlated, protected, and queried per policy.

Auditing never turns broken authorization into a secure system. It is the **detection, accountability, investigation, and operational verification** layer supporting core security principles.

### Quick Example

A support employee downloads a customer's invoice during incident troubleshooting:

- **Weak log:** `2026-12-03 admin downloaded invoice`.
- **Better evidence:** actor is a support user with a stable ID, appropriate session/MFA, approved support case, target tenant and invoice, action `invoice:read`, policy revision, `ALLOW` decision, executing workload, request/job correlation, and confirmation that bytes were served along the authorized path.
- **Avoid:** writing raw access tokens, bearer signed URLs, or invoice bytes into audit logs.

Not every system needs every field above. Choose **granularity proportional to impact, investigative needs, and data minimization**.

## 2. Auditable Differs from Verbose Logging

| Capability | What It Means | Signs It Is Missing |
|---|---|---|
| **Attribution** | Links actions to verified, appropriate identities | Logging only display names or shared `admin` |
| **Context** | Captures action, resource, tenant, reason, and relevant permissions/session | Generic `"success"` logs |
| **Correlation** | Joins requests, policy decisions, DB commits, jobs, and artifacts | Services emit unlinked isolated logs |
| **Outcome evidence** | Distinguishes attempted, denied, allowed, committed, and released data | `200 OK` treated as completion proof |
| **Integrity** | Prevents or detects unauthorized edits/deletions per threat model | Worker holds rights to delete its own logs |
| **Availability** | Audits continue capturing/querying under expected failure modes | Full audit queue silently drops events |
| **Privacy** | Sufficient evidence without leaking credentials or excess content | Dumping full request bodies or tokens |
| **Lifecycle** | Retention, access, recovery, legal hold, and deletion per policy | Logs kept forever, readable by anyone |
| **Verification** | Tests catch missing/wrong events and bypass routes | Dashboards show high volume with no completeness proof |

**High log volume does not equal good auditing.** A million lines full of emails, tokens, and URLs lacking stable IDs, commit outcomes, or authorization context hamper investigations while adding leakage risk.

## 3. Identities That Must Be Distinguished

One request can involve **several identities playing different roles**. Collapsing them into one `user_id` corrupts investigations.

| Role | Question | Example |
|---|---|---|
| **Initiating actor** | Who/what triggered the business request? | Employee A clicks "Export" |
| **Authenticated principal** | Which credential/session was verified? | `user-71` via configured IdP |
| **Effective subject** | Whose permissions is policy evaluating? | A, or a separately authorized service |
| **Delegator / on-behalf-of** | Is someone delegating under controls? | API creates job on behalf of A |
| **Executing workload** | Which process/service actually touched resources? | `invoice-export-worker/prod` |
| **Policy decision point** | Which component/policy rendered the decision? | Policy service revision `p-42` |
| **Target subject** | Whose identity is modified (for identity admin ops)? | User B assigned a role |
| **Resource owner / tenant** | Which data scope owns the target? | Tenant C's invoice |
| **Approver** | Who approved a privileged task per workflow? | Support reviewer other than A |

**A valid service identity never identifies the end user.** If workers log `actor=export-worker` for all jobs, audits cannot trace who requested them. Logging only `actor=user-A` without the executing workload obscures machine-permission bugs.

### Do Not Confuse Audit Trails With Absolute Non-Repudiation

Application logs provide valuable operational evidence, yet **do not automatically establish cryptographic or legal non-repudiation**. If a signer key leaked, an account was hijacked, or clocks were unreliable, signed events still require broader investigation to determine who actually held the credential.

## 4. Stable Identifiers and Attributability Over Time

Audits look backward in time. Using email addresses, display names, nicknames, or Pod names as primary identity keys fails because they **change, get recycled, or collide**.

### Identifier Principles

1. **Immutable/stable IDs** within an issuing scope: never recycle a deleted user's ID for someone new.
2. **Explicit namespace/issuer:** ID `123` from IdP A is not ID `123` from IdP B.
3. **Separate IDs from labels:** names, emails, and display roles can change; reference IDs must never silently change.
4. **Tenant context:** one person may belong to multiple tenants with different roles at different times.
5. **Logical workload ID differs from instance ID:** `export-worker/prod` differs from a specific Pod or deployment version.
6. **Conditional credential linkage:** credential/token IDs or fingerprints must not be stored as usable bearer secrets; use non-login references.
7. **Record attribute history:** role grants/revocations, tenant membership changes, user merges, renames, and deprovisioning need corresponding events/metadata.
8. **Scope disclosure:** even stable IDs can be identifying data; restrict who can read them.

### Why Email Should Not Be the Sole Actor Key

```text
Day 1: "admin@example.test" belongs to user-17, who approves request J1.
Day 20: user-17 leaves the org; email is reassigned.
Day 25: user-92 takes email "admin@example.test".

Audit with email only -> easily misattributes decision J1 to user-92.
Audit with issuer + stable subject ID -> distinguishes user-17 and user-92.
```

### Namespaced Identifier Example

```json
{
  "principal_ref": {
    "principal_type": "human",
    "issuer_ref": "approved-corporate-idp",
    "subject_id": "usr-opaque-017",
    "tenant_context": "tenant-A"
  }
}
```

Keep raw tokens, unverified JWT claims, and unnecessary personal data out of `principal_ref`. When strong privacy is required, events can use **pseudonymous references** backed by tightly restricted lookup tables, preserving authorized investigative traceability.

## 5. Authentication Does Not Equal Authorization or Complete Auditing

A request carrying a validly signed token only proves **a claim set was verified in context**. The system must still decide user permissions on the resource and any extra constraints.

Example:

```text
Identity verification:
  issuer = trusted-idp
  subject = user-A
  audience = invoice-api
  credential status = valid

Authorization request:
  principal = user-A
  action = invoice:export
  resource = invoice-B1, tenant-B
  context = tenant-A membership + policy state

Decision:
  DENY

Outcome:
  no export job and no bytes of invoice-B1
```

Audits must separate **authentication events**, **authorization request events**, **decisions**, and **outcomes**. Logging only successful logins misses whether unauthorized object access was blocked or allowed.

### States to Express Distinctly

| State | Meaning | Evidence |
|---|---|---|
| `ATTEMPTED` | Operation requested | Request/command reached boundary |
| `AUTHENTICATED` | Identity verified | Verifier result |
| `AUTHORIZED` | Decision permitting exact action/resource | Decision ID + policy revision |
| `DENIED` | Policy refused | Decision + reason category |
| `INDETERMINATE` | Unable to decide due to error/missing data | Error category; never implies `ALLOW` |
| `COMMITTED` | Durable state mutation persisted | Transaction ID/version |
| `PUBLISHED` | Artifact/capability issued via valid path | Artifact ID/issuer event |
| `FAILED` | Incomplete or unknown execution result | Failure stage and reconciliation state |
| `REVOKED` | Grant/session/credential invalidated | Revocation event and effective scope |

**Never log `SUCCESS` prematurely** when a job was merely enqueued. The job might not run yet, be denied at execution, or finish only partially.

## 6. Lifecycle Identity Events to Audit

Auditable identity design extends beyond request handling. Many incidents begin when **trust or permissions are created, altered, or removed**.

### Event Class Matrix

| Event Group | Example | Critical Details to Retain |
|---|---|---|
| **Provisioning** | Create account, link IdP, create service identity | Requester, approver, issuer, scope |
| **Deprovisioning** | Disable user, revoke workload identity | Effective timestamp, affected sessions/tokens |
| **Authentication** | Login success/failure, MFA challenge, device binding | Principal ref if resolved, assurance, outcome |
| **Session lifecycle** | Issue, rotate, revoke, expire | Non-bearer session reference |
| **Credential lifecycle** | Issue, rotate, revoke signing keys/tokens/certs | Credential ref/fingerprint, owner, expiry |
| **Authorization** | `ALLOW`/`DENY`/`INDETERMINATE` on sensitive actions | Action, resource, tenant, policy revision |
| **Role/ACL changes** | Grant/revoke role, tenant membership, share grant | Actor, target, safe before/after, reason |
| **Delegation/impersonation** | Support customer access, token exchange | Initiator, approver, effective subject, scope |
| **Break-glass** | Emergency access activation | Approval, incident ID, TTL, session, outcome |
| **Service activity** | Workload calls privileged API, reads/writes storage | Caller workload + end-user/job context |
| **Policy/configuration** | Edit trust anchor, issuer, IAM, RBAC, authz rule | Who changed, object/version, approval, outcome |
| **Audit-system control** | Edit retention, lock audit, stop collector, change log read ACL | Control-plane actor, impact, approval |
| **Incident/recovery** | Bulk revocation, failover, identity store restore | Executor, timestamp, scope, verification |

Routine reads of public files need not be logged in heavy detail. Use **impact-based tiering**: failed logins can log safely to catch brute forcing; privilege changes and confidential data reads warrant stronger correlation and outcomes—balancing flood defense, cost, and privacy.

## 7. What Fields Make a Good Audit Event?

Design the **event contract** before picking a SIEM product. Events typically organize into:

- **Event identity:** server-issued event ID, schema version, event type, producer.
- **Timestamps:** UTC event time, collector receive time, and sequence/transaction reference where needed.
- **Identities:** actor, executing service, effective subject, target account/role if relevant.
- **Request:** action, resource, tenant, request/job ID, trust level of request origin.
- **Decision:** decision ID, outcome, policy revision, publishable reason code.
- **Outcome:** attempted/denied/committed/failed, resource version, artifact ref, correlation.
- **Protection:** sensitivity labels, retention class, and integrity metadata; zero secrets.

### Illustrative Event JSON

```json
{
  "event_id": "evt-opaque-729",
  "schema_version": "identity-audit.v1",
  "event_type": "authorization.resource_access",
  "occurred_at": "2026-12-03T03:15:19Z",
  "observed_at": "2026-12-03T03:15:20Z",
  "producer": {
    "service_id": "invoice-api",
    "environment": "production",
    "instance_ref": "instance-opaque-25"
  },
  "actor": {
    "kind": "human",
    "issuer_ref": "corporate-idp",
    "subject_ref": "user-A"
  },
  "executing_workload_ref": "invoice-api/prod",
  "effective_subject_ref": "user-A",
  "delegation_ref": null,
  "action": "invoice:read",
  "resource": {
    "type": "invoice",
    "id": "invoice-B1",
    "tenant_ref": "tenant-B",
    "version": 12
  },
  "policy": {
    "decision_id": "dec-opaque-8",
    "revision": "policy-42",
    "outcome": "DENY",
    "reason_category": "outside-authorized-scope"
  },
  "result": {
    "stage": "authorization",
    "effect": "NO_RESOURCE_ACCESS",
    "committed": false
  },
  "correlation": {
    "trace_id": "trace-opaque-91",
    "request_id": "req-server-88",
    "causation_event_id": "evt-opaque-728",
    "job_id": null
  },
  "retention_class": "security-decision",
  "contains_raw_credential": false
}
```

This is an **example schema**, not a universal industry standard. Values are synthetic. `contains_raw_credential=false` is an expected invariant—verify it with **structural and redaction tests**, never blindly trust the boolean.

### What Must Never Be Treated Automatically as Identity Sources

- Client-sent `X-User-Id`, `X-Service-Name`, or `X-Tenant-Id`.
- Unverified `email` or `displayName`.
- Unvalidated/unbounded caller-supplied `requestId`.
- Queue payloads containing `approved=true` or `actor="admin"` from unauthenticated producers.
- Decoded JWTs before verifying issuer, signature, audience, and expiry.

Untrusted inputs may be stored separately as **sanitized input diagnostics** for investigation, never marked as a verified actor.

## 8. Synchronous Flow: From Identity Verification to Audit Outcome

An HTTP request reading an invoice may pass through these points:

```mermaid
sequenceDiagram
    actor U as User A
    participant E as API / Identity verifier
    participant P as Policy evaluator
    participant D as Resource metadata
    participant S as Private storage
    participant AU as Audit collector
    U->>E: GET /invoice/B1 + credential
    E->>E: Verify identity, issue server request ID
    E->>D: Read authoritative B1 metadata
    D-->>E: B1 belongs to tenant B
    E->>P: Decide(A, invoice:read, B1)
    P-->>E: DENY + decision ID + revision
    E->>AU: Audit: actor A, workload E, action, B1, DENY
    E-->>U: No bytes or usable download link
    Note over E,S: Storage must not be used to release B1 content
```

### Which Components Emit Audits?

- **Identity boundary** emits authentication/session results per contract.
- **Policy decision point (PDP)** may emit evidence of policy evaluations.
- **Policy enforcement point (PEP)** logs enforced requests/decisions and resulting outcomes.
- **Database/storage** can emit independent access/transaction evidence per IAM and config.
- **Audit aggregation layer** collects, secures, and correlates events.

Avoid making every service emit identical events and **double-counting them as multiple actions**. Assign a **source of truth per stage**, unique event IDs, and deduplication rules.

### Why Logging Only at the PDP Is Insufficient

The policy service may accurately log `DENY`, while a legacy endpoint reads storage directly. PDP logs never prove the PEP blocked execution. You need integration/E2E tests and execution-path evidence, not just decision-engine logs.

## 9. Asynchronous Flow: Preserving Identity Across Queues and Workers

An export job created by user A, executed by worker W minutes later, and downloaded via an API can trigger **several distinct permission checks**.

```mermaid
flowchart TD
    A["User A: request export"] --> API["API: verify human identity"]
    API --> P1{"Authorize export resources"}
    P1 -->|"DENY/ERROR"| X["Create no authorized job"]
    P1 -->|"ALLOW"| J[("Job store: actor, scope, tenant, version")]
    J --> Q["Queue: job reference"]
    Q --> W["Worker with verified service identity"]
    W --> G{"Load job + validate effective scope"}
    G -->|"DENY/ERROR"| F["Fail without private output"]
    G -->|"ALLOW"| S[("Scoped storage read")]
    S --> OUT[("Private artifact")]
    OUT --> DL["Download API: authorize recipient"]
    API --> AUD[("Protected audit trail")]
    W --> AUD
    DL --> AUD
    X --> AUD
    F --> AUD
```

### Relationships to Preserve

1. **Job creator:** verified human principal/issuer at creation.
2. **Request authorizer:** decision ID, action, resource set, and policy revision.
3. **Job identity:** server-issued ID, version, state, and TTL/scope.
4. **Worker identity:** actual executing service/workload.
5. **Execution authorization:** execution-time policy evaluation outcome per policy.
6. **Output artifact:** ID, owner, scope, version, and publication time.
7. **Downloader:** actual person or capability used to retrieve the artifact.
8. **Causation chain:** which event spawned the job, which job built the artifact, which decision allowed download.

**Never attribute every action solely to the worker's actor.** The worker is the *executing workload*, while A may be the *initiating actor*, and both differ from any special-privilege approver.

### Events and Outcomes to Separate

```text
E1: export.requested      actor=A, workload=billing-api, job=J
E2: export.authorized     actor=A, decision=D1, scope=[A1]
E3: export.job_created    actor=A, committed job J, state=READY
E4: export.started        workload=W, job=J, effective actor=A
E5: export.execution_auth workload=W, job=J, decision=D2
E6: export.completed      workload=W, artifact=R, private
E7: export.downloaded     downloader=C, artifact=R, decision=D3
```

`E6` does not mean user A downloaded the file. `E3` does not mean the worker processed it. If `E4` replays, job stores and audit consumers need **deduplication/idempotency**.

## 10. Delegation, Impersonation, and Support Access

Products often let support agents or automations act for users. This is where audits most commonly **misattribute subjects**.

### Concepts

- **Delegation:** granting a subject bounded authority to act for or on behalf of another.
- **Impersonation:** mechanism to act under another entity's context, requiring strict controls; concrete representation varies by system.
- **Break-glass:** bounded emergency privilege with approvals/auditing/monitoring per policy.
- **Service acting on behalf of user:** workload executing with user actor and scope rather than turning into the user.

### Support Access Example

```text
initiating_actor: support-user-17
authenticated_actor: support-user-17
effective_subject: tenant-customer-42
delegation_grant: support-case-981 / invoice-read / expires-at
approver: security-reviewer-5 (if policy requires)
executing_workload: billing-api/prod
action: invoice:read
resource: invoice-A1
outcome: ALLOW / DENY / ERROR
```

Logging only `actor=tenant-customer-42` hides the support operator. Logging only `actor=support-user-17` without effective subject or delegation obscures where access came from.

### Controls

- Reject unverified `act_as=user-X` headers.
- Delegations require authority, scope, actor, resource, purpose, expiry, and revocation.
- Support users do not gain trust-anchor admin or full-tenant data downloads by default.
- Where separation of duties applies, approver must differ from initiating actor per policy.
- Access results and granted rights **must be audited independently**.
- Break-glass uses controlled workflows rather than an unowned shared admin account.

## 11. High-Impact Identity Operations

Operations changing **who is trusted or who holds permissions** often matter more than routine reads. Record **how privileges were created**, not just the final state.

| Action | Details to Audit | Pitfalls to Avoid |
|---|---|---|
| Create service identity | Owner, environment, issuer, initial permissions, approver | Logging only account name |
| Grant admin role | Actor, target, tenant/scope, policy, approval, version | Logging generic "updated user" |
| Revoke role | Before/after grant, effective time, affected sessions | Treating a field flip as full revocation |
| Change trust anchor/issuer | Editor, object/config version, approval, rollout outcome | Logging raw private keys |
| Rotate credential | Controlled ref/fingerprint, affected workload, outcome | Logging new tokens/keys |
| Disable MFA / edit recovery | Actor, target, verification method, reason category | Logging recovery secrets |
| Edit IAM/RBAC policy | Principal, resource, actions, redacted before/after diff | Letting admin roles delete audits |
| Create access/share grant | Grantor, grantee, action/resource, expiry, delegated scope | Putting bearer links in logs |
| Start break-glass session | Incident, authorizer/approver, TTL, operations | Shared untraceable credentials |
| Delete account | Actor, target stable ID, deprovision steps, retention action | Reusing deleted IDs |

### Role-Change Event Example

```json
{
  "event_type": "identity.role_grant.committed",
  "actor_ref": "security-admin-19",
  "target_subject_ref": "user-77",
  "tenant_ref": "tenant-A",
  "role": "invoice-approver",
  "old_membership_version": 11,
  "new_membership_version": 12,
  "approval_ref": "change-opaque-123",
  "decision_ref": "authz-dec-302",
  "effect": "COMMITTED",
  "credential_or_secret": null
}
```

Depending on the threat model, store a **redacted diff** instead of raw config objects. What matters is tracing **which privilege changed, by whom, under what approval, and whether it committed**.

## 12. Audit Contract: Accuracy, Completeness, Integrity, and Privacy

A trustworthy audit trail upholds these **invariants**:

1. Every committed sensitive identity change has an outcome record linked to the transaction or authoritative result source.
2. `DENY` events are never logged as granted access; `ALLOW` events do not prove a side effect committed.
3. Client-declared users never become verified actors without authentication.
4. Events carry owner, schema version, event ID, timestamp, action, outcome, and resource ref within required scope.
5. Services running with normal privileges cannot edit or delete ingested audit events.
6. Credentials and bearer capabilities never appear in logs or error payloads.
7. Missing mandatory audit evidence is handled via **pre-designed failure policies**, never silently ignored.
8. Audit readers are scoped by permissions, never viewing all tenants just because they read logs.

### Events Must Reflect Real State

If an API emits `role_grant.committed` **before** the DB transaction commits and the transaction rolls back, audits falsely claim privileges were granted. If the DB commits and the process crashes before logging, audits miss the event.

Designs need **transactional correlation**, especially for high-impact outcome events.

## 13. Transactional Outbox and "Commit Succeeded, Audit Failed"

In distributed systems, databases and audit brokers rarely **share one atomic transaction**. A common pattern is the **transactional outbox**: write the business mutation and the audit/outbox record inside the same DB transaction; a relay publishes outbox rows to the audit sink post-commit.

```mermaid
sequenceDiagram
    participant API as Role management API
    participant P as Policy
    participant DB as Identity DB + Outbox
    participant REL as Outbox relay
    participant AUD as Audit sink
    API->>P: Authorize admin role grant
    P-->>API: ALLOW
    API->>DB: Begin transaction
    API->>DB: Conditional role update
    API->>DB: Insert role_grant.committed event in outbox
    DB-->>API: Transaction committed
    API-->>API: Respond with committed outcome
    REL->>DB: Read pending outbox entry
    REL->>AUD: Deliver idempotent event
    AUD-->>REL: Ack accepted
    REL->>DB: Mark delivered
```

**Benefit:** if the DB transaction rolls back, neither the role grant nor the outbox event persists. If the audit sink is temporarily down, the outbox preserves the event for later delivery.

**Limitations to understand:**

- Outboxes guarantee consistency **only within the same transactional store**. Cloud IAM mutations or external calls may need separate workflows/reconciliation.
- Relays can deliver **duplicates** if acks drop; audit sinks must deduplicate by event ID or explicitly handle at-least-once delivery.
- Never claim **end-to-end exactly-once** simply by using an outbox.
- Audit sinks can lag or disconnect; monitor backlogs and deadlines.
- Protect outbox tables and DBs from accounts able to delete or edit rows arbitrarily.
- If policy mandates audit durability before proceeding, specify clear **durability** (e.g., outbox commit) and **availability** guarantees rather than fire-and-forget async logging.

### Auditing Denials Before Transactions

Denied requests usually have no business transaction. Still emit `authorization.denied` through a separate pipeline with failure/flood controls matching sensitivity. Never assume denial events sit inside business outboxes that only run after `ALLOW`.

## 14. When the Audit Pipeline Fails: Policy-Driven Fail Secure

No single rule like "block everything if the SIEM goes down" fits all systems. Distinguish **which events are mandatory to proceed**.

| Action | When Audit Sink Is Temporarily Unavailable | How to Evaluate |
|---|---|---|
| Routine failed login | May keep denying logins while buffering/logging safely per design | Keep brute-force defense; monitor dropped events |
| Low-sensitivity data read | May allow per policy with suitable telemetry/buffering and accepted risk | Never skip AuthZ due to audit loss |
| Sensitive data read requiring trail | May demand durable evidence before releasing data | Align with policy and impact |
| Admin role grant / trust-anchor edit | Typically requires durable audit record co-committed with change | Avoid untraceable privilege changes |
| Break-glass | Needs pre-planned independent/high-availability auditing | Never create "no-log emergency" backdoors |
| Async report export | Durable job/outbox record plus outcome reconciliation | Never mark completed upon enqueue |
| Audit event retries | Idempotent and resource-bounded | Never double-count the business action |

**Crucial rule:** failure branches **must never grant extra permissions** or report inaccurate outcomes. For actions requiring mandatory durable auditing, if durability cannot be met, **do not commit the action** or follow approved emergency runbooks—never silently drop logs.

### Backpressure and Availability Protection

Attackers can trigger millions of failed logins to fill disks or pipelines. Systems need:

- Bounded payloads, structured fields, event sizes, and rate controls per threat model.
- Quota-bounded queues/buffers prioritizing critical event classes.
- Alerts whenever audit drops, retries, or backlogs spike—never fail silently.
- Protection against log injection or query-system crashes via client-controlled log values.
- Appropriate separation between audit pipelines/resources and business writes.
- Recovery playbooks when collectors or audit storage fail.

Never mitigate log flooding by **dropping admin privilege-grant events**. Classify events and reserve capacity by risk.

## 15. Audit Trail Integrity and Tamper Resistance

Logs stored inside the same DB under the same admin role as the app can be altered or wiped by a compromised component. Audit integrity must match the assumed attacker.

### Protection Layers

| Control | Value | Limitations |
|---|---|---|
| **Append-only API** | Apps only add events via API | Admins with backend access might still alter |
| **Separate audit identity** | Producers lack delete rights on ingested events | Collector/store owners still need protection |
| **Write-once / retention locks (where supported)** | Limits edits/deletions within retention window | Understand admin overrides, cost, legal holds |
| **Integrity hashes/signatures** | Detects payload tampering per design | Doesn't stop deleting whole history without external anchor |
| **Hash chaining** | Detects gaps or mid-chain alterations | Vulnerable to full rewrite if attacker holds key/anchor |
| **Independent timestamps/sequences** | Helps verify ordering, lag, and gaps | Clock skew persists; distributed events arrive out of order |
| **Audit replication/backups** | Supports post-incident recovery | Copies also require ACLs, retention, and integrity |
| **Separation of duties** | IAM editors cannot arbitrarily wipe IAM change logs | Highly privileged operators remain a risk to govern |
| **Continuous reconciliation** | Compares logs against live DB/state/IAM | Misses unlogged stealth mutations without independent state |

**Never claim hash chains alone make logs "unforgeable."** Tamper resistance depends on key custody, external anchors, admin roles, and independent cross-source reconciliation.

### Multi-Source Evidence Chains

For changing user B's role:

- App API event: who requested and policy outcome.
- Identity DB transaction/outbox: committed role version.
- Control-plane event: if real role is cloud IAM, backend confirmation of change.
- Audit collector: receipt, timestamp, hash/receipt per design.

These sources are not truly independent if they share a single all-powerful account. Explicitly document **trust boundaries and privileges of each source**.

## 16. Time, Ordering, and Correlation

In distributed systems, events arrive **out of real execution order** due to queues, retries, network delays, or clock skew.

### What to Store

- `occurred_at`: when the producer recorded the event (system-standard UTC).
- `observed_at`: when the collector ingested it.
- `event_id`: immutable/unique ID within design scope.
- `request_id`, `job_id`, `trace_id`: links execution across services.
- `causation_event_id`: directly triggering parent event where determinable.
- `transaction_id`/`resource_version`: reconstructs exact mutation order at the data source.
- `sequence`: per-stream/per-resource monotonic counter where supported.
- `producer_id` and `environment`: isolates events across systems.

### Assumptions to Avoid

1. Two differing timestamps **do not prove** global order under clock skew.
2. Later `observed_at` does not mean the event occurred later.
3. `trace_id` may be caller-injected or spoofed; validate/originate cleanly and never treat it as authority.
4. Duplicate event arrival does not mean the business action ran twice.
5. A missing event might reflect pipeline lag, loss, or a bypass route—never immediately assume the action didn't happen.

**Sound investigations** combine event timestamps, commit sequences, resource versions, source evidence, and ingestion lag.

## 17. Privacy, Data Minimization, and Audit Retention

Audit trails carry sensitive data: IPs, devices, accessed resources, emails, tenants, activity patterns, and MFA outcomes. Thus **logs are themselves a sensitive datastore requiring protection**.

### Design Principles

- Log **reference IDs** when sufficient; omit raw PII, file contents, and tokens.
- Never log passwords, MFA OTPs/secrets, refresh tokens, bearer JWTs, cookies, or active signed URLs.
- Log **reason categories** instead of dumping full policy inputs containing sensitive values.
- Separate security events from product analytics; avoid repurposing audit data freely.
- Enforce **RBAC/ABAC, tenant scoping, and break-glass** on audit readers.
- Define retention per event class, legal/organizational obligations, and investigative need—no single TTL fits all data.
- Support privacy rights, legal holds, and deletion/pseudonymization within legal and system bounds rather than claiming everything stays forever.
- Filter audit exports shared with partners or tenants; never leak another tenant's events.
- Secure backups, replicas, search indices, and SIEMs—logs often leak there even when primary APIs are locked down.

### Redaction Example

```text
Avoid:
  actor_email: real.person@example.test
  Authorization: Bearer <raw-token>
  signed_download_url: https://...?...secret...
  request_body: { full_document_content: ... }

Consider:
  actor_ref: user-opaque-42
  credential_ref: token-fingerprint-or-jti-reference
  resource_ref: document-opaque-91
  action: document:download
  outcome: DENY
  reason_category: policy-scope-mismatch
```

**Token fingerprints** are safe only when the algorithm and output **cannot yield a usable credential or unauthorized correlation**. Avoid simple hashes of low-entropy secrets, and protect pseudonymization keys when used.

## 18. Python Design Pattern: Audit Context Separate from Client Data

This example shows a use case carrying **trusted identity context** and constructing structured audit events. It does not implement cryptographic verification, storage, or transactional outboxes itself.

```python
from dataclasses import dataclass
from enum import Enum
from typing import Protocol
from datetime import datetime, timezone
from uuid import uuid4


class Decision(Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    INDETERMINATE = "INDETERMINATE"


@dataclass(frozen=True)
class VerifiedPrincipal:
    issuer_ref: str
    subject_ref: str
    tenant_ref: str


@dataclass(frozen=True)
class VerifiedWorkload:
    service_id: str
    environment: str


@dataclass(frozen=True)
class IdentityAuditContext:
    actor: VerifiedPrincipal
    workload: VerifiedWorkload
    request_id: str
    correlation_id: str
    delegated_scope_ref: str | None = None


@dataclass(frozen=True)
class Resource:
    id: str
    tenant_ref: str
    version: int


class Authorizer(Protocol):
    def decide(self, actor, action, resource) -> Decision:
        ...


class EventRecorder(Protocol):
    def append(self, event: dict) -> None:
        ...


def make_audit_event(context, action, resource, outcome, decision_ref):
    return {
        "event_id": str(uuid4()),
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "event_type": "authorization.decision",
        "actor_ref": context.actor.subject_ref,
        "actor_issuer_ref": context.actor.issuer_ref,
        "executing_workload_ref": context.workload.service_id,
        "environment": context.workload.environment,
        "action": action,
        "resource_ref": resource.id,
        "resource_tenant_ref": resource.tenant_ref,
        "resource_version": resource.version,
        "outcome": outcome,
        "decision_ref": decision_ref,
        "request_id": context.request_id,
        "correlation_id": context.correlation_id,
        "delegation_ref": context.delegated_scope_ref,
    }
```

**Limitation:** `VerifiedPrincipal`/`VerifiedWorkload` are just dataclasses. In Python, callers in the same process can construct lookalike objects. A **trust boundary** must construct context from real proof and reject serialized client objects matching the schema.

### Illustrative Authorization and Audit Path

```python
# Pseudocode; error types, metadata repo, and event sink need implementation.
def read_sensitive_resource(context, resource_id, repo,
                            authorizer, storage, audit):
    resource = repo.get_authoritative(resource_id)
    if resource is None:
        # May log denied/not-found with filtered resource ref,
        # without disclosing resource existence to caller.
        raise NotFoundOrForbidden()

    try:
        decision = authorizer.decide(
            context.actor, "resource:read", resource
        )
    except PolicyUnavailable:
        decision = Decision.INDETERMINATE

    # Only a valid ALLOW decision may proceed.
    event = make_audit_event(
        context=context,
        action="resource:read",
        resource=resource,
        outcome=decision.value,
        decision_ref="server-policy-decision-reference",
    )

    # If policy requires durable auditing prior to reading,
    # audit.append must satisfy the system's durability contract.
    audit.append(event)

    if decision is not Decision.ALLOW:
        raise NotFoundOrForbidden()

    # Real storage must enforce matching scope/version/IAM.
    # The event above is decision evidence, NOT proof bytes
    # were served; actual outcome needs its own event.
    return storage.read_scoped(resource.id, resource.version)
```

**Caution:** the snippet uses synchronous `audit.append` assuming the operation may proceed only after meeting audit durability. In production, denied events, success/failure access events, and outboxes may carry **different policies**; if the audit sink times out, surface unknown outcomes rather than retrying infinitely or granting improper access. Full exception and side-effect handling are omitted here.

### Execution Outcome Differs from Permission Decision

If `storage.read_scoped` fails, **the decision was `ALLOW`, yet the read failed**. Emit or reconcile an independent execution-result event with status `FAILED`; never cite a decision event as proof that data was read.

## 19. Atomic Role Change and Outbox Auditing Pattern

For role edits, `COMMITTED` events must be tied to the state-writing transaction:

```python
# Pseudocode, not directly runnable: DB interface must guarantee
# role mutation and outbox insertion share one transaction.
def grant_role(actor, target, role, tenant, expected_version,
               policy, db, event_factory):
    decision = policy.check(
        actor=actor,
        action="identity:grant-role",
        target=target,
        tenant=tenant,
        role=role,
    )
    if decision is not Decision.ALLOW:
        raise NotAuthorized()

    with db.transaction() as tx:
        before = tx.get_membership_for_update(target, tenant)
        if before.version != expected_version:
            raise VersionConflict()

        after = tx.grant_role_conditional(
            target=target,
            tenant=tenant,
            role=role,
            expected_version=expected_version,
        )
        if after is None:
            raise VersionConflict()

        tx.insert_outbox_event(event_factory.role_grant_committed(
            actor_ref=actor.subject_ref,
            target_ref=target,
            tenant_ref=tenant,
            role=role,
            previous_version=before.version,
            new_version=after.version,
        ))

    # Transaction commit completed.
    # Relay delivers outbox asynchronously; may lag or duplicate.
    return after.version
```

**What this demonstrates:** mutating permissions and writing outbox events atomically; a DB rollback cannot leave a bogus `role_grant.committed` event in systems honoring this contract.

**What remains unproven:** race conditions between policy and update, real DB permissions, outbox delivery, sink retention, and threat models where a DBA can wipe both events and data. Pair with optimistic versioning, independent audit trails, isolation, and integration tests.

## 20. Anti-Patterns That Make Identities Unauditable

| Anti-pattern | Why Dangerous | Remediation |
|---|---|---|
| Multiple staff share one `admin` account | Cannot attribute actions to individuals | Individual human identities, audited approvals/break-glass |
| Email/name as sole ID | Mutable and recyclable | Stable issuer+subject references |
| Workers log only `service=worker` | Loses initiating actor and delegated scope | Audit workload, actor, and job |
| Trusting client `X-User-Id` | Spoofed actors | Verified principals from AuthN boundary |
| Valid token ⇒ skip object authz | Confuses AuthN with AuthZ | Explicit principal/action/resource/context checks |
| Logging `ALLOW` as "completed" | Ignores commit/side effects | Separate decision and execution outcomes |
| Raw DB/storage access bypassing PEPs | API-only auditing misses backdoors | Complete mediation + data-plane access evidence |
| Logging only successful requests | Hides denials, probing, failed grants | Record attempted/denied/failed categories |
| Logging all request bodies/tokens | Turns audits into a credential leak | Schema allowlists + redaction tests |
| Outbox without monitoring relay lag | "Durable" yet unobservable | Backlog metrics, retries, reconciliation |
| App has permission to delete audit store | Attacker erases tracks post-compromise | Separate permissions, retention locks, independent logs |
| Using client timestamps for true ordering | Spoofable / clock-skewed | Server timestamps + sequences/resource versions |
| No events for IAM/trust-policy edits | Invisible privilege expansion | Control-plane audits and versioned changes |
| "Unlogged" break-glass | Unaccountable privileged path | Policy-bound approvals and independent auditing |
| Different event ID on every retry | Consumers double-count one action | Stable source event IDs and deduplication |
| Treating correlation IDs as authority | Callers forge trace IDs to gain trust | Correlation is strictly for tracing, never AuthZ |
| `DENY` events leak private object details | Discloses existence/data via logs | Minimal metadata and restricted audit access |
| Ignoring SIEM/backup copies | Logs leak through secondary stores | IAM/retention/redaction across full lifecycle |

## 21. Threat Modeling: From Identity Attacks to Audit Tampering

Even with auditable identities, systems face malicious clients, compromised workloads, broad operators, and disrupted log pipelines.

### Core Questions

- Can attackers **attribute their actions to another user** via headers, sessions, or subjects?
- Can an **executing workload hide** behind a shared service account?
- Can a validly signed token with the **wrong audience/tenant** write misleading actor logs?
- Can an admin both grant permissions and edit/delete the audit record of that grant?
- Which paths **bypass the collector**: direct storage, backups, queue consumers, legacy routes, control planes?
- If the audit sink disconnects, can sensitive mutations **commit unrecorded** outside policy?
- Can an attacker flood failed-login events to degrade availability or drop high-priority events?
- Do audit logs become a **more exposed PII/token/signed-URL store** than the primary app?
- If a role is revoked after a job ran, can you still reconstruct who ran it, under which authority, and when?

### Threat Matrix

| Scenario | Threatened Invariant | Consequence | Controls and Testing |
|---|---|---|---|
| Client sends `actor_id=admin` | Actors must be verified | Misattribution / unauthorized actions | AuthN boundary, header-spoofing tests |
| Shared workload key leaked | Audits distinguish real services | Unknown source, huge blast radius | Per-workload identity, rotation |
| Job loses original actor | Delegation chain traceable | Unknown export requester | Job records + correlation/causation |
| Policy times out, endpoint reads anyway | `DENY`/`ERROR` never grants access | Data leak and contradictory events | Fail-secure E2E + side-effect checks |
| API logs success before commit | Outcomes match DB reality | False audit claims | Outbox/transaction tests |
| Relay delivers duplicate event | Single action not double-counted | Misleading investigations/alerts | Event ID + dedup tests |
| DBA deletes co-located audits | Evidence resists deletion | Concealed privilege grants | Independent audit sink + controls |
| Exception logs leak secrets | Zero credential emission | Stolen tokens reused | Redaction, error-path tests |
| Admin role granted without approval | Policy/SoD enforced | Privilege escalation | Approval bindings, audit checks |
| Break-glass skips logging | Emergency access remains accountable | Zero accountability | Mandatory audit path |
| Clocks skewed / late event arrivals | Accurate causal reconstruction | Misordered changes | Versions/sequences + dual timestamps |
| Log flood fills disk | Critical audits stay available | Lost events or DoS | Quotas/backpressure/priorities |
| Tenant A reads tenant B's events | Audits enforce AuthZ too | Sensitive operational leak | Tenant-scoped audit readers |
| Compromised service shortens retention | Cannot erase own trail | Evidence wiped | Privilege separation + control-plane audits |
| Audit signing key leaked | Integrity proofs untrustworthy | Forged signed events | KMS/HSM, rotation, independent anchors |
| Unbounded long retention | Privacy / data minimization | Elevated PII risk | Data classification + retention reviews |

## 22. Testing Auditable Identity: Unit, Contract, Integration, and E2E

### 22.1. Unit Tests

Verify event-construction and context-mapping logic:

- Never build `verified_actor` from unverified claims.
- Every event carries `event_id`, schema version, and matching action/resource/outcome.
- Users sharing display names yet holding distinct stable IDs **never merge**.
- `DENY`, `INDETERMINATE`, and timeouts never convert into `SUCCESS`.
- `ALLOW` events never assert `COMMITTED` without commit proof.
- Worker events preserve original actor, workload, and `job_id`.
- Redaction blocks raw tokens, secrets, and cookies from events.
- Retries reuse the same event ID per contract without inventing fake new actions.

### 22.2. Contract Tests

Components must agree on:

| Interface | What to Verify |
|---|---|
| Identity verifier | Issuer/subject/audience/expiry; no principal on failure |
| Policy adapter | `ALLOW`/`DENY`/`INDETERMINATE`, decision ID, revision, reason category |
| Audit event producer | Required fields, schema version, size limits, redaction |
| Audit collector | Producer AuthN, append policy, receipt/ack, deduplication |
| Job repository | Authoritative actor/scope/generation; ignores queue payloads |
| Transaction/outbox | Business commit and outbox record are atomic |
| Audit query API | Tenant scoping, masking, retention, investigator permissions |
| IAM/control-plane connector | Role/policy changes record accurate actor and outcome |

### 22.3. Integration and E2E Matrix

| ID | Test Case | Expected | Evidence |
|---|---|---|---|
| A01 | User A logs in validly | Audit records verified actor with exact issuer/subject | Auth service + sink |
| A02 | Forged token or wrong issuer/audience | Never logged as authenticated success | Verifier + event |
| A03 | Two users share email/display name | Stable subject IDs keep them distinct | Identity store + query |
| A04 | User A reads tenant B document | `DENY`; zero bytes; event logs actor/action/resource | API + storage + audit |
| A05 | Policy timeout | Zero access granted; error event in right category | Fault injection + audit |
| A06 | Admin grants valid role | DB change matches committed event | Transaction + outbox |
| A07 | Role grant DB rollback | Zero bogus committed events | DB + outbox |
| A08 | DB commits then relay crashes | Event remains in outbox and delivers later | Outbox + sink |
| A09 | Relay redelivers identical event | Deduplicated or clear at-least-once semantics | Event ID + consumer |
| A10 | Worker runs A1 export for user A | Audit captures both actor A and worker identity | Queue + job + audit |
| A11 | Forged message alters actor or scope | Worker never attributes fake actor or reads out of scope | Worker + storage |
| A12 | Break-glass data access | Incident/approval/TTL and evidence present | Admin + audit + approval |
| A13 | Support "act as B" without grant | `DENY`; effective actor unchanged | Delegation verifier |
| A14 | Operator attempts to delete audits | Blocked/alerted per policy | Audit ACL + alerts |
| A15 | Producer sends event with bearer token | Redacted or rejected; zero raw secrets persisted | Pipeline + logs |
| A16 | Tenant A queries tenant B audits | Returns zero B events | Query AuthZ |
| A17 | Audit sink down during admin grant | Follows durability failure policy without losing committed outcome | DB + queue + API |
| A18 | Trust anchor or service IAM modified | Control-plane event records exact identity/scope | Config version + sink |
| A19 | Out-of-order event arrival | Queries reconstruct using causal/transaction links | Replay + event metadata |
| A20 | Credential rotation/revocation | Actor/credential ref traceable per policy without leaking keys | Lifecycle test |
| A21 | Legacy API reads storage directly | Cannot bypass AuthZ/auditing per policy | Alternate route + storage log |
| A22 | Logout/revoke session then replay old token | No authenticated success past validity | Session store + auth |
| A23 | Simulated log flood | Backpressure engages without silently dropping priority events | Queue/metrics/sink |
| A24 | Audit retention expires | Data lifecycle enforces per policy and legal holds | Storage lifecycle |
| A25 | Job retries multiple times | Distinguishes attempts, executions, and committed effects | Job state + audit |
| A26 | Artifacts downloaded via signed URL | Links issuer/capability and downstream access within system limits | Issuer + storage access |

**Limitation to state clearly:** Not all storage providers return detailed downloader identities on presigned URL fetches the way an application API does. Because bearer capabilities can be forwarded, audits must separate **who issued the link**, **the intended recipient**, and **what the backend actually observed**—never claiming certainty about who clicked the link.

### Given–When–Then

```text
Given: User A holds a stable ID and server-issued request ID.
When: A requests reading document B1 and policy denies.
Then: Zero bytes or valid URLs are issued.
And: Audit records exact actor A, action, B1, DENY, and policy decision.

Given: An approved admin grants a role to user B.
When: The database commits the role change.
Then: A durable committed event links transaction and version.
And: Relay retries are not miscounted as multiple distinct grants.

Given: Export worker executes user A's job.
When: Worker processes the job from the queue message.
Then: Audit links actor A, worker workload, job, scope, and outcome.
And: Worker ignores self-declared actors in unverified messages.

Given: Audit collector is unavailable.
When: An operation requiring mandatory durable auditing runs.
Then: Action obeys the defined halt or durable buffer policy.
And: Never commits silently while losing mandatory evidence.
```

## 23. Illustrative Test Code

Unit tests catch mapping mistakes yet never replace integration tests against real identity issuers and audit sinks.

```python
# Pytest example showing goals; will not run as-is until exceptions,
# auth verifiers, publishers, and fixtures are implemented.
def test_audit_does_not_confuse_actor_and_workload():
    context = IdentityAuditContext(
        actor=VerifiedPrincipal(
            issuer_ref="trusted-idp",
            subject_ref="user-A",
            tenant_ref="tenant-A",
        ),
        workload=VerifiedWorkload(
            service_id="export-worker",
            environment="production",
        ),
        request_id="req-server-1",
        correlation_id="trace-1",
        delegated_scope_ref="job-J1",
    )
    resource = Resource(
        id="invoice-A1",
        tenant_ref="tenant-A",
        version=3,
    )

    event = make_audit_event(
        context, "invoice:export", resource, "ALLOW", "dec-1"
    )

    assert event["actor_ref"] == "user-A"
    assert event["executing_workload_ref"] == "export-worker"
    assert event["delegation_ref"] == "job-J1"
    assert event["resource_ref"] == "invoice-A1"


def test_event_must_not_contain_raw_credential():
    # Validators should inspect actual serialization and nested fields.
    event = {
        "event_type": "authn.login.failed",
        "actor_ref": "user-opaque",
        "reason_category": "invalid-credential",
    }
    serialized = str(event)
    assert "Bearer " not in serialized
    assert "refresh_token" not in serialized
    assert "password" not in serialized


def test_decision_event_is_not_commit_evidence():
    context = create_test_identity_audit_context()
    resource = Resource("invoice-A1", "tenant-A", 3)
    event = make_audit_event(
        context, "invoice:read", resource, "ALLOW", "dec-7"
    )

    assert event["event_type"] == "authorization.decision"
    assert event["outcome"] == "ALLOW"
    assert event.get("committed") is not True
```

**Especially note:** the second test is only a basic string check and **cannot prove zero secrets leak everywhere**; production testing needs schema allowlists, safe synthetic canary tokens injected into error branches, live log collectors, and copy-detection across sinks. Never use production secrets in tests.

## 24. Operational Metrics Showing Whether Audits Remain Trustworthy

An audit dashboard should monitor **evidence trustworthiness**, not merely events per second.

- **Outbox backlog and lag:** elapsed time from business commit to audit sink receipt.
- **Event ingestion success/failure:** receipts, retries, dead-letters, and drops by event type.
- **Schema validation failures:** events missing actor/action/outcome or carrying wrong versions.
- **Missing correlation:** percentage of jobs failing to link creator, execution, and artifact.
- **Anonymous/unknown actor ratio:** compared against activity norms; spikes demand investigation.
- **Credential/role changes:** trends in elevated grants, revocations, break-glass, and trust-anchor edits.
- **Denied sensitive attempts:** spikes per tenant/workload without leaking data onto broad dashboards.
- **Timestamp skew and late arrivals:** detects clock drift or network anomalies at log sources.
- **Tamper/permission alerts:** attempts to delete logs, shorten retention, alter read ACLs, or stop collectors.
- **Retention/backups:** retrievability of backups, legal holds, and lifecycle sweeps.
- **Redaction violations:** synthetic canary tokens or sensitive payloads detected in tests.
- **Cross-source reconciliation:** discrepancies between role grants in the source DB and committed audit events past deadline.

### Status Classification Template

```text
PASS:
  Required events were received/verified and causal links are complete.

PENDING:
  Business commit occurred and event is durable in outbox awaiting sink;
  lag remains within accepted bounds.

FAIL:
  Event missing past deadline, wrong actor/outcome, tampered/deleted,
  or leaked credentials.

UNKNOWN:
  Insufficient evidence or log source unreachable.

NOT_APPLICABLE:
  Event class not required for this flow, with approved justification.
```

**Never convert `UNKNOWN` into `PASS`.** A system designed for auditing must recognize when **the audit trail itself lacks evidence**.

## 25. Pre-Implementation Process for Designing Auditable Identity

### Step 1 — List Subjects and Authority Points

Catalog human identities, service identities, batch jobs, delegated subjects, support accounts, admins, policy issuers, and storage identities. Separate stable subject IDs, aliases, and credentials.

### Step 2 — Identify Sensitive Actions and Assets

Examples: logins, MFA resets, user creation, role grants, policy edits, credential issuance, private document reads, exports, signed URLs, break-glass, backups, and log deletion.

### Step 3 — Map Execution Paths and Trust Boundaries

Mark client → identity verifier → API/PEP → PDP → DB/storage → queue/worker → artifact → audit collector. Identify bypass routes and caller-supplied inputs.

### Step 4 — Write Invariants and Event Contracts

For each action, define who is allowed, which actor must be verified, which resource/scope is affected, which outcomes must log, and acceptable **durability/latency** bounds.

### Step 5 — Choose Linkage and Consistency Mechanisms

Use request/job/trace/causation IDs, policy decision IDs, and transactions/versions where needed. For critical state mutations, use outboxes—never emit `COMMITTED` before commit.

### Step 6 — Design Audit Store Protections

Scope producer/reader/admin permissions, separation of duties, append-only/retention, integrity, backups, locks, and controls over policy/retention edits; document limits of every control.

### Step 7 — Design Privacy and Lifecycles

Use field allowlists, redaction, pseudonymous IDs, event-tiered TTLs/retention, tenant-scoped audit queries, and mechanisms for deletion vs. retention obligations.

### Step 8 — Test Failures and Bypass Paths

Wrong issuers/audiences, spoofed headers, policy timeouts, DB rollbacks, audit relay crashes, duplicate retries, tampered job actors, expired support grants, SIEM outages, log floods, and direct storage/legacy APIs.

### Step 9 — Produce Acceptance Evidence and Owners

Maintain an **`invariant → event → producer → sink → query → test → owner`** matrix. When gaps surface, log risks and remediation plans instead of counting raw log volume.

## 26. Illustrative ADR for Identity Auditability

```yaml
# Illustrative architectural decision, not deployment configuration.
decision_id: ADR-IDENTITY-AUDIT-010
title: auditable-identity-and-durable-privilege-change-evidence
status: proposed
scope:
  - human-identity-and-sessions
  - workload-identity
  - role-and-policy-administration
  - delegated-support-access
  - async-export-jobs
invariants:
  - verified-principal-not-supplied-by-client-header
  - never-mix-actor-workload-effective-subject
  - privileged-commits-have-durable-linked-audit-record
  - denial-and-error-never-converted-to-allow
  - no-raw-credential-in-audit
design:
  - issuer-scoped-stable-subject-ids
  - structured-schema-versioned-events
  - job-request-causation-and-transaction-references
  - transactional-outbox-for-local-privileged-commits
  - separate-writer-reader-audit-administration-rights
  - category-based-retention-and-redaction
failure_policy:
  - block-sensitive-changes-if-mandatory-durability-unavailable
  - monitor-outbox-lag-and-audit-sink-errors
  - never-use-audit-failure-to-bypass-authorization
verification:
  - header-spoof-and-wrong-audience-tests
  - commit-rollback-outbox-tests
  - async-actor-propagation-tests
  - denied-request-side-effect-tests
  - audit-immutability-and-redaction-tests
  - retention-and-query-authorization-tests
residual_risks:
  - privileged-operator-or-source-store-compromise
  - clock-skew-and-delayed-event-delivery
  - bearer-capability-holder-attribution-limitations
  - independent-provider-control-plane-logging-gaps
owner: identity-security-and-platform-teams
```

## 27. Practice Exercise: Investigating an Unauthorized Export

**Context:** A company runs a multi-tenant invoicing SaaS. The API, export worker, and notification service share `platform-admin`. The IdP stores only emails with no stable IDs. When a user requests an export, the API enqueues `{"user":"admin@example.test","tenantId":"A","invoiceIds":["A1","B1"],"approved":true}`. The worker trusts the payload, reads object storage with bucket-wide machine privileges, and builds a ZIP. Logs contain only `export-worker completed`. Occasionally the DB commits a job while the audit publisher times out. Operations grants emergency support access via a shared account, and audit events sit in the same DB under a role that can delete them.

### Tasks

1. **Map the identity graph:** humans, user sessions, API workload, worker, storage identity, policy service, operators, approvers, and audit sink.
2. **Identify at least eight flaws:** shared accounts, recyclable emails, self-declared message actors, missing object-level authz, unverified job scope, uncorrelated outcomes, audit sink coupling, and deletable audits.
3. **Design stable IDs:** `issuer+subject` for humans, service ID/env for workloads, job ID/generation, and transaction/resource references.
4. **Design event schemas** for login, export request, policy decision, job creation, worker execution, ZIP publish, ZIP download, role grant, and break-glass.
5. **Write the safe export flow:** API authenticates actor and authorizes every object; queue carries only job reference; worker verifies its own identity, job scope, and policy; storage holds tight permissions.
6. **Separate `attempted`, `allowed`, `committed`, and `downloaded` events**, explaining when you can conclude data was actually released.
7. **Propose a transactional outbox and retry handling** for job/role events; define behavior when the audit sink is unavailable.
8. **Propose audit store protections:** append-only producers, scoped reader queries, SoD for audit admins, retention, and tamper checks.
9. **Write at least ten negative test scenarios**, covering spoofed headers, wrong audience, cross-tenant access, policy timeout, outbox rollback, relay retry, audit redaction, forged worker actor, expired support access, and audit deletion rights.
10. **Create a migration/investigation plan:** move off shared identities, attach actor/job context, audit credentials/roles, and handle historical log gaps where attribution is impossible.

### Solution Hints

- Never guess actors from emails or shared service accounts in legacy logs. **Mark uncertainty windows** and draw conclusions strictly within remaining evidence.
- Separate human principals, workload callers, delegated effective subjects, and object/tenant scopes. Client tokens or events never automatically create verified context.
- When the API creates jobs, store server-side actor/scope, decision IDs, and transaction/outbox records. Workers pull from authoritative sources.
- E2E tests must prove no ZIP ever includes `B1` when A lacks permission, even if the worker holds genuine credentials.
- Role-grant audits must bind to transactions, while denied/attempted events need an appropriate pipeline even without DB commits.
- Prevent app admins from deleting their own admin logs; break-glass requires actor, incident, approval, expiry, and monitoring.
- Minimize audit data: store reference IDs and reason categories rather than dumping tokens, invoices, or signed URLs.
- Where legacy systems lack stable IDs or correlation, never **fabricate unproven links** just to make reports look clean.

## 28. Common Misconceptions

**"Having login and JWTs makes identity auditable."** Insufficient. Valid tokens can exist while role changes, jobs, and storage accesses remain unlinked; authentication does not produce audit outcomes.

**"Logging email identifies the exact user."** Not always—emails change, recycle, or get shared; use stable issuer-scoped subject references.

**"A dedicated service account is enough to audit end users."** No. You also need initiating actor, delegated authority, and job context, not just the executing workload.

**"A `200` log proves the operation committed."** No. HTTP success, policy `ALLOW`, DB commit, and artifact delivery are distinct stages.

**"Hash chains make logs undeletable."** No. If an attacker holds permission to alter the chain, keys, and anchors, history can still be rewritten in under-protected setups.

**"Logging full request bodies gives the best investigations."** No. It leaks secrets/PII, adds attack surface, and inflates cost; investigation-driven schemas work far better.

**"Outboxes solve exactly-once everywhere."** No. They tie local transactions to durable events; relays can still duplicate deliveries and external calls need separate handling.

**"If the audit sink fails, the entire product must always shut down."** Not necessarily. Define policy per action class, sensitivity, and durability to avoid both silent log loss and needless outages.

**"UTC timestamps alone establish complete ordering."** No. Pair with transaction versions, event causation, and clock-skew/late-arrival handling.

**"Logging signed URL issuance proves who downloaded the file."** Not always, since bearer capabilities can be forwarded; distinguish issuer, intended recipient, and actual storage/endpoint observations.

**"No event means the action never happened."** You cannot conclude that across pipeline errors, bypass routes, or deleted logs; reconcile multiple sources and mark uncertainty.

## 29. Auditable Identity Design Checklist

- [ ] Stable IDs and clear issuers/namespaces exist for humans, services/workloads, target subjects, and critical jobs.
- [ ] Mutable emails/display names, client headers, and unverified tokens are never used as primary actor sources.
- [ ] Initiating actor, authenticated principal, effective subject, delegated scope, executing workload, and approver are distinguished.
- [ ] Action/resource/tenant/context authorization is evaluated separately from authentication.
- [ ] Event taxonomy covers provisioning, deprovisioning, login/MFA, sessions/credentials, roles, policies, delegations, and break-glass where relevant.
- [ ] Sensitive events carry event ID, schema version, producer, environment, actor, action, resource, outcome, and timestamps.
- [ ] Audits distinguish `attempted`, `denied`, `allowed`, `committed`, `failed`, and `published`/`downloaded` accurately.
- [ ] Policy decision IDs/revisions and PEP outcomes are linked where investigations require.
- [ ] Async jobs preserve actor/job ID/scope/generation and executing workload without trusting self-declared payloads.
- [ ] Correlation/causation IDs are governed and never treated as security authority.
- [ ] Resource versions/transaction refs verify commits and ordering when timestamps fall short.
- [ ] Critical privilege changes have durable evidence without emitting success events pre-commit.
- [ ] Outboxes/relays include idempotency, retries, backlog alerts, and reconciliation within design scope.
- [ ] Audit-sink failures follow action-tiered fail-secure/durability policies without bypassing AuthZ to keep serving.
- [ ] Producers cannot arbitrarily delete ingested audit records; reader/admin rights are separated appropriately.
- [ ] Tamper evidence, retention/locks/backups, and hash/signature limits are addressed in the threat model.
- [ ] Events omit raw passwords, MFA secrets, tokens, private keys, bearer signed URLs, and unnecessary sensitive data bytes.
- [ ] Audit queries/APIs and SIEMs/backups enforce access control, prevent cross-tenant queries, and implement retention/privacy rules.
- [ ] Control-plane audits track trust anchors, IAM/RBAC, service identities, retention policies, and emergency access.
- [ ] Positive/negative tests cover identity spoofing, wrong audience, policy timeouts, cross-tenant access, and support delegation.
- [ ] Tests cover DB rollback/commit, event retries, worker crashes, duplicates, out-of-order delivery, audit-sink loss, and log floods.
- [ ] Acceptance reconciles business DBs, jobs, storage, artifacts, and audits—not only HTTP `200`/`403` or line coverage.
- [ ] Missing, malformed, or unverifiable events are flagged `FAIL` or `UNKNOWN` per policy, never auto-marked `PASS`.
- [ ] Owners and re-review triggers exist for changes to IdPs, policies, service identities, queues, storage, event schemas, retention, or admin workflows.

## Conclusion

**Designing auditable identity** means structuring identities, authorization, and execution flows so security actions can be reconstructed from trusted evidence: **who initiated, which identity executed, what permissions were checked, which assets were affected, and whether the real outcome occurred**. It requires stable IDs, separating actors from workloads and delegated subjects, stage-aware event schemas, request/job/transaction correlation, tamper-resistant audit trails, and credential-leak prevention. For sensitive operations, transactional outboxes, event idempotency, failure semantics, and cross-source reconciliation keep **privilege changes** consistent with **evidence of those changes**. Combining **least privilege, secure defaults, fail secure, complete mediation, non-bypassability, minimized sharing, and defense in depth** delivers accountable identities without turning audits into data leaks or unchecked trust dependencies.
