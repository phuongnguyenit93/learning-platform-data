# Session termination in PAM

## 1. Terminating a privileged session is a process

In Privileged Access Management (PAM), session termination is the process of ending usage rights for a session within a defined scope and under defined conditions. It may begin when a user completes work, a deadline expires, policy is no longer satisfied, or a risk event occurs.

For administrative accounts, service accounts, and sensitive infrastructure, session termination should not be merely changing status on a portal. It requires knowing which connections closed, which sessions remain on the target system, which temporary rights need removal, and which tasks are still running.

A verifiable outcome is:

> The user cannot continue using or reconnecting outside permitted scope; sessions, privileges, and tokens within revocation scope have been processed at enforcement points; evidence identifies which outcomes are confirmed and which parts remain unverified.

Session termination ties into least privilege, JIT/JEA, vaults, credential management, and session monitoring. Each mechanism handles a different part: removing JIT rights does not automatically close all sessions, closing a proxy does not automatically cancel all tasks, and rotating a password does not automatically invalidate all issued tokens.

### Easily confused actions

| Action | What may have occurred | What is not yet proven |
|---|---|---|
| Closing tab or client app | Client no longer displays the session | Session at proxy/target ended |
| Disconnect | A connection path dropped | User logged off or processes stopped |
| Logoff / close target session | Session handled via target mechanism | All detached tasks, tokens, or temporary rights revoked |
| Revoke grant/lease | New grants or continuations via that mechanism restricted | All enforcement points received and executed revocation |
| Credential rotation | Credential may have changed at target | All sessions authenticated with old credential closed |
| Cancel task or rollback | A job handled at application level | All prior impact fully reverted |

Designs must state explicitly what they guarantee at each layer rather than using one "ended" label for everything.

## 2. Identifying the right scope to terminate

A PAM session can span multiple objects with different lifecycles:

- Client session to gateway or proxy.
- Connection from proxy to target resource.
- Login session or protocol session on the resource.
- One or more processes, queries, jobs, or tasks launched from the session.
- Grants/leases, JIT privileges, tokens, or credentials serving the connection.
- Session recordings and unshipped evidence data.

A termination request should specify scope: ending a single session, all sessions of one subject on a resource, or broader revocation due to an incident. Never generalize "close one session" into disabling an entire service account if that account serves multiple workloads.

| Scope | Example | Risk if chosen too broadly |
|---|---|---|
| Single session ID | Engineer finishes approved task | Filtering only by account name may mistakenly kill someone else's session |
| Sessions of one subject | One person's device is flagged compromised | Must accurately handle linkage between individual identity and shared accounts |
| One resource or resource group | Isolating admin paths in a specific incident | May cut valid incident-response sessions unless exceptions are defined |
| One account/credential | Suspected credential compromise | May disrupt applications, batches, and sessions outside original request |

When multiple users share a target account, correlate initiator, grant, proxy session, and target session. The target account name alone is usually insufficient to select the exact session to terminate.

## 3. Signals triggering termination

### Normal lifecycle termination

User check-in or logoff, task completion, change window closure, absolute expiration, or idle timeout thresholds can initiate the flow. Distinguish a user requesting termination from a confirmed termination outcome.

Idle timeout depends on how activity is defined. Keepalives or background traffic do not necessarily constitute user interaction; a long command generating no keystrokes is not necessarily an abandoned session either. Policies must fit the protocol and task type.

### Termination because conditions no longer hold

A canceled ticket, revoked approval, expired JIT privilege, or unmet mandatory condition can trigger re-evaluation and termination. Changing policy does not guarantee old sessions update immediately without a mechanism to propagate and enforce changes.

### Termination due to risk or incident

A suspended account, compromised device indicator, resource misuse, or incident-response decision can trigger early termination. Authenticate signal sources and define action scope so a false alert does not cause unexpected broad disruption.

| Signal type | Pre-action checks |
|---|---|
| User requests closure | Does that user hold rights for that exact session? |
| Supervisor requests termination | Does the role hold intervention rights or view-only evidence rights? |
| Time expiration | Do timestamps come from a trusted source and match the current session/grant? |
| Risk signal | Are source, timestamp, subject, and linked sessions verified? |
| Mandatory control failure | Does policy dictate continue, pause, or terminate in this phase? |

