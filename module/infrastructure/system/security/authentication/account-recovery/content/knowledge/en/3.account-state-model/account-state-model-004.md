# Pending Verification State in Account Recovery

In the **Account State Model** chapter, the **pending verification** state describes a phase in which the system has received a request but does not yet have enough accepted evidence to allow the next step. For account recovery, this is a critical boundary: **having a recovery request does not mean the requester has been verified or permitted to change sign-in methods**.

This lesson falls within the scope of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`: designing secure recovery when a password, MFA, passkey, or authentication device is lost. The focus is how to represent, maintain, and terminate the pending verification state to reduce account takeover, token replay, and recovery flow abuse.

After this lesson, you will be able to:

- Identify which object is awaiting verification: the recovery case, the challenge, or the communication channel.
- Separate recovery case state from account activity state and sessions.
- Describe state transition conditions when evidence is valid, invalid, expired, or revoked.
- Handle code resends, concurrent requests, and retry counts without unintended privilege expansion.
- Design appropriate responses, logs, and UI when the requester is not yet verified.

## 1. What Does Pending Verification Mean Precisely?

Suppose An forgets their password and enters an email on the recovery page. The service finds a matching account, creates a case, and sends instructions to the registered channel.

At this moment, the server may know which account is the target of the case, yet does not know whether the actor has sufficient evidence to reset the password. That case is **pending verification**.

A pragmatic definition is:

> `PENDING_VERIFICATION` is the state of an active recovery case awaiting completion of policy-defined evidence checks, not yet eligible to transition to the next approved step.

State names are an application modeling choice, not a requirement that every system have an identical enum. What matters is that the semantics and state transition conditions are clear.

### What Does This State Confirm?

- There is a system-managed case for a specific recovery purpose.
- The system knows which checks are missing or awaiting results.
- The case has not ended due to expiration, cancellation, rejection, or invalidation.
- Permission to change credentials is not inferred merely from the case's existence.

### What Does This State Not Confirm?

- The initiator is the legitimate account owner.
- Current email, phone, or device is still secure.
- MFA has been completed.
- The request has been approved to change all authentication methods.
- The account must be locked or all sessions revoked immediately.

An attacker can also initiate a recovery request for someone else. Putting a case into pending verification is a step to organize processing, not a conclusion about identity.

## 2. Distinguishing Account State, Case State, and Challenge State

The phrase "account is pending verification" is misleading if it does not specify what is awaiting verification. In recovery, separate at least the following objects:

| Object | Question answered by state | Example states | Meaning in recovery |
|---|---|---|---|
| Account | Is the account allowed to operate under policy? | `ACTIVE`, `SUSPENDED`, `CLOSED` | An active account can still have a pending recovery case |
| Recovery case | How far has the recovery request progressed? | `PENDING_VERIFICATION`, `APPROVED`, `COMPLETED` | Coordinates the steps and checks to execute |
| Challenge | Is a specific challenge or code still usable? | `ISSUED`, `CONSUMED`, `EXPIRED`, `REVOKED` | Manages the lifetime and lifecycle of a single-use piece of evidence |
| Communication channel | For what purpose has the address or phone number been verified? | Unverified, verified | Avoids treating a newly entered address as a registered trusted channel |
| Credential | Which authenticators are still accepted? | Active, revoked | Opening a case does not automatically change all credentials |
| Session | What can this session do and is it still valid? | Normal session, limited recovery session, revoked | Do not grant business permissions from an unverified case |

Valid state example for the same user:

```json
{
  "account": {
    "id": "acct_42",
    "lifecycle": "ACTIVE"
  },
  "recoveryCase": {
    "id": "rc_81",
    "operation": "password.reset",
    "state": "PENDING_VERIFICATION"
  },
  "challenge": {
    "kind": "email_token",
    "state": "ISSUED"
  }
}
```

This only illustrates internal model data, not a payload to expose publicly. The user can still sign in with an active passkey while a password reset case is awaiting verification.

### Why Not Use a Single Generic `verified` Flag?

A flag like `account.verified = true` fails to indicate whether email was verified at registration, a recovery code was checked, or an MFA change was approved. Those outcomes differ in object, purpose, and timing.

It is better to record outcomes in context: which evidence was accepted, for which case, for which operation, and under what conditions it remains valid. Verifying a new channel also does not automatically allow using that channel to approve replacing the old recovery channel.

## 3. Invariants to Maintain While Pending Verification

**An invariant** is a condition the system must always uphold even if users send requests out of order, call APIs directly, or have multiple concurrent requests running.

### Invariant 1: Insufficient Evidence Means No Permission to Apply Changes

A `PENDING_VERIFICATION` case must not be used directly to reset a password, disable MFA, enroll a replacement passkey, or change the recovery email.

If a recovery session is needed to continue, that session permits only designed verification operations, such as submitting evidence or viewing authorized status. It is not yet a full login session.

### Invariant 2: All Evidence Must Be Bound to the Right Context

Challenges must be bound to the right case, target account, purpose, and tenant in multi-tenant applications. The server obtains these bindings from trusted data and does not let the client swap in another `userId` or `operation`.

A password reset code must not automatically work for changing MFA. Verification results in case A also do not automatically qualify case B.

### Invariant 3: State Existence Is Not Enough; It Must Still Be Valid

A record still labeled `PENDING_VERIFICATION` may already be past its expiration if cleanup jobs have not run yet. Every request must check validity conditions at decision time.

```text
Verification may proceed when:
  case is in an allowed state
  AND case has not exceeded its expiration
  AND challenge is valid and unconsumed
  AND attempt limits have not been exceeded
  AND security bindings remain valid
