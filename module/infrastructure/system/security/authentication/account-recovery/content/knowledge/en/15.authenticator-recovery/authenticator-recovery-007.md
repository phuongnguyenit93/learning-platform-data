# Authenticator Recovery Audit

## 1. Objectives and Scope

**Authenticator recovery audit** is the recording, reconciliation, and evaluation of evidence from the authentication factor recovery process to answer: who was granted authority to replace an authentication factor, under what conditions, what changes did the system make, and what old access paths remain active?

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, "successful recovery" must be evaluated based on account control after the entire process. A reset-succeeded notification does not yet show whether the lost device was disabled, old refresh tokens were revoked, or the account owner received an alert.

This lesson belongs to the **Authenticator Recovery** chapter and focuses on designing audit trails and using them to uncover gaps. Topics covering identity verification, single-use tokens, and session controls are examined under the question: **can an auditor prove they were properly applied to this specific recovery?**

After this lesson, learners can:

- Construct an event chain from the recovery request through when protective controls take effect.
- Distinguish verified evidence, claimant assertions, and execution outcomes.
- Design audit events detailed enough for investigation without exposing authentication secrets.
- Detect gaps between approval decisions, authenticator replacement, session revocation, and notification delivery.
- Write audit findings with evidence, impact scope, and remediation verification conditions.

### 1.1. Objects to Distinguish

| Object | Meaning in This Lesson |
| --- | --- |
| Authenticator | A means of proving authentication authority, such as a TOTP app, security key, or passkey |
| Recovery case | A business record grouping all steps of one recovery attempt |
| Recovery grant | A temporary, purpose-scoped grant permitting execution of a specific recovery step |
| Audit event | A structured record of an event or decision that occurred |
| Audit review | The activity of evaluating the evidence chain and effectiveness of controls |
| Security incident | An incident requiring investigation and handling upon signs of unauthorized recovery or loss of control |

For TOTP, replacing an authenticator typically means issuing a new secret and disabling the old secret. For passkeys, the service registers a new credential and revokes old credentials within the defined scope; the service does not recover private keys from logs. If a credential has multiple synced copies, deleting the credential record server-side and removing copies across all devices are two different things. Audits must accurately reflect the scope the system actually controls.