Do not treat every network or recorder failure as the same severity of incident. Behavior must be predetermined based on sensitivity, enforcement capability, and operational impact.

## 4. Decision and enforcement architecture

```mermaid
flowchart LR
    E[Check-in / expiry / risk signal] --> C[Termination orchestrator]
    C --> P[Check permissions and policy]
    P --> C
    C --> G[Block activation / out-of-scope reconnect]
    C --> X[Proxy / gateway]
    C --> A[Target agent / API]
    C --> R[Revoke privileges / tokens / leases]
    X --> V[Reconcile outcomes]
    A --> V
    R --> V
    V --> L[Evidence and per-layer states]
    V --> F[Remediate unverified parts]
```

The control plane can decide and issue requests; only the data plane or target system can block connections and handle actual sessions. A "terminate requested" event does not mean "target session closed".

Termination call permissions must be scoped by role and resource. Someone with video-view or user-support rights should not automatically be able to kill every production session. Conversely, automation authorized to terminate sessions needs protection commensurate with its impact.

Service-to-service requests must also be protected: issuer, executing principal, scope, expiry, and integrity. Clients must never supply an arbitrary target PID or session ID and force a connector to kill that object.

## 5. Termination request contract

A request should use immutable IDs or verifiable bindings, along with reason and scope. Conceptual data example:

```json
{
  "termination_id": "term-862",
  "pam_session_id": "session-862",
  "grant_id": "grant-862",
  "subject_id": "user:linh",
  "resource_id": "server:payments-prod-02",
  "enforcement_point_id": "proxy:prod-a",
  "session_generation": "generation-3",
  "scope": "single_session",
  "reason_code": "ACCESS_WINDOW_EXPIRED",
  "requested_actions": [
    "block_reconnect",
    "close_transport",
    "close_target_session",
    "remove_temporary_entitlement"
  ],
  "policy_version": "pam-termination-v6"
}
```

This is not a product schema and is not self-authenticating proof. Receiving services must check caller permissions, source, session mapping, and whether requested actions comply with policy.

`termination_id` aids correlation and duplicate handling. `session_generation` illustrates one way to distinguish session starts/reconnects when supported by the platform; it does not provide security on its own if enforcement points ignore that value.

Session or process IDs on targets can be recycled by the OS/protocol. Before acting, the connector must verify the current object still belongs to the right managed session, avoiding killing a new session via an old ID.

Responses should report per layer: request accepted, transport closed, target session confirmed, temporary rights removed, evidence saved, and what remains pending. Never return a single boolean success for the whole chain.

## 6. Distinguishing termination by protocol

| Session type | Distinction to preserve | Appropriate target verification |
|---|---|---|
| SSH | Closing channel/transport may not stop detached processes or scheduled tasks | Connection, session, and in-scope task state via authorized mechanisms |
| RDP | Disconnect differs from logoff; disconnected sessions can keep processes | Login session state and logoff outcome via supported API/permissions |
| Database | Canceling a query, closing a connection, and handling transactions are separate actions | Connection/query/transaction state and outcome per database mechanism |
| Web console | Closing page or clearing client cookies may not invalidate server-side session | App-specific logout/invalidation and session/token checks |
| Token-based API/CLI | Disconnecting client does not revoke still-valid tokens | Expiry, revocation/introspection mechanisms, or resource-side controls |
| Exec session or automation task | Ending interactive connection may not stop background jobs/workloads | Relationship between session, job, and platform cancellation mechanisms |

Never promise "kill session will roll back all changes". A transaction may already have committed; a job may have dispatched work to another system. Even when a database rolls back a specific case, completion time and resource impact depend on platform and job state.

If background tasks must stop, separate scope and authority are needed. Never kill all processes under a shared account merely because one user logged off.

For self-contained tokens or systems lacking instant revocation, state real limits: block new issuance, reduce rights at enforcement points where supported, note remaining TTL, and apply appropriate isolation. Never treat deleting a token from the client as invalidating all copies.

## 7. Normal termination flow

A flow may be designed as follows:

