# Replay Attack — Detecting and Preventing Authentication Message Replay

## Learning Objectives

After this lesson, you will be able to explain replay attacks, distinguish proof integrity from freshness, design nonces/challenges/counters and replay caches, and protect tokens, assertions, OTPs, API requests, and transactions against being replayed.

> **Chapter:** Replay Protection  
> **Topic:** Replay Attack  
> **Scope:** Security Authentication Fundamentals — understanding how valid authentication messages are captured and replayed, designing freshness, nonces, challenges, counters, one-time consumption, and idempotency; protecting tokens, sessions, federation, and transactions from replay.

## 1. What is a Replay Attack?

A **replay attack** is an attack in which an attacker captures a previously valid message, proof, token, or request and resends it so that the system executes or accepts it again. The replayed content may still carry a valid signature or MAC, but it is stale, has already been used, or no longer belongs to the current transaction.

Example: A user confirms a money transfer transaction using a valid challenge. An attacker captures the confirmation request and resends it multiple times. If the server only verifies the signature without recording that the challenge has already been used, a single confirmation may be executed multiple times.

Replay can target:

- Passwords or OTPs transmitted over an authentication channel;
- Challenge-response flows and device signatures;
- Authorization codes, ID tokens, or federated assertions;
- Signed API requests;
- Stolen cookies/session tokens or bearer access tokens;
- Recovery links, reset tokens, and invitations;
- Business commands with side effects such as money transfers, privilege grants, or resource creation.

Replay does not necessarily reveal the original secret to the attacker. The attacker only needs to obtain a valid message and find a way to make the system accept it again in a different context or at a different time.

## 2. How Does Replay Differ from Other Attack Types?

| Attack Type | How It Works | Key Difference |
| --- | --- | --- |
| **Replay** | Resends a previously valid message/proof | Exploits the system's failure to recognize stale proof |
| **Forgery** | Fabricates a forged message or signature | Attempts to create new proof without a valid key |
| **Tampering** | Modifies the contents of a request/token | Alters data in transit or in storage |
| **Phishing** | Tricks a user into providing credentials or approvals | Obtains fresh proof from the user via a spoofed interface |
| **Credential stuffing** | Tries credentials leaked from another service | Uses known username/password pairs |
| **Session hijacking** | Takes over an active cookie/token/session | Uses the privileges of a valid session; may involve replaying a token |
| **Relay attack** | Forwards authentication interactions between two parties | May combine replay or real-time forwarding |

A valid signature can rule out tampering, but it does not rule out replay. An unexpired access token may be properly signed yet still be replayed if an attacker steals the bearer token. Therefore, you must verify integrity, issuer, audience, lifetime, and freshness/consumption state of the proof.

## 3. Why Doesn't a Valid Signature Prevent Replay?

Suppose a client sends a message M along with a signature:

`````````text
signature = Sign(privateKey, M)
`````````

The server verifies the signature using the public key. If an attacker captures both M and signature and resends them intact, verification still succeeds. A signature proves that the message was signed by a party controlling the private key and has not been altered; it does not by itself indicate whether the message has already been accepted previously.

Similarly, a valid MAC only proves that the party creating the message holds the matching MAC key and that the data has not been modified. Without freshness or anti-reuse state, the same MAC can be submitted multiple times.

### Two Properties That Must Be Separated

- **Integrity/authenticity:** Has the content been modified, and did it come from a trusted source?
- **Freshness/uniqueness:** Does the proof belong to the current transaction, is it still valid, and has it not yet been consumed?

A secure design generally requires both. Using a timestamp without signing the timestamp is insufficient because an attacker can alter the time. Signing a nonce without the server storing consumption state is also insufficient because an old nonce can be resent.

## 4. Replay Model and Exploitation Conditions

Replay typically requires one or more of the following conditions:

1. An attacker can observe, steal, or store a valid message;
2. The message is not tightly bound to a specific session/transaction;
3. The server does not check freshness or does not store used state;
4. The same proof is accepted across multiple endpoints, audiences, or tenants;
5. The replay occurs while the token/challenge is still valid;
6. Multiple servers do not share consistent anti-replay state;
7. The request has side effects without idempotency or deduplication.

### Where Replay Can Occur

