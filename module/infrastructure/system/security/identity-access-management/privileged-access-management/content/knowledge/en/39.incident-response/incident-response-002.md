# Terminate Privileged Session — Terminating Privileged Sessions in Incident Response

## 1. Objective of Session Termination

An active privileged session allows a user or tool to perform administrative operations on sensitive assets. When a session is suspected of hijacking, continues operating outside approved scope, or causes dangerous impact, the response team must be able to terminate that control path within a timeframe commensurate with risk.

In Privileged Access Management (PAM), **terminate privileged session** is the proactive action of ending an identified privileged access session. The desired outcome is not merely that the access window disappears, but that the in-scope control path actually ceases functioning, its state is verified, and evidence is preserved.

This lesson focuses on selecting the right session, executing termination, evaluating outcomes, and coordinating measures to prevent reconnection. Host remediation, full malware eradication, and system restoration belong to the broader response plan.

After this lesson, learners can:

- Distinguish session termination from closing the UI, revoking privileges, and disabling accounts.
- Trace a session from the originating identity to the privileged account and target asset.
- Execute a controlled termination workflow, including when systems report errors or lose connectivity.
- Verify evidence at both PAM and the target system, and evaluate reconnection possibilities.
- Document decisions, outcomes, and residual risks for investigation and auditing.

## 2. Distinguishing Commonly Confused Actions

A session may traverse a browser, a PAM gateway, a jump host, and a target system. Cutting one segment of the path does not necessarily terminate every downstream component.

| Action | Primary Meaning | What Cannot Be Concluded from This Action Alone |
|---|---|---|
| Close access window | User-side interface stops displaying | Session at gateway or target system has ended |
| Disconnect | Drops a connection; may leave target-side session alive | User cannot reconnect or processes have stopped |
| Suspend/pause | Temporarily holds session or interactivity per platform feature | Session was deleted or credentials have expired |
| Terminate session | Ends a specific session within the termination mechanism's scope | All other sessions, background processes, or related tokens are revoked |
| Revoke entitlement/JIT grant | Revokes a permission or time-bound grant | Previously authenticated sessions automatically drop |
| Disable account | Blocks certain account usage capabilities per system mechanism | All existing sessions, auth tickets, or access tokens are invalidated |
| Rotate credential | Changes credential value to control future use | Active running sessions end immediately |
| Isolate host/network path | Restricts asset communication paths | Local processes have stopped or system is clean |

Exact terminology and behavior depend on product, configuration, and protocol. Runbooks should describe expected outcomes rather than merely stating "click Disconnect" or "lock user."

For example, a remote admin session may be disconnected while leaving a login session active on the server. Similarly, a process launched before terminating the connection may continue running if detached from the session lifecycle. Interface status must not be used to infer the state of these components.

### Three Questions to Answer Separately

1. **Which session stopped?** Identify by ID and session generation, not just by account name.
2. **Which access paths remain usable?** Include paths through PAM and direct paths.
3. **What effects already exist on the target system?** Include processes, submitted tasks, and configuration changes.

Answering the first question does not automatically resolve the remaining two.

## 3. Path Model of a Privileged Session

Consider an administrator logging in through PAM to access a production server:

```text
Personal identity
    -> access request / JIT privilege
    -> session at PAM gateway
    -> privileged account or credential
    -> login session on target system
    -> spawned operations, processes, and connections
```

In this model:

- **Personal identity** identifies who initiated access.
- **Privileged account** may be a vault-managed account shared by multiple people via checkout.
- **PAM session** is the object monitoring tools and operators typically observe.
- **Target session** is the login or connection state on the managed asset.
- **Spawned activity** may exist independently of the initial session.

PAM may broker or proxy the access stream, or deployments may primarily issue credentials and let users connect through another path. Termination capabilities and visibility differ between these two models. It is essential to know which segment PAM actually controls.

### Control Plane vs. Actual Access Path

The control plane receives the responder's command, verifies authorization, and forwards the request to the enforcement component. The actual access path is the data stream carrying administrative operations.

A management API returning success may only prove the request was accepted. The enforcement component might still be processing, unreachable from the gateway, or incapable of terminating the target-side session.

