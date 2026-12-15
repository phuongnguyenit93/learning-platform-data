# Challenge Freshness — Ensuring Challenges Belong to the Current Transaction

An administrative API requires clients to sign requests with a private key. The server verifies a valid signature and accepts a command to change the recovery email. A few minutes later, an attacker replays the exact captured request. The signature remains valid because the content has not changed; if the server does not check that the request is fresh and unused, the same command may execute again. This is a replay attack: the attacker does not need to break cryptography—only replay a valid message in a context the server still accepts.

**Challenge freshness** is the property ensuring that an authentication proof or request was generated in response to a fresh, still-valid challenge bound to the right current transaction. A challenge typically contains a random nonce issued by the server; the client or authenticator includes the challenge in signed or authenticated data. The server verifies the response, checks that the challenge matches the right transaction, audience, purpose, and lifetime, and accepts it only once.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this lesson helps learners distinguish freshness from authenticity and integrity; understand nonces, timestamps, counters, and sequence numbers; design replay caches with atomic operations; handle clock skew and concurrency; and apply these principles to WebAuthn, OIDC, TOTP, HMAC request signing, and sensitive APIs. The goal is to prevent a previously valid proof from being reused to log in, alter credentials, or perform unintended actions.

## 1. What Problem Does Freshness Solve?

A valid digital signature or MAC proves that a message was created by a party holding the corresponding key and that the content was not altered under the chosen mechanism. It does not by itself prove that the message was just created, has never been sent before, or still belongs to the current transaction.

Example:

1. A user confirms adding a new passkey.
2. The server issues a challenge and the browser sends a validly signed assertion.
3. The server accepts the assertion without marking the challenge as used.
4. An attacker replays the captured assertion.
5. If the server accepts it again, the same proof could complete another operation or another authentication attempt.

Challenge freshness prevents this scenario by forcing responses to bind to a fresh value backed by server-side state. That value must be verified at the right endpoint, for the right subject, and for the right purpose.

### 1.1. Distinguishing Properties

| Property | Question | Commonly Used Mechanisms |
| --- | --- | --- |
| **Authenticity** | Who created the message or is proving key control? | Digital signature, MAC, authenticator |
| **Integrity** | Was the content altered after signing/MACing? | Digital signature, HMAC, AEAD |
| **Freshness** | Does the proof belong to the current transaction and remain within its lifetime? | Challenge, nonce, timestamp, counter |
| **Anti-replay** | Has the proof already been used before? | One-time consumption, replay cache, sequence tracking |
| **Idempotency** | Does retrying the same operation create unintended additional effects? | Idempotency key and stored operation result |
| **Authentication age** | Did the user authenticate recently? | Auth time, `max-age`, reauthentication policy |

These properties complement one another. A valid HMAC does not replace a nonce; a valid timestamp does not replace a replay cache; an idempotency key does not prove the sender is authenticated; a live session does not prove the user just completed step-up authentication.

## 2. Replay Threat Model

An attacker can capture a valid message from a browser, proxy, mobile app, API client, webhook, or internal protocol. They then resend that message:

- Within the same time window the server still accepts.
- After the user has logged out or the credential has been revoked.
- To a different account, tenant, endpoint, or audience if the request is not context-bound.
- Concurrently across multiple connections to exploit race conditions.
- From another region or server instance that does not yet share used state.
- After clock skew, cache flushes, or system failovers.

### Assets and Consequences

| Asset / Operation | Consequence of Successful Replay |
| --- | --- |
| Login assertion or MFA response | Re-authenticating without fresh user interaction |
| Password reset / recovery approval | Altering credentials or completing recovery unintentionally |
| Passkey enrollment assertion | Binding an authenticator to an account using old proof |
| HMAC-signed API request | Repeating state transitions, privilege updates, or resource creation |
| Signed webhook | Processing a single event multiple times |
| TOTP code | Reusing an already-accepted code within the same time step |
| OAuth/OIDC callback | Reusing a callback or splicing a response into another login transaction |
| Sequence-protected device message | Replaying old commands to a device or service |