NIST SP 800-63B-4 requires maintaining authenticator records bound to accounts and timestamps of key lifecycle events. The document also requires notifying the account owner during recovery. These are two useful reference points for audits. [NIST — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

The states, event names, and architectural patterns below are **illustrative design proposals for this lesson**, to be adapted to the product's risk model; they are not a NIST compliance certification.

## 2. Audit Questions and Invariants to Protect

Audits should start with questions about account control, then select the data to collect.

| Question | Invariant to Check | Required Evidence |
| --- | --- | --- |
| Who is authorized to replace an authenticator? | Decisions rely on valid policy and qualifying evidence | Verification decision, policy version, evidence links |
| Can evidence from account A be used for B? | Grants and evidence bind to account, tenant, case, and purpose | Server-reconciled identifiers |
| Can a code be used twice? | Code or grant consumption is atomic and time-bounded | Consumption status, concurrency outcome, replay rejection events |
| Can temporary authority become full access? | Recovery grants permit only issued steps | Permission scope and authorization check results at relevant APIs |
| Was the new authentication factor truly verified? | New credentials activate only after factor-appropriate confirmation | Enrollment check outcome and activation timestamp |
| Can the old authenticator and old sessions still be used? | Invalidation scope matches the risk-handling decision | Revocation outcomes, security version, reuse test attempts |
| Can helpdesk staff bypass conditions unilaterally? | Exceptions are controlled, separating proposer and approver when policy requires | Staff identity, approval, reason, expiration |
| Does the user have a chance to detect spoofing? | Notifications go to appropriate channels existing prior to changes | Channel version reference, delivery status, dispute guidance |

In particular, "account is logged in" does not by itself prove the person requesting an MFA change is the owner. Session cookies can be stolen; audits must record re-authentication check outcomes rather than inferring them from session presence.

OWASP views changing MFA factors as a high-risk operation: appropriate verification is needed, avoiding relying solely on an active session, and notifying the user when factors change. [OWASP — Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

### 2.1. Identify All Entry Paths

Review scope must include:

- Self-service flows on web and mobile applications.
- APIs for helpdesk, administrators, and exception recovery workflows.
- Background jobs changing state, retrying notifications, and retrying session revocations.
- Identity services or external verification providers.
- Abandoned, cancelled, expired, denied, and post-completion disputed scenarios.

Inspecting only self-service endpoints may cause an audit to miss an admin tool that deletes MFA directly.

## 3. Modeling the Lifecycle to Read Both Successes and Failures

A reference model:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VERIFYING
    VERIFYING --> DENIED: Conditions not met
    VERIFYING --> APPROVED: Evidence accepted
    APPROVED --> BINDING: Use scoped grant
    BINDING --> CONTROLS_PENDING: Commit security change
    CONTROLS_PENDING --> COMPLETED: Completion conditions confirmed
    REQUESTED --> CANCELLED
    VERIFYING --> CANCELLED
    APPROVED --> EXPIRED
    BINDING --> EXPIRED
    CONTROLS_PENDING --> REMEDIATION_REQUIRED: Timed out or non-self-healing error
    REMEDIATION_REQUIRED --> COMPLETED: Remediated and re-confirmed
    COMPLETED --> DISPUTED: Account owner objects
    DISPUTED --> INCIDENT_REVIEW
```

State transitions must be validated server-side. Browser data is merely request input. Cancellation and expiration edges in the diagram are simplified; an actual design must specify which states remain cancellable and how already-committed changes are handled.

Several transition points require clear explanation:

- `APPROVED`: conditions to issue recovery authority were met; does not yet mean the new credential is active.
- `BINDING`: the claimant is proving control of the new authenticator.
- `CONTROLS_PENDING`: local changes committed; tasks remain awaiting confirmation on other systems.
- `COMPLETED`: policy-defined completion criteria were met; does not automatically mean an email was read.
- `DISPUTED`: an objection was received; the objection itself still requires verification before concluding account takeover.

In this example, completion criteria include: the new credential is valid, credentials slated for revocation were disabled, session controls were confirmed, and notification obligations reached the minimum policy-accepted state. If a notification was only queued, reflect that exact state.

Never "rewrite" history by mutating a success event into a failure. When issues emerge after commit, append compensating or remediation events linked to the original event.

## 4. Designing the Audit Event Chain

### 4.1. Event Names Express Known Facts

Separating intent from outcome helps avoid misinterpretation:

| Phase | Illustrative Event | What Must Be Proven |
| --- | --- | --- |
| Intake | `recovery.request_recorded` | System received a request; does not assert the claimant is the owner |
| Verification | `recovery.proof_evaluated` | Which evidence was evaluated, by which verifier, and with what outcome |
| Decision | `recovery.decision_recorded` | Allow, deny, or require further review, under which policy version |
| Exception | `recovery.override_approved` | Who approved the exception and its scope limits |
| Grant | `recovery.grant_issued`, `recovery.grant_consumed` | Temporary authority issued and used, containing no token value |
| Binding | `authenticator.binding_verified` | New credential check step passed |
| Change | `authenticator.replacement_committed` | State change committed at the authoritative data source |
| Revocation | `session.revocation_requested`, `session.revocation_confirmed` | Distinguish sent command from confirmed enforcement |
| Notification | `notification.queued`, `notification.provider_accepted`, `notification.failed` | Delivery progress and the limits of each status |
| Closure | `recovery.completed`, `recovery.expired`, `recovery.cancelled` | Business outcome and satisfied conditions |
| Objection | `recovery.disputed` | Feedback and link to investigation case |

Every product need not emit these exact names verbatim. What must be preserved is the distinction between **request**, **decision**, **change commit**, and **enforcement at target systems**.

### 4.2. Recommended Fields in the Event Contract

| Group | Illustrative Fields | Why Needed |
| --- | --- | --- |
| Identifiers | `event_id`, `event_type`, `schema_version` | Deduplication and version-accurate decoding |
| Linkage | `recovery_case_id`, `operation_id`, `correlation_id`, `causation_event_id` | Connect events across services and trace direct cause |
| Timing | `occurred_at`, `recorded_at`, `ingested_at` | Distinguish when it happened, persisted, and reached central storage |
| Ordering | `case_sequence`, `account_security_version` | Read business order when clocks or networks vary |
| Target subject | `tenant_ref`, `account_ref` | Scope the account without using email as a correlation key |
| Actors | `actor_type`, `actor_ref`, `initiator_ref` | Distinguish claimant, approving staff, and executing service |
| Decision | `outcome`, `reason_code`, `policy_version` | Explain outcomes using controlled codes |
| Evidence | `proof_method`, `proof_result`, `evidence_ref` | Know what was checked without copying raw documents |
| Change | `old_authenticator_ref`, `new_authenticator_ref`, `revocation_scope` | Point out replaced targets and control scope |
| Source | `producer`, `producer_version`, `source_context_ref` | Identify the event-producing component and investigation context |

`account_ref` and `actor_ref` should be internal identifiers or appropriately scoped pseudonymous references. They may still constitute personal data if linkable back to an individual.

For unauthenticated requests, `actor_type=UNVERIFIED_CLAIMANT` accurately reflects the state of knowledge. Never take a caller-entered email and assign the account owner's `actor_ref`. Failed account lookups should be recorded in a restricted-access area while public responses avoid disclosing whether an account exists.

### 4.3. Example Commit Event

The following example uses dummy data and stores only non-authenticating references:

```json
{
  "event_id": "evt_demo_008",
  "event_type": "authenticator.replacement_committed",
  "schema_version": 1,
  "occurred_at": "2026-11-23T02:15:04.318Z",
  "recorded_at": "2026-11-23T02:15:04.320Z",
  "recovery_case_id": "rc_demo_042",
  "operation_id": "op_demo_019",
  "case_sequence": 8,
  "correlation_id": "corr_demo_731",
  "causation_event_id": "evt_demo_007",
  "tenant_ref": "tn_demo_01",
  "account_ref": "acct_demo_951",
  "actor": {
    "actor_type": "SERVICE",
    "actor_ref": "recovery-service",
    "initiator_ref": "claimant_demo_17"
  },
  "decision": {
    "outcome": "COMMITTED",
    "policy_version": "recovery-policy-v12",
    "reason_code": "APPROVED_GRANT_AND_BINDING_VERIFIED",
    "approval_event_ref": "evt_demo_004"
  },
  "change": {
    "old_authenticator_ref": "auth_demo_old",
    "new_authenticator_ref": "auth_demo_new",
    "new_authenticator_type": "WEBAUTHN",
    "account_security_version": 19,
    "revocation_scope": "ALL_PRE_RECOVERY_SESSIONS"
  },
  "producer": "recovery-service",
  "producer_version": "release-demo-12"
}
```

This event confirms the local change committed. It does not confirm that every resource server has rejected old tokens. That conclusion requires separate evidence from session mechanisms and validity checks.

## 5. Sufficient Evidence and Data That Must Be Excluded

Audits can become leak vectors if they ingest full requests, responses, or identity documents. OWASP recommends excluding or protecting passwords, access tokens, session identifiers, and sensitive personal data in logs; event data must also be sanitized against log injection. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

The lesson's design applies an allowlist of fields rather than serializing whole objects:

| Business Data | How to Represent in Audit |
| --- | --- |
| TOTP secrets, enrollment QR codes, private keys | Exclude from audits completely |
| OTPs, recovery codes, recovery tokens | Store only evidence type, record ID, or consumption outcome |
| Cookies, access tokens, refresh tokens | Use non-authenticating session references |
| Document photos, facial photos, call recordings | Store in a dedicated evidence vault when truly needed; audit holds only references |
| Notification email or phone number | Channel reference and channel version; partially mask if display is needed |
| IP, device info | Choose granularity per investigative need and appropriate retention |
| Free-form helpdesk comments | Length-limit, sanitize, separate from decision code fields |
| Risk scoring reasons | Store signal codes and model version in an appropriately access-controlled area |

Never log hashes of six-digit OTPs assuming that is safe: the tiny search space still permits exhaustive brute-forcing. For audits, a random evidence record ID suffices to link usages; no derivative of the secret itself is needed.

Original documents and evaluation events have different retention periods. When original evidence expires from retention, the audit record should reflect that status; do not leave links looking accessible or extend document retention merely because logs still exist.

If using HMAC to pseudonymize user identifiers, define key scope, key version, and key rotation plans. HMAC limits direct lookup without the key; it does not turn linkable data into anonymous data.

## 6. Recording Audits Together With Security Changes

### 6.1. Two Common Evidence-Loss Windows

Writing code like this creates a gap:

```text
1. Update authenticator in database.
2. Commit.
3. Send audit to log collection system.
```

If the process crashes after step 2, the account replaced its authenticator while the audit store may lack the event. Reversing the order is also problematic: emitting "succeeded" before commit can leave success evidence for a rolled-back transaction.

A sound design for local changes persists **business state, durable audit event, and outbox record in the same transaction**. An outbox is a table holding work to forward after commit.

```mermaid
sequenceDiagram
    participant S as Recovery Service
    participant DB as Database
    participant W as Outbox Worker
    participant A as Central Audit Store
    participant X as Session Service
    S->>DB: BEGIN and lock related records
    S->>DB: Verify grant, binding proof, and policy
    S->>DB: Replace authenticator, increment security version
    S->>DB: Write audit and outbox
    S->>DB: COMMIT
    W->>DB: Read unforwarded work
    W->>A: Forward event by event_id
    W->>X: Request revocation by operation_id
    X-->>W: Authoritative outcome
    W->>DB: Persist confirmation and outcome event
```

Consumers must handle duplicate deliveries safely. Delivery may finish while the acknowledgment is lost; the worker will resend. Therefore, use stable event IDs, unique storage constraints, and idempotency controls for security-impacting commands. Never assume a homemade queue guarantees "exactly-once execution" across the entire flow.

### 6.2. Java Pseudocode for Transaction Boundaries

The snippet below illustrates recording order, not a complete implementation. Validation functions represent server-side logic; data constraints and authorization checks must be implemented separately.

```java
FinalizeResult finalizeRecovery(
        AuthorizedRecoveryContext context,
        FinalizeCommand command) {

    return transaction.required(() -> {
        // Other security-changing flows must also follow this lock order.
        Account account = accounts.lock(
                context.tenantId(), context.accountId());

        RecoveryCase recoveryCase = cases.lock(
                context.tenantId(), command.caseId());

        access.requireCaseAccess(context, recoveryCase, account);
        idempotency.requireSameOperationOrReject(
                context, recoveryCase, command.operationId());

        if (recoveryCase.hasCommittedOperation(command.operationId())) {
            return recoveryCase.previousSafeResult();
        }

        policy.requireFinalizationAllowed(
                recoveryCase, account, clock.instant());

        RecoveryGrant grant = grants.lockForCase(
                recoveryCase.id(), context.grantReference());

        grant.requireBoundTo(
                account.id(), recoveryCase.id(), "REPLACE_AUTHENTICATOR");
        grant.requireUnusedAndUnexpired(clock.instant());

        // This is a trusted server-created verification result record.
        // Never accept a "verified" boolean from the client.
        VerifiedBinding binding = bindings.lock(
                recoveryCase.id(), command.bindingReference());

        binding.requireFreshUnusedAndBoundTo(
                account.id(), recoveryCase.id(), clock.instant());

        grant.consume();
        binding.consume();

        authenticators.activateVerifiedBinding(account, binding);
        authenticators.revokeSelectedOldBindings(
                account, recoveryCase.revocationPlan());

        long newVersion = account.incrementSecurityVersion();
        recoveryCase.markControlsPending(command.operationId());

        AuditEvent committed = auditFactory.replacementCommitted(
                recoveryCase, account, binding.reference(), newVersion);

        auditRepository.append(committed);
        outbox.enqueueAuditDelivery(committed.id());
        outbox.enqueueSessionRevocation(
                command.operationId(), account.id(), newVersion);
        outbox.enqueueRecoveryNotification(
                recoveryCase.id(), recoveryCase.notificationPlanReference());

        return FinalizeResult.controlsPending(recoveryCase.id());
    });
}
```

Important preconditions of the example:

1. `AuthorizedRecoveryContext` is created after server-side authorization checks; it is not a caller-supplied DTO.
2. Binding proof is created only after appropriate authenticator enrollment checks. For WebAuthn, that includes checking challenge, origin, RP ID, and policy-mandated user verification requirements.
3. Initial approval does not replace checks right before commit. The account may have been locked, changed contact channels, or another recovery case may have altered security state.
4. Retrying the same operation returns the existing safe result; reusing the grant for a different operation must be rejected.
5. Never make network calls to external providers inside a transaction holding long locks. External check outcomes must be verified, saved, and bound before use.
6. Rejected attempts and rolled-back transactions need their own recording paths. An audit row inside a rolled-back transaction ceases to exist.

The grant reference in audits is the grant record's ID, not the bearer token. Even if someone reads this ID, they still cannot execute recovery.

### 6.3. Policy When Audit Components Fail

| Incident | Illustrative Design Behavior |
| --- | --- |
| Search store or SIEM temporarily down | Keep events in durable store and outbox; retry, measure lag, alert on backlog |
| Unable to durably save audit within authenticator replacement transaction | Roll back the change step; return controlled error and emit operational signal via an independent channel if available |
| Worker sends duplicate event | Receiving store deduplicates by `event_id`; do not double-count recovery |
| Session Service rejects or has not confirmed | Hold `CONTROLS_PENDING`; bounded retries and escalate on timeout |
| Notification provider fails | Record error status, retry, or use another appropriate channel per policy |
| Outbox nearing capacity | Apply intake throttling and defined operational procedures; never silently drop security events |

This is a chosen policy for account-control-changing operations. It does not require halting the entire application when an observability system fails. Separate central search store outages from failures to persist local evidence, while rate-limiting traffic so attackers cannot easily fill up the store.

## 7. Auditing Session and Authenticator Validity Post-Recovery

### 7.1. Objects Requiring Individual Verification

Replacing an authenticator does not automatically revoke every previously issued privilege. A revocation checklist may include:

| Object | Evidence to Check |
| --- | --- |
| Old TOTP secret | Record disabled; codes generated with old secret rejected |
| Old WebAuthn credential | Credentials within revocation scope are no longer accepted |
| Used recovery grant | Consumed and unable to execute a second operation |
| Used recovery code | Atomically disabled; remaining code set handled per policy |
| Browser sessions | Old sessions terminated or blocked by security version |
| Refresh tokens | Tokens or token families within revocation scope cannot exchange for new tokens |
| Self-contained access tokens | Resource servers enforce declared blocking mechanism and validity window |
| Remembered devices | Step-skipping trust on old devices is re-evaluated |
| API keys, application passwords, OAuth grants | Evaluated separately if signs of compromise exist; do not infer revocation from MFA reset |

Audits must verify system coverage and scope. "Log out everywhere" in the UI may cover only one application's sessions while another application still uses tokens from the same identity provider.

### 7.2. Security Version Works Only When Enforced

One design increments `account_security_version` from 18 to 19 at commit time. Old sessions or tokens carrying version 18 are rejected **if access-decision points compare against the current version**.

Merely adding a version claim to a JWT does not cause revocation. A resource server checking only signature and expiration can still accept old tokens. If the version is cached, define maximum cache TTL, invalidation mechanism, behavior when version is unreadable, and measured enforcement latency.

Similarly, revoking a refresh token blocks minting new tokens but does not prove previously issued access tokens became invalid immediately. Audit records should capture:

- Timestamp revocation was requested.
- Objects or token groups within revocation scope.
- Target systems and enforcement mechanisms.
- Confirmation timestamp and confirmation source.
- Window during which old tokens may still be accepted, if the architecture has such a limit.
- Direct verification test results on critical resource servers.

OWASP recommends re-authentication after risk events, including account recovery, and rotating session identifiers when privilege levels change. [OWASP — Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#reauthentication-after-risk-events).

In this lesson's design, recovery grants permit only re-enrolling the authenticator and completing required verification steps. When transitioning to a full session, the system re-evaluates access conditions and issues an appropriate session; never reuse a restricted-privilege token and merely relabel it on the client.

### 7.3. Notifications Are a State Progression

The following states have distinct meanings:

```text
QUEUED -> PROVIDER_ACCEPTED -> DELIVERY_REPORTED
                              or DELIVERY_FAILED
```

A provider accepting an email does not prove the user read the email. Delivery receipts also have channel-dependent limitations. Therefore, a report must describe the exact level of confirmation obtained.

Auditing the notification plan must compare channels present before recovery against channels chosen when sending. If the claimant just changed the phone number and notifications only went to the new number, alerts may never reach the rightful account owner.

Channel version references prove which data the decision used. Storing a snapshot does not exempt checking whether a channel was disabled due to compromise; channel selection decisions still require evaluation under current policy.

## 8. Protecting the Audit System Itself

### 8.1. Write, Read, and Operational Permissions

In the proposed model:

- Business services write permitted event types via dedicated service identities.
- Helpdesk views only the portion of cases needed for handling and cannot edit history.
- Exception approvers lack permission to delete exception evidence.
- Investigators receive read access scoped by boundary and duration needed.
- Data exports, viewing sensitive evidence, and changing retention configs are each separately audited.

Keeping the evidence vault separate from the helpdesk UI reduces exposure of personal documents if a support account is compromised. Even so, evidence references must enforce authorization on every access; knowing a URL or ID is never read permission.

### 8.2. Tamper Resistance and Gap Detection

Application-layer append-only prevents edits via normal APIs, yet does not stop a database administrator from editing directly. Immutable storage policies, administrative role separation, and external integrity verification can be added outside the source system.

Hash chains can detect tampering when verifiers hold an independent trust anchor. If an attacker can alter both data and verification anchors, they can recompute the chain. Even a valid chain does not prove the producer emitted every event.

Therefore, reconcile across at least three sources:

1. Authenticator state changes at the authoritative business data store.
2. Corresponding audit events.
3. Execution outcomes at the session service or relevant target systems.

Monitoring sequence gaps and heartbeats helps detect stalled pipelines, yet cannot replace reconciliation against business data.

### 8.3. Time and Investigative Evidence

Use consistent UTC formatting for server events. Record ingestion timestamps at collectors to detect late-arriving events. Client-supplied timestamps must be marked as assertions and never used as the sole source for ordering.

When exporting investigative bundles, record applied filters, time range, export timestamp, exporter identity, data sources, and integrity manifest. Bundles should flag missing data regions or suspected clock skew.

Retention needs durations defined by investigative needs and applicable organizational obligations. No single day count fits every system. Account for backups, exports, staging tables, and links to evidence vaults when executing retention expiration.

## 9. Conducting a Reproducible Audit

### 9.1. Lock Scope and Base Population

Define the audit period, tenants, account types, authenticator types, policy versions, and entry paths. Explicitly list participating systems whose data was not provided.

Base populations should come from authoritative business state: recovery cases, authenticator changes, and revocation commands. Sampling solely from a SIEM guarantees that recoveries with dropped logs never appear in the sample.

Use risk-based sampling, including:

- Normally completed self-service cases.
- Helpdesk-handled cases, cases with overrides, or privileged accounts.
- Cases with multiple failures, multiple retries, or abandonment.
- Recovery cases occurring close to contact-channel changes.
- Cases occurring during revocation or notification service outages.
- Cases disputed by the account owner after completion.

Findings from a sample do not automatically generalize to all tenants and deployment versions. Conclusion scope must accompany the sampling methodology.

### 9.2. Reconstruct Timelines for Each Case

For each case:

1. Locate the initial request and the claimant's authentication state at that moment.
2. Link evidence evaluations, risk outcomes, and policy decisions.
3. Reconcile proposer, approver, and execution service if manual intervention occurred.
4. Check the grant: bound to right account, tenant, purpose, expiration, and usage.
5. Locate binding proof, committed authenticator change, and old-object invalidation events.
6. Reconcile revocation commands against confirmations from target systems.
7. Reconcile the notification plan against actual channels and delivery states.
8. Record gaps, late events, and relevant post-recovery actions.

Use per-case sequence numbers and causal links to assist ordering. Never sort by ingestion time and conclude approval happened after commit merely because one event arrived late.

### 9.3. Re-Test Critical Controls

Reading logs can show a check branch ran. Evaluating effectiveness requires configuration checks, access control checks, and controlled testing in an appropriate environment.

| Test Scenario | Expected Security Outcome | Expected Trail |
| --- | --- | --- |
| Two concurrent requests use the same grant | At most one valid change | One commit; the other rejected or returning idempotent result of the same operation |
| Use account A's grant to replace B | No change on B | Rejected due to binding mismatch; no disclosure of other account details |
| Use recovery grant to call personal data API | No out-of-scope access granted | Appropriate rejection event and case link if identifiable |
| Use old secret or credential after revocation | Rejected within committed scope | State evidence and failed authentication outcome |
| Use old sessions or refresh tokens | Blocked per plan and deadline | Outcome at target system, not just recovery service logs |
| Cut collector after commit | Events remain available for forwarding | Outbox persists, backlog grows, and forwards upon recovery |
| Force authenticator replacement transaction rollback | No successful change | No fake commit event; failure logged via appropriate path |
| Enter strings with CR/LF into notes | No forged events created | Single structured record, bounded and safely encoded data |
| Staff self-approves own exception | Blocked when policy requires separation of duties | Rejection decision and staff identity |
| Replay provider callback | No duplicated impact | Callback verified, matched to request, and deduplicated |

Use authorized test data and test accounts; never put real secrets into audit test evidence. Results must be saved thoroughly enough for someone else to understand test conditions and reproduce them under the same configuration.

## 10. Queries and Alerts to Detect Gaps

### 10.1. Finding Committed Changes Missing Revocation Confirmation

Hypothetical SQL example:

- `recovery_operations` is the authoritative business table recording each authenticator replacement operation.
- `audit_events` is a flattened representation of the event contract; nested JSON fields are mapped to columns.
- `operation_id` identifies a specific operation; one case may have multiple operations.
- `revocation_deadline` is calculated per the policy applicable to that case.
- `:as_of` is the cutoff timestamp of the check, passed by the query tool as a parameter.

```sql
SELECT
    o.tenant_ref,
    o.recovery_case_id,
    o.operation_id,
    o.replacement_committed_at,
    o.revocation_deadline,
    o.expected_security_version
FROM recovery_operations o
WHERE o.replacement_committed_at IS NOT NULL
  AND o.revocation_deadline < :as_of
  AND NOT EXISTS (
      SELECT 1
      FROM audit_events e
      WHERE e.tenant_ref = o.tenant_ref
        AND e.operation_id = o.operation_id
        AND e.event_type = 'session.revocation_confirmed'
        AND e.outcome = 'SUCCEEDED'
        AND e.account_security_version = o.expected_security_version
  );
```

The output is an **investigation list**, not a conclusion that all old sessions remain active. Revocation may have taken effect while the confirmation event has not arrived, or the producer wrote a mismatched contract.

Before concluding, check pipeline watermarks, backlogs, clock time, and direct state on target systems. If multiple target systems exist, reconcile every mandatory system in the revocation plan; confirmation from one system does not represent all.

Similarly, searching for changes in business tables missing `authenticator.replacement_committed` detects lost evidence, even without `recovery.completed` in the central store.

### 10.2. Abuse Signals Should Combine Multiple Conditions

| Signal | Potential Investigation Need | Interpretation Limits |
| --- | --- | --- |
| One source initiates recovery for many accounts | Automated enumeration or bulk attack | Shared IP may be a corporate network or carrier NAT |
| One account repeatedly switches verification methods after failure | Probing for weaker verification paths | Genuine users can also lose multiple devices |
| Contact channel changed followed quickly by recovery | Recovery channel takeover | Could be a legitimate device migration |
| One staff member has abnormally rising override rate | Privilege abuse or under-controlled process | Must compare case types and shift schedules |
| Post-recovery addition of API keys or permission changes | Establishing persistent access | Must examine account roles and normal behavior |
| Many cases stuck in `CONTROLS_PENDING` | Target system failure or pipeline outage | Cannot yet infer an attacker |
| Account owner disputes yet new logins still appear | Out-of-scope sessions or credentials remain | Must verify identity and validity of the objection |

Thresholds depend on product, account tiers, and baseline traffic. A threshold like "three times in ten minutes" is only a trial parameter without evaluation data. Measure precision, detection latency, and operational triage load before using alerts to auto-restrict access.

Never use unverified recovery requests as the sole basis to revoke all sessions or lock the victim's account. Otherwise, attackers can actively deny access to users. Alerts must pair with verification workflows and actions proportional to confidence.

### 10.3. Metrics Reflecting Control Quality

| Metric | Calculation or Interpretation |
| --- | --- |
| Commit event coverage | Authenticator replacement operations with matching events / total committed operations at authoritative source |
| Evidence completeness | Share of cases having all mandatory evidence types for the exact recovery method |
| Revocation latency | Interval from change commit to confirmed enforcement of revocation control |
| Overdue cases | Count of cases failing completion criteria past policy deadline |
| Override rate | Overridden cases / manually handled cases, segmented by risk tier |
| Notification obligation fulfillment | Share reaching exact declared minimum notification state, not loosely labeled "received" |
| Dispute rate | Disputed cases / recovery cases in the same cohort, with observation lag window |

Denominators must come from authoritative sources and be clearly defined. Counting only events that reached the SIEM can make coverage look 100% while an entire class of events was completely lost.

## 11. Scenario: Audit Finds an Old Session After Passkey Replacement

A user reports losing a phone containing a passkey. Under the product's illustrative policy, the case is approved after using a stored recovery code and authenticating with the password bound to the account. This acceptance criterion is the context of the example; do not generalize that every evidence combination suffices for every assurance level.

Timeline reconstructed across systems:

| UTC Timestamp | Event or Evidence |
| --- | --- |
| 02:10:00 | Intake case `rc_demo_042` |
| 02:12:10 | Completed evidence evaluation, saved policy version |
| 02:13:00 | Issued grant solely permitting authenticator replacement for the case |
| 02:15:04 | New credential verified; change committed; security version incremented from 18 to 19 |
| 02:15:05 | Sent revocation command for pre-recovery sessions |
| 02:15:06 | Session Service confirmed refresh token revocation |
| 02:15:08 | Provider accepted notification to stored channel |
| 02:16:00 | A version-18 access token still successfully called the profile API |
| 02:25:00 | Old access token expired and began getting rejected |

Initially, the dashboard showed "revocation succeeded" because it read only Session Service events. Cross-checking with the resource server revealed that service enforced only refresh token revocation; the profile API checked only access token signature and expiration.

Conclusions must be written with explicit bounds:

- The old credential was revoked at the identity service per observed evidence.
- Refresh tokens within command scope were invalidated.
- Pre-recovery access tokens continued being accepted by the profile API until expiration.
- If policy committed to blocking all old access before 02:16:00, actual results failed that commitment.
- There is not yet evidence proving who used the old access token was an attacker.

Remediation may add security version checks, use introspection mechanisms, or adopt appropriate revocation architectures. If the architecture still relies on short-lived access tokens, policy and UI must reflect the active window; never record "all revoked immediately."

Finding closure criteria include re-testing old tokens across in-scope resource servers, measuring enforcement latency, confirming event contracts, and ensuring cases do not transition to `COMPLETED` before policy conditions are satisfied.

## 12. Writing Audit Findings and Tracking Remediation

A useful finding connects expected conditions to observed evidence:

| Component | Example Phrasing |
| --- | --- |
| Criteria | After recovery with suspected compromise, all in-scope sessions must be blocked within the policy deadline |
| Observation | Resource server A continued accepting old access tokens past the deadline |
| Evidence | Case ID, operation, commit event, test results, configuration, and deployed version |
| Scope | Identified tenant, applications, token types, and affected time interval |
| Root cause | API checks only token signature and expiration; does not consume revocation info |
| Risk | Holders of old tokens can keep accessing data during the remaining validity window |
| Action | Add revocation enforcement and update completion criteria |
| Owner | Team owning resource server changes and identity service coordination |
| Closure criteria | Re-test confirms old tokens are rejected within approved bounds |

Priority depends on account privileges, accessible data, exploitability, and exposure duration. A missing audit event and proof of unauthorized authentication have different impacts; reports must state precisely what was proven.

When active takeover is suspected, preserve evidence and escalate incident response in parallel with fixing access controls. Never wait until the end of an audit period to shut down a confirmed unauthorized access path.

## 13. Design Review Checklist

- [ ] Every authenticator change links to a case, operation, decision, and policy version.
- [ ] Claimant assertions are distinguished from verified evidence.
- [ ] Grants and binding proofs bind to the exact account, tenant, purpose, expiration, and usage.
- [ ] Admin, helpdesk, and override paths have audit trails and corresponding authorization checks.
- [ ] Committed changes have durable events independent of immediate SIEM search availability.
- [ ] Revocation request states and enforcement confirmation states are distinguished.
- [ ] Access tokens, refresh tokens, sessions, and remembered devices are assessed under separate scopes.
- [ ] Notifications record exact channel, channel version, and delivery confirmation level.
- [ ] Audits exclude secrets, one-time codes, tokens, and full verification documents.
- [ ] Audit read, export, and configuration-change permissions are controlled and separately audited.
- [ ] Reconciliation from business data exists to detect missing events.
- [ ] Every finding has evidence, scope, owner, and verifiable closure conditions.

## 14. References

The following sources support foundational principles; read exact clause scopes before making compliance claims:

- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): authenticator lifecycle records and recovery-related notifications.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): protecting MFA factor resets and changes.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data to protect in logs and verifying logging mechanisms.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle and re-authentication after risk events.