Therefore, outcome evidence should distinguish:

```text
REQUEST_ACCEPTED
    Request is valid and has been received by the system.

ENFORCEMENT_REPORTED
    Enforcement component reports applying the action.

TARGET_OBSERVED
    Appropriate observation on the target system confirms the result within defined scope.

CONTAINMENT_ASSESSED
    Other sessions, remaining privileges, and reconnection possibilities have been evaluated.
```

These are runbook evidence milestones, not mandatory state names of any specific product.

## 4. When Is Session Termination Needed?

Session termination is a containment measure aimed at limiting ongoing activity. Decisions should be based on signals, potential impact, and handling authority.

Common situations warranting consideration include:

- An administrative session originates from a device or location inconsistent with the approved user.
- Actions in the session exceed work scope, such as accessing assets outside the approved request.
- A session continues after a JIT entitlement expires because enforcement did not auto-terminate it.
- SOC observes destructive behavior, security control modifications, or anomalous data extraction.
- The identity owner confirms they are not performing the active session.
- An operator causes a severe error and control must be halted before safe recovery.

A single signal does not necessarily prove account compromise. For instance, a network address change could result from VPN switching or roaming access points. However, when dangerous impact is actively unfolding, a runbook may authorize emergency action prior to completing all investigation steps.

### Risk-Based Decision Making

| Situation | Decision Focus | Illustrative Approach |
|---|---|---|
| Ongoing destructive behavior, session definitively identified | Minimize time operations continue | Terminate under emergency authority; add parallel reconnection controls |
| Unclear signal, no immediate impact | Reduce risk of disrupting legitimate work | Cross-check identity, access request, and asset before acting |
| Shared account with multiple sessions | Distinguish suspicious session from legitimate activity | Select exact session ID; separately evaluate revoking the shared account |
| Production change in progress with interruption risk | Weigh harm of continuing vs. interruption | Coordinate with incident commander and service owner; choose situational measure |
| Unable to verify state after sending command | Avoid false containment conclusions | Record unknown state, check at target, or apply alternate control |

Do not apply a single fixed wait time across all systems. Database jobs, control systems, and application servers have different operational characteristics. Wait times and escalation steps must be pre-designed per asset group.

## 5. Identifying the Exact Session Before Acting

The most dangerous mistake is terminating the wrong session because two connections share one administrative account. Names such as `admin`, `root`, or service accounts are insufficient for identification.

A minimum session record should include:

| Field | Purpose |
|---|---|
| Incident ID | Link the decision to the incident record |
| PAM session ID | Select the exact object in the platform |
| Session start time or generation | Avoid confusing an old session with a new one |
| Originating identity | Trace back to the user or workload requesting access |
| Privileged account | Identify privileges used at the target |
| Asset ID and environment | Distinguish asset, tenant, production, and non-production |
| Protocol and gateway | Determine the appropriate enforcement mechanism |
| Request/JIT grant ID | Link the session to approved authorization |
| Target-side session/connection ID, if available | Cross-check with the target system |
| Signal source and timestamp | Explain why action is required |

Sensitive data such as passwords, private keys, access tokens, or full screen contents should not be copied into general records. Use references to an access-controlled evidence repository.

### Matching Against an Attribute Set

Suppose an incident specifies:

```text
Incident: IR-PAM-204
PAM session: pam-s-7a91
Started at: 2026-06-18T03:21:10Z
Requester: operator-a
Privileged account: ops-admin
Target asset: asset-prod-app-07
Protocol: remote-shell
Access request: req-582
```

If the UI currently has `pam-s-7b02` selected, sharing the `ops-admin` account but on a different asset, stop selection and re-verify. Do not "try terminating to see if it's the right one."

Start time is also critical when systems reuse IDs or recreate sessions after reconnect. If the platform supports preconditions, versions, or generations on administrative actions, use them to reduce the risk of applying a delayed request to a new object.

### When Multiple Related Sessions Coexist

Do not automatically escalate from "terminate one session" to "drop all sessions for the account" without assessing scope. Legitimate operators or automation may be using that account.