```

Never rely on a cron job not having updated a state label to accept an expired token.

### Invariant 4: Submitting a Recovery Request Does Not Automatically Lock the Victim

An unverified request should generally not automatically suspend the account, delete credentials, or revoke all sessions. Otherwise, outsiders could repeatedly open cases to cause denial of service to the account owner.

If the system has independent signals showing the account is being compromised, policy may apply restrictions or revoke sessions. That decision must rest on its own basis and be recorded, not be a default side effect of anyone typing an email into a form.

### Invariant 5: State Transitions Must Not Bypass Authorization Checks

Being able to read `caseId` does not mean being permitted to view all case details or send approval commands. A case ID is an identifier, not implicitly an authorization secret.

If a design uses a secret token as permission to continue, its scope, expiration, and usage conditions must be clearly defined. Unpredictable identifiers help reduce enumeration but do not replace access control checks.

## 4. How Do You Enter Pending Verification?

A common flow has these steps:

1. Accept lookup information and the issue type declared by the requester.
2. Apply abuse controls and responses that limit account enumeration.
3. Determine the target account server-side if a matching account exists.
4. Select the verification policy corresponding to the operation, account type, and context.
5. Create an expiring case along with the required challenges or evidence requests.
6. Place the case into `PENDING_VERIFICATION` and deliver instructions via the appropriate channel.

At this stage, lookup input is not evidence. Token delivery channels must come from the account's accepted configuration, not from an arbitrary address just supplied by the requester.

### Responses to Unverified Requesters

An initiation message can take the form:

```text
If the information matches an eligible account,
instructions will be sent to the registered channel.
```

Consider HTTP status codes, processing latency, and side-channel responses rather than matching only the wording. Never return full emails, phone numbers, passkey lists, or internal account states to someone knowing only a lookup identifier.

The UI may display generic instructions or masked info per policy, but the amount of disclosed data must be evaluated. An address with only a few characters masked can still reveal substantial information in some contexts.

## 5. A State Transition Model You Can Use

The following model separates receiving sufficient evidence from approving and applying changes:

```mermaid
stateDiagram-v2
    [*] --> PENDING_VERIFICATION: Case created
    PENDING_VERIFICATION --> PENDING_VERIFICATION: Evidence still missing
    PENDING_VERIFICATION --> EVIDENCE_SATISFIED: Accepted evidence satisfied
    PENDING_VERIFICATION --> EXPIRED: Time limit exceeded
    PENDING_VERIFICATION --> CANCELLED: Valid cancellation
    PENDING_VERIFICATION --> REJECTED: Policy not met
    PENDING_VERIFICATION --> INVALIDATED: Security context no longer suitable
    EVIDENCE_SATISFIED --> APPROVED: Policy permits operation
    EVIDENCE_SATISFIED --> REJECTED: Not approved
    APPROVED --> COMPLETED: Change applied successfully
