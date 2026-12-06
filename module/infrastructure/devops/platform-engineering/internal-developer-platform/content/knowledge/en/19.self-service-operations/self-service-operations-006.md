# Enforcing Temporary Access Limits and Recording Operation Evidence

## Objectives and Context

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the Internal Developer Platform (IDP) is designed as **an internal product** helping developers self-create services, provision resources, deploy through golden paths, and operate using a service catalog, templates, self-service APIs, and policy guardrails. When a developer or on-call responder needs production access to investigate or run a day-2 action, the platform must answer two questions: **how long does this access exist, and what evidence proves who did what on which resource?**

The topic **“Enforcing Temporary Access Limits and Recording Operation Evidence”** belongs to the **Self-Service Operations** chapter. The lesson focuses on two linked capabilities:

- **Temporary access / Just-in-time (JIT) access:** granting permissions by need, identity, target, capability, and time limit; automatically expiring or revoking with verification.
- **Operation evidence / audit evidence:** structured recording of requests, reviews, grants, usage, changes, verification, and revocation; ensuring evidence has provenance, integrity, traceability, and data-policy protection.

An access grant with a TTL is not automatically safe if active sessions survive grant expiry, credentials are copied externally, or role bindings are never removed. Conversely, logging “access granted” does not prove real permissions matched the intended scope or that an operation succeeded. **Time limits, enforcement, and evidence must align at every layer.**

After this lesson, you will be able to:

1. Distinguish request, approval, grant/lease, credential, session, and operation lifetimes.
2. Design JIT grants bound to actor, service, environment, resource, capability, purpose, and TTL.
3. Set maximum bounds, idle timeouts, renewal/re-approval rules, expiration, and revocation propagation.
4. Build workflows for granting access, opening sessions, executing actions, revoking, and verifying access removal.
5. Design event schemas capturing actor, target, action, policy version, correlation, timestamps, and outcomes.
6. Protect audit evidence via access controls, append-only/tamper-evident storage, time synchronization, and access auditing.
7. Separate control-plane events, runtime/provider events, session records, and business outcomes.
8. Handle audit gaps, event duplication, ordering, late arrival, partial failure, and clock skew.
9. Apply retention, privacy, redaction, and legal holds to audit logs and recordings.
10. Test expired grants, orphaned sessions, copied credentials, scope changes, and missing evidence.

**Running scenario:** A developer on **team-inventory** needs temporary access to production **inventory-api** to investigate an incident. They are approved for `service.runtime.inspect` for a short window. The system must record who requested, who approved, which policy applied, where the grant took effect, which session opened, which operations ran, what happened, and whether access was genuinely revoked. A second scenario uses **notification-worker** to illustrate temporary permissions and evidence for scale/restart actions that affect message processing.

Service names, action IDs, endpoints, events, and timestamps in this lesson are **design examples**, not actual organizational configurations.

## 1. Why Combine Access Time Limits with Operation Evidence?

### 1.1. Time-Bound Access Reduces Exposure Windows

Production access is usually needed to accomplish a specific task: reading runtime status, running diagnostics, opening an investigation session, or executing a recovery action. Long-lived access increases risk:

- Leaked credentials can be exploited over an extended period.
- Personnel change teams or roles while old privileges linger.
- Access granted for one incident gets reused for unrelated purposes.
- Nobody knows which grants remain active yet unneeded.
- It becomes hard to determine who could access a system at a past point in time.

JIT ensures privileges exist only during the authorized work window. Still, **TTL only limits exposure time**; it does not replace least privilege, identity verification, approvals, or action controls.

### 1.2. Evidence Answers What Actually Happened

A self-service workflow has multiple stages:

| Stage | Evidence Question |
|---|---|
| Request | Who asked, why, and for which target and capability? |
| Policy evaluation | Which rule/version permitted or denied it? |
| Approval | Who approved, what scope, and when does it expire? |
| Grant | What actual entitlement was created, and in which IAM/runtime layer? |
| Session | Who opened a connection to which resource and when? |
| Operation | Which action ran, with what parameters, and with what side effects? |
| Verification | How was post-operation state verified? |
| Revocation | Were credentials/bindings/sessions invalidated? |
| Aftercare | Was there drift, residual impact, incident linkage, or follow-up? |

Recording only **“access granted”** fails to prove the user opened a session; recording only **“operation succeeded”** fails to prove access was revoked.

### 1.3. Both Capabilities Form One Control Chain

~~~mermaid
flowchart LR
    Need["Purposeful need"] --> Policy["Identity + scope + approval"]
    Policy --> Grant["JIT grant with TTL"]
    Grant --> Use["Session / operation"]
    Use --> Evidence["Sourced operation evidence"]
    Evidence --> Verify["Verify outcome"]
    Verify --> Revoke["Close session + revoke access"]
    Revoke --> Proof["Revocation proof"]
    Proof --> Review["Audit / aftercare"]
~~~

If a grant expires while a session remains active, time enforcement is incomplete. If a session closes yet audit records are lost, investigation and compliance accountability fail. **Every state transition must be enforced and appropriately evidenced.**

## 2. Distinguishing Lifetime Clocks

### 2.1. One Request Involves Multiple Clocks

Never use a single shared `expiresAt` field for the entire workflow. Multiple distinct lifetimes exist:

| Limit Type | Meaning | On Expiration |
|---|---|---|
| **Request TTL** | How long a request stays open awaiting review/use | Pending request closes or must be recreated |
| **Approval TTL** | How long an approval decision remains valid | Requires re-approval if grant not yet issued |
| **Grant/lease TTL** | How long the entitlement is allowed to exist | Block new sessions; revoke real permissions per contract |
| **Credential expiry** | When the control plane rejects the token/cert/key | Credential rejected after expiry |
| **Session maximum duration** | Max runtime of an already-opened connection | Terminate active session per policy |
| **Idle timeout** | Allowed period of inactivity | Disconnect session if transport detects idleness |
| **Operation deadline** | Time budget for workflow/action completion | Pause, cancel, or transition to remediation |
| **Evidence retention** | How long audit/evidence is kept | Delete/purge per retention policy unless under legal hold |

These clocks relate without needing to match. An approval may stay valid 10 minutes to open a session; the grant lasts 15 minutes; the session max duration is 12 minutes; the issued credential expires in 15 minutes. When a session reaches its limit, the system must **terminate the session**, not wait for credential expiry since an already-authenticated stream may persist.

### 2.2. Illustrative Timeline Model

~~~text
09:00:00  Access request created
09:02:00  Approval granted; approval valid until 09:12
09:03:00  JIT grant issued; grant valid until 09:18
09:04:00  Credential issued; expires at 09:18
09:05:00  Session opened; max duration 10 minutes
09:10:00  Idle timeout reached (if policy/transport supports it)
09:10:03  Session termination requested
09:10:05  Runtime connection closed
09:10:06  Grant revocation confirmed
09:10:07  Audit event records verified revocation
~~~

Timestamps are illustrative. A session may end earlier when the user disconnects, the incident closes, or policy revokes access. **A grant limit is not a recommended target duration**; it is a hard boundary enforcement must respect.

### 2.3. Wall-Clock Time vs. Monotonic Clocks

- Use **UTC timestamps** with explicit timezone offsets for cross-system auditing.
- Sync clocks via trusted time sources, monitor drift, and flag uncertain timestamps.
- Inside a process/session, use **monotonic clocks** for measuring durations/timeouts since wall clocks can jump during syncs.
- Record `issuedAt`, `notBefore`, `expiresAt`, `observedAt`, and `ingestedAt` with accurate semantics.
- Never infer causal order solely from timestamps across skewed systems; use sequences, correlation IDs, causal IDs, or workflow states.

An event arriving late in the audit pipeline does not mean the action happened late. Distinguish **when an event occurred** from **when the system ingested it**.

### 2.4. Maximum Caps and Default Lifetimes

Each capability needs explicit policy bounds:

- Maximum grant TTL by action, risk, and environment.
- Maximum session duration and idle timeout.
- Maximum renewal count or re-approval rules.
- Pending request and approval lifetimes.
- Grace timeout before unused grants self-cancel.
- Early-termination triggers: user revoke, incident close, owner revoke, role change, risk signals, or resource decommission.

Never let clients set `ttl=24h` if policy caps it at 15 minutes. The backend must compute **effective TTL** as the minimum of requested TTL, policy maximum, approval validity, and context deadline—or reject if the contract cannot be satisfied.

## 3. Designing JIT Grants and Least Privilege

### 3.1. Permissions Bound to Actor, Target, and Capability

An access grant should bind at least:

- **Actor:** subject identity, verified team/role, authentication assurance.
- **Purpose:** incident/change/ticket or structured justification.
- **Target:** service ID, environment, resource UID/revision, region/tenant.
- **Capability:** specific action ID such as `service.runtime.inspect`, `service.logs.read`, `service.process.exec.constrained`.
- **Data scope:** readable/exportable data classes and restricted fields.
- **Network/runtime scope:** target, port, namespace, API/resource, and execution profile where relevant.
- **Approval:** approver, policy decision, request fingerprint, and conditions.
- **Time:** issued/not-before/expiry, max session duration, renewal rules.
- **Evidence policy:** event types, audit destination, retention class, and recording rules.

A grant saying `production-access=true` is far too broad. It obscures whether the user can read logs, exec, attach, port-forward, change config, or administer databases.

### 3.2. Separating Permissions by Action

| Illustrative Permission | Granted Access | Must Not Be Inferred |
|---|---|---|
| `service.logs.read` | Read logs within approved scope | Export all logs, read secrets |
| `service.runtime.inspect` | View bounded metadata/health/process summary | `exec` into process |
| `service.diagnostic.run` | Run schema-typed diagnostic actions | Arbitrary shell/URL/SQL |
| `service.process.exec.constrained` | Run certified tools | Full interactive shell |
| `service.process.shell.interactive` | Policy- and target-scoped shell | Cluster admin or host access |
| `service.config.update` | Update config via contract | Edit arbitrary files inside container |
| `service.capacity.scale` | Scale within range/guardrails | Mutate other resources or bypass quota |
| `database.restore` | Execute approved restore workflow | Arbitrary queries or admin |

Permissions must be separated in both policy and runtime. A UI claiming “constrained exec” while actually granting full Kubernetes `pods/exec` shell without extra enforcement **misrepresents permissions**.

### 3.3. JIT Does Not Replace Least Privilege

Granting `cluster-admin` for 10 minutes still creates an enormous blast radius. Pick the smallest capability sufficient for the job, exact target, and minimal data scope. **Short duration does not make overly broad privileges safe.**

### 3.4. Example JIT Policy

~~~yaml
# Illustrative IDP policy; not a standard IAM/Kubernetes schema.
accessPolicy:
  id: inventory-production-runtime-inspect
  version: "3"
  match:
    serviceId: inventory-api
    environment: production
    capability: service.runtime.inspect
    actorRole: authorized-oncall
  conditions:
    requireMfa: true
    requireIncidentReference: true
    requireServiceOwnershipOrOncall: true
    requireAuditPipelineHealthy: true
  grant:
    maxTtlMinutes: 15
    maxSessionMinutes: 10
    idleTimeoutMinutes: 5
    maxRenewals: 0
    targetBinding: resolved-resource-uid
  evidence:
    requiredEvents:
      - access.requested
      - access.approved
      - access.granted
      - session.opened
      - session.closed
      - access.revoked
    retentionClass: privileged-access
~~~

Fields illustrate the concept. Real policies must be enforced across IAM/PAM/broker/runtime and the event pipeline, not just stored in a config file.

## 4. Grant Lifecycle: Issue, Use, Expire, Renew, Revoke

### 4.1. Access Grant State Machine

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DENIED: policy denied
    REQUESTED --> AWAITING_APPROVAL: review required
    REQUESTED --> APPROVED: policy auto-approval
    AWAITING_APPROVAL --> APPROVED: authorized approval
    AWAITING_APPROVAL --> EXPIRED: approval window ended
    APPROVED --> ISSUING: issue short-lived entitlement
    ISSUING --> ACTIVE: grant confirmed
    ISSUING --> ISSUE_FAILED: IAM/broker failure
    ACTIVE --> EXPIRED: grant TTL reached
    ACTIVE --> REVOKING: user/owner/policy revoke
    ACTIVE --> RENEWAL_PENDING: renewal requested
    RENEWAL_PENDING --> ACTIVE: revalidated and renewed
    RENEWAL_PENDING --> REVOKING: denied/expired
    EXPIRED --> REVOKING: cleanup/revoke actual binding
    REVOKING --> REVOKED: entitlement invalidated
    REVOKING --> REVOCATION_PENDING: cannot verify
    REVOCATION_PENDING --> REVOKED: reconciliation confirmed
    DENIED --> [*]
    ISSUE_FAILED --> [*]
    REVOKED --> [*]
~~~

**`EXPIRED` and `REVOKED` are not necessarily the same state.** Expired means policy says the grant may no longer be used; revoked means the system confirmed the actual entitlement/binding was invalidated. If a role binding lingers past expiry, state must show **REVOCATION_PENDING** until reconciliation succeeds.

### 4.2. Issuing Access Is More Than a Database Write

An issuance flow can include:

1. Verify actor, target, approval, and policy version.
2. Generate grant ID and effective scope.
3. Call IAM/PAM/runtime adapter to create a time-bound credential/role/binding.
4. Read back or verify the provider confirms the binding exists.
5. Emit `access.granted` with reference and expiry.
6. Transition grant to `ACTIVE` only after appropriate confirmation.

If an audit logs “granted” before the provider acts and the provider fails, evidence is wrong. If the provider creates the grant yet the API times out before receiving the response, **reconcile actual provider state** instead of blindly retrying and creating duplicate bindings.

### 4.3. Expiration and Revocation Are Workflows

When expiry hits:

- Block opening new sessions using the old grant.
- Revoke the role/binding or credential in the enforcement system.
- Terminate open sessions per policy and adapter capability.
- Verify tokens/certs/bindings are no longer accepted.
- Record expiration and revocation as separate events.
- If unverified, alert the owner and mark `REVOCATION_PENDING`.

Closing a portal/browser tab does not prove sessions or credentials ended. An authenticated connection can remain open even after the handshake token expires.

### 4.4. Renewal Must Be a New Decision

Renewals must never extend grants indefinitely by default. The flow should:

1. User provides justification and requested extension.
2. Verify the incident/task is still open and the actor remains authorized.
3. Re-resolve target/owner/revision and current policies.
4. Inspect risk signals, session state, and collected evidence.
5. Re-approve if capability, risk, or cumulative TTL crosses thresholds.
6. Issue a new lease or extend per provider contract; emit a distinct event.
7. Update session/credential deadlines appropriately and verify.

Never overwrite `expiresAt` on the old audit record to make it look as though the original grant lasted longer. **Renewal is a new decision and a new event**, preserving prior history.

### 4.5. Early Revocation When Context Changes

Triggers for revoking before expiry:

- Incident closed or task completed.
- Actor leaves the team, changes roles, is disabled, or loses authentication assurance.
- Service/owner changes or target is decommissioned.
- A newer policy version narrows permissions.
- Credential compromise or anomalous activity detected.
- Approver withdraws approval per policy.
- Session exceeds max duration or idle limits.

Revocation must record **trigger, initiating actor/system, timestamp, target, and outcome**. On credential exposure, downstream credential rotation/revocation workflows may also be needed, because closing a JIT grant does not un-read secrets already seen during the session.

## 5. Enforcing Time Limits Where Permissions Actually Apply

### 5.1. The Portal Is Not the Enforcement Point

Writing an `expiresAt` column in a portal database does not make IAM, Kubernetes, SSH, or cloud providers expire permissions automatically. The IDP must track **where each grant is enforced and how it expires/revokes**:

| Enforcement Layer | Time-Limiting Mechanism | What Must Be Verified |
|---|---|---|
| IAM/PAM role assignment | Temporary role binding or time-bound entitlement | Provider applied right subject/resource and auto-expires |
| Short-lived token | Expiring access token/certificate | Resource server actually rejects after expiry |
| Kubernetes RBAC | Managed RoleBinding/credential with cleanup | RBAC binding is gone; token holds narrow scope |
| SSH | Short-lived certificate/authorized principal | SSH server enforces validity policy and terminates sessions |
| Cloud console/session | Federation/session duration | Open sessions cannot outlive token expiry |
| Database/queue | Temporary principal/grant where supported | Old connection pools/sessions stop working |
| Session broker | Leases and max session duration | Active data channels disconnect at deadline |
| Application API | Scoped token or server-side grant checks | In-flight requests reauthorize rather than checking only once |

Not every provider supports native self-expiring grants. When creating bindings that require explicit cleanup, run a **lease controller/reconciler** that tracks, retries revocation, and alerts. Never claim permissions self-expire based solely on an unmonitored cron job.

### 5.2. Lease and Adapter Model

~~~yaml
# Example data model; not a standard provider schema.
grant:
  grantId: grant-781
  subject: user:developer-42
  capability: service.runtime.inspect
  target:
    serviceId: inventory-api
    environment: production
    resourceUid: runtime-resource-502
  issuedAt: "2027-02-01T09:03:00Z"
  expiresAt: "2027-02-01T09:18:00Z"
  providerBindingRef: iam-binding/bind-781
  state: ACTIVE
  policyVersion: "3"
  revokeRequired: true
~~~

Adapters should expose idempotent operations such as **ensureGrant**, **inspectGrant**, **revokeGrant**, and **verifyDenied**. If a provider times out right after creating a binding, reconciliation must detect the existing binding rather than creating duplicates. If `revokeGrant` times out, assume neither success nor failure—query actual state.

### 5.3. Multi-Layer TTLs Must Align

If a grant lasts 15 minutes while its credential lives 60 minutes, access can continue if the provider trusts the credential alone. Conversely, a 5-minute credential inside a 10-minute session breaks mid-session work. Design **effective expiry** so that:

- Credentials never outlive the grant's allowed window when representing that grant.
- Max session duration never exceeds grant/session policies.
- Backend refuses new sessions immediately upon grant expiry or revocation.
- Active sessions are terminated per policy rather than waiting for credential expiry to drop open channels.
- Provider bindings are actively revoked or use verified self-expiration.
- Event evidence records actual effective expiries, not merely requested TTLs.

Systems can experience clock skew or propagation lag. Build in appropriate **safety margins**, monitor revoke latency, and reject extensions that cannot uphold real-world bounds.

### 5.4. Orphan Grant Reconciler

A periodic or event-driven reconciler should detect:

- Expired grants whose provider bindings remain.
- Expired sessions whose connections stay active.
- Revoked credentials still marked `ACTIVE` internally.
- Requests that timed out after provider apply with indeterminate status.
- Bindings whose owner or target is no longer valid.
- Session records missing closed/revoked events after a reasonable grace period.

The reconciler must **check actual provider state**, clean up safely, and record evidence. Unrecoverable cases need alerts and explicit owners. Never delete grant records just to tidy a table; preserve history per retention policy.

## 6. Sessions and Operations Have Independent Lifetimes

### 6.1. Can One Grant Open Multiple Sessions?

Policies may allow one grant to open one session or multiple concurrent sessions. A safe default caps **maxSessions**; single-task grants can limit to one. If reconnection is allowed, revalidate actor, grant, target, and expiry—never allowing an old `connectionRef` to reopen a session after revocation.

Relationship hierarchy:

~~~text
AccessRequest
   └── ApprovalDecision(s)
         └── AccessGrant
               ├── Credential(s)
               ├── Session(s)
               │     └── SessionEvents
               └── Operation(s)
                     └── OperationEvidence(s)
~~~

An operation may execute asynchronously after the user submits it. Decide explicitly whether it is **allowed to continue after the session closes**. A scaling workflow can continue in the orchestrator after the browser closes; an interactive shell must terminate when the session expires. Never force all operations onto the same lifetime without considering semantics.

### 6.2. Session End Differs from Operation Completion

| Event | What It Proves | What It Does Not Prove |
|---|---|---|
| Session closed | Interactive channel ended | Action completed or rolled back |
| Grant revoked | No new access via that binding | Other credentials do not exist |
| Operation completed | Workflow reached terminal state | Business outcome is healthy |
| Verification passed | Defined checks succeeded | Zero unmeasured side effects |
| Incident closed | Accountable responder closed incident | Audits/evidence are complete |
| Evidence archived | Evidence moved to retention storage | Contents are accurate if input sources erred |

For example, a user launches an async diagnostic, closes the browser, and the grant expires. The diagnostic workflow can finish in the executor using its own service identity if permitted by contract, whereas interactive sessions must close. Evidence must link **initiating actor, executing service principal, operation ID, and authorized grant**.

### 6.3. Service Principal Identity Is Not User Identity

Orchestrators typically act via workload identities or service accounts. Audits must separate:

- **Initiating actor:** the human requesting or confirming.
- **Approver:** the authorizing reviewer, if any.
- **Executing principal:** the identity actually presented to the provider/runtime.
- **Target owner:** the service/team owning the resource.
- **System actor:** scheduler, expiry controller, reconciler, or automation.

Logging only the service account loses who initiated it; logging only the username loses which principal the provider saw. **Record both and their delegation relationship.**

### 6.4. Reconnects, Retries, and Concurrent Sessions

A dropped connection creates ambiguity: the browser disconnected while the server-side process lived on; retries opened a second session; a grant was revoked before the adapter saw the event. Enforce:

- Unique session IDs and connection generation/attempt IDs.
- Max concurrent sessions and bounded reconnect grace windows.
- Idempotency keys for session open/close calls where applicable.
- Server-managed heartbeats/lease renewals rather than trusting clients to extend indefinitely.
- Permission revalidation on reconnect.
- Orphan session cleanup, recording **UNKNOWN/RECONCILIATION_REQUIRED** when unverified.

Never assume a user is offline just because the browser closed; rely on broker/runtime signals.

## 7. Classifying Operation Evidence and Audit Events

### 7.1. Event Taxonomy

| Category | Example Events | Purpose |
|---|---|---|
| Request | `access.requested`, `access.cancelled`, `access.expired` | Who wanted what and when |
| Authorization | `policy.evaluated`, `access.denied` | Why permitted or denied |
| Approval | `access.approved`, `access.rejected`, `approval.expired` | Who decided within what scope |
| Grant | `access.granted`, `credential.issued`, `grant.renewed` | What entitlement was created |
| Session | `session.opened`, `session.heartbeat`, `session.closed`, `session.terminated` | Actual sessions |
| Operation | `operation.accepted`, `operation.started`, `operation.step.completed` | Requested/executed actions |
| Change | `resource.changed`, `config.applied`, `deployment.updated` | Provider/runtime-observed mutations |
| Verification | `health.checked`, `operation.verified`, `verification.failed` | Check outcomes |
| Revocation | `grant.expired`, `access.revocation.requested`, `access.revoked` | Access closure/revocation |
| Evidence | `evidence.created`, `evidence.redacted`, `evidence.archived` | Evidence lifecycle |
| Security | `policy.override`, `breakglass.used`, `suspicious.access` | Exceptions and risk detection |

Event names are illustrative. Maintain schema versions and compatibility rules rather than letting each service invent ad-hoc event names.

### 7.2. Structured Event Records

An evidence event should carry at minimum:

- **eventId:** unique identifier for deduplication.
- **eventType/schemaVersion:** event name and schema version.
- **occurredAt / observedAt / ingestedAt:** when it happened, when source observed it, and when audit pipeline ingested it.
- **actor:** subject, team/role, and authentication context where appropriate.
- **effectivePrincipal:** identity used at the provider/runtime layer.
- **target:** service/env/resource UID/region/tenant per data permissions.
- **action/capability:** action ID/version and operation ID.
- **authorization:** policy decision/version, approval reference, grant ID.
- **correlation:** request, incident, change, session, and trace IDs.
- **result:** state, status/error codes, provider response reference.
- **provenance:** source system, adapter, provider event ID, signature/sequence if used.
- **data classification:** sensitivity/retention label and redaction metadata.

