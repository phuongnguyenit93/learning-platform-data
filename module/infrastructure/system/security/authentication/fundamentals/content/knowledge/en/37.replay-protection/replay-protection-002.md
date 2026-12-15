# Nonce for Replay Protection

## Learning Objectives

A valid request can be captured on the wire, in intermediate logs, or on a compromised device. An attacker can resend that request to duplicate a transaction, reuse a login assertion, or repeat a user-approved action. Transport encryption protects data in transit, but does not by itself prevent a valid message from being resent in a different context or after it has already been processed.

A **nonce (number used once)** is a value generated for a single exchange or a specific action. The verifier checks whether the nonce belongs to the right challenge/request, has not expired, and has never been consumed. Upon successful verification, the verifier marks the nonce as used atomically. As a result, a duplicate copy of the message cannot be accepted a second time within the same protection scope.

A nonce is a component of replay protection, not a standalone authentication mechanism. A random nonce whose state is not stored or checked upon receiving a request will not prevent replay. A nonce is effective only when bound to the principal, session, audience, action, and data to be protected, and then consumed exactly once by the verifier.

This lesson belongs to the **Replay Protection** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module explores credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery. Nonces help protect authentication and transaction flows from reuse of old messages, especially when the system spans multiple services or multiple nodes processing in parallel.

After this lesson, you will be able to:

- Explain replay attacks and distinguish nonces from timestamps, counters, salts, IVs, CSRF tokens, and idempotency keys.
- Generate nonces using a cryptographic random source and select appropriate sizes.
- Bind nonces to subject, session, client, audience, HTTP method, resource, and payload.
- Design time-bounded, single-use challenges with atomic consumption.
- Build a distributed replay cache and handle race conditions, retries, and clock skew.
- Apply nonces in HMAC-signed APIs, OAuth/OIDC, WebAuthn, TOTP/HOTP, and authentication protocols.
- Understand the limitations of nonces with respect to TLS 0-RTT, access tokens, and signed messages.
- Build a Java model, flow diagrams, a test matrix, and safely operate replay protection.

## 1. What is a Replay Attack?

A replay attack occurs when an attacker obtains a valid message or proof and resends it so that the verifier accepts it another time. The attacker may not need to know the password, private key, or secret contents; they only need to copy a validly generated message from an earlier session.

Examples:

- A signed money transfer request is resent a second time.
- A valid login assertion is replayed after the user has logged out.
- An old challenge-response is submitted in a new session.
- A payment webhook is resent to create duplicate orders or record duplicate payments.
- A used TOTP code is replayed within the same time window.
- A signed API request is redirected to another endpoint or tenant.
- A TLS 1.3 early-data request is replayed across multiple servers if the application lacks replay protection design.

### Transaction Example

A user confirms transferring 2,000,000 VND to recipient A. The application sends an authenticated request to the backend. An attacker captures the request and resends it afterward.

If the backend only checks whether the signature or access token is valid without checking whether the request has already been processed, the transaction may execute twice. The signature remains valid because the attacker did not modify the message. Request authentication remains valid because the original message was created by a legitimate client.

Replay protection must determine that this is a single execution. The backend can use a one-time nonce bound to the transaction, store consumed state, and use an idempotency key for the business-processing layer. These two layers solve related problems, though they are not identical.

### Replay vs. Forgery

| Attack | How the Attacker Executes It | Relevant Controls |
| --- | --- | --- |
| Replay | Resends a captured valid message | Nonce, counter, timestamp window, replay cache |
| Forgery | Fabricates a fake message without a valid credential | MAC, digital signature, token validation |
| Tampering | Modifies content in transit | MAC/signature, TLS, payload-binding hash |
| Credential theft | Steals passwords, tokens, or private keys | Credential protection, rotation, revocation |
| Session hijacking | Takes over an active cookie or session | Secure cookies, session binding, revocation |
| Duplicate delivery | System delivers the same message multiple times due to retries | Idempotency, deduplication, transactional processing |

A request can be both tampered with and replayed. Therefore, a nonce does not replace signatures/MACs, and signatures/MACs do not replace anti-replay controls.

## 2. What is a Nonce and What Must It Guarantee?

A nonce is a value generated for a single use within a defined scope. Depending on the protocol, a nonce may be pre-issued by the verifier as a challenge, or generated by the client and included in the request so the verifier can detect duplicates.

A good nonce must satisfy the properties appropriate to the protocol:

1. **Uniqueness:** Not repeated within the scope the verifier uses to detect replay.
2. **Unpredictability:** Difficult for an attacker to predict in advance if the nonce is used as a challenge against preplay or in challenge-response.
3. **Scope binding:** The nonce is bound to the right subject, client, session, audience, and action.
4. **Freshness:** The nonce has an expiry or is tied to a specific session/epoch.
5. **Single use:** At most one successful consumption.
6. **Integrity:** The nonce cannot be swapped while the verifier still accepts the old payload.
7. **Atomic consumption:** Two concurrent requests cannot both consume the same nonce.