`````````mermaid
flowchart TD
    A["Valid message/proof"] --> B["Attacker captures or steals"]
    B --> C{"Does proof have freshness and binding?"}
    C -- "No" --> D["Resend request"]
    D --> E{"Does server check used state?"}
    E -- "No" --> F["Replay may be accepted"]
    E -- "Yes" --> G["Reject already-consumed proof"]
    C -- "Yes" --> H["Check nonce, audience, time, transaction"]
    H --> I{"Matches and still fresh?"}
    I -- "No" --> G
    I -- "Yes" --> J["Atomically consume then process"]
`````````

## 5. Fundamental Replay Protection Mechanisms

No single mechanism fits every protocol. Commonly used techniques include:

| Mechanism | How It Works | Suitable For |
| --- | --- | --- |
| **Nonce** | Unique random value bound to a transaction | Challenge-response, OIDC, API proof |
| **Timestamp** | Accepts requests within a narrow time window | Signed requests, time-bounded assertions |
| **Sequence number/counter** | Accepts new sequence numbers against stored state | Ordered protocols, authenticator counters |
| **One-time token/code** | Token can be consumed only once | Authorization codes, recovery codes, reset links |
| **Challenge-response** | Server generates a fresh challenge; client signs or proves possession | Device authentication, WebAuthn |
| **Replay cache** | Stores accepted IDs/nonces to reject repeats | Assertions/tokens/requests with unique identifiers |
| **Idempotency key** | Identifies retries of the same business operation | Payments/APIs with side effects |
| **Sender-constrained token** | Binds a token to the client's key | mTLS-bound access tokens, DPoP |

Mechanisms can be combined. A timestamp bounds the replay window; a nonce or unique ID distinguishes individual requests; a replay cache prevents the same ID from being accepted twice.

## 6. Nonce: Generation, Binding, and Consumption

A nonce is a value used once or once per transaction, typically generated using a cryptographically secure random number generator (CSPRNG). Its goal is to ensure that an old request cannot be reused in a new transaction.

### Requirements for a Nonce

- Sufficiently high entropy and unpredictable;
- Generated by an authoritative party, typically the server;
- Bound to subject/session, audience, purpose, or transaction;
- Has an expiration time;
- Stored on the server if state tracking is needed;
- Accepted only once;
- Consumed atomically so that two concurrent requests cannot both succeed;
- Never reused after the transaction completes or expires.

A nonce does not necessarily have to remain secret after issuance; its value lies in freshness and uniqueness. However, an attacker must not be allowed to choose the nonce themselves or swap the nonce without invalidating the signature/proof.

### Pseudocode for Challenge Creation and Verification

`````````
createChallenge(subject, session, purpose):
    nonce = secureRandomBytes()
    challenge = {
        nonce: nonce,
        subjectRef: subject.reference,
        sessionRef: session.reference,
        audience: expectedService,
        purpose: purpose,
        expiresAt: now + shortLifetime,
        status: PENDING
    }
    store(challenge)
    return challenge

verifyAndConsume(challengeId, signedProof):
    challenge = load(challengeId)
    require(challenge.status == PENDING)
    require(now < challenge.expiresAt)
    require(proofBindsNonceSubjectAudiencePurpose(signedProof, challenge))
    require(verifySignature(registeredPublicKey, signedProof))
    require(atomicTransition(challenge, PENDING, CONSUMED))
    return ACCEPT
`````````

This is conceptual pseudocode. The `atomicTransition` operation must be guaranteed by an appropriate storage/transaction primitive; checking the status and then updating it in two non-atomic operations can create a race condition.

## 7. Timestamp and Time Windows

A timestamp allows rejecting requests that are too old or unreasonably far in the future. Requests typically carry a signed/MAC-protected timestamp; the server compares it against the current time and accepts it only within a configured window.

### Advantages

- Does not require storing every request ID indefinitely;
- Easy to apply to signed API requests;
- Limits how long a stolen message remains useful;
- Can be combined with a request ID to prevent replay within the window.

### Limitations

- Client/server clocks may drift;
- A valid request can still be replayed multiple times within the window;
- Clock rollback or time synchronization errors can affect verification;
- If the timestamp is not signed/MAC-protected, an attacker can modify it;
- Overly wide windows increase the duration in which replay can occur.

### Clock Skew

The system should synchronize server time using a trusted source, store UTC, allow a small clock skew per the threat model, monitor drift between occurred time and receive time, reject timestamps too far in the future, and combine timestamps with nonces/request IDs and a replay cache.