```

This is an illustrative diagram, not every transition of a product. For example, approved permissions still require expiration and revocation capability; those branches must also be designed in a real system.

`EVIDENCE_SATISFIED` can be combined with an automatic approval step if policy is simple. For workflows with human reviewers, separating the two states expresses that enough data has arrived, yet no decision to permit the change has been made.

| Event while pending | Conditions to check | Typical outcome |
|---|---|---|
| Wrong code entered | Correct case context, attempts remaining | Keep state and record failure, or reject case when retry budget is exhausted |
| One of multiple evidence items completed | Evidence matches purpose, is valid, and accepted | Store result; remain pending if policy still lacks other evidence |
| All required evidence satisfied | Results remain valid and belong to the same case | Transition to evidence-satisfied or approved state per design |
| Resend code | Resend permitted and overall case expiration not exceeded | Manage new challenge without treating as verified |
| Expiration | Server time has exceeded limit | Refuse continuation and transition to or record expired |
| Authorized actor cancels | Verify permission to cancel the exact case | Transition to `CANCELLED`, invalidate related continuation rights |
| Account undergoes significant security change | Check security version and policy conditions | Invalidate or re-evaluate old case |

A valid piece of evidence does not necessarily end pending verification. For instance, an MFA replacement case might require a recovery code plus an independent approval step. Completing the recovery code satisfies only part of the conditions.

## 6. Minimum Data to Manage State Clearly

A reference case model:

```text
RecoveryCase:
  id
  subject_id
  tenant_id
  operation
  state
  created_at
  expires_at
  policy_reference
  security_version_at_creation
  accepted_evidence
  failed_attempts
  resend_count
  row_version
```

A corresponding challenge may contain:

```text
RecoveryChallenge:
  id
  recovery_case_id
  purpose
  secret_verifier
  generation
  state
  issued_at
  expires_at
  consumed_at
```

Fields illustrate data responsibilities only; there is no requirement to use these exact names or two exact tables.

| Data group | Purpose |
|---|---|
| Identifiers and operation | Prevents mixing accounts, tenants, cases, and purposes |
| Timestamps | Bounds duration of the case and each challenge |
| Accepted evidence | Knows exactly which conditions are met and which remain missing |
| Retry and resend budgets | Limits code guessing, spam, and indefinite case extension |
| Policy reference | Knows which set of conditions the case is evaluated against |
| Security version | Detects that account context has changed significantly |
| Record version | Coordinates updates and prevents overwrites from concurrent requests |

Secrets must not be stored in plaintext merely for comparison convenience. High-entropy random tokens can usually store a hash for verification; short codes require additional controls suited to small guessing spaces, data protection, and attempt limits. Password storage has different requirements from storing random tokens.

Do not put codes, tokens, new passwords, or sensitive verification data into logs. Audits should record event type, case ID, outcome, and reason at an appropriate level, along with clear data access and retention policies.

## 7. Expiration, Attempt Counts, and Resending Codes

### Two Expiration Windows Can Coexist

**Case expiration** limits the total time a request may continue. **Challenge expiration** limits the validity of a specific code or token.

Illustratively, a case can expire before a late-issued challenge reaches its nominal lifetime. In that case, effective validity must be capped by the case expiration. Do not use resends to extend the entire request indefinitely.

```text
Latest accepted time for a challenge
    is no later than the expiration of its containing case.
