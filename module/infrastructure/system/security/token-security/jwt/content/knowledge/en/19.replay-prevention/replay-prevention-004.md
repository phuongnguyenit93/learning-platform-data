# Nonces, Short Lifetimes, and Request Context Binding

> **Module:** `SECURITY_TOKEN_SECURITY_JWT` — **Security - JSON Web Token (JWT)**. **Chapter:** Replay Prevention. This article applies to JWT systems in general, independent of programming language, platform, or framework.

## 1. What Is Replay and Why Are JWTs at Risk?

A replay attack occurs when an attacker obtains a valid message or credential and re-sends it to repeat an action, access a resource, or complete a transaction. The original message may be completely valid; the problem lies in the system accepting the same proof multiple times or in a different context.

Bearer JWTs are typically sent in each request via the `Authorization` header. Anyone possessing a bearer token can use it within whatever scope the resource server accepts. A JWT signature proves the token was issued by an issuer holding the corresponding key and that its content was not altered; the signature **does not prove the sender of the current request is the original client**.

Example: a client receives a valid access token with `payments:transfer` permission. The token leaks via logs or a compromised device. An attacker copies the token and sends a request to the Payments API. The resource server verifies signature, issuer, audience, lifetime, and scope; all are valid. Because the token is a bearer credential, the server may accept the attacker's request.

Replay can occur across multiple layers:

| Replayed Object | Example | Protection Goal |
| --- | --- | --- |
| Bearer access token | Re-sending a stolen JWT to call an API | Reduce useful window and bind the token to a key holder |
| ID Token | Re-sending an ID Token from a previous login transaction | Link the ID Token to the current Authentication Request |
| JWT assertion | Reusing an already-accepted assertion to request a token | Uniquely identify the assertion and record used state |
| Proof/request | Replaying a validly signed proof or sensitive request | Bind the proof to the request, nonce, and time window |
| Business operation | Re-sending a money transfer or order creation command | Single-use Transaction ID and atomic business processing |

No single claim solves every form of replay. Nonces, lifetimes, unique identifiers, context binding, proof-of-possession, and consumption state must be combined according to the threat model.

## 2. Distinguishing nonce, jti, exp, and Request Binding

| Mechanism | Role | Prevents Replay on Its Own? |
| --- | --- | --- |
| `nonce` | Links a token/proof to a specific challenge or transaction | No, unless verified and state-managed |
| `jti` | Unique identifier of a JWT | No; verifier must store and reject used IDs if one-time use is needed |
| `exp` | Limits how long the token remains accepted | Only narrows the replay window |
| `iat` | Indicates when the token/proof was created | Only assists freshness checks; does not prove it was never used |
| `nbf` | Defines when the token starts taking effect | Does not prevent replay within the valid period |
| `aud` | Binds the token to the intended recipient/resource | Prevents cross-audience misuse, not replay at the intended audience |
| Request binding | Ties proof to method, URI, client, transaction, or request content | Can prevent moving a proof to another request if fully checked |
| Proof-of-possession | Requires the sender to prove possession of the corresponding key | Stops someone who only stole the token from using it if the key stays safe |
| Replay cache / one-time state | Records consumed `nonce`, `jti`, or transactions | Can prevent duplicate use if check-and-write is atomic |

**An identifier is not state.** `jti` can differ per JWT, yet if the server does not record it, the same JWT will still be accepted multiple times before expiring. Similarly, a random nonce can tie a proof to a challenge, but if the server does not verify that the challenge still exists, has not expired, and has not been consumed, the nonce is just a string inside the token.

## 3. Nonce: A Single-Use Value for Transaction Binding

### 3.1. Concept and Properties

A nonce (number used once) is a value generated for use in a specific transaction or proof. The verifier uses the nonce to confirm the message being processed belongs to the exact challenge/transaction that was initiated and has not yet been consumed.

A secure nonce typically has these properties:

- generated using a CSPRNG;
- enough entropy to be practically unguessable;
- unique within the transaction scope and acceptance window;
- explicit usage context;
- short lifetime;
- accepted strictly once when policy requires single-use;
- consumed via an atomic operation.

128 bits or more of random entropy is a common practical choice for unpredictable challenges. Systems with higher requirements can use longer values. Never use timestamps, simple counters, usernames, emails, sequential session IDs, or client-chosen values as secret nonces.

