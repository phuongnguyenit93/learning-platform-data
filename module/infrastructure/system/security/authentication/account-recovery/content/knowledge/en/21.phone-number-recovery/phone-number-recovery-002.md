# Proving control of a new phone number during account recovery

## 1. Receiving a code on a new number is not enough to recover an account

In the **Phone Number Recovery** chapter, **New phone number proof** is evidence showing that a requester can complete a challenge sent to a new phone number within a specific context. This proof helps prevent binding the wrong number, but it is only one part of the recovery decision.

Within the scope of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, a user may lose their password, MFA, passkey, or authentication device while also losing access to their old number. A number replacement flow must verify authority over the account, verify the new number, resist abuse, and handle related recovery grants or sessions.

Suppose Mai is recovering account A. A requester proposes a new number N and enters the correct SMS code sent to N. If the system relies solely on this step to hand over account A, anyone with their own phone number could choose it as the destination to receive the code and gain access to A.

Therefore, two conclusions must be separated:

- **Account recovery authority:** the requester has provided accepted evidence for account A and the action under consideration.
- **Control of the new number:** the requester has completed a challenge for the exact number N, exact transaction, within the allowed lifetime.

Only when both conclusions are simultaneously valid—along with current risk and state conditions—does the system consider activating the new number. Entering the correct OTP does not automatically complete password, MFA, or passkey recovery steps.

The states, data structures, and pseudocode in this lesson are reference designs. Expirations and attempt limits in examples must be re-selected according to the product's risk profile.

## 2. What does phone number evidence actually tell us?

### 2.1. Distinguishing observation levels

| Observation | What can be concluded | What cannot yet be concluded |
|---|---|---|
| Number string is valid per format rules | Data has a format supported by the system | Number is active or belongs to the requester |
| Lookup indicates line type or carrier | Provides information on deliverability per the lookup source | Requester controls the number or owns the account |
| Provider accepts the SMS send request | A delivery request has been accepted | Code reached the right person or was entered correctly |
| Successful delivery report received | Infrastructure reported a delivery outcome | Recipient's identity is verified or they consent to the number change |
| Correct code for a valid challenge | Evidence of access to the code-receiving channel in that context | Subject has account recovery authority or long-term ownership of the number |
| New number activated via valid transaction | Number holds the roles explicitly granted by the server | All other methods and sessions have been safely handled |

Do not collapse these levels into a single `phoneVerified = true` flag set immediately after the SMS send API returns success.

### 2.2. Do not equate number, SIM, device, and person

A number can be received on multiple devices, forwarded elsewhere, shared within a family, or reassigned after some time. Someone reading an SMS might also hold a hijacked SIM or a synced messaging session.

Therefore, entering the correct code does not by itself prove the requester is physically in front of a specific device, is the named subscriber on the carrier contract, or originally created the account. If the product requires any of those conclusions, corresponding evidence and policies must exist.

### 2.3. Verifying a contact number and binding an authentication method have different scopes

A phone number may be used only for contact, receiving alerts, password recovery, or receiving login authentication codes. These roles must be modeled separately.

Contact number verification results must not automatically enable SMS MFA, become a password reset destination, or be used to remove a passkey. Each role has its own grant conditions, notifications, and revocation rules.

