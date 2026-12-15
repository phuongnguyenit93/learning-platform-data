# Privilege Grant Logs

In privileged access management (PAM), a record stating “privilege granted successfully” is not enough to explain who was allowed to do what, on which resource, for how long, and based on which decision. Nor does it prove that the privilege actually took effect on the target system. Privilege grant logs must link the governance decision to the actual privilege change and to the time the privilege expires.

For example, an engineer is approved for production server administrative access for 20 minutes to resolve an incident. The PAM system records the approval, but a misconfigured connector adds the engineer to a permanent admin group. If only approval logs are kept, auditors will see a valid JIT request while the privilege persists after the incident response window ends.

This lesson explains how to design and use privilege grant logs for administrative accounts, service accounts, and sensitive infrastructure. The goal is to produce evidence that can be reconciled during audits or incident response, while supporting the detection of excess privileges and revocation failures.

## 1. What Questions Must Be Answered?

A useful privilege grant log chain must answer at least the following questions:

- Who initiated the request? Was it a human user, a service account, or an automated process?
- To which subject was the privilege granted? Does that subject differ from the requester?
- What is the specific privilege, on which resource, and within which environment and administrative domain?
- Who or which policy authorized the grant? Which policy version did the decision use?
- Do the approval time, target application time, and verification time align?
- When is the privilege scheduled to end? Has the system revoked it and verified the outcome?
- Are there direct grant paths outside PAM, synchronization errors, or missing audit data?

Privilege grant logs serve two related but distinct evidence layers:

1. **Decision evidence:** requests, approvals, denials, exceptions, and attached conditions.
2. **Execution evidence:** privilege change operations, target system responses, and privilege state verification results.

When investigating an unexpected administrative privilege, both layers must be examined. A valid request does not guarantee proper execution; an actual privilege change does not prove it was approved.

## 2. Distinguishing Privilege Granting from Similar Events

In PAM, multiple events may appear together yet are not synonymous.

| Event | Meaning | What Cannot Be Inferred from This Event Alone |
|---|---|---|
| Login succeeded | An identity authenticated to a system | The identity received valid administrative privileges |
| Privilege requested | A subject proposed an access scope | The request has been approved |
| Approval | A person or policy accepted access conditions | The target system has changed privileges |
| Eligibility configured | A subject is eligible to request activation of a role | The role is currently active |
| Privilege applied | A connector or target system recorded the change | All authorization mechanisms have synchronized updates |
| Privilege verified | A check observed privilege state at a specific time | All other sessions, tokens, or access paths are identically constrained |
| Privileged session opened | An access session was initiated | All actions inside the session are permitted |
| Credential checkout | A credential was handed out or authorized for use | The subject performed administrative actions on the resource |
| Privilege revoked | The system executed a request to remove the privilege | Existing tokens or sessions immediately lose effect |
| Scheduled expiration | The privilege window ended according to plan | The target system actually removed the privilege |

In JIT, time-bound privilege activation must be logged separately from configuring eligibility to activate. In JEA, the scope must express permitted operations or a stable reference to that operation set, rather than merely recording a generic label like “admin.”

If a user already holds privileges from another group, revoking a JIT grant does not mean the user lost all administrative rights. Logs must describe which grant was revoked, while effective privilege evaluation must account for remaining privilege sources.

## 3. Grant Paths That Must Be Observed

An audit model that monitors only the PAM interface will miss changes occurring directly on target systems.

Paths that typically need to be brought into observability scope include:

- Granting administrative privileges to users via PAM workflows.
- Assigning roles to service accounts, workloads, or automated tasks.
- Adding members to administrative groups, including via nested groups if used in the environment.
- Modifying policies, role bindings, or permitted command sets.
- Granting vault access, checkout rights, or permission to use a secret.
- Activating JIT privileges, extending access windows, and modifying JEA conditions.
- Using emergency privileges under break-glass mechanisms.
- Granting privileges directly using target system administrative tools.
- Revocation, expiration, rollback, failures, and post-change verification.

This is a coverage problem, not just adding fields to JSON. You must identify which log source covers each change type, who owns that source, and how to detect when the source stops sending data.

For grant paths outside PAM, target system logs may not contain a PAM `request_id`. Do not fabricate a synthetic link to make the event chain look complete. Record the change as having no matching request found, then reconcile against other valid governance processes.