A nonce does not need to carry business meaning. Do not encode user IDs, tenants, or permissions into the nonce; store context server-side and link the nonce to the transaction via an appropriate lookup key.

### 3.2. Who Generates the Nonce?

There are two common models:

- **Client-generated nonce:** the client generates a nonce before sending an Authentication Request. The OP returns the value in the ID Token per OIDC rules. The client checks whether the returned value matches the pending transaction.
- **Server-generated challenge nonce:** the server generates a nonce and returns it to the client before the client builds a proof/request. The client includes the nonce in the proof; the server verifies that the nonce belongs to a still-valid, unused challenge.

Do not confuse the two models. An OIDC `nonce` in an ID Token is a claim linking an Authentication Request; DPoP can use a nonce issued by an authorization server or resource server to bind a proof to a current challenge. The field name is identical, but the protocol, storage location, and validation rules differ.

### 3.3. Server-Side Nonce Management

If a nonce must be single-use, the server needs minimal state:

| Field | Purpose |
| --- | --- |
| Nonce digest/reference | Look up the challenge without storing the raw value if unnecessary |
| Transaction ID | Link to the pending transaction |
| Subject/session reference | Restrict which user or session may use it |
| Client ID | Bind to the verified client |
| Operation/purpose | Restrict purpose, e.g., `payment-confirm` |
| Resource/audience | Restrict permitted API or resource |
| Expected method/URI | Bind the request if required by protocol |
| Created/expiry time | Define the valid window |
| Status | Issued, consumed, expired, or revoked |

Not every field must be stored in every system. However, the server must hold sufficient context to never accept a nonce from a different transaction, client, subject, or operation.

A digest/HMAC of the nonce can be stored instead of the raw nonce. When the client sends the nonce, the server computes the corresponding digest and looks it up. If using HMAC, the HMAC key must be managed separately and protected. For high-entropy nonces, an appropriate hash may suffice for lookup; do not use digests as a substitute for access control.

### 3.4. Consuming a Nonce Properly

One-time flow:

1. Look up the nonce in the proper namespace.
2. Verify the nonce exists, has not expired, and is in `issued` status.
3. Verify matching transaction, client, subject, resource, and purpose.
4. Verify proof/signature and related conditions.
5. Transition the nonce status to `consumed` using an atomic operation.
6. Execute the action only after consumption succeeds.

Do not implement "read active nonce, process transaction, then finally mark used" if two requests can run concurrently. Both requests could read active status and both execute the action.

For critical business operations, nonce consumption and transaction state recording should be coordinated within a durable transaction or equivalent duplicate-prevention mechanism.

## 4. Nonces in OpenID Connect

OIDC uses the `nonce` claim to bind an ID Token to an Authentication Request. The client can generate a nonce, send it in the request, and store the value associated with the transaction. If the request included a nonce, the returned ID Token must contain the matching value per OIDC Core.

Flow:

1. Client generates a fresh random nonce for the Authentication Request.
2. Client stores the nonce alongside the pending state/transaction.
3. Client sends the nonce to the OpenID Provider.
4. OP embeds the nonce in the ID Token when the request contained one.
5. Client verifies signature, issuer, audience, timestamps, and ID Token rules.
6. Client compares the `nonce` in the ID Token against the value for that exact transaction.
7. Client rejects if the nonce is missing, wrong, or the transaction is no longer valid; then consumes the transaction.

An OIDC nonce prevents an ID Token from a previous login from being injected into the current transaction. It does not turn a bearer access token into proof-of-possession and does not inherently prevent replaying an authenticated API request.

`state` and PKCE still serve distinct roles:

- `state` links the request to the callback and helps protect the redirect flow against CSRF.
- `nonce` links the ID Token to the Authentication Request.
- PKCE binds exchanging the authorization code to the client holding `code_verifier`.

Do not use `nonce` in place of `state` or PKCE; nor treat nonce checking as a replacement for verifying the ID Token's signature and issuer.

## 5. Nonces in DPoP and Proof-of-Possession

### 5.1. Why Do Bearer Tokens Need Sender Binding?

With a bearer token, having the token is enough to use it. Proof-of-possession (PoP) changes the model: the client must prove control over the key bound to the token.