Conversely, if evidence indicates the identity or credential itself is compromised, handling a single session may be insufficient. The incident commander must then decide on a broader containment scope, documenting selection criteria and action owners.

## 6. Authority, Evidence, and Impact Control

### Practical Role Separation

The workflow must define who decides, who executes, and who verifies. A simple model includes:

- **SOC/analyst:** detects, gathers context, and recommends handling.
- **Incident commander or authorized lead:** decides scope, containment priority, and accepts operational impact.
- **PAM responder:** executes assigned actions using an individual identity with appropriate privileges.
- **Asset owner:** assists in identifying target sessions, checking impact, and ensuring safe recovery.
- **Evidence custodian:** protects logs, recordings, and decision history per internal policy.

In small teams, one person may cover multiple roles, but accountability must still be recorded clearly. Never use shared admin accounts that obscure who performed the response action.

Responder privileges should be sufficient to locate and terminate sessions within assigned scope. Granting full vault access, credential export, or recording deletion solely for termination unnecessarily broadens privileges.

### Preserving Evidence Without Delaying Urgent Containment

Before sending the command, if fast and safe to do so, preserve the session identifier, reason, current status, and recording reference. Do not wait for a large video file to finish downloading while the session is causing harm.

After termination, continue collecting completed recordings, gateway logs, administrative audit logs, and target data according to the investigation plan. Recordings may take time to finalize; not seeing a complete file immediately does not prove the file is lost.

Typical safeguards include:

- Synchronizing and recording explicit time zones; keeping both event time and collection time when they differ.
- Restricting who can view session data, especially when personal or production data is present.
- Recording hashes and collection sources for evidence copies where appropriate per procedure.
- Maintaining a chain of custody for ingestion, transfer, and access.
- Applying retention or preservation holds per organizational policy.

Hashes support verifying the integrity of a copy. They do not replace provenance, collection methodology, or system clock validation.

### When Disconnection May Impact Services

Before acting in situations allowing brief assessment, determine what the session is running: deployment, config update, data operation, or emergency administration. Losing connectivity may leave partial changes or server-side tasks continuing.

Do not assume dropping a session rolls back previous operations. If ongoing harm outweighs interruption impact, immediate termination may still be necessary, handling system state afterward under a recovery plan.

## 7. Step-by-Step Session Termination Runbook

### Step 1 — Record the Containment Objective

Create or update the incident record. Document the reason, priority, and expected outcome, such as:

> Terminate control of session pam-s-7a91 on asset-prod-app-07; prevent the associated identity from establishing new administrative sessions during investigation; preserve access evidence.

This objective separates session scope from identity and target-system scope.

### Step 2 — Verify Session and Execution Authority

Cross-check session ID, start time, originating identity, privileged account, and asset. Verify the responder is operating in the correct environment and holds authority to execute per runbook.

If a two-person approval mechanism exists, follow policy. If the situation falls under an organizationally permitted emergency exception, document the decision-maker and rationale for using the exception.

### Step 3 — Capture Pre-Action Data

Save a brief snapshot containing identifiers, session state, and existing evidence references. The snapshot does not need to contain credentials or full displayed data contents.

For urgent incidents, taking a snapshot must not turn into a lengthy sequence that prolongs harmful capability. Audit logs of the action itself are also evidence to retain.

### Step 4 — Coordinate Reconnection Prevention

Select measures matching the suspected cause: suspend JIT entitlements, block new session issuance, revoke credential checkouts, restrict direct access paths, or disable the identity within approved scope.

The order is not fixed for all incidents. It may be necessary to terminate the session immediately and revoke privileges in parallel; in other cases, reconnection can be blocked first before ending the session. Avoid prolonging a dangerous session solely to follow a rigid sequence.

Credential rotation, token revocation, and account disabling are distinct actions. Executors must understand which users or services they impact.

### Step 5 — Send Termination Request via Supported Mechanism

Use the management function provided by the platform for that session type. Attach incident ID, reason, and correlation ID if supported by the tool.

Record:

- Request submission timestamp.
- Executor and associated authority.
- Target session object and identifying preconditions.
- Request/action/correlation ID.
- Initial response and processing state.

