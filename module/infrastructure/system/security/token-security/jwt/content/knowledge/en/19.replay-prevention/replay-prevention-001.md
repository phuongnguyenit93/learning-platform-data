# Why a Valid Signature Does Not Prevent Token Reuse

## 1. What Does a Valid Signature Prove?

A JWS-signed JWT can carry a digital signature or a MAC. When the recipient successfully verifies it, the result indicates that the protected data matches the signature generated using the corresponding key and has not been modified in a way that causes verification to fail. If the key is properly bound to a trusted issuer, the recipient has further basis to determine the token's issuing source.

However, a signature **does not prove that the token is being sent for the first time**. Nor does it prove that the sender of the current request is the principal that originally received the token.

An attacker can copy an intact valid bearer token and resend it multiple times. Each copy still has the same header, payload, and signature. The signature continues to be valid because the data has not been altered at all.

JWE encryption does not solve this problem on its own either. JWE protects the confidentiality and integrity of the encrypted content; if a valid JWE is copied, the recipient can still decrypt it and validate the tag every time that copy is received. Neither signatures nor authentication tags store state indicating that the message has been used previously.

This is a **replay attack**: a previously valid message, token, or authentication proof is recorded and re-sent to repeat an action or reuse granted permissions.

**Principle:** signatures protect integrity and authenticate the issuing source by key; preventing replay requires mechanisms to check freshness, usage state, or bind the token to the holder.

## 2. Why Can a Bearer JWT Be Replayed?

A bearer access token operates on the principle that any party holding the token can present it to request resources, as long as the token is still accepted. The Resource Server does not necessarily know who is holding the token.

For example:

~~~http
GET /api/orders HTTP/1.1
Host: api.example
Authorization: Bearer eyJ...signed-token...
~~~

If a legitimate user sends the request and an attacker obtains the token, the attacker can send the exact same value:

~~~http
GET /api/orders HTTP/1.1
Host: api.example
Authorization: Bearer eyJ...signed-token...
~~~

If the token is still valid and all verification conditions are met, both requests may be accepted. The signature does not distinguish the first request from the second.

A token can be leaked through many paths:

- Malware or malicious software on the user's device.
- XSS or code executing in the application context that can read where the token is stored.
- Logs, traces, crash dumps, or monitoring tools recording sensitive headers.
- Misconfigured proxies, gateways, or debugging systems.
- Compromised servers or credential storage systems.
- Tokens copied from the clipboard, configuration files, backups, or support tools.
- Improperly protected transmission channels.

TLS/HTTPS protects data in transit between TLS termination endpoints, but it does not protect a token after it has reached a compromised endpoint or been written to logs. TLS is a necessary layer of protection, but it does not automatically turn a bearer token into a replay-resistant credential.

## 3. Why Do Standard Claims Not Automatically Prevent Replay?

JWT has several registered claims commonly used during token verification. They are important, but each claim does not inherently create a one-time-use mechanism.

| Claim | Purpose | Why is it not enough to prevent replay? |
| --- | --- | --- |
| `exp` | Limits the expiration time | The token can still be reused multiple times before expiring |
| `nbf` | Specifies the start time of validity | Only restricts the time window; does not record whether the token has been used |
| `iat` | Records the issuance time | A timestamp does not prove the current request is the first request |
| `aud` | Restricts the intended recipient | The token can still be replayed multiple times at the intended audience |
| `iss` | Identifies the issuer | Identifying the issuing source does not record usage history |
| `jti` | Unique identifier of the JWT | Only an identifier; requires storing state and rejecting reuse |

### exp Only Narrows the Replay Window

For example, an access token has a 10-minute lifetime. If an attacker steals the token at the second minute, they can still replay the token for the remaining duration if there are no additional safeguards.

A short lifetime helps reduce the window during which a token can be abused, but it does not guarantee that the token is used only once.

### iat Is Not a Nonce

`iat` indicates when the token was issued. Many legitimate requests can use the same token and the same `iat` value. If a system simply rejects tokens with an old `iat`, it is enforcing a token age limit rather than detecting whether the token has been used before.

### aud Prevents Misuse Elsewhere, Not Reuse in the Right Place

Audience prevents a token issued for one API from being used at another API. However, when the token is sent to the intended API specified in `aud`, it can still be replayed multiple times within the allowed lifetime.

### jti Only Has Anti-Replay Meaning When Stateful

