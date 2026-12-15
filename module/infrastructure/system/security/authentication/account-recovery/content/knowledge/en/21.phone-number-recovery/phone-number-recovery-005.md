# Phone number change reversal in account recovery flows

## 1. Goal and scope

The **Phone number change reversal** lesson, part of the **Phone Number Recovery** chapter, explains how to handle cases where a user wants to undo a phone number change, especially when the change may have been performed by an attacker. This is part of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module: designing secure recovery when losing a password, MFA, passkey, or authentication device, through risk assessment, one-time tokens, identity verification, abuse prevention, and session control.

A phone number often serves as a username, OTP channel, recovery channel, and alert address. Switching from number A to number B can transfer authentication-code privileges to someone else. If reversal simply copies A back into the database, the system might hand privileges to whoever currently holds A, even if they are no longer the account owner.

The goal of this lesson is to design a process that **brings the account back to a verifiable safe state**. Outcomes may include restoring the old number after verification, disabling an unauthorizedly added number and using another method, or routing the case to assisted recovery. Not every case should revert to the exact prior number string.

After this lesson, learners should be able to explain:

- The difference between cancelling a pending request, suspending a method, and reversing an already-effective change.
- Why receiving a notification or OTP at the old number is not by itself sufficient to take back the account.
- How to bind a reversal request to the exact change event, account, and security version.
- How to invalidate sessions, OTPs, and recovery grants issued during the compromise window.
- How to handle duplicate submissions, concurrent changes, disputes, and insufficient evidence.

The state names, APIs, deadlines, and data models below are **illustrative designs**. They must be adapted to the account's impact and deployment architecture, rather than serving as a pre-certified claim of meeting NIST assurance levels.

## 2. Understanding "reversal" properly

### 2.1. Four actions with different purposes

| Action | When to apply? | Outcome |
| --- | --- | --- |
| Cancel number-change request | Request has not yet been applied | Closes the pending request and revokes its challenges |
| Suspend use of a number | Grounds exist to suspect the number or binding is unsafe | Temporarily halts authentication or recovery via that number within approved scope |
| Reverse an applied change | Transitioned from number A to B and consequences must be addressed | Creates a new security transaction to remove the wrong binding and establish a safe state |
| Full account recovery | Account owner lost even the methods needed to prove ownership | Runs an appropriate evidence workflow, potentially involving multiple separate changes |

Cancelling a pending request must not re-enable a credential that was suspended due to a separate incident. Reversing a phone number also does not automatically undo passwords, emails, passkeys, or API keys that were modified.

### 2.2. Reversing post-commit is a compensating transaction

Suppose event E1 changed number A to B. The user discovers E1 was not performed by them. At this point, E1's transaction has already finished; messages were sent and some sessions may have been created.

You cannot use a database `ROLLBACK` to erase effects that occurred outside that transaction. The system needs a new **compensating transaction**, say E2, referencing E1 and executing changes permitted by policy. E1 remains in history for investigation.

```text
E1: A -> B, applied at t1
E2: handles E1, applied at t2
    - removes or suspends binding B identified as unauthorized
    - rebinds A if A remains suitable and verified
    - or keeps the account without a phone number during recovery
    - invalidates related access privileges per incident decision
```

If an alert arrives late and the account has meanwhile legitimately transitioned from B to C, reversing E1 must not overwrite C back to A. Intent to handle an event must be evaluated against the current state.

### 2.3. Old number does not equal safe number

Number A may have suffered a lost SIM, been hijacked via SIM swap, transferred to another subscriber, or been intentionally abandoned by the account owner as unsafe. A's appearance in history only proves it was once bound to the account.