### Uniqueness and Unpredictability

These two properties are related but distinct.

- Uniqueness prevents a value from appearing twice within the check scope.
- Unpredictability prevents an attacker from guessing a challenge before the verifier issues it.

For server-issued challenges in WebAuthn or a challenge-response protocol, both unpredictable randomness and non-reuse are required. For some counter or sequence-number protocols, ordered uniqueness may be the primary mechanism; not every protocol requires the nonce to be secret.

### Size and Generation Source

Use the platform's cryptographically secure random number generator (CSPRNG). For fresh per-transaction challenges, 128 bits of random entropy is a common design baseline; 256 bits can be used if storage/transmission overhead is negligible. Do not use timestamps, UUID v1, simple incrementing integers, `Math.random`, or values derived from a username as a random nonce.

If a protocol requires absolute non-collision within a namespace, add a unique constraint or sequence mechanism alongside low collision probability. Do not treat negligible collision probability as a substitute for proper stateful storage design.

### Nonces Are Not Authentication Secrets

A nonce generally does not need to be kept secret after issuance. An attacker may observe the nonce in a request yet still be unable to reuse it if the nonce is bound to a payload, a session, and consumed state. The primary protection comes from uniqueness, binding, freshness, and single-use checks—not from hiding the nonce.

## 3. Distinguishing Nonces from Commonly Confused Values

| Value | Primary Purpose | Prevents Replay on Its Own? |
| --- | --- | --- |
| Nonce | Distinguishes a single exchange/request | Possible, if the verifier stores and consumes it once |
| Timestamp | Bounds a message within a time window | No; the same message can be resent within the window |
| Counter/sequence number | Detects old ordering or already-processed numbers | Yes, if the verifier stores state and checks ordering/duplicates |
| Salt | Makes hash inputs differ, typically for password hashing | No |
| IV/initialization vector | Initializes an encryption mode per algorithm requirements | Does not by itself prevent message replay |
| CSRF token | Binds state-changing requests to a browser/session | Can stop certain forged requests, but semantics differ from protocol nonces |
| OAuth state | Links an authorization response to a client-initiated request and prevents CSRF | Can prevent response injection if checked properly; does not replace OIDC nonce |
| OIDC nonce | Binds an ID token to an authentication request and prevents token replay/injection | Yes, insofar as the client validates the claim and stores request state |
| PKCE verifier | Proves the client exchanging an authorization code is the one that initiated the flow | Not a nonce; mitigates code interception |
| Idempotency key | Identifies a business operation so retries do not create duplicate effects | Yes, if the server stores results and processes idempotently |
| Message ID | Identifies a message/event | Only when the consumer deduplicates and persists state |

### Nonce vs. Salt

Salts in password hashing are usually stored publicly alongside the password hash. Their purpose is to make the same password produce different hashes and make rainbow tables harder to use. Salts are not consumed once per request, so they are not a replay protection mechanism for login messages.

### Nonce vs. IV

An IV/nonce in an encryption algorithm is a cryptographic input with its own rules. For example, AES-GCM requires that a nonce never be reused with the same key; reuse can leak information or break authenticity. That differs from a protocol-level challenge nonce. A GCM nonce does not by itself stop an attacker from replaying a valid ciphertext; the application still needs a replay cache or sequence number if old messages must not be accepted.

### Nonce vs. Idempotency Key

An idempotency key is typically generated by the client for a business operation and kept constant when retrying that operation. The server stores the result or state so repeated requests do not create a second effect. A challenge nonce is typically a one-time value issued by the verifier and consumed upon verification.

Both can be used together: the nonce proves the request is bound to the active challenge; the idempotency key ensures business retries do not create duplicate transactions when a response is lost. Do not use one key for both roles if its semantics do not satisfy both.

## 4. Challenge-Response: Verifier Pre-Issues Nonce

This is a common pattern in authentication and step-up flows.

### General Flow

1. Client requests to start an action or authentication ceremony.
2. Verifier generates a random nonce.
3. Verifier stores the nonce hash/reference along with expected subject, client, session, audience, action, expiry, and `PENDING` status.
4. Verifier sends the nonce to the client over an authenticated channel or within the protocol flow.
5. Client uses an authenticator to sign or produce a response including the nonce.
6. Verifier validates signature/MAC, nonce, audience, context, and expiry.
7. Verifier consumes the nonce via an atomic operation.
8. Verifier proceeds only with the exact action bound to the challenge.

### Diagram