Never stuff full stdout, payloads, credentials, or raw database responses into general events. Point to a separately protected evidence object for detailed contents.

### 7.3. Example `access.granted` Event

~~~json
{
  "eventId": "evt-acc-781-03",
  "eventType": "access.granted",
  "schemaVersion": "1.0",
  "occurredAt": "2027-02-01T09:03:00Z",
  "observedAt": "2027-02-01T09:03:01Z",
  "ingestedAt": "2027-02-01T09:03:02Z",
  "actor": {
    "subjectId": "user-42",
    "teamId": "team-inventory",
    "authnContext": "mfa"
  },
  "effectivePrincipal": "jit-role/inventory-runtime-inspect",
  "target": {
    "serviceId": "inventory-api",
    "environment": "production",
    "resourceUid": "runtime-resource-502"
  },
  "capability": "service.runtime.inspect",
  "grantId": "grant-781",
  "approvalRef": "approval-309",
  "policyVersion": "3",
  "expiresAt": "2027-02-01T09:18:00Z",
  "correlation": {
    "requestId": "access-req-309",
    "incidentId": "INC-321"
  },
  "source": {
    "system": "idp-access-broker",
    "providerBindingRef": "binding-781"
  },
  "result": "CONFIRMED"
}
~~~

This is illustrative JSON. Subject IDs and resource identifiers in audits must be protected per policy, not exposed universally to every developer.

### 7.4. Schema Versioning and Event Evolution

When adding fields or changing semantics:

- Version schemas or enforce published backward-compatibility rules.
- Consumers tolerate unknown fields while preserving raw events per policy.
- Never silently redefine an existing `eventType` to mean a different state.
- Maintain a migration/replay strategy for historical events.
- Test producers alongside audit queries and reports.
- Store schema version alongside each event so evidence remains interpretable years later.

A v1 `access.revoked` event may differ from v2 if v2 adds provider verification. Never read an old event and assume a verification field existed back when it was not captured.

## 8. Provenance, Integrity, and Tamper-Resistance of Evidence

### 8.1. Append-Only and Tamper-Evident Storage

Audit evidence only holds value if someone with production privileges cannot easily edit or delete their own trail. Combine:

- **Append-only event ingestion:** services emit new events rather than updating old ones.
- **Restricted write/read roles:** producers only append within their scope; auditors hold separate read roles.
- **Immutable/WORM retention** where regulatory/control requirements call for it.
- **Hash chaining or signed batches** to detect post-write modification.
- **Provider-native audit logs** as an independent source separate from the portal/broker.
- **Separation of duties:** resource operators cannot administer or purge the audit store.
- **Access auditing on the audit store itself:** who read, exported, or retention-deleted evidence?

Not every organization needs a blockchain or cryptographic ledger. What matters is the **threat model, tamper detection, and independent administration**. Note that hash chains cannot prevent forged events emitted at the source; verify producer identity and provenance too.

### 8.2. Conceptual Hash Chain Example

~~~text
event_1_hash = H(canonical(event_1))
event_2_hash = H(event_1_hash || canonical(event_2))
event_3_hash = H(event_2_hash || canonical(event_3))

signed_checkpoint = Sign(audit_key, {
  sequence_range,
  final_hash,
  checkpoint_time,
  schema_set
})
~~~

This is illustrative pseudocode. Real designs need canonical serialization, key management, rotation, checkpoint cadence, and missing-event checks. A hash chain detects edits within the protected chain, yet **cannot prove completeness if an attacker suppressed events before hashing**. Cross-check provider logs and expected event transitions.

### 8.3. Provenance from Provider/Runtime

When actions mutate resources, stronger evidence includes:

- Internal operation ID and provider request/operation ID.
- Identity principal actually authenticated by the provider.
- Resource UID, revision, and provider-recorded timestamp.
- Provider-native audit event/change record.
- Before/after desired state and post-reconciliation effective state.
- Verification results from health/SLI/data checks.
- Adapter version and policy decision.

An internal event stating “restart requested” only proves the platform received the request—not that Kubernetes rolled it out, the cloud API updated, or the application recovered.

### 8.4. Sources That Can Be Wrong or Untrusted

Application logs, stdout/stderr, and workload-written outputs can be spoofed or carry malicious strings. Separate **system-generated metadata** from **untrusted application payloads**. Never rely solely on app log messages to confirm actor, target, or policy decisions, and never let event payloads steer automation or overwrite trusted evidence.

## 9. Event Correlation and Investigation Timelines

### 9.1. IDs That Must Link Together

| Entity | Recommended ID | Purpose |
|---|---|---|
| Access request | `requestId` | Tracks request and approval |
| Approval | `approvalId` | Reviewer's decision |
| Grant | `grantId` | Actual issued entitlement |
| Credential | `credentialRef`/fingerprint | Identifies credential without storing secret |
| Session | `sessionId` + `connectionAttemptId` | Session and reconnect attempts |
| Operation | `operationId` | Executed workflow/action |
| Runtime resource | UID/revision | Actual mutated object |
| Provider event | `providerEventId`/`requestId` | Independent proof |
| Incident/change | `incidentId`/`changeId` | Business context |
| Evidence object | `evidenceId`/hash | Stored content and integrity check |

Correlation IDs link records together, yet **are not authorization tokens**. Knowing a `sessionId` must not grant access to recordings or evidence without permission.

### 9.2. Sample Timeline

~~~text
Inventory API / production / INC-321

09:00:00  access.requested       request=access-req-309 actor=user-42
09:02:00  access.approved        approval=approval-309 approver=oncall-lead
09:03:00  access.granted         grant=grant-781 expires=09:18
09:05:00  session.opened         session=sess-781 target=runtime-502
09:06:20  operation.started      operation=op-441 action=runtime.inspect
09:06:21  operation.completed    evidence=evidence-441
09:10:03  session.terminated     reason=idle-timeout
09:10:05  runtime.connection.closed
09:10:06  access.revocation.requested
09:10:07  access.revoked         providerBinding=confirmed-absent
09:10:08  evidence.archived      auditBatch=batch-91
~~~

This hypothetical timeline should be built from real provenance-backed events. Events may arrive out of order across pipelines; the UI should sort by `occurredAt`/causal links and surface late arrivals whenever they affect interpretation.

### 9.3. States That Must Not Be Inferred from a Single Event

- `access.approved` does not prove `access.granted`.
- `access.granted` does not prove `session.opened`.
- `session.closed` does not prove the grant was revoked.
- `operation.accepted` does not prove the provider applied it.
- Provider applied does not prove verification passed.
- `evidence.archived` does not prove contents are accurate.
- Absence of events does not prove an action didn't happen if audit pipelines have gaps.

Evidence should describe **observed state** and its observation source. When a link in the chain is missing, mark unknown/gap rather than inventing continuity.

## 10. Recording Meaningful Operation Evidence

### 10.1. Separating Intent, Request, Provider Change, and Outcome

| Evidence | What It Proves | What It Does Not Prove |
|---|---|---|
| Stored request body | Actor submitted intent/parameters | Action executed |
| Approval record | Authorized person approved scope | Runtime state remained valid at apply |
| Provider grant record | Entitlement created | User actually used the access |
| Session log | Session opened/closed per broker signals | Every command/side effect was captured |
| Provider audit event | Provider received/applied API action | Business service is healthy |
| Config diff | Desired state changed | Runtime reconciled |
| Runtime observation | Resource state at a point in time | Zero indirect effects |
| SLI/business verification | Signals/outcomes met DoD | Zero unmeasured side effects |

A strong operation evidence bundle links **request, approval, grant, session, provider operation, before/after state, verification, and revocation**.

### 10.2. Capturing Parameters and Diffs Without Leaking Secrets

Evidence needs enough detail to reconstruct decisions without copying secrets:

- Store normalized action parameters and schema version.
- Store resource IDs/revisions and permitted effective values.
- Mask secret fields, access tokens, session cookies, and private keys.
- Store credential fingerprints/references, never plaintext.
- Record which fields were redacted and the policy version used.
- Store high-sensitivity evidence objects separately with stricter access/retention.
- Avoid saving full request bodies containing unnecessary customer/business payloads.

A diff can expose hostnames, tenant IDs, or customer metadata; **redaction is more than stripping passwords**.

### 10.3. Evidence for Configuration Operations

When a developer runs a config action:

1. Record before/after desired config revisions.
2. Record actor, approval, target, operation ID, and policy.
3. Record validation results and schema version.
4. Record provider/GitOps reconciliation events.
5. Record effective runtime config if reading it is permitted.
6. Record verification/health gates and residual drift.
7. Record rollback/compensation if executed.

Never equate a Git commit with applied runtime configuration. If reconciliation fails, evidence must reflect **desired/effective drift**.

### 10.4. Evidence for Restart/Scale/Restore

For restarts/scales, record before/after resource/replica counts, rollout events, readiness, actual disruption, and verification. For restores, record backup reference, recovery point, data owner approval, source/target DB identities, RPO/RTO expectations, operation ID, verification/reconciliation, and unrecoverable data boundaries. **Never store database dumps or payloads inside audit events**; protect detailed evidence separately under data policy.

## 11. Protecting Audit Evidence: Privacy, Redaction, and Retention

### 11.1. Audit Data Is Sensitive Data Too

Audit trails contain employee identities, teams, schedules, service names, topology, IPs, incident context, command metadata, resource IDs, and recording contents. Thus, audit stores are never “readable by everyone because they're just logs.”

Classify at minimum:

- **Access metadata:** requester, approver, durations, policy decisions.
- **Security events:** denied access, suspicious activity, privilege escalation, break-glass.
- **Operation metadata:** actions, targets, normalized parameters, state transitions.
- **Runtime/provider evidence:** resource IDs, configuration diffs, provider operation references.
- **Session recordings/transcripts:** may contain code, secrets, customer data, and personal data.
- **Business verification:** outcome metrics or evidence that could expose transactions/customers.

Each class may carry distinct retention, residency, encryption, and access rules. Never dump them all into one bucket with one uniform lifetime.

### 11.2. Redaction at Source and by Schema

Prioritize **not collecting unneeded secrets/payloads in the first place**. Then layer protections:

1. Schemas allow only required fields; reject or quarantine out-of-contract risky fields.
2. Store only credential references/fingerprints, never plaintext tokens/keys.
3. Redact by field classification, not just regex over message strings.
4. Mask customer identifiers or use pseudonymous IDs when original identity is unnecessary for auditing.
5. Separate high-sensitivity raw evidence from searchable event indexes.
6. Record redaction policy/version and which fields were masked.
7. Test structured logs, multiline inputs, encodings, and payload edge cases.

Regexes can miss novel secrets or corrupt valid data. **Redaction never replaces data minimization.**

### 11.3. Who Can Read Audits?

| Role | Typical Required Access |
|---|---|
| Developer/service owner | View operation history for own services within scope |
| Requester | View own requests/grants/sessions and permitted evidence |
| On-call/incident responder | View timelines needed for active incidents within permissions |
| Security/IAM auditor | Query access/policy/revocation evidence under formal mandate |
| Platform operator | View platform health/operation events; no default access to sensitive payloads |
| Compliance/privacy owner | View evidence per request and policy |
| Audit store administrator | Administers storage without implicit read access to all contents |

Permission to **read audits** must be independent of permission to **issue access grants**. Infrastructure administrators operate pipelines without having ability to alter or delete evidence undetected.

### 11.4. Retention, Deletion, and Legal Holds

Retention policies must define:

- Lifetimes per event/evidence category and purpose.
- Data residency/region, encryption, and backups.
- Who can request exports, deletions, or legal holds.
- How to purge evidence across primary stores, replicas, backups, and derived indexes per policy.
- How to keep minimal proof confirming retention/deletion actions occurred.
- Procedures when a session recording accidentally captures sensitive data.
- When legal holds block deletion and who holds release authority.

Never keep recordings forever “just in case.” Conversely, never delete audit evidence earlier than mandatory minimums. **Retention is part of contracts and data governance**, not an ad-hoc choice by connector authors.

### 11.5. Integrity and Confidentiality Matter Equally

An immutable audit record readable by everyone still leaks data; an encrypted record an admin can delete silently still lacks trust. Balance:

- Encryption at rest and in transit.
- Key separation and rotation.
- Restricted access and short-lived credentials for auditors where appropriate.
- Immutable checkpoints and independent monitoring.
- Auditing reads, exports, and retention deletions of the audit store itself.
- Backup/restore drills for the audit system, verifying integrity post-recovery.

## 12. Event Delivery: Duplication, Ordering, Late Arrival, and Missing Events

### 12.1. Event Pipelines Are Usually At-Least-Once

A producer may emit an event successfully yet lose the ack, causing a retry duplicate. An event may arrive after a later event due to queue partitioning, provider callbacks, or network lag. Consumers should:

- Use **`eventId`** to deduplicate within appropriate source/schema scope.
- Keep **`occurredAt`**, **`observedAt`**, and **`ingestedAt`** distinct.
- Use source sequence/version numbers when available.
- Carry causal/correlation IDs to stitch state transitions.
- Never drop events merely because timestamps arrive late.
- Define late-arrival windows and timeline-update rules.
- Preserve raw immutable records while building separate materialized views for UI/reports.

End-to-end exactly-once should rarely be promised simply because a broker supports transactions on one hop. Providers, adapters, storage, and consumers all introduce distinct failure modes.

### 12.2. Idempotency and Event Deduplication

Duplicate events must never trigger two grants, two revocations, or two operation outcomes. Use `eventId` and source identity; side-effecting consumers require idempotency keys and actual-state reconciliation. **Deduplicating evidence must not collapse distinct real events with identical payloads**: two genuine user attempts still require two records.

### 12.3. Event Arrival Order Is Not Causal Order

A provider `operation.completed` event may arrive before the broker's `operation.started` event across separate pipelines. The UI must not infer causality solely from wall clocks. Use:

- Per-source sequence numbers.
- Operation step indexes/versions.
- Causal references/parent event IDs.
- Provider request IDs and correlation IDs.
- Versioned workflow state transitions.
- Documented source-specific ordering guarantees.

When evidence is insufficient to establish sequence, display **ordering uncertain** or grouped timelines rather than fabricating exact order.

### 12.4. Missing Events and Audit Gaps

Gaps can stem from producer crashes, queue backlogs, schema rejections, clock skew, silent providers, or retention/indexing bugs. Detect gaps via:

- Heartbeats/checkpoints from each producer.
- Sequence gap detection where sources supply sequences.
- Monitoring expected event transitions.
- Dead-letter/quarantine queues and schema rejection metrics.
- Periodic reconciliation with provider-native audits.
- Audit pipeline lag and ingestion completeness tracking.
- Alerts when critical producers go silent beyond expected windows.

**Missing an `access.revoked` event proves neither that access remains active nor that it was revoked.** Query the live entitlement and surface an unverified state.

### 12.5. Quarantine and Schema Fixes

Invalid events must never be silently dropped. Route them to a restricted-access quarantine with error code, producer/source, and timestamp. After fixing schemas/consumers, replays must retain original event IDs and provenance while flagging replay/reprocessing metadata—never mutating original payloads just to please a new parser.

## 13. When Auditing, IAM, or the Broker Fails

### 13.1. Where to Fail Closed?

Not every audit failure warrants identical behavior. Policy should classify:

- **New access grants:** if mandatory auditing cannot record, typically refuse issuing new grants.
- **Active interactive sessions:** if recording/auditing drops, pre-define by risk whether to terminate, pause, or follow emergency paths.
- **Side-effecting operations:** do not start if mandatory request/approval/provider references cannot be persisted.
- **Low-risk read-only diagnostics:** may have a dedicated policy if fallback evidence suffices.
- **Expiry/revocation:** must never stop simply because the audit pipeline is down; execute revocation and write durable local/outbox evidence for later delivery.

