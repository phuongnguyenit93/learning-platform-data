# What JWT Does Not Guarantee on Its Own: Confidentiality, Revocation, and Replay Resistance

JSON Web Token (JWT) is a format for representing claims exchanged between parties. The fact that a system uses JWT **does not automatically guarantee** that content stays confidential, that tokens can be revoked immediately, or that a valid message cannot be replayed. These properties must be designed and enforced using mechanisms matched to the threat model.

This lesson belongs to the **Trust Fundamentals** chapter of the **Security – JSON Web Token (JWT)** module. It focuses on three key limitations: **confidentiality**, **revocation**, and **replay resistance**, applicable to browsers, mobile applications, backends, and APIs on any platform, independent of programming language or framework.

## 1. JWT Is a Format, Not a Comprehensive Security Guarantee

JWT defines how a set of claims is represented. The name JWT itself does not say whether the token is signed, encrypted, sender-bound, or revocable. Protection depends on the JOSE structure used:

| Form | Mechanism | Properties It Can Provide | What Is Not Guaranteed Automatically |
| --- | --- | --- | --- |
| Signed JWS (digital signature) | Signed with private key, verified with public key | Integrity and signing-origin authentication when key is bound to a trusted issuer | Payload confidentiality, immediate revocation, replay resistance |
| JWS using MAC | MAC/HMAC with shared secret key | Integrity and authenticity within the key-holding group | Payload confidentiality, distinguishing which group member created the MAC, revocation, replay resistance |
| JWE with appropriate AEAD | Content encryption and cryptographic authentication | Confidentiality plus integrity of ciphertext and protected associated data | Issuer identity across all models, revocation, and replay resistance |
| Unprotected JWT | Claims representation only, e.g. unsecured JWS | No trustworthy cryptographic protection for claims | Integrity, origin, confidentiality, revocation, and replay resistance |

In most API access systems, access tokens must be protected by a cryptographic authentication mechanism per an accepted profile. A syntactically parseable token or Base64url-decodable payload is **not** proof of a valid token.

Three questions must be separated:

1. **Confidentiality:** can unauthorized parties read the claims or data?
2. **Revocation:** when a token or privilege is no longer accepted, how and how quickly does the resource server know?
3. **Replay resistance:** if a valid token or request is copied, does the system prevent reuse?

A JWS signature primarily addresses integrity and signing origin. It does not automatically answer the three questions above.

## 2. JWT Does Not Automatically Guarantee Confidentiality

### 2.1. Base64url Is Not Security Encryption

A Compact JWS typically has three parts:

~~~text
BASE64URL(protected_header).BASE64URL(payload).BASE64URL(signature)
~~~

The header and payload are Base64url-encoded so they can be transmitted as a string. This is not cryptographic encryption for confidentiality. Anyone holding the token can Base64url-decode and read the contents without needing the signing key.

Example decoded payload:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "aud": "https://billing-api.example.org",
  "scope": "invoice:read",
  "email": "user@example.org",
  "tenant_id": "company-7",
  "exp": 2000000000
}
~~~

Anyone holding the JWS can read the email, tenant, and other claims. The signature only detects unauthorized modifications to the signed data; it does not hide the content.

**Do not put data in a JWS that the token holder is not permitted to read**, such as passwords, payment card numbers, secret keys, health records, or unnecessary personal data. Apply minimal claims and look up sensitive data via access-controlled APIs.

### 2.2. Signing Is Not Encryption

| Mechanism | Can a Party Without the Key Read the Payload? | Can Modifications Be Detected? |
| --- | --- | --- |
| Signed JWS (digital signature) | Yes | Yes, if signature and key are properly verified |
| JWS with HMAC | Yes | Yes, if MAC is properly checked |
| JWE | Plaintext cannot be read without the proper decryption key | Yes, with authenticated encryption configurations such as AEAD |

Digital signatures and HMAC provide integrity/authenticity evidence under their respective key models. To protect confidentiality, encryption is required. Do not compose cryptographic primitives manually; use JOSE standards and trusted libraries.