```mermaid
sequenceDiagram
    participant C as Client
    participant V as Verifier
    participant S as Challenge Store
    C->>V: Start authentication/action
    V->>S: Store nonce hash, scope, expiry, PENDING
    V-->>C: Challenge nonce
    C->>C: Sign challenge with authenticator
    C->>V: Assertion containing challenge and proof
    V->>V: Verify signature/MAC and context
    V->>S: Atomically consume nonce
    S-->>V: Exactly one consumption succeeds
    V-->>C: Success or reject
```

If an attacker captures the assertion after the nonce has been consumed, any resubmission must be rejected. If an attacker submits the assertion before the legitimate user and consumes it successfully, the system still needs session protection, channel binding, and context validation; a one-time nonce only guarantees single acceptance, not by itself who sent it first.

### Context Binding

A challenge record should contain or reference:

- Nonce hash or challenge ID.
- Subject ID or expected subject.
- Session ID/family or login transaction ID.
- Client ID and audience.
- Action type, resource ID, and tenant.
- HTTP method/path or protocol operation if applicable.
- Hash of the canonicalized payload if the action carries content.
- Policy/assurance requirement.
- Creation time, expiry, and status.
- Correlation ID and version to prevent races.

Do not store nonces under a single global key without namespacing. A challenge created for user A must not be usable in user B's session or for a different audience.

## 5. Generating Nonces Securely

Nonces must be generated by an appropriate random source—never roll your own generator algorithm.

### Principles

- Use `SecureRandom` in Java or an equivalent platform CSPRNG.
- Generate a fresh nonce for each challenge or request per protocol.
- Choose sufficient entropy; 128+ random bits for challenges is usually sufficient for many web flows.
- Encode using Base64url or hex per protocol format.
- Do not truncate in ways that reduce entropy.
- Do not embed personal information, email, standalone timestamps, or simple counters into random nonce values.
- Never reuse nonces between test and production environments.
- Have unique constraints or collision handling if the protocol requires guaranteed uniqueness.

### Java Example for Creating a Challenge

```java
import java.security.SecureRandom;
import java.util.Base64;

final class NonceGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int NONCE_BYTES = 32;

    private NonceGenerator() {}

    static String newNonce() {
        byte[] bytes = new byte[NONCE_BYTES];
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }
}
```

This example generates 256 random bits and encodes them as unpadded Base64url. This nonce still needs to be stored/checked at the verifier and bound to the right context. Generating a sufficiently random string does not by itself mean replay protection has been implemented.

### Do Not Use Timestamps as Nonces

Timestamps can help bound freshness, but multiple requests can occur at the exact same instant and an attacker can resend within the allowed window. If a timestamp is needed, combine it with a unique nonce and validate both. Clock skew must be managed per policy.

## 6. Storing and Consuming Nonces Once

This is the part that determines whether a nonce actually prevents replay. The verifier must remember which nonces were issued, which have been used, and which have expired.

### State Model

| Status | Meaning | Action |
| --- | --- | --- |
| `PENDING` | Challenge issued, not yet used | Accept proof verification within lifetime |
| `CONSUMED` | Challenge used successfully | Reject all resubmissions |
| `EXPIRED` | Lifetime elapsed without use | Reject |
| `REVOKED` | Challenge invalidated due to session/case revocation | Reject |
| `FAILED` | Failed verification attempt may be recorded per policy | Do not automatically revert to `PENDING` |

It is not necessary to store `CONSUMED` state indefinitely. Replay markers can be retained at least until the challenge expires plus allowed clock-skew/retry windows. For financial transactions or protocols requiring longer anti-replay guarantees, retention must follow business needs and the threat model.

### Atomic Consumption

Suppose two identical requests reach two nodes at the same time. If each node reads `PENDING` before either updates to `CONSUMED`, both may accept. An atomic operation is required, such as:

- Conditional SQL `UPDATE` checking `PENDING` status and expiry.
- Unique constraint on consumed nonce hash or request ID.
- Compare-and-set (CAS).
- Redis script/transaction guaranteeing check-and-set in one operation.
- Replay cache using shared storage with atomic semantics.

Only the request that transitions exactly one record from `PENDING` to `CONSUMED` may proceed. The other request must receive a replay/duplicate error.

### Illustrative SQL

```sql
UPDATE auth_challenges
SET status = 'CONSUMED',
    consumed_at = :now
WHERE nonce_hash = :nonce_hash
  AND subject_id = :subject_id
  AND session_id = :session_id
  AND audience = :audience
  AND action_digest = :action_digest
  AND status = 'PENDING'
  AND expires_at > :now;
```

The backend checks the updated row count. Only when exactly one row is updated is the challenge considered consumed. If 0 rows are updated, the nonce does not exist, has the wrong context, is expired, was already used, or was revoked; external responses can be uniform to avoid leaking internal details.

### Store Hashes Instead of Raw Nonces