1. Receive event, session identifier, and authenticate initiating human/system.
2. Verify policy, reason, scope, and preconditions for the action type.
3. Record termination ID, current session state, grant, and objects to handle.
4. Block new activation/reconnect outside permitted scope so sessions do not reopen immediately with the same rights.
5. Notify or grant a controlled wrap-up grace period if policy and context allow; urgent incidents may require different behavior.
6. Dispatch actions to proxy/agent/target to close the exact access path and corresponding session.
7. Remove JIT rights, revoke leases/tokens, or handle credentials per policy and system capability.
8. Reconcile outcomes across relevant layers, finalize evidence, and keep unverified items explicit.

Exact ordering depends on the task. For example, some scenarios require blocking further operations immediately at the enforcement point before finishing cleanup steps. Never delay a decided block solely waiting on non-essential logging; evidence storage and failure handling must be built in beforehand.

For normal termination, users may receive time to save work if permitted. However, grace periods must never extend rights beyond approved windows or become a blanket exception under high risk.

## 8. Outcome states and idempotent retries

Termination is a distributed workflow. The orchestrator might send a command the proxy never receives, or the target might finish while the response gets lost. States must represent what is known, not merely what the system wishes occurred.

| Logical milestone | Meaning |
|---|---|
| Requested | Valid termination event received and recorded |
| Accepted | Enforcement point received and accepted action per contract |
| Managed access blocked | Control point confirmed continuation/reconnect blocked within scope |
| Target session closed | Appropriate evidence from target-side mechanism |
| Privileges/tokens handled | In-scope objects revoked or verified expired |
| Evidence finalized | Retained data sealed/stored per criteria |
| Partially unverified | Some objects lack sufficient outcome; requires tracking and remediation |

Milestones can advance independently. For example, the target session closed while recording upload continues; or the proxy blocked access while the agent has not confirmed privilege removal. A single flag easily hides these differences.

### Safe idempotency

Systems often need retries after timeouts or duplicate message delivery. Enforcement points must recognize the termination ID and exact target object, returning consistent results rather than re-applying arbitrary actions.

If an old session ended and an internal ID was reused for a new session, retries must never close the new session. Cross-check mappings, generation, subject, timestamp, or other platform-supported reliable attributes.

"Session not found" can indicate a session is gone at one observation point, but must be interpreted within scope. It does not always prove JIT rights were removed, a detached job stopped, or an object on another node disappeared.

Never retry infinitely. Set caps, timeouts, alerts, and reconciliation workflows for unverified tasks; preserve blocks on new privileges if policy requires.

## 9. Race conditions: session open, reconnect, and revocation concurrently

A dangerous scenario occurs when the broker decides to terminate right as a reconnect request or old session-opening task finishes. If the system only closes a visible connection without handling the grant and related state, privileges can reappear.

Points requiring coordination:

- Whether grant/lease state permits activation or continuation.
- Which setup tasks are still awaiting credentials or JIT provisioning.
- Which session generation the proxy/agent currently holds.
- Whether extension or reconnect requests rely on stale facts.
- Whether delayed termination messages target the right current session.

A design can mark the scope revoked, block new activations, and instruct enforcement points to process existing sessions. Session-opening tasks must verify validity right before execution and reconcile if revoked mid-setup.

Simply locking in the orchestrator does not stop an old runner from continuing on the resource. Where platforms support generation checks or fencing, use them to block stale actions; otherwise document limitations and design verification/cleanup accordingly.

Renewals must also check revocation status. A stale extension approval must never revive a session terminated for risk. New authorization processes, if allowed, require explicit fresh decisions and linked identities.

### Clocks and deadlines

Deadlines must rely on system-trusted time data; client-asserted timestamps cannot extend privileges. Monitor clock skew across broker, proxy, and target, and distinguish expiration timestamps from internal timeouts.

Handling rules when lease checks fail must be predetermined. If an enforcement point allows offline operation briefly, that is a bounded revocation-latency limit to document, not instant revocation capability.

## 10. Incident-driven termination and containment

Under high risk, pick measures strong enough to stop unauthorized actions while staying within authority and scope. Blocking input, closing sessions, preventing new grants, or isolating additional access paths may be needed; each carries different guarantees.

For example, locking client input does not guarantee an already sent command or background task stops. Stopping video playback for the user does not equate to revoking privileges on the target system.