## 4. Modeling the Lifecycle of a Privilege Grant

An internal event naming set can be designed as follows. These are illustrative conventions, not mandatory field or event names for any specific product.

| Illustrative Event | Recording Condition | Key Information |
|---|---|---|
| `privilege.requested` | Request received | Requester, subject receiving privilege, scope, reason, duration |
| `privilege.approved` | Approval decision made | Approver or policy, conditions, approved duration |
| `privilege.denied` | Denial decision made | Normalized reason, decision reference |
| `privilege.apply_requested` | Execution task dispatched | Grant, connector, target system, attempt |
| `privilege.grant_applied` | Evidence change was applied | Target change identifier, actual scope |
| `privilege.grant_verified` | Post-grant check passed | Verification method, observation time, result |
| `privilege.apply_failed` | Execution failed or outcome unknown | Error type, known state, reconciliation path |
| `privilege.revoke_requested` | Revocation requested or expiration triggered revocation | Reason, original grant, initiating user or scheduler |
| `privilege.grant_revoked` | Evidence target system removed the grant | Reference to target revocation operation |
| `privilege.revoke_verified` | Post-revocation check passed | Observed state, check scope, limitations |
| `privilege.revoke_failed` | Revocation failed or outcome unknown | Error, age of overdue privilege, remediation path |
| `privilege.extended` | Expiration modified in a controlled manner | Old expiry, new expiry, new decision and approval |

Not every workflow emits every event type. For example, a denied request will have no applied grant. However, events must have clear semantics consistent with what the system actually knows.

A happy path might look like:

```text
requested
   -> approved
   -> apply_requested
   -> grant_applied
   -> grant_verified
   -> revoke_requested
   -> grant_revoked
   -> revoke_verified
```

If a connector sends a request and times out, do not immediately conclude the privilege does not exist. The target system may have applied the change while the response was lost. This case must represent an unknown outcome state and reconcile before retrying or reporting success.

Similarly, `grant_verified` should be understood as “the described check passed at the time of observation,” not an absolute guarantee over every access path.

## 5. Designing Identifiers to Link the Evidence Chain

An easily investigable log chain requires multiple identifiers with distinct roles.

| Identifier | Role | Notes |
|---|---|---|
| `event_id` | Identify a logical event | Keep unchanged when replaying that same event |
| `request_id` | Link steps of a request | One request may produce multiple grants |
| `grant_id` | Identify a specific privilege grant | Never reuse for a new grant |
| `decision_id` | Point to allow or deny decision | May include approval reference |
| `operation_id` | Identify execution task | Retries of the same task must remain traceable |
| `attempt_id` | Distinguish each attempt | One operation may have multiple attempts |
| `target_change_id` | Reconcile with target system change | May not be provided by the target source |
| `session_id` | Link to session using privilege | Does not replace `grant_id` |
| `trace_id` | Trace processing across components | Do not use as sole approval evidence |

A request granting privilege across three servers should have three grants or an equivalent scope structure clear enough to verify each target individually. Do not compress everything into “production system privilege granted successfully” when in reality one host succeeded, one failed, and one has not responded.

Identity roles must be distinguished:

- `actor`: the agent causing the event being logged.
- `requester`: the identity submitting the initial request.
- `subject`: the identity or workload receiving the privilege.
- `approver`: the person or mechanism approving.
- `executor`: the component performing the change on the target system.

In a privilege application event, the actor may be the connector, while the subject is the engineer. If only a single `user` field is stored, investigators can easily mistake the connector for the recipient or mistake the requester for the approver.

Use stable internal identifiers alongside the appropriate identity domain, tenant, or issuer. Display names and emails can aid log readability but should not be the sole key, as they can change or be reused.

## 6. Minimum Data Set for Privilege Grant Logs

A good schema should be clear enough to query without forcing investigators to parse free-form text strings.

### 6.1. Event and Source Information

- Schema version, event type, and event identifier.
- Occurrence time at source, ingestion time at log system.
- Source emitter, instance, administrative domain, and environment.
- Action outcome: success, failure, or unknown.
- Structured reason code; descriptive messages hold only appropriate data.
- Sequence number or state version within grant scope, if supported by the source.

Use timestamps with explicit timezones, e.g., UTC expressed with a `Z` suffix. Separate occurrence time from ingestion time to recognize late-arriving events.