### 2.1. Common Replay Forms

1. **Exact replay:** Resending the exact captured message or assertion.
2. **Delayed replay:** Holding a message and resending it after some time.
3. **Concurrent replay:** Sending multiple copies almost simultaneously so two requests both pass checks.
4. **Cross-context replay:** Using proof from one account/client/tenant/purpose in another context.
5. **Cross-protocol replay:** Reusing a response at another endpoint or protocol due to missing domain separation.
6. **Stale challenge:** Using a challenge that has expired or been superseded.
7. **State rollback replay:** Exploiting lost cache data, slow replicas, or backup restores to make used state disappear.

A replay-protection system must address both the protocol and the state implementation. Merely adding a timestamp field to a payload is insufficient.

## 3. Nonces and Challenges

A **nonce** (number used once) is a value designed to be used only once within a defined scope. In challenge-response, the server generates a fresh challenge; the client includes the challenge in signed or MAC-protected data. The server verifies that the response contains the expected pending challenge and that the challenge has not been consumed.

### 3.1. Challenge Requirements

- **Unpredictable:** Generated with a CSPRNG; never use timestamps, public counters, or incrementing IDs as secret nonces.
- **Unique in scope:** Extremely low collision probability within the key, client, or transaction scope.
- **Short-lived:** Has a TTL matching the time needed to complete the transaction.
- **Bound to context:** Tied to subject/account, client, tenant, audience, purpose, method, and transaction.
- **Authenticated:** Included in signed/MAC-protected data or protected by the authentication protocol.
- **Single-use:** State is consumed atomically upon successful acceptance.
- **Unambiguous:** Clear encoding and canonicalization, avoiding multiple representations for the same message.

A random nonce of 128 bits or more typically provides a sufficiently large space for many systems; 256 bits is a common, straightforward choice when using a CSPRNG. The exact size must fit the protocol and data limits. Large length does not fix missing context binding or failure to persist used state.

### 3.2. Context Binding

A challenge record may include:

| Field | Purpose |
| --- | --- |
| **challenge_hash / challenge_id** | Challenge reference; avoids storing raw secrets if unnecessary |
| **subject_ref** | Expected account or principal |
| **client_id** | Application that initiated the transaction |
| **tenant_id** | Tenant/realm scope |
| **audience** | Endpoint or service allowed to accept |
| **purpose** | Login, step-up, enrollment, recovery, or specific action |
| **method** | WebAuthn, HMAC, MFA, or chosen method |
| **issued_at / expires_at** | Issuance and expiration timestamps |
| **consumed_at / revoked_at** | One-time usage and revocation state |
| **transaction_id** | Link to server-side transaction |
| **policy_version** | Policy under which the challenge was issued |

Never take subject, audience, or purpose from the response and blindly trust it. The server must retrieve expectations from the previously created transaction and compare them against the proof.

### 3.3. A Challenge Is Not a Session

A challenge only grants permission to answer a specific challenge. It must not grant API access, replace a session cookie, or establish that a user is logged in. After a valid response, the server makes an authentication decision and creates a separate session per policy.

## 4. Timestamps and Clock Windows

A timestamp indicates roughly when a message was created. The server can accept a request only if the timestamp falls within an allowed window:

\[
|t_{server} - t_{request}| \leq \Delta
\]

Where \(\Delta\) is the clock-skew window. For example, an internal system might tolerate a few minutes of drift, but the value must be based on infrastructure, protocol, and threat model.

### 4.1. Timestamps Alone Do Not Prevent Replay

If an attacker captures a request whose timestamp is still inside the valid window, they can resend that request multiple times before the window closes. A timestamp bounds message age; it does not prove the message has never been accepted before.

Combine:

- Timestamp to bound request age.
- Unique nonce to distinguish each request.
- MAC/signature to protect timestamp, nonce, and payload.
- Replay cache to reject nonces that have already been accepted.

### 4.2. Clock Skew and Synchronization

- Synchronize servers using a trusted time source; monitor NTP drift and clock steps.
- Use UTC in protocols and audits.
- Never use client clocks as an authoritative time source.
- Choose a window wide enough to tolerate network latency without unduly extending replay opportunity.
- Monitor clock rollbacks/forward jumps and enforce safe behavior when thresholds are exceeded.
- Use monotonic clocks for internal in-process timeouts; use UTC timestamps for exchanged and persisted data.

If overly wide future timestamps are permitted, attackers can send requests that remain acceptable longer than intended. If the window is too narrow, legitimate users experience errors due to device clock drift or slow networks. Handle clock errors separately rather than automatically disabling anti-replay to fix errors.

## 5. Counters and Sequence Numbers

A monotonically increasing counter can prevent replay without storing random nonces for every message. The server stores the most recently accepted value and rejects values older than or equal to that value.

### 5.1. Monotonic Counter

For each credential or key:

\[
counter_{received} > counter_{lastAccepted}
\]

Update the counter only once the message has been authenticated and accepted. Updates must be atomic so two concurrent requests cannot both be accepted.

### 5.2. Out-of-Order Messages

In protocols with concurrent messages, requiring strictly increasing counters can reject valid delayed messages. A sliding window/bitmap can be used:

- Store the highest seen sequence.
- Maintain a bitmap of sequences within the recent window.
- Reject sequences already marked.
- Accept fresh sequences within the window per policy.
- Reject sequences that are too old or exceed future limits.

This is a trade-off between reordering tolerance and state complexity. Window size, rollover, reset, and cross-node synchronization must be clearly defined.

### 5.3. HOTP and TOTP

- **HOTP** uses a counter; the server searches for a matching counter within a bounded look-ahead window and updates the counter after verification.
- **TOTP** replaces an explicit counter with a time step. A code can be valid within a time window; without storing used state, the code can be replayed within the same time step.
- For TOTP, store the most recently accepted time step/counter per credential and update it once via an atomic operation.
- If a multi-step clock window is allowed, prevent re-accepting the same time step across parallel requests.

TOTP is not phishing-resistant like WebAuthn because users can enter the code into a spoofed site during its validity period. Replay prevention only stops reusing an already-consumed code on the same system; it does not stop an attacker from relaying a code in real time.

## 6. One-Time Consumption and Replay Cache

The server must remember which challenges or nonces have already been accepted. This can use database unique constraints, atomic conditional updates, Redis `SET NX` with TTL, or a dedicated replay cache.

### 6.1. Processing Rules

1. Check request structure and limits.
2. Load the pending transaction/challenge and check expiry/context.
3. Verify the signature/MAC or assertion.
4. Atomically claim/consume the challenge so only one request wins.
5. Execute the action and write the audit log in the same transaction or via a consistent idempotent mechanism.
6. Reject subsequent duplicates.

The order must balance DoS and race conditions. If consumed before signature verification, an attacker can send invalid payloads while knowing a challenge and burn the challenge. If verified first without atomic consumption, multiple concurrent requests can pass together. A common pattern is cryptographic verification first, then atomic claim, then action execution with proper transactions/idempotency.

### 6.2. Database Unique Constraint

Example replay record table with a unique key on principal/key scope and nonce:

~~~sql
CREATE TABLE accepted_nonce (
    principal_ref VARCHAR(128) NOT NULL,
    nonce_hash VARCHAR(128) NOT NULL,
    accepted_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    PRIMARY KEY (principal_ref, nonce_hash)
);
~~~

When accepting a request, insert the record. If the primary key already exists, the request is a replay. TTL cleanup deletes records only after no server will still accept the corresponding timestamp or challenge. Never purge early just to save storage.