`jti` is a JWT identifier designed to provide a unique identifier within the issuer's scope. RFC 7519 allows using this claim to prevent a JWT from being replayed. However, if a verifier only reads `jti` and ignores it, nothing stops a second submission.

To use `jti` to prevent replay, the system must record it and check every use according to a consistent policy.

## 4. How Does Token Replay Differ from Request Replay?

These two attack forms are related but need to be distinguished.

| Type | Replayed Object | Typical Consequence |
| --- | --- | --- |
| **Token replay** | The same JWT or bearer credential | The attacker reuses access permissions while the token is still accepted |
| **Request replay** | The same HTTP request or business message | An operation may be executed multiple times, e.g., duplicate order creation or money transfer |
| **Assertion replay** | A JWT assertion used at the token endpoint | A grant or client authentication assertion is re-submitted |
| **Proof replay** | Proof of key possession or a request signature | A previously generated proof is re-sent within an accepted context |

A request may contain a valid token yet still be a copy of a previous request. Conversely, a token may be used for multiple different requests where each request is a legitimate action under the token's permissions.

Preventing token replay does not automatically ensure that a business operation executes only once. If an API performs side-effecting operations such as payments, order creation, or command submission, idempotency or deduplication mechanisms at the business layer must also be added.

## 5. Preventing Replay with jti and a Replay Cache

For JWT assertions or tokens designed for one-time use, the recipient can require a unique `jti` and record usage state.

Basic flow:

1. Verify the signature or MAC using a trusted key.
2. Validate the issuer, audience, lifetime, and required claims.
3. Extract `iss` and `jti` from the verified payload.
4. Construct a unique lookup key, for example combining issuer and jti.
5. Perform an atomic check-and-write operation.
6. If the identifier already exists, reject the assertion/token as a replay.
7. Retain the record at least until the token's expiration time plus clock skew tolerance.

Example logic:

~~~text
replayKey = issuer + ":" + jti
expiresAt = exp + allowedClockSkew

if atomic_insert_if_absent(replayKey, expiresAt):
    accept_first_use
else:
    reject_replay
~~~

The function name only describes the required operation. A real system must use a storage backend that supports atomic operations or equivalent transactions.

### Why Is an Atomic Operation Needed?

Suppose two identical requests arrive simultaneously at two instances:

~~~text
Request A: check jti does not exist -> not found
Request B: check jti does not exist -> not found
Request A: write jti
Request B: write jti
~~~

If checking and writing are two independent operations, both requests can pass the check before either record is created. This is a race condition.

A compare-and-set, unique insert, or transaction operation is needed to ensure only the first request succeeds in writing. The remaining request must receive an already-exists result and be rejected.

### The Replay Cache Must Be Shared Across Instances

If a system has multiple nodes or multiple regions, replay state must be shared or synchronized tightly enough so that two instances do not both accept the same `jti`.

A local cache isolated to each instance only prevents replay back to that same instance. An attacker can send the copy to another instance.

### Record Retention Duration

The replay record must exist at least until the assertion/token is no longer accepted:

~~~text
replayRecordTTL >= exp - currentTime + allowedClockSkew
~~~

An operational buffer may be added if requests have long processing times or the system has synchronization latency. Do not delete the record immediately after the request completes if the token can still be re-sent and policy requires one-time use.

## 6. When Should jti Replay Protection Be Used?

A replay cache is appropriate when a JWT has **single-use acceptance** semantics, for example:

- A JWT bearer authorization grant used at the token endpoint if the profile requires one-time use.
- A JWT client assertion where reuse needs to be detected.
- A one-time confirmation link or code represented as a JWT.
- A special action requiring a dedicated assertion that must not be re-submitted.
- An internal protocol using a JWT as proof for a single transaction.

It is generally not appropriate to apply directly to all standard bearer access tokens without changing the usage model. An access token is typically designed to be used multiple times throughout its lifetime, across many requests to the Resource Server. If a replay cache marks the token as used on the very first call, subsequent requests from the legitimate user will also be rejected.

For standard access tokens, common options are:

- Accept that a bearer token can be reused within its lifetime, while reducing lifetime and protecting storage locations.
- Use revocation or a denylist when a token needs to be invalidated before `exp`.
- Switch to sender-constrained tokens so the token can only be used together with the client's key or certificate.
- Use session/reference tokens if centralized state and rapid revocation are needed.