### 2.3. JWE Provides Confidentiality, Yet Still Has Limits

JWE (JSON Web Encryption) encrypts JWT content for recipients authorized to decrypt. JWE Compact Serialization typically has five parts:

~~~text
BASE64URL(protected_header).BASE64URL(encrypted_key).BASE64URL(iv).BASE64URL(ciphertext).BASE64URL(authentication_tag)
~~~

With an authenticated encryption algorithm such as AES-GCM:

- Claims inside the ciphertext are not visible in plaintext to parties lacking the decryption key.
- The tag enables detecting alterations to the ciphertext or protected associated data.
- The protected header remains readable; do not put secrets in the header.
- Size, timing, sender/recipient, or external metadata can still leak information.

**JWE does not automatically authenticate the issuer's identity across all models.** For instance, anyone holding the recipient's public key can craft encrypted data addressed to the recipient. Successful decryption by the recipient does not confirm the content came from a specific issuer. If independent origin authentication is required, sign the content with JWS and then encrypt the JWS into a JWE, then decrypt and verify the inner signature in the proper order.

### 2.4. TLS Protects Transport, Not the Token Itself

TLS protects data in transit between connection endpoints and helps authenticate endpoints per certificate configuration. TLS does not:

- Prevent XSS from reading tokens out of JavaScript storage.
- Prevent malware or privileged users on the device from capturing tokens.
- Prevent applications from writing tokens to logs or sending them to analytics by mistake.
- Conceal JWS payloads after the token reaches the recipient.
- Revoke copied tokens.

A request can travel securely over HTTPS while the token still leaks in browsers, proxies, backend logs, or observability tools. Protecting confidentiality must cover storage, processing, and logging as well.

### 2.5. Ways to Reduce Claim Exposure Risks

1. Include only the claims necessary for access decisions.
2. Never put passwords, private keys, shared secrets, payment data, or unnecessary sensitive data into tokens.
3. Use JWE when encrypting payloads for specific recipients is genuinely required and decryption key management is in place.
4. If sensitive data can be fetched via an API, prefer keeping it at the resource server protected by authorization.
5. Protect tokens in storage and transit; never place tokens in URLs, logs, traces, tickets, or screenshots.
6. Restrict which people and workloads are authorized to decrypt JWEs; encryption helps little if every component holds the decryption key.

## 3. JWT Does Not Automatically Provide Immediate Revocation

### 3.1. Why Can a JWT Remain Valid After a User Is Locked Out?

A resource server can verify a JWT signature offline with a public key without querying the authorization server on every request. This reduces latency and network dependency, yet the server typically sees only the claims issued previously.

Suppose an access token is issued at 09:00, expiring at 10:00. At 09:20, an administrator locks the account or revokes privileges. If the resource server verifies only the signature and time claims, the token may continue to be accepted until 10:00.

~~~mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant C as Client
    participant API as Resource Server
    AS->>C: Issue JWT exp = 10:00
    C->>API: Request with JWT at 09:10
    API->>API: Offline verification succeeds
    AS->>AS: Revoke privileges at 09:20
    C->>API: Request with JWT at 09:25
    API->>API: Checks only signature and exp
    API-->>C: May still accept
    Note over AS,API: Resource Server is unaware of new revocation state
~~~

A valid signature proves the token was not modified after signing; it does not prove permissions and account status remain active at the current moment.

### 3.2. The exp Claim Limits Time, Not a Revocation List

Common time claims:

- **exp (expiration time):** after this time the token must not be accepted.
- **nbf (not before):** before this time the token must not yet be accepted.
- **iat (issued at):** issuance time; usable in token-age policies.

**exp** sets an upper bound on the validity window. It does not indicate whether the token was revoked prior to that time. Systems may allow a small clock skew per policy, yet should not use overly wide clock skew to mask time-synchronization errors.

### 3.3. The jti Claim Does Not Automatically Revoke Tokens