DPoP is an application-layer mechanism in OAuth 2.0 allowing a client to create a proof JWT signed with a private key. The access token can be bound to the corresponding public key; the resource server checks both the proof and token binding before accepting the request.

A DPoP proof typically contains details such as:

- `jti`: unique proof identifier;
- `htm`: HTTP method;
- `htu`: HTTP target URI;
- `iat`: proof creation timestamp;
- `ath`: hash of the access token when the proof accompanies an access token;
- `nonce`: challenge nonce if required by the server.

A DPoP proof is not an access token. It is evidence that the client holds the key and that the proof was created for a specific request.

### 5.2. Server Nonces in DPoP

An authorization server or resource server can require the client to use a nonce by sending a challenge nonce in a response. The client creates a subsequent DPoP proof and includes the nonce in the `nonce` claim.

The verifier checks that the proof's nonce matches a server-issued nonce and is still valid. Server nonces help prevent attackers from pre-generating proofs or using proofs in another challenge/context. However, if the same nonce remains accepted for multiple proofs within its validity window, an intercepted proof could still be re-sent within that window. When preventing replay of already-used proofs is required, the verifier must also enforce duplicate `jti` detection or an equivalent one-time state mechanism.

Distinguish:

- server-issued nonce is the challenge;
- client-provided nonce in the proof is the response to the challenge;
- proof `jti` identifies the specific proof;
- `iat` limits proof age;
- `htm`/`htu` tie the proof to method and URI;
- `ath` ties the proof to the access token being used.

A DPoP nonce is not the OIDC ID Token `nonce` claim, even though they share the same name.

### 5.3. Binding Access Tokens to Keys

In DPoP, an access token can carry a `cnf` confirmation claim containing the public key's thumbprint (e.g., `jkt`). The resource server verifies that the proof is signed by the private key corresponding to the public key bound to the token.

If an attacker steals only the access token without the private key, they cannot create a valid proof for a request. If both the token and private key are compromised, this mechanism no longer stops the attacker.

DPoP reduces the risk of using an isolated stolen token; it does not replace protecting devices, keys, TLS, TTL, authorization, and monitoring.

### 5.4. Do Not Extend Standard DPoP Semantics Arbitrarily

Standard DPoP binds the proof to the HTTP method, URI, access token, and proof attributes like `jti`, `iat`, and `nonce`. It does not sign the entire request body by default. If an application needs to prevent tampering or replay of specific body contents, it must use a request-signing/body-digest mechanism with an explicit specification, agreed canonicalization, and recipient verification.

Do not invent a body hash claim and claim it is standard DPoP. Extensions or appropriate HTTP message signing standards can be used, provided all parties agree on semantics and data canonicalization.

## 6. Short Lifetimes: Narrowing the Replay Window

### 6.1. Short Access Token TTL

The `exp` claim specifies when a JWT expires. Access tokens with short TTLs reduce the time window during which an attacker can use an exposed bearer token.

TTL should be chosen based on:

- sensitivity of the API and data;
- granted scopes/permissions;
- client type and token protection capability;
- revocation/introspection or state-checking capability;
- refresh frequency and authorization server capacity;
- user experience and fault tolerance requirements.

There is no single TTL value right for every system. An access token with payment or administrative permissions may need a shorter TTL than a read-only token for low-sensitivity data.

### 6.2. Short TTL Does Not Prevent Replay Within the Valid Window

Suppose an access token has a 5-minute TTL and is stolen right after issuance. An attacker can still use it for nearly 5 minutes if the resource server accepts bearer tokens.

Therefore:

- Short TTL **reduces exposure time**;
- `nonce`/challenge **links a message to a transaction**;
- `jti` and a replay cache **detect or reject duplicate use**;
- PoP **binds the sender to a key**;
- request binding **restricts the proof to request context**;
- revocation/introspection **allows checking current status**.

These controls complement rather than replace each other.

### 6.3. Validating iat, exp, and nbf

Verifiers should validate that:

- `exp` is present if required by the token profile and is a valid NumericDate;
- the token has not expired, allowing a small configured clock skew;
- `iat` is not in the future beyond leeway;
- token age does not exceed the profile's maximum limit;
- `nbf`, if present, is valid relative to current time;
- issuance and expiration timestamps do not contradict each other.