A timestamp limits time; it does not replace uniqueness. A request signed at 10:00 can still be resent at 10:01 if the window allows it and the server has not marked that request as used.

## 8. Sequence Numbers and Counters

A sequence number/counter is an incrementing or ordered value used to detect stale messages.

### How It Works

- Client and server maintain a counter;
- Each valid request uses a new counter;
- The server checks the counter against stored state;
- Reused counters or counters below the acceptance threshold are rejected according to the protocol.

Counters can detect old requests without retaining every nonce, but require handling packet loss, out-of-order requests, multiple devices, counter resets/restores, and state across multiple server nodes.

### WebAuthn signCount

An authenticator may provide a signature counter in authenticator data. An RP can use counter changes as a signal to detect credential cloning for certain types of authenticators. However, some authenticators always return 0; synced passkeys can be used across multiple devices where counters do not increment in a simple model. The RP must follow WebAuthn semantics and use the counter appropriately as a risk signal.

WebAuthn prevents replay primarily through a fresh RP-generated challenge bound to the ceremony and verification of origin/RP ID; it does not rely solely on `signCount`.

## 9. One-Time Tokens and Atomic Consumption

Authorization codes, password reset tokens, invitation tokens, and recovery codes are typically designed for one-time use.

### Conditions

- The token has sufficiently high entropy;
- The token is bound to the correct subject, purpose, client/audience, and transaction;
- Has an expiry;
- The server stores pending/consumed state or a verifier;
- First use must consume the state atomically;
- The token must not be usable for another purpose;
- An already-consumed token must be rejected even if the request is sent to a different server node.

### Race Condition

Suppose two requests arrive within a few milliseconds:

1. Request A reads token `status=PENDING`;
2. Request B also reads token `status=PENDING`;
3. Both verify the token;
4. Both execute the side effect;
5. Only afterward is the status updated to `CONSUMED`.

The result is that a one-time token is accepted twice. Compare-and-swap, unique constraints, conditional updates, or appropriate serializable transactions must be used so that only one request wins.

### Consumption Pseudocode

`````````sql
UPDATE one_time_tokens
SET status = 'CONSUMED',
    consumed_at = CURRENT_TIMESTAMP
WHERE token_id = :token_id
  AND status = 'PENDING'
  AND expires_at > CURRENT_TIMESTAMP;
`````````

After the statement, the service must check that exactly one row was updated. If zero rows were updated, the token is expired, nonexistent, or already used. Consumption and side-effect creation must be coordinated via transactions or idempotent workflows to avoid states where the token is consumed without the business action executing, or where the business action executes twice.

## 10. Replay Cache in Distributed Systems

When multiple instances verify requests concurrently, the replay cache must operate consistently across nodes. If each node maintains its own in-memory cache, an attacker can send the same request to a different node.

### Replay Cache Design

Cache keys can be based on issuer/provider ID, token/assertion/request ID, audience/client, purpose/protocol, and tenant if namespacing is required. The TTL must be at least as long as the period during which the request can be accepted, plus clock skew and a safety margin. If the TTL is too short, a request can be replayed after the entry is evicted while the token is still valid.

### Operational Requirements

- Insert-if-absent or atomic set-if-not-exists;
- Shared cache or state store with appropriate consistency;
- Namespacing to prevent collisions across issuers/tenants/protocols;
- TTL aligned with `exp`/`notOnOrAfter` and policy;
- Fail-closed handling for cache outages on proofs at risk of replay;
- Monitoring of eviction, memory pressure, and replication lag;
- Never log raw tokens/secrets when recording cache keys.

If the system cannot check replay state, it must not silently skip checks for tokens or assertions requiring one-time semantics. It can temporarily reject requests or fall back to a designed backup state store; only low-risk operations may be permitted under explicit policy.

## 11. OAuth 2.0 and OpenID Connect

OAuth/OIDC has multiple points requiring replay protection because authorization responses and tokens can be stolen or replayed.

### Authorization Code

Authorization codes must be short-lived, bound to client ID and redirect URI, exchangeable only once, and bound to PKCE code challenge/verifier when used. If a code has already been exchanged successfully, subsequent exchange attempts must be rejected. PKCE mitigates code interception; one-time code semantics and binding prevent codes from being reused or redirected to another client.

### OIDC state, nonce, and PKCE

