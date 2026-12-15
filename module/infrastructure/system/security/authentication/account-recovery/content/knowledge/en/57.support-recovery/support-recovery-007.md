# Support action audit — Auditing support actions in account recovery

When users lose a password, MFA, passkey, or authentication device, support may participate in reviewing cases, approving a recovery step, or requesting session revocation. Because these operations can change account control, they must leave a trustworthy trail of who acted, on what decision basis, and with what actual outcome.

**Support action audit is the structured recording of actions by support staff and executing systems during recovery, enabling accountability, abuse detection, and incident reconstruction.**

A ticket note saying "assisted customer" cannot substitute for an audit. Nor does an audit line by itself prove the requester is the account owner or that the action was authorized. Identity verification, authorization, and evidence logging must work together while keeping distinct responsibilities.

The events, fields, and processing flows below are illustrative designs and should be adapted to your system's recovery policy and architecture.

## 1. Questions the audit must be able to answer

When inspecting a support-assisted MFA replacement, it must answer:

- Who initiated the action and which support privilege were they using?
- Which tenant, account, and recovery case did the action target?
- Which verification basis did the system accept for that exact action?
- Who approved, what scope did they approve, and for what time window?
- Under which policy version did the backend allow or deny it?
- What did the operation actually change?
- Did dependent tasks such as session revocation complete or remain pending?
- Were there retries, scope changes, exceptions, or unknown outcomes?
- Who subsequently read or exported the evidence?

OWASP recommends logging administrative privilege usage and designing logs with sufficient info on timestamp, location, subject, and action. Interaction identifiers help link events belonging to the same interaction. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

In recovery, business semantics must be added: "staff clicked a button" differs from "backend authorized" and differs from "change applied".

## 2. Support audit differs from ticket notes and technical logs

| Source | Primary role | Limit |
| --- | --- | --- |
| Support ticket | Communication, case tracking, and task handling | Contents may be edited; ticket status does not prove credential change |
| Business audit | Record security-relevant decisions and changes | Requires trusted producers and protection mechanisms |
| HTTP access log | Record endpoint access | HTTP 200 may merely mean request intake |
| Technical trace/log | Explain execution paths and errors | May be sampled, incomplete, or vary by configuration |
| Verification evidence store | Hold documents or results for verification | Contains sensitive data with separate permissions and lifecycle |

A typical scenario:

```text
Ticket: "customer reported lost phone"
Audit: support.recovery.action.requested
Audit: support.recovery.action.denied
Reason: IDENTITY_ASSESSMENT_INSUFFICIENT
```

Closing the ticket after the conversation must not turn a `DENIED` event into a successful reset.

A ticket ID is a context link. It is not identity verification proof, an approval token, or account access authority.

## 3. Identifying actions that must be logged

Do not log only successful operations.

| Action group | Useful event examples |
| --- | --- |
| Case access | Opening account details, viewing recovery history, viewing evidence |
| Verification evaluation | Recording assessment results, requesting additions, escalating to specialists |
| Approval management | Proposing, approving, denying, revoking, or expiring approvals |
| Recovery execution | Issuing bounded recovery grant, requesting factor replacement, cancelling flow |
| Session control | Requesting revocation, completion, failure, or unknown outcome |
| Exception management | Requesting emergency privileges, using or terminating granted privileges |
| Data export and usage | Downloading reports, exporting cases, sharing via permitted channels |
| Unauthorized actions | Wrong tenant, missing permission, self-approval, using stale approval |
| Workflow changes | Changing scope, changing recovery destination, modifying assessment affecting decisions |

"Viewing data" can be sensitive even without modifying the account. Staff viewing bulk cases outside assigned work must also be detectable.

Do not log every UI render as a new business action. Choose event boundaries reflecting actual access or decisions reconcilable with the backend.

## 4. Separating requester, approver, executor, and target account

An event containing only `user_id` is very easy to misinterpret.

For example:

```text
Agent A proposes action.
Agent B approves.
Recovery service C executes.
Account U is affected.
```