For short-lived proofs, verifiers typically need to check that `iat` lies within an age window narrower than the access token TTL. Do not check only `exp`: a proof could have been issued long ago yet still not be expired under an overly permissive configuration.

### 6.4. Clock Skew and Time Synchronization

Nodes can experience clock drift. If each node uses a different leeway, a token/proof might be accepted on one node and rejected on another.

- Synchronize clocks using a trusted time source.
- Configure a small, uniform clock skew.
- Size replay cache retention to cover both the acceptance window and leeway.
- Do not inflate leeway to mask synchronization errors.
- Consistently use UTC/NumericDate when issuing and verifying.

## 7. jti and Replay Caches for One-Time JWTs

### 7.1. jti Does Not Automatically Create One-Time Semantics

`jti` is a registered claim identifying a JWT. Issuers should generate a unique value per token within the appropriate scope. However, the exact same JWT can be sent multiple times with the same `jti`; the verifier only rejects the second attempt if it tracks used state.

A verifier can construct a replay key from:

- issuer (`iss`);
- client or subject per profile;
- token type/purpose;
- `jti`.

Namespacing avoids collisions if two independent issuers happen to generate the same `jti` or if different token types mix.

### 7.2. When Must Used jti Values Be Stored?

A replay cache suits:

- single-use JWT client assertions for client authentication;
- JWT bearer assertions in a protocol requiring replay prevention;
- tokens confirming a single action or transaction;
- proof JWTs with `jti` whose reuse must be rejected;
- short-lived signed messages with one-time semantics.

Not every JWT access token should have its `jti` marked as used after the first request. Access tokens are usually designed for reuse within their TTL; if the resource server consumes `jti` on the first request, the token cannot make subsequent API calls. Apply one-time semantics only when the protocol or business logic genuinely requires it.

### 7.3. Atomic insert-if-absent Operation

A replay cache pattern:

~~~text
function acceptOneTimeJwt(token):
    claims = verifyJwtAndValidateProfile(token)

    require claims.jti exists
    require claims.exp > now
    require tokenAgeWithinPolicy(claims.iat)

    replayKey = namespace(
        claims.iss,
        claims.client_id,
        claims.purpose,
        claims.jti
    )

    inserted = replayStore.insertIfAbsent(
        replayKey,
        expiresAt = claims.exp + allowedClockSkew
    )

    require inserted == true
    return ACCEPT
~~~

The critical point is that `insertIfAbsent` must be atomic. Do not use separate `GET` then `SET` operations, because two concurrent requests could both observe the key missing and both be accepted.

Cache entry TTL must cover the entire period during which the token can still be accepted, including leeway and necessary propagation delay. If an entry expires too early, an old token could be replayed while the verifier still accepts it under clock skew.

## 8. Binding Proofs to Request Context

A proof or token must be validated within the context for which it was created. Depending on the protocol, context may include:

| Component | Meaning |
| --- | --- |
| Issuer | Who issued the token/proof |
| Subject | Represented identity or principal |
| Client/actor | Party executing the request |
| Audience/resource | Target API or resource |
| HTTP method | GET, POST, PATCH, DELETE... |
| Target URI | Specific endpoint the proof was created for |
| Access token hash | The token being used with the proof |
| Transaction ID | Pending business transaction |
| Tenant | Organization/data scope |
| Purpose/action | Specific action such as payment confirmation |
| Body digest | Request body hash if supported and explicitly defined by the signing scheme |

### 8.1. Audience and Resource

`aud` binds a token to its intended recipient. The verifier must confirm the audience matches the current API. Do not accept a token just because its signature is valid.

However, a matching audience does not stop replay at that exact API. If a bearer token intended for the Payments API is stolen, an attacker can still send it to the Payments API until it expires or is blocked. PoP, request binding, or state checks are needed if the threat model demands it.

### 8.2. HTTP Method and URI

A proof bound to `POST /payments/confirm` must not be accepted for `DELETE /payments/123` or a different URI. DPoP uses `htm` and `htu` to bind proofs to the method and target URI per standard rules.

When verifying URIs, both sides must apply identical normalization rules. Reverse proxies can alter the scheme, host, or path observed by the application. Only trust forwarded headers from explicitly trusted proxies; never use client-supplied `Host` or forwarding headers to construct verification context.

