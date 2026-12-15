# Device replay attempt — Detecting and preventing device replay

## 1. What is a device replay attempt?

In account recovery, a **device replay attempt** is an effort to reuse a previously generated proof or request from a device so the server accepts an operation again. The replayed data may be a challenge response, a recovery token, an authenticator replacement request, or a message proving permission to use a device.

The word "device" describes the context of the request; it does not mean the server always knows for certain which physical device is sending it. Two devices can send the same `deviceId`; a single device can also change IP, browser, or cookies.

NIST describes replay resistance as the ability to prevent successfully recording and replaying a previous authentication message. A challenge or nonce helps prove the freshness of the transaction; this protection must be considered in addition to using a secure transport channel. [NIST SP 800-63B-4, Replay Resistance](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#replay-resistance)

This lesson uses an account recovery service for users who have lost their password, MFA, passkey, or authentication device. The primary scenario is a user with an active recovery request who needs to prove authority to perform a sensitive change.

The design goal is: **a proof authorizes only the exact delegated operation, in the right context, for the specified number of times**.

## 2. Look at the reused proof, not just the device

### 2.1. Example of two devices sending the same request

An starts recovery request `R-17` on device A. The server generates challenge `C-17` for a verification step. Device A submits proof `P-17`, the server accepts it, and advances the request to the next step.

Later, another party resends `P-17` from device B:

```text
Device A                      Server
    |--- proof P-17 ------------>|
    |                            | verifies validly
    |                            | consumes challenge C-17
    |<-- verification step done -|

Device B                      Server
    |--- same proof P-17 ------->|
    |                            | challenge already consumed
    |<-- reject replay ----------|
```

The server must reject the second use even if B copies A's visible IP, User-Agent, or `deviceId`. The critical decision lies in the server-side proof state.

### 2.2. Scenarios easily lumped together as replay

| Scenario | Nature to distinguish | Appropriate control |
| --- | --- | --- |
| Resubmitting an already-accepted proof | Replay of a consumed proof | Single-use state validation |
| Two requests both using an unused token | Race for first use | Atomic consumption alongside authorized change |
| Stealing an unused token and using it before the victim | Hijacking bearer token usage | Token protection, proper binding, and recovery controls |
| Stealing a private key and creating a new signature | Forgery using compromised credential | Key revocation and credential incident handling |
| Resending after browser fails to receive response | Possible legitimate retry | Operation state and authorized idempotency mechanism |
| Switching networks while continuing a valid request | Change in environmental signals | Risk evaluation; do not auto-conclude replay |

A single-use token does not guarantee the legitimate user will be the first user. A fresh signature also does not prove the private key has never been copied.

## 3. What level of trust do device ID, fingerprint, and IP provide?

### 3.1. Self-asserted identifiers are not proof of ownership

For example, the client sends:

```http
X-Device-Id: browser-123
User-Agent: ExampleBrowser
```

If the backend merely compares these two strings against stored data, anyone with a copy can resend them. Hashing a client-asserted string does not turn that string into cryptographic proof.

Similarly, a "remembered device" cookie may still be a bearer credential: anyone holding the cookie value can use it, unless the protocol also requires additional proof.

Such information can be treated as signals to:

- Detect notable changes between uses.
- Adjust the required level of verification.
- Correlate events for investigation within an appropriate retention scope.
- Notify the user of suspicious activity.

They should not be used as the sole basis to allow changing MFA or enrolling a new passkey.

### 3.2. Environment changes do not equal an attacker

A user may switch from Wi-Fi to a cellular network, update their browser, or use a new device after losing their phone. In account recovery, the appearance of a new device is even an expected scenario.

OWASP discusses monitoring IP, User-Agent, and client properties to detect session anomalies. This is supporting data for session controls; interpretation and response must match real-world usage patterns. [OWASP, Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#binding-the-session-id-to-other-user-properties)

In the illustrative design, the service does not permanently lock an account merely because the IP changed. Reusing an already-consumed challenge is handled differently from changing IP while presenting fresh, valid proof.

## 4. Proof of key possession must be bound to the right context

If a device holds a registered credential, the server can require proof of possession of the corresponding private key. However, a valid signature is only meaningful when the server knows:

- Which key is allowed to be used.
- Which account that key belongs to.
- Which request and operation the proof is for.
- Which challenge is being verified.
- Whether the credential and request are still valid.

WebAuthn is one option when using a suitable credential. W3C's assertion verification procedure includes checks for challenge, origin, RP ID, signature, and relevant flags. The entire procedure cannot be replaced by checking the signature alone. [W3C WebAuthn Level 2, Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-2/#sctn-verifying-assertion)

### 4.1. Illustrative challenge record

A service might store state similar to:

```text
RecoveryChallenge:
    challenge_id
    challenge_value
    account_id
    recovery_request_id
    purpose
    expected_credential_id
    expected_recovery_session_id
    account_security_version
    verification_context_revision
    expires_at
    state
    consumed_at
```

This is a suggested application model, not a mandatory WebAuthn schema.

| Binding | Which confusion or abuse does it prevent? |
| --- | --- |
| `account_id` | Using account A's proof for account B |
| `recovery_request_id` | Using proof from an old recovery case for a new case |
| `purpose` | Using proof from a less sensitive action to replace an authenticator |
| Expected credential | Submitting a different public key to gain acceptance |
| Expected recovery session | Moving proof to another session against policy |
| Account security version | Continuing to use proof from a revoked state |
| Expiration and state | Using an expired or already-consumed challenge |

Business bindings can be maintained by linking the challenge to a server-side record. Not every field in the table needs to be embedded directly into a newly invented application-signed message.

### 4.2. Do not accept a new key as proof of the account owner

A design flaw is allowing the requester to submit a public key, verifying the signature with that same key, and concluding "this is the account owner's device."

That only proves the sender controls the key they just provided. A new key must be bound to the account via a recovery decision or an authorized verification step.

If the user lost all old credentials, the service needs a dedicated recovery policy. Requiring proof of possession of a device that can no longer be used will not solve that situation.

## 5. Proof consumption must be atomic

### 5.1. How check-then-update can be raced

A naive implementation:

```text
if challenge.state == PENDING:
    performSensitiveChange()
    challenge.state = CONSUMED
```

If two servers both read `PENDING` before either updates, both can execute the change. Adding a `deviceId` check does not eliminate this race.

For sensitive actions, the state transition and the authorized change must share the same consistency boundary.

### 5.2. Pseudocode for the device-credential verification branch

The example below applies to a recovery branch with an authorized credential. The protocol verification function is assumed to be a fully implemented component; the pseudocode only shows how application state is coordinated.

```text
completeDeviceVerification(requestId, clientResponse, recoverySession):
    snapshot = loadVerificationContext(requestId)

    verified = protocolVerifier.verify(
        response = clientResponse,
        expectedContext = snapshot
    )
    require verified.success

    transaction:
        account = lockAccount(snapshot.accountId)
        request = lockRecoveryRequest(requestId)
        challenge = lockChallenge(snapshot.challengeId)
        credential = loadCredentialUnderAccountLock(snapshot.credentialId)

        require recoverySession.isActive()
        require recoverySession.accountId == account.id
        require recoverySession.id == request.recoverySessionId
        require recoverySession.securityVersion == account.securityVersion

        require request.accountId == account.id
        require request.state == WAITING_FOR_DEVICE_PROOF
        require request.verificationRevision == snapshot.revision

        require challenge.recoveryRequestId == request.id
        require challenge.accountId == account.id
        require challenge.purpose == VERIFY_RECOVERY_DEVICE
        require challenge.expectedCredentialId == verified.credentialId
        require challenge.accountSecurityVersion == account.securityVersion
        require challenge.expiresAt > trustedServerTime()
        require challenge.state == PENDING

        require credential.accountId == account.id
        require credential.isActive()

        challenge.state = CONSUMED
        challenge.consumedAt = trustedServerTime()

        request.state = DEVICE_PROOF_ACCEPTED
        operation = recordCompletedVerification(request, challenge)
        appendAuditEventWithoutSecrets(operation)

    return operation.reference
```

In this model:

- The `verified` result is produced by the backend from verification, not a flag sent by the client.
- If the context changed during cryptographic verification, the revision no longer matches and the request is rejected.
- Two concurrent requests are serialized when accessing challenge state.
- A later request must see `CONSUMED`, even if it comes from a seemingly familiar device.
- The outcome only completes one verification step. It does not implicitly grant a full session or allow changing every credential.

Operations that revoke credentials or increment the security version must also follow the application's corresponding locking mechanism. Otherwise, reading `isActive` can still race with revocation.

For multi-region or multi-node systems, choose a consumption decision point with appropriate consistency. A separate local cache on each node is insufficient as the source of truth for the same challenge.

### 5.3. Changes outside the database transaction

If the next step needs to call another service, do not assume the database transaction automatically makes that call atomic.

A design can write the pending event to an outbox in the same transaction, and a worker then processes it with a business key to avoid duplicate effects. Challenge state and operation outcome must clearly distinguish "proof received," "in progress," and "completed."

This is a design choice for coordinating effects, not a reason to allow the same proof to create additional recovery requests.

## 6. Expiration, signatures, and caches do not replace single-use state

### 6.1. An unexpired token may still be already used

Checking `expires_at` only answers whether the token is still within the allowed time window. An unexpired token that has already been consumed must still be rejected under single-use policy.

OWASP recommends that password reset tokens have an expiration, be single-use, be securely generated, and be securely stored. These properties must work together; do not pick one property to substitute for the rest. [OWASP, Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

### 6.2. A valid signature does not prove the message has not been used

The signature of an old message may still verify successfully. Freshness and prior consumption must be checked within protocol context alongside business state.

Similarly, a JWT with a valid signature and unexpired `exp` can still be replayed if an endpoint accepts it multiple times for an operation meant to execute only once.

### 6.3. Do not lose replay state when switching nodes

Suppose the first request hits node A and the next hits node B. If each node only keeps a `usedChallenges` set in its own memory, B may not know A already processed it.

In the illustrative design, the source of single-use state must be authoritative for every node capable of accepting the same proof. When this state store is unavailable, credential-modifying endpoints must halt the sensitive operation rather than falling back to unverified acceptance.

Do not record an infrastructure outage as definitive proof that the user is attacking. The system must distinguish dependency errors from genuinely already-used proof.

## 7. How should legitimate retries be handled?

### 7.1. No response does not mean the operation did not occur

Device A submits proof, the server commits successfully, but the response is lost. A resends the same data.

If the service looks solely at the duplicate request and concludes "malicious device," the user may be wrongly penalized. If the service executes the change again, it violates the single-use requirement.

One resolution in this lesson's model:

1. Each operation has a reference code for tracking.
2. The committed result is persisted.
3. The client queries status via an endpoint with independent authorization checks.
4. That endpoint returns the appropriate status without re-executing the operation using old proof.

Used proof does not itself become authority to read sensitive results. The caller still needs an appropriate session or recovery privilege to view status.

### 7.2. Idempotency is not bypassing authentication

If an idempotency key is used, the service must bind it to the account, operation type, and request payload. The same key with different content must not be treated as the same action.

Do not use this rule:

```text
seen idempotency key
    -> bypass all authentication
    -> return old session token
```

In particular, returning an access token to anyone knowing a reference code can create another takeover path. Operation status and access-granting credentials are two types of data with different usage rights.

## 8. When the system uses key-bound tokens

In a compliant OAuth system, DPoP binds tokens to a public key and requires proof of key possession per request. Verification includes request context and key/token binding; proof replay within the acceptance window still must be prevented. Simply adding a header named `DPoP` does not create this protection. [RFC 9449, DPoP Proof Replay](https://www.rfc-editor.org/rfc/rfc9449.html#section-11.1)

Distinguish between:

- **Token-to-key binding:** having the token without the key is insufficient to create valid fresh proof.
- **Proof replay prevention:** preventing an accepted proof from being reused against policy.
- **Recovery authorization:** deciding what the holder of the token and key is allowed to do to the account.

DPoP does not automatically sign the entire request body and does not by itself ensure a business action happens only once. One should not rigidly enforce a rule that "every DPoP nonce can only be used once" as though required by the spec; the RFC allows nonce reuse under appropriate proof-checking conditions.

For applications not using OAuth, this example helps clarify the difference between token possession and key possession. It does not require adding a new protocol to every recovery flow.

## 9. Revoking a device must change proof acceptability

A user may report a lost device after a challenge is created but before the proof is returned. If the server only verifies the signature, the lost device's credential could still be accepted.

A design can use an account security version to invalidate proofs from an older state:

```text
At challenge creation:
    account.securityVersion = 8
    challenge.accountSecurityVersion = 8

After revocation event:
    account.securityVersion = 9

At verification completion:
    8 != 9
    -> require a flow still valid under the new state
```

The scope of version increments and revocations must be clearly designed. Not every benign change needs to destroy all sessions; conversely, marking a device lost while still accepting all its sessions and proofs renders revocation ineffective.

If all old devices have been lost or revoked, the user must transition to an appropriate recovery branch rather than being instructed to reuse an invalidated credential.

## 10. Logging and responding to replay attempts

### 10.1. Distinguish rejection reasons

Example internal event codes:

| Illustrative event code | Meaning |
| --- | --- |
| `PROOF_ALREADY_CONSUMED` | Structurally valid proof, but state is already used |
| `PROOF_CONTEXT_MISMATCH` | Wrong request, purpose, session, or verification context |
| `PROOF_EXPIRED` | Past expiration per trusted time |
| `DEVICE_CREDENTIAL_REVOKED` | Device credential is no longer allowed for use |
| `ACCOUNT_SECURITY_VERSION_CHANGED` | Security state has changed |
| `REPLAY_STATE_UNAVAILABLE` | Unable to verify state due to dependency error |

These are illustrative names for auditing and operations, not mandatory verbatim text to return to the client.

Logs can record internal request ID, operation type, timestamp, outcome, and minimized credential reference. Do not log recovery tokens, cookies, private keys, or full sensitive proofs.

### 10.2. Do not turn replay defense into an account lockout tool

An attacker can intentionally send duplicate requests or invalid data. If every rejection locks the entire account, the system creates a denial-of-service mechanism against the victim.

Responses should depend on event type and risk level:

- Reject already-used proof.
- Rate limit across appropriate dimensions.
- Step up verification for suspicious activity.
- Notify or escalate to incident handling when compromise evidence exists.
- Preserve a controlled recovery path for the legitimate user.

Recognizing an "unfamiliar device" informs decisions, but does not replace proof acceptance criteria.

## 11. Applied scenarios

**Scenario A — Same device ID, different sender:** someone copies An's `deviceId` and resends an already-consumed challenge response. The service rejects it due to challenge state, never allowing bypass solely because the device ID matches.

**Scenario B — Network switch, valid proof:** An switches to a cellular network while continuing recovery. The service evaluates the network change while still checking proof and state per procedure. A new IP does not by itself prove replay.

**Scenario C — Two parallel requests:** two nodes simultaneously receive one proof for the same request. Only one transaction transitions the challenge from `PENDING` to `CONSUMED`; the other grants no additional authority.

**Scenario D — Lost response after commit:** An does not receive a response and clicks again. The service does not re-execute the sensitive step; An can view the outcome via an authorized status-check flow.

**Scenario E — Compromised device key:** an attacker produces a fresh signature using a stolen key. This is not solely a replay problem. The service must revoke the credential and handle related sessions, rather than relying on blocking old challenges.

## 12. Self-check questions

1. Why are two requests with the same `deviceId` insufficient to prove they came from the same device?
2. How must an unexpired but already-used token be handled?
3. Why does a valid signature still require checking challenge and credential state?
4. What happens if two nodes only keep lists of used proofs in their own memory?
5. How can a user learn the result after a lost response without re-executing the operation?
6. How does a copied credential able to forge new proofs differ from replaying an old proof?
7. When a user loses all authentication devices, why is a separate recovery branch needed?

The core point is managing proof usage rights on the server side. Device signals provide context; context binding, single-use state, atomicity, and credential revocation are what determine whether a recovery request is accepted.