Roles that must be distinguished:

| Role | What must be represented |
| --- | --- |
| Initiator | Person or workload that initiated the command |
| Approver | Principal that made the approval decision in the corresponding workflow |
| Executor | Service or process applying the change |
| Subject/target | Affected account, tenant, or resource |
| Reviewer | Person reviewing the case or audit after the action |

Do not record service account C as the approver merely because it calls the credential-change API. Nor record U as the actor if the operation was initiated from support tools.

With delegated access or "act as user" UIs, the audit must still preserve the real staff identity, delegation context, and target subject. Never erase the support-origin trail by storing only the effective user.

Identifiers are obtained by the backend from a trusted authentication context. Clients must not submit `actor_id`, `approver_id`, or `is_admin=true` and have them recorded as truth.

## 5. Recording authorization basis at the time of action

An employee's current role is insufficient to explain a past action. They may have changed teams, ended their shift, had permissions revoked, or left the company.

Audits may reference:

- Stable staff identity and tenant/support scope.
- Authenticated support or work session.
- Re-authentication result required for sensitive operations.
- Time- and scope-bounded privilege grant.
- Applicable authorization policy and version.
- Ticket/case permitted to handle.
- Role-conflict control decision.

Do not store support session cookies or access tokens in audit logs. A `support_session_ref` must be an internal reference incapable of granting access like a bearer token.

When reviewing old events, do not use current roles to rewrite the answer to "was this person authorized at that time?". There must be a trail of the grant, policy, and decision at the relevant timestamp.

If referenced metadata has been purged per retention policy, the system must explain that gap. Never backfill blanks with current data as if it were a historical snapshot.

## 6. Logging identity verification without logging secrets

Recovery support routinely faces social engineering: requesters creating urgency pressure, knowing extensive personal info, or claiming ties to executives.

OWASP notes that MFA recovery must avoid becoming a bypass; when using support teams, strict identity verification tailored to application context is required. Auditing that process provides accountability for applying it. [OWASP: Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa)

An assessment audit section can record:

```text
assessment_ref
assessment_version
method_class
result
scope_of_assurance
assessor_ref
policy_version
assessed_at
valid_until, if specified by workflow
```

Do not copy OTPs, recovery codes, secret answers, tokens, or document photos into events.

Distinguish:

```text
result = SUFFICIENT_FOR_REQUESTED_ACTION
```

from a broad assertion:

```text
identity_verified_forever = true
```

An assessment sufficient to review a case is not necessarily sufficient to change a recovery address or remove MFA. The audit must express the scope the verification decision actually supports.

A note saying "customer stated full name correctly" does not become a valid verification result. If policy forbids relying on that info, logging it does not legitimize the action.

## 7. Approvals must bind to a specific action

An event "B approved ticket T" is too vague if T can still change the target account or operation type.

An approval should bind to an immutable or version-checked dataset:

```text
approval_request_id
target tenant and account
action_type
proposed privilege scope
command or action specification
related account_version / recovery_flow_version
assessment_ref and version
requester_ref
approver_ref
decision
policy_version
issued_at and expires_at
```

If using a fingerprint for the action specification, a canonical representation and clear verification method are needed. A lone hash does not prove who approved or whether they had authority.

When scope, destination, assessment, or account state changes in a way that invalidates the old approval, the backend must re-evaluate under policy. Do not just update the ticket and continue using the old decision.

If policy requires separating proposer and approver, enforce via stable human identities rather than merely two different login sessions.

Audits must also log denials:

```text
reason_code = SELF_APPROVAL_NOT_ALLOWED
reason_code = APPROVAL_EXPIRED
reason_code = ACTION_SPECIFICATION_CHANGED
reason_code = ACCOUNT_VERSION_CHANGED
```

Two people agreeing does not replace mandatory user evidence. Approvals help control staff actions; they do not manufacture proof of account ownership.

## 8. Designing event lifecycles around known facts

An illustrative event sequence:

```mermaid
sequenceDiagram
    participant A as Proposing agent
    participant S as Support backend
    participant B as Approver
    participant R as Recovery service
    participant L as Audit store

    A->>S: Propose action for case
    S->>L: action.requested
    S->>S: Check permissions and assessment
    B->>S: Approval decision
    S->>L: approval.recorded
    S->>R: Scope- and version-bound command
    R->>R: Re-check conditions at execution time
    R->>L: action.committed or action.denied/failed
    R-->>S: Outcome per actual state
```

State names must carry a contract:

| Event/state | Permitted assertion |
| --- | --- |
| `REQUESTED` | The system received the request |
| `AUTHORIZED` | Authorization decision for the corresponding scope was recorded |
| `COMMITTED` | Described internal change committed |
| `DISPATCHED` | Work was forwarded via the defined mechanism |
| `COMPLETED` | Specific completion condition was confirmed |
| `DENIED` | Request disallowed per recorded decision |
| `FAILED` | A step failed with a determined outcome |
| `UNKNOWN/PENDING` | Insufficient data yet to conclude final outcome |

Do not use "completed" for every endpoint returning 202 or every transaction that succeeds in writing an outbox row.

For session revocation at another service, the local event can be `session_revocation.requested`. Emit `session_revocation.completed` only when the revocation model's outcome has been confirmed.

## 9. Example of a structured audit event

The example below records issuing a bounded recovery grant after support approval. It does not yet assert that new MFA has been enrolled.

```json
{
  "event_id": "event-example-901",
  "schema_version": 1,
  "event_type": "support.recovery.action.committed",
  "occurred_at": "2026-11-24T09:15:31Z",
  "recorded_at": "2026-11-24T09:15:32Z",
  "initiator": {
    "type": "SUPPORT_AGENT",
    "ref": "agent-21",
    "support_session_ref": "support-session-87",
    "privilege_grant_ref": "grant-56"
  },
  "executor": {
    "service": "recovery-service",
    "workload_ref": "workload-4"
  },
  "subject": {
    "tenant_ref": "tenant-7",
    "account_ref": "account-315"
  },
  "case_ref": "case-204",
  "recovery_flow_ref": "flow-639",
  "command_ref": "command-118",
  "action": {
    "type": "RESTRICTED_RECOVERY_GRANT_ISSUED",
    "scope": "ENROLL_REPLACEMENT_MFA",
    "recovery_grant_ref": "recovery-grant-73"
  },
  "verification": {
    "assessment_ref": "assessment-92",
    "assessment_version": 3,
    "result": "SUFFICIENT_FOR_REQUESTED_ACTION"
  },
  "approval": {
    "request_ref": "approval-request-14",
    "decision_ref": "approval-decision-18",
    "approver_ref": "agent-48"
  },
  "authorization": {
    "decision": "ALLOW",
    "policy_version": "support-recovery-policy-9",
    "reason_code": "SCOPED_APPROVAL_AND_ASSESSMENT_VALID"
  },
  "outcome": {
    "local_change_committed": true,
    "user_enrollment": "REQUIRED",
    "session_revocation": "REQUESTED"
  }
}
```

All identifiers are mock data. `recovery_grant_ref` is a reference incapable of executing recovery.

The event suffices to trace the actor, basis, and local outcome. Referenced records must still be stored and protected per their purpose; never assume having an ID makes evidence sufficient.

For before/after values, log only confirmed changes at the necessary level, such as revoked method type or state version. Do not log full credential objects, private keys, TOTP secrets, or bearer values.

## 10. Tying sensitive changes to durable auditing

If an account change commits while the audit is written only via a subsequent network call, the process may crash in between and leave an untraceable action.

In a shared-database design, business changes and required audit/outbox records can be saved in the same transaction. A relay forwards committed events to an independent audit store afterward.

Transactional outbox bridges the dual-write gap with an atomic local save. Because relays can deliver duplicate events, consumers need idempotency keyed by event identity. [AWS Prescriptive Guidance: Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)

Illustrative pseudocode:

```text
receive command and staff context from trusted backend

check case access permissions
if unauthorized:
    record denial event via appropriate durable path
    return

begin transaction:
    lock relevant business state
    re-check account/recovery version
    check assessment, approval, scope, and expiration
    determine whether command already executed

    if command already completed:
        return existing outcome per idempotency contract

    apply permitted internal changes
    save command outcome
    write action.committed event and required outbox entries

commit
return outcome reflecting committed portion
```

This is a conceptual model, not complete production code.

Key points to maintain:

- UI checks do not replace backend checks.
- Approvals may expire or account state may change before execution.
- Denial events inside a rolled-back transaction need a proper recording path; do not expect them to survive rollback on their own.
- If a mandatory durable trail cannot be stored for a sensitive operation, the illustrative design blocks committing that operation.
- A temporarily slow collector differs from having no durable storage left. A protected outbox/spool can be used per architecture.
- Do not disable auditing and re-run the operation just to bypass logging errors.

For external system calls, a local transaction does not prove whether external side effects occurred. Command state, idempotency, and corresponding outcome reconciliation are required.

## 11. Retries, duplicate operations, and unknown outcomes

Staff may click again because the browser stops responding. The backend may retry because a queue or target service fails.

Distinguish:

```text
command_ref: stable identity of the business command
attempt_ref: identity of each processing attempt
event_id: identity of a specific audit event
```

Do not generate a new command ID for every retry of the same request and accidentally grant recovery multiple times.

A redelivered audit message keeps the same event ID. The receiving store must not create another logical success action merely from receiving two copies of the same event.

If a new attempt carries meaningful info to record, it gets its own event ID with the same command reference. For example:

```text
command-118 / attempt-1 → external outcome unknown
command-118 / attempt-2 → reconciliation finds already executed
command-118            → completed per confirmed outcome
```

Do not edit an old `UNKNOWN` event to `SUCCESS` as if the system knew the outcome from the start. Write a supplemental event or reconciliation result to preserve the timeline.

If a compensating action must be taken, that is a new command linked to the old command, with separate authorization checks and auditing. Business-level "rollback" does not mean erasing the trace of what happened.

## 12. Emergency privileges and exception behavior

An organization-approved emergency process may grant short-lived authority to handle incidents. Audits must capture enough to explain using this privilege.

This can include:

- Activation reason and incident ticket.
- Who requested, who permitted, and granted scope.
- Start time, expiration, and privilege revocation.
- Actions executed under that grant.
- Verification conditions that still had to be met.
- Post-use reviewer and review outcome.

Do not let staff enter an "emergency" reason code and bypass all controls on their own. A reason code describes a decision, not authority.

Logging `exception_used=true` is also too sparse. It is necessary to know which exception, under which policy, and with what constraints.

Exception audits must be routed to a protected destination where the user exercising that privilege cannot delete or conceal traces using ordinary support permissions.

## 13. Protecting the audit store and sensitive data

Audit logs can contain details about accounts, staff, and how the system decides recovery. Broad read permissions can also create risk.

Design-level separation of duties:

| Role | Typical permissions to consider |
| --- | --- |
| Support agent | View portions needed for assigned cases |
| Recovery backend | Append events per schema, no arbitrary history edits |
| Investigation team | Retrieve evidence within permitted scope |
| Storage administrator | Operate store under controlled permissions |
| Retention worker | Process eligible data under a separate policy |

Do not grant staff audit edit/delete rights merely because they hold recovery execution permissions.

Measures can include append-only storage, independent replicas, integrity verification, key separation, and permission-change monitoring. Hashes recomputed by the same principal allowed to alter data do not by themselves guarantee integrity.

Input constraints:

- Use defined fields and enums, avoiding arbitrary metadata objects dumping entire requests.
- Normalize lengths, encodings, and control characters in notes.
- Render untrusted content safely in the audit UI.
- Prevent ticket contents from injecting log lines or forging a success event.
- Do not put error messages containing tokens or user data into reason fields.
- Separate verification documents and call recordings, if used, into a dedicated store with appropriate policies.