Policy must match the token's purpose. The same replay rule cannot be applied to both multi-use access tokens and one-time assertions.

## 7. Preventing Request Replay with Nonce and Timestamp

For request-signing protocols or messages requiring freshness, the sender can generate a proof bound to each request rather than sending only a static token.

A general design may include:

- A timestamp to bound the age of the request.
- A random nonce or sequence number to distinguish individual requests.
- HTTP method and URI to bind the proof to the action/target.
- A hash of the body or critical components to detect content tampering.
- A signature/MAC over the entire agreed canonical data.

Example protected data:

~~~text
proofInput =
    method
    + "\n" + canonicalUri
    + "\n" + bodyDigest
    + "\n" + issuedAt
    + "\n" + nonce
~~~

The recipient verifies the signature, checks that the timestamp falls within the allowed window, and ensures the nonce has not been used. The nonce must be sufficiently unpredictable if needed to prevent an attacker from pre-generating proofs, and must be recorded atomically to prevent concurrent reuse.

A timestamp alone only limits the replay window. A nonce/sequence number combined with used-state tracking enables detecting a proof re-sent within that window.

Not every protocol uses the proof structure in this example. Signed components, canonicalization rules, nonce issuance, and state storage scope must be clearly specified between both parties.

## 8. Sender-Constrained Tokens: Binding the Token to the Holder

One way to reduce the risk of bearer-token replay is to bind the access token to a key or certificate that the client must prove possession of. An attacker who only steals the token will not have enough material to use the token according to the protocol.

Two common OAuth mechanisms are:

- **Mutual TLS certificate-bound access tokens (RFC 8705):** the access token is bound to the client certificate. The Resource Server verifies that the client is presenting the corresponding certificate when using the token.
- **Demonstrating Proof of Possession (DPoP, RFC 9449):** the client generates a proof JWT signed with a private key; the access token is bound to the corresponding public key.

These are sender-constrained mechanisms, not automatic properties of every JWT. Both the Authorization Server and Resource Server must support and properly enforce the profile.

### Comparing Bearer Tokens and Sender-Constrained Tokens

| Characteristic | Bearer token | Sender-constrained token |
| --- | --- | --- |
| Condition of use | Possession of the token | Possession of the token and proof of owning the bound key/certificate |
| Token stolen alone | Can be reused within its lifetime | Generally insufficient to make a valid request |
| Client key management | Not required for bearer semantics | Must protect the private key or certificate |
| Proof/request replay | The token itself can still be replayed | Requires proof verification and corresponding anti-replay controls |
| Complexity | Lower | Higher; requires key management and support on both AS/RS |

Sender-constrained tokens reduce the value of an isolated stolen token, but do not eliminate all risk. If an attacker compromises both the token and the private key, controls the legitimate endpoint, or obtains a valid proof while it is still usable, attacks can still occur.

## 9. DPoP: Proof-of-Possession per Request

DPoP uses a JWT proof signed by the client with its private key. The proof is sent alongside the access token to prove the client possesses the key linked to the token.

A DPoP proof typically contains key claims/headers:

- `typ` header with value `dpop+jwt`.
- `alg` header must be an allowed asymmetric signature algorithm.
- `jwk` header containing the public key used to verify the proof.
- `jti` claim as the unique identifier of the proof.
- `htm` claim binding the proof to the HTTP method.
- `htu` claim binding the proof to the target URI according to DPoP rules.
- `iat` claim recording the proof creation time.
- `ath` claim binding the proof to the access token when sent to the Resource Server.
- `nonce` claim may be required by the server to strengthen replay protection.

### High-Level Usage Flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server

    C->>AS: Token request + DPoP proof
    AS->>AS: Verify proof and public key
    AS->>AS: Bind access token to key thumbprint
    AS-->>C: Sender-constrained access token
    C->>RS: Access token + new DPoP proof
    RS->>RS: Verify proof signature and key binding
    RS->>RS: Validate htm, htu, iat, ath, nonce
    RS->>RS: Check jti replay per policy
    RS-->>C: Return result if valid
~~~

The client needs to generate a new proof for each new request. The same proof JWT should not be re-sent across multiple requests. The Resource Server needs to verify that the proof matches the correct access token and current request; verifying only the proof signature is not sufficient.

### Why Does DPoP Still Need Replay Detection?