Do not arbitrarily decode, reorder query parameters, or normalize paths differently between signer and verifier. If both sides compute different URIs, legitimate proofs may be rejected or binding weakened.

### 8.3. Access Token Hash

With DPoP, `ath` is the hash of the access token per protocol rules. It links the proof to the exact access token being sent. A proof created for token A cannot be arbitrarily paired with token B if the verifier checks `ath`.

Do not swap hash algorithms or digest encodings on your own. Strictly follow the DPoP profile and compatible JOSE libraries.

### 8.4. Body Digest and Request Signing

If business logic requires proofs to cover body contents, specify:

- which byte sequence is hashed;
- JSON encoding and canonicalization;
- whether critical headers are included;
- where and with what algorithm the digest is signed;
- whether the server verifies the digest over the exact received bytes or a re-parsed/re-serialized version;
- how content encoding, multipart, or streaming bodies are handled.

JSON can have multiple byte representations with identical semantics. If the signer hashes JSON before serialization while the server hashes JSON after re-serializing, digests may differ. Conversely, if canonicalization is ambiguous, two different payloads could be treated as equivalent.

Standard DPoP does not automatically bind the body. For full request signing needs, consider HTTP Message Signatures (RFC 9421) or a clearly specified application profile rather than adding an arbitrary claim and calling it DPoP.

## 9. Combining Nonces, Lifetimes, jti, and Request Binding

A one-time proof model might use:

- server generates a random nonce bound to client/session/operation;
- client creates a proof JWT with a fresh `jti`, fresh `iat`, and the challenge nonce;
- proof carries audience/resource, method/URI, or request elements per profile;
- proof is signed with the client-controlled private key;
- server verifies signature, key binding, nonce, timestamps, and request context;
- server atomically consumes the nonce and `jti`;
- server executes business logic only after the proof is accepted.

Diagram:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant R as Replay Store

    C->>S: Request challenge for operation
    S->>R: Store nonce + context + expiry
    S-->>C: Nonce challenge
    C->>C: Create proof (jti, iat, nonce, request binding)
    C->>S: Request + access token + proof
    S->>S: Verify token, proof, key, time, method/URI
    S->>R: Atomic consume nonce/jti
    alt Challenge is valid and unused
        R-->>S: Consume succeeds
        S->>S: Execute operation
        S-->>C: Result
    else Expired or already used
        R-->>S: Consume fails
        S-->>C: Reject request
    end
~~~

The sequence may vary by specific protocol. What matters is not executing side effects before verifying the proof and ensuring one-time state is free from race conditions.

## 10. Nonce and Cache Entry Lifetimes

Nonces/challenges usually require short lifetimes to reduce theft and replay opportunities. The lifetime must be long enough for the client to receive the challenge, generate the proof, and send the request under realistic network conditions.

When choosing TTL, consider:

- p95/p99 network latency;
- whether the user action requires confirmation or interaction;
- client proof generation time;
- client/server clock skew;
- allowed retry count;
- state synchronization latency across nodes;
- sensitivity of the operation.

Do not use long TTLs merely to avoid having users fetch a fresh challenge. For long-running interactive operations, separate transaction lifetime from proof nonce lifetime: the transaction may remain pending while each proof requires a fresh nonce per policy.

The replay cache must keep entries at least until the token/proof is no longer accepted by any verifier. If `exp` is 10:00 and the server accepts 30 seconds of clock skew, the entry must not be deleted before every verifier reliably rejects the token past that window. Account for replication or propagation delay if the cache is distributed.

## 11. Concurrency, Retries, and Distributed Systems

### 11.1. Race Conditions When Using a Nonce

Two requests can present the same valid nonce almost simultaneously. If the system simply reads state and then writes used, both can slip through.

Solutions:

- atomic compare-and-set or insert-if-absent operations;
- transaction/nonce locking when needed;
- unique constraints in a durable data store;
- updating transaction state and side effects within the same transaction boundary if possible;
- idempotency records for business results when clients retry.

### 11.2. Multiple Nodes and Multiple Regions

Per-node local replay caches are insufficient if the same proof can reach another node. For example, the first request hits Region A, and a replay hits Region B before replay state synchronizes; both could be accepted.

Options:

- shared state store with appropriate consistency;
- partitioning nonces by transaction and routing requests to an authoritative region;
- consensus/atomic uniqueness mechanisms when risk demands it;
- bounded leases or partitioned ownership;
- accepting propagation windows only when the threat model and business permit.

Do not assume eventual consistency suffices for one-time payments or irreversible operations. For financial actions or critical side effects, enforce duplicate control at the business/database layer.

### 11.3. Retry Does Not Equal Replay Attack

A client may fail to receive a response even though the server already executed the operation. On retry, the same request can appear again. The system must distinguish legitimate retries from malicious replays using transaction/idempotency keys, fresh proofs, or transaction state.

- **One-time nonce/proof:** ensures a specific proof is accepted only once.
- **Idempotency key:** allows the same logical operation to be re-sent without executing side effects twice, typically returning the saved result.
- **Transaction ID:** links attempts to the same business workflow.
- **Replay cache:** rejects already-used credentials/proofs.

An idempotency key is not authentication evidence and does not replace nonces/PoP. An attacker can submit the same idempotency key as a legitimate request; the server must still verify authorization and proofs. Conversely, rejecting every retry solely because the nonce was used can prevent the client from recovering the outcome when a response is lost.

### 11.4. Processing Order with Side Effects

For sensitive transactions, coordinate:

1. verify access token and proof;
2. validate request context and authorization;
3. check transaction state;
4. atomically consume proof/nonce;
5. record operation or idempotency result;
6. execute side effects via appropriate transaction/outbox;
7. return result and record audit log.

If everything cannot fit in one transaction, define an explicit state machine and recovery mechanism. Avoid cases where the nonce is consumed yet the business action never ran and cannot retry, or where the business action executed yet the nonce remained unconsumed and ran again.

## 12. Example: One-Time Payment Confirmation

An application asks a user to confirm a payment. A short-lived bearer access token alone is insufficient to prevent the request from being replayed within the token's lifetime.

Challenge-based model:

1. Client already holds a valid session and access token.
2. Client asks the server to create a challenge for the specific payment transaction.
3. Server generates a random nonce, binding it to subject, client, payment ID, amount, currency, purpose, and expiry.
4. Client signs a proof or uses the agreed PoP mechanism to prove key control.
5. Request carries access token, proof, and payment data.
6. Server verifies token, proof signature, nonce, transaction context, and permissions.
7. Server confirms amount/currency/payment ID match stored transaction data.
8. Server atomically consumes the challenge and moves the payment transaction to processing state.
9. If the same proof or challenge is re-sent, the server rejects or returns the stored idempotent result without paying a second time.

Do not merely embed `payment_id` in a JWT and consider it replay protection. An attacker can replay the entire JWT. Transaction state must be checked and side effects guaranteed to run once.

## 13. Pseudocode for Creating and Verifying Challenges

### 13.1. Creating a Challenge

~~~text
function createChallenge(authenticatedContext, operation):
    require authenticatedContext.isValid
    require operation is allowed for authenticatedContext.subject

    nonce = secureRandomBytes(32)
    transactionId = createUniqueTransactionId()

    challengeStore.insert(
        nonceDigest = secureDigest(nonce),
        transactionId = transactionId,
        subject = authenticatedContext.subject,
        client = authenticatedContext.client,
        purpose = operation.purpose,
        resource = operation.resource,
        expectedMethod = operation.method,
        expectedUri = operation.uri,
        expiresAt = now + challengeTtl,
        status = ISSUED
    )

    return {
        nonce: base64url(nonce),
        transactionId: transactionId,
        expiresAt: now + challengeTtl
    }
~~~

This example uses 32 random bytes (256 bits). Actual size must fit the protocol and threat model. The returned nonce is a challenge, not an access token.

### 13.2. Verifying Proof and Consuming Challenge