The **jti** (*JWT ID*) claim uniquely identifies a token. It is useful for building denylists or correlating events, yet the claim itself does not invalidate a token.

To block tokens by `jti`, the resource server must have lookup state:

1. Read `jti` after verifying the token.
2. Look up `jti` in a denylist or revocation state store.
3. If `jti` is blocked, reject the token.
4. Retain the record long enough to cover the window during which the token could still be accepted.

If the API does not look up state, simply adding `jti` to a JWT provides no revocation capability.

### 3.4. Revoking a Refresh Token Does Not Mean Issued Access Tokens Are Revoked

Refresh tokens allow clients to request new access tokens. When a refresh token is revoked, the authorization server can reject requests for new tokens. Yet previously issued access tokens can remain valid to resource servers verifying offline.

Therefore, distinguish:

| Action | Typical Effect | What Still Needs Handling |
| --- | --- | --- |
| Revoke refresh token | Prevents using that refresh token to obtain new access tokens | Existing access tokens may still be accepted |
| Log out session at authorization server | Terminates or invalidates session/refresh token per policy | Resource servers need state awareness to block access tokens immediately |
| Revoke access token via revocation endpoint | Authorization server marks token revoked per protocol | Resource servers must introspect or receive revocation state otherwise |
| Add `jti` to denylist | Blocks matching token ID wherever the denylist is queried | All relevant resource servers must check the list promptly |
| Rotate signing key | Can stop verifying tokens signed with the old key | Broad impact on tokens sharing that key; distinguish normal rotation from key compromise |

## 4. Ways to Manage Token Revocation and State

No single approach fits every system. The choice depends on maximum acceptable revocation latency, number of APIs, availability requirements, and state-management capabilities.

### 4.1. Short-Lived Access Tokens

Short access token TTLs limit how long an attacker can use a token after exposure or after privileges change.

**Advantages:**

- Resource servers can verify offline.
- No per-request state lookup needed.
- Validity window of exposed tokens is bounded.

**Limitations:**

- No immediate revocation; tokens remain acceptable until expiration.
- Overly short TTLs increase refresh frequency, system load, and UX error risk.
- Refresh tokens must still be protected and revoked.

TTLs should reflect resource sensitivity, privilege level, device risk, and revocation SLA. A token reading only public data may have different requirements from one executing payments or admin tasks.

### 4.2. Token Introspection

OAuth Token Introspection lets a resource server ask the authorization server about a token's state and metadata. The authorization server can return whether the token is active, along with subject, client, scope, and expiration per profile.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as Resource Server
    participant AS as Authorization Server
    C->>API: Request with access token
    API->>AS: Introspection request
    AS-->>API: active = true/false and metadata
    alt Token active and permissions match
        API-->>C: Process request
    else Token inactive or insufficient permissions
        API-->>C: Reject
    end
~~~

**Advantages:** centralized state; revoked tokens can be reflected on the next introspection call; works with opaque tokens and certain JWT profiles.

**Limitations:** adds latency, depends on authorization server availability, requires resource-server authentication when calling introspection, and requires cache design. Caching `active` results too long extends effective revocation delay accordingly.

### 4.3. Denylist by jti or Fingerprint

A resource server or state service can store revoked tokens. Lookup keys can be `(issuer, jti)` pairs or secure token fingerprints.

Principles:

- Record `jti` only after verifying the token and issuer.
- Namespace by issuer to avoid `jti` collisions across issuing sources.
- Set record TTL at least until the token can no longer be accepted, accounting for clock skew.
- Ensure all relevant resource servers query the state.
- Handle caching and synchronization so blocked tokens are not still accepted.

Denylists add state and lookup overhead. If every token of a session or subject must be revoked, a session identifier, token version, account status, or separate session management may be needed instead of blocking individual `jti` values.

### 4.4. Checking Account or Session State

For sensitive operations, the resource server can check current account, session, tenant, or privilege state from a trusted data source. For example:

- Is the account locked?
- Was the login session revoked?
- Are admin permissions still active?
- Is the tenant suspended?
- Does the current permission version match the version claim in the token?

This reflects the latest business state yet increases dependency on central data stores. Results may be cached per SLA, though long caching increases revocation delay.

### 4.5. Signing Key Rotation

Scheduled signing key rotation is standard key management. When a private key is compromised, distrusting that key blocks all tokens signed with the old key once resource servers update configuration.

However, key rotation has broad impact:

- Valid unexpired tokens signed with the old key may also be rejected.
- JWKS caching and update propagation across APIs must be accounted for.
- If a key leaked, attackers may have minted forged tokens; assess token scope and past events.
- Do not delete old keys too early during normal rotation; yet during a compromise, prioritize distrusting the key per emergency plans.

### 4.6. Comparing Revocation Options

| Mechanism | Revocation Speed | State Required | Operational Cost | Best Fit When |
| --- | --- | --- | --- | --- |
| Short TTL | Upon token expiration | No per-token state | Low to medium | A short validity window is acceptable |
| Introspection | Near real-time depending on cache | State at authorization server | Medium to high | Centralized state and fast revocation needed |
| `jti` denylist | Fast depending on sync/cache | List of blocked tokens | Medium | Specific tokens must be revoked |
| Session/account checks | Per query/cache latency | Session or account state | Medium to high | Permissions and statuses change frequently |
| Signing key rotation | Can block in bulk after updates | Key and JWKS management | High during incidents | Signing key leaked or emergency rotation needed |

Define a concrete target, such as "revoked tokens must be rejected within at most 60 seconds". Derive cache TTLs, synchronization mechanisms, and tests from that target. Never claim "instant revocation" if caches exist or resource servers still verify offline.

## 5. JWT Does Not Inherently Prevent Replay

### 5.1. What Is a Replay Attack?

A replay attack occurs when an attacker records a valid message or authentication evidence and sends it again later. The content may be unmodified; the signature remains valid.

At least three forms should be distinguished:

1. **Token replay:** copying a bearer token and using it in another request.
2. **Request replay:** recording an entire valid HTTP request, including method, URL, body, and credentials, and resending it.
3. **Proof replay:** copying a signed proof or protocol nonce/proof and resending it in a context the server still accepts.

For example, a validly authenticated request creates a payment order. An attacker captures and resends the request. Without deduplication or business confirmation, the same action may occur twice.

### 5.2. Why Does a JWT Signature Not Prevent Replay?

A JWS signature protects token contents from tampering. When a token is copied verbatim:

- Header is unchanged.
- Payload is unchanged.
- Signature still matches.
- Time claims remain valid until expiration.

Thus, a resource server may accept multiple requests bearing the same bearer token. JWT does not automatically remember prior token usage, bind the token to a device, or ensure a request executes only once.

### 5.3. exp Only Bounds the Replay Window

Short-TTL tokens reduce the timeframe during which an exposed token can be used. However, while the token remains valid, an attacker can still replay it repeatedly.

TTL is an impact-reduction measure, not a complete anti-replay mechanism.

### 5.4. jti Supports Replay Prevention Only With State

A token with a unique `jti`:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "aud": "https://payments.example.org",
  "jti": "request-or-token-id-123",
  "exp": 2000000000
}
~~~

If the API merely reads `jti` and ignores it, the token can still be replayed. To detect replay with `jti`, the API must record used or blocked IDs and check consistently. Across multiple instances, check-and-record must be atomic so two concurrent requests cannot both pass the check.

Additionally, distinguish a `jti` identifying a **token** from a nonce identifying a **proof/request**. One access token can legitimately be used across many different requests; blocking every reuse of a token's `jti` inadvertently turns it into a one-time token and breaks the standard bearer model.

## 6. Anti-Replay Measures

Choose measures based on the type of replay to prevent. Preventing token reuse, preventing proof reuse, and preventing duplicate transaction execution are three related yet distinct problems.