Do not substitute supported management functions with bulk process killing or broad network cutoffs before assessing scope. Target-side measures are options governed by separate runbooks, especially when the PAM control path fails.

### Step 6 — Track Execution Outcome

Distinguish "request accepted," "in progress," "terminated," "failed," and "unknown." If the system processes asynchronously, track the corresponding action ID or event until completion or runbook timeout.

Losing connectivity to the API after sending a command does not tell you whether the action ran. Before retrying, inspect the prior request/action and current session state. Use an idempotency key when the platform supports it.

### Step 7 — Verify at Target and Check Related Sessions

Use a trusted administrative source separate from the suspected session to confirm target-side state. Verification depth depends on protocol and observability.

For instance, confirm whether the login session truly ended or merely disconnected; whether a database connection closed or a query is still executing; and whether spawned processes or connections require follow-up action.

Simultaneously inspect new or related sessions within approved scope. Observing even one new active access path requires re-evaluating the containment claim.

### Step 8 — Record Outcome and Hand Off Remaining Work

The outcome must reflect evidence, verified scope, unknowns, and the owner for follow-up. If the objective has only been achieved at the gateway, do not record "system is safe."

Maintain temporary blocks until recovery criteria are met per response team decision. A terminated session is a containment milestone; it does not replace root cause investigation or checking for unauthorized changes.

## 8. States and Result Verification Criteria

A simple state model helps avoid confusing technical responses with response outcomes:

```mermaid
stateDiagram-v2
    [*] --> Identified
    Identified --> Requested: Session and authority verified
    Requested --> Enforcing: Request accepted
    Requested --> Unknown: Timeout or lost contact
    Enforcing --> ReportedEnded: Enforcer reports ended
    Enforcing --> Failed: Execution failed
    Enforcing --> Unknown: Outcome undetermined
    ReportedEnded --> VerifiedEnded: Evidence reconciled
    ReportedEnded --> Unknown: Missing or conflicting evidence
    Unknown --> VerifiedEnded: Supplemental verification succeeded
    Unknown --> Failed: Confirmed session still active
    Failed --> Escalated: Alternate measure assigned
    VerifiedEnded --> FollowUp: Assess remaining access and impact
```

The model does not require every tool to expose all these states. The response team can track its own operational states alongside states returned by the product.

### Evidence Matrix

| Verification Point | Question to Answer | Illustrative Evidence |
|---|---|---|
| PAM control plane | Who sent the command and did it target the right session? | Audit event, action ID, target session ID |
| Gateway/session broker | Has the managed access path stopped? | Session-ended event, corresponding connection state |
| Target system | Does the corresponding target session still exist or remain interactive? | Session end log, session check results from trusted admin channel |
| Alternate access paths | Are new sessions, direct paths, or tokens still usable? | Session observation, auth logs, policy checks within approved scope |
| Session evidence | Is data for investigation protected? | Recording reference, file closure status, access permissions, and copy hash if applicable |
| System impact | Are there processes or changes needing follow-up? | Findings list, action owner, and deadline |

Not every protocol produces the same log types. If target-side verification sources are absent, document the limitation and switch to compensating controls or escalation. Never fabricate evidence to fill gaps.

### Scoped Completion Criteria

You may confirm "privileged session terminated within controlled scope" when:

1. The exact session is identified, including start time or generation as needed.
2. Termination execution evidence exists at the session control component.
3. Target-side evidence matches expected protocol behavior, or verification limitations have been addressed and explicitly accepted.
4. Reconnection possibilities and related sessions have been evaluated; unresolved items have an owner.
5. Decisions, timestamps, outcomes, and evidence references have been saved.

If the third point is unmet, the report must distinguish what is confirmed from what remains undetermined. If the session ended but the credential can still create new sessions, record termination as successful while noting overall containment is incomplete.

## 9. Differences Across Session Types

### Remote Shell and Jump Host Connections

When a session passes through a gateway, terminating the gateway-managed channel is typically the first step. Check whether sessions remain on a jump host, target host, or spawned connections to other assets.

Do not infer that dropping a shell stops every process that shell launched. Background tasks, schedulers, or detached processes must be evaluated in context. Stopping them is an additional action with its own potential impact.