### 6.3. Atomic Redis Pattern

A cache can use an operation like `SET key value NX EX ttl`: create the key only if it does not exist and attach a TTL in a single atomic operation. If the key already exists, reject the replay.

Keys should be namespaced by protocol, principal/key ID, audience, and nonce digest. Never use raw credentials or secret tokens as key names that might appear in telemetry. Redis persistence, replication, eviction, and failover must be evaluated; lost cache data can allow old nonces to be accepted again.

### 6.4. Replay Cache TTL

The TTL must cover the entire period during which a request could still be accepted:

- Challenge lifetime.
- Timestamp acceptance window and clock skew.
- Network retries or queue delays permitted by policy.
- Replication/region lag if applicable.

If the server accepts timestamps skewed up to 5 minutes, replay records must not be deleted after only 60 seconds. Better yet, compute TTL from the challenge's expiry or from the end of the acceptance window.

## 7. Concurrency, Distributed Systems, and Failover

Replays often exploit race conditions: two identical requests hit two different instances almost simultaneously. Both read unused state, both verify the signature, and both execute the action if there is no atomic claim.

~~~mermaid
sequenceDiagram
    participant A as Attacker / Client
    participant N1 as Server instance 1
    participant N2 as Server instance 2
    participant C as Shared replay store
    A->>N1: Signed request + nonce N
    A->>N2: Replay same request + nonce N
    N1->>N1: Verify signature
    N2->>N2: Verify signature
    N1->>C: Atomic insert (principal, N)
    N2->>C: Atomic insert (principal, N)
    C-->>N1: Insert success
    C-->>N2: Unique conflict
    N1->>N1: Execute action once
    N2-->>A: Reject replay
~~~

Deployment requirements:

- Replay state must be shared across all instances/regions that can accept the same credential.
- Use unique constraints or atomic primitives; read-then-write is insufficient.
- Define consistency model and failover behavior.
- Never fail open when the replay store is disconnected for sensitive operations.
- In active-active multi-region setups, design global uniqueness or key partitioning so the same nonce cannot be accepted in two regions.
- Treat eviction, backup restores, replication lag, and cache flushes as security-relevant events.
- Enforce cache size limits and rate limits so attackers cannot exhaust the replay store with random nonces.

If the replay store is unavailable, return a temporary error and ask the client to retry with a fresh challenge. Never bypass anti-replay to preserve availability for credential changes, privilege changes, or financial transactions.

## 8. Freshness in WebAuthn/Passkeys

In WebAuthn, the Relying Party (RP) generates a random challenge and sends it in `PublicKeyCredentialRequestOptions`. The authenticator generates an assertion bound to the challenge; the browser sends the assertion to the RP.

The server must check:

- The challenge in client data matches the server-side pending challenge exactly.
- The challenge is not expired, revoked, or already consumed.
- The client data type is assertion for authentication, not a different ceremony.
- Origin matches an origin allowed by the RP.
- RP ID hash matches the configured RP ID.
- The assertion signature is valid against the registered public key.
- Credential ID/user handle maps to the right account and policy.
- User presence and user verification meet requirements.
- The challenge is consumed atomically before creating a session.

The challenge must be bound to the login transaction and browser context. Never accept a client-chosen challenge and treat it as a fresh challenge. Never accept an assertion for account A in a transaction authenticating account B.

### Signature Counter Is Not the Sole Mechanism

WebAuthn authenticators may provide a signature counter to help detect certain cases of credential cloning. However, counters may always be 0 or fail to increment monotonically on synced passkeys. Therefore:

- Challenge freshness and one-time consumption remain the primary control against assertion replay.
- Counters are a supplemental signal depending on authenticator type.
- Do not reject all passkeys solely because the counter does not increment when the credential model does not guarantee monotonic counters.
- Log anomalies and combine them with risk policies.

## 9. Freshness in OIDC and Federation