**Never fail open across the whole system** just for UX convenience during an audit store outage. Equally, never let an expiry controller stop revoking access because an event bus is down.

### 13.2. Outbox Pattern and Durable Evidence

Services can persist state transitions and audit intents inside a **transactional outbox** in the same business transaction; publishers forward events to the audit pipeline with retries and deduplication. This prevents state from mutating without emitting events. Still, external provider side effects require provider references and reconciliation; an outbox does not create a distributed transaction across IAM or Kubernetes.

### 13.3. Separating Execution State from Evidence State

An operation may succeed at the provider before its audit event ingests. Surface states such as:

- **EXECUTION_SUCCEEDED / EVIDENCE_PENDING**
- **EXECUTION_UNKNOWN / RECONCILIATION_REQUIRED**
- **EXECUTION_FAILED / EVIDENCE_RECORDED**
- **REVOKE_CONFIRMED / AUDIT_DELIVERY_PENDING**

Never lump these into generic `FAILED` and retry side effects. Equally, never report full `SUCCEEDED` when mandatory evidence is missing. Inform users that **the action is verified while auditing syncs**, naming an owner and resolution SLA.

### 13.4. Audit Store Outages and Emergency Operations

If IAM, auditing, or the broker itself is the outage, emergency access requires a pre-designed path:

- Activated by incident commander or authorized responders.
- Individual identity or tightly controlled emergency credential—never an anonymous shared account.
- Fallback evidence recording with timestamps/sequences, scope, and witnesses per policy.
- Narrow target/capability/TTL limits.
- Reconcile provider logs and fallback records once systems recover.
- Document gaps, root causes, and post-incident reviews—never silently backfilling events as if logged inline.

## 14. Case Study A — JIT Access for Production `inventory-api`

### 14.1. Context

A developer on `team-inventory` is responding to `INC-321`. They need to inspect runtime health of production `inventory-api` to verify connection pools and process state. Policy allows **`service.runtime.inspect`** for at most 15 minutes, max session 10 minutes, with no arbitrary shell.

### 14.2. Request and Approval

~~~json
{
  "requestId": "access-req-309",
  "actor": {
    "subjectId": "user-42",
    "teamId": "team-inventory"
  },
  "target": {
    "serviceId": "inventory-api",
    "environment": "production",
    "resourceUid": "runtime-resource-502"
  },
  "capability": "service.runtime.inspect",
  "purpose": {
    "category": "incident-investigation",
    "incidentId": "INC-321"
  },
  "requestedTtlMinutes": 15,
  "requestedSessionMinutes": 10
}
~~~

The backend validates actor/team/incident/target, policy version, and approver. If policy requires an independent responder, the requester cannot self-approve. The grant binds to the resolved resource UID, not just the service name.

### 14.3. Grant and Session Evidence

Once the provider binding is created and confirmed, the system emits `access.granted` with provider reference and `issuedAt`/`expiresAt`. When the broker opens the session, it emits `session.opened` with actual target, session ID, and effective principal. A diagnostic operation inside the session emits `operation.started`/`completed` with `evidenceRef`. Never store tokens or raw secret-bearing output inside general events.

### 14.4. Expiration and Verification

When the session limit arrives:

1. Broker sends terminate and disconnects the data channel.
2. Grant controller blocks new sessions.
3. IAM/runtime adapter revokes binding/credentials.
4. Adapter inspects provider state or verifies requests are denied.
5. `session.closed`, `access.revocation.requested`, and `access.revoked` events are emitted separately.
6. On provider timeout, state enters **REVOCATION_PENDING**, alerting the platform owner while the reconciler retries.

Never treat an `access.granted` TTL expiring as proof of revocation. Only update status once provider bindings/credentials/sessions are verified gone.

### 14.5. Post-Incident

The evidence bundle links request, approval, policy, grant, session, diagnostic operations, provider events, verification, and revocation. Developers/responders view evidence within their permissions; security auditors access full events under mandate; optional session recordings follow their own retention class.

## 15. Case Study B — Temporary Access for `notification-worker` Scale Actions

### 15.1. Need

On-call for `notification-worker` needs to lower consumer concurrency during a downstream provider rate-limit spike, then restore it once backlog stabilizes. This is a **stateful operation**, not just opening a shell. Access must bind to a specific action like **`service.capacity.scale`** targeting production workers.

### 15.2. Access Bound to Operation Contracts

The grant can authorize scaling within a policy-approved range—e.g., from 8 down to no lower than 4 consumers—while the backend still evaluates queue lag, in-flight messages, SLOs, and ownership. Scaling below that floor requires new approval. The grant never authorizes purging/replaying queues or altering broker configuration.

### 15.3. Lifecycle Evidence

- `access.requested`: actor, service, target, desired capacity, incident.
- `policy.evaluated`: bounds, current capacity, queue lag gate, policy version.
- `access.approved`: approver and approved parameters.
- `access.granted`: issued capability/target/TTL.
- `operation.started`: executor principal and operation ID.
- `resource.changed`: before/after provider/runtime capacity.
- `verification`: queue lag, processing rate, retries/DLQ, and freshness.
- `access.revoked`: real entitlement confirmed inactive.
- `aftercare`: outcomes and residual message effects.

The operation orchestrator may continue verification after the on-call's interactive session closes; audits must distinguish the **initiating human** from the **continuing service identity**.

## 16. Testing Time Limits, Evidence, and Integrity

### 16.1. Test Matrix

| Layer | Positive Test | Negative/Failure Test |
|---|---|---|
| Request/approval | Right actor/target/TTL | Expired/reused approval, wrong approver |
| Grant | Scoped provider binding | Binding lingers past expiry |
| Credential | Token/cert rejected post-expiry | Copied credential used after revoke |
| Session | Terminates at max duration | Session stays alive after grant expiry |
| Renewal | Revalidates and issues new lease | Client extends own TTL |
| Revocation | Provider confirms absent/denied | Revoke timeout while UI claims success |
| Actor attribution | Human + effective principal recorded | Only service account or generic user logged |
| Event schema | Valid producer | Unknown fields/incompatible schema |
| Deduplication | Duplicate event processed once | Two real ops wrongly merged |
| Ordering | Sequence/correlation preserved | Late event distorts timeline |
| Integrity | Tamper checks pass | Edited/deleted event/checkpoint detected |
| Completeness | Heartbeats/checkpoints intact | Silent producer triggers no alert |
| Privacy | Secrets stripped/masked | Token leaks in output/recording/export |
| Retention | Evidence expires per policy | Early deletion or infinite retention |
| Audit outage | Durable fallback/revocation runs | Fail-open issues new grants |
| Reconciliation | Orphan grants detected | Provider timeout creates duplicate bindings |

### 16.2. Priority Negative Tests

1. Requester asks for 8-hour TTL when policy caps at 15 minutes → backend denies or clamps per contract, never trusting client.
2. Approval expires before grant issuance → requires new approval.
3. Actor leaves team between approval and issuance → revalidates and denies.
4. Provider creates binding yet response times out → reconciles without creating duplicate grants.
5. Grant expires while session is open → broker terminates rather than only blocking new sessions.
6. Session closes yet role binding lingers → `REVOCATION_PENDING`, alerts, and retries.
7. Copied credential used post-expiry → resource server rejects.
8. User requests renewal after incident closes → policy denies or requires new context.
9. Renewal alters target/capability → never mutates old grant; forces new request/approval.
10. User closes browser while server process persists → detects orphaned session.
11. `access.revoked` event emitted twice → deduplicated by event identity.
12. Two distinct operations share identical payloads → keeps two separate audit records.
13. Provider event arrives before broker event → timeline shows late arrival without faking causal order.
14. Producer stops heartbeating → audit completeness alert fires.
15. Malformed event schema quarantined rather than silently dropped.
16. Altered hash chain → integrity verification flags tampering.
17. Raw token appears in event payload → redaction/quarantine and incident workflow trigger.
18. Audit store fails during expiry → access still revokes; evidence enters durable fallback.
19. Reconciler loses provider read access → never marks `REVOKED` unverified.
20. Retention job runs on evidence under legal hold → data preserved per policy.