- **state** binds the authorization response to the client's browser transaction;
- **nonce** binds the ID token to the authentication request;
- **PKCE** proves the party exchanging the code holds the corresponding code verifier.

These values serve different purposes and must be managed separately. State/nonce must be randomly generated, bound to a transaction, and have an expiry. The client must mark the transaction completed so repeated callbacks do not create a second session.

### ID Token and Access Token

- ID tokens must have issuer, audience, lifetime, and nonce verified when a nonce was sent;
- Access tokens must be verified by the resource server for issuer, audience, scope, and profile;
- Stolen bearer access tokens can be replayed until they expire or are revoked;
- Sender-constrained tokens such as mTLS-bound tokens or DPoP can be used depending on architecture;
- Do not use an ID token in place of an access token at an API.

Not every token has one-time semantics. JWT access tokens can be used multiple times within their lifetime under the bearer token design; mitigating replay when stolen requires sender constraints, revocation, scoping, short lifetimes, and securing token storage.

## 12. SAML and Assertion Replay

A SAML assertion can contain authentication statements and attributes. If an assertion is stolen while still valid and the RP lacks replay detection, an attacker can replay the assertion to establish a session.

### Required Checks

- Verify signature against the IdP's trust configuration;
- Check issuer;
- Check audience restriction;
- Check recipient and destination;
- Check time conditions such as `NotBefore` and `NotOnOrAfter`;
- Check `InResponseTo` when part of an SP-initiated flow;
- Check that the assertion ID/message ID has not already been used;
- Store the assertion ID in the replay cache until the acceptance window expires;
- Verify the response/assertion matches the right request and the right SP.

A valid signature does not make an assertion immune to replay. The RP must retain accepted assertion IDs and reject duplicate IDs within the validity window.

### Unsolicited/IdP-Initiated SSO

In flows without a corresponding request from the SP, `InResponseTo` cannot be relied upon as in SP-initiated flows. Risks must be explicitly evaluated, remaining conditions checked, and the replay cache enforced. For sensitive applications, flows with request correlation should be preferred when the architecture supports them.

## 13. WebAuthn and Challenge-Response

WebAuthn is designed around a fresh challenge generated by the Relying Party. The authenticator signs data containing `clientDataHash` along with authenticator data; the RP verifies challenge, origin, RP ID hash, type, and signature.

### Replay Protection in the Authentication Ceremony

1. The RP generates a random challenge;
2. The RP stores the challenge bound to the transaction/session and expiry;
3. The browser passes the challenge to the authenticator via the WebAuthn API;
4. The authenticator generates an assertion signing the corresponding data;
5. The RP verifies the signature, challenge, origin, RP ID, and user verification conditions;
6. The RP consumes the challenge to reject stale assertions or repeated callbacks.

If the RP accepts an old challenge again, a valid assertion can be replayed. Therefore, the challenge must be marked as used once the ceremony completes.

### Distinguishing Challenge from signCount

A fresh challenge and origin/RP ID verification form the foundation of replay protection. `signCount` is only a supplemental signal under authenticator semantics; it cannot replace challenges and replay caches.

### Recovery and Registration

The registration ceremony also requires challenges and transaction binding. Do not allow an old attestation/credential creation response to be resubmitted to register a credential outside the transaction the user confirmed.

## 14. OTP, TOTP, and HOTP

OTP is often described as a one-time password, but generating a code from an OTP algorithm does not automatically guarantee the server accepts it only once.

### HOTP

HOTP is based on a secret and a counter. The verifier accepts a counter within a synchronization window and must then update the counter in a way that prevents reuse. If the counter is not updated atomically, the same code can be accepted concurrently.

### TOTP

TOTP is based on a secret and a time step. A code is typically valid for a period of time. If the verifier accepts the code multiple times within the same time step, that code can be replayed during its validity window.

### Controls

- Rate-limit attempt counts;
- Bound the time-step window;
- Store the accepted time step/code if strict one-time use is required;
- Consume atomically so concurrent requests cannot both succeed;
- Do not write OTPs or seeds to logs;
- Revoke and reprovision the seed when compromise is suspected;
- Do not rely on OTP alone as phishing-resistant proof.

SMS OTPs can also be replayed or relayed if an attacker obtains the code while valid. Using short lifetimes and rate limiting reduces risk but does not provide phishing resistance like passkeys.

## 15. API Request Signing, DPoP, and mTLS