An incident response workflow should specify:

1. Signal source and involved identities/sessions/resources.
2. Intervention scope decided by authorized humans or automation.
3. Enforcement points able to block immediately and supplemental target-side steps.
4. Evidence to preserve, action logging, and observation limits.
5. Impact on other sessions, workloads, and business tasks.
6. Conditions to restore access if needed, via an appropriate new authorization decision.

If a shared account is suspected compromised, closing one observed session may be insufficient. Assess credentials, direct paths outside PAM, and other created keys/rights. Conversely, disabling an entire account immediately on every close request can disrupt unrelated services.

Preserve evidence per capabilities and designed procedures, without turning waiting for all logs to finalize into an excuse to delay necessary containment indefinitely.

### Incomplete tasks do not auto-rollback

Before or after termination, checking the state of configuration changes, transactions, or running jobs may be required. If cancellation or restoration is needed, that is a separate application/target operation with an owner and verified result. Never record "rolled back" merely because the admin connection dropped.

## 11. Unreachable or failing enforcement points

Designs must handle cases where the control plane knows termination is needed but cannot reach the proxy or target. Merely changing broker database state does not make privileges disappear.

| Scenario | Possible action and reporting |
|---|---|
| Control plane cannot reach proxy | Block new privileges where control remains; record proxy unconfirmed, rely on local leases if designed |
| Proxy closes client path, target unresponsive | Confirm transport closed accurately; keep target session/privilege status unverified |
| Agent offline | Do not assume queued commands executed; use reconciliation and alternative measures within authority |
| Proxy restarts | Recover/reconcile mappings; check remaining target sessions and privileges |
| Token lacks online revocation | State TTL and limits; block new issuance or apply resource-side controls where possible |
| Cannot ship recordings to store | Protect and monitor durable buffers if present; separate session closure from evidence completion |
| Cannot remove JIT rights on target | Keep privilege cleanup item open, alert, and follow runbooks |

Set time limits to escalate unverified items into actionable tasks, rather than turning them into success just because a wait timed out.

When an enforcement point reconnects, verify current state before executing old messages. Out-of-scope commands or prior-generation pointers must never blindly apply to current sessions.

### Availability of intervention paths

Consider the identities and control paths used to terminate sessions. If intervention rights depend entirely on the failing component, a pre-approved, protected emergency handling path may be required.

Do not expose an unauthenticated kill-session API or share full-admin credentials for "easy incident handling". Emergency paths also require scope, authorized actors, evidence, and post-use reconciliation.

## 12. Credentials, temporary rights, and completion evidence

Termination must coordinate privilege lifecycles without collapsing every action into one button. Individual accounts may have differing policies on post-use rotation, JIT revocation, or preserving credentials for other consumers.

| Object | Questions to answer |
|---|---|
| Grant/lease | Is reactivation prevented and have necessary enforcement points been notified? |
| JIT privileges | Was removal merely requested or confirmed at target? Do old sessions/tokens keep rights? |
| Credential | Is rotation/invalidation required, and which consumers are impacted? |
| Token | What is the actual revocation mechanism, and is there a remaining validity window? |
| Target session/task | Which exact objects stopped, and what continues legitimately or remains unverified? |
| Evidence | How far were recordings finalized and stored; are buffers or gaps remaining? |

For example, changing a service account password after termination can prevent other replicas from opening new connections. Inventory dependencies and update systematically rather than rotating blindly after every session.

Conversely, if a credential leaked, blocking only a session ID in the broker will not stop secret use over other paths. Handle targets and related consumption paths per incident scope.

### Termination record

Evidence should link the session initiator, target account, human/system requesting termination, reason code, policy, termination ID, session/grant ID, enforcement point, and per-action outcome.

Useful timestamps include request receipt, access blocked, target closure confirmed, privileges removed, and evidence stored. Distinguish event occurrence time from central store ingestion time.

Do not log secrets, full tokens, or intervention credentials. Session recordings may also contain sensitive data; view rights and retention-edit/delete rights must be controlled.

### Metrics reflecting true outcomes

Track time from decision to access block, to target session confirmation, and to in-scope privilege completion. Also track unverified tasks, orphaned sessions, mapping errors, and post-revocation denied reconnects.