### 16.3. End-to-End Testing

~~~text
1. Create access request from verified identity.
2. Evaluate policy and record approval or denial.
3. Issue short-lived provider entitlement.
4. Verify live binding at provider/runtime.
5. Open session with right actor/target and record session ID.
6. Run operation with operation ID and evidence reference.
7. Close session before expiry; verify connection closed.
8. Revoke grant and verify provider rejects old permission.
9. Reconcile event timeline, correlation IDs, and source provenance.
10. Simulate provider timeout, duplicate events, and late arrival.
11. Verify audit integrity, access controls, and retention.
12. Confirm zero orphaned sessions/bindings/credentials remain.
~~~

Tests must use sandboxes, synthetic identities, and authorized targets. Never copy production credentials or access real data to test revocation.

## 17. Measuring JIT and Operation Evidence Quality

### 17.1. Access and Lifetime Metrics

| Metric | Suggested Definition | Value |
|---|---|---|
| **JIT coverage** | Share of privileged access granted via time-bound grants | Exposes remaining standing access |
| **Standing privilege inventory** | Count/scope of long-lived permissions with owners/reviews | Identifies excess privileges |
| **Grant issuance latency** | Valid request to confirmed provider grant | Access flow DX |
| **Expired grant cleanup lag** | Expiry to confirmed provider revocation | Measures orphan-privilege window |
| **Revocation success rate** | Expired grants verified revoked / expired grants | Measures real enforcement |
| **Orphan session rate** | Sessions surviving expected termination | Pinpoints broker/runtime bugs |
| **Renewal rate** | Share of grants needing extension | May signal too-short TTLs or unclear job scope |
| **Unauthorized attempts blocked** | Policy denials | Monitors security guardrails |

Do not optimize by shrinking TTLs so aggressively that every task forces repeated renewals. Set TTLs by **job duration, risk, capability, and provider propagation**.

### 17.2. Evidence Quality Metrics

| Metric | Meaning |
|---|---|
| **Evidence completeness** | Share of workflows containing all contract-required events |
| **Provider correlation coverage** | Share of changes/actions linked to provider operation refs |
| **Audit ingestion lag** | Time from `occurredAt` to `ingestedAt` |
| **Event duplicate rate** | Duplicates over total events by producer |
| **Sequence/gap detection** | Unresolved gaps |
| **Integrity verification failures** | Invalid hashes/signatures/checkpoints |
| **Audit retrieval time** | Time to assemble evidence for incidents/audits |
| **Sensitive data findings** | Secret/payload leaks caught in evidence |
| **Retention compliance** | Evidence kept/deleted per policy and legal holds |
| **Attribution coverage** | Share of ops recording both initiating actor and executing principal |

An event with every field filled from the wrong source is not quality evidence. Separate **schema completeness, provenance confidence, and outcome verification**.

### 17.3. Hypothetical Scorecard Example

In a month with 200 privileged access grants:

| Outcome | Count |
|---|---:|
| Provider-confirmed grants | 196 |
| Unverified issuance after timeout | 4 |
| Reached expiry in period | 180 |
| Provider-confirmed revocations | 176 |
| `REVOCATION_PENDING` | 4 |
| Workflows with all required events | 188 / 200 |
| Workflows with provider correlation | 184 / 200 |

Do not declare “98% safe access” merely because 196/200 grants issued. Four indeterminate issuances need reconciliation; four pending revocations represent **potentially lingering access**; 12 workflows missing mandatory events require inspecting producers/audit pipelines. Denominators must separate active valid grants from expired ones.

### 17.4. Measuring DX and Reducing Friction

Track time-to-access, approval waits, renewal counts, denials caused by bad metadata, operations requiring platform engineer help, and audit retrieval latency. Segment by capability/environment/cohort; never use recordings to grade individual developer productivity outside published policy.

**Product goal:** the right person completes their task in an appropriate window, access closes reliably on schedule, and trustworthy event trails can be reconstructed without hoarding sensitive data.

## 18. Anti-Patterns and Fixes

| Anti-Pattern | Risk | Alternative |
|---|---|---|
| Storing `expiresAt` only in portal | Provider privileges stay alive | Enforce TTL at IAM/runtime/credential/broker |
| Single TTL for request/grant/session | Sessions/credentials outlive limits | Separate clocks and lifecycles |
| 15-min grant with 1-hour token | Credential usable post-grant | Short-lived tokens and resource-side expiry |
| Token expires while session lives | Access continues over open stream | Active-session termination |
| Treating browser close as revocation | Server processes/bindings linger | Provider verification and reconciler |
| Renewal overwrites old expiry | Loses decision history | New renewal event/request |
| Granting `cluster-admin` because it's short | Huge blast radius remains | Least privilege + short TTL |
| Logging only username | Hides execution principal | Initiating actor + effective principal |
| Logging only service account | Hides human initiator | Correlate actor and approval |
| Emitting events before provider apply | Inaccurate evidence | Provider-confirmed states and reconciliation |
| Raw credentials inside audit events | Audit store becomes secret trove | Data minimization/fingerprints |
| Events without schema versions | Uninterpretable long-term | Versioned schemas |
| Promising system-wide exactly-once | Duplicates/drops still occur | Idempotency, dedupe, reconciliation |
| Inferring causality from timestamps | Clock skew breaks timelines | Sequences/causal IDs/source semantics |
| No heartbeats or gap detection | Silent audit loss | Completeness monitoring |
| Relying on hash chains alone | Misses pre-ingestion forged events | Provider-native logs and source auth |
| Retaining recordings forever | Sensitive data liability | Retention, access controls, purpose limits |
| Audit admins able to delete trails | Compromises independence | Separation of duties, immutable checkpoints |
| Treating failed revokes as done | Orphaned privileges | `REVOCATION_PENDING` + alerts/retries |
| Stopping expiry on audit outage | Grants linger due to bus failure | Durable revoke path/outbox |
| Inferring op success from session close | Unknown business outcome | Separate states for session, op, verification |
| Conflating requester and executor | Broken delegation trail | Log both human actor and service principal |

## 19. Rollout Roadmap for JIT and Operation Evidence

### Phase 1 — Inventory Access and Workflows

1. Inventory privileged roles, tokens, SSH keys, bindings, and session types.
2. Identify owners, targets, environments, capabilities, and issuance sources.
3. Map existing request/approval/grant/session/operation states.
4. Classify sensitivity and retention for audits and session recordings.
5. Pick one small use case, e.g., `runtime.inspect` on production `inventory-api`.
6. Define policy maximum TTLs, session durations, renewals, and revocation SLAs.

**Output:** standing privileges to retire, JIT scopes, and an owned lifecycle contract.

### Phase 2 — Build Enforcement and Lease Lifecycles

1. Integrate SSO/MFA and identity/team ownership.
2. Build scoped access request/approval/grant records.
3. Build provider adapters for issue/inspect/revoke/verify.
4. Enforce credential/session expiry and active-session termination.
5. Build reconcilers for orphaned grants/sessions.
6. Verify providers genuinely reject expired/revoked access.
7. Decouple async operation lifetimes from interactive session lifetimes.

**Output:** sandbox-verified JIT grants enforced and revoked with evidence.

### Phase 3 — Event Schemas and Audit Evidence

1. Define versioned event taxonomy and schemas.
2. Bind actor, effective principal, target, policy, approval, grant, session, and operation IDs.
3. Ingest provider-native audit events.
4. Build append-only pipelines, outbox/retry/deduplication, and gap detection.
5. Assemble correlation timelines and evidence bundles.
6. Enforce audit store access controls, encryption, retention, redaction, and legal holds.
7. Design audit outage/recovery and reconciliation procedures.

**Output:** evidence chain with provenance, integrity, and privacy protections.

### Phase 4 — Testing and Pilot