APIs can use signatures to prove a request comes from a client controlling a key. However, if the signature does not bind request ID, timestamp, method, URI, and body digest, a valid request can be replayed.

### Signed Request

The signed message typically needs to bind:

- HTTP method;
- Target URI or canonical resource;
- Body digest;
- Timestamp;
- Nonce/request ID;
- Audience/service;
- Key identifier;
- Critical headers per profile.

The server verifies the signature, checks timestamp and that the request ID has not been used, and then consumes the request ID before executing side effects.

### DPoP

Demonstrating Proof of Possession (DPoP) binds access token usage to the client's key via a per-request proof JWT. The resource server checks claims and relationship to the access token per the profile, including method, URI, token hash, timestamp, `jti`, and `nonce` when required.

DPoP reduces the risk of a bearer token being used from a client lacking the private key. However, a proof JWT can also be replayed within the window if the verifier does not enforce appropriate replay detection on `jti`/proof and nonce rules.

### mTLS-Bound Token

An access token can be bound to the client's certificate. The resource server checks the client certificate when a request arrives. An attacker who steals only the token without the corresponding private key cannot easily use the token from another client.

mTLS does not by itself prevent replay from the compromised device/client itself or from an attacker controlling the private key. Token expiry, revocation, endpoint security, and authorization are still required.

## 16. Session Cookies and Bearer Token Replay

Cookies/session tokens and bearer access tokens are typically bearer credentials: anyone possessing the valid value can use it within the granted scope.

### Risks

- Cookies stolen via XSS, malware, browser profile compromise, or logs;
- Access tokens leaked in URLs, browser storage, crash reports, or telemetry;
- Refresh tokens copied from a device;
- Tokens sent to a resource server with the wrong audience;
- Sessions remaining active after user logout or account disablement because revocation does not propagate.

### Controls

- TLS and appropriate Secure/HttpOnly/SameSite cookie flags;
- Do not put tokens in URLs or logs;
- Protect browsers/devices and mitigate XSS/CSRF;
- Session ID rotation after authentication/step-up;
- Idle and absolute timeouts;
- Refresh token rotation and reuse detection per profile;
- Revoke sessions/tokens upon compromise or recovery;
- Sender-constrained tokens where appropriate;
- Narrow audience/scope and short lifetimes.

TLS protects data in transit between two connection endpoints, but does not prevent replay of a bearer token stolen from an endpoint, browser storage, or logs. Token lifecycle and endpoint devices must be protected.

## 17. TLS 1.3 0-RTT and Replay

TLS 1.3 supports early data (0-RTT) to reduce latency when a client reconnects. Early data has a replay risk property: certain deployment models allow the same early data to be replayed under specific conditions.

### Consequences

Operations with non-idempotent side effects should not be sent in early data unless the system has an appropriate anti-replay mechanism. For example, creating transactions, transferring funds, changing passwords, or granting privileges must be handled under a secure policy.

### Controls

- Disable early data for sensitive endpoints if unnecessary;
- Allow early data only for requests that are safe/idempotent by design;
- Use the TLS deployment's anti-replay mechanism where appropriate;
- Check application-level idempotency;
- Do not treat TLS 0-RTT as proof that the user recently re-authenticated.

Transport security and application replay protection are two separate layers; both must be evaluated.

## 18. Idempotency: Preventing Duplicate Business Execution

Idempotency is not the same as replay protection, though they are often used together.

- **Replay protection** determines whether an old proof/request has already been accepted;
- **Idempotency** ensures that retries of the same operation do not create duplicate side effects.

Example: A client sends a payment request, the server executes it, but the response is lost. The client retries with the same idempotency key. The server returns the stored result instead of debiting the account a second time.

### Idempotency Key Design

- Client sends a random key for one logical operation;
- Server binds the key to subject, tenant, endpoint, and request digest;
- Same key/same payload returns the stored result;
- Same key with a different payload must be rejected;
- Key is retained long enough to cover the retry window;
- State transitions and side effects are coordinated atomically.

Do not use an idempotency key in place of a nonce/challenge in authentication. A stable idempotency key may be intentionally reused to retry the same operation, whereas an authentication challenge must typically be single-use and never reused for another transaction.

## 19. Detection and Incident Response

Replay detection must record proof reuse without storing raw secrets.

### Suggested Events