A proof JWT also has a valid signature. If an attacker obtains a proof and re-sends it while the proof is still accepted, the signature remains valid. Implementations can track `jti` to detect already-used proofs, restrict the `iat` window, and use server-issued nonces.

DPoP binds the token to a key, whereas replay detection checks whether a specific proof has already been used. The two controls complement each other.

## 10. Mutual TLS and Certificate-Bound Access Tokens

With Mutual TLS (mTLS), the client and server authenticate certificates during the TLS handshake. In OAuth certificate-bound access tokens, the Authorization Server binds the token to the client certificate thumbprint, typically via the confirmation claim `cnf` and the `x5t#S256` attribute.

When the Resource Server receives an access token, it validates the token and confirms that the client certificate on the current connection matches the bound certificate. An attacker who only has the bearer token without the certificate's private key will struggle to use the token over their own mTLS connection.

mTLS does not automatically prevent all replays on the same endpoint or on a compromised device. If an attacker controls the legitimate client or the private key is leaked, the binding can be bypassed. TLS termination infrastructure must also be configured so that the Resource Server receives trustworthy client certificate evidence, never accepting self-asserted client certificate headers.

## 11. What Role Do Token Revocation and Denylists Play?

Replay prevention and token revocation are two related but distinct goals:

- **Replay detection:** rejects a previously used token/assertion/proof under a one-time-use policy.
- **Revocation:** rejects a token that is still within its lifetime but has been invalidated due to logout, compromise, or permission changes.

With self-contained JWTs, a Resource Server can usually verify tokens without central state lookup. This makes immediate revocation harder without additional mechanisms.

A denylist can store revoked `jti` values or token hashes until the token expires. Upon receiving a token, the Resource Server checks the signature and claims, then checks revocation status. The denylist must be shared across instances and updated promptly.

OAuth Token Introspection (RFC 7662) allows a Resource Server to query the Authorization Server regarding token status. This approach adds network and central-state dependencies, but can reflect revocations faster according to AS policy.

A denylist should not be confused with a replay cache:

| Mechanism | What a Record Represents | Behavior |
| --- | --- | --- |
| Replay cache | Assertion/proof/token has already been used | Rejects subsequent uses within policy scope |
| Revocation denylist | Token has been revoked | Rejects all remaining uses |
| Allowlist/session store | Token/session is currently permitted | Accepts only while state remains valid |

## 12. Preventing Duplicate Business Operations with Idempotency

Even when tokens and request proofs are valid, a client may resend a request due to timeouts, dropped connections, or automatic retries. If the request creates an order or processes a payment, repeated execution can cause unintended side effects.

An API can support an `Idempotency-Key` or a client-generated transaction identifier:

~~~http
POST /payments HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: payment-attempt-8f2a
Content-Type: application/json

{"amount":250000,"currency":"VND"}
~~~

The server stores the result tied to the idempotency identifier and appropriate principal. When receiving the same key again within policy scope, the server returns the stored result or handles it per retry rules instead of creating a new transaction.

A good design requires:

- Scoping the key to the client/subject and endpoint or operation type.
- Recording the key and result atomically alongside the business state change.
- Verifying that the payload is consistent with the original request.
- Defining key retention duration and how in-flight retries are handled.
- Not using an idempotency key as a credential replacing authentication.

Idempotency prevents business operations from being executed repeatedly by accident; it does not replace token verification or proof replay protection.

## 13. Combining Multiple Layers of Defense

No single claim or mechanism solves every form of replay. Controls can be combined by objective:

| Risk | Appropriate Control |
| --- | --- |
| Token stolen and used within its lifetime | Sender-constrained tokens, endpoint protection, and token storage security |
| One-time assertion re-submitted | `jti` + atomic replay cache |
| DPoP proof re-sent | Validate `jti`, `iat`, nonce, and key binding |
| Token revoked before expiration | Denylist, introspection, or session state |
| Payment request retried | Idempotency key and safe transactions |
| Request eavesdropped on the network | TLS/HTTPS and proper transport configuration |
| Token used at the wrong API | Validate `aud`, issuer, and token profile |
| Token lifetime too long | Short lifetime aligned with purpose |

A profile may require a one-time assertion at the token endpoint while still issuing an access token reusable for several minutes. In that case, the replay cache applies to the assertion; the access token is protected by lifetime, sender constraint, revocation, and its own policies.

## 14. Example: The Same JWT Sent Twice