Research by Kevin Lee and Arvind Narayanan on number recycling at two US carriers showed that recycled numbers can still receive information and codes intended for previous owners. These findings illustrate number-lifecycle risk; study rates should not be extrapolated as current statistics for Vietnam. See [Security and Privacy Risks of Number Recycling](https://recyclednumbers.cs.princeton.edu/assets/recycled-numbers-latest.pdf?pubDate=20250713).

A secure system must distinguish **the person currently receiving SMS at A** from **the owner of the account that previously used A**.

## 3. Risk scope and invariants

### 3.1. Assets to protect

Beyond the `phone_number` value, consider:

- Privileges to use SMS or voice calls as a sign-in factor.
- Privileges to receive password reset codes or recovery codes.
- Sessions and refresh tokens created after the number change.
- Fallback methods, passkeys, and emails added during the same timeframe.
- Data access privileges, payment operations, and organization admin permissions.
- The legitimate user's ability to continue accessing via another safe method.

NIST SP 800-63B-4 considers authentication over the public switched telephone network a restricted method and treats setting or changing a registered authentication number as binding a new authenticator. Signals such as SIM changes, device changes, and number porting must be considered before using this channel. That does not mean every SIM change is fraudulent. See [NIST — Authentication Using the Public Switched Telephone Network](https://pages.nist.gov/800-63-4/sp800-63b.html).

### 3.2. Design conditions to uphold

1. **Reporting, temporary protection, and reversal have separate authorities.** A reporting token does not automatically become a sign-in or number-change token.
2. **Reversal must bind to a specific event.** Never accept a generic command like "set the account back to the number in the URL."
3. **The recovery target must be identified and verified independently of confirming the incident.** Proving E1 suspicious does not prove A is still safe.
4. **Do not rely solely on the disputed method to decide account ownership.** B may be held by an attacker; A may also have changed owners.
5. **Decisions are enforced server-side against the latest state.** Clients cannot self-assert verified status, MFA bypass, or reversal eligibility.
6. **Every reversal grant has a purpose, expiration, and single-use condition.** Expiration of a self-service link does not mean losing the right to report an incident through other channels.
7. **Number changes and access privilege handling must be coordinated.** Switching back to A while leaving the attacker's sessions active has not restored control.
8. **Reversal does not erase history or automatically resurrect old secrets.** Revoked tokens, sessions, and OTPs must never come back to life.

### 3.3. Attack paths to account for

| Scenario | Risk if reversal is too naive | Handling in illustrative design |
| --- | --- | --- |
| Attacker holds cookie then changes A to B | Keeps session even after number reverts to A | Re-authenticate and revoke access per incident decision |
| New holder of recycled number A gets alert | Uses reversal link to seize previous owner's account | Token is for reporting only; recovery requires appropriate account evidence |
| A recently suffered a SIM swap | Sending OTP to A hands privileges to SIM hijacker | Use another established method; consider telecom signals if available |
| E1 alert email opened after valid change E3 | Reverts account to an outdated security configuration | Check versions and event relationships before commit |
| Attacker edits email, adds passkey, then changes number | Phone reversal misses other backdoors | Review related changes and sessions in the incident case |
| Outsider submits continuous reports | Turns the process into an account-locking tool | Rate-limit reports, evaluate credibility, and bound hold impact |
| Two reversal requests run concurrently | Consumes the same grant multiple times or overwrites | Atomic state transition and grant consumption |

## 4. Classifying the request before selecting a flow

### 4.1. User mistyped their own number change

The user can still sign in using a passkey or existing factors, just switched to a wrong number, and wants to go back. This may be a legitimate correction request, yet still requires re-authentication for a sensitive operation and target verification.

If A remains under control with no anomalous indicators, a self-service branch can be used per policy. If the user wants to move to a different number D, that is a new target; never reuse evidence issued for A.

### 4.2. User repudiates the change

An alert reports the number was changed from A to B without the user recognizing it. Intake must open an investigation case, assess ongoing risk, and potentially suspend the suspected compromised method once appropriate grounds exist.

Never force the user to confirm via B to dispute B being added without authorization. Nor should you automatically assume the holder of A is definitely the victim. Still-trusted evidence previously established with the account is required.

### 4.3. Old number is no longer usable

If A is lost, hijacked, or reassigned, the appropriate goal may be removing unauthorized B and then binding D after verification. If the product does not require a phone number, the account may temporarily rely on a passkey or another safe method per policy.

Never require restoring A solely so an "exact reversal" can happen. Recovering an account and reclaiming number usage rights at a carrier are two separate tasks.

### 4.4. Account owner and requester are in dispute

Both the holder of A and the holder of B may present plausible stories. One might hold the SIM while the other holds a cookie; those facts do not by themselves settle account ownership.

The system must protect sensitive operations, preserve evidence, and escalate to controlled handling when automated branches lack sufficient grounds. Staff perceiving urgency from a requester does not raise the assurance level of evidence.

## 5. Selecting evidence and separating privileges

### 5.1. Prioritize relationships established before the incident

| Evidence or signal | What can it help with? | Limitations |
| --- | --- | --- |
| Passkey or security key bound before suspicious event | Proves control of an account credential | Still needs full verification and checking whether the credential was lost or added unauthorizedly |
| Password plus still-safe independent factor | Re-authenticates per policy | Password alone does not replace lost MFA |
| Issued recovery code | Participates in recovery workflow within approved scope | Consumed once; evidence combinations depend on account type |
| Previously verified fallback channel | Receives recovery challenges per policy | Check whether the channel recently changed or depends on the disputed SIM |
| Alert token for event E1 | Proves caller holds a specific reporting capability | Could be forwarded, leaked, or delivered to a new holder; insufficient alone to change numbers |
| OTP sent to A | Proves code reception at A at that time | Does not prove recipient's historical relationship to the account |
| Active session, familiar IP, or device | Provides context and risk signals | Can be stolen, altered, or spoofed |
| Personal info, document photos, bills | May assist matching in an appropriate workflow | Must prove linkage to the account; not inherently recovery authority |

OWASP recommends re-authenticating with a bound factor when changing MFA rather than relying solely on the current session, while treating factor changes as high-risk actions requiring notification. This is also why a "reversal" operation must not become a bypass around the requirements of a number-change operation. Reference [OWASP Multifactor Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html).

Do not add facts from the same source as multiple independent pieces of evidence. For example, an OTP to A and a voice call to A can both be received by the same SIM; they do not become two independent factors simply because two delivery formats were used.

### 5.2. Illustrative authorization matrix

| Privilege | Subject eligible to receive it | Scope |
| --- | --- | --- |
| `REPORT_PHONE_CHANGE` | Holder of valid reporting token or case submitter | Records repudiated event; does not change number |
| `CANCEL_PENDING_CHANGE` | Policy-permitted subject for a pending request | Cancels the exact request, revokes its challenges |
| `REQUEST_PROTECTIVE_HOLD` | Person with policy-accepted evidence | Requests a separately evaluated restriction measure |
| `AUTHORIZE_PHONE_REVERSAL` | Verified account owner or approved support workflow | Permits planning reversal of E1 within a specific scope |
| `VERIFY_REBIND_TARGET` | Appropriate grant plus challenge for exact target | Verifies code reception at A or an alternative target |
| `COMMIT_PHONE_REVERSAL` | Valid grant and eligible plan | Applies the exact plan on the exact account version |

These privileges can be represented via scoped sessions or server-side grant records. They do not have to be six separate tokens, yet must never be collapsed into a single blanket admin privilege.

Someone holding reporting authority does not necessarily hold authority to freeze the account indefinitely. Someone verified as the account owner also cannot use E1's grant to reverse every other event.

## 6. Processing flow from alert to reversal decision

### Step 1 — Record the exact repudiated event

The notification should direct the user to an official page describing that a number change occurred and letting them report if they do not recognize it. A `GET` request only renders the page; it never changes the number, locks the account, or consumes reversal authority.

The server looks up the event via a controlled reference. Never use client-assembled parameters like `accountId`, `oldPhone`, `newPhone` to determine the state to restore. Without a token, the user can still report through an abuse-protected entry point with neutral responses.

Public responses must not disclose whether an account exists, the current number, contact email, or MFA type. Detailed information is shown strictly according to the caller's verification level and privileges. Principles for uniform responses and avoiding error or timing leaks are presented in [OWASP Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).

### Step 2 — Evaluate immediate protective measures

The system must address two separate questions:

1. Are there sufficient grounds to restrict a method or access privilege currently at risk?
2. Are there sufficient grounds to grant the requester authority to modify account configuration?

The second question may require stronger evidence. Therefore, a case not yet sufficient to rebind A may still be sufficient to suspend suspicious B, under appropriate policy and scope.

Do not wait until the entire reversal process finishes to address a credential identified as compromised. At the same time, never let any anonymous report automatically lock the entire account. Hold decisions must weigh evidence, impact, remaining safe methods, and abuse risk.

If a hold alters `security_epoch`, old grants depending on that epoch lose validity. Continuation authority must be reissued after checking the new state; never just edit the number inside an old grant to make it match.

### Step 3 — Verify the account owner

Select evidence from still-trusted methods bound before the event or from an appropriate recovery process. If a passkey is used, verify the full assertion with a proper library, matching the exact account's credential and user verification when policy requires.

Never force the user to use number B, which is being accused as unauthorized. Never accept correctly answering name, date of birth, or the last four digits of A as sufficiently strong independent proof. If only such details remain, the case must route to assisted handling or close with insufficient grounds.

Using a recovery code or fallback channel must follow the evidence combination for the account type. This lesson does not assume a single code suffices for every assurance level.

### Step 4 — Determine the target safe state to achieve

The server builds a specifically scoped plan, for example:

| Plan | Key conditions | Outcome |
| --- | --- | --- |
| `REBIND_PREVIOUS_NUMBER` | Sufficient account evidence; A remains suitable and verified | Revokes wrong binding B, creates new binding to A |
| `REMOVE_UNAUTHORIZED_BINDING` | Sufficient grounds to remove B; A no longer safe or unverified | Revokes B; continues via still-safe method or recovery case |
| `BIND_VERIFIED_REPLACEMENT` | Policy permits combined plan; target D verified separately | Revokes B and binds D within approved scope |
| `REVIEW_REQUIRED` | Event superseded, disputed, or evidence missing | Does not overwrite current config; routes for review |

A plan that only removes B does not mean the entire account is recovered. If the account owner lacks a sign-in method meeting requirements, the overall recovery case remains open.

### Step 5 — Verify the target to be rebound

For A or D, send a challenge to the exact normalized number in the plan. Proof of receiving the code must bind to `case_id`, `plan_version`, target number, and target-verification purpose. Changing any critical plan data invalidates the associated proof.

A correct OTP proves code-reception capability at check time; binding the number still requires account evidence and risk evaluation. If the old number suffered a SIM swap, it cannot be fixed merely by sending more OTPs to that same number.

For suspected SIM swap situations, users must also work with their carrier through official channels to regain control of the number and check related accounts. Reference [FTC — SIM Swap Scams: How to Protect Yourself](https://consumer.ftc.gov/consumer-alerts/2019/10/sim-swap-scams-how-protect-yourself). The application system does not treat opening a carrier ticket as automatic sufficient proof for reversal.

### Step 6 — Confirm the specific plan

The verified person must clearly see the impending action: which number is removed, which number is bound if any, how sessions will be handled, and what follow-up steps remain. Display numbers according to privacy policy—clearly enough to keep the user from confirming the wrong target.

Commit authority is bound to the plan's contents and version. Once granted, never allow the client to swap the target number in the final request or toggle a flag skipping verification steps.

OWASP Transaction Authorization emphasizes making users aware of critical operation data, enforcing authority server-side, and protecting transaction data from tampering. These principles apply directly when a user authorizes a reversal plan. See [OWASP Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

### Step 7 — Apply and clean up access privileges

Re-check the latest state right at commit. If configuration changed, evidence expired, or a dispute appeared, never automatically rely on an old decision.

After applying, revoke reversal grants and related privileges per incident decision, record compensating history, send notifications, and guide the user to sign in again with a safe method. Never issue a full session merely because they clicked an alert link or confirmed a target OTP.

## 7. State model

Distinguish the state of the **initial number-change request**, the **reversal case**, and the **authenticator**. Never share a single `status` field across all three entities.

### 7.1. Unapplied request

```mermaid
stateDiagram-v2
    [*] --> PENDING_CHANGE
    PENDING_CHANGE --> CANCELLED: Authorized cancellation
    PENDING_CHANGE --> APPLIED: Application conditions met
    PENDING_CHANGE --> EXPIRED: Expired
    APPLIED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

Cancellation and application must race on the same shared state. If application won, the cancel endpoint must not report "cancelled" while B is actually active. It must reflect that the request already took effect and route to the post-change handling branch per the caller's privileges.

### 7.2. Post-application reversal case

```mermaid
stateDiagram-v2
    [*] --> REPORTED
    REPORTED --> OWNER_VERIFIED: Evidence meets policy
    REPORTED --> MANUAL_REVIEW: Review needed
    MANUAL_REVIEW --> OWNER_VERIFIED: Sufficient grounds
    MANUAL_REVIEW --> REJECTED: Insufficient grounds
    OWNER_VERIFIED --> PLAN_PENDING: Plan created
    PLAN_PENDING --> TARGET_VERIFIED: Binding needed and verified
    PLAN_PENDING --> READY: Removal-only and conditions met
    TARGET_VERIFIED --> READY: Final conditions met
    READY --> COMPENSATED: Compensating transaction succeeded
    READY --> STALE: Account state changed
    STALE --> MANUAL_REVIEW: Re-evaluate current state
    PLAN_PENDING --> PLAN_PENDING: Plan edited, old proofs invalidated
    TARGET_VERIFIED --> PLAN_PENDING: Target edited, re-verify
    READY --> PLAN_PENDING: Plan edited, commit grant revoked
    COMPENSATED --> [*]
    REJECTED --> [*]
```

Any non-terminal state may expire or be cancelled per policy; those edges are omitted from the diagram for readability. Case expiration must not automatically re-enable a number suspended due to compromise grounds.

A hold measure is a separate attribute or workflow attached to the case. It may be applied early and reviewed again; a hold must never be treated as proof that the account owner was verified.

### 7.3. Number binding states

For example, use `ACTIVE`, `SUSPENDED`, `REVOKED`. A `REVOKED` binding must never be re-enabled by clearing `revoked_at`. If A needs to be used again, create a new binding with a new timestamp, evidence, and version.

A temporarily suspended binding may also only be reactivated by an authorized decision after verification. Expiration of a waiting window does not by itself prove the method became safe again.

## 8. Data to persist for grounded reversal

### 8.1. Immutable change event

```text
PhoneChangeEvent
  event_id
  tenant_id / account_id
  previous_binding_id
  new_binding_id
  applied_phone_binding_version
  security_epoch_at_application
  initiated_at / applied_at
  authorization_evidence_ref
  actor_ref / session_ref
  cause_case_id                 if event belongs to an incident case
```

Use a stable `account_id`, never a phone number as the account's primary key. `previous_binding_id` references the old relationship, not an assertion that the old number still belongs to the same person.

Immutable audit records store references and the minimum necessary data. Full numbers, if needed for recovery or investigation, reside in a protected store with an appropriate retention period; never scatter them across application logs. Never store OTPs, raw tokens, or passwords in events.

### 8.2. Reversal case and plan

```text
PhoneReversalCase
  case_id
  tenant_id / account_id
  original_event_id
  state / case_version
  owner_evidence_ref / owner_verified_at
  approved_scope
  plan_type / plan_version
  target_phone_key               null if removal-only
  target_proof_ref               null when no binding needed
  expected_phone_binding_id
  expected_phone_binding_version
  expected_security_epoch
  policy_version / risk_decision_ref
  eligible_after / expires_at
  compensation_event_id
```

`phone_binding_version` increments when phone bindings change. `security_epoch` increments on security changes that must stale access privileges or evidence, including method suspension in this design. The two values protect distinct scopes.

The plan snapshots state **after authorized protective measures**. If a hold alters the epoch, re-evaluate before issuing the appropriate plan and grants. Never allow the client to pick a new epoch to bypass checks.

### 8.3. Confirmation grants and compensation history

```text
ReversalGrant
  grant_id / case_id / account_id / tenant_id
  purpose / approved_scope
  original_event_id / plan_version
  expected_security_epoch
  token_digest
  issued_at / expires_at / consumed_at / revoked_at

PhoneCompensationEvent
  event_id
  reverses_event_id
  case_id
  removed_binding_id
  resulting_binding_id           nullable
  resulting_phone_binding_version
  resulting_security_epoch
  outcome                       REBOUND or REMOVED_ONLY
  applied_at / actor_ref / evidence_ref
```

A unique constraint on `reverses_event_id` across successful compensation events can prevent the same E1 from being directly reversed multiple times. If completed with `REMOVED_ONLY`, binding a number afterward is a newly authorized operation, not re-running E1's reversal authority.

Never delete E1 after adding a compensation event. History must reflect both the suspicious change and how the system handled it.

## 9. Preventing old reversals from overwriting newer changes

### 9.1. Event ordering example

```text
09:00  E1: A -> B, phone_binding_version = 31
09:05  E1 alert sent
09:10  E2: B -> C, phone_binding_version = 32, legitimate change
09:20  Someone opens E1 alert and requests reversal to A
```

An unexpired E1 token does not mean the caller may overwrite E2. By 09:20, E1 is no longer the change governing the current binding.

The illustrative design rejects automatically applying E1's plan when versions or bindings no longer match. The report about E1 is still recorded because it may aid investigation, yet deciding the next state must rely on E2 and the current security posture.

### 9.2. Constraints to verify together

Before commit, the server must verify at least:

- Account and tenant of grant, case, and event match.
- The case still has authority to handle the specified `original_event_id`.
- The active or suspended binding is the exact binding the plan intends to act upon.
- Current phone binding version and epoch match the approved snapshot.
- No newer related change has rendered the plan unsuitable.
- Account owner evidence, target evidence if needed, scope, and expirations still satisfy policy.
- Commit grant is unused, unrevoked, and matches `plan_version`.

Checking only whether the current number equals B is insufficient. An account might go from B to C and back to B through another event. Identical number strings do not mean identical versions and evidence.

### 9.3. Every number-editing path must participate in the same mechanism

Regular number-change endpoints, recovery workers, support tools, and admin jobs must use the same versioning rules and authorization controls. If support can write straight to the phone column without incrementing the version or epoch, an old plan might still be accepted.

When a new event renders an old plan unsuitable, re-plan and obtain new grants per policy. Never implement "auto-retry" by reading the new version and continuing to use the old grant.

## 10. Applying the compensating transaction atomically

### 10.1. Commit pseudocode

This is constraint pseudocode, not a copy-pasteable runnable service:

```text
commitPhoneReversal(grantToken, caseId):
    validateRequestProtection()
    grantRef := lookupGrantByDigest(grantToken)
    require grantRef exists

    begin transaction
        # Same lock order as other security modification flows.
        account := lockAccount(grantRef.accountId)
        reversalCase := lockCase(caseId)
        grant := lockGrant(grantRef.id)
        event := readOriginalEvent(reversalCase.originalEventId)
        now := trustedClock()

        require sameTenantAndAccount(account, reversalCase, grant, event)
        require grant.purpose == COMMIT_PHONE_REVERSAL
        require grant.caseId == reversalCase.id
        require grant.originalEventId == event.id
        require grant.planVersion == reversalCase.planVersion
        require grant active and unused and not expired at now
        require reversalCase.state == READY
        require reversalCase.eligibleAfter <= now < reversalCase.expiresAt
        require account.securityEpoch == reversalCase.expectedSecurityEpoch
        require grant.expectedSecurityEpoch == account.securityEpoch
        require account.phoneBindingVersion == reversalCase.expectedPhoneVersion
        require currentBindingMatchesPlan(account, reversalCase)
        require originalEventStillEligibleForThisPlan(event, reversalCase)
        require ownerEvidenceStillSatisfiesPolicy(reversalCase, now)
        require targetEvidenceValidIfPlanNeedsBinding(reversalCase, now)
        require policyAndRiskStillAllowPlan(reversalCase, account)
        require noSuccessfulCompensationExists(event.id)
        require consumeGrantExactlyOnce(grant)

        revokeUnauthorizedBindingSpecifiedByPlan(reversalCase)
        if reversalCase.plan requires binding:
            createFreshVerifiedBindingForPlanTarget(reversalCase)
        else:
            clearAffectedPhoneAuthenticationAndRecoveryBinding(account)

        increment account.phoneBindingVersion
        increment account.securityEpoch
        invalidateAffectedSessionsAndRecoveryCapabilities(account, reversalCase)
        appendCompensationEvent(event.id, reversalCase, account)
        mark reversalCase COMPENSATED with exact outcome
        appendOutboxEventsWithoutUnprotectedSecrets(account, reversalCase)
    commit transaction

    return receiptWithoutFullLoginSession()
```

Never hold DB locks while calling carriers or sending SMS. Evidence from external services is gathered beforehand with timestamps and freshness policies; at commit time, re-verify their suitability.

Target number uniqueness constraints are checked within the same unit of write, if the product model requires unique numbers. Collisions never allow seizing a number from another account or auto-merging data.

### 10.2. Consuming grants via conditional update

The SQL example below illustrates only grant consumption. Authorization, state, and plan-content checks must still execute within the same appropriate transaction:

```sql
UPDATE reversal_grant
SET consumed_at = :now
WHERE grant_id = :grant_id
  AND purpose = 'COMMIT_PHONE_REVERSAL'
  AND case_id = :case_id
  AND plan_version = :plan_version
  AND expected_security_epoch = :expected_epoch
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > :now;
```

Verify that updated row count equals one. If the phone-binding transaction fails, grant consumption in that transaction rolls back as well. However, rejections due to stale evidence must not become an excuse to keep retrying forever; rate limits and revocation decisions are managed separately.

### 10.3. Concurrent cancellation and application

For a pending number-change request, `cancel` and `apply` both need to transition out of `PENDING_CHANGE`. Only one side may win via locking or conditional updates.

For an applied request, two reversal cases targeting E1 must be coordinated by account versioning and the compensation-event constraint. The losing case receives a state-changed or already-handled outcome; it must never overwrite the winning case's result.

### 10.4. Retrying after lost response

If the DB committed yet the response was lost, a repeated request can return the recorded receipt if the caller still has authority to view receipts. Never reissue commit grants or run the side effect a second time.

Idempotency keys must bind to subject, case, `plan_version`, and operation type. Same key with different payload is rejected. Re-granting receipt viewing after a grant is consumed must use an appropriate separate mechanism; never assume a spent grant retains all prior privileges.

## 11. Alert tokens, commit grants, and OTPs

### 11.1. What authority should an "It wasn't me" link grant?

In the illustrative design, the alert link contains a token with purpose `REPORT_PHONE_CHANGE`, bound to event E1 and the notification channel. The token allows submitting a report via a confirmation action, without changing numbers or creating a login session.

The server can use this token as a signal to evaluate a hold, while the hold decision is controlled separately. This reduces the risk of a forwarded link or a new holder of an old number directly taking over the account.

A product may choose to give a bearer token authority to cancel an unapplied request or temporarily suspend a method. In that case, explicitly define scope, blast limits, recovery from false reports, and denial-of-service risks. Never call such a high-privilege token "informational only."

### 11.2. High-entropy random tokens and server-side state

The Java 21 example below illustrates only generating tokens and fingerprints for storage, omitting grant checks or transactions:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

public final class ReversalTokenFactory {
    private static final SecureRandom RANDOM = new SecureRandom();

    private ReversalTokenFactory() {
    }

    public static String issueOpaqueToken() {
        byte[] value = new byte[32];
        RANDOM.nextBytes(value);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(value);
    }

    public static byte[] fingerprint(String rawToken) {
        try {
            return MessageDigest.getInstance("SHA-256")
                    .digest(rawToken.getBytes(StandardCharsets.UTF_8));
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
```

`SecureRandom` is a cryptographically strong random generator per [Java SE 21 documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html). Never use timestamps or `Random` to generate secrets. Never self-seed with predictable data.

Server-side records store the fingerprint along with account, tenant, case, purpose, event, plan version, and expiration. Finding a fingerprint is merely a lookup step; all constraints must still be checked before granting authority.

Using SHA-256 on this long random token is not guidance for storing passwords or short OTPs. Never print tokens in `toString()`, access logs, error messages, telemetry, or support tickets. If a delivery pipeline needs to hold raw tokens for retries, that payload remains a secret requiring access controls, encryption, and storage lifecycle limits.

Self-contained signed tokens also need single-use, revocation, and version-checking mechanisms. A valid signature does not prove the event can still be reversed.

### 11.3. Target verification OTPs are not reversal authority

An OTP challenge to A or D needs:

```text
purpose = VERIFY_REVERSAL_TARGET
account_id + case_id + plan_version + target_phone_key + challenge_id
expires_at + failed_attempts + consumed_at + revoked_at
```

Short OTPs have a small guessing space. In an illustrative model using six uniformly distributed random digits, one guess has a 1/1,000,000 chance of succeeding. Allowing many attempts, creating many cases, or resending unchecked increases guessing odds.

Shared rate limits are needed at account, case, target, and send-source levels. Resending codes must not reset the account's failed-guess budget. Only the current valid challenge is accepted; superseded challenges must be revoked. Consume the challenge and record target proof inside the same appropriate transaction.

If storing an HMAC verifier with a key kept outside the DB, data can be bound as follows:

```text
verifier = HMAC(server_key,
    encode(account_id, case_id, plan_version,
           target_phone_key, challenge_id, otp))
```

`encode` must be unambiguous, such as using explicitly length-prefixed fields. Keys and HMAC computation privileges must be protected; HMAC does not make OTPs longer and does not replace online attempt limits. If both the verifier and the key or verifier service are compromised, a short code space remains a limit. [Java SE 21 — Mac](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/Mac.html) documents keyed MAC mechanisms.

Never roll back failed attempt counts merely because the verification function returns an error. The system must record failed attempts via a mechanism not erased by request rejection. Meanwhile, prevent outsiders from arbitrarily exhausting an account owner's budget without anti-abuse controls.

### 11.4. UI and transport channels

All endpoints must use HTTPS. Pages containing tokens should avoid third-party resources and use appropriate cache and referrer policies to curb leaks. URLs are built from a trusted origin, never assembled from arbitrary `Host` headers; post-action redirect targets stay within an allowlist.

State-changing requests use `POST` or an appropriate method with CSRF protection when cookie-based. `SameSite` is a supporting layer, not a replacement for all checks. See [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

Email scanners may open links before the user does; loading a page must never trigger reversal, account lock, or commit-grant consumption. If the user opens an alert on another device, an appropriate follow-up verification flow is needed rather than dropping bindings just for convenience.

## 12. Session revocation and attacker backdoors

### 12.1. Changing the number back is not enough

In the account-wide `security_epoch` model above, old sessions must no longer be accepted post-commit via epoch checks. Legitimate users also sign in again using a permitted method. Never merely clear cookies on the browser performing the reversal.

If issuing JWT access tokens, deleting refresh tokens does not immediately invalidate already-issued access tokens. Revocation must be enforced where tokens are accepted, such as state or epoch checks, introspection, or an appropriate revocation mechanism. Clearly define any propagation lag, especially for sensitive APIs.

Do not rely solely on asynchronous events to claim old privileges were immediately blocked across all services. Caches and auxiliary services need consistency models, TTLs, and behavior when status cannot be checked.

OWASP requires regenerating session IDs upon privilege-level changes and destroying old IDs under relevant conditions. This is the basis for never upgrading a reporting cookie or recovery grant into a full session. Reference [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

### 12.2. Reviewing privileges created during the incident window

An attacker may have done several things before E1 was detected:

| Item to review | Potential handling needed |
| --- | --- |
| Active OTPs and challenges sent to B | Revoke and check version right at verification |
| Password reset links or recovery grants based on B | Revoke so they cannot be used after reversal |
| Sessions or refresh tokens | Invalidate per incident scope and epoch model |
| Newly added passkeys, TOTP, or trusted devices | Inspect provenance and revoke those found unauthorized |
| Recently edited email or fallback methods | Reconcile evidence; do not treat as independent channels by default |
| API keys, app permissions, and long-lived grants | Check separate revocation mechanisms, as they may not use regular sessions |

Do not filter only sessions created after E1's `applied_at`: a cookie stolen earlier could still be the root cause of the incident. Timestamps are an investigative signal, insufficient as a sole rule.

### 12.3. Never resurrect revoked secrets

Phone reversal does not recreate old sessions, revive consumed recovery code sets, or re-enable TOTP seeds determined to be leaked. If a factor needs replacement, create a new credential via an approved process.

Do not automatically suspend every passkey merely because the phone number changed unauthorizedly, yet promptly handle authenticators identified as compromised. NIST requires addressing compromised authenticators and gives separate guidance for suspension, reactivation, and invalidation; see [NIST — Loss, Theft, Damage, and Compromise](https://pages.nist.gov/800-63-4/sp800-63b.html).

A new binding to the same A is a new relationship with fresh evidence. A historical "A was once verified" flag does not substitute for examining current conditions.

## 13. Expirations, notifications, and external side effects

### 13.1. Distinguishing expiration types

An illustrative configuration might include:

| Component | Example | What to understand |
| --- | --- | --- |
| Reporting token from alert | 72 hours | Token expiration does not close other incident reporting channels |
| Self-service reversal window from event | 24 hours | Past the window, route to review; do not ignore the incident by default |
| Target number verification OTP | 5 minutes | Proves code reception only within a short span |
| Approved plan commit grant | 5 minutes | Upon expiration, must reissue after appropriate evaluation |
| Case lifetime | Per separate operational policy | Must not be used in place of token or evidence expirations |

These numbers are examples, not universal requirements. Extended waiting or review periods may make earlier evidence no longer fresh enough; re-verify before commit.

Never use waiting time as a substitute for evidence. No response from A does not prove E1 was valid. A dispute arriving from A also does not by itself prove A belongs to the account owner.

For a method identified as compromised, its protective handling schedule must be independent of the review timeline for binding a new number. Hold expiration must lead to a controlled safe decision, never auto-re-enabling B simply because nobody handled the case on time.

### 13.2. Selecting notification recipients

When E1 is applied, store references to established channels at the right time so configuration changes do not erase alertability. Notifications are not sent only to the newly added B. Current and historical channels are chosen based on policy, trustworthiness, and applicable assurance requirements.

A helpful alert includes timestamp, change description, enough identifying info for the user to understand, and how to dispute via official channels. Never send the full new target number, account data, or high-privilege tokens to A if A was reported lost or may be reassigned.

Completion notices must also state the exact result: whether A was rebound, D was bound, or only the unauthorized binding was removed. Never say "your account is now safe" while review and recovery steps remain unfinished.

### 13.3. Email or SMS sending stays outside the DB transaction

Use a transactional outbox or equivalent mechanism to write events needing delivery alongside data changes. Consumers have bounded retries and handle duplicates. If a payload contains secrets, it needs a dedicated protection layer rather than just renaming fields to avoid recognition.

When post-commit notification delivery fails, never automatically compensate back to B. Delivery status is not proof that B is safe. Log failures, retry, and escalate operationally based on severity.

SMS delivery webhooks only reflect a provider delivery status, not proof that the account owner read or confirmed an action. Verify webhook authenticity and deduplicate, yet never use webhooks to auto-commit reversals.

## 14. Anti-abuse and manual handling

### 14.1. Preventing a change-then-reverse loop

Someone holding a leaked credential can switch back to B right after A is rebound. Therefore, reversal must coordinate session revocation, require re-authentication, and review credential provenance. Changing only the number creates a race where the victim must constantly dispute.

Rate-limit reporting, token issuance, OTP attempts, SMS sends, and case creation across multiple dimensions: account, event, destination, request source, and total traffic. SMS send budgets must be separate from code-guessing budgets to counter both SMS pumping and brute-forcing.

Creating a new case does not erase active limits or open disputes. Duplicate reports are merged or linked while preserving enough trace to detect an abuse campaign.

An already-used reporting token must not keep extending a hold indefinitely via resubmission. Hold severity, extension conditions, and an exit path for legitimate account owners must be explicitly defined.

### 14.2. Authorizing support staff

Agents operate according to case state and permitted evidence types. They do not receive a "reset old number" privilege that bypasses events, versions, and target verification.

The case record should document:

1. The repudiated event and subsequent related events.
2. Evidence checked, verification source, and linkage to the account.
3. Grounds for choosing or declining to restore A.
4. Methods to suspend, revoke, or retain.
5. Approved plan, executor, and secondary approver if policy requires.
6. Remaining follow-up actions after the compensating transaction succeeds.

For high-impact accounts, two independent approvers may be required. This is an added internal control; two staff signatures do not compensate for missing ownership proof.

Never ask users to send passwords, private keys, TOTP seeds, or entire backup code lists over support calls and emails. Secret challenges must occur inside a dedicated controlled interface.

### 14.3. Colliding with another account's number

A may already be validly bound to another account after changing owners. Never delete that account's binding simply because the requester's old case used to have A.

Resolving number usage rights and proving account ownership are two separate decisions. If the product requires one number per account, a collision handling process and an alternative recovery path for the user are needed. Never merge accounts or transfer data based on receiving an OTP at the disputed number.

## 15. End-to-end examples

### 15.1. Unauthorized number change detected while passkey remains

Lan has number A and a previously established passkey. Someone steals Lan's session and changes the number to B.

1. Lan receives an alert on an established channel and submits a report about E1.
2. The server records the case, assesses risk, and applies appropriate protective measures. Reporting does not automatically rebind A.
3. Lan re-authenticates with her still-trusted passkey; the system establishes ownership per policy.
4. Lan confirms continued control of A and completes the target challenge bound to the plan.
5. The server issues a commit grant for exact E1, plan, and current state.
6. The compensating transaction revokes B, creates a new binding to A, increments versions and epoch, revokes related access privileges, and records notifications.
7. Lan signs in again, reviews newly added methods, and completes remaining incident response steps.

If A is no longer safe at step 4, the system does not force rebinding A. It transitions to another approved plan or continues recovery.

### 15.2. New holder of recycled A receives an alert

Minh is assigned number A by a carrier, which previously belonged to someone else. A number-change notification for the old account arrives at A.

Minh may hold the reporting token and receive OTPs at A, yet both facts rest on currently holding A. They do not prove Minh is the previous account owner.

The design does not let Minh use the link to become the account owner. The report is accepted, disclosed info is restricted, and configuration-change decisions require appropriate independent evidence.

### 15.3. Old alert arrives after a legitimate correction

Mai previously had her number changed from A to B in E1. Afterward, Mai recovered via a valid process and moved to C in E2. An old E1 link is reopened.

Even if the E1 token is unexpired, the version mismatch prevents automatic application. The system does not move Mai from C back to A. The old case can be linked into investigation history; a new change requires fresh authority against the current state.

### 15.4. No old number left and insufficient other evidence

Huy repudiates E1 yet knows only A, date of birth, and display name. A is unusable, and remaining credentials are lost.

The system opens an appropriate support channel and may apply protective measures if separate conditions are met, yet does not grant Huy authority to bind a new number. Without grounds linking evidence to the account, the outcome is unrecoverable. Urgency must not substitute for ownership grounds.

## 16. Implementation scenarios to handle explicitly

| Scenario | Required behavior in illustrative design |
| --- | --- |
| Link scanner opens alert link | GET does not change numbers, lock accounts, or consume commit grants |
| Only reporting token present | Grants no sign-in or reversal authority |
| Valid OTP at A yet missing account evidence | Does not bind A back to old account |
| A reported lost or suspected SIM swap | Not assumed safe just because it was once verified |
| Number-change request still pending | Conditional cancellation; no fake compensating transaction for unapplied change |
| Cancel and apply race concurrently | Only one transition wins; response reflects true outcome |
| Newer number-change event exists after E1 | Old E1 plan does not overwrite new state |
| Current number equals B again after multiple changes | Checks version and binding ID, not just comparing number strings |
| Plan target or scope edited | Revokes related grants and proofs; re-verify |
| Two commits run concurrently | One compensation outcome takes effect; never consumes grant twice |
| DB committed yet client lost response | Retry returns controlled receipt, never re-applies |
| Old session or JWT calls API | Handled per designed revocation mechanism and lag |
| Completion email or SMS fails to send | Retries and logs; never auto-rebinds excluded number |
| Hold expires while B remains identified as compromised | Never auto-activates B; routes next decision under control |
| Only B removed, no satisfactory sign-in method yet | Clearly records only compensation scope completed; overall recovery remains open |

Operations should monitor time from report to protective action, verification duration, cases needing review, version conflicts, notification delivery failures, false-positive holds, and post-reversal takeover incidents. Never optimize speed or completion rate by weakening evidence requirements.

Audit logs record account reference, original event, plan, evidence types, policy decision, state transitions, and actor. Avoid writing tokens, OTPs, passwords, or full numbers to logs unnecessarily. Audit read access and retention periods must also be designed.

A reversal succeeds in its goal when the unauthorized change has been handled within exact scope, any rebound number has current grounds, related access privileges are no longer usable, and the user knows the next steps to take. Restoring a single old value in the database is insufficient to meet those conditions.