Do not order all events solely based on clocks from different machines. Combine timestamps with causal relationships, operation IDs, and state versions. When clock skew exists, store or monitor indicators of it to avoid misordering conclusions.

### 6.2. Privilege Scope

- Subject receiving privilege and identity domain.
- Target resource with stable identifier.
- Role, group, binding, or operation set granted.
- Constraint conditions: environment, access source, session, or resource scope.
- Approved start and end times.
- Actual application time and verification time.
- Before and after state, or reference to a retrievable snapshot.

If a role's contents can change, recording `role=operator` alone is insufficient. Store the role version or a reference to an immutable definition so it is later known which permissions “operator” contained at that point in time.

For nested groups or conditional policies, the record should indicate privilege provenance clearly enough to distinguish direct grants from inherited privileges. Do not label something “least privilege ensured” just because a role name sounds restrictive.

### 6.3. Justification and Accountability

- Request justification checked for sensitive data.
- Reference to ticket, incident, or change request.
- Policy and policy version evaluated.
- Decision, approver, and approval timestamp, if applicable.
- Reference to step-up authentication evidence when required by the workflow.
- Break-glass or exception flag, along with expiration and accountable person.

Referencing authentication evidence does not mean logging passwords, OTPs, or tokens. For automated approvals, identify the deciding policy or engine rather than filling in a fake approver.

### 6.4. Execution and Revocation Evidence

- Connector, operation, attempt, and target change identifier.
- Actual scope applied, including per-resource results.
- Execution errors, timeouts, and unknown states.
- Verification method and observation timestamp.
- Expected expiration, revocation reason, and revocation outcome.
- Reference to session or token handling if required for the privilege to lose effect.

“Before/after” information must have exact meaning. If the connector only knows it added a group member, it should not log a full effective-permissions snapshot as if all related policies were fully evaluated.

## 7. Example of a Privilege Application Event

The following example uses an illustrative schema from an internal system. All values are synthetic and contain no credentials.

```json
{
  "schema_version": "1.0",
  "event_id": "evt-7f02",
  "event_type": "privilege.grant_applied",
  "occurred_at": "2026-06-15T09:00:08Z",
  "ingested_at": "2026-06-15T09:00:09Z",
  "source": {
    "system": "pam-control",
    "instance_id": "connector-prod-02",
    "environment": "production"
  },
  "actor": {
    "type": "service",
    "id": "svc-pam-connector",
    "identity_domain": "operations"
  },
  "requester": {
    "type": "human",
    "id": "user-1042",
    "identity_domain": "workforce"
  },
  "subject": {
    "type": "human",
    "id": "user-1042",
    "identity_domain": "workforce"
  },
  "request_id": "req-184",
  "grant_id": "grant-184-a",
  "decision": {
    "id": "decision-901",
    "approval_ref": "approval-901",
    "policy_id": "prod-maintenance-jit",
    "policy_version": "12"
  },
  "target": {
    "id": "host-prod-17",
    "type": "server",
    "administrative_domain": "payments"
  },
  "privilege": {
    "role_id": "maintenance-limited",
    "role_version": "4",
    "definition_ref": "role-snapshot-184-a",
    "assignment_type": "temporary"
  },
  "validity": {
    "approved_from": "2026-06-15T09:00:00Z",
    "approved_until": "2026-06-15T09:20:00Z"
  },
  "execution": {
    "operation_id": "op-184-apply",
    "attempt_id": "attempt-1",
    "target_change_id": "change-7612",
    "before": "binding_absent",
    "after": "binding_present"
  },
  "reason_code": "INCIDENT_MAINTENANCE",
  "ticket_ref": "INC-DEMO-184",
  "outcome": "success",
  "verification_state": "pending"
}
```

Notable points:

- The actor is the connector; the subject is the engineer receiving the privilege.
- `approved_until` is the approved limit, not proof that the privilege definitely disappeared at that time.
- The success outcome belongs to applying the binding; the verification field remains `pending`.
- The role has a version and definition reference to avoid interpreting it against current configuration.
- The ticket, approval, and snapshot must exist in an access-controlled evidence store. An ID pointing to a lost document fails to provide accountability.

Following this event, a `privilege.grant_verified` event must describe the post-application check. For example, the system reads back the binding on the server and confirms the right subject, right role, and right expiration. If the check scope covers only the binding, the log content must state so explicitly.