Do not use "termination messages sent" as the sole proxy for terminated sessions. Never count a timed-out task as complete to improve metrics; unknown states must stay visible in reports.

## 13. Illustrative scenario

Two engineers hold separate RDP sessions to a production server through PAM. The target uses one shared managed account, yet PAM links each person to their respective session ID and target session. A background service uses a different identity outside interactive session scope.

### Risk signal

Engineer Linh's device is flagged high risk. Policy requires blocking Linh's session and preventing reconnect within the related scope. View-only monitors may inspect evidence; intervention automation is authorized to terminate that exact session group.

Appropriate handling:

1. Verify signal source and map to Linh's session, rather than searching solely by shared account name.
2. Mark continuation/reconnect rights in scope revoked and block matching new requests.
3. Instruct the proxy to close that exact session's access path while requesting target session handling per policy.
4. Remove JIT rights belonging to that session and check related tokens/sessions per supported mechanisms.
5. Keep the other engineer's session and background service untouched unless incident assessment determines broader action is needed.
6. Record per-layer outcomes and reconcile any remaining tasks or privileges.

### Mid-workflow failure

The proxy confirms dropping the client path, but the target management API times out before confirming logoff. The portal must not claim all of Linh's processes stopped. The system records transport closed, target session state unverified, and routes the item to a remediation runbook.

The response team uses an authorized path to inspect that exact target session, confirming it still belongs to Linh's session before taking further action. If Linh dispatched a task to another application, cancellation scope is evaluated separately; do not infer that task stopped with RDP.

If risk persists while the target remains unverifiable, authorized personnel evaluate pre-designed supplemental containment. Unverified status must neither be treated as zero risk nor automatically authorize automation to disable the entire account outside policy.

### Outcome report

An accurate report states when the client path was blocked, when target logoff was confirmed, whether JIT rights were removed, and what out-of-scope tasks remain. Evidence references omit shared account credentials.

## 14. Design testing and self-assessment questions

The following scenarios aid verification design in authorized environments. They must reflect real limits of each protocol and mechanism rather than just testing one UI button.

| Scenario | Expected outcome |
|---|---|
| User ends their own session | Selects exact session, enforces exact scope, logs per-layer outcomes |
| View-only user requests closing another's session | Rejected unless holding intervention authority |
| Expiration while client remains active | Privileges not extended; termination enforced per policy |
| Client disconnects while target session lives | States distinguished; reconnect and logoff handled per design |
| Reconnect arrives concurrently with revocation | Revoked privileges not resurrected violating policy |
| Retry message after old session closed | Never closes new session or recycled-ID object |
| Proxy confirms closure, agent unresponsive | Reports confirmed portions and unverified portions |
| JIT group removed while old token keeps rights | Recognizes limitation and executes supported mitigation |
| Two users share target account | Never conflates sessions or kills all sessions by account name alone |
| Background task spawned from session | Has separate handling scope; disconnect not assumed to cancel job |
| Recording not yet finished uploading | Session closure not conflated with evidence storage completion |
| Primary intervention path fails | Has protected emergency runbook and permissions |

Mistakes to avoid include treating sent messages as success, conflating disconnect with logoff, retrying without object checks, substituting rotation for session revocation, or expanding scope to all account consumers automatically. Every mistake can corrupt reporting or cause unintended outages.

Answer these questions before acceptance:

1. For each protocol, which transport, session, process, or privilege does the system actually end?
2. Who is authorized to request termination and what is the maximum scope for each intervening identity?
3. What prevents reconnects or pending session-opening tasks from completing after revocation?
4. How are recycled session IDs/PIDs belonging to another object detected?
5. When an enforcement point fails to respond, what state is preserved and who remediates it?
6. How do passwords, tokens, JIT rights, and authenticated sessions differ in lifecycle?
7. Which business tasks can persist or already have impact after the access path closes?
8. What evidence proves access was blocked, the target session closed, and in-scope privileges were handled?

Session termination delivers value when privilege-cessation decisions connect to concrete enforcement actions and reconcilable outcomes. Reporting confirmed portions accurately, keeping unverified portions explicit, and handling residual privileges allow PAM to support both routine operations and incident response.