OIDC uses multiple values with distinct roles:

- **state:** Binds the callback to the RP-initiated authorization request, preventing login CSRF and response injection.
- **nonce:** Binds the ID token to the authentication request; the RP verifies `nonce` inside the ID token.
- **PKCE:** Binds the authorization code to the client's code verifier.
- **iat/exp:** Token issuance time and expiration time.
- **auth_time/max_age:** Indicates when the user authenticated and requests recent authentication when policy requires.

The RP must verify signature, issuer, audience, authorized party where applicable, expiry, `nonce`, and `state` strictly per protocol. An `iat` in the past does not by itself prove the token was already used; replay detection also depends on `nonce`/`state` and how the RP manages transactions.

If an application requires recent authentication for sensitive actions, use a reauthentication/`max_age` policy and verify authentication time. Do not confuse a newly issued token with the user having just re-entered credentials: a refresh token can mint a fresh token without new authentication interaction.

## 10. Freshness in HMAC-Signed API Requests

With API request signing, client and server share a secret key. The client signs a canonical representation containing enough information so the signature cannot be transplanted to another request:

- Key ID or principal reference.
- HTTP method.
- Canonical path and query.
- Audience/host/service.
- Body hash.
- Timestamp.
- Unique nonce.
- Content type or critical headers per protocol.

Illustrative conceptual structure:

~~~text
METHOD
CANONICAL_PATH_AND_QUERY
AUDIENCE
BODY_SHA256
TIMESTAMP
NONCE
~~~

Server:

1. Resolve the key from the registered key ID and verify the key is active.
2. Check timestamp within the clock window.
3. Canonicalize the request in one unambiguous way.
4. Recompute HMAC and compare in constant time.
5. Check that the nonce does not exist in the replay cache for the key/principal scope.
6. Atomically record the nonce.
7. Execute the action per idempotency/transaction policy.

Timestamp and nonce must both be inside the signed portion. If the nonce sits in a header omitted from the canonical string, an attacker can swap the nonce to evade the replay cache while keeping the old signature.

Never canonicalize differently between client and server. Differences in percent-encoding, query parameter ordering, header whitespace, path normalization, or body serialization can cause verification errors or request-binding vulnerabilities.

## 11. Freshness in TOTP, Webhooks, and Message Queues

### TOTP

TOTP is based on time steps. Servers typically allow a small window to tolerate clock drift, but must store the most recently accepted time step or set of used codes within the valid range. A code must not be accepted twice simply because it is still inside the time window.

### Webhooks

Webhook providers should sign payloads and timestamps. Receivers verify signature, timestamp window, and that the event ID/delivery ID has not been processed. Since providers may retry legitimate webhooks, receivers need idempotency by event ID: for an already-processed event, return an appropriate response without repeating side effects. That is duplicate-delivery handling; it does not mean accepting an old signature for a different event.

### Message Queues

Messages need a message ID, producer identity, audience/topic, creation time, and sequence/version when appropriate. Consumers store processed IDs or sequences under appropriate retention. Legitimate queue redeliveries must be handled idempotently; old messages from untrusted producers or outside retention must be rejected per policy.

## 12. TLS and Transport-Layer Replay

TLS protects connection confidentiality and integrity, but does not replace all application-layer anti-replay mechanisms. A request can be replayed over a new connection if the application does not bind transactions and processed state.

TLS 1.3 0-RTT early data exhibits replayability in certain deployments. Servers and reverse proxies must enforce anti-replay policies; do not use early data for state-changing operations such as login completion, password reset, MFA enrollment, privilege changes, or non-idempotent transactions without proper anti-replay guarantees. Early data can be rejected on sensitive endpoints or clients required to resend after handshake completion.

TLS sequence numbers protect records within one connection; they are not application nonces shared across connections and do not replace one-time challenges.

## 13. Freshness, Idempotency, and Retries