If a nonce acts as a bearer challenge and the database is read unauthorizedly, storing a nonce hash reduces the chance an attacker can directly take and use the value. Hashing should use an appropriate function and canonical encoding; since nonces have high entropy, a standard hash such as SHA-256 can be suitable for lookup. Do not use this hash in place of signature/MAC verification on the assertion.

If comparing a secret in a low-entropy protocol, a fast hash is insufficient against brute force. Design must be based on nonce entropy and the threat model. Challenges should be sufficiently random from the start.

## 7. Nonces in Distributed Systems

An application running multiple instances needs shared replay state. If each node keeps its own cache, an attacker can send the same request to another node to bypass the check.

### Risks of Local Memory

- First request hits node A; the nonce is marked `CONSUMED` in A's memory.
- Attacker sends a copy to node B.
- Node B has not seen the nonce and treats the request as new.
- The same action is accepted twice.

Therefore, the replay cache must span every verifier capable of receiving the same request. Use a database/Redis/consistent store or guaranteed partitioned routing. Sticky sessions are not sufficient as a security boundary if an attacker can switch nodes or trigger failover.

### TTL and Cleanup

Replay markers can use a TTL for automatic cleanup, but the TTL must be long enough to cover:

- Challenge expiry.
- Allowed clock skew.
- Network latency and retry windows.
- Asynchronous processing time if permitted by the protocol.
- Propagation delay between nodes/regions.

Do not delete a replay marker immediately when the challenge expires if requests may still be in flight to other nodes. In multi-region setups, understand the consistency model; eventual consistency can allow two regions to accept during propagation lag. For high-risk actions, strong consistency or a single authoritative location for consumption is needed.

### When the Replay Store is Unavailable

Single-use cannot be verified if the replay state store fails. Behavior must follow risk policy:

- For financial transactions, credential changes, or privileged actions: fail closed or temporarily defer.
- For certain low-sensitivity reads: another designed and evaluated mechanism may be used.
- Never silently skip nonce checks just to "keep the service running."
- Emit metrics and alerts; never log raw nonces.

## 8. Combining Nonces with Timestamps and Counters

Nonces can be used alone or combined with timestamps/counters.

### Timestamp Window

An API may require timestamps to fall within a window, such as a few minutes around current server time. This limits how long a request can be replayed, but does not prevent replay within that window itself.

Designs commonly combine:

- Timestamp to establish freshness.
- Unique nonce to detect the same request.
- MAC/signature to protect timestamp, nonce, and payload.
- Replay cache to store accepted nonces.

The server must synchronize time, set reasonable clock skew, and reject timestamps that are too old or too far in the future. Do not arbitrarily widen the window, as doing so increases the duration in which replay can occur.

### Counter/Sequence Number

Incrementing counters are useful when two parties maintain long-lived state, such as devices, hardware tokens, or sequence-numbered protocols.

The verifier stores the last accepted counter and rejects counters less than or equal to that value per protocol semantics. Out-of-order packets, device resets, multi-node synchronization, and preventing attackers from forcing counter desynchronization must all be handled.

### Sliding Window

Some protocols accept a window of sequence numbers to support out-of-order message delivery. The verifier maintains a bitmap or set of seen sequence numbers within the window. Only unused sequences within the valid range are accepted. Window size is a trade-off between out-of-order delivery tolerance and replay exposure.

### Choosing a Mechanism

| Context | Commonly Suitable Mechanism |
| --- | --- |
| Short-lived challenge-response | Random nonce + single-use store |
| HMAC-signed API requests | Timestamp + nonce + MAC + replay cache |
| Stateful sequenced devices | Counter + MAC/signature |
| At-least-once webhook delivery | Event ID + idempotency/deduplication |
| Financial transactions | Challenge/nonce + transaction digest + idempotency |
| TOTP authenticator | Time step + block reuse within accepted step |
| Self-contained signed tokens | `jti`/nonce or session state depending on revocation/replay needs |

## 9. Binding Nonces to Signed HTTP Requests

For APIs using HMAC or digital signatures, the nonce must be inside the signed data. If the nonce sits outside the MAC/signature, an attacker can swap a fresh nonce onto an old request and trick the verifier into treating it as a new request.

### Canonical Request

A request signature may include:

- HTTP method.
- Canonical path and query.
- Host or audience.
- Timestamp.
- Nonce.
- `Content-Type`.
- Body digest.
- Client ID or key ID.

The verifier must canonicalize identically to the client and sign/verify the exact same representation. Differences in encoding, query order, Unicode normalization, or body serialization can cause signature mismatches or open bypass paths.

### Illustrative Header Example

```text
Authorization: HMAC keyId="client-17", signature="..."
X-Request-Timestamp: 2026-11-22T10:15:30Z
X-Request-Nonce: 8jF...random...
X-Content-SHA256: ...
```

The signature must cover timestamp, nonce, method, path, audience, and body digest. The server checks the timestamp, recomputes the signature using the registered secret/key, verifies scope, and then consumes the nonce in the replay store before executing the action.