~~~text
function verifyOneTimeRequest(request):
    access = verifyAccessToken(request.accessToken)
    proof = verifyProofSignatureAndKeyBinding(request.proof)

    require proof.iat is within allowedProofAge
    require proof.jti exists and is unique
    require proof.nonce exists
    require proof.method == request.method
    require proof.uri == canonicalTrustedRequestUri(request)
    require proof.audience == expectedResource
    require proof.subject == access.subject

    challenge = challengeStore.find(
        secureDigest(decodeNonce(proof.nonce))
    )

    require challenge.status == ISSUED
    require challenge.expiresAt > now
    require challenge.subject == access.subject
    require challenge.client == access.client
    require challenge.purpose == request.operation
    require challenge.resource == expectedResource
    require challenge.expectedMethod == request.method
    require challenge.expectedUri == canonicalTrustedRequestUri(request)

    require replayStore.insertIfAbsent(
        namespace(access.issuer, access.client, proof.jti),
        expiresAt = proof.iat + proofAcceptanceWindow
    )

    require challengeStore.consumeAtomically(challenge.id)
    return executeOperationIdempotently(request)
~~~

The pseudocode illustrates verification boundaries. In practice, challenge consumption, recording used `jti`, idempotency results, and side effects must be coordinated in a durable transaction or state machine. If steps cannot share a single transaction, provide clear rollback/recovery mechanisms to prevent partial states. For DPoP, use exact RFC 9449 claims and rules; do not treat pseudocode fields as standard DPoP claims.

## 14. Common Design Mistakes

| Mistake | Why Dangerous | Remediation |
| --- | --- | --- |
| Thinking a nonce inside a JWT automatically prevents token replay | The token can still be re-sent intact | Validate the nonce against transaction and state |
| Relying only on `exp` | Replay still occurs within the TTL | Combine PoP, `jti`/replay cache, or one-time challenges |
| Using `jti` without storing used state | Verifier cannot tell the JWT was accepted before | Use an atomic replay cache when one-time semantics are needed |
| Reusing nonces | Old proofs could be attached to another transaction | Fresh nonce per challenge/transaction |
| Nonce not bound to subject/client/purpose | Challenge could be transferred across users or operations | Store and verify context |
| Challenge TTL too long | Widens the replay window | Short TTL aligned with execution time and threat model |
| Per-node local replay cache | Replay hitting another node can be accepted | Use shared state or authoritative partitioning |
| Checking nonce then non-atomically marking used | Two concurrent requests both pass | Atomic consume/unique constraint |
| Consuming nonce before validating proof | Invalid requests can exhaust challenges | Verify proof and context first; consume atomically at commit boundary |
| Trusting arbitrary forwarded headers | URI binding can be spoofed | Trust proxy headers only from configured intermediaries |
| Using IP/User-Agent as sender binding | Easily changes, is shared, or is spoofed | Use PoP/keys and transaction binding |
| Assuming DPoP automatically signs the body | Standard proofs do not cover the body by default | Use specified request signing/body digests |
| Confusing idempotency keys with nonces | Idempotency does not prove identity/key possession | Combine idempotency with authentication and PoP |
| Refresh token renews access token while keeping stale permissions | Revoked permissions might be re-granted | Re-evaluate policy/grants before every refresh |

## 15. Anti-Replay Testing

| Category | Test Case | Expected Result |
| --- | --- | --- |
| Nonce | Valid, unexpired nonce matching transaction | Accepted once |
| Nonce | Wrong or non-existent nonce | Rejected |
| Nonce | Expired nonce | Rejected |
| Nonce | Already consumed nonce | Reuse rejected |
| Context | Subject A's nonce used by subject B | Rejected |
| Context | Client A's nonce used by client B | Rejected |
| Purpose | Payment confirmation challenge used for another operation | Rejected |
| Request binding | Proof for POST sent to DELETE | Rejected |
| Request binding | Proof for URI A sent to URI B | Rejected |
| Token binding | DPoP proof bound to token A sent with token B | Rejected |
| Proof age | `iat` too old or in the future outside leeway | Rejected |
| jti | Previously accepted proof `jti` | Rejected |
| Concurrency | Two concurrent requests using the same nonce/`jti` | Only one request consumes successfully |
| Distributed | Initial request to node/region A, replay to B | Replay rejected |
| Lost response | Server processed request but client retries | No second side effect; return result per idempotency policy |
| Access token | Bearer token replayed within TTL | Mitigated by PoP/revocation or chosen policy; do not assume TTL alone stops it |
| Cache expiry | Replay entry removed before acceptance window ends | Test must catch and prevent misconfiguration |
| Key compromise | Both token and PoP key exposed | Impact bounded via revocation, TTL, monitoring, and recovery |

Fuzz testing should cover `nonce`, `jti`, URI, method, timestamp, and token header fields. Concurrency and multi-region load testing are especially important because replay bugs often surface in race conditions or state replication delays.

