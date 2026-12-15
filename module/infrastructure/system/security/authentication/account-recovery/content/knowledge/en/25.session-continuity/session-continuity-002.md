# In progress recovery session — Maintaining an ongoing recovery session

## 1. Preserving progress while checking current authority

A user has verified one recovery channel, submitted additional evidence, and is waiting for review. They reload the page, lose network connectivity, or return a few hours later. If the system restarts everything from scratch, the experience becomes difficult and users may create duplicate requests. If the system trusts every completed step forever, a stolen session or expired evidence can lead to account takeover.

An **in progress recovery session** is a protected context that lets the user resume an incomplete recovery workflow. It binds the current browser to the server-side case, permitting actions appropriate at the time of processing. This session does not automatically become a signed-in application session with account usage privileges.

Within the **Session Continuity** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` service, this lesson focuses on the interval between starting and completing recovery. The user may be recovering a password, MFA, passkey, or authentication device; the progress-continuity mechanism must protect evidence, one-time tokens, and execution authority.

After this lesson, learners should be able to:

- Separate the recovery case, browser session, evidence, and action execution authority.
- Resume safely after page reloads, timeouts, lost responses, or pending reviews.
- Manage lifetimes and freshness for each data type, even while the session remains active.
- Handle multiple tabs, duplicate requests, browser changes, and security configuration changes.
- Terminate recovery authority consistently while still allowing necessary results to be read back.

The states, APIs, data structures, and lifetimes in this lesson are an **application reference design**. They must be tailored to the threat model, evidence types, and assurance requirements of the system.

## 2. Four objects with distinct lifecycles

| Object | Question it answers | What it does not prove on its own |
|---|---|---|
| Recovery case | Which workflow is in progress for the target account? | That the holder of the case ID is authorized to continue |
| Recovery session | Which server-accepted continuation context did this request come from? | That the subject is already eligible to change credentials |
| Verified evidence | Which evidence was checked, for what purpose, and until when? | That the evidence is still fresh or valid for all actions |
| Action grant | Which specific sensitive action is permitted once? | Application access or unlimited recovery privileges |

Additional objects such as challenges, browser-transfer requests, review decisions, and completion receipts may be included. Do not collapse them into a single token meaning “everything verified”.

For example, case `rc_204` exists for one day while awaiting processing. The browser session has only a short lifetime. Email evidence has its own expiry, while a passkey replacement grant is issued only when execution conditions are met. The fact that the case still exists does not keep the other three objects valid automatically.

### 2.1. A case ID is only an identifier

A path such as `/recovery/cases/rc_204` locates a case, but it is not an authorization secret. The backend must authenticate the session and verify its binding to the case before returning status or accepting evidence.

Do not allow access based on a combination of email plus case ID. Do not take `accountId`, `tenantId`, trust level, or state from frontend data to determine which subject is modified.

### 2.2. A recovery session is not an application session

In this design, a recovery session may only be permitted to read minimal status, submit evidence, or execute an authorized recovery operation. It must not be used to read personal profiles, export data, create API keys, or call endpoints requiring normal sign-in.

NIST requires that a session not have a higher assurance level than the authentication event that created it. Holding a cookie does not supply a missing authentication factor. See [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/).

## 3. Case state and browser authority

### 3.1. A case has business progress

```mermaid
stateDiagram-v2
    [*] --> WAITING_EVIDENCE
    WAITING_EVIDENCE --> VERIFYING: Submit evidence
    VERIFYING --> WAITING_EVIDENCE: More needed
    VERIFYING --> WAITING_REVIEW: Review needed
    VERIFYING --> READY_TO_COMPLETE: Current conditions met
    WAITING_REVIEW --> READY_TO_COMPLETE: Decision approved and conditions still valid
    WAITING_REVIEW --> WAITING_EVIDENCE: Further verification needed
    READY_TO_COMPLETE --> WAITING_EVIDENCE: Evidence expired or context changed
    READY_TO_COMPLETE --> COMPLETED: Final check and commit
    WAITING_EVIDENCE --> CANCELLED: Valid cancellation
    WAITING_REVIEW --> CANCELLED: Valid cancellation
    READY_TO_COMPLETE --> CANCELLED: Valid cancellation
    WAITING_EVIDENCE --> EXPIRED: Case lifetime elapsed
    WAITING_REVIEW --> EXPIRED: Case lifetime elapsed
    READY_TO_COMPLETE --> EXPIRED: Case lifetime elapsed
    COMPLETED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