Do not mutate the old event from `verification_state=pending` to `passed` and erase the prior trace. An operational state table may be updated for UI display, but the audit chain must retain the subsequent verification event.

## 8. End-to-End Reconciliation Example for a Grant

Suppose request `req-184` is approved for the 09:00–09:20 UTC window.

| UTC Time | Event | Valid Conclusion |
|---|---|---|
| 08:58:30 | `privilege.requested` | Engineer proposed a time-bound privilege |
| 08:59:10 | `privilege.approved` | Request approved under policy version 12 |
| 09:00:02 | `privilege.apply_requested` | Connector began execution |
| 09:00:08 | `privilege.grant_applied` | Binding recorded as added on target |
| 09:00:11 | `privilege.grant_verified` | Binding check passed |
| 09:20:00 | `privilege.revoke_requested` | Scheduler initiated revocation upon expiration |
| 09:20:03 | `privilege.grant_revoked` | Binding recorded as removed |
| 09:20:06 | `privilege.revoke_verified` | Post-revocation check passed |

This chain still needs to be interpreted according to the target system's authorization mechanism. If an already-issued session or token retains privileges independently of the binding, evidence of handling or bounding the validity of that session/token is required. Do not treat the binding removal timestamp as the moment all access capability ended if the architecture does not guarantee it.

If the final event does not appear, the appropriate conclusion is “no revocation verification evidence exists in current data.” That differs from asserting “revocation definitely failed.” The system may have revoked it while logs were delayed, the source was interrupted, or the check did not run.

A reconciliation program should clearly distinguish three situations:

1. Confirmed that the privilege still exists past expiration.
2. Confirmed that the privilege is no longer present within the check scope.
3. Insufficient evidence to determine.

Making this distinction helps alerts reflect true risk and avoids closing incidents based solely on a success label in the control plane.

## 9. Reliable Logging in the Granting Flow

### 9.1. Do Not Treat Log Emission as an Unchecked Side Effect

If a system grants privilege successfully and calls a logging function while ignoring errors, the privilege may exist without audit evidence. Conversely, a “success” log written before target confirmation can fabricate false evidence.

A common design is to durably persist execution intent and the associated audit event before dispatching the task to the connector. If business state and the event queue reside in the same transaction-capable database, both can be written in one transaction using the outbox pattern.

```text
Inside internal transaction:
    validate decision and grant conditions
    persist execution task in pending state
    persist apply_requested event into outbox
Commit

Execution worker:
    claim task with stable operation_id
    check conditions and validity window still hold
    call target system using supported anti-duplication capabilities
    persist outcome evidence or unknown state
    emit outcome event from durably stored data
    run or schedule post-change verification check
```

An internal transaction does not make changes on an independent target system atomic with the PAM database. The gap between target execution and recording the outcome still must be handled via idempotency where possible, state read-back, and reconciliation.

If the connector crashes after the target system applied the privilege, recovery must recognize the existing task. Sending a new privilege grant request without reconciliation can create duplicate grants or unintentionally refresh the expiration.

### 9.2. Designing for Duplicates and Late-Arriving Events

Log transport mechanisms may replay when acknowledgments are lost. The receiving system should support duplicate detection by `event_id` within the appropriate source scope while preserving traces needed to investigate transport errors.

Distinguish between:

- **Replaying the same event:** keeps the same `event_id`.
- **A new execution attempt:** has a new `attempt_id` and corresponding events.
- **A new grant:** has a new `grant_id` even if subject and resource match the previous one.

Do not use the tuple “user + role + day” for deduplication. Two valid grants on the same day could be collapsed into one, corrupting duration and the revocation chain.

When events arrive late, the current-state table must not regress from “revocation verified” back to “granted” just because the grant application log was ingested later. State transitions must rely on valid state and event relationships, not ingestion time alone.

### 9.3. When the Audit Pipeline Fails

Clear operational decisions are needed for each action type. For high-risk privileges, durable evidence persistence may be required before executing the grant. If the central log store is unavailable while the source maintains a durable queue, monitor queue capacity, latency, and replay capability.

If durable evidence persistence is no longer possible, the system must follow an approved fallback plan for that situation. Emergency exceptions require privilege bounds, time bounds, and specific alternative evidence storage mechanisms.

Do not mechanically apply the same handling to granting and revoking. Blocking a revocation task merely because the central log system is failing can prolong dangerous privileges. The revocation flow must be designed to execute and persist evidence via an appropriate durable channel during outages.