Suppose a client sends a JWT assertion to the token endpoint. The assertion has valid `iss`, `sub`, `aud`, `exp`, and `jti`; the signature is verified with a trusted public key.

### Without a Replay Cache

~~~text
Request 1:
  Signature valid
  iss/aud/exp valid
  jti = assertion-123
  -> Accept

Request 2:
  Signature valid
  iss/aud/exp valid
  jti = assertion-123
  -> Accept again
~~~

Every cryptographic and claim check still succeeds because the contents of both requests are identical. The system has no information indicating that `jti` was already accepted.

### With an Atomic Replay Cache

~~~text
Request 1:
  Signature valid
  iss/aud/exp valid
  atomic insert issuer:jti -> success
  -> Accept

Request 2:
  Signature valid
  iss/aud/exp valid
  atomic insert issuer:jti -> already exists
  -> Reject as replay
~~~

The difference lies in the usage state stored at the AS, not in the JWT's signature.

## 15. Common Pitfalls

| Pitfall | Consequence | Remediation |
| --- | --- | --- |
| Thinking a valid signature means the token has never been used | Stolen bearer tokens can still be reused | Add an appropriate replay policy |
| Using only `exp` to prevent replay | The token can be used multiple times before expiry | Use `jti`/replay cache or sender constraints |
| Having `jti` without storing state | Cannot detect a second submission | Atomically record and check `jti` |
| Using per-instance local cache | Replay can succeed against another node | Use a shared replay store or synchronization mechanism |
| Checking then writing in two separate operations | Race condition allows two requests to succeed together | Use atomic unique insert/transaction |
| Applying one-time `jti` to all access tokens | Legitimate user's second request is rejected | Distinguish multi-use access tokens from one-time assertions |
| Using timestamp without nonce/state | Requests can still be replayed within the time window | Combine timestamp with nonce/sequence and replay detection |
| Trusting a DPoP proof solely because its signature is valid | Captured proofs can be replayed | Verify binding, timing, nonce, and `jti` per policy |
| Confusing revocation with replay detection | Fails to handle revoked or already-used tokens properly | Design two separate states |
| Relying only on TLS | Tokens leaked at endpoints/logs can still be replayed | Protect endpoints, logs, and use sender constraints |
| Lacking idempotency for critical operations | Retries may create duplicate transactions | Use idempotency keys and store results atomically |

## 16. Anti-Replay Design Checklist

**For JWTs and assertions**

- Determine whether the token is a multi-use bearer token or a one-time assertion.
- Do not treat a valid signature as proof that a token has never been used.
- Require an appropriate `exp` and limit lifetime.
- Validate `iss`, `aud`, `nbf`, and `iat` per profile.
- Require `jti` when unique identification of a token/proof is needed.
- Use an atomic replay cache if the token must be single-use.
- Retain replay state at least until the token is no longer accepted.
- Share replay state across instances and regions as required.
- Define retry behavior when an assertion has already been marked used.

**For access tokens**

- Consider DPoP or mTLS certificate-bound tokens in environments with high bearer token theft risk.
- Protect client private keys and properly verify key binding on the Resource Server.
- Have a revocation or introspection mechanism when early token invalidation is required.
- Do not use ID tokens or assertions in place of access tokens.
- Do not write tokens into logs, traces, or URLs.

**For business requests**

- Use nonce/timestamp and request signatures if the protocol requires per-request freshness.
- Use idempotency keys for side-effecting operations when clients may retry.
- Ensure idempotency writes and business state changes are atomically synchronized.
- Test duplicate requests, concurrent requests, retries after timeout, and cross-node replay.

**Remember:** A JWT signature answers whether the data has been altered and matches the issuing key; it does not answer whether the token has already been used. Bearer tokens can be replayed within their validity window. `exp` only limits the window, and `jti` only identifies—preventing replay only when stored and checked atomically. For single-use tokens, use a replay cache; for multi-use access tokens, consider sender-constrained tokens, revocation, and short lifetimes; for business operations, add idempotency.

### Standard References

- **RFC 7519 — JSON Web Token (JWT):** registered claim `jti` and JWT identification.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer tokens can be used by any party holding the token.
- **RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants:** JWT assertions and the ability to use `jti` to prevent replay.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** binding access tokens to client certificates.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** per-request proof-of-possession and key binding.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking token status at the Authorization Server.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** recommendations for protecting tokens and reducing credential usage risks.
