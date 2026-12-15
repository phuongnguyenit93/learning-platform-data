# Challenge response replay

A valid authentication response proves something at the moment it is generated. If the server continues to accept that same response later, someone who recorded it can reuse the old proof to bypass a recovery step.

In account recovery, the consequence can be reopening permission to set a password, change MFA, or enroll an additional passkey after the original transaction has ended. **Challenge response replay** is the retransmission of a response from a previous challenge to gain acceptance again, either within the same transaction or in a different one.

This lesson focuses on keeping proof fresh, properly bound to context, and consumed strictly under a single-use policy. The illustrative design uses a backup authentication method already linked to the account; it does not assume a user who has lost all authenticators can still use an old key.

## 1. Challenge and response have distinct roles

In the challenge–response model, the server issues a fresh challenge value. The authenticator produces a response using a mechanism that proves control over the authentication method. The server verifies both the response and the challenge it is currently expecting.

| Component | Role | What cannot be inferred from this component alone |
| --- | --- | --- |
| Challenge or nonce | Distinguishes the current authentication attempt from previous ones | Who controls the account |
| Response | Proof generated according to the protocol | Whether the transaction still has permission to perform the action |
| Challenge ID | Looks up the challenge record | Whether the sender has sufficient recovery authority |
| Recovery transaction | Holds recovery context and progress | Whether any past proof is still usable |
| Acceptance decision | Outcome of verifying proof and current state | Whether policy checks for the next step can be skipped |

A nonce does not necessarily need to be secret. In public-key authentication, observing the challenge is not enough to produce a valid signature. What matters is that the challenge is unpredictable in advance, is not improperly reused, and is answered according to the protocol.

If a server merely asks the client to echo back the nonce it just received, anyone who obtained the nonce can return it as well. That mechanism alone does not prove control over a registered key or recovery method. The case where a code is sent over a verified recovery channel has its own protection model, in which access to that channel is part of the proof.

## 2. Replay differs from guessing and real-time relay

Suppose a user uses a backup security key to approve an MFA change:

~~~text
First time:
  Server issues challenge C1.
  Key generates response R1 for C1.
  Server accepts R1 and advances the transaction.

Replay attempt:
  A party resubmits R1.
  Server still accepts it and grants additional recovery privileges.
~~~

R1 may still carry a valid signature. The flaw is that the server treats old proof as a fresh authentication event.

The following scenarios must be distinguished:

| Scenario | Core issue |
| --- | --- |
| Resubmitting an old response after successful use | Proof reuse |
| Sending two copies simultaneously | Race to consume the challenge |
| Moving a response from transaction A to transaction B | Missing context binding |
| Predicting the next challenge to be issued | Lack of unpredictability |
| Forwarding a fresh challenge to the victim and racing to submit the response first | Real-time relay attack |
| Stealing the recovery privilege granted after verification | Misuse of credentials or sessions in a later step |

Single-use enforcement prevents repeated acceptance, but it does not guarantee the first submitter is the legitimate user if proof is being relayed. Therefore, replay defense must work alongside authenticator origin binding, channel protection, and session controls.