The diagram shows the primary state transitions. A verifying request must also check for cancellation or expiration before persisting results; it must not commit merely because the case was valid when the request began.

`READY_TO_COMPLETE` is a conclusion based on conditions at a point in time. The backend must re-evaluate before any sensitive action. If evidence expired while a background job has not yet updated the stored state, authorization checks must still deny completion.

### 3.2. Sessions have separate permission scopes

| Reference permission scope | When may it be granted? | Permits only |
|---|---|---|
| `CASE_VIEW` | Authority to view the case has been established | Minimal status and next-step guidance |
| `EVIDENCE_SUBMIT` | Eligible to submit the corresponding evidence type | Submitting and verifying evidence for that case |
| `ACTION_EXECUTE` | Current policy passes and a specific grant exists | The exact approved action, account, and data |
| `RECEIPT_ONLY` | Case just ended, short-lived receipt reading remains | Result without secrets; cannot re-execute recovery |

A case being ready to complete does not give every session viewing the case `ACTION_EXECUTE` authority. That authority must be granted to the specific session, with freshness checks and required bindings.

When displaying status, `effectiveState` and `allowedActions` computed from current data can be returned. This list assists the UI; the backend still re-checks at the execution endpoint. Do not trust a request merely because the frontend previously received `allowedActions: ["COMPLETE"]`.

## 4. Managing multiple clocks simultaneously

### 4.1. Lifetimes do not substitute for one another

| Clock | Meaning | Illustrative example |
|---|---|---|
| Case lifetime | Duration the case remains open for processing | 24 hours |
| Session idle timeout | Limit without qualifying user activity | 15 minutes |
| Session absolute timeout | Ceiling on session lifetime before continuation authority must be re-established | 60 minutes |
| Evidence freshness | Duration evidence is accepted for a specific purpose | 10 minutes for a verification step |
| Action grant lifetime | Window permitting a sensitive action | 2 minutes |
| Challenge lifetime | Window to receive a response for a single attempt | Per that step's protocol and policy |

The numbers illustrate the relationship between clocks, not mandatory standard timeouts. Evidence freshness must account for the method, risk, and target action.