## 16. Monitoring and Incident Response Upon Detecting Replay

Events should be logged with enough detail for investigation:

- non-existent, expired, or already-used nonce;
- duplicate `jti`;
- DPoP proof method/URI or token hash mismatch;
- proof `iat` outside window;
- sender constraint failure;
- same transaction sent from multiple clients/devices;
- anomalous appearance of the same refresh token/proof;
- replay cache failures, lost connectivity, or degraded consistency.

Events should include issuer, client, pseudonymized subject reference, transaction ID, purpose, audience, reason code, and timestamp. Never log raw access tokens, refresh tokens, private keys, or nonces.

When replay is detected:

1. Reject the repeated proof/request.
2. Identify the affected credentials, transactions, clients, and resources.
3. Assess whether tokens or keys may have been compromised.
4. Revoke grants/tokens or require re-authentication as needed.
5. Preserve audit events and investigate any side effects that occurred.
6. Inspect cache/atomicity/replication to determine how any replay bypassed controls.
7. Update policies, TTLs, key bindings, or recovery procedures.

Do not automatically lock all accounts sharing an IP; NAT or shared proxies may be involved. Actions must rely on multiple signals and impact scope.

## 17. Implementation Checklist

**Nonces and transactions:**

- [ ] Nonces are generated via CSPRNG with adequate entropy.
- [ ] Each transaction/challenge has its own nonce.
- [ ] Nonces are bound to client, subject/session, resource, and purpose as needed.
- [ ] Challenges have short expiry and are stored securely.
- [ ] Nonces are consumed atomically; reuse is rejected.
- [ ] OIDC nonces, server challenges, and DPoP nonces are kept distinct.

**Token/proof freshness:**

- [ ] Access tokens have TTLs aligned with risk and audience.
- [ ] Verifiers check `iat`, `nbf`, `exp`, and clock skew.
- [ ] Proofs carry fresh `jti` values and short age windows when required by profile.
- [ ] Replay caches retain entries until the end of the acceptance window.
- [ ] `jti`, `nonce`, or `exp` alone are never treated as complete replay protection.

**Request binding and PoP:**

- [ ] Audience/resource is validated.
- [ ] Method/URI are bound per profile.
- [ ] URI canonicalization and proxy trust are aligned.
- [ ] DPoP proofs are checked against the exact access token (`ath`) and key (`cnf`/key thumbprint).
- [ ] mTLS/DPoP sender constraints are enforced when required by the token.
- [ ] Body digests are used only with an explicit request-signing specification.

**Distributed systems and business logic:**

- [ ] Replay cache supports atomic operations.
- [ ] Multiple nodes/regions cannot accept the same proof due to propagation delay.
- [ ] Retries are distinguished from replays using transaction/idempotency state.
- [ ] Side effects and one-time state have clear recovery/transaction handling.
- [ ] Tests cover concurrency, lost responses, and cross-region replays.

**Operations:**

- [ ] Metrics/alerts exist for nonce reuse, `jti` duplicates, and proof failures.
- [ ] Raw tokens, secrets, private keys, and nonces are never logged.
- [ ] Revocation and investigation procedures exist for compromised credentials.
- [ ] Policy exists for replay store unavailability; sensitive operations never silently skip one-time checks.

## 18. References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): registered claims `jti`, `iat`, `nbf`, `exp`, `iss`, and `aud`.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): profile-based JWT verification and avoiding token type confusion.
- [OpenID Connect Core 1.0 — ID Token](https://openid.net/specs/openid-connect-core-1_0.html#IDToken): `nonce` claim and ID Token verification.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof, `jti`, `htm`, `htu`, `ath`, nonce, and token binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): binding access tokens to client certificates.
- [RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): JWT assertions and claims used in OAuth.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): signing HTTP message components and binding signatures to requests.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, and authorization servers.

**Remember:** A nonce links a proof or token to a challenge/transaction; short lifetimes only shrink the replay window; `jti` is merely an identifier until the verifier stores used state; request binding and proof-of-possession restrict who can use a proof and in what context. For genuine replay prevention, fully verify tokens/proofs, validate freshness and context, atomically consume one-time state, and design retries and side effects so transactions never execute twice.