If the user received credentials for direct access outside the gateway, terminating the PAM session does not guarantee ending that direct connection.

### Remote Desktop

Distinguish disconnecting from logging off/terminating the OS-level session. A disconnected desktop may keep applications and login state alive for the user to resume, depending on configuration.

The runbook must specify what the platform actually does: only closing the display connection, ending the user session, or coordinating additional target-side actions. Cross-check using target session identifiers and appropriate logs.

Open applications may hold unsaved data. This is an impact to document during decision-making, not a reason to keep a harmful session open by default.

### Database Sessions

Administrative connections, running queries, and transactions have related but non-identical lifecycles. Closing a connection may trigger server-side handling, including rollback where applicable, but it must not be assumed that every task stops immediately or every change is undone.

The database owner must verify exact connection/session IDs, query state, and service impact. Do not use "SQL window is gone" as the completion criterion.

### Web Console, API, and Cloud Sessions

Logging out of a browser or terminating a web session in PAM does not mean all derived access tokens are revoked. A credential, cookie, or token may have an independent lifecycle and validation mechanism.

Determine platform-supported revocation capabilities, token scope, and policy enforcement paths. Simply changing a password is not sufficient evidence that all existing tokens are invalidated.

For APIs or automation lacking traditional interactive sessions, the containment target may be stopping a workload, revoking a grant/token, or blocking permissions at the enforcement point. Record the exact object handled; avoid labeling every action "terminate session."

## 10. Handling Errors, Retries, and Race Conditions

### Request Times Out After Submission

Suppose a responder sends a command, then loses connectivity to the API. Two possibilities exist: the command was never received, or it executed while the response was lost.

How to handle:

1. Preserve the existing action ID/correlation ID.
2. Query action and session status from a trusted channel.
3. Check for termination events matching the session identifier.
4. Retry only under idempotent semantics or platform rules defined in the runbook.
5. If still unclear, maintain `UNKNOWN` status and escalate per risk.

Do not issue bulk kill commands simply because a single request failed to return a response.

### Session Ended Naturally Before Command Arrived

A "session not found" result may align with an already ended session, or it may stem from selecting the wrong environment, wrong ID, or unsynchronized data.

Only record "ended prior to action" when corresponding evidence exists. Preserve both the natural end time and the request time to clarify the sequence of events.

### New Session Appears After Handling

A new session under the same account is not the old session automatically "coming back to life." Compare session IDs, timestamps, identities, and related requests.

If the new session falls within incident scope, handle it per containment decision and record a separate action. Review JIT rights, checkouts, tokens, auto-reconnect, and direct paths to understand why access was still granted.

### PAM Control Plane Is Unavailable

Inability to administer PAM does not mean sessions are blocked. Existing connections may behave differently from the ability to accept new sessions.

Apply pre-tested fallback plans: independent admin channels, target-side actions, or network restrictions suited to the asset. These plans require authorization, accurate identification, and audit logging; do not use uncontrolled emergency credentials just for speed.

Once the control plane recovers, reconcile out-of-band actions against PAM logs and update the incident record.

### Two Responders Acting Simultaneously

Use a single action owner or shared record to avoid duplicate operations, revoking each other's access, or recording conflicting outcomes. When multiple teams execute in parallel, assign clearly: who terminates, who revokes privileges, who verifies the target, and who preserves evidence.

Duplicate termination commands may be harmless on one platform, but do not rely on that assumption. In particular, acting by account name could affect a new session created between the two executions.

## 11. Orchestration Example in Pseudocode

The snippet below illustrates runbook logic. Function names and states are illustrative conventions, not APIs directly callable on any PAM product.