Do not trust a nonce header merely because the client sent it. The header must be bound by the MAC/signature and checked for uniqueness. If the nonce is resent, the verifier rejects it even though the signature remains valid.

### Recommended Processing Order

1. Enforce request size limits and parse safely.
2. Identify client/key ID from trusted configuration.
3. Validate timestamp and nonce format.
4. Canonicalize the request and verify the MAC/signature.
5. Check audience, scope, and basic permissions.
6. Atomically consume the nonce within the client/credential namespace.
7. Execute business logic with an idempotency key if needed.
8. Record audit metadata without secrets.

A preliminary replay check may be performed before expensive signature verification to reduce load, but the nonce must not be marked consumed before the request is verified valid; otherwise an attacker could send garbage nonces to exhaust or lock challenges. Processing order and `RESERVED`/`CONSUMED` states must be designed properly to defend against both replay and denial of service.

## 10. Nonces in OAuth 2.0 and OpenID Connect

OAuth/OIDC parameters serve distinct purposes. Never merge `state`, `nonce`, and PKCE into a single shared value.

### OAuth state

The client generates an unpredictable `state` for each authorization request, stores it with the browser session/transaction, and checks the returned value in the authorization response. `state` correlates the response with the initial request and prevents login CSRF/authorization response injection.

- `state` must be unpredictable and single-use per transaction.
- The client verifies `state` before processing the code/response.
- `state` must be bound to the browser/session and authorization transaction.
- Invalidate or consume `state` after the response is processed.
- Do not use `state` to prove an ID token belongs to the authentication request; that is the role of the OIDC `nonce`.

### OIDC nonce

An OIDC client can send a `nonce` in the Authentication Request. The OpenID Provider places the corresponding value in the `nonce` claim of the ID Token. The client matches that claim against the stored nonce for the transaction and rejects mismatched tokens or already-processed nonces.

`nonce` prevents an ID token from a different authentication transaction from being injected into the current flow. The client must store `nonce` in transaction state, verify the claim, and consume the transaction once. Do not merely check that `nonce` exists; it must match the exact pending request.

### PKCE

PKCE uses a code verifier and code challenge to bind an authorization code to the client that initiated the flow. It mitigates code interception risks. PKCE does not replace `state` or OIDC `nonce`:

- `state` protects correlation/CSRF of the authorization response.
- OIDC `nonce` binds the ID token to the authentication request.
- PKCE binds code redemption to the client's temporary secret verifier.

Each value needs its own entropy, lifecycle, and validation per the specification.

### Handling the Authorization Response

The client processes the response only if the corresponding transaction is pending, `state` matches, issuer/client/redirect context is valid, and the code is redeemed at the token endpoint with PKCE when applicable. Once complete, the client consumes the transaction so repeated callbacks do not establish a new login.

## 11. Nonces in WebAuthn/Passkeys

WebAuthn uses a challenge generated by the relying party (RP) for each ceremony. The authenticator signs client/authenticator data containing the challenge; the RP verifies the challenge when receiving the assertion or attestation.

### Assertion Ceremony

1. The RP generates a random challenge and stores it along with expected user/session/RP ID/origin.
2. The browser receives `PublicKeyCredentialRequestOptions`.
3. The authenticator creates an assertion with client data containing the challenge.
4. The RP verifies that the challenge matches the issued value.
5. The RP checks type, origin, RP ID hash, signature, credential ID, flags, and user verification per policy.
6. The RP checks that the credential is not revoked and belongs to the right user.
7. The RP consumes the challenge once and updates the authentication context.

If the challenge is not stored/consumed properly, the assertion can be replayed. Verifying the passkey signature alone is insufficient because an old assertion's signature remains cryptographically valid.

### Binding and Expiry

The challenge must be bound to the right:

- Selected user or account.
- Login transaction/session.
- RP ID and expected origin.
- Operation: registration vs. authentication.
- Credential allowlist or policy if applicable.
- Lifetime and usage state.

Do not reuse challenges between registration and authentication. Do not allow an assertion for RP A to be accepted at RP B. WebAuthn client data contains both `challenge` and `origin`; the RP must verify both, not just compare the challenge.

## 12. Nonces in TOTP, HOTP, and MFA Challenges

TOTP generates codes based on a secret and a time step; HOTP is based on a counter. These codes are outputs that vary over time/counter, yet the verifier still needs to prevent reuse within policy bounds.

### TOTP

TOTP typically allows clock drift across a few adjacent time steps. If the verifier accepts a code at step `T`, it must record the accepted step for that credential/account so the same code is not accepted again in the same step. If it only checks whether the code is valid within the time window without recording the step, an attacker can replay the code multiple times until the step expires.

Note: two different time steps have a small probability of producing the same short code value; anti-reuse policy should be based on the matched step and credential state, not solely on storing seen OTP strings without context.