- `auth.challenge.issued`;
- `auth.challenge.consumed`;
- `auth.challenge.replay_rejected`;
- `token.replay_detected`;
- `assertion.id.duplicate`;
- `otp.time_step.reused`;
- `api.proof.jti.duplicate`;
- `session.reuse_suspected`;
- `idempotency.key.payload_mismatch`;
- `tls.early_data.rejected` or endpoint policy decision.

### Notable Indicators

- The same challenge ID appearing multiple times;
- The same assertion ID received by multiple nodes;
- The same DPoP `jti`/proof being resent;
- An authorization code exchanged multiple times;
- An OTP in the same time step accepted from multiple requests;
- A session/token appearing concurrently across anomalous contexts;
- A request executed after the credential/session was revoked;
- Multiple transactions sharing the same proof but having different transaction digests.

### Response

1. Reject the replayed request and preserve event evidence;
2. Identify the related token/challenge/session/credential reference;
3. Check whether the first request was legitimate or already used by an attacker;
4. Revoke the session/token/credential if there are signs of theft;
5. Check how many times the side effect occurred;
6. Use the transaction ledger/idempotency record to determine business state;
7. If financial transactions occurred, escalate to fraud/transaction reversal workflows per policy;
8. Review replay cache, distributed consistency, and clock drift;
9. Search other nodes/tenants/clients for the same pattern;
10. Document root cause and retest after remediation.

## 20. Threat Model and Acceptance Test Suite

### Threat Model

| Risk | How It Occurs | Control |
| --- | --- | --- |
| **Nonce replay** | Resending proof of an old challenge | Transaction-bound nonce, expiry, and atomic consumption |
| **Timestamp replay** | Resending a request within the time window | Request ID/replay cache combined with timestamp |
| **Counter rollback** | Restoring an old counter or mis-synchronizing | Monotonic state, reset policy, and risk review |
| **One-time token race** | Two requests consume the same token concurrently | Atomic update/unique constraint |
| **Distributed cache gap** | Nodes A and B do not share replay state | Shared consistent store or partition-aware design |
| **Cache eviction** | Entry deleted before proof expires | TTL aligned with acceptance window, capacity monitoring |
| **Audience confusion** | Proof valid at service A is sent to B | Audience, purpose, and domain separation |
| **Token theft** | Bearer token captured and reused | Sender constraints, short expiry, revocation, secure storage |
| **OTP reuse** | Same OTP accepted multiple times | One-time state, rate limit, and consumption |
| **SAML assertion replay** | Valid assertion resent | Assertion ID cache, `InResponseTo`, audience/time checks |
| **OIDC callback replay** | Old callback creates a new session | State/nonce transaction state and single-use callback |
| **WebAuthn challenge replay** | Old assertion resent | Fresh challenge, origin/RP ID checks, consumption |
| **TLS 0-RTT replay** | Early data replayed | Disable for side effects or apply application anti-replay |
| **Clock skew** | Drifted clocks widen the acceptance window | Time sync, bounded skew, monitoring |
| **TOCTOU/double execution** | Proof checked but side effect runs multiple times | Atomic state transition and idempotency |

### Test Suite

| Case | How to Test | Expected Result |
| --- | --- | --- |
| **Valid challenge** | Submit proof for a pending challenge | Accepted once |
| **Challenge replay** | Resend the same proof | Rejected |
| **Expired challenge** | Submit proof after TTL | Rejected |
| **Challenge wrong subject** | Use proof from another account | Rejected |
| **Challenge wrong purpose** | Use login proof for transaction confirmation | Rejected |
| **Modified nonce** | Alter nonce in payload | Invalid signature/proof |
| **Stale timestamp** | Send request outside window | Rejected |
| **Future timestamp** | Send request skewed far into the future | Rejected and logged |
| **Duplicate request ID** | Send two requests with the same ID | Second request rejected |
| **Repeated counter** | Resend an already-accepted counter | Rejected per protocol semantics |
| **OTP same time step** | Reuse an already-accepted TOTP | Rejected if policy requires one-time consumption |
| **HOTP counter race** | Send two concurrent requests with the same counter | Only one request accepted |
| **Authorization code replay** | Exchange code a second time | Token endpoint rejects |
| **OIDC nonce mismatch** | ID token contains a nonce different from transaction | Client rejects |
| **OIDC state replay** | Resend completed callback | Does not create a new session |
| **SAML assertion replay** | Resend an already-accepted assertion ID | RP rejects |
| **SAML audience mismatch** | Send assertion to a different SP | Rejected |
| **WebAuthn challenge replay** | Resend assertion from an old ceremony | RP rejects |
| **DPoP proof replay** | Resend proof JWT with the same `jti` | Rejected per replay policy |
| **mTLS token misuse** | Use token from client lacking matching certificate key | Rejected |
| **Bearer token theft** | Use stolen token within lifetime | Sender constraints/revocation policy restricts usage |
| **Distributed node race** | Send same proof concurrently to two nodes | Only one node accepts |
| **Replay cache outage** | Make state store unavailable | Does not silently skip replay check |
| **Cache eviction** | Generate load causing early entry eviction | Does not re-accept proof still within validity window |
| **Idempotent retry** | Retry with same key and payload after timeout | Returns old result, no repeated side effect |
| **Idempotency payload mismatch** | Same key but different payload | Rejected |
| **TLS early data** | Send side-effect request over 0-RTT | Blocked or protected by anti-replay/idempotency |
| **Revoked session** | Resubmit session after revocation | Rejected per SLA |
| **Clock drift** | Simulate clock skew between nodes | Bounded behavior, metrics emitted, no infinite window |
| **Audit redaction** | Inspect logs/replay cache | No raw tokens, OTPs, cookies, or private keys |