Networks can drop a response after the server has processed a request. The client does not know whether the operation completed and resends. This is a legitimate retry scenario, yet superficially resembles replay.

Distinguish:

- **Credential replay:** Reusing already-consumed authentication proof; must be rejected.
- **Retry of same operation:** Client resends the same operation ID to retrieve the stored result; can return the old result without re-running side effects.
- **New operation:** Requires a fresh challenge/nonce, even if the payload closely resembles an old request.

An idempotency key must be bound to principal, endpoint, payload digest, and operation result. Do not use an idempotency key in place of a challenge nonce; it prevents repeated side effects rather than proving a fresh request.

If an action requires atomicity, persist the replay claim, operation result, and data changes in the same transaction. For side effects outside the database, use a transactional outbox, idempotent consumer, or workflow state machine to avoid scenarios where a token is consumed yet the action is duplicated or lost.

## 14. Java: Issuing Challenges and Consuming Once

The example below is illustrative Java pseudocode. The repository must guarantee atomicity via unique constraints or conditional updates in a shared database/replay store.

~~~java
record ChallengeRecord(
    String challengeHash,
    String subjectRef,
    String clientId,
    String audience,
    String purpose,
    Instant expiresAt,
    Instant consumedAt
) {}

String createChallenge() {
    byte[] random = new byte[32];
    secureRandom.nextBytes(random);
    return Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(random);
}

ChallengeRecord issueChallenge(
        String rawChallenge,
        LoginTransaction tx) {

    return challengeRepository.insert(
        sha256(rawChallenge),
        tx.subjectRef(),
        tx.clientId(),
        tx.audience(),
        tx.purpose(),
        clock.instant().plus(CHALLENGE_TTL)
    );
}
~~~

When receiving a response:

~~~java
AuthenticationResult verifyResponse(
        String rawChallenge,
        SignedResponse response,
        LoginTransaction tx) {

    ChallengeRecord challenge =
        challengeRepository.findByHash(sha256(rawChallenge));
    if (challenge == null || challenge.expiresAt().isBefore(clock.instant())) {
        return AuthenticationResult.staleChallenge();
    }

    if (!challenge.subjectRef().equals(tx.subjectRef())
            || !challenge.clientId().equals(tx.clientId())
            || !challenge.audience().equals(tx.audience())
            || !challenge.purpose().equals(tx.purpose())) {
        return AuthenticationResult.contextMismatch();
    }

    if (!signatureVerifier.verify(response, challenge)) {
        return AuthenticationResult.invalidProof();
    }

    // Only one concurrent request can transition the challenge from unused to consumed.
    boolean claimed = challengeRepository.consumeIfUnused(
        challenge.challengeHash(), clock.instant()
    );
    if (!claimed) {
        return AuthenticationResult.replayed();
    }

    return authenticationPolicy.complete(tx, response);
}
~~~

This is pseudocode; in production:

- Do not accept an arbitrary raw challenge from the client as the source of truth; use a transaction reference to locate the server-side challenge.
- Ensure the signature verifier checks all required context and payload, not just part of the message.
- Consume atomically after proof validation; handle races between verification and consumption.
- Bind completion with database transactions/idempotency so side effects are not duplicated.
- Use synchronized clocks, appropriate TTLs, and cleanup.
- Never log raw challenges, sensitive signed responses, or secret keys.
- Never fail open if the replay store is unavailable for sensitive actions.

## 15. Challenge Freshness Test Matrix