```

There is no single right number of minutes or attempts for every product. Specific values must consider code entropy, delivery channel, operation impact, abuse resistance, and legitimate user needs.

### Failure Recording Must Survive the Request

If entering a wrong code throws an exception and rolls back the entire transaction, the failure counter can roll back too. The system then thinks it has limits while an attacker keeps guessing codes endlessly.

Design so that failures counting toward budgets are persisted durably. One request must count and transition state only once under chosen rules, even when multiple requests arrive concurrently.

Exhausting a case's retry budget should not implicitly lock the victim's entire account. You can terminate the case, revoke challenges, and apply extra limits to the abusive source while keeping valid sign-in paths open per policy.

### Resending Does Not Increase Trust

Resending a code only reissues or redistributes evidence per policy. It does not prove the recipient is the account owner and does not transition the case to verified.

You can choose one of these challenge management approaches:

- Only the newest challenge remains valid; issuing a new one revokes the old challenge.
- Allow a bounded number of concurrent challenges; succeeding on one consumes or invalidates related grants per policy.

The first approach simplifies some constraints, but must prevent outsiders from repeatedly resending to invalidate the account owner's code. The second requires careful control of replay and total guesses across all challenges. In both approaches, prevent spam and do not mint fresh unlimited retry budgets after each resend.

UI countdown timers only aid UX. The server is what decides actual expirations, rates, and validity.

## 8. Concurrency and Atomicity

A common bug has the sequence:

```text
Request A reads: challenge unused
Request B reads: challenge unused
Request A marks valid and creates continuation grant
Request B also marks valid and creates another continuation grant
```

The token is called "single-use" yet actually produced two grants. To avoid this, checking state, consuming evidence, and updating the case must be synchronized using transactions, locks, or equivalent conditional operations.

The following pseudocode illustrates a code submission in a model with a limited continuation context. It is not complete production code:

```text
submit_evidence(request, continuation_context):
    validate_request_shape_and_size(request)
    enforce_endpoint_abuse_limits(request.context)
    reference = find_challenge_reference(request.challenge_selector)

    transaction:
        account = lock_target_account(reference)
        recovery_case = lock_recovery_case(reference.recovery_case_id)
        challenge = lock_challenge(reference.challenge_id)

        require continuation_context may_submit_to recovery_case
        require challenge belongs_to recovery_case
        require challenge.purpose matches recovery_case.operation
        require recovery_case.state == PENDING_VERIFICATION

        if account_security_context_no_longer_matches(recovery_case, account):
            recovery_case.state = INVALIDATED
            revoke_challenges(recovery_case)
            outcome = NOT_ACCEPTED

        else if server_time_now() >= recovery_case.expires_at:
            recovery_case.state = EXPIRED
            revoke_challenges(recovery_case)
            outcome = NOT_ACCEPTED

        else if not challenge_is_currently_usable(challenge):
            outcome = NOT_ACCEPTED

        else if not evidence_matches(request.code, challenge.secret_verifier):
            record_persistent_failed_attempt(recovery_case, challenge)
            if retry_budget_exhausted(recovery_case):
                recovery_case.state = REJECTED
                revoke_challenges(recovery_case)
            outcome = NOT_ACCEPTED

        else:
            consume_challenge(challenge)
            record_accepted_evidence(recovery_case, challenge)
            if all_required_evidence_is_satisfied(recovery_case):
                recovery_case.state = EVIDENCE_SATISFIED
            outcome = EVIDENCE_ACCEPTED

        append_event_without_secrets(recovery_case, outcome)
    commit

    return response_allowed_for(continuation_context, outcome)