### 6.1. Sender-Constrained Tokens

Sender-constrained tokens bind an access token to proof of possessing a key or certificate. Attackers who obtain only the token without the corresponding key struggle to use the copied token.

Two common mechanisms:

- **DPoP:** client signs per-request proofs using a private key; access token is bound to the corresponding public key.
- **mTLS-bound access tokens:** token is bound to a client certificate; resource server verifies the mTLS connection and binding info.

Sender constraints reduce the risk of copied tokens, yet do not solve every endpoint compromise. If malware can use the key on the device or invoke the app to sign proofs, it can still make valid requests.

### 6.2. DPoP: Request-Bound Proofs

A DPoP proof typically contains details such as:

- **htm:** HTTP method.
- **htu:** target URI per DPoP rules.
- **iat:** proof creation timestamp.
- **jti:** unique identifier of the proof.
- **ath:** hash of the access token when the proof accompanies an access token.
- **nonce:** server-provided value when deployment requires nonces.

The resource server verifies the proof signature, public key, and binding to the access token; validates method, URI, timing, and nonce per policy. To detect replayed proofs, the server can store seen proof `jti` values over a time window and reject duplicates. Server-issued nonces help bind proofs to fresh challenges.

DPoP does not mean the server automatically prevents replay if it skips checking duplicate proofs or required nonces per profile. Systems must implement the full requirements of RFC 9449.

### 6.3. mTLS and Certificate-Bound Tokens

With mTLS, the client presents a certificate during the TLS handshake. The authorization server can bind the access token to the certificate fingerprint. The resource server matches the current connection's certificate against the binding info in the token.

Having only a copy of the access token without the certificate's private key prevents an attacker from easily using the token over a different connection. Certificates, private keys, renewals, revocations, and proxy termination must be managed accurately; if TLS terminates at a gateway, certificate info must be forwarded across a verified trust boundary.

### 6.4. Nonces, Timestamps, and Request Identifiers

For one-time messages or transactions:

- **Nonce:** a random value or unique challenge issued for a request/session.
- **Timestamp:** bounds message freshness; the server rejects messages too old or too far in the future per policy.
- **Request ID / message ID:** unique identifier to detect already-processed messages.
- **Replay cache:** stores used IDs within the validity window and rejects duplicates.

These values must be bound via signature/MAC or message authentication. If an attacker can alter timestamps or request IDs without failing verification, they provide no protection.

A general flow:

~~~text
verify_message_authenticity(message)
verify_timestamp_within_allowed_window(message.timestamp)
verify_nonce_or_request_id_is_fresh(message.id)
atomically_record_message_id_as_used(message.id)
execute_operation_once()
~~~

This is illustrative pseudocode. Checking and recording IDs must be atomic in multi-instance environments; otherwise, two concurrent requests could both observe the ID as unused.

### 6.5. Idempotency and Preventing Duplicate Transactions

**Idempotency** is the property that repeating the same operation with the same identifier does not duplicate business side effects. For example, a client sends a payment request with an idempotency key; on timeout and retry, the server returns the stored result instead of creating a new transaction.

Idempotency does not replace authentication and anti-replay:

- Requests must still carry valid tokens and appropriate permissions.
- Idempotency keys must be scoped to the principal/client, endpoint, and relevant business payload.
- The server must persist processing state and ensure atomic updates.
- Do not use a single predictable key shared across users.
- Define key retention lifetimes and how to handle requests reusing a key with different payloads.

Idempotency prevents duplicate business effects on retries or replays of certain requests, yet does not stop an attacker from reading data or calling other endpoints using a stolen token.

## 7. Combining Confidentiality, Revocation, and Anti-Replay Protections

All three requirements must be addressed across multiple layers. A reference design:

~~~mermaid
flowchart TD
    A["Authorization Server issues token"] --> B["Token has minimal scope/audience and reasonable TTL"]
    B --> C["Client stores token securely"]
    C --> D["Send request over TLS"]
    D --> E["Resource Server verifies issuer, audience, expiration, and signature"]
    E --> F["Check revocation state when policy requires"]
    F --> G["Verify sender proof / nonce / request ID if applicable"]
    G --> H["Evaluate resource permissions"]
    H --> I["Execute with idempotency for deduplicated operations"]
    I --> J["Audit event without secret tokens"]
~~~

Layers do not replace one another:

| Goal | Primary Controls | Remaining Limitations |
| --- | --- | --- |
| Keep claims confidential | JWE, minimize claims, control decryption keys | Metadata/headers may still leak; key holders can still read |
| Protect tokens in transit | TLS | Endpoints, storage, and logs can still expose tokens |
| Limit usage window | Short `exp`/TTL | No immediate revocation before `exp` |
| Early revocation | Introspection, denylist, session/account status | Caching and sync introduce latency |
| Reduce replay of copied tokens | DPoP or mTLS-bound tokens | Compromised endpoints can still use keys |
| Block replayed proofs/requests | Nonce, timestamp, proof `jti`, replay cache | Requires state, synchronization, and proper time windows |
| Prevent duplicated transactions | Idempotency keys and atomic processing | Does not replace authentication, authorization, or confidentiality |

## 8. Real-World Examples

### Scenario A — JWS Payload Contains Sensitive Info

An application puts email, phone number, and customer ID into a JWS access token. A user copies the token into a debug tool and someone else Base64url-decodes it to read the payload.

**Lesson:** signatures do not hide claims. Minimize data in tokens; use JWE or authorization-controlled APIs if content confidentiality is genuinely needed.

### Scenario B — User Locked Out While JWT Remains Unexpired

An administrator locks an account at 09:20. A JWT issued at 09:00 expires at 10:00. The API verifies only signature and `exp` and continues accepting the token.

**Lesson:** offline JWTs do not automatically learn new state. Choose TTL, introspection, denylists, or session/account checks per revocation SLA.

### Scenario C — Refresh Token Revoked, Yet Access Token Still Works

The authorization server revokes a refresh token. A previously issued JWT access token is still accepted by the API because it verifies offline without checking state.

**Lesson:** revoking a refresh token blocks minting new tokens; it does not implicitly invalidate existing access tokens.

### Scenario D — Replaying a Money-Transfer Request

A client sends a transaction creation request. An attacker captures the request containing an unexpired token and replays it. The API verifies the JWT successfully and creates the transaction again.

**Lesson:** token signatures do not stop request replay. Use sender constraints, nonces/request IDs, or idempotency for financial operations; ensure atomic checks and recording.

### Scenario E — jti Present in JWT Yet Never Checked

An issuer generates each JWT with a unique `jti`. The resource server does not store state or check `jti`. The token is copied and used repeatedly.

**Lesson:** `jti` is only an identifier. To prevent replay or revoke by `jti`, there must be a stateful mechanism actively queried by the resource server.

### Scenario F — Replayed DPoP Proof

A client signs a DPoP proof containing `jti` and `iat`. The resource server checks only the signature without checking already-used proofs or required nonces. An attacker copies the proof and replays it within the acceptance window.

**Lesson:** implement full freshness and replay checks per RFC 9449; a proof signature alone does not ensure single-use proofs.

## 9. Choosing Controls Based on Requirements

| System Requirement | Design Direction That May Fit |
| --- | --- |
| Payload holds only subject, audience, scope, and times; multiple APIs need offline verification | Asymmetrically signed JWS, TLS, minimal claims, and appropriate TTL |
| Claims hold data that must stay hidden from the token holder | Omit data from token if possible; if needed, JWE with recipient key management |
| Privileges must be revocable quickly | Opaque tokens + introspection, or JWT combined with introspection/denylist/session state |
| Only need to bound exposure window of leaked tokens | Short TTL paired with storage and refresh-token protection |
| Standalone copy of access token must not suffice to call API | DPoP or mTLS-bound access tokens |
| Sensitive requests must never execute twice | Nonce/request ID, replay cache, and business-level idempotency |
| A web application only needs internal login sessions | Session cookies and a session store may be simpler than JWT |
| Need both payload confidentiality and issuer authentication | JWS nested in JWE, fully verifying every layer |