```text
input:
    incident_id
    expected_session = {id, generation, started_at, target_asset_id}
    approved_scope
    responder_identity

assert responder_has_authority(responder_identity, approved_scope)

observed = read_session(expected_session.id)

if observed is absent:
    result = reconcile_with_audit_and_target(expected_session)
    record_result(incident_id, result)
    return

assert matches_expected_identity(observed, expected_session)
assert observed.target_asset_id is within approved_scope

record_pre_action_snapshot(
    incident_id,
    identifiers_only(observed),
    evidence_references(observed)
)

coordinate_reentry_controls(incident_id, approved_scope)

action = request_termination(
    session_id = observed.id,
    precondition = observed.generation,
    reason = incident_id,
    idempotency_key = stable_action_key(incident_id, expected_session)
)

execution = observe_action_until_runbook_deadline(action.id)

if execution is timeout or execution is unavailable:
    execution = reconcile_action_and_session(action, expected_session)

target_result = verify_target_session_from_trusted_channel(expected_session)
reentry_result = assess_related_sessions_and_reentry(approved_scope)

record_separate_outcomes(
    termination = combine_execution_and_target_evidence(execution, target_result),
    reentry = reentry_result,
    evidence = preserve_references(incident_id)
)

if termination_is_unconfirmed or reentry_risk_requires_action:
    assign_follow_up_owner_and_escalate(incident_id)
```

Key aspects of this flow are reconciling before recording, using identity preconditions where supported by the platform, resolving timeouts through state reconciliation, and reporting termination outcomes separately from overall containment status.

Actual implementation must match product capabilities. If generation or idempotency keys are unavailable, the runbook requires alternate verification and control mechanisms rather than assuming those fields exist.

## 12. Post-Action Evidence Record

A brief, structured record helps investigators answer who did what, on which object, why, and with what result. The example below uses synthetic data:

```json
{
  "incidentId": "IR-PAM-204",
  "actionId": "terminate-019",
  "actor": "responder-b",
  "decisionReference": "IR-PAM-204/decision-03",
  "reason": "Privileged activity outside approved target scope",
  "session": {
    "pamSessionId": "pam-s-7a91",
    "startedAt": "2026-06-18T03:21:10Z",
    "requester": "operator-a",
    "privilegedAccount": "ops-admin",
    "targetAssetId": "asset-prod-app-07"
  },
  "requestedAt": "2026-06-18T03:29:02Z",
  "enforcementReportedAt": "2026-06-18T03:29:04Z",
  "targetObservedAt": "2026-06-18T03:29:11Z",
  "terminationOutcome": "CONFIRMED_FOR_IDENTIFIED_SESSION",
  "reentryAssessment": "NEW_PAM_SESSIONS_BLOCKED_DIRECT_PATH_REVIEW_OPEN",
  "evidenceReferences": [
    "evidence://IR-PAM-204/pam-audit",
    "evidence://IR-PAM-204/target-session-observation",
    "evidence://IR-PAM-204/session-recording"
  ],
  "residualActions": [
    {
      "action": "Review direct privileged access paths",
      "owner": "asset-response-team",
      "state": "OPEN"
    }
  ]
}
```

The URIs in this example represent internal references only. Real records must use identifiers from the organization's managed evidence repository, complete with access controls.

The record contains no credentials. Nor does it claim the asset is restored or the entire incident is closed. The `residualActions` field shows open follow-up work.

### Reading the Timeline Properly

In the example, nine seconds elapsed from request to target verification. This is situational data, not a universal SLA.

The response team can measure separately:

- Time from detection to decision.
- Time from decision to request submission.
- Time from request to enforcement evidence.
- Time from request to target verification.
- Time until in-scope reconnection paths are addressed.

If clocks across sources are unsynchronized, document known reliability or skew before interpreting small time intervals.

## 13. End-to-End Practice Scenario

### Context

An administrator was granted JIT access to troubleshoot an application error on a production server. SOC detects operations inside the session outside the request scope. The identity owner confirms they are no longer using the workstation that initiated the session.

PAM displays two sessions sharing the `ops-admin` account:

| Session | Initiator | Asset | Status |
|---|---|---|---|
| pam-s-7a91 | operator-a | asset-prod-app-07 | Suspicious signals present |
| pam-s-7c14 | operator-c | asset-prod-app-12 | Approved work, no related signals |

### Initial Decision

The response team confirms the event belongs to `pam-s-7a91`, logs the incident ID, and acts under emergency authority. Simultaneously, one person is assigned to block new session issuance for the associated identity; another checks application impact.