### HOTP

HOTP uses an incrementing counter. The verifier searches for a valid counter within a look-ahead window, then updates the accepted counter atomically. Never update the counter based on an unverified request; also handle device synchronization and bounded resynchronization.

### MFA Challenges

If a push approval or OTP challenge is bound to a login transaction, bind the challenge to subject, session, action, and expiry. Never allow a code sent for login to be used to approve adding an authenticator or transferring funds.

## 13. Nonces, Signed Webhooks, and Message Queues

Webhooks are typically delivered under an at-least-once model. Providers may retry when a receiver times out, so a receiver can receive the same event multiple times even without an attacker. This is duplicate delivery; if an attacker actively resends it, that is replay. Both must be handled.

### Webhooks

- Verify the signature/MAC over the raw body or canonical payload per the provider specification.
- Check that the timestamp falls within the allowed window.
- Use a unique event ID or delivery ID to deduplicate.
- Store processed event state with a unique constraint.
- Return an appropriate response upon receiving a duplicate event without re-executing business logic.
- Do not use timestamp alone as the deduplication key.
- Ensure event IDs are scoped by provider/account/endpoint.

### Message Queues

A consumer may receive duplicate messages when an acknowledgement is lost or the broker redelivers. Use a message ID and a transactional inbox/deduplication store. Record the business outcome together with the processed marker in a single transaction whenever possible.

Do not generate a new random nonce for each retry of the same event if the goal is duplicate detection; across retries, the event ID must remain constant. Challenge nonces and idempotency/message IDs have different lifecycles.

## 14. TLS 1.3 0-RTT and Limits of Replay Protection

TLS 1.3 early data (0-RTT) can be sent before the handshake completes to reduce latency. Due to the properties of early data, certain requests can be replayed under specific conditions. TLS 1.3 provides implementation-level anti-replay mechanisms and guidance, yet applications must still classify operations.

Early data should not be permitted to execute non-idempotent or sensitive operations such as:

- Transferring money, placing orders, or creating transactions.
- Changing passwords, emails, or authenticators.
- Creating API keys or granting privileges.
- Executing commands with irreversible side effects.
- Completing recovery or approving transactions.

If an endpoint accepts 0-RTT, permit only requests that are safe/idempotent by design and consider adding a replay cache at the server/CDN/load balancer. Understand the scope of TLS termination anti-replay and multi-region deployments; one node does not necessarily know early data was already received by another node.

Application-layer nonces can add control, but must be verified within the request and persisted in shared state. Never claim that TLS encryption alone suffices to prevent all replay.

## 15. Java: Modeling Challenges and One-Time Consumption

The example below illustrates a service managing challenges for an authentication action. Persistence is represented as an interface to emphasize that real implementations require shared storage and atomic updates.

```java
import java.security.MessageDigest;
import java.time.Instant;
import java.util.Base64;
import java.util.Optional;
import java.util.UUID;

enum ChallengeStatus {
    PENDING,
    CONSUMED,
    EXPIRED,
    REVOKED
}

record ChallengeRecord(
        String id,
        String nonceHash,
        String subjectId,
        String sessionId,
        String audience,
        String actionDigest,
        Instant expiresAt,
        ChallengeStatus status
) {}

interface ChallengeStore {
    void insert(ChallengeRecord record);

    // Atomically changes PENDING to CONSUMED only if all scope fields match
    // and expiresAt is later than now. Returns true for exactly one caller.
    boolean consume(
            String nonceHash,
            String subjectId,
            String sessionId,
            String audience,
            String actionDigest,
            Instant now
    );
}

final class ReplayProtectedChallengeService {
    private final java.security.SecureRandom random =
            new java.security.SecureRandom();
    private final ChallengeStore store;

    ReplayProtectedChallengeService(ChallengeStore store) {
        this.store = store;
    }

    String issue(
            String subjectId,
            String sessionId,
            String audience,
            String actionDigest,
            Instant expiresAt,
            Instant now) {

        if (subjectId == null || sessionId == null || audience == null
                || actionDigest == null || expiresAt == null
                || now == null || !expiresAt.isAfter(now)) {
            throw new IllegalArgumentException("Invalid challenge scope");
        }

        byte[] bytes = new byte[32];
        random.nextBytes(bytes);
        String nonce = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);

        ChallengeRecord record = new ChallengeRecord(
                UUID.randomUUID().toString(),
                sha256(nonce),
                subjectId,
                sessionId,
                audience,
                actionDigest,
                expiresAt,
                ChallengeStatus.PENDING
        );

        store.insert(record);
        return nonce;
    }

    boolean consume(
            String nonce,
            String subjectId,
            String sessionId,
            String audience,
            String actionDigest,
            Instant now) {

        if (nonce == null || subjectId == null || sessionId == null
                || audience == null || actionDigest == null || now == null) {
            return false;
        }

        return store.consume(
                sha256(nonce),
                subjectId,
                sessionId,
                audience,
                actionDigest,
                now
        );
    }

    private static String sha256(String value) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(value.getBytes(java.nio.charset.StandardCharsets.UTF_8));
            return Base64.getUrlEncoder()
                    .withoutPadding()
                    .encodeToString(digest);
        } catch (java.security.NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
```