## 10. Design Checklist

### Confidentiality

- [ ] Never confuse Base64url with encryption.
- [ ] Never put passwords, secret keys, or unnecessary sensitive data into JWS.
- [ ] Choose JWE when payload protection is required and define who is allowed to decrypt.
- [ ] Account for metadata in protected headers and external data that can still leak.
- [ ] Use TLS and protect storage, logs, traces, URLs, clipboards, and endpoints.

### Revocation

- [ ] Define the maximum acceptable revocation latency.
- [ ] Set TTLs matched to data sensitivity and risk.
- [ ] Never treat `exp` as an immediate revocation mechanism.
- [ ] Never treat `jti` by itself as a denylist.
- [ ] Distinguish refresh token revocation from revoking already-issued access tokens.
- [ ] Choose introspection, denylist, session/account state, or rotation per requirements.
- [ ] Factor cache TTLs and sync latency into the revocation SLA.

### Replay Resistance

- [ ] Identify whether token replay, request replay, or proof replay must be prevented.
- [ ] Consider DPoP/mTLS for tokens requiring sender binding.
- [ ] Verify freshness, nonces, request IDs, and proof `jti` when required by profile.
- [ ] Store replay state using atomic operations and appropriate retention windows.
- [ ] Use idempotency for business operations that must avoid duplicate transactions.
- [ ] Never confuse idempotency with authentication or authorization.

## 11. Self-Check

| Question | Answer |
| --- | --- |
| Can someone holding a signed JWS read the payload? | **Yes.** The payload is typically only Base64url-encoded, not encrypted for confidentiality. |
| Does a JWT signature prevent a token from being copied and replayed? | **No.** An intact token retains a valid signature. |
| Does `exp` revoke a token immediately when an account is locked? | **No.** `exp` only limits the expiration timestamp. |
| Does merely adding `jti` prevent request replay? | **No.** State must be stored and checked, or another anti-replay mechanism must be used. |
| Does revoking a refresh token automatically invalidate current JWT access tokens? | **No.** Offline resource servers may continue accepting current access tokens. |
| Does JWE automatically prove who issued the content? | **Not in all models.** Separate origin authentication is needed, such as an inner JWS signature. |
| Does TLS prevent tokens from leaking in browser storage or logs? | **No.** TLS protects the transport channel between connection endpoints. |
| Does DPoP require checking for replayed proofs? | **Yes.** Freshness, `jti`/nonce, and profile bindings must be checked. |
| Does idempotency replace authorization? | **No.** Requests still require valid authentication and permissions. |
| If revocation must occur within 30 seconds, does offline JWT alone with a 15-minute TTL meet that? | **No.** A state/revocation mechanism checked within the defined SLA is required. |

## 12. Key Takeaways

- **JWT is a claims format**; it does not inherently guarantee confidentiality, revocation, or replay resistance.
- **JWS protects integrity/origin authentication per key**, yet payloads are generally readable. Base64url is not encryption.
- **JWE protects confidentiality and cryptographic integrity per configuration**, yet does not automatically authenticate the issuer in all models.
- **`exp` limits time**, not a revocation mechanism. Offline-verified JWTs may remain accepted after permissions have changed.
- **`jti` helps revocation/replay only when checked against state**; a claim does not create state on its own.
- **Bearer tokens can be replayed** if copied. DPoP and mTLS bind tokens to senders; nonces, proof IDs, and replay caches address freshness.
- **Idempotency prevents duplicate business effects** within its designed scope, and does not replace authentication or authorization.
- Designs must define explicit SLAs for confidentiality, revocation, and replay resistance, then test those commitments directly.

### Standards and References

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7515 – JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 – JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 6750 – OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 – OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 – OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 – OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 – OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