Termination targets the exact session ID and start time. Do not drop `pam-s-7c14` simply because both sessions share `ops-admin`.

If later investigation shows the shared credential was exposed, scope may need to expand. A new decision is then required because impact is no longer limited to `operator-a`.

### Initial Result

PAM reports the request was accepted, but the API then times out. The responder records an unknown state, looks up the action ID, and asks the asset owner to verify from a trusted channel.

Reconciliation results:

- The gateway logged a session-ended event.
- The corresponding target session is no longer active per appropriate checks.
- A background task initiated during the suspicious window still exists.
- Temporary policy blocked new PAM sessions for the associated identity.
- Direct access paths to the asset remain under review.

### How to Document the Outcome

An accurate report states: session `pam-s-7a91` is verified terminated; overall containment still has a background task and direct paths requiring handling.

Reporting "PAM was disconnected so the server is clean" is wrong regarding proof scope. Session-end evidence does not confirm background tasks are benign, credentials were not exposed, or the system has no unauthorized changes.

The asset owner and investigation team continue analyzing the background task, preserving evidence, and deciding actions per risk level. Termination does not replace that responsibility.

## 14. Safe Drills in a Lab Environment

Drills should use simulated assets, test accounts, and non-sensitive data. The goal is validating runbooks and observability, not testing actions on live administrative sessions.

### Setup

Prepare a test session through PAM, a separate admin channel to observe the target, and a simulated incident record. Record the session ID, start time, account, and asset ID beforehand.

To test task persistence after dropping a session, use only harmless tasks approved by the lab owner with a clear cleanup method. Never use destructive actions to prove termination effectiveness.

### Cases to Drill

| Case | What to Observe | Expected Runbook Outcome |
|---|---|---|
| Normal termination | Admin response, gateway, target session | Consistent evidence and complete record |
| Close UI instead of terminate | Actual state at target | Recognize UI closure does not prove termination |
| Slow response or lost reply | Action ID and session state | Reconcile state before retrying |
| Session ends naturally before action | Timestamps and object logs | Record prior termination when evidence exists |
| New session created after terminate | Issuance policy and new identity | Detect remaining reconnection privileges |
| Loss of control plane in lab | Observability and fallback plan | Escalate and use fallback channel per approved scope |
| Two sessions sharing an account | Distinguish affected object | Only the selected session is handled in the drill |

Only simulate failures within capabilities and mechanisms permitted by the lab environment; do not disrupt shared PAM services.

### Post-Drill Deliverables

Learners should produce a timeline, session identifiers, log references, target verification results, notes on reconnection possibilities, and runbook gaps.

Evaluate quality by how well results are proven, not just button-clicking speed. An honest report of an unknown state is more useful than an unsubstantiated success claim.

## 15. Common Mistakes and Principles to Remember

| Mistake | Consequence | Fix |
|---|---|---|
| Selecting session by account name alone | Interrupts wrong person or asset | Cross-check session ID, timestamp, and asset |
| Treating HTTP success as containment success | Misses failed or asynchronous execution | Track action and verify actual outcome |
| Closing browser and concluding session ended | Target-side session may still persist | Check protocol and target system behavior |
| Changing password and ignoring existing sessions | Old sessions or tokens may remain valid | Handle session and credential lifecycles separately |
| Dropping only one session when identity is compromised | Attacker can spawn new sessions | Assess grants, tokens, and all in-scope access paths |
| Reflexively dropping all sessions of a shared account | Causes out-of-scope disruption | Decide scope based on evidence and impact |
| Blindly retrying after timeout | Causes duplicate actions or hits a newly created object | Reconcile state, verify IDs, use idempotency if available |
| Trying to export full recording before containment | Prolongs harmful activity | Capture essential metadata quickly, collect remainder in parallel or after |
| Deleting recording after terminating session | Loses investigative data | Preserve per retention and evidence policy |
| Declaring system clean just because session dropped | Ends response prematurely | Separate session outcome from asset investigation and recovery |

A well-executed session termination must answer: **which exact session, who decided, which mechanism enforced it, what evidence confirms it, what access remains, and who handles open items**. That is the bridge between PAM session controls and verifiable incident response.