NIST describes replay resistance as the ability to prevent successful authentication by recording and replaying an earlier message. This property complements transport channel protection, as messages may be captured outside that channel. See [NIST SP 800-63B, Replay Resistance](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#replay).

## 3. Issuing challenges from a trusted environment

With WebAuthn, the Relying Party (RP) must generate random challenges in an environment it trusts, match the challenge in the response, and avoid relying on client behavior to maintain state. The specification recommends challenges of at least 16 bytes with sufficient entropy to resist guessing. See [WebAuthn Level 3, Cryptographic Challenges](https://www.w3.org/TR/webauthn-3/#sctn-cryptographic-challenges).

In this lesson's illustrative design, the server generates 32 random bytes using a cryptographic random number generator. This is a design choice, not a mandatory figure for every protocol.

Do not use any of the following as a standalone challenge:

- Current timestamp or monotonically increasing sequence numbers.
- Email address, account ID, or device ID.
- A client-generated value without server-side binding and verification.
- A fixed string shared across recovery attempts.

Base64url is only a byte encoding. Base64-encoding a timestamp adds zero entropy.

An expiration time bounds the window during which a response can be accepted. It does not replace single-use semantics: if a challenge is valid for 60 seconds, two copies sent in the first second must still contend for a single consumption right.

## 4. Binding the challenge to the recovery transaction

A challenge record can be designed as follows:

~~~text
ChallengeRecord
  challengeId
  challengeBytes
  recoveryTransactionId
  accountId
  purpose
  allowedCredentialReference
  contextVersion
  boundParametersHash
  expiresAt
  state
  consumedAt
~~~

These fields represent a conceptual model, not a mandatory schema.

**Account and transaction:** the server determines which account and transaction the proof belongs to. Do not allow these values to be altered merely by modifying JSON in the request.

**Purpose:** distinguish proofs intended for sign-in, MFA change approval, email change confirmation, or passkey registration. A response used to sign in does not automatically grant permission to replace every recovery method.

**Credential:** the key used for verification must be a key accepted by the account and current policy. A new public key supplied by the caller can verify the caller's own signature, but does not yet prove authority to recover the account.

**Context version:** when a transaction is cancelled, changes its target, or has privileges revoked, the context version can change. A response generated before that change must not be silently applied to the new context.

**Critical parameters:** if approval needs to bind to a specific target, such as a new recovery email, the server stores the canonicalized value or a cryptographic digest of the canonical representation. Before applying the change, the server re-verifies the security-relevant parameters.

Binding can rely on a random challenge mapped to an immutable server-side record. It is not always necessary to embed all account details into public data. If the protocol signs a payload, a well-defined format and context-separation mechanism must be used; avoid ad-hoc string concatenation or inventing custom cryptographic protocols.

## 5. Lifecycle of a challenge

A simple state model:

~~~mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> CONSUMED: Verification and commit succeed
    ISSUED --> CANCELLED: Transaction cancelled or validly superseded
    ISSUED --> EXPIRED: Server-side expiration exceeded
    CONSUMED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
~~~

Meaning of the states:

- **ISSUED:** may still be considered for acceptance if all other conditions match.
- **CONSUMED:** the proof has already been used to produce a recorded outcome.
- **CANCELLED:** the transaction or challenge has been invalidated by policy.
- **EXPIRED:** no longer valid according to the verification system's clock.

EXPIRED can be derived from `expiresAt`. Rejection must not depend on whether a cleanup job has run yet. A record still marked ISSUED whose expiration has passed must also be rejected.

Do not transition CONSUMED back to ISSUED to handle a client failing to receive an HTTP response. A new challenge must be a fresh issuance authorized by the current transaction.

Replacing old challenges also needs proper scoping. An unauthenticated public request should not be able to continuously cancel all valid challenges of a victim.

## 6. Atomic verification and consumption

A common mistake is separating state reading and marking as used into two unprotected operations:

~~~text
Request A reads: ISSUED
Request B reads: ISSUED

Request A verifies successfully.
Request B verifies successfully.

Request A grants recovery privilege.
Request B also grants recovery privilege.
~~~

Both checked "unused," yet there was no single decision point.

The illustrative design uses a transaction in a data store capable of concurrency coordination:

~~~text
1. Look up the challenge and expected context from server data.
2. Validate structure, size limits, and protocol response.
3. If proof is invalid: reject, grant no privilege.

4. Begin database transaction.
5. Lock or conditionally check the current recovery transaction.
6. Re-verify account, purpose, contextVersion, expiration, and current permissions.
7. Transition the challenge from ISSUED to CONSUMED via a conditional operation.
8. Require that exactly one record transitioned state.
9. Record the verification result and appropriately scoped recovery privilege.
10. Commit.
~~~

Signature verification can happen before the transaction to reduce lock hold time. However, data and policy may have changed during that interval. Steps inside the transaction must re-check conditions that could change; if credential status changed, the prior verification result may only be used if still applicable.

Conceptual SQL example for the consumption step:

~~~sql
UPDATE recovery_challenge
SET state = 'CONSUMED',
    consumed_at = :trusted_now
WHERE challenge_id = :challenge_id
  AND recovery_transaction_id = :server_transaction_id
  AND account_id = :server_account_id
  AND context_version = :expected_context_version
  AND state = 'ISSUED'
  AND expires_at > :trusted_now;
~~~

Context parameters come from the server-verified transaction, not simply taken verbatim from the request. This statement only illustrates the state transition; it does not replace cryptographic verification or authorization checks.

If the number of updated rows is 0, the request did not win the right to consume. The system must not proceed to issue a new grant.

The verification outcome and the consumed challenge should be written within the same transaction boundary if in the same data store. If the next step is an immediate account mutation, that mutation also needs to be coordinated within an appropriate consistency boundary. Do not mark a challenge as used and arbitrarily assume a change in another system will definitely succeed.

## 7. Multiple instances and external side effects

In a multi-instance deployment, an in-memory `usedChallenges` variable inside each process only prevents replay on that same process. A load balancer can route a duplicate to another instance.

Similarly, two instances reading from a lagging replica may both see the ISSUED state. The consumption decision needs to pass through a shared mechanism with appropriate consistency guarantees, such as a conditional update on an authoritative data store.

If a cache is used, atomic operations, state retention duration, and failover behavior must be clearly understood. When the anti-replay store is unavailable, that must never be treated as a reason to accept proof without consumption control.

If there are side effects outside the database, an outbox event can be written in the same transaction that consumes the challenge. The event processor uses a stable operation ID and receiver-side idempotency to avoid duplicate execution.

This is an architectural recommendation for this lesson: it separates accepting only one request from the fact that messages may be delivered multiple times. Sending a duplicate notification email is an operational issue; re-granting MFA change permission or repeating mutations is a security issue that must be controlled separately.

## 8. Legitimate retries must not reopen proof

A user may submit a response successfully but lose connectivity before receiving the result. When the browser resends, the system must handle this uncertainty without treating the old response as a new authentication.

One design approach:

1. The first attempt commits the result and records an operation ID in the recovery transaction.
2. Repeated requests must not create additional grants or repeat mutations.
3. A client already holding an authorized context can query the operation status.
4. If a new action needs to be performed, the server requires fresh proof according to policy.

The key point is that **operation idempotency** differs from **re-accepting proof**. Returning "this step has already completed" within a protected context may be appropriate. Issuing a new recovery session merely because an old response arrived again can turn that response into a reusable credential.

A Challenge ID is not sufficient to let anyone query full recovery data. The status endpoint still requires appropriate access control and information scoping.

If a transaction rolls back before producing any result, the challenge may remain in ISSUED according to the transaction design. A subsequent attempt is considered only while still within validity and valid context. There is no reason to automatically reset a committed CONSUMED challenge back to unused.

## 9. When using WebAuthn, OTP, or self-contained tokens

### WebAuthn

Do not merely check that the response has a valid signature. Verification must follow the protocol, including expected challenge, ceremony type, origin, RP ID, and corresponding verification requirements. After verification, the system must still enforce the recovery transaction's challenge consumption mechanism.

An authenticator's signature counter does not replace a single-use challenge state store. In recovery design, valid proof of one credential also contributes only the level of privilege permitted by the transaction policy.

### OTP

For OTP, expiration is not the only mechanism preventing replay. NIST requires a verifier to accept an OTP only once while it is valid; see [Single-Factor OTP Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#sfotpver). This must be enforced consistently across instances.

OTP does not inherently carry the same transaction-binding mechanism as a signed-challenge protocol. The service must identify which step the code serves while preventing an already-used code from being accepted again in another session.

### Self-contained tokens

A token with a signature, `exp`, and a unique ID can still be replayed until expiration if the server only checks signature and time. A unique ID helps identify the token; to achieve single-use, the system still needs consumption state or an equivalent mechanism.

A server signing a challenge only proves the challenge was issued by the server and unmodified under that scheme. Returning a server-signed token does not by itself prove the client controls an account authentication method.

## 10. Example: two identical responses arriving at two instances

Minh lost his phone containing his MFA app, but still has a backup security key. Transaction R allows using that key as one proof in the MFA replacement workflow.

The server issues C for R, bound to the account, purpose, and context version. Minh generates a valid response P. Due to network retransmission, P arrives at both instance A and instance B.

Both may verify the signature successfully. However, when transitioning the challenge state in the shared store, only A updates one record. A writes the verification step result and commits. B does not get to issue an additional grant.

If Minh does not receive A's response, the UI can read R's status through the protected recovery context. It does not need to reopen challenge C.

If another party takes P and submits it to transaction S to change the recovery email, the server rejects it because transaction and purpose do not match. If R was cancelled before commit, the state check must also block continuation, even though P's signature remains valid.

## 11. Preventing old proof from becoming new privilege

Defense against challenge response replay requires coordinating multiple elements: a fresh challenge from a trusted source, protocol-compliant response verification, bound recovery context, and an authoritative atomic consumption point.

Operational telemetry can log outcome type, internal transaction ID, timestamp, and categorized rejection reasons. Do not log full responses, recovery tokens, OTPs, or session credentials into logs or analytics tools.

A successful challenge–response step does not automatically end all risk evaluation. When proof is used to authorize a password change, MFA change, or passkey enrollment, the privilege created after that step still needs proper purpose, expiration, and usage controls. Otherwise, the system might block replay at the challenge layer while allowing the subsequent recovery privilege to be reused.