OWASP describes idle timeout, absolute timeout, and server-side expiration enforcement in [Session Management Cheat Sheet — Session Expiration](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#session-expiration).

### 4.2. Execution authority must not outlive the conditions that granted it

In the reference design, a grant's expiration timestamp must not exceed the earliest governing condition:

```text
actionGrant.expiresAt <= min(
    case.expiresAt,
    recoverySession.absoluteExpiresAt,
    requiredEvidence.validUntil,
    now + actionGrantPolicyLifetime
)
```

If multiple pieces of evidence are required, take the bounding lifetime of the policy-accepted combination. An incomplete combination of evidence must not be used to compute a valid grant.

Idle timeout and revoked authority must still be checked separately per request. A lifetime formula does not guarantee the session has not been cancelled, the account has not been locked, or policy has not changed.

### 4.3. Polling is not reauthentication

A review-waiting page may poll status periodically. In this model, automatic polling does not refresh evidence trust and does not extend the session's absolute lifetime. Only clearly defined user activities should count toward idle timeout, avoiding open tabs keeping sensitive authority indefinitely.

Rotating the session ID also does not automatically reset the absolute lifetime of the same authorization context. Obtaining a new lifetime after hitting the ceiling requires a policy-permitted session re-establishment flow with appropriate evidence.

## 5. Persisting progress server-side

### 5.1. Reference data model

| Entity | Key fields |
|---|---|
| RecoveryCase | `caseId`, target account and tenant, recovery type, status, lifetimes, `caseVersion`, policy, and expected security version |
| RecoverySession | Hash of session secret, `caseId`, initiator binding, permission scope, creation time, idle/absolute expiry, session generation, revocation status |
| EvidenceRecord | Evidence type, purpose, outcome, verification time, lifetime, session/device binding if any, verifier source and version |
| ActionGrant | Secret hash, case, issued session, action, digest of approved data, lifetime, used/revoked status |
| OperationRecord | Authorized principal, case, operation type, idempotency key, request fingerprint, and minimal result |
| ReviewDecision | Reviewer principal, decision scope, conditions, time, evidence and versions relied upon |
| CompletionReceipt | Result, timestamp, and reference containing no secrets |

Do not put trusted progress into hidden fields, query strings, or local storage. The frontend can keep track of which UI step is open, but the server decides which steps are actually permitted.

`EvidenceRecord` must distinguish “was verified in the past” from “is still eligible for this action”. History is retained for investigation; current authority is computed from policy and time.

### 5.2. Versions have distinct responsibilities

`caseVersion` detects when case progress has been modified by another request or tab. The account's `securityVersion` detects when authentication configuration, recovery channels, or related incident decisions have changed. `sessionGeneration` distinguishes generations of session secrets and currently accepted authority.

Do not increment `caseVersion` merely because a status-read request updates `lastSeenAt`, if doing so causes tabs to constantly collide. Separate operational activity updates from business-decision versioning. Conversely, adding evidence, changing the target method, cancelling the case, or issuing a grant requires consistent version updates.

Other endpoints capable of altering account security must also update the version under the same convention. If only recovery updates it, version checks will miss conflicts from administrative or other self-service paths.

### 5.3. Do not store secrets just for convenient resumption

Do not store passwords, OTPs, raw recovery codes, or private keys in progress data. Secrets that must be stored for a specific protocol must follow their corresponding protection model—for example, encrypted TOTP seeds in the verifier system; they do not become arbitrary data of a recovery session.

Audit and idempotency data must also be minimized. A request fingerprint may use canonicalization and server-side keyed protection where appropriate; do not store raw payloads containing codes merely for retry comparison.

## 6. Protecting cookies and workflow entry points

### 6.1. Cookies carry only a reference secret

Example headers, with placeholder values:

```http
Set-Cookie: __Host-recovery=<opaque-random-secret>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Referrer-Policy: no-referrer
```

The server generates a sufficiently strong random secret, stores a protected reference, and validates session state on every request. For cookies using the `__Host-` prefix, the example configuration uses `Secure`, `Path=/`, and omits `Domain`.

`Path=/` does not grant permission to call every API. The backend still separates recovery sessions from application sessions. `HttpOnly` restricts reading the cookie via JavaScript, but does not prevent same-origin malicious code from performing actions through a compromised browser.

When privileges elevate after a verification step, rotate the session ID and invalidate the old generation as designed. OWASP describes this principle at [Renew the Session ID After Any Privilege Level Change](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#renew-the-session-id-after-any-privilege-level-change).

Do not allow the browser to specify a session ID that the server will trust. If a cookie-rotation response is lost, continuation must go through remaining valid authority or a session re-establishment flow; never let an old cookie reclaim new privileges.

### 6.2. Protecting state-changing operations

Submitting evidence, changing a candidate, transferring browsers, issuing grants, and cancelling a case all require CSRF protection alongside business authorization checks. `SameSite` is a defense-in-depth layer, not a complete replacement. Use framework protections where appropriate and verify origin according to deployment design. See [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

Status-reading GETs must not consume codes, issue sensitive grants, or complete recovery. If an email contains a link with a secret, the landing page should only lead to an appropriate confirmation step; never allow a mail scanner's page load to automatically complete an action.

A link containing a token can still act as a bearer secret. Minimize leakage via logs, referrers, analytics, third-party resources, and browser history; after exchanging a valid token, redirect to a clean URL as designed. Do not describe POST alone as an automatic defense against phishing or every kind of token theft.

## 7. Resuming after page reload or network loss

### 7.1. Page reloads rely on server state

Upon reloading the page, the browser sends its still-valid cookie and reads the permitted case status. The server returns minimal information, for example:

```json
{
  "caseId": "rc_204",
  "caseVersion": 7,
  "effectiveState": "WAITING_REVIEW",
  "allowedActions": ["VIEW_STATUS", "CANCEL"],
  "nextStep": "WAIT_FOR_REVIEW",
  "sessionExpiresAt": "<server-controlled-time>",
  "requiresFreshEvidenceBeforeCompletion": true
}
```

Do not return used codes, raw tokens, seeds, full identity documents, or risk-scoring reasons. Displayed deadlines help users understand status; enforced deadlines remain on the server.

The frontend reconstructs the UI from that response. Do not treat `step=complete` in the URL as proof that the case has passed earlier steps.

### 7.2. A timeout does not reveal whether an operation committed

Three situations must be distinguished:

| What happened | What the client observes | How to resume |
|---|---|---|
| Request never reached the server | Timeout or network error | May retry per operation contract |
| Server checked but did not commit | Timeout | Read status or perform controlled retry |
| Server committed but response was lost | Timeout indistinguishable from the two cases above | Read stored result; do not cause a second side effect |

For example, a recovery code was successfully consumed, but the response was lost. The UI should not immediately prompt the user to enter another code. First check progress via a permitted session, or resend the same operation under the defined idempotency mechanism.

If the cookie is also no longer valid, do not downgrade checks for convenient case reading. The user must go through the appropriate continuation re-establishment branch.

### 7.3. Distinguishing UI restoration from authority restoration

The UI may remember that the user was on the “awaiting review” screen, but that is solely for navigation. The backend decides whether the current session may read the case, submit more evidence, or apply changes.

A helpful message is: “Your case is still open. Your continuation session has expired; please verify again to view or continue.” The message should not claim the case was deleted when only the browser session expired.

## 8. Evidence and review in long-running workflows

### 8.1. Retain history, re-evaluate usability

Verified evidence must have a defined purpose and limits. For example, evidence permitting progress viewing does not implicitly permit changing a phone number; evidence bound to session A does not automatically become valid evidence for session B.

Each sensitive action must define the required evidence set, freshness, confidence level, binding conditions, and revocability. When one piece of evidence expires, re-verification of only that piece may be requested rather than wiping case history. However, if changes invalidate the entire combination, the full combination must be re-evaluated.

Do not set `identityVerified=true` and reuse that flag for every request across the case's lifetime. Decision criteria must be contextual and time-bound.

### 8.2. Review decisions are also scoped

An operator may approve continuation based on evidence and configuration at the time of review. The decision must record who approved it, the purpose, conditions, and the evidence and versions relied upon.

If the account changes recovery channels, detects an incident, or gets locked while waiting, an “approved” callback must not overwrite the new state. The callback must be authenticated as coming from an authorized component and reconciled against the current case.

Business approval does not automatically refresh an old email code or turn every polling session into a session authorized to change credentials. The user may be notified of the outcome and then required to perform fresh verification to obtain an execution grant.

### 8.3. Final checks bind to the exact change

Before completion, verify the target account, change type, associated credential or method, and approved data. If the user changes the target method or candidate after receiving a grant, the old grant must be invalidated or re-evaluated.

OWASP recommends enforcing proper ordering, controlling transaction data, and having an authorization check gate immediately before execution. Those principles apply to recovery in this design. See [Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

## 9. Retries, multiple tabs, and late-arriving requests

### 9.1. Idempotency is not access authority

Idempotency allows the same operation to be retried without creating a second side effect. The idempotency key must be bound to the case, the authenticated principal or continuation link, the operation type, and the request payload.

Two requests with the same key but different payloads must be rejected. Knowing the key does not permit viewing the result if the session has been revoked or the caller no longer has access to the case.

Check stored results after verifying current authority, before repeating consumption of a one-time secret. With concurrent requests, unique constraints or locking are still required so only one transaction produces a decision. Do not rely solely on “read nothing yet” followed by concurrent writes.

Store only appropriate results to return, such as non-secret status or receipts. Do not replay provisioning seeds, raw grants, or application session tokens from a shared idempotency cache.

### 9.2. Two tabs progressing together

Suppose tab A and tab B both read `caseVersion=7`. Tab A submits evidence, bumping the version to 8. Tab B sending an operation based on version 7 must be conflict-checked.

`If-Match` with ETag or a version field in the API contract can be used. On mismatch, the client re-reads status and displays the current step. Do not let tab B overwrite the new state with its stale full copy.

If privilege elevation rotates a cookie shared across tabs, the older tab must fetch current status and CSRF token before its next action. Do not let a stale frontend cache dictate which session generation the server accepts.

### 9.3. A completion request in flight while the case is cancelled

A signature or code may be verified outside the transaction to avoid holding locks too long. Before committing, re-read the state of the case, session, grant, and related evidence.

If a valid cancellation commits first, the later completion request must be rejected. If completion commits first, the cancellation operation must not silently revert the new credential or revive an old lock. It should return the already-completed state or transition to an appropriate incident-response flow.

In multi-instance systems, an in-process mutex does not protect the entire request. Use transactions, row locks, compare-and-swap, or equivalent consistency mechanisms where decisions are stored.

## 10. Lost cookies, closed browsers, or device switching

### 10.1. Same browser, session still valid

Read status and continue the currently permitted steps. Even if the cookie remains valid, every sensitive action must still meet current evidence requirements.

Do not promise that a cookie without `Max-Age` will always vanish when the user closes the window; browser session-restore behaviors vary. The server must enforce expiration and revocation state.

### 10.2. No valid session remains

The server must not restore authority solely from `caseId`, email, a familiar IP, or an answer claiming “I already verified earlier”. A resume flow with policy-accepted evidence is required.

A resume token may be sent via an established channel, with defined purpose, lifetime, and one-time use state. In this design, initial privileges may be limited to reading minimal status or reopening a verification step; it does not implicitly inherit authority to replace credentials.

OWASP outlines random, securely stored, single-use, expiring tokens in [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html). When used for resume, the specific authority the token is allowed to restore must still be defined separately.

Do not automatically reuse old evidence if it has expired, was bound to a different session, or had an incompatible purpose. Where policy permits partial inheritance, document explicitly what is inherited and what justifies it.

### 10.3. Intentional transfer from browser A to browser B

A reference handoff flow must establish both permission to transfer and participation of the receiving browser:

1. B creates a receive request with a temporary server-issued secret, without case authority yet.
2. A, if still permitted to transfer per policy, views and confirms the purpose and receive-request details.
3. The server checks the pairing request, lifetime, evidence, and risk; requiring additional verification if needed.
4. The transfer is atomically consumed, issuing a new session to B specifically and ending execution authority of the old session per policy.
5. B re-reads status; grants and challenges bound to the old session are not automatically usable on B.

This is a business model, not a complete specification of a pairing protocol. Displayed codes or QRs can be forwarded to someone else. Attempt limits, displaying the exact account and purpose, and defenses against an attacker tricking a victim into approving an attacker-initiated request are required.

If A is no longer permitted to transfer, fall back to re-establishing authority via appropriate evidence. Do not solve this by removing session binding from grants.

## 11. Pre-completion checks: Java pseudocode

The snippet below illustrates final checks for a case that already has an approved change plan. It does not implement full identity verification or credential enrollment protocols. The helpers are pseudocode and must be implemented with proper transaction boundaries and application access controls.

```java
CompletionReceipt completeRecovery(
        RecoveryCaseId caseId,
        CompleteCommand command,
        RecoveryRequestContext context) {

    attemptLimiter.checkAndRecord(context, caseId, COMPLETE_RECOVERY);

    return transactions.required(() -> {
        // Account is server-resolved from the authorized context/case.
        // Related update paths use the same lock ordering.
        Account account = accounts.lock(context.serverResolvedAccountId());
        RecoveryCase recoveryCase = cases.lock(caseId);
        RecoverySession session = recoverySessions.lockPresentedSession(context);
        ActionGrant grant = grants.lockPresentedGrant(context);
        Instant now = clock.instant();

        requireSameAccountAndTenant(account, recoveryCase, context);
        requireSessionBoundToCase(session, recoveryCase);
        requireActiveMutationSession(session, now);
        requireCaseNotTerminalAndNotExpired(recoveryCase, now);
        requireCaseVersion(recoveryCase, command.expectedCaseVersion());
        requireSecurityVersion(
                account, recoveryCase.expectedSecurityVersion());

        requireState(recoveryCase, READY_TO_COMPLETE);
        requireCurrentPolicyAllowsCompletion(account, recoveryCase, now);
        requireRequiredEvidenceStillValid(recoveryCase, session, now);
        requireGrantUnusedAndUnexpired(grant, now);
        requireGrantBoundToActionAndSession(
                grant, recoveryCase, session, command.approvedIntentReference());
        requireApprovedChangeUnchangedAndConfirmed(recoveryCase);

        // Mutations follow only the reconciled server-side plan.
        recoveryChanges.applyApprovedPlan(account, recoveryCase, now);
        grant.consume(now);
        recoveryGrants.revokeOtherMutationGrants(caseId, now);
        recoverySessions.endOtherMutationAuthority(caseId, session.id(), now);
        account.incrementSecurityVersion();
        applicationSessions.applyApprovedRevocationPlan(account, recoveryCase, now);

        CompletionReceipt receipt = recoveryCase.complete(now);
        receipts.save(receipt);

        // Retain only minimal result reading, without extending session ceiling.
        Instant receiptUntil = min(
                session.absoluteExpiresAt(),
                now.plus(receiptReadPolicyLifetime));
        session.restrictToReceiptOnly(receipt.id(), receiptUntil);

        audit.recordRecoveryCompleted(account, recoveryCase, session, now);
        outbox.appendCompletionNotification(account, recoveryCase, now);
        return receipt;
    });
}
```

`approvedIntentReference` in the command is only a reference for reconciliation; it grants no authority to choose the account, credential, or revocation plan. Evidence records, candidates, and grants must be locked or version-checked in a way that prevents changes between check and write.

If cryptographic verification runs before the transaction, the result must be bound to a specific snapshot; inside the transaction, re-verify that data and lifetime. Do not accept `verified=true` or `approved=true` flags sent by the client.

The example assumes critical decisions can be written consistently. If sessions live in Redis, credentials in SQL, and permissions across multiple resource servers, a single Java annotation does not automatically create a distributed transaction. An authoritative decision store, state propagation mechanism, and defined latency bounds are required.

## 12. API contract for continuation

| Illustrative endpoint | Role and constraints |
|---|---|
| `GET /recovery/cases/{id}/status` | Read permitted status; does not advance sensitive steps |
| `POST /recovery/cases/{id}/evidence` | Submit evidence, check version, and prevent duplicate submission |
| `POST /recovery/cases/{id}/action-grants` | Issue specific grant after checking current conditions |
| `POST /recovery/cases/{id}/complete` | Final check and commit exactly once |
| `POST /recovery/cases/{id}/resume-requests` | Initiate bounded resume; does not yet return old authority |
| `POST /recovery/resume/exchange` | Exchange resume evidence for its intended purpose |
| `POST /recovery/cases/{id}/cancel` | Valid cancellation and revocation of related authority |

Public initiation endpoints and authenticated endpoints have different disclosure levels. If resume starts from an email or username, return a consistent response to avoid enumerating accounts or revealing someone else's case status.

Useful business outcomes for an authorized client:

```text
SESSION_REESTABLISHMENT_REQUIRED
EVIDENCE_REFRESH_REQUIRED
CASE_VERSION_CONFLICT
REVIEW_PENDING
ACTION_GRANT_EXPIRED
CASE_ALREADY_COMPLETED
CASE_CANCELLED
```

HTTP status mapping must be consistent across the API. Return details only when the caller is authorized to know; do not return an error like “you already have 3 passkeys” to an unauthenticated request.

The UI should distinguish cases requiring re-verification from cases requiring only a status refresh. Do not endlessly retry sensitive POSTs upon receiving authorization or conflict errors.

## 13. Ending authority and handling abandoned cases

### 13.1. Completed but response was lost

In the reference model, the completion transaction terminates all recovery mutation authority and may leave the executing session with `RECEIPT_ONLY` authority for a short period. This authority returns only minimal results, returns no credential secrets, and creates no application session.

As a result, a client still holding a valid cookie can determine that the operation succeeded after a timeout. Subsequent write requests are still denied. If the receipt session also expires or is revoked due to suspected exposure, the user must go through an authorized channel to check the result, such as normal sign-in or re-establishing appropriate read authority.

A design that revokes all sessions immediately upon completion can also be appropriate, provided there is a separately authorized path to read the result. Do not claim all tokens are revoked while still allowing old tokens to read data unchecked.

### 13.2. Cancellation and expiration

Cancelling a case must revoke related action grants, challenges, and continuation authority. Incomplete candidates are marked abandoned or cleaned up per data rules. Never automatically restore credentials that were suspended due to an incident.

An expired browser session does not necessarily expire the business case. The case may continue awaiting review; the user must re-establish authority when returning. Conversely, once the case has expired, a cookie remaining in the browser must not allow further mutations.

Cleanup jobs delete or minimize data per retention schedules, but do not govern authority validity while waiting to run. Expiry and revocation checks must run on the request-handling path.

### 13.3. Handling suspected compromise during recovery

If a session is found to be compromised, terminate execution authority for that session and related grants; retain history for investigation. Reopening a case requires new grounds under policy, not just clicking “try again”.

A case-open or resume request lacking sufficient evidence must not automatically revoke all legitimate sessions of the victim. Separate request intake from account protection decisions that carry authority and risk evaluation.

## 14. Timeline example

Suppose Mai loses her MFA device, has entered a valid remaining factor, and is going through the recovery policy. The timestamps below only illustrate how the system makes decisions.

| Time | Event | State and authority to understand |
|---|---|---|
| 09:00 | Open case and create recovery session | Permitted only to perform allowed initial steps |
| 09:02 | One piece of evidence verified, valid until 09:12 | History and purpose saved; not yet application authority |
| 09:05 | Case moves to awaiting review | May read minimal status |
| 09:08 | Mai reloads the page | Cookie still valid; UI rebuilt from server |
| 09:10 | Network drops after a POST | Do not assume failure; read status or retry per contract |
| 09:30 | Mai closes laptop, session no longer eligible | Case still exists; short-lived evidence has expired |
| 11:00 | Review decision arrives | Does not automatically make 09:02 evidence fresh again |
| 11:05 | Mai returns from a different browser | Establish resume authority; not just entering case ID |
| 11:08 | Complete required fresh evidence | Check current policy, issue grant to the exact session |
| 11:09 | Recovery completes but response is lost | Transaction ended write authority; read receipt if still permitted |
| 11:10 | Mai signs in with recovered method | Normal sign-in flow checks current policies and active restrictions |

The key point is that each return restores only the authority that current evidence permits. Valid progress is preserved, while expired authority must be re-established.

### 14.1. Matrix of error-prone scenarios

| Scenario | Required response |
|---|---|
| Cookie present but proof expired | Allow reading status within remaining authority; require fresh proof for actions needing it |
| Lost cookie but remembers case ID | Do not re-grant authority from ID alone; use resume workflow |
| Code consumed, response lost | Look up result with authorization; do not resurrect the code |
| Review callback arrives after cancellation | Do not reopen the case or issue a grant |
| Two tabs change different candidates | Detect version conflict; grants for stale data cannot be used |
| Cookie rotated but response missed client | Re-establish authority via appropriate branch; do not blindly trust old ID |
| Cache server has not received revocation state | Restrict or perform authoritative check on sensitive operations |
| Notification fails to send after commit | Retry notification; keep completion decision intact |

## 15. Audit and criteria for a sound design

### 15.1. Events to track

An event sequence may include:

```text
RECOVERY_SESSION_CREATED
RECOVERY_PROGRESS_READ
RECOVERY_EVIDENCE_ACCEPTED
RECOVERY_SESSION_PRIVILEGE_CHANGED
RECOVERY_SESSION_ROTATED
RECOVERY_RESUME_REQUESTED
RECOVERY_RESUME_AUTHORIZED
RECOVERY_EVIDENCE_REFRESH_REQUIRED
RECOVERY_ACTION_GRANT_ISSUED
RECOVERY_COMPLETED
RECOVERY_SESSION_RESTRICTED_TO_RECEIPT
RECOVERY_SESSION_REVOKED
```

It is not necessary to write a heavy audit event for every single poll. Access logs, metrics, and security decision events can be separated, while ensuring investigations can still determine who received what authority and why.

Record correlation ID, case, internal principal, version, method, outcome, and timestamp. Do not log raw cookies, grants, resume tokens, OTPs, or document payloads. Investigative session references must be safe correlation values, not secrets reusable for access.

Useful metrics include the rate of re-verification required upon return, cross-tab conflicts, retries handled without side effects, denied resumes, and cases abandoned during review. Propagation delay for revocation decisions should also be monitored if the system is distributed.

### 15.2. Self-check questions

| Question | Required reasoning |
|---|---|
| Why can the case still exist while the session lost authority? | Case and session serve different purposes and have separate clocks |
| Why is a valid cookie insufficient for completion? | Policy, evidence, grant, and current configuration must still pass |
| Why must waiting for review not auto-extend proof lifetime? | A review decision does not re-verify stale evidence |
| Why must a case ID not serve as a resume secret? | It only identifies the case; it does not prove the caller is authorized to continue |
| Why does idempotency not replace authorization checks? | Prior results may be returned only to a principal who currently retains appropriate authority |
| Why re-check before commit? | State may have been cancelled, expired, or changed during processing |
| Why can a receipt still be read after completion? | Minimal read authority is separately defined, short-lived, and permits no execution |

An in-progress recovery session must help users continue their work without storing previously used secrets. The server retains progress, evaluates current conditions, and grants only the exact authority needed for the next step; that is the basis for maintaining continuity while controlling account takeover risk.