```

In the example, the wrong-code branch commits alongside the failure counter. The `require` checks are not places to increment a counter and throw an error that loses the update. Real systems also need to handle nonexistent identifiers, lock contention, transaction failures, and other abuse limits.

`continuation_context` only permits continuing the exact case; it does not prove full identity. If switching from email to another browser or continuing on another device is needed, an appropriate context-establishment mechanism must be designed; do not skip checks merely because the user changed devices.

The example chooses a locking order of account, case, then challenge. Other flows touching the same data must use compatible ordering to reduce deadlock risk. If optimistic locking is used, check the update result and handle conflicts instead of treating a zero-row update as success.

### Retries and Idempotency Do Not Replace Verification

When a user resends a request due to a dropped connection, the system can return the recorded state for the exact authorized context. However, an already-used code must not be treated as still valid for a different context.

An idempotency key helps identify repeated operations; it is not by itself proof of identity. Continuation rights or change permissions must not be re-issued arbitrarily just because the client sends the same key.

## 9. Account Changes While a Case Is Pending

Waiting creates a gap between case initiation and evidence submission. During that interval, the following may happen:

- The user changes their password via another login path.
- Another recovery case completes.
- The recovery channel is legitimately changed.
- An administrator suspends the account.
- The system detects a compromised credential or session.

Do not continue using all initial assumptions without re-checking. A security version or equivalent mechanism can help detect stale cases, but you must define which changes increment the version and the consequences for pending cases.

`policy_reference` also does not mean a case is exempt from emergency policy changes. The system needs to know when to retain initial criteria, when to require more evidence, and when to invalidate the case to start over.

An account suspended by an administrator must not automatically return to active merely because a recovery code was verified successfully. Recovering a credential and lifting a suspension are two different decisions.

## 10. UI and Operations While Pending Verification

The UI should answer three questions for users permitted to proceed:

1. Which step is currently pending?
2. What can the user do next?
3. What path is available when evidence is missing or expired?

An appropriate notice could be:

```text
Recovery request is pending verification.
Please follow the instructions sent to your registered channel.
Completing this step does not mean all sign-in methods have been changed.
```

In a context authorized to view details, the UI may display states such as "first piece of evidence received, approval step remaining." Never let public lookup endpoints expose cases, contact details, or progress belonging to other people.

If a token is delivered as a link, opening the page via `GET` should not automatically apply security changes. Consider email link scanners, referrers, third-party resources, and the risk of tokens appearing in logs. State-changing operations must be properly protected; if cookie-based, consider CSRF.

### Monitoring State Without Storing Secrets

Useful metrics can include pending case counts by age, expiration rates, verification failures, resend counts, and state transition errors. They help spot delayed mail, system bugs, or code-guessing activity.

During investigation, distinguish:

- The system created a challenge.
- The delivery job was queued.
- The provider accepted the send request.
- The user submitted and had evidence accepted.

"Email sent" does not mean the user read it, and a `PENDING_VERIFICATION` label alone does not tell whether the message was delivered successfully.

Cleanup jobs can update expired labels and handle data per retention policy. They support operations, but are not the sole validity-checking layer at endpoints.

## 11. Practical Scenario: Lost MFA Device While Password Remains Known

Binh remembers their password yet lost the phone holding the MFA app. The account is active and has previously issued recovery codes.

1. Binh initiates an `mfa.replace` case. The case enters `PENDING_VERIFICATION`; the account remains `ACTIVE`.
2. The system only allows continuing the verification flow, does not disable MFA, and does not issue a normal usage session solely from opening the case.
3. Binh enters a recovery code. The server verifies the code belongs to the right account, is still usable, and fits the MFA replacement policy.
4. If policy still requires additional evidence or approval, the case remains pending. The accepted recovery code result must be stored separately, not lost in an ambiguous flag.
5. Once conditions are met, the case transitions to the next state and MFA replacement permission is granted within the approved scope.
6. Enrolling the new factor and handling old factors and sessions occur at the change-application step, and must not be assumed complete as soon as the pending state is exited.

If an attacker opens another case for Binh, that must not automatically lock the account or strip Binh of all sign-in paths. Abuse limits and inter-case policy rules must prevent request creation from becoming a disruption tool.

If Binh uses up a case's attempt budget, rejecting that case must be distinguished from suspending the account. Binh may still have other valid login paths or policy-defined support processes.

## 12. Model Self-Check

| Question | Sign the design needs review |
|---|---|
| Which object does the pending state belong to? | One shared status column is carrying account, challenge, and session |
| Where is expiration checked? | Endpoints trust only a database label and wait for cleanup jobs |
| What does one successful piece of evidence grant? | Automatically grants all security-editing permissions or a full session |
| How does resending a code affect things? | Infinitely refreshes expiration and attempt budget |
| What happens with concurrent requests? | Two requests can both consume one code and mint two grants |
| Are wrong entries persisted durably? | Failure counter rolls back along with an exception |
| What impact does an outsider creating a case have? | Automatically locks the victim's account or revokes sessions |
| What if a pending case encounters security changes? | Continues using initial assumptions without re-checking |

### Short Exercise

**Prompt:** A service sets `account.status = PENDING_VERIFICATION` as soon as anyone enters an email into the recovery form. Resending the code resets the entire expiration and attempt count. When the code is correct, the service transitions the account to `ACTIVE` and issues an access token, even if the account was previously suspended by an administrator.

**Suggested analysis:**

- Account state is conflated with the progress of an unverified case.
- Outsiders can alter a victim's access state merely via an initiation request.
- Resending codes creates the ability to extend cases and code-guessing budgets indefinitely.
- One correct piece of evidence is used to infer full sign-in permissions without considering operation, MFA, and session policy.
- Setting the account to `ACTIVE` bypasses an independent administrative suspension decision.

**Remediation direction:** Separate recovery case, challenge, account, and session. Preserve overall case limits, manage attempts durably, check current context, and transition only to the step authorized by evidence and policy. Lifting suspensions and issuing sessions must have separate conditions.

## 13. Key Takeaways

`PENDING_VERIFICATION` expresses **a recovery request that does not yet meet verification criteria to proceed**, not a confirmation that the requester is the account owner and not a command to lock the entire account.

A clear model must keep objects, expirations, evidence, continuation rights, and state transition conditions separate. That way, the system can handle lost passwords, MFA, passkeys, or devices without turning the waiting period into an opportunity for privilege bypass, code guessing, or disrupting legitimate users.