Tests must run on both single-node and multi-node setups, covering concurrent requests, cache outages, and retries after timeouts. A unit test verifying a one-time nonce in memory does not prove a production system prevents replay in a distributed environment.

## 21. Replay Protection Implementation Checklist

- **Threat model:** Have messages/tokens that could be captured and replayed been identified?
- **Integrity:** Are signatures/MACs verified using trusted keys and algorithms?
- **Freshness:** Are appropriate nonces, timestamps, counters, or one-time IDs in place?
- **Binding:** Is proof bound to subject, session, audience, purpose, tenant, and transaction?
- **Uniqueness:** Do nonces/request IDs have sufficient entropy and proper namespacing?
- **Expiry:** Are lifetimes and clock skew bounded?
- **Consumption:** Are challenges/tokens consumed atomically?
- **Distributed state:** Is the replay cache consistent across instances?
- **Failure mode:** Does a cache/store outage avoid bypassing replay checks?
- **Protocol:** Are OIDC state/nonce/PKCE, SAML assertion ID, WebAuthn challenge, and OTP semantics handled properly?
- **Token:** Are bearer tokens protected; are sender constraints considered where appropriate?
- **Transport:** Is TLS 0-RTT prevented from executing unsafe side effects?
- **Business action:** Are idempotency and transaction state in place to prevent duplicate execution?
- **Revocation:** Are revoked tokens/sessions/credentials rejected at all enforcement points?
- **Monitoring:** Are duplicates, replay rejections, cache lag/eviction, and clock drift tracked?
- **Testing:** Have sequential, concurrent, distributed, cache-outage, and cross-audience replay scenarios been tested?

### Self-Check Questions

1. Why is a valid signature insufficient to prevent replay?
2. How do a nonce and a timestamp differ?
3. Why should a timestamp be combined with a request ID or replay cache?
4. Why must one-time consumption be performed atomically?
5. How can a local replay cache fail when the system has multiple nodes?
6. Which parts of the flow do OIDC `state`, `nonce`, and PKCE protect?
7. How must a SAML RP verify assertion ID and `InResponseTo`?
8. Why is a WebAuthn challenge more important than relying solely on `signCount`?
9. How can a TOTP be replayed within the same time step?
10. How does replay protection differ from business idempotency?
11. What risks does TLS 0-RTT pose for requests with side effects?
12. When the replay cache is unavailable, why should checks not be silently skipped?

## Conclusion

**Replay attacks exploit previously valid proof that is stale or already used, so verifying a signature/MAC alone is insufficient.** Systems must bind proof to the right subject, session, audience, purpose, and transaction; apply nonces, timestamps, counters, or one-time identifiers; and consume anti-replay state atomically. In distributed systems, the replay cache must be consistent and persist long enough for the entire acceptance window. OIDC, SAML, WebAuthn, OTP, API proofs, bearer tokens, and TLS 0-RTT have different semantics and must apply the right mechanisms per protocol. Finally, idempotency protects side effects from duplicate retries while replay protection ensures old proof is not accepted again; both must work together to protect authentication and transaction flows.