The `consume` interface must be implemented with a transaction/CAS or equivalent atomic primitive. If an implementation merely reads the record and updates it in two unlocked statements, two concurrent requests can both observe `PENDING`. The example also assumes the signature/MAC proof was already verified before calling `consume`; nonces do not replace authentication verification.

### Atomic SQL Consumption

```sql
UPDATE auth_challenges
SET status = 'CONSUMED',
    consumed_at = :now
WHERE nonce_hash = :nonce_hash
  AND subject_id = :subject_id
  AND session_id = :session_id
  AND audience = :audience
  AND action_digest = :action_digest
  AND status = 'PENDING'
  AND expires_at > :now;
```

Check that the update count equals 1. If 0, the request must be rejected or handled as a duplicate per the API contract. Do not automatically re-insert a challenge when consumption fails.

## 16. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Generating a nonce without storing state | Cannot tell whether nonce was already used | Replay store and one-time consumption |
| Using timestamp as nonce | Multiple requests can collide and old requests replay in window | Random nonce + timestamp |
| Using `Math.random` or time-based UUIDs | Predictable values or fails protocol requirements | CSPRNG and sufficient entropy |
| Not binding nonce to subject/session | Another user's/session's challenge can be used | Bind subject, session, client, and audience |
| Not signing nonce with payload | Attacker swaps nonce onto an old request | Include nonce and digest in MAC/signature |
| Consuming via read-then-write | Two nodes both accept one nonce | Atomic update/CAS/unique constraint |
| Replay cache in local memory only | Replay sent to another node bypasses check | Shared store or authoritative partitioning |
| TTL too short | Legitimate requests rejected due to latency/clock skew | Choose TTL based on flow and network window |
| TTL too long | Widens time a challenge can be abused | Short expiry and controlled cleanup |
| Consuming before verifying proof | Attacker can exhaust challenges with bogus requests | Verify proof then atomically consume; add rate limiting |
| Not checking audience/action | Assertion usable at another endpoint | Context binding and payload digest |
| Verifying signature only | Old signature remains valid on replay | Combine with replay state |
| OIDC sharing `state` and `nonce` | Fails to verify each parameter's purpose | Separate `state`, `nonce`, and PKCE |
| TOTP not blocking reuse | Used code can be replayed within time step | Store accepted step per credential |
| Webhook not deduplicating event ID | Retries or replays duplicate business effects | Inbox/dedup store and idempotent handler |
| Trusting JWKS/tokens without state check | Old tokens remain usable after incidents | TTL, revocation/session state per risk |
| Fail-open on replay store outage | Duplicate requests accepted | Fail closed for sensitive actions |
| Multi-region eventual consistency | Two regions can consume the same nonce | Strong consistency or routing to authority |
| Logging raw nonces/challenges | Leaks still-valid challenges | Hashing/references and redaction |
| Reusing GCM nonce with same key | Breaks AEAD security guarantees | Unique nonce per key, counter/key rotation management |

## 17. Replay Protection Test Matrix

| Case | Action/Data | Expected Result |
| --- | --- | --- |
| Valid challenge | Correct nonce, valid proof, right context, unexpired | Consumed once and proceeds |
| Replay same request | Resend assertion after consumption | Rejected |
| Two concurrent requests | Same nonce to two nodes | Only one request consumes successfully |
| Wrong subject | User A's nonce used by user B | Rejected |
| Wrong session | Nonce issued for session A sent from B | Rejected |
| Wrong audience | Challenge for API A used at API B | Rejected |
| Wrong action digest | Nonce for transaction A used for transaction B | Rejected |
| Predictable nonce | Test sequential values or timestamps | Generator test detects improper source |
| Duplicate nonce | Simulate collision on insert | Unique constraint handles it; does not overwrite old challenge |
| Expired challenge | Submit proof after expiry | Rejected |
| Revoked challenge | Logout/recovery revokes pending challenge | Rejected |
| Clock skew | Client/server time drift within bounds | Handled per policy; does not over-widen window |
| Timestamp too old | Request outside freshness window | Rejected |
| Future timestamp | Timestamp exceeds allowed skew | Rejected |
| Valid signature but replay | Valid MAC, already-used nonce | Rejected |
| Swapped nonce | Modify nonce without valid signature | Signature/MAC verification fails |
| Replay store unavailable | Storage cannot atomically consume | Fail closed for sensitive actions |
| Multi-region race | Same nonce sent to two regions | Only one region/authority accepts |
| OAuth `state` mismatch | Authorization response has different `state` | Client rejects response |
| OIDC `nonce` mismatch | ID token `nonce` claim mismatches transaction | Client rejects token |
| OIDC response replay | Reuse completed authorization transaction | Rejected |
| Wrong PKCE verifier | Exchange code with different verifier | Token endpoint rejects |
| WebAuthn challenge replay | Old assertion resent | RP rejects |
| TOTP reuse | Reuse code within same time step | Verifier rejects |
| HOTP counter replay | Submit already-accepted counter | Verifier rejects |
| Webhook duplicate | Same event ID delivered multiple times | Business logic executes only once |
| Webhook invalid signature | Payload altered after signing | Rejected |
| TLS 0-RTT unsafe action | Early data calls money transfer endpoint | Endpoint does not execute early data |
| Retry after timeout | Client retries same business operation | Idempotency returns old result, no new side effects |
| Premature cleanup | Replay marker deleted while old requests can still arrive | Test detects insufficient marker retention |
| Log review | Inspect challenge logs | No raw nonces/tokens/challenges |