## 10. Data That Should Not Enter Logs

Privilege grant logs must describe the granting and use of privileges, not become a secondary secret store.

Do not log:

- Passwords, private keys, secret values, OTPs, or recovery codes.
- Access tokens, refresh tokens, session cookies, and authorization headers.
- URLs containing credentials or query strings holding sensitive data.
- Full unfiltered vault API requests/responses.
- Command contents, environment variables, or free-text tickets that might contain secrets without sanitization.
- Personal data unnecessary for the defined traceability goal.

Instead of logging secret values, store secret identifier, version, operation type, and authorized subject. Do not treat hashing a password or token before logging as safe by default: hashed data can still enable guessing or unnecessary correlation.

A practical implementation uses an explicit field allowlist schema, enforces size limits, and sanitizes free-text fields. When linking to sensitive documents is needed, store a reference and control read access to the document separately.

With text-based logs, user-entered data may contain newlines or strings spoofing log structure. Prefer structured logs with a proper serializer; do not concatenate request reasons directly into a log line in ways that break event boundaries.

## 11. Protecting Evidence from Modification, Deletion, and Exposure

A person capable of granting privileged access should not implicitly be able to delete traces of that action. Separate PAM administration privileges, log pipeline administration privileges, and evidence store access based on environmental risk.

Measures to consider include:

- Transporting logs over channels with source authentication and content protection.
- Storage restricting modification or deletion, with appropriate retention mechanisms.
- Scoping read access by investigative need; auditing access and export of evidence itself.
- Retaining schema versions, role definitions, and policies long enough to interpret historical events.
- Monitoring changes to audit configuration, disabling of log sources, retention changes, and data deletions.
- Testing search, retrieval, and recovery of stored data.

If signatures, manifests, or hash chains are used to assist tamper detection, manage keys and trust anchors separately. A hash field stored alongside the log in the same place where an attacker has permission to alter both is insufficient to prove log integrity.

Tamper detection mechanisms also do not prove completeness by themselves. An attacker may try to prevent events from being created or sent in the first place. Therefore, continue reconciling against actual privilege state and monitoring log source health.

Retention periods must stem from investigative needs, organizational policy, and obligations applicable in the specific context. No single day count suits all systems. Also ensure documents referenced in logs remain retrievable throughout the period the evidence is needed.

## 12. Reconciliation and Alerting Based on Grant Logs

### 12.1. Periodic Reconciliation

Reconciliation should combine at least three data sets:

1. Grants that PAM believes are currently or were previously active.
2. Privileges observed on target systems.
3. Related decision and execution event chains.

Notable discrepancies include:

| Discrepancy | Possibilities to Check | Investigative Action |
|---|---|---|
| Privilege exists on target with no grant found | Direct grant, missing data, or alternate admin path | Identify source of change and authorization basis |
| Approval exists with no execution outcome | Hung task, connector error, or lost logs | Check operation and state on target |
| Application log exists with wrong role or resource | Mapping error or scope expansion | Compare decision against actual change |
| Privilege remains past expiration | Scheduler error, failed revocation, or privilege from another source | Check privilege provenance and expiration mechanism |
| Revocation log exists yet privilege remains active | Cache, old session/token, or another grant | Check the exact authorization path and verification check |
| No logs received from a source | Pipeline error or disabled source | Check heartbeat, queues, and source configuration |

For sources with normal latency, allow a reasonable wait window before concluding an event is missing. However, that window should not obscure situations where a privileged grant is confirmed active past expiration.

### 12.2. Illustrative Alert Rules

Useful rules include:

- Granting privileges in a sensitive scope without a verifiable allow decision.
- Applied scope broader than approved scope.
- Extending privilege without justification or an accountable person per workflow.
- Privilege persisting past expiration plus allowed processing time.
- Repeated revocation failures for the same grant.
- Break-glass used or extended outside procedure.
- Audit configuration disabled near the time of a privilege change.
- Service account receiving stronger privileges than its approved profile.
- A source stopping log transmission while privilege change activity still occurs on the target.

Do not conclude fraud solely because requester and approver are identical. That is a signal to inspect under the organization's separation-of-duties policy; some automated request types or exceptions have specific rules.

An example of overdue reconciliation logic can be written in pseudocode:

```text
For each grant that was ever applied:
    if current time has not exceeded approved expiry:
        do not classify as overdue
    if a valid extension decision exists:
        evaluate against new expiry and preserve change chain
    if target check confirms privilege from grant still exists:
        alert confirmed overdue privilege
    if sufficiently fresh verification evidence is absent:
        create reconciliation task, classify as unknown
    if privilege from grant is confirmed absent:
        check session/token handling requirements per target mechanism
```

Classifying this way is better than simply searching “revocation log missing,” because absence of a log does not reliably tell you the state of the privilege.

## 13. Using Logs During Incident Investigation

Suppose at 10:00 an unauthorized administrative action occurred on `host-prod-17`. An investigative workflow can follow this sequence:

1. Identify the identity executing the action and the evidence source for that action.
2. Find grants, roles, and privilege sources applicable to that identity at 10:00.
3. For each grant, trace back to the request, decision, approval, policy, and approved scope.
4. Reconcile against target system logs to identify actual privilege changes.
5. Inspect extension history, revocation, and verification evidence.
6. Correlate the sessions, tokens, credentials, or access paths used.
7. Document which segments of the chain are confirmed, which lack sufficient evidence, and clock skew across sources.

If a JIT grant ended at 09:20 yet the account still performed administrative actions at 10:00, multiple hypotheses exist: the privilege was not revoked, an old session retained the privilege, the account held another grant, or identity data was miscorrelated.

Do not immediately pick one hypothesis just because it fits a label in PAM. Privilege grant logs provide the baseline chain for testing hypotheses, while conclusions must rest on sufficiently trustworthy evidence of actual actions and privileges.

## 14. Practice Exercise: Designing Privilege Grant Logs

### Scenario

An engineer requests to modify service configuration on a production server. The privilege permits only a defined set of maintenance operations for 15 minutes. A connector performs privilege assignment; a scheduler handles revocation. A deployment service account also uses the same PAM platform but receives privileges based on workload identity.

### Requirements

Design an event set for both subject types without mixing requester and privilege-receiving subject. Then describe how to handle the following cases:

1. Request denied.
2. Approved, but the connector cannot reach the target.
3. Target added the binding, but the connector lost the response.
4. Retry picks up the same task again.
5. Binding revocation succeeded, yet an active session still exists.
6. Logs from the target system arrive late.
7. Audit queue is full when a new grant request arrives.
8. An administrator grants the same privilege directly on the target.

### Self-Check Criteria

- Each event has clear meaning and accurately reflects the evidence provided by the source.
- Request, decision, grant, operation, attempt, and target change can be linked.
- Privilege scope has identifiers and versions sufficient for later interpretation.
- Unknown outcomes are represented distinctly from failure and success.
- Approved expiration is not confused with the time the privilege actually lost effect.
- Replaying events does not drop another valid privilege grant.
- No credentials or tokens appear in payloads.
- There is a way to detect missing events and reconcile against the target system.
- There is a clear owner or mechanism responsible for overdue privileges and failed revocations.

## 15. Common Design Mistakes

| Mistake | Consequence | Corrective Direction |
|---|---|---|
| Logging only “grant success” | Unable to determine scope and justification | Separate subject, resource, privilege, decision, and outcome |
| Using one `user` field for all roles | Confuses requester, recipient, and connector | Model each identity role explicitly |
| Keeping only the current policy | Cannot reconstruct historical decisions | Retain versions or controlled snapshots |
| Logging success right after approval | Masks privilege application errors | Separate decision from execution and verification |
| Treating timeout as no change occurred | Retries may double-grant or unintentionally extend | Use unknown state and reconcile |
| Treating expiration as complete revocation | Misses lingering privileges | Track revocation execution and post-revocation checks |
| Watching only PAM logs | Misses direct changes on target | Collect target logs and reconcile state |
| Logging entire API payloads | Leaks secrets or unnecessary data | Use explicit field allowlist schema and sanitize free text |
| Using hashes instead of all other protections | Cannot detect events dropped at the source | Combine storage, source, transport protection, and reconciliation |
| Counting only received record totals | Silent sources can still look normal | Monitor heartbeats, latency, and sequence gaps |

A privilege grant log design meets its goal when operators can link authorization justification to actual changes, know where evidence is missing, and track privileges until they lose effect within the verified scope. That is the basis for validating JIT, JEA, and least privilege using operational data rather than intended configuration alone.
