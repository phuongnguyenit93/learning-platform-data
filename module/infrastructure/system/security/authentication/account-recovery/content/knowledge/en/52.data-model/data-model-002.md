# Recovery Challenge Entity — Data Model for Account Recovery Challenges

## 1. A Challenge Represents a Specific Proof Requirement

A recovery challenge is the entity that records a challenge a recovery requester must satisfy within a defined context. For example: entering a code sent to a registered address or presenting a token from a recovery link.

This entity must help the server answer:

1. Which recovery request and account does the challenge belong to?
2. For what purpose is the evidence allowed to be used?
3. How does the server verify the evidence without storing secrets in an easily exposed form?
4. Is the challenge still within its validity window, within its attempt limit, and still the active challenge?
5. Has any transaction already successfully consumed this evidence?

A record containing only email, code, and expiresAt usually lacks necessary constraints. The same code could be mistakenly accepted for another request, failed attempt counters could suffer lost updates, and two servers could simultaneously confirm success.

OWASP recommends that recovery tokens or codes be generated from a secure random source, stored securely, have an expiration, and be single-use. The data model must make it possible to enforce those properties. See [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

The entity names, statuses, and SQL in this article represent an illustrative design option. The concrete schema section focuses on challenges using server-issued OTPs or URL tokens, not a complete schema for every form of identity verification.

## 2. Distinguishing Challenge from Request, Evidence, and Recovery Grant

| Component | Responsibility |
| --- | --- |
| Recovery request | Orchestrates a recovery journey, evidence requirements, and overall outcome |
| Recovery challenge | Manages a challenge issued for a specific proof requirement |
| Verification attempt | Records a single evidence submission and minimal processing outcome |
| Verified evidence | Records an accepted proof result, along with its origin and scope |
| Recovery grant | Grants scoped permission to perform the next action once eligible |

A request may require multiple challenges. A successful challenge only provides evidence within its own scope; obtaining one piece of evidence does not automatically allow skipping the remaining requirements.

~~~mermaid
erDiagram
    RECOVERY_REQUEST ||--o{ RECOVERY_CHALLENGE : contains
    RECOVERY_CHALLENGE ||--o{ VERIFICATION_ATTEMPT : receives
    RECOVERY_CHALLENGE ||--o| VERIFIED_EVIDENCE : produces
    RECOVERY_REQUEST ||--o{ RECOVERY_GRANT : authorizes
~~~

In the illustrative model, one challenge produces at most one accepted piece of evidence. The request is where the system decides whether the combination of evidence is sufficient to issue a grant.

Do not use a boolean "verified" flag on the account to replace this entire structure. That value does not explain who verified it, how, for which request, or at what time.

## 3. Core Field Groups

### Identity and Scope

| Field | Meaning |
| --- | --- |
| challengeId | Identifier containing no verification secret |
| tenantId | Tenant scope if the service is multi-tenant |
| requestId | Recovery request that owns the challenge |
| accountId | Server-determined target account |
| requirementKey | Evidence requirement within the request that the challenge satisfies |
| purpose | Recovery action under consideration |
| generation | Issuance sequence within the same request and requirement |

purpose can be RESET_PASSWORD, REPLACE_MFA, or REGISTER_PASSKEY. Specific values depend on business logic; they must be determined on the server.

Do not take accountId or purpose from a form and trust them as valid. The server must cross-check the request, eligibility to continue, and data ownership relationships. An unguessable UUID also does not replace access control.

### Evidence Mechanism and Channel

| Field | Meaning |
| --- | --- |
| proofType | Verification method, such as OTP or URL_TOKEN |
| destinationRef | Internal reference to the selected delivery destination |
| destinationVersion | Version of the contact information used when issuing the challenge |
| verifierMac | Value used to verify the secret in the illustrative HMAC design |
| verifierKeyId | Reference to the server-side key version |
| policyVersion | Policy used when issuing the challenge |

Referencing the delivery destination avoids copying the full email or phone number into every record. It also helps detect when the address has changed after the challenge was issued.

Changing contact information can render an old challenge unsuitable. Policy must define when to revoke or re-verify; the fact that a record still points to an address does not prove that address is still safe.

### Lifecycle and Limits

| Field | Meaning |
| --- | --- |
| state | Stored state of the challenge |
| failedAttempts | Number of failed verification attempts recorded |
| maxFailedAttempts | Failed-attempt threshold of the challenge |
| createdAt, issuedAt | Creation time and start of validity |
| expiresAt | Deadline by which evidence may be accepted |
| resolvedAt | Time when the challenge ended via consumption, locking, or revocation |
| consumedAt | Time when the evidence was accepted and consumed |
| rowVersion | Record version if update reconciliation is needed |

Failed-attempt limits and expirations must be determined by server-side policy. Do not let the client submit arbitrary maxFailedAttempts or expiresAt values.

policyVersion serves to explain configuration provenance; it does not permit continuing to use an old policy that was revoked for security reasons.

## 4. Storing a Verifier Instead of the Secret

Short OTP codes and long random tokens have different properties.

Tokens with sufficient entropy can be verified via a hash value with an appropriate design. Short OTPs have a small search space: a six-digit code has only one million possibilities. OWASP explicitly points out that hashing OTPs does not provide strong offline brute-force resistance like password hashing does. See [Hashing OTPs](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#hashing-otps).

One option for service-issued OTPs and tokens is storing an HMAC-SHA-256 of the secret bound to its context. The HMAC key is managed outside the database storing challenges.

~~~text
verifierMac = HMAC-SHA-256(
    key = keyStore[verifierKeyId],
    message = encodeLengthPrefixed(
        "account-recovery/challenge/v1",
        tenantId,
        requestId,
        accountId,
        challengeId,
        requirementKey,
        purpose,
        proofType,
        generation,
        destinationRef,
        destinationVersion,
        policyVersion,
        secret
    )
)
~~~

This is an illustrative design, not a requirement to use the exact same format in every system. The encoding must have unambiguous ordering, data types, and field boundaries; do not concatenate strings arbitrarily such that two different sets of values produce the same input string.

Fields included in the MAC must remain immutable over the challenge's lifecycle. If the purpose, destination, or verification context changes, issue a new challenge instead of mutating those fields in place.

HMAC helps limit offline OTP guessing when only the database is compromised and the key remains protected. It does not prevent online guessing via the API, does not protect when both the key and data are compromised, and does not make an OTP delivery channel phishing-resistant.

verifierKeyId must be stored to locate the right key during verification. Do not store the HMAC key itself next to verifierMac. Key rotation plans must account for still-valid challenges; if a key is compromised, related challenges may need to be revoked rather than continuing to be accepted.

The raw secret only appears at points necessary for issuance, delivery, and verification; the challenge table does not store the raw value. Do not put OTPs or URL tokens into logs, exceptions, tracing, or analytics events.

Codes with leading zeros must be handled as strings according to the defined format. Do not convert "004812" into an integer and accidentally accept an alternate representation. If input normalization is supported, the rules must be explicit and consistent between issuance and verification.

Compare MAC values using an appropriate mechanism to avoid timing leaks. Access permissions, expiration, attempt limits, and request status must still be checked separately.

## 5. Choosing a Lifecycle Easy to Enforce as Single-Use

In this model, state has four stored values:

| State | Meaning |
| --- | --- |
| ISSUED | Issued, not yet terminal; still requires checking expiration and context |
| CONSUMED | Successfully verified and evidence consumed |
| LOCKED | Reached failed-attempt threshold; no longer allowed for verification via this challenge |
| REVOKED | Revoked, for example due to issuing a replacement version or cancelling the request |

Expiration is determined by expiresAt, without needing to wait for a background job to change state:

~~~text
canAttempt =
    state == ISSUED
    and issuedAt <= trustedNow
    and trustedNow < expiresAt
    and failedAttempts < maxFailedAttempts
    and requestIsActive
    and challengeIsCurrentForRequirement
    and contextMatches
~~~

An ISSUED record can still be expired. When displaying status or evaluating eligibility for use, state must be combined with time.

In this design, successful verification and secret consumption happen in the same state transition to CONSUMED. Do not create a gap of "VERIFIED but still reusable" before recording the evidence.

CONSUMED only states that the challenge has completed its proof duty. It does not mean the password has been changed, MFA has been replaced, or all old sessions have been revoked.

Terminal states must not transition back to ISSUED. If retrying is allowed by policy, issue a new challenge with a new identifier and generation.

## 6. Illustrative PostgreSQL Schema

~~~sql
CREATE TABLE recovery_challenge (
    challenge_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    request_id UUID NOT NULL,
    account_id UUID NOT NULL,
    requirement_key TEXT NOT NULL,
    generation INTEGER NOT NULL CHECK (generation > 0),

    purpose TEXT NOT NULL CHECK (
        purpose IN ('RESET_PASSWORD', 'REPLACE_MFA', 'REGISTER_PASSKEY')
    ),
    proof_type TEXT NOT NULL CHECK (
        proof_type IN ('OTP', 'URL_TOKEN')
    ),

    destination_ref UUID NOT NULL,
    destination_version BIGINT NOT NULL CHECK (destination_version > 0),
    policy_version TEXT NOT NULL,

    verifier_mac BYTEA NOT NULL CHECK (octet_length(verifier_mac) = 32),
    verifier_key_id TEXT NOT NULL,

    state TEXT NOT NULL DEFAULT 'ISSUED' CHECK (
        state IN ('ISSUED', 'CONSUMED', 'LOCKED', 'REVOKED')
    ),
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    max_failed_attempts INTEGER NOT NULL CHECK (max_failed_attempts > 0),

    created_at TIMESTAMPTZ NOT NULL,
    issued_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    resolved_at TIMESTAMPTZ,
    consumed_at TIMESTAMPTZ,
    row_version BIGINT NOT NULL DEFAULT 0 CHECK (row_version >= 0),

    CHECK (created_at <= issued_at),
    CHECK (issued_at < expires_at),
    CHECK (failed_attempts BETWEEN 0 AND max_failed_attempts),
    CHECK (resolved_at IS NULL OR resolved_at >= issued_at),
    CHECK (
        consumed_at IS NULL
        OR (consumed_at >= issued_at AND consumed_at < expires_at)
    ),
    CHECK (
        (state = 'ISSUED'
            AND resolved_at IS NULL AND consumed_at IS NULL)
        OR
        (state = 'CONSUMED'
            AND resolved_at IS NOT NULL
            AND consumed_at IS NOT NULL
            AND resolved_at = consumed_at)
        OR
        (state IN ('LOCKED', 'REVOKED')
            AND resolved_at IS NOT NULL AND consumed_at IS NULL)
    ),
    CHECK (
        (state = 'LOCKED' AND failed_attempts = max_failed_attempts)
        OR
        (state IN ('ISSUED', 'CONSUMED')
            AND failed_attempts < max_failed_attempts)
        OR
        state = 'REVOKED'
    ),

    UNIQUE (tenant_id, request_id, requirement_key, generation)
);

CREATE UNIQUE INDEX recovery_challenge_one_issued
    ON recovery_challenge (tenant_id, request_id, requirement_key)
    WHERE state = 'ISSUED';

CREATE INDEX recovery_challenge_request_lookup
    ON recovery_challenge (tenant_id, request_id, issued_at);

CREATE INDEX recovery_challenge_expiry_lookup
    ON recovery_challenge (expires_at)
    WHERE state = 'ISSUED';
~~~

The schema only presents the challenge table. When integrating, foreign keys to the actual request, account, and delivery destination models must be added; composite foreign keys or equivalent constraints must prevent pairing a request from one tenant with an account from another tenant.

Do not define a CHECK depending on the current time expecting the database to automatically invalidate records as the clock ticks. The CHECKs here only protect relationships between stored data; validity conditions must be evaluated when handling operations.

The single-ISSUED index applies to **one requirement within one request**, not the entire account. An expired ISSUED record still occupies the slot in the index. The re-issuance flow must revoke that record in the same transaction before inserting the replacement.

The schema does not use record deletion to represent consumption. Retaining terminal traces helps distinguish used, locked, and superseded records within the allowed data retention period.

## 7. Verify and Consume in the Same Transaction

Two verification requests can arrive concurrently at two servers. If both read "unused", both compare equal, and both write success, the single-use property is broken.

One approach is to lock the request first, then lock the challenge in a consistent order. Every related update path such as re-issuance, cancellation, and consumption must follow the same coordination protocol.

PostgreSQL describes SELECT FOR UPDATE as a mechanism that locks selected rows to prevent other transactions from modifying, deleting, or acquiring conflicting locks until the transaction ends. See [Row-Level Locks](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS).

Example query to lock the challenge, after locking the request:

~~~sql
SELECT *
FROM recovery_challenge
WHERE tenant_id = :tenant_id
  AND request_id = :request_id
  AND challenge_id = :challenge_id
FOR UPDATE;
~~~

Parameters must come from a server-verified context. Do not simply look up a challenge by a user-entered code and then pick the account from the result.

A pseudocode flow:

~~~text
begin transaction

    request = lockRecoveryRequest(tenantId, requestId)
    challenge = lockChallenge(tenantId, requestId, challengeId)

    requireCallerCanUseThisRecoveryContext(request, callerContext)
    requireChallengeBelongsToRequestAndAccount(challenge, request)
    requireImmutableContextMatches(challenge, submittedContext)

    rejectIfRequestOrChallengeCannotBeUsed()

    candidateMac = calculateMacUsingStoredImmutableContext(
        challenge,
        submittedSecret
    )
    matches = constantTimeEquals(candidateMac, challenge.verifierMac)

    decisionTime = readCurrentDatabaseClock()

    if not eligibleAt(request, challenge, decisionTime):
        finishWithoutAcceptingProof()
        commit
        return rejectedResult

    if not matches:
        challenge.failedAttempts += 1
        challenge.rowVersion += 1

        if challenge.failedAttempts == challenge.maxFailedAttempts:
            challenge.state = LOCKED
            challenge.resolvedAt = decisionTime

        saveChallenge()
        recordFailedAttemptWithoutSecret()
        commit
        return rejectedResult

    consumeChallengeWithExpectedStateAndVersion(
        consumedAt = decisionTime,
        resolvedAt = decisionTime
    )
    insertVerifiedEvidenceWithUniqueChallengeReference()
    recordSuccessfulAttemptWithoutSecret()

commit
return acceptedEvidenceReference
~~~

eligibleAt must check expiration, start of validity, request state, attempt limits, current generation, and whether policy still permits continuing. This check occurs after acquiring locks, not only in a pre-transaction read step.

The evidence record must have a unique constraint for the challenge within the appropriate scope, such as tenantId and challengeId. Challenge consumption and evidence recording must commit together or roll back together. If the consumption update does not affect exactly one record, accepted evidence must not be recorded.

Operations in the example are kept short; sending emails, waiting for users, or calling long-running support workflows must not sit inside a transaction holding row locks. If multiple entities must be locked, ordering must be consistent across all processing paths with appropriate transaction error handling.

### Do Not Let Business Errors Lose the Failed-Attempt Counter

If failedAttempts is incremented and then an exception is thrown causing the transaction to roll back, the failed count may not be persisted. An attacker could keep trying even though the application believes it enforced a limit.

An "invalid proof" outcome must go through the branch that commits the counter update. Infrastructure errors causing a rollback are a different case and must be controlled by broader-layer limits.

In this model, failedAttempts only counts failed verification attempts on a challenge still eligible for attempts. A successful attempt does not increment this counter; submissions to an already terminal challenge do not turn it into a new challenge.

## 8. Expiration Needs a Trusted Decision Timestamp

Having expiresAt alone is not enough if the time used for checking is client-controlled or fetched too early.

For example, a transaction starts before the code expires but waits a long time for a lock. If the timestamp from the start of the transaction is reused, the system could accept evidence past the intended cutoff.

In PostgreSQL, now() and CURRENT_TIMESTAMP reflect the transaction start time, whereas clock_timestamp() returns the actual current time at the moment it is called. When checking after waiting for locks, an appropriate function and sampling point must be chosen. See [Current Date/Time](https://www.postgresql.org/docs/current/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT).

In the pseudocode above, decisionTime is read from the database clock after locking and right before state transitions. It is the decision timestamp used for time checks and resulting timestamps, not a value received from the client.

Expiration boundaries must be clearly defined. This article uses the condition:

~~~text
issuedAt <= decisionTime < expiresAt
~~~

When decisionTime equals expiresAt, evidence is no longer accepted. Decision time and commit time may differ; system documentation must clarify the meaning of consumedAt and not mistake it for a guarantee that all downstream work finished before expiresAt.

Background cleanup jobs help manage storage capacity, not serve as the barrier preventing expired tokens from being used. Even if background jobs lag, the verification path must still reject on time.

Do not read time from a potentially lagging replica or trust a cache still showing "ISSUED" to decide consumption. Decisions must go through the chosen strongly consistent update path.

## 9. Re-issuance Creates a New Challenge Under Clear Policy

There are two distinct concepts: retrying delivery of a message containing the same challenge, and issuing a new challenge.

In the "new challenge replaces old challenge" approach, the workflow can be:

1. Lock the request and confirm re-issuance is still permitted.
2. Identify the requirement to satisfy.
3. Mark the requirement's old ISSUED record as REVOKED.
4. Generate a new challengeId, secret, and generation.
5. Write the new verifier along with expiration, attempt limit, and context bindings.
6. Update the requirement's current challenge reference.
7. Commit the newly issued data and delivery job if using an appropriate queue mechanism.

Revocation and inserting the new record must happen in the same transaction. The single-ISSUED index is an additional guardrail; locking the request coordinates even when no prior challenge existed.

Do not replace the secret in place on the same challengeId and reset failedAttempts to zero. That approach makes it difficult to distinguish issuances, deliveries, and outcomes of late-arriving requests.

When two "send new code" requests arrive concurrently, do not allow both to create two active challenges for the same requirement. When verification races with re-issuance, the transaction acquiring the lock first determines the outcome; the subsequent transaction must re-check the updated state.

Per-challenge limits do not stop continuously issuing new challenges to obtain more guesses. Attempt budgets and re-issuance limits are needed per account, request, source, or appropriate scope. Broader counters must not automatically reset just because generation increments.

The "one current challenge" rule within one request also does not solve all parallel requests for the same account. Final authorization policy must consider other requests, account security version, and changes that have occurred.

## 10. Separate Delivery State from Verification State

An email or SMS provider accepting a message does not mean the account owner received, read, or presented valid evidence.

Delivery attempts should have their own records referencing challengeId:

| Delivery Data Group | Examples |
| --- | --- |
| Identity | deliveryId, challengeId, delivery channel |
| Attempt | attemptNumber, attemptedAt, nextRetryAt |
| Provider outcome | Accepted, transient failure, undeliverable |
| Reconciliation | Provider reference ID with appropriate access scope |

A delivery callback does not have permission to set the challenge to CONSUMED. It only updates delivery data according to the callback authentication mechanism.

If using a transactional outbox, saving the challenge and the delivery job can happen in the same database transaction. An outbox prevents losing jobs after commit, though it does not guarantee the recipient receives exactly one message.

An HMAC verifier does not allow reconstructing the secret for resending. If the dispatcher needs access to the secret after commit, a dedicated design is required, such as an encrypted payload with key management, access control, and a very limited retention window. The encrypted payload remains sensitive data and must not be logged or retained long-term like regular audit records.

In that case, the raw secret only appears where decryption is needed for delivery; the challenge table still stores only the verifier. Do not use retry needs as a reason to store plaintext OTPs long-term.

The dispatcher must also handle stale jobs. If a challenge was superseded or expired, delivery policy must prevent or appropriately handle late messages. Do not automatically switch the recipient to a different challenge simply because an old job is being retried.

## 11. Retries After Success Must Not Create Extra Grants

A common scenario:

1. Server consumes the challenge and records evidence successfully.
2. Transaction commits.
3. Connection drops before the client receives the response.
4. Client retries the same operation.

The challenge is now CONSUMED. Do not verify the secret a second time and create new evidence or a new grant.

If idempotency is supported, the idempotency key must be bound to the exact person or context authorized to continue, the request, and the operation type. The result record must be coordinated with the consumption transaction so retries can receive the result they are permitted to see.

Knowing a challengeId or idempotency key does not implicitly grant permission to obtain a grant. Returning sensitive results must still verify caller authorization and validity limits.

If the same result cannot be safely recovered, provide a lookup or continuation flow designed for that transaction. Do not set state back to ISSUED to "fix" a network response failure.

Evidence records also need usage limits at the orchestration level. A consumed challenge producing one piece of evidence does not mean that evidence can be used across countless other requests.

## 12. Extending for Passkeys, TOTP, and Manual Verification

The schema above should not be extended by stuffing every type of secret into verifierMac.

| Evidence Type | Specialized Data of Concern |
| --- | --- |
| Server-issued OTP | Verifier, delivery destination, expiration, attempts, and generation |
| URL token | High-entropy token, usage scope, verifier, and single-use consumption |
| Passkey/WebAuthn | Protocol challenge, eligible credentials, origin, RP ID, and protocol verification outcome |
| Registered TOTP method | Authenticator reference, time window, and anti-replay state at the authenticator |
| Manual identity review | Evidence dossier reference, authoritative decision, and decision provenance |

For passkeys, having a matching challenge string is not enough to accept an assertion; full protocol and authenticator policy checks are still required.

For TOTP, the same code or time step must be prevented from being accepted across competing requests at the appropriate authenticator scope. A counter on an individual recovery challenge alone does not solve TOTP reuse across flows.

For manual support, staff must not flip a "verified" column without decision evidence, scope, and access control. Identity documents should reside in an appropriately protected storage system, not inside an arbitrary JSON field on the challenge.

A shared lifecycle portion and per-proofType detail tables can be used. Tightly constrained fields should have explicit types and rules; extension JSON must not become a place to overwrite purpose, accountId, state, or expiration while bypassing controls.

## 13. Stored Data and Published Data Are Two Separate Contracts

An API returning challenge status should not serialize the raw database entity.

A minimal response can include display status, necessary timestamps, and allowed actions presented within the established context. Do not return verifierMac, verifierKeyId, full delivery destination, risk policy details, or unnecessary internal identifiers.

Errors such as challenge not found, expired, or account mismatch must respond appropriately to avoid data enumeration. Internal classification can be more detailed than public messages.

Auditing should focus on issuance, failed attempts, locks, revocations, and consumption events, along with reference identifiers and timestamps. Do not log submittedSecret or the entire request body.

With the illustrative schema requiring verifierMac to be non-null, challenge deletion must follow designed retention policies and referential relationships. If metadata must be retained while removing the verifier earlier, a storage model and constraints must be designed for that case; do not simply assign NULL in violation of the schema.

Purging sensitive verification data and retaining minimal evidence for investigation are needs that must be coordinated. Do not keep every record, payload, and encrypted secret forever merely because they relate to security.

## 14. End-to-End Example: Replacing MFA After Losing a Device

Ha loses her phone containing her MFA app. A recovery request is created under the service's policy and has a verification requirement via an allowed channel.

**Issuing challenge C1:** The server records requestId, accountId, purpose REPLACE_MFA, requirementKey, delivery destination, and generation 1. The raw code goes through the protected delivery channel; the challenge table stores the verifier.

**Wrong entries:** Two wrong entries are recorded by incrementing failedAttempts. Updates are coordinated so an increment is not lost when two servers process concurrently.

**Issuing challenge C2:** Ha is permitted to request a new code. The transaction revokes C1, creates C2 with generation 2, and moves the current reference to C2. A late-arriving verification for C1 can no longer consume C1.

**Correct entry for C2:** Two identical submissions reach two competing servers. The first eligible transaction consumes C2 and records one piece of evidence. The second transaction reads the terminal state and does not create a second piece of evidence.

**Evaluation at the request:** This evidence is checked against other requirements. If policy also requires an independent step, Ha must complete that step before receiving authorization to replace MFA.

**Completion:** When the MFA replacement actually completes, the system handles remaining challenges and grants per policy. Session revocation, other recovery bindings, and security notifications are managed within their respective scopes, rather than being inferred solely from C2's CONSUMED state.

A recovery challenge entity is useful when it binds evidence to the exact context, maintains reliable expiration and attempt counts, and enables atomic consumption. That boundary helps the system clearly distinguish "accepted one piece of evidence" from "authorized and completed account recovery".