NIST SP 800-63B-4 categorizes out-of-band authentication over the PSTN as restricted; when a number is used for authentication, setting or changing a registered number is considered binding a new authenticator. NIST recommends considering risk signals such as SIM changes, device changes, or number porting. [NIST — Authentication using the PSTN](https://pages.nist.gov/800-63-4/sp800-63b.html#pstn).

This does not mean a single OTP satisfies all requirements of an authentication assurance level. Evaluating the entire flow must consider recovery authority, method binding, and remaining factors.

## 3. Risks to design for

| Risk | How the flow can be exploited | Key control point |
|---|---|---|
| Outsider chooses their own number for victim's account | Correct OTP but wrong account owner | Independent account evidence before granting number replacement authority |
| Browser session hijacking | Using a live session to swap recovery channels | Re-verify appropriate authority, not just checking for a cookie |
| Unauthorized SIM swap or port-out | Codes routed to the person hijacking the number | Risk checks and evidence independent of the disputed number |
| Social engineering user to read the code | Code for attacker's transaction provided by victim | Clear context, transaction binding, prefer stronger methods when needed |
| Brute-forcing codes | Guessing short OTPs within validity window | Atomic attempt limits across multiple scopes |
| Resending to get more guesses | Each new code resets the counter to zero | Total budget does not reset on resend |
| Swapping target number after verification | Using proof of N to activate M | Proof bound to normalized number and candidate revision |
| Mass SMS or voice call sending | Harassment and cost generation | Send budgets, destination limits, and cost controls |
| Forged client callback or response | Self-asserting that challenge was approved | Verify outcomes via authoritative server-side source |
| Reassigned number | Current holder gains previous owner's privileges | Do not use the number as sole historical proof |

A low risk signal is not proof of identity. Failing to detect a SIM swap also does not prove the SIM has not been hijacked, as data coverage and latency may vary.

## 4. Establishing replacement authority before considering activation

### 4.1. When a registered method remains

If the user still has an appropriate method bound to the account, it can be used to re-verify authority for the change. The level of proof must be commensurate with the impact of changing the channel.

OWASP recommends protecting MFA factor changes via re-authentication with an existing factor, risk checks, and out-of-band notification; an active session may already be compromised and is insufficient as the sole basis. [OWASP — Changing MFA factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

In an illustrative design, a context granted replacement authority can be bound to:

```text
account_id
recovery_transaction_id
allowed_action = REPLACE_RECOVERY_PHONE
authority_evidence_reference
authority_expires_at
expected_account_security_version
```

The account identifier comes from the verified context, never derived from the new number the user just entered.

### 4.2. When both the old number and other methods are lost

If the user can no longer access the old number, always requiring a code at that number will deadlock recovery. However, waiving the old code does not mean transferring decision authority to an unattached new number.

The system needs defined alternative paths, such as combining issued recovery codes, an independent still-safe method, or an identity verification process suited to the account. A public attribute such as date of birth or the new phone number cannot substitute for that evidence.

If evidence is still insufficient, continue verification, escalate for review, or deny completion. Support staff must likewise never see a requester receive a new SMS and mark the entire account as recovered.

### 4.3. Do not create an evidence loop

A dangerous loop looks like:

```text
Enter new number -> receive OTP -> mark as account owner
-> use that newly created status to grant number replacement authority.
```

A proper design requires a source of authority over the account that is not generated solely from controlling the new number. Account evidence and new-number evidence may be collected in different orders, but the outcome of one step must never be used as a fabricated justification for the missing requirement of the other.

## 5. Normalization and determining deliverability

### 5.1. Target number must have explicit country context

The UI should require or confirm a country code when needed and let the user double-check the target number before sending. Never silently infer country from IP and treat it as definitive phone number context.

Canonical international format such as E.164 can be stored for routing and comparison while keeping necessary display data per policy. Do not apply blanket rules like stripping all leading zeros or always converting `00` to `+` without considering numbering plans.

The libphonenumber documentation distinguishes format validation from determining who a number is assigned to and whether it is reachable. A valid result from the library does not replace code-delivery verification. [Google libphonenumber — What does valid mean?](https://github.com/google/libphonenumber/blob/master/FAQ.md#what_is_valid).

A parsing library may accept looser input than application policy allows. Therefore, the system should define accepted input forms and clearly display the parsed result, avoiding silently rewriting a string into a different number without the user noticing.

### 5.2. SMS or voice capability must be evaluated separately

A validly formatted number may not be able to receive SMS over supported channels. Line type, country, routing, and provider capability inform the send decision, not proof of number control.

Do not assume mobile, landline, or VoIP numbers are always safe or always invalid. The product needs policies based on purpose and risk; restricted cases must offer appropriate alternative guidance if supported by the product.

### 5.3. Number collision with another account must not switch subjects

If the identity model requires unique numbers, check and resolve collisions at the authoritative data store. Receiving a valid OTP does not permit taking over a number validly bound to another account or merging data between two accounts.

If the product allows sharing contact numbers, the recovery endpoint must not infer a single target account solely from that number. Evidence must continue pointing to the already-identified account and transaction.

Do not disclose names, sign-in methods, or security statuses of another account when informing the user that a number cannot yet be used.

## 6. Challenges must be bound to the exact number and transaction

### 6.1. Reference data model

```text
new_phone_challenge:
  challenge_id
  account_id
  recovery_transaction_id
  purpose = PROVE_NEW_RECOVERY_PHONE
  identity_scope
  protected_normalized_phone
  candidate_version
  delivery_channel
  generation
  expected_account_security_version
  verifier_or_provider_reference
  verifier_key_version if self-managing verifier
  issued_at
  expires_at
  attempts_used
  state
  verified_at
```

The normalized number is sensitive data that must be protected appropriately. `challenge_id` should be unpredictable, yet it is not by itself proof of recovery authority. The API must still verify that the caller is authorized to continue the associated transaction.

`candidate_version` changes when the candidate phone number changes. `generation` distinguishes challenge issuances or replacement codes per policy. Both fields prevent a valid code from an old state from being used in a new state.

### 6.2. Do not accept an arbitrary target number at code verification

A verification request may carry `challenge_id` and the user-entered code. The server retrieves the target number, account, purpose, and provider from the bound challenge record.

Do not allow the browser to submit the triple `accountId`, `phone`, `verified=true` and trust it as evidence. Nor should you call a generic check API on a client-supplied number and use the result to update an account different from the one that created the challenge.

If the user edits the number, create or update the candidate via a valid transaction, invalidate the corresponding old proof, and run a challenge for the new number. Changing formatting while preserving the same normalized number may be a display adjustment; this must be determined by the same server-side normalization policy.

### 6.3. Do not mix purposes

A new-number verification code must not be accepted at endpoints for sign-in, password reset, payment confirmation, or MFA removal. Those operations have separate authorization policies and contexts.

Similarly, a code from a new registration flow or another account must not be used to prove the number for the current recovery transaction merely because the number string matches.

## 7. Challenge lifecycle and delivery lifecycle

### 7.1. Separating security state from SMS state

A challenge can be modeled as follows:

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> VERIFIED: Code matches and all conditions still valid
    ISSUED --> EXPIRED: Past expiration
    ISSUED --> ATTEMPTS_EXHAUSTED: Attempt budget spent
    ISSUED --> SUPERSEDED: Replacement generation issued or candidate changed
    ISSUED --> CANCELLED: Transaction cancelled
    VERIFIED --> PROOF_CONSUMED: Proof used to complete exact action
    VERIFIED --> PROOF_INVALIDATED: Freshness expired or security state changed
```

This is a reference model for a self-managed challenge design. An external verification service may have different states; the application still needs a clear mapping to internal authority.

Delivery state is stored separately, such as `QUEUED`, `PROVIDER_ACCEPTED`, `DELIVERED_REPORTED`, or `FAILED`. There is no transition from `DELIVERED_REPORTED` to `VERIFIED` merely because a callback reports the SMS arrived.

### 7.2. Expiration is checked at the authoritative decision

`expires_at` is set when issuing the challenge per policy, and must not restart when a worker retries sending or the user reloads the page. Client-side timers only aid UX; the server must enforce expiration at the moment success is recorded.

If a code arrives after expiration, the system rejects it even if the user just received the message. Never let a late callback extend a code's usability window.

When a waiting period remains before activating the new number, the verified proof also needs a freshness limit. If the wait is longer than the proof's accepted freshness, require re-verification or apply the corresponding policy rather than keeping a verification flag valid indefinitely.

### 7.3. Verified does not mean activated

After entering the correct code, an internal proof record can be created:

```text
new_phone_proof:
  proof_id
  challenge_id
  account_id
  recovery_transaction_id
  candidate_version
  verified_phone_reference
  verified_at
  valid_until
  allowed_use = ACTIVATE_THIS_PHONE_FOR_THIS_TRANSACTION
  consumed_at
```

Proofs should be held server-side or have an equivalent state-checking mechanism. A self-asserted flag from a mobile app or a token with a valid signature does not substitute for checking whether the transaction was cancelled, the candidate changed, or the security version incremented.

## 8. Designing OTPs that resist guessing and reuse

### 8.1. Choosing codes and limits together

Codes must be generated using a cryptographically appropriate random source, preserve leading zeros, and avoid patterns based on time, phone number, or account ID. Never use fixed codes for real users for support convenience.

An illustrative example picks a six-digit code, a five-minute lifetime, and at most five wrong attempts within a controlled window. This is a configuration to explain the mechanism, not a configuration guaranteed safe for every product.

With a code uniformly distributed across one million values and at most five distinct guesses, the probability of guessing right in one attempt window is approximately:

```text
P ≈ 5 / 1,000,000 = 0.000005 = 0.0005%
```

A small per-window figure can still create risk when multiplied across many accounts, devices, or code issuances. Increasing length does not replace attempt limits; shortening expiration does not prevent high-volume parallel guessing.

### 8.2. Attempt limits must hold under concurrency

Two concurrent verification requests must not both read `attempts_used=4` and both get to try as the fifth attempt. Reserving attempt budget, incrementing the counter, and deciding success require atomic operations or an equivalent mechanism.

Beyond per-challenge limits, budgets are needed at the transaction, account, or recovery-context scope and across other anti-abuse dimensions. Resending a code, changing the target number, or creating a new `challenge_id` must not erase all prior failed attempt history.

NIST requires in out-of-band authentication flows that generating a new secret must not reset the failure counter. In designing new-number proof, maintaining the total budget management principle prevents bypassing limits via resend. [NIST — Out-of-band verifiers](https://pages.nist.gov/800-63-4/sp800-63b.html#out-of-band-verifiers).

A common implementation bug is incrementing the counter inside a transaction and then throwing an exception that rolls back all changes. Every failed entry then leaves no counting trace. Rejection responses must be returned after the necessary failure state has been durably persisted, or the budget must be managed atomically via another suitable mechanism.

### 8.3. Do not store or log plaintext OTPs long-term

Short OTPs have a small value space; ordinary hashing alone does not make them hard to brute-force offline like a long secret. OWASP explicitly notes this limitation and recommends treating OTPs as secrets with restricted exposure. [OWASP — Hashing OTPs](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#hashing-otps).

In a self-managed design, one option is storing an HMAC verifier with a secret key managed separately from the challenge store. Input data can bind the code to its purpose and transaction:

```text
verifier = HMAC(
    protected_key,
    encodeUnambiguously(
        purpose, account_id, recovery_transaction_id,
        challenge_id, candidate_version, generation, otp
    )
)
```

`encodeUnambiguously` needs structured encoding that avoids concatenation collisions where two distinct tuples produce the same representation. Compare verifiers using an operation appropriate for secret data; manage key versions so unexpired challenges are handled consistently during key rotation.

This approach reduces the ability to brute-force codes solely from a database copy while the key remains protected. It does not replace online attempt limits and does not protect the system if both the application and the key have been compromised.

### 8.4. Resending must have specific semantics

In the illustrative design, an authorized resend issues a new generation and invalidates the old code. The UI must clearly state to use only the latest code; a delayed old code must not revive the superseded generation.

A managed verification service may reuse the same code within a verification session per its policy. When integrating, the application must understand this behavior rather than assuming every send call produces a new code. Whether the code changes or not, total attempt budgets, account authority, and transaction deadlines must not reset automatically.

## 9. Pseudocode for issuing, verifying, and activating

### 9.1. Issuing a challenge for the new number

```text
issueNewPhoneChallenge(recoveryContext, proposedPhone, idempotencyKey):
    accountId = recoveryContext.boundAccountId
    candidate = parsePhoneUsingExplicitRegionAndPolicy(proposedPhone)

    transaction:
        account, recovery = lockAccountAndRecoveryInSharedOrder(accountId)
        requireCurrentAuthorityToReplacePhone(recoveryContext, account, recovery)
        enforceCandidateAndNumberConflictPolicy(candidate, recovery)
        enforceAtomicSendAndCandidateBudgets(account, recovery, candidate)

        request = loadOrCreateBoundIdempotentRequest(
            accountId, recovery.id, candidate, idempotencyKey
        )
        rejectSameKeyWithDifferentMeaning(request)
        returnRecordedNonSecretOutcomeIfAuthorizedRetry(request)

        advanceCandidateOrChallengeGenerationAsRequired(recovery, candidate)
        invalidateSupersededChallengesAndProofs(recovery)
        otp = generateSecureRandomDecimalCode()
        challenge = createBoundChallengeWithVerifierAndFixedExpiry(
            account, recovery, candidate, otp
        )
        enqueueProtectedDeliveryPayloadOnce(challenge, candidate, otp)

    return challengeIdAndNonSecretNextStep
```

OTPs must not be returned in the API response. Budget checks must hold across retries and concurrent requests, not merely as in-memory counters within a single process.

The pseudocode chooses to check account authority before sending to curb abuse. If a product permits collecting number proof first, it must still limit deliveries and must not grant account modification authority from that step alone.

### 9.2. Checking the code in a self-managed design

```text
verifyNewPhoneCode(recoveryContext, challengeId, submittedCode):
    transaction:
        account, recovery, challenge = lockBoundRecordsInSharedOrder(challengeId)
        requireContextBoundToAccountAndRecovery(recoveryContext, account, recovery)
        requireCurrentAuthorityAndExpectedSecurityVersion(account, recovery)
        requirePurposeStateCandidateAndGenerationMatch(challenge, recovery)
        requireNotExpiredAtAuthoritativeDecisionTime(challenge)
        reserveAtomicAttemptBudget(account, recovery, challenge)

        if not verifierMatches(challenge, submittedCode):
            persistFailedAttemptAndPossibleChallengeExhaustion(challenge)
            outcome = REJECTED
        else:
            markChallengeVerifiedAndInvalidateOtp(challenge)
            proof = createOneBoundPhoneProof(challenge, recovery)
            outcome = PHONE_PROVED_FOR_THIS_TRANSACTION

    return outcomeWithoutOtpOrFullAccountSession
```

`REJECTED` in the example is an outcome returned after the transaction persists the counter, not an exception that rolls back that very counter. Protection against forged requests and access authorization must still match the session or bearer credential mechanism in use.

If two requests carrying the same valid code arrive concurrently, only one transitions from unused to verified. The other request may receive an appropriate notice of the already-recorded outcome if authorized, without creating an additional proof or session.

### 9.3. Activating only when all proofs remain valid together

```text
activateNewRecoveryPhone(recoveryContext, recoveryId):
    transaction:
        account, recovery, proof, slots = lockUsingSharedGlobalOrder(recoveryId)
        requireCurrentAuthorityToReplacePhone(recoveryContext, account, recovery)
        requireProofForExactAccountTransactionCandidateAndPurpose(proof, recovery)
        requireUnusedFreshProofAndExpectedSecurityVersion(proof, account)
        requireNumberAllocationRiskAndScheduleConditions(recovery, slots)

        oldChannel = snapshotOldPhoneChannel(account)
        activateOnlyAuthorizedNewPhoneRoles(account, recovery)
        revokeSupersededPhoneRecoveryAuthority(account, oldChannel)
        invalidateOldChallengesAndOtherPendingPhoneChanges(account)
        consumeProofAndAdvanceAccountSecurityVersion(proof, account)
        applyRequiredSessionAndRecoveryGrantPolicy(account, recovery)
        markRecoveryPhoneChangeCommitted(recovery)
        appendAuditAndNotificationOutboxOnce(oldChannel, recovery)
```

Effective updates must have a clearly designed consistency boundary. Never remove the old number first only to discover the new number collides, the proof expired, or the transaction cannot complete.

If the old number is marked compromised and needs immediate privilege suspension, that is a separate incident-response decision with its own evidence and policy. It should not be an accidental side effect of a failed new-number verification.

## 10. Boundary with SMS or verification services

### 10.1. Self-managing OTPs vs. managed verification services are two implementation approaches

| Implementation approach | What the system must clearly take responsibility for |
|---|---|
| Self-generate OTP, use provider for delivery | Generating and storing verifier, expiration, attempts, single-use, delivery, and internal proof |
| Use a managed OTP verification service | Binding provider verification session to account and candidate, server-side outcome checking, internal proof lifetime, and activation authority |

Hiring a verification service does not outsource responsibility for deciding who may recover an account. The provider may know a code was valid for a number, but it does not know what evidence authorizes replacing the internal account's number.

For example, Twilio's Verification Check API returns verification statuses such as `pending`, `approved`, or `expired`. This is a verification outcome within that service, which the application must verify and bind to the exact internal transaction. [Twilio — Verification Check](https://www.twilio.com/docs/verify/api/verification-check).

### 10.2. Do not accept client-asserted success

The server must use the service reference, provider account, destination, and context stored when creating the challenge to verify the outcome. Do not let the client send a transaction ID approved elsewhere and apply it to the current number or account.

Callbacks may only be used after verifying authenticity per the provider's protocol, deduplicating, and binding to the exact event. A delivery callback is not a code verification callback.

If the external result succeeded but recording the internal proof failed or the response was lost, reconciliation and retry per supported semantics are required. Never assume a subsequent lookup error means success, nor grant authority merely because a code was previously sent.

### 10.3. Code delivery payloads are also secrets

If an outbox or queue holds SMS content to send post-commit, the payload may contain a plaintext OTP. It must be encrypted or protected accordingly, with restricted access and retention; never put that body in routine operational logs.

Storing only a one-way verifier makes it impossible to reconstruct the plaintext OTP to resend the same payload. The system must choose between short-lived protected payload storage or issuing a new challenge per policy, rather than storing plaintext secrets long-term for retry convenience.

Workers must check whether the challenge is still eligible to send before each attempt. An in-flight send through a provider may arrive after being superseded; the server must still reject old codes. Delivery retries must not extend code expiration or increment generation on their own.

## 11. Preventing guessing, mass messaging, and cost abuse

### 11.1. Separating budgets

At minimum, distinguish:

- Number of challenge issuances or resends.
- Actual SMS and voice call sends.
- Code attempts per challenge and per recovery context.
- Candidate phone number changes within a window.
- Total cost or delivery volume per operational scope.

A user might resend due to a slow network without entering a wrong code. Conversely, an adversary might guess many codes without sending additional SMS messages. A single shared counter cannot accurately express both issues.

OWASP API Security identifies third-party API costs such as SMS and voice calls as a resource class vulnerable to abuse when appropriate limits are missing. [OWASP API4 — Unrestricted resource consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/).

### 11.2. Multi-dimensional limits and paths for legitimate users

Limits can combine target account, transaction, normalized recipient number, device, network source, target region, and service-wide caps. Rate-limiting by IP alone fails against distributed sources; limiting solely by phone number can be abused to exhaust someone else's budget.

Apply resend cooldowns and backoffs appropriate to behavior. A disabled resend button in the UI is only a UX layer; the server must enforce limits. Twilio documentation also recommends smart retry spacing to reduce duplicate messages, API throttling, and unnecessary costs. [Twilio — Smart retry logic](https://www.twilio.com/docs/verify/developer-best-practices#use-smart-retry-logic-for-delivering-otps).

Do not let an arbitrary public request permanently lock a victim's account due to "exhausted new-number attempts." Restrictions must have defined scope, duration, and an independent verification path for the account owner to proceed per policy.

### 11.3. Fallbacks must not create unlimited budgets

Falling back from SMS to voice calls must have explicit conditions and share corresponding send, attempt, and cost budgets. Do not automatically place continuous calls simply because an SMS lacks a delivery report.

Switching providers, delivery channels, or network regions must not erase transaction counters. If each provider independently permits five more attempts and the application lacks an overall limit, combining multiple services can weaken the original policy.

## 12. SIM swap, porting risks, and auxiliary evidence

### 12.1. Using signals to decide what extra checks are needed

Some products can obtain information about recent SIM swaps, number porting, line types, or number tenure. When permitted to collect and use, these data points can serve as risk inputs.

| Situation | Reference decision direction |
|---|---|
| Strong account evidence, new number receives code, no suspicious signals | Proceed if all other conditions hold |
| Recent SIM swap or port alongside multiple factor changes | Require independent evidence, bounded delay, or review |
| Unable to query carrier data | Treat as missing signal, do not interpret as zero risk |
| New number fails to receive codes via permitted channels | Do not mark as proved; offer another policy-supported path |
| User has a valid new number but account is unverified | Keep result only within permitted scope; do not activate replacement |

These directions are design options, not a requirement that every legitimate SIM replacement must be rejected. Risk signals need known provenance, freshness, and handling rules when erroneous or missing.

### 12.2. Two codes on the same number do not create two independent proofs

An SMS and a voice call to the same number can both be affected by forwarding or number hijacking. Receiving both codes does not prove two independent factors.

Similarly, a mobile app automatically reading an SMS does not turn that code into cryptographic device-key proof. If verifying a registered device or a passkey is needed, use that method's verification mechanism.

### 12.3. Waiting time does not substitute for identity

A waiting period before a new number gains recovery privileges can provide an opportunity to spot suspicious changes. It does not make an evidence-deficient request valid merely because nobody objected.

Delay expiration, proof freshness, and replacement authority must be re-checked at commit time. If new signals indicate account compromise, the decision must reflect the current state.

## 13. Activating the new number and handling old privileges

### 13.1. Grant only the authorized roles

One outcome might be allowing the new number to receive alerts, while not yet permitting reset tokens or login codes. UI and data models must express these roles accurately.

If the flow also replaces SMS MFA, an appropriate factor-binding action is required; do not automatically mark a verified contact number as a replacement for all MFA. Lost passkeys or backup codes must still be handled within their separate scopes.

### 13.2. Old recovery privileges must be effectively revoked

After the old number is removed from the recovery role, grants, OTPs, or challenges already issued for that role must be invalidated per policy. An unexpired code must not retain authority merely because a validator omits checking the channel version.

Sign-in sessions and refresh tokens must be handled according to the risk level of the recovery event. Changing a number in a profile does not automatically revoke them. When a transaction shows signs of takeover, control the sessions and methods an adversary might still hold.

### 13.3. Notify via appropriate channels

Completion notifications must be generated from committed events, accurately state which privileges the new number has, and include incident reporting instructions. Use an independent channel still permitted by policy rather than notifying only the newly added number.

The old number may be lost or belong to someone else. Do not send the full new number, identity evidence details, or recovery secrets to it. Warning about a change does not restore authentication privileges to the old number.

If an OTP submission fails, never report that the account successfully changed its number, signed out all sessions, or removed MFA. Security effects must originate from an authoritative decision, not from a screen or message-sending callback.

## 14. SMS content and verification experience

### 14.1. Accurately describe what the user is confirming

Illustrative message content:

```text
{{product_name}}: Code {{otp}} to verify your new phone number for your
active recovery request. Expires at {{expires_at_with_timezone}}.
Do not share this code with anyone. If you did not request this, ignore
this message and open the official app to check.
```

Templates should be adapted to language, length, and actual delivery capabilities. Never take product names or action URLs from arbitrary requester input. Never send passwords, backup codes, or identity case details alongside the code.

Content should avoid calling it a "login code" when the purpose is proving a new number. Never ask users to read codes to support staff. Warnings not to share codes help spot phishing, but do not stop ongoing code forwarding.

### 14.2. Allow verifying the number and correcting mistakes safely

Before sending, let an authorized user see enough of the number they just entered to catch typos, formatted appropriately for the usage environment. Afterward it can be partially masked in status views, though not masked so heavily that the user cannot tell where the code is going.

If the user edits the number, the UI must revert to an unverified state for the new candidate. A green checkmark from the previous number must not persist after editing the value.

When a code is wrong, expired, or superseded, guide the next step without disclosing another account's information. Public pages must not confirm whether an entered number already exists in the system solely through differing messages or status codes.

### 14.3. Do not request permissions beyond what is needed

The flow can support entering or autofilling codes through platform-permitted capabilities. There is no default need to request permissions to read all SMS messages, contacts, or call history to prove the user received a specific code.

Behavior analytics, session replay, and error reporting tools must also strip OTP fields, recovery tokens, and full numbers when unnecessary. Hiding a code in the UI does not help if an analytics SDK still captures that value.

## 15. Operational observability and audit trails

A safe record may include challenge ID, transaction, internal account ID, purpose, candidate version, generation, timestamp, attempt count, and outcome. Access to view full numbers or identity evidence must be restricted separately.

Never write plaintext OTPs, exploitable verifiers, session tokens, or SMS bodies to routine logs. Also avoid using phone numbers or account IDs as high-cardinality metric labels.

Metrics should distinguish:

- Latency from challenge issuance to first send attempt.
- Provider acceptance rate and reported delivery outcomes.
- Correct entry rate, expired codes, exhausted budgets, and superseded codes.
- Counts of fallbacks, retries, candidate switches, and risk decisions.
- Delivery costs, mass-sending indicators, and exception handling duration.

A high delivery rate with a low verification rate may indicate delayed codes, mistyped numbers, or UI bugs. A high verification rate also does not by itself prove accounts were recovered by the right people. Separately observe authorization decisions and post-change incidents.

Challenge data, proofs, delivery payloads, and carrier info need purpose-bound retention periods. Do not store a history of phone numbers and plaintext OTPs indefinitely just to assist future investigations.

## 16. End-to-end scenario: lost old number and MFA device

Mai lost her old phone, can no longer receive SMS at number P, and cannot use the authenticator app on that device. Mai still has independent evidence accepted by account A's recovery policy.

1. The system verifies Mai's authority over A and creates a restricted recovery context for the number replacement action. New number N has no privileges at this step.
2. Mai enters N with explicit country context. The server normalizes it, checks deliverability, and handles collisions per the identity model, without looking up the target account by N.
3. Challenge C1 is created for A, transaction T, N, and candidate version V1. The OTP is sent via a protected payload with a fixed expiration and attempt budget.
4. The first SMS arrives slowly. Mai requests a resend when allowed; per the example policy, C2 supersedes C1. T's total attempt count does not reset to zero.
5. Mai enters C1's code when it finally arrives. The server rejects it because the generation was superseded, without extending C1's expiration or making C1 valid again.
6. Mai enters C2's correct code. The system records a proof for N in T, without issuing a full session or marking SMS MFA replaced yet.
7. A new signal indicates risk review is needed. The transaction waits per policy; if the proof loses freshness before continuation is allowed, Mai must prove N again.
8. When all current proofs simultaneously meet conditions, the transaction activates N's exact recovery role, revokes privileges via P per policy, handles grants and sessions, and records a completion notification.
9. Re-enrolling lost MFA methods is performed under separate authority and conditions. An OTP at N must not be used to declare passkeys or all other methods recovered.

If an adversary controls only N without Mai's account evidence, the flow must stop before activation. If the adversary holds an old valid code, challenge bindings and current state must render that code powerless.

## 17. Behavioral criteria for implementers to verify

| Scenario | Expected behavior |
|---|---|
| Only new number and correct code | Does not automatically gain account recovery authority |
| Only an active browser session | Not inherently sufficient authority to change sensitive methods |
| User lost old number | Has a path via alternative evidence; does not force verification via the lost number in all cases |
| Library reports number valid | Does not mark code reception as proved |
| Provider reports sent or delivered | Does not transition challenge to verified |
| Valid code for different account, transaction, or purpose | Rejected |
| Target number changes after receiving code | Old proof does not activate the new number |
| Two verification requests run concurrently | Does not exceed budget or create two proofs from one challenge |
| Wrong entry ends transaction | Required failure counter is still persisted |
| Resend or provider switch | Does not create extra total attempt budget beyond policy |
| Old code arrives after new code | Does not revive the superseded generation |
| Code arrives after expiration | Rejected even if delivery just completed |
| Proof has valid signature but transaction was cancelled | Cannot be used to activate |
| Provider check succeeds for another session | Cannot be converted into proof for the current transaction |
| Forged or replayed callback | Does not grant authority or duplicate effects |
| Switching SMS to voice call on same number | Not automatically treated as two independent proofs |
| No SIM swap data available | Not interpreted as confirmation of absolute safety |
| Proof loses freshness while waiting | Applies re-verification or appropriate policy before commit |
| Number collides with another account | Does not overwrite, auto-merge, or leak that account's info |
| Activation fails | Does not leave old number removed outside an authorized security decision |
| Replacement completed | Channel privileges, old tokens, sessions, and notifications reflect actual effective state |
| Logs, queues, or analytics inspected | Does not expose OTPs or identifying data beyond necessary scope |

The rows above are design and verification criteria for an implemented system, not test results from a specific product.

The decision record must clearly specify which roles the new number receives, where account evidence originates, what data the challenge is bound to, how expirations and budgets are managed, who arbitrates concurrency, and what conditions invalidate proofs. A complete flow must explain why the right person has authority to change the right number for the right account, without turning receiving an SMS into account takeover authority.