| Scenario | Expected Result |
| --- | --- |
| Fresh random challenge issued | Has entropy, TTL, and context binding |
| Challenge guessed or derived from timestamp | Test detects weak random source |
| Response contains wrong challenge | Rejected |
| Correct challenge but expired | Rejected per server clock |
| Correct challenge but wrong purpose | Rejected for context mismatch |
| Account A's challenge used for account B | Rejected |
| Challenge from different client/tenant | Rejected |
| Valid assertion/HMAC sent first time | Accepted once if policy passes |
| Exact request resent | Rejected as replay |
| Two copies hit two instances concurrently | Only one request claims the challenge |
| Replay cache unavailable | Rejected or temporary error per policy; never fail open |
| Replay cache flushed/failed over | Alerted and anti-replay state preserved per design |
| Timestamp within window but nonce used | Rejected |
| Timestamp outside clock window | Rejected |
| Client clock skewed within allowed drift | Handled per defined window |
| TOTP same time step submitted twice | Only first submission accepted |
| Old HOTP counter resubmitted | Rejected |
| Out-of-order sequence in sliding window | Accepted/rejected per defined bitmap policy |
| WebAuthn assertion with wrong origin/RP ID | Rejected even if signature or payload looks valid |
| OIDC `state`/`nonce` spliced from another transaction | Callback/token rejected |
| TLS 1.3 early data sends sensitive action | Not processed as a safe fresh request if endpoint lacks anti-replay |
| Client retries operation after timeout | Returns stored idempotent result, no duplicate side effects |
| Replay record deleted before acceptance window ends | Test detects reopened replay window |
| Raw challenge or token appears in logs | Redaction test fails and blocks logging |

### Practice Scenario

An internal API receives commands to change an MFA factor. The client signs requests with HMAC using a shared secret. The payload has a timestamp but no nonce. The server accepts timestamps skewed up to 5 minutes. Two API instances maintain separate local replay caches. A valid request is captured and sent concurrently to both instances within 30 seconds; both return success.

**Requirement:** Redesign the protocol and implementation.

**Analysis Guide:**

1. Timestamps only limit request age; they do not prevent replay within the 5-minute window.
2. Add a unique CSPRNG nonce; include nonce, timestamp, method, canonical path/query, audience, and body digest in the HMAC canonical string.
3. Bind key ID/principal, tenant, endpoint, and purpose; do not allow signatures to work across services or operations.
4. After verifying HMAC and timestamp, atomically claim the nonce in a shared replay store or database with a unique constraint.
5. Set the replay record's TTL to cover the entire timestamp acceptance window plus clock skew; do not use independent local caches.
6. Store operation ID/idempotency result so clients can retry on lost responses without running side effects twice.
7. If the shared replay store is unavailable, temporarily reject MFA-change operations; never bypass anti-replay.
8. Audit principal, request reference, nonce digest, outcome, and policy version; never log shared secrets or raw credentials.

## 16. Self-Check Questions

1. **Does a valid signature prove a request is fresh?** No. It proves the signing source and integrity; freshness requires challenges/timestamps/counters and anti-replay state.
2. **Does a timestamp alone prevent replay?** No. Old requests can still be replayed within the clock window.
3. **What must a nonce be bound to?** Subject, client, tenant, audience, purpose, transaction, and an appropriate lifetime.
4. **Why is atomic consumption necessary?** So two concurrent requests cannot both observe an unused challenge and both execute the action.
5. **Why must a replay cache be shared across instances?** If each node keeps separate state, the same request can be accepted once per node.
6. **Does TOTP prevent replay automatically?** No. The server must record used time steps and prevent codes from being accepted repeatedly within the window.
7. **Does an idempotency key replace a nonce?** No. Idempotency avoids duplicate side effects on retries; nonces/challenges prove proof has not been reused.
8. **Why does TLS 1.3 0-RTT require a separate policy?** Early data may be replayable in certain deployments; state-changing operations require anti-replay or must be rejected in early data.

**Key Takeaway:** Freshness does not come from a valid signature or a recent timestamp alone. Generate unpredictable challenges, bind them to the right subject/client/audience/purpose, protect the challenge inside a signature or MAC, enforce TTLs, and consume atomically using shared replay state. Combine nonces with timestamps/counters as needed, distinguish replays from idempotent retries, and never fail open for sensitive actions when anti-replay mechanisms fail.