1. Test expiration, renewal, revocation, copied credentials, and orphan sessions.
2. Test provider timeouts, duplicate/late events, clock skew, and schema mismatches.
3. Test that audit outages never halt revocations.
4. Test evidence read/export permissions and retention deletions.
5. Pilot with a cohort of on-call responders and service owners.
6. Measure access latency, revocation lag, completeness, and developer feedback.
7. Close gaps before expanding capabilities.

**Output:** JIT/evidence capability with support owner, runbooks, and verification proof.

### Phase 5 — Expansion and Continuous Operations

1. Expand adapters across workloads and providers.
2. Audit standing privileges, exceptions, and break-glass usage.
3. Monitor orphan grants, audit gaps, and provider drift.
4. Tune TTLs/renewals using real job duration and risk, never loosening blindly.
5. Version schemas/policies and publish migrations.
6. Test audit store recovery and integrity checkpoints.
7. Purge expired events/recordings per retention.

**Output:** temporary access and operation evidence sustained as a core platform product.

## 20. Checklist and Practical Exercises

### 20.1. Design Checklist

**Access Scope and Time Limits**

- [ ] Grants bind actor, team, purpose, service, environment, resource, and capability.
- [ ] Requested TTL cannot exceed policy maximums.
- [ ] Request, approval, grant, credential, session, operation, and retention track distinct clocks.
- [ ] Credential expiry and active-session termination enforced at appropriate layers.
- [ ] Renewals require new decisions with revalidation/re-approval.
- [ ] Early-revocation triggers and provider verification exist.
- [ ] Reconciler cleans up orphaned bindings/sessions/credentials.
- [ ] JIT never grants broad privileges simply because TTL is short.

**Evidence and Auditing**

- [ ] Event taxonomy/schema versions are published.
- [ ] Records both initiating actor and effective principal.
- [ ] Captures target UID/revision, action/version, policy/approval, grant/session/operation IDs.
- [ ] Distinguishes `occurredAt`, `observedAt`, and `ingestedAt`.
- [ ] Includes provider-native references whenever actions mutate resources.
- [ ] Evidence separates request, grant, session, operation, verification, and revocation.
- [ ] Event IDs/idempotency deduplicate without merging distinct real operations.
- [ ] Sequence/causal correlation and gap/late-arrival monitoring exist.
- [ ] Append-only/tamper-evident controls and independent access audits enforced.
- [ ] Audit store enforces encryption, access controls, retention, redaction, and legal holds.

**Failure Handling and Operations**

- [ ] Provider timeouts reconcile before retrying.
- [ ] Audit outages neither fail open new grants nor halt expiry/revocation.
- [ ] Durable fallback/outbox exists for critical evidence.
- [ ] Unverified revocations surface explicit state/owner/alerts.
- [ ] `session.closed` is never treated as `operation.completed`.
- [ ] `operation.completed` is never treated as `business outcome passed`.
- [ ] Runbooks exist for orphan grants, session leaks, and audit gaps.
- [ ] Tests cover credential reuse, cross-scope access, clock skew, and schema evolution.
- [ ] KPIs track JIT coverage, revocation lag, evidence completeness, and data exposure.

### 20.2. Exercise A — Designing a JIT Grant

A `team-inventory` developer needs to inspect production `inventory-api` runtime during an incident. Define:

1. Actor/team/role and authentication assurance.
2. Service/environment/resource UID and capability.
3. Incident reference and approval policy.
4. Max grant TTL, credential expiry, session duration, and idle timeout.
5. Early-revocation triggers and renewal rules.
6. Provider bindings to create/inspect/revoke.
7. Evidence required before marking the grant `ACTIVE`.
8. Behavior if the provider creates the grant yet the API times out.

**Passing criteria:** grant is no broader than the purpose, and `ACTIVE` is entered only once real entitlement is verified.

### 20.3. Exercise B — Reconstructing an Event Timeline

A request emits: `access.requested`, `access.approved`, `access.granted`, `session.opened`, `operation.started`, `operation.completed`, `session.closed`. No `access.revoked` event arrives; the provider API timed out during revocation.

Do the following:

- Identify what is known and unknown.
- Distinguish session end from grant revocation.
- Pick the terminal/current state and accountable owner.
- Design reconciliation queries to inspect the live binding.
- Decide whether emergency credential/session termination is warranted.
- Record retry/revocation results without mutating original events.

### 20.4. Exercise C — Handling Late and Duplicate Audit Events

A provider sends two identical events with the same `providerEventId`; an `access.revoked` event ingests before `session.closed` due to clock skew.

Design:

1. Deduplication rules preserving raw events.
2. Timeline ordering without fabricating causality.
3. Displaying `occurredAt` vs. `ingestedAt`.
4. Producer gap detection.
5. Reconciling provider audits with broker events.
6. Handling old events missing a newly added `verification` schema field.

### 20.5. Exercise D — Protecting Evidence

Audit recordings might contain a test token and customer identifiers. Propose:

- Data classification for event metadata and recordings.
- Field-level redaction and data minimization.
- Who may read/export evidence and how access is audited.
- Retention, backups, legal holds, and deletion verification.
- Response steps if a secret is discovered inside a recording.
- Why hash chains alone cannot prove event completeness or authentic sources.

### 20.6. Exercise E — Evaluating Metrics

Out of 200 privileged access grants: 196 provider-confirmed, 4 indeterminate after timeout. 180 grants reached expiry; 176 revocations confirmed by provider, 4 remain `REVOCATION_PENDING`. 188 workflows had all required events, and 184 had provider correlation.

Do the following:

1. Calculate grant confirmation rate.
2. Calculate confirmed revocation rate among expired grants.
3. Identify cohorts needing reconciliation and explain why the whole set cannot be called safe.
4. Distinguish evidence completeness from provider correlation coverage.
5. Propose three priority alerts/runbooks.
6. Suggest one DX improvement that neither loosens permissions nor weakens mandatory retention.

### Self-Check Questions

1. How do grant TTL, session TTL, and credential TTL differ?
2. Why does a portal `expiresAt` field not automatically revoke provider access?
3. When should a grant be marked `ACTIVE`?
4. Why does `EXPIRED` differ from `REVOKED`?
5. What must renewals check, and why must they emit new evidence?
6. Does closing the browser prove a session ended?
7. Why must audits record both initiating actor and executing principal?
8. Which event proves a provider actually executed a mutation?
9. How do `occurredAt`, `observedAt`, and `ingestedAt` differ?
10. Why must late-arriving events never be dropped?
11. How does idempotent deduplication differ from collapsing two real operations?
12. What can a hash chain detect, and what can it not prove?
13. Why are provider-native audit logs a critical secondary source?
14. Why must audit stores restrict both readers and deleters?
15. How does redaction differ from data minimization?
16. How do legal holds affect retention?
17. During an audit pipeline outage, why must expiry/revocation still proceed?
18. Does `operation.completed` equal business outcome success?
19. How do you detect orphaned grants/sessions?
20. Which metrics prove JIT is actually reducing standing privileges?

**Completion criteria:** designs connect **actor → request → approval → grant/credential → session/operation → provider/runtime evidence → verification → expiry/revocation confirmation → retention/aftercare**.

## Conclusion

**Enforcing temporary access limits and recording operation evidence** is a foundational capability for responsible production operations in an IDP. JIT limits privilege exposure windows, yet works only when TTLs are enforced across IAM, runtimes, credentials, and sessions; grant expiry must block new sessions, terminate active ones, and verify real entitlements are removed. Renewals require fresh validation and new events rather than silently extending old privileges.

Evidence must link initiating actor, approver, executing principal, target, policy, grant, session, operation, provider mutation, verification, and revocation. Audit pipelines must handle duplicate, late, and dropped events; protect provenance and integrity; and apply data minimization, redaction, access controls, and purposeful retention. Whenever evidence is missing or revocation cannot be verified, the system must clearly surface **UNKNOWN/REVOCATION_PENDING** and assign an accountable owner.

Product value lies not in generating mountains of audit records or issuing access recklessly fast, but in **granting the right access for the right window, ending it with proof, and reliably reconstructing what happened**—letting developers self-serve while safeguarding data, production stability, and platform accountability.