Viewing, exporting, changing permissions on, and processing audit data also require trails. Design pipelines to avoid generating an infinite log loop from logging itself.

## 14. Detecting abuse from event sequences

Individual events may look valid while a sequence of actions is anomalous.

| Observed pattern | What to examine |
| --- | --- |
| One agent resets many accounts in a short time | Privilege abuse, buggy automation, or special incident shift |
| Repeated views of accounts outside ticket scope | Non-work-related access |
| Approvals repeatedly denied yet action still occurs | Control-bypass execution path or broken linkage |
| Changing recovery email followed immediately by changing MFA | Change sequence potentially transferring control |
| Same agent appears as both proposer and approver | Separation-of-duties violation if policy requires |
| Frequent use of emergency privileges | Overly broad scope or process abuse |
| One case transferred across multiple agents after denials | Possible agent shopping |
| Credential change logged with no associated basis | Missing audit, wrong schema, or out-of-band operation |

These patterns are signals for review, not automatic conclusions of staff misconduct. Shifts, widespread outages, and account types can produce different baselines.

Audit quality itself also needs monitoring:

```text
late-arriving events
outbox or collector backlogs
events missing mandatory references
completed commands lacking matching events
duplicate events with conflicting payloads
untrusted writers
broken request–approval–execution chains
```

If alerts rely on out-of-order event arrival, consider occurred-at time, ingested-at time, and reconciliation status. Do not conclude approval is missing merely because an execution callback reached the audit store before the approval event.

## 15. Reconstructing a support case

Suppose a requester reports a lost MFA device. A sequence is recorded:

| Milestone | Event | Meaning |
| --- | --- | --- |
| T0 | Agent A opens assigned case | Case-linked support access occurred |
| T1 | Assessment version 1 insufficient | Insufficient basis for proposed action |
| T2 | Reset proposal denied | No account change under that command |
| T3 | Case supplemented, assessment version 2 passes scope | New result without altering T1 history |
| T4 | A proposes issuing bounded enrollment authority | Specific scope, bound to account and version |
| T5 | B approves per policy | Support decision recorded separately |
| T6 | Backend re-checks and commits grant | Confirms grant issuance only |
| T7 | User completes enrollment | User-executed event, distinct from support action |
| T8 | Session service confirms requested revocation | Post-recovery protection outcome exists |
| T9 | System generates security alert | Notification reference exists; delivery not yet assumed |

A reconstruction report must show which source each piece of data came from, which references could not be retrieved, and which steps remain unknown. Do not flatten the entire chain into "A reset MFA successfully" when the user and multiple services performed distinct steps.

If T8 fails, closing the ticket at T9 must not erase the incomplete revocation status. If T5 used an expired approval, reflect the check decision at T6 and what the backend actually did.

## 16. Mistakes to avoid

| Choice | Consequence |
| --- | --- |
| Logging only "agent handled ticket" | Unknown action and security impact |
| Using one `user_id` for both agent and target account | Loss of accountability |
| Trusting client-declared actor/approver | Audit spoofing possible |
| Approvals unbound to scope and version | Old decisions usable for new actions |
| Auditing only successes | Loses trail of bypass attempts and denied actions |
| Logging success before transaction or work completes | Evidence fails to reflect actual outcome |
| Retries minting arbitrary new commands | Can apply the same side effect multiple times |
| Logging tokens, OTPs, or credential secrets in events | Audit store becomes a privilege-leak source |
| Staff able to edit/delete their own audits | Easy to conceal mistakes or misconduct |
| Ticket `CLOSED` treated as recovery `COMPLETED` | Authentication work or session revocation may still be missing |
| Retaining audits indefinitely by default | Increases sensitive data exposure and complicates lifecycle governance |
| Treating having audits as having verified identity | Logging does not replace recovery controls |

A support trail is valuable when it accurately links people, permissions, cases, decisions, and outcomes actually confirmed by the backend. It helps explain and control privileged actions while keeping identity verification and account recovery authorization responsibilities distinct.