In addition to unit tests, integration tests are needed with multiple nodes, shared replay stores, database failover, Redis failover, multi-region setups, clock skew, retries, delayed callbacks, and concurrent load. Use synthetic nonces and keys in fixtures; never store live challenges or production credentials in test data.

## 18. Nonce Replay-Protection Design Checklist

Before shipping, answer:

1. **Threat:** Which messages can be captured and replayed? What is the impact of replay?
2. **Protocol:** Is the nonce generated by the verifier or client? Does the protocol require uniqueness, unpredictability, or both?
3. **Entropy:** Is a CSPRNG used with an appropriate size?
4. **Scope:** Which subject, session, client, audience, action, and resource is the nonce bound to?
5. **Payload:** Are method/path/body digest or transaction contents signed together with the nonce?
6. **Freshness:** Is there an expiry, timestamp window, or counter? How is clock skew handled?
7. **Single use:** Does the verifier consume atomically and reject the second attempt?
8. **Storage:** Is the replay cache shared across all nodes/regions receiving requests?
9. **Consistency:** Does the store have sufficient consistency so two regions cannot both accept one nonce?
10. **Failure:** When the replay store errors, which actions fail closed?
11. **Retry:** How do duplicate deliveries and business retries use idempotency keys/message IDs?
12. **Protocol integration:** Are OAuth `state`, OIDC `nonce`, PKCE, WebAuthn challenges, and TOTP checked with proper semantics?
13. **TLS:** Does the endpoint accept 0-RTT early data? Are there non-idempotent operations to disallow?
14. **Retention:** Are replay markers kept long enough while still having cleanup?
15. **Observability:** Are metrics emitted for detected replays, expired challenges, collisions, consumption conflicts, and storage outages?
16. **Privacy:** Do logs avoid raw nonces, assertions, tokens, and sensitive data?

## 19. Applied Exercise

A payment API uses HMAC to verify requests. The client sends method, path, timestamp, body, and signature. The API allows up to 5 minutes of timestamp skew but has no nonce or replay cache. A valid transfer request is captured and resent three times within 5 minutes. The API runs on 4 instances, each with its own local cache. Webhooks from the payment provider may also be retried multiple times with the same event ID.

**Requirements:**

1. Explain why HMAC and the current timestamp window fail to prevent replay.
2. Design a canonical request containing method, path, audience, timestamp, nonce, and body digest.
3. Describe how the client generates a nonce and includes it in the signed content.
4. Design a shared replay store across the four instances and an atomic consumption operation.
5. Bind the nonce to client/key ID, session or transaction, endpoint, and payload.
6. Distinguish the request nonce from the payment transaction's idempotency key.
7. Design webhook deduplication using event ID within a business transaction.
8. Define TTL, clock skew, retention, and behavior when the replay store is unavailable.
9. Write tests for two concurrent requests, requests sent to different nodes, altered payload, replay within 5 minutes, and webhook retries.
10. Propose metrics to detect replays, storage outages, and duplicate consumer processing.

**Self-Assessment Hints:** HMAC proves the request was created by a party with the key and was not altered; it does not prove the request was never sent before. Timestamps only bound the replay window. Nonces must be signed along with the payload, stored in a shared replay store, and consumed once. Idempotency keys/event IDs remain stable across retries so business logic executes effects only once.

---

**Key Point:** Replay-protection nonces are effective only when **generated with sufficient randomness, bound to the right context and payload, time-limited, tracked by the verifier, and consumed atomically once**. Timestamps limit freshness but do not prevent replay within the window; signatures/MACs protect authenticity but do not prevent resending old messages. Distributed systems must use replay state with appropriate consistency, while business retries require separate idempotency/deduplication.
