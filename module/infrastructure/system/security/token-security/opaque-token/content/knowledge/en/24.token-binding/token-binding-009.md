# Implementation Trade-offs

## 1. Architectural Problem: How Far Should Stolen Tokens Be Protected?

In OAuth 2.0, a **Bearer access token** is a credential that whoever holds the token can present to a **Resource Server (RS)** to request access. With an **opaque access token**, the token string does not contain information that the RS is permitted to decode on its own; the RS typically verifies the token via **introspection** at the **Authorization Server (AS)** per RFC 7662. However, an unpredictable token **does not mean it is hard to reuse after exposure**: if an attacker obtains the token and the token is still active, they can send the token to an API with the matching audience.

**Token binding**, in the practical sense used in this lesson, means **binding the use of an access token to a proof of the sender**, such as a cryptographic key or client certificate, instead of only requiring possession of the token string. In modern OAuth, two representative mechanisms are:

- **DPoP — Demonstrating Proof of Possession (RFC 9449):** the client signs a proof JWT for the request using a private key; the AS binds the token to the corresponding public key; the RS verifies the proof, token binding, and freshness.
- **mTLS certificate-bound access token (RFC 8705):** the AS binds the token to a client certificate; the RS verifies that the client certificate used when establishing the TLS connection matches the token's binding.

**Point of distinction:** “Token Binding” is also the name of a separate historical HTTP/TLS mechanism/protocol; this lesson uses *token binding* in the broad sense of **sender-constrained OAuth access tokens**, without assuming that browsers support the historical HTTP Token Binding protocol.

For example, suppose an attacker obtains an opaque token `T1` from logs:

~~~text
Không sender-constraining:
  attacker có T1 -> Authorization: Bearer T1
  RS kiểm tra active/aud/scope, có nguy cơ coi là caller hợp lệ.

DPoP-bound token:
  attacker có T1 nhưng không có private key K1.
  Attacker ký proof bằng K2 -> public key không khớp binding K1.
  RS từ chối.

mTLS-bound token:
  attacker có T1 nhưng không có private key của certificate C1.
  RS không nhận được certificate C1 đã xác thực.
  RS từ chối.
~~~

Token binding **reduces the value of stealing the token string alone**, but increases costs in development, key/certificate management, client support, proxies, caching, verification, and error handling. This is precisely the **implementation trade-off** that must be decided according to the threat model.

This lesson belongs to the **Token binding** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. Its content connects opaque access tokens, JWTs, introspection, scope, audience, lifetime, revocation, caching, and fault tolerance to help choose a token binding mechanism that delivers real benefit.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish **Bearer**, **DPoP**, and **mTLS-bound** tokens in terms of the proof required when calling an RS.
2. State the **AS–RS conditions** for binding an **opaque token** to a key/certificate.
3. Evaluate the **complexity of proof verification, key rotation, replay stores, gateways, and multi-region setups**.
4. Estimate the impact on **latency, availability, cost, and operational risk**.
5. Build a migration roadmap from Bearer to sender-constrained tokens with testing and safe rollback.

## 2. “Binding” Can Have Many Meanings—Do Not Conflate Them

In an OAuth architecture, there are often many binding relationships:

| Binding Type | Example | What Does It Solve? | Is It Enough Against Stolen-Token Replay? |
| --- | --- | --- | --- |
| **Issuer binding** | Only trust `iss=https://auth.example.com` | Does not accept tokens from an unknown AS | **No** |
| **Audience/resource binding** | Token `aud=Orders API` | Prevents using an Orders token at Payments | **No** when the attacker calls Orders properly |
| **Scope/grant binding** | Only `orders.read` | Limits delegated actions | **No**, the attacker still has that permission |
| **Client/grant metadata binding** | AS records `client_id`/`sub` | Knows which client/subject the token was issued to | **No**, if the RS only sees the token |
| **Sender-constraining** | `cnf.jkt` DPoP or `cnf.x5t#S256` mTLS | Requires proving possession of the key/certificate | **Can significantly reduce** the risk of token-only leakage |
| **Business object binding** | Only allows editing orders of the matching tenant | Prevents BOLA/IDOR | **No** if the attacker has the same subject permissions |
| **Operation binding** | Idempotency key for POST | Prevents duplicate side effects on retry | Not sender authentication |

In a good design, these layers **complement one another**, rather than replacing one another.

For example, suppose a token is issued by the AS for `orders.read`, Orders audience, with DPoP binding:

- RS checks DPoP key binding → the caller has the matching key.
- RS checks audience → the token is intended for Orders.
- RS checks scope → read-only access.
- RS checks `exp`/revocation → the token is still valid.
- RS checks ACL/tenant → the user is allowed to read that specific order.

**DPoP cannot replace business authorization:** a legitimate client can still try to read someone else's order, and possessing the key does not make that action valid.

## 3. Quick Decision Table: Bearer, DPoP, or mTLS?

| Criterion | Opaque Bearer Without Sender Constraint | Opaque DPoP-Bound | Opaque mTLS Certificate-Bound |
| --- | --- | --- | --- |
| Credential at RS | `Authorization: Bearer` string | `Authorization: DPoP` + signed proof | Can use `Authorization: Bearer` + authenticated TLS client certificate |
| Protection when **only token text** is leaked | Weak | Better: without the private key, a proof matching the binding cannot be created | Better: without the cert's private key, mTLS cannot authenticate with the matching binding |
| OAuth client changes | Light | Must generate/hold key, sign proof per request, handle nonce | Needs certificate/private key, TLS client-auth, and lifecycle |
| AS changes | Issues tokens normally | Verifies proof at issuance, stores `jkt` binding, token type | Verifies cert and stores `x5t#S256` binding |
| RS changes | Introspection + authorization | Adds proof JWT validation, thumbprint binding, replay check | Adds mTLS client cert validation and binding comparison |
| Multi-instance replay state | No proof `jti` | **Needs a solution to prevent proof reuse** within the freshness window | TLS handshake provides possession; no DPoP `jti` by default |
| API gateway/proxy | Easier to deploy | Must preserve effective method/URI, proof, and trust boundary | TLS termination complicates certificate verification |
| Browser/public client | Simple token transport, JS/XSS risks | Can be viable if WebCrypto and library/AS/RS support exist | Often difficult UX and certificate deployment integration |
| Backend/service-to-service | Easy, but bearer theft carries risk | Good if services manage keys and proofs | Often fits where well-designed PKI/service mesh already exists |
| Operational complexity | Lower | Medium–high (proof/nonce/replay/clock/key) | Medium–high (PKI, cert rotation, TLS topology) |
| Specific failure modes | AS/cache outage, token leakage | Clock skew, nonce loop, replay-store outage, bad URI mapping | Expired cert, CA/truststore, TLS termination, rollover |
| Ability to stop a compromised legitimate client | Limited | Limited if the attacker can invoke proof signing or steals the private key too | Limited if the attacker controls the service or obtains the private key |

**There is no “absolute winner”.** If clients run in a backend with strong PKI infrastructure, mTLS may be less complex than building and operating a DPoP proof store yourself. For native/mobile or browser public clients, DPoP may be more feasible than mTLS, though key protection costs and XSS handling still need evaluation.

### 3.1. General Balance Point

~~~text
Lợi ích = giảm nguy cơ sử dụng token bị lộ
Chi phí = thay đổi client/AS/RS + PKI hoặc proof verification
        + trạng thái replay + vận hành + hỗ trợ lỗi

Chọn sender-constraining khi lợi ích bảo mật theo threat model
vượt rõ chi phí và rủi ro triển khai mới.
~~~

This is a **decision framework**, not a standardized quantitative numerical formula.

## 4. Technical Mechanism of mTLS-Bound Tokens

**RFC 8705** describes mTLS client authentication and certificate-bound access tokens. With a certificate-bound access token, the AS issues a token along with a binding to the **client certificate**, usually via the SHA-256 thumbprint of the certificate. When calling the RS, the client must present the corresponding certificate through **TLS mutual authentication**.

### 4.1. Issuance and Usage Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client có cert C1/private key
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: mTLS tới token endpoint theo AS policy
    AS->>AS: Xác thực/kiểm tra cert, quyết định grant
    AS->>AS: Gắn thumbprint C1 vào access token metadata
    AS-->>C: Opaque access token T1 (certificate-bound)
    C->>RS: mTLS + Authorization: Bearer T1
    RS->>AS: Introspection T1 qua kênh tin cậy
    AS-->>RS: active=true, aud, scope, cnf.x5t#S256
    RS->>RS: So certificate từ TLS với thumbprint đã xác minh
    RS->>RS: Kiểm tra aud, scope, exp, ACL
    RS-->>C: Trả API response nếu đạt policy
~~~

Model of an introspection response **with binding**:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "client_id": "warehouse-worker",
  "exp": 1893456000,
  "cnf": {
    "x5t#S256": "thumbprint-base64url-example"
  }
}
~~~

**Standards note:** `active` is a required Boolean field in a successful RFC 7662 response, whereas `cnf` is binding metadata per a profile/extension such as RFC 8705, **not a field that automatically appears in every introspection response**. The AS and RS must have a contract defining token type/binding/metadata; the RS must not blindly trust a `cnf` sent by an HTTP client.

### 4.2. Trade-offs of mTLS

**Benefits:**

- Exposing the token string alone is insufficient to present the token if the RS enforces certificate binding.
- Can leverage existing **PKI, cert issuance, renewal, and service identity**.
- Does not require storing `jti` for every HTTP request like DPoP; private key possession is proven at the TLS layer.
- Fits centrally managed infrastructure services, where cert rollout and TLS termination are controlled.

**Costs:**

- Provisioning certificates, private keys, CA/trust chains, and rotation for many clients.
- TLS handshake/configuration, ingress/gateway, and TLS termination points must be consistent.
- Public/browser clients may not support certificate UX or convenient key binding.
- Offloading gateways must pass **proof of the verified certificate** to the RS without allowing client spoofing.
- Certificate rotation can render old tokens bound to the old cert **unusable**, even if `exp` has not been reached.

### 4.3. Distinguishing mTLS Token Binding from mTLS Client Authentication

An AS may authenticate a client with mTLS when the client requests a token. This **does not automatically guarantee** that the access token is certificate-bound or that the RS is checking the certificate.

These are two different contracts:

1. **Client authentication at the AS:** who is allowed to obtain a token?
2. **Certificate-bound access token at the RS:** who holds the matching certificate allowed to use the issued token?

If the RS only introspects `active:true` and grants access **without comparing the certificate**, sender-constraining has been bypassed.

## 5. Technical Mechanism of DPoP-Bound Tokens

**RFC 9449** uses an asymmetric key pair and a **DPoP proof JWT** signed per request. The AS binds the access token to the public-key thumbprint; the RS verifies a fresh proof, the token binding, and request policy.

### 5.1. Issuance and API Call Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Public hoặc Confidential Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>C: Sinh/lấy key pair K1
    C->>AS: Token request + signed DPoP proof
    AS->>AS: Validate proof, client/grant; bind key K1
    AS-->>C: access_token T1, token_type=DPoP
    C->>C: Tạo proof mới cho GET Orders
    C->>RS: Authorization: DPoP T1 + DPoP: signed proof
    RS->>AS: Introspect opaque token T1
    AS-->>RS: active, scope, aud, cnf.jkt
    RS->>RS: Validate proof + thumbprint + jti/iat/htm/htu/ath
    RS-->>C: API response sau authorization
~~~

Example token response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ot_dpop...illustrative-reference",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "orders.read"
}
~~~

Protected resource request:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: DPoP ot_dpop...illustrative-reference
DPoP: <signed-dpop-proof-jwt>
~~~

Illustrative DPoP proof payload:

~~~json
{
  "jti": "b741d0f6-7f13-4c95-896d-3bd03b42b93e",
  "htm": "GET",
  "htu": "https://api.example.com/api/orders/123",
  "iat": 1893455200,
  "ath": "base64url-sha256-of-access-token"
}
~~~

Points that must be verified:

- The JWT proof is signed with a matching key, `typ=dpop+jwt`, and an allowed algorithm.
- `htm` matches the HTTP method; `htu` matches the target URI according to RFC 9449 rules (do not arbitrarily compare the full URL including query/fragment).
- `ath` is the hash of the **access token presented at the RS**.
- `iat` is within the freshness window; `nonce` is valid **if required by the server**.
- `jti` has not been accepted previously within the replay window; atomic uniqueness is required.
- The proof's public-key thumbprint matches the trusted binding from the AS for the access token.
- The token is still active, and issuer/audience/scope/expiry/ACL are valid.

**Important:** A self-signed DPoP proof **is not** enough to prove token possession. If the RS forgets to compare the public-key thumbprint in the proof against the binding attached to the token by the AS, an attacker can take a leaked token and generate a different key to sign a proof.

### 5.2. Trade-offs of DPoP

**Benefits:**

- Does not require TLS client certificates or dedicated PKI for every browser/mobile client.
- The proof is bound to the method, resource URI, and access token; this helps reduce the risk of replaying the token string alone or replaying a proof to another request.
- Can be implemented with clients that have suitable JWT signing / WebCrypto / native keystore libraries.

**Costs:**

- The client must keep the private key secure and sign a proof for every request.
- The RS must verify the JWT proof in addition to introspection and maintain freshness/replay state.
- Proxies/URL rewrites must determine the exact effective URI; mistakes cause `htu` mismatches.
- Clock skew, nonce challenges, slow networks, and retries must be handled under a contract.
- Multi-instance/multi-region replay uniqueness increases centralized state costs.
- Does not completely prevent XSS on the client that can invoke the signing API, or an attacker compromising both the token and the private key.

### 5.3. Trade-offs When Using Opaque DPoP Tokens

With JWT access tokens, key binding can be placed in signed claims, depending on the applicable profile. With **opaque access tokens**, the RS must receive the binding from a trusted source, usually via **introspection**:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "exp": 1893456000,
  "cnf": {
    "jkt": "public-jwk-thumbprint-example"
  }
}
~~~

`cnf.jkt` illustrates metadata per a sender-constrained token profile/extension, **not a default of every AS supporting RFC 7662**. The AS must issue the binding properly and the RS must know how to read and check it correctly. If the response only contains `active:true` and scope but lacks key binding **for a token where DPoP is required**, the RS must reject it or handle it under a specially proven-safe contract; never turn it into a Bearer token.

## 6. Security-Level Trade-offs: What Does It Stop, What Does It Not Stop?

### 6.1. Attacker Matrix

| What the Attacker Obtains | Bearer | DPoP-Bound | mTLS-Bound |
| --- | --- | --- | --- |
| Only the access token text | Has the opportunity to use the token within its lifetime | Cannot create a proof from the bound key | Cannot prove possession of the bound cert |
| Token and public key/public cert | Has the opportunity | The public key **is not enough** to sign | The public cert **is not enough** for mTLS possession |
| Token and corresponding private key | Has the opportunity | Can create new proofs | Can authenticate TLS matching the binding |
| XSS compromises an origin with proof-signing access | Can steal or use the token | Can trigger request signing even if the key is non-extractable | Depends on client/certificate model |
| Backend is completely controlled | Can abuse credentials | Hard to prevent if the attacker can use the key/service | Hard to prevent if the attacker can use the cert/service |
| Wrong audience or revoked token | RS must reject | RS must reject | RS must reject |
| Authenticated client tries to modify unauthorized data | Needs ACL/BOLA | Still needs ACL/BOLA | Still needs ACL/BOLA |

**Sender-constraining is not new user authentication** and does not replace grant evaluation. It helps prove that **the request comes from a party holding the key/certificate bound to the token**, not that a real user is actively clicking a button and is free of malware.

### 6.2. Protection Layers Always Required

1. **TLS:** even DPoP/mTLS-bound tokens must still be transmitted over a secure channel to avoid leaking request metadata.
2. **Issuer/audience:** a Payments token must not be used at Orders and vice versa.
3. **Scope:** a token only permits the operations that were granted.
4. **Expiration:** do not accept a token after `exp`; for opaque tokens, AS/RS must have a clear lifetime contract.
5. **Revocation:** when a token or key/certificate is compromised, there must be a mechanism to invalidate it before expiry.
6. **ACL/tenant:** each request and object is authorized individually.
7. **Logging/privacy:** do not allow raw tokens, DPoP proofs, private keys, or certificate private material into logs.
8. **Idempotency:** a fresh DPoP proof does not prevent a POST from being intentionally re-sent and causing duplicate side effects.

## 7. Trade-offs Between Security and Client Complexity

### 7.1. Browser SPA

DPoP can be used in browsers supporting WebCrypto and related libraries/protocols. However:

- Keys must be generated/stored according to the origin's policy; page reloads, tab sync, and logout must be considered.
- A `non-extractable CryptoKey` reduces the ability to **export** the private key via JS APIs, **but does not** stop XSS from using that very key to sign requests within the compromised origin.
- Browsers can sleep or change local time; nonce/freshness/clock skew must be handled.
- A session-tied key can be lost when the browser clears storage; rules for requesting a new token are needed.
- Cross-origin APIs must have appropriate CORS for `Authorization`/`DPoP` headers, though CORS **does not** replace RS authentication.

If the threat model prioritizes keeping access tokens out of JavaScript, a **Backend For Frontend (BFF)** that holds tokens on the backend while the browser uses session cookies may be worth considering over making the SPA manage DPoP keys itself.

### 7.2. Mobile/Native App

DPoP can leverage the OS keystore/Secure Enclave/Android Keystore to keep private keys non-exportable; actual protection depends on the device, API/attestation, and threat model.

Operational questions:

- Is the key lost on uninstall, device change, or backup/restore?
- Do users switching devices need to request a new token?
- Does the HTTP library automatically sign proofs for redirects/retries on the right request?
- Are there legacy clients that do not support DPoP nonces or compatible proof signing?
- When a token still has time left before `exp` but the key is lost, does the client have a safe authorization/grant recovery flow?

**Do not use device ID, IMEI, or IP address as cryptographic proof in place of a private key.** Those identifiers can be spoofed or changed and carry privacy risks.

### 7.3. Confidential Backend/Service-to-Service

For organization-operated backends, mTLS can make sense if PKI/service mesh is already in place:

- Cert issuance/renewal is automated.
- Service identity is tied to the workload, not dependent on browser UX.
- HSM/KMS or secret volumes are controlled per environment.
- mTLS policies between client–gateway–RS are clear.

DPoP can also be used for services if JWT signing infrastructure is solid, but it requires operating a `jti` replay store and per-request proof signing. **Do not add DPoP just for the sake of having more layers if the risk is already addressed by certificate-bound tokens and trusted PKI.**

### 7.4. Organizations with Multiple SDKs and Partners

If partner clients exist:

- Some SDKs only support Bearer; forcing an immediate switch can break integrations.
- mTLS requires an external certificate issuance/rotation workflow outside the organization.
- DPoP requires documentation on proof format, URI canonicalization, nonce/retry, key rotation, and test vectors.
- A deprecation/versioning policy is needed, along with the ability to detect which clients **are actually using binding**, not just registered.

Consider segmenting clients by risk, capability tier, and upgrade roadmap, rather than enabling sender-constraining across all APIs in a single release.

## 8. Key Management, Certificates, and Token Lifecycle: The Biggest Hidden Cost

Sender-constraining is only meaningful when the **private key or certificate private key** is genuinely protected throughout the client lifecycle. If the key is always exported alongside the access token into a plaintext file, an attacker who steals that file can obtain **both the token and the ability to generate proofs**, eliminating most of the benefit of binding.

### 8.1. Generating and Storing DPoP Keys

Model:

~~~text
key_pair = generate_asymmetric_key_pair(approved_algorithm)
private_key = store_with_client_appropriate_protection()
public_jwk = export_public_key_only(key_pair)

as_token_request = create_signed_dpop_proof(private_key, token_endpoint)
response = AS.issue_bound_token(as_token_request)

persist_access_token_and_key_reference_under_same_security_context()
~~~

**Do not** send the private key in a DPoP proof. The proof JWT carries the public JWK per RFC 9449 and a signature from the private key. The public JWK is readable; it is not a secret.

Key storage options:

| Environment | Suitable Option to Evaluate | Trade-offs |
| --- | --- | --- |
| Browser | WebCrypto non-extractable CryptoKey, session strategy | Does not stop malicious JS from using the key when the origin is compromised; lifecycle across tabs/reloads |
| Android/iOS | OS keystore, hardware-backed key if available | Device fragmentation, backup/restore, key reset |
| Backend | KMS/HSM or RBAC-protected secret storage | Signing latency, cost, signer availability |
| Container/microservice | Workload identity + managed key store | Keys rotate with pods, signer permissions, and multi-region deployment |
| Third-party SDK | Documented signing library and secure storage | Hard to control partner environments, multiple client versions |

Key rotation must align with token binding. **You cannot simply replace the private key and continue using an old DPoP-bound token** if the token is still bound to the previous public key.

### 8.2. DPoP Key Rotation Strategy

Suppose access token `T1` is bound to `K1`.

~~~text
T1 -> cnf.jkt = thumbprint(K1)

Client đổi sang key pair K2.

Proof ký bằng K2 + T1:
    thumbprint(K2) != cnf.jkt(T1)
    => RS phải từ chối
~~~

The usual transition is to **request a new token bound to K2** through a grant/refresh/authorization flow permitted by the AS. Do not arbitrarily change binding metadata on the RS or trust a K2 proof just because the client claims a "new key".

When the refresh token is also sender-constrained, the binding policy of the refresh token and token endpoint must be followed. Do not assume a refresh token bound to K1 can always be used to issue a token bound to K2 simply because the client wants to rotate.

A rotation plan should answer:

1. When does the client create a new key (logout, periodically, leak detected, device changed)?
2. Are live tokens bound to the old key allowed to continue during an overlap window or must they be revoked?
3. Who is allowed to change the binding and what proof must be provided?
4. If a new token was issued but the client lost connectivity before saving the key/token, how does recovery work?
5. If a key is compromised, which access/refresh tokens must be revoked and how long does it take the RS cache to learn?

### 8.3. mTLS Certificate Lifecycle

With certificate-bound tokens, rotation is often more complex because PKI is involved:

- Certificates are issued and validated under CA/trust policy.
- There are `notBefore`/`notAfter` timestamps, chains, and PKI revocation policies.
- The RS/gateway must have an up-to-date truststore and verify client-auth.
- A token bound to cert C1's thumbprint **does not automatically match** cert C2 upon rotation.
- A workload may perform a rolling deployment with multiple pods using C1 and C2 concurrently.

~~~text
Certificate C1, private key K1
Access token T1 bound tới thumbprint(C1)

Cert rotate sang C2, K2
Access token T2 bound tới thumbprint(C2)

RS thấy:
  request T1 + cert C1 -> có thể hợp lệ trước khi C1/token hết hạn
  request T1 + cert C2 -> binding mismatch, từ chối
  request T2 + cert C2 -> có thể hợp lệ nếu policy khác đạt
~~~

If the organization wants zero downtime, **cert rollout, truststore, token issuance, and caching** must be coordinated. A controlled overlap period may exist, but **do not allow any cert** out of fear of disruption: token–cert pairs must still be checked accurately.

### 8.4. Certificate Expiration and Token Expiration Are Two Independent Lifetimes

An access token may not have reached `exp`, yet the client certificate has expired or been revoked under PKI policy. The RS must still reject the request if mTLS client authentication is no longer valid.

Conversely, a valid cert does not make a revoked access token active again. The system must check **both** lifecycles.

## 9. DPoP Replay Protection and Centralized State Trade-offs

A DPoP proof has a `jti` identifying the proof and an `iat` specifying when it was issued. The RS must verify **freshness and that the proof has not been replayed** within the accepted window. A DPoP-bound token can typically be used across multiple requests, but **each request attempt needs a suitable proof with a new `jti`**.

### 9.1. Why Per-Pod Local `jti` Storage Is Not Enough

~~~text
Request có proof P (jti=J1) đến RS-A.
RS-A cache-local: chưa thấy J1 -> chấp nhận.

Attacker phát lại proof P đến RS-B.
RS-B cache-local: chưa thấy J1 -> có thể chấp nhận lại.
~~~

If multiple instances share the same replay domain, a consistent uniqueness mechanism is needed across instances that could receive the same proof, such as a **shared replay store** with atomic insert, or a sharding/routing design providing equivalent guarantees.

### 9.2. Atomic Check-and-Insert

A logic pattern:

~~~text
validated_proof = verify_signature_binding_method_uri_ath_freshness_nonce()

replay_key = scoped_hash(
    issuer, verification_domain, bound_key_thumbprint, validated_proof.jti
)

accepted_first_time = replay_store.insert_if_absent_atomically(
    replay_key,
    expires_after = valid_replay_window
)

if not accepted_first_time:
    reject_proof_as_replay()
~~~

**This is pseudocode.** Do not perform `GET jti` followed by `SET jti` in two separate operations because of race conditions. Also, do not put raw tokens, private keys, or DPoP proofs into cache keys/metrics where they can easily leak.

### 9.3. `jti` Retention Window

The replay store must retain `jti` **long enough that an accepted proof cannot be replayed while it still satisfies the freshness/nonce policy**. If retention is shorter than the period during which the proof could still be accepted, an attacker can wait for the entry to expire and replay it.

However, storing `jti` forever causes:

- RAM/storage costs growing with request rate.
- Denial-of-service risk if an attacker sends many valid proofs or huge `jti` values.
- Difficulty reducing data retention/access exposure.

Therefore, the replay store TTL must be calculated from the **freshness window, clock skew, nonce semantics, and time controls**, with appropriate quotas/rate limits. Do not take a fixed TTL value from an example and apply it to every API.

### 9.4. Multi-Region and Consistency

If Requests A/B are routed to two regions:

~~~text
Region A replay store -> key J1 mới, accept.
Region B replay store -> chưa đồng bộ J1, cũng accept.
~~~

Options:

- Shared strongly-consistent store, trading off latency and cross-region dependency.
- Sticky routing per proof verification domain, which requires guarantees during failover.
- Regional anti-replay using nonces and per-region policies, though by default this does not prevent all cross-region replays.
- Restricting sensitive endpoints to a region with consistency guarantees or adding synchronous checks.

You cannot claim “DPoP prevents all replays” if in practice **two regions check `jti` independently without synchronization or binding conditions preventing cross-region reuse**.

### 9.5. What If the Replay Store Fails?

For endpoints requiring anti-replay, **do not skip the `jti` check when Redis/DB times out**. Return a verification-unavailable error (e.g., HTTP 503) or use a fallback **with equivalent guarantees**.

~~~text
try:
    require replay_store.atomic_insert_if_absent(jti)
catch StoreTimeout:
    accept_request_anyway()          # SAI nếu anti-replay là yêu cầu bảo mật
~~~

Monitor replay-store latency, unavailable rate, memory/cardinality, collision/false-positive safeguards, failover correctness, and post-restart recovery. A DPoP system needs not only a JWT signing library, but also **secure infrastructure for freshness/replay**.

## 10. HTTP Proxy, Gateway, and Service Mesh Trade-offs

### 10.1. DPoP and the Effective Request URI

A DPoP proof binds to the HTTP method and target URI via `htm`/`htu`. When the system runs behind a reverse proxy:

~~~text
Client gọi: https://api.example.com/orders/123
Gateway route: http://orders-service.internal/v2/orders/123
~~~

If the RS constructs `htu` from the internal URL, it may think the proof is invalid. Yet **you must not trust arbitrary `X-Forwarded-Host` or `X-Forwarded-Proto` headers from an Internet client** to fix it.

Design:

1. Determine the **external effective URI** from trusted routing; configure canonicalization per RFC 9449.
2. The gateway strips/overwrites client-supplied forwarded headers and passes metadata over a trusted channel.
3. The RS checks `htu` against the URI of the request that the proof must bind to; do not skip the check on mismatch.
4. Write tests for reverse proxy path rewrites, ports, schemes, encoding, and query semantics.
5. Do not forward a DPoP proof to another API; the proof is bound to the target request.

**RFC note:** DPoP `htu` does not include query and fragment components the way a raw full-URL comparison would; validators must follow RFC 9449 semantics. A gateway may need to pass the external URI under a secure contract so the RS can verify it properly.

### 10.2. mTLS and TLS Termination

If the TLS client cert is verified at the edge gateway:

~~~text
Client --mTLS + bound token--> Gateway
Gateway --trusted internal hop--> RS
~~~

The RS no longer directly sees the client's TLS certificate on the original connection. You must then choose:

- The gateway performs **the entire token binding validation**, then passes a protected internal assertion and the RS trusts the gateway by contract.
- The gateway passes **proof of the authenticated certificate identity** to the RS over an authenticated channel, and the RS verifies the binding per contract.
- End-to-end mTLS to the RS if topology permits.

**Wrong:** The RS trusts an `X-Client-Cert` header that any Internet client can set. The gateway must strip forged headers, authenticate upstream, and restrict downstream to accept verification results only from trusted sources.

### 10.3. A Service Mesh Does Not Automatically Replace Certificate-Bound Tokens

A service mesh may apply mTLS **between pods** to authenticate workloads. That is **different** from which certificate an access token is bound to and which client the AS issued it for.

If the external client uses cert C-user, while the mesh sidecar calls the RS with cert C-proxy, the RS needs a clear architecture to verify that the binding to C-user was checked by the gateway/sidecar. Do not compare the token thumbprint against cert C-proxy and infer C-user's authorization; and do not skip binding on mismatch.

### 10.4. Trade-offs in Verification Ownership

| Approach | Advantages | Risks That Must Be Locked Down |
| --- | --- | --- |
| Each RS verifies token + binding itself | Clear boundaries, defense in depth | Duplicated library/config, overhead |
| Gateway performs full verification | Centralized policy, reduces duplicate work | RS must prevent gateway bypass, header spoofing, route confusion |
| Sidecar/token validation service | Shared implementation | Service identity, HA, latency, trust assertion |
| Hybrid gateway + RS checking critical conditions | Flexible by endpoint risk | Policy drift between two layers, hard to debug |

**There must be no gap** where the gateway assumes the RS will check the binding while the RS assumes the gateway already did. Explicitly document the **final responsible party** for every condition: `active`, `aud`, `scope`, `cnf`, proof/mTLS, and ACL.

## 11. Performance and System Load Trade-offs

Moving from opaque Bearer to DPoP or mTLS changes more than just an HTTP header.

### 11.1. Costs on the Request Path

**Bearer + opaque introspection:**

~~~text
RS parse Authorization
  -> cache hit hoặc introspect AS
  -> kiểm tra iss/aud/scope/exp
  -> ACL
~~~

**DPoP + opaque introspection:**

~~~text
RS parse token và DPoP proof
  -> cache hit hoặc introspect AS lấy token state + key binding
  -> verify JWT proof signature, htm/htu/iat/ath/nonce
  -> atomic jti replay check
  -> iss/aud/scope/exp/ACL
~~~

**mTLS-bound + opaque introspection:**

~~~text
TLS client cert authentication (ở đúng trust boundary)
  -> nhận Bearer token
  -> cache hit hoặc introspect AS lấy cert binding
  -> đối chiếu cert thumbprint của kết nối đã xác thực
  -> iss/aud/scope/exp/ACL
~~~

**DPoP** adds CPU for signing proofs on the client and verifying signatures at the RS, plus memory/storage/IO for `jti`; **mTLS** adds TLS client auth and PKI overhead, especially with short-lived connections or frequent handshakes, though it can benefit from connection reuse. Both can still incur introspection latency if the access token is opaque.

### 11.2. Illustrative Latency Budget Example

Suppose the following were measured in a test environment:

| Component | Bearer | DPoP | mTLS-Bound |
| --- | ---: | ---: | ---: |
| Introspection cache hit + policy | 2 ms | 2 ms | 2 ms |
| Proof JWT verify + `jti` lookup | 0 ms | 4 ms | 0 ms |
| Per-request binding verification | 0 ms | 1 ms | 1 ms |
| Amortized average TLS handshake cost per request | 1 ms | 1 ms | 2 ms |
| **Estimated auth total** | **3 ms** | **8 ms** | **5 ms** |

**These numbers are purely hypothetical**, illustrating only the sum of components; they are not benchmarks of Spring Security, DPoP, mTLS, or Redis. Real numbers vary heavily with signing algorithms, HSM/KMS, connection pooling, topology, cache hit ratio, and network regions.

Metrics to measure:

- p50/p95/p99 **authentication latency** separated from business logic.
- **Introspection** rate and latency; cache hit/miss ratio.
- **DPoP signature verification** time, `jti` store lookup/insert, nonce challenge rate.
- **TLS handshake failures**, client-cert issuance/rotation, and connection reuse.
- CPU, memory/cardinality, and broker/Redis/PKI/service costs.
- Number of requests rejected due to **clock skew, URI mismatch, or certificate rollover**.

### 11.3. High QPS Can Turn the Replay Store into a Bottleneck

An API receiving 20,000 DPoP-protected requests/second can generate **20,000 replay insert operations/second** if each request carries a new proof. That number is an illustrative calculation, not a technological limit.

If the proof replay window is 120 seconds and every entry remains for the full window, the system may need to hold roughly:

\[
20{,}000\ \text{proof/s}\times120\ \text{s}=2{,}400{,}000\ \text{proof entries}
\]

This does not yet account for key overhead, metadata, replication, hashing, rate bursts, and multi-region setups. Capacity testing is required rather than sizing a small Redis instance solely by user count.

### 11.4. Introspection Cost Has Not Disappeared

Token binding does not make an opaque token self-verifiable for state. The RS still needs a way to check whether the token is `active`, along with scope, audience, lifetime, and revocation. If RFC 7662 introspection is called on every request, AS cost can exceed the replay store cost. If caching aggressively, ensure the **cache key includes issuer/RS/audience context and binding metadata**, and the TTL does not exceed `exp` or the revocation window.

**Caching token state must not replace the proof replay store:** a cached `active:true` does not tell you whether `jti` has already been used.

## 12. Availability Trade-offs: Adding Protection Layers Also Adds Failure Modes

| Failing Component | Bearer | DPoP-Bound | mTLS-Bound |
| --- | --- | --- | --- |
| AS introspection timeout, no valid cache | Fail closed | Fail closed | Fail closed |
| AS returns `active:false` | Reject | Reject | Reject |
| RS cache metadata missing required `cnf` | N/A for plain Bearer | **Must not** treat as Bearer | **Must not** drop cert binding |
| `jti` replay store disconnected | No `jti` layer | Fail closed when uniqueness is required | No `jti` by default |
| Client loses private key | Bearer can still use token | Cannot use old DPoP-bound token; needs recovery | Cannot use old cert/key-bound token |
| Expired certificate / wrong CA | Unrelated | Unrelated to DPoP key in the mTLS PKI sense | TLS client auth fails; must fix PKI |
| RS unaware of external URI after proxy rewrite | Does not affect DPoP | Possible `htu` mismatch | Does not apply `htu` |
| Client/RS clock skew | Affects exp/nbf/token refresh | Also affects proof `iat` and nonce | Affects cert validity and token time |
| User changes device / reinstalls | Token storage recovery | Key binding requires new key/token | Cert provisioning may need to be redone |

**Fail closed** means that if required proof is missing, the system **does not grant access**. However, errors should still be distinguished:

- **401** when credentials/token or DPoP proof fail authentication conditions.
- **403** when the token/subject is authenticated but lacks sufficient scope/endpoint permissions.
- **503 or appropriate service error** when the verification system is unavailable (AS, replay store, PKI backend, or verification service), avoiding turning an outage into a false `invalid_token`.

Under no circumstances write logic like “if DPoP/replay store fails, temporarily accept Bearer” when the endpoint is configured to require a sender constraint.

### 12.1. Circuit Breakers Must Protect the System, Not Turn Off Authentication

An RS can use a timeout/circuit breaker:

~~~text
introspection_deadline = monotonic_now() + bounded_timeout

if active_cache_entry_valid_for_this_context:
    trusted_token_metadata = cache_entry
else:
    trusted_token_metadata = introspect_or_fail_closed()

require sender_constraint_validation_with_required_dependencies()
require scope_audience_and_acl()
~~~

When introspection/cache is valid but the **replay store** fails, a DPoP RS still lacks proof that the proof has not been reused, so it must follow a **fail-closed policy** for replay. Do not mix the two caches or “use `active:true` in place of `jti`”.

### 12.2. Fallbacks and Degraded Modes Must Be Designed Upfront

A product may separate:

- **Low-sensitivity public read endpoints:** accept Bearer under a dedicated policy and appropriate TTL.
- **Financial transactions or permission changes:** strictly require sender constraints and idempotency/revalidation.
- **Administrative features:** require proof, recent authentication, or step-up depending on the threat model.

However, you must not downgrade **the same endpoint** from DPoP/mTLS to Bearer just because proof infrastructure temporarily fails. If an endpoint allows both Bearer and DPoP during migration, the decision must rely on **protected client policy/registration**, not on a request where the attacker chooses the scheme to evade proof.

## 13. Revocation and Caching: Binding Does Not Replace State

Even when a token is bound to a key/certificate, upon detecting a compromised key, the AS must be able to **revoke the token/grant** and the RS must see that state within the SLO.

### 13.1. Independent Lifecycles

~~~text
Access token:        issued -> active -> expired/revoked
DPoP key:            generated -> used -> rotated/compromised/destroyed
mTLS certificate:    issued -> valid -> expired/revoked/replaced
AS client/grant:     authorized -> disabled/revoked
RS positive cache:   filled -> expired/invalidated
Replay jti entry:    inserted -> expires after freshness window
~~~

A still-valid cert does not make a revoked token active again. A still-valid token whose private key is lost likewise does not allow a legitimate client to reuse it under the binding.

### 13.2. Positive Introspection Cache Has a Revocation Lag Window

Suppose:

~~~text
10:00:00  RS cache token T1 là active=true, TTL 20 giây.
10:00:05  AS revoke T1.
10:00:06  AS introspection mới trả active=false.
10:00:20  RS cache hết TTL, introspect lại -> active=false.
~~~

**The token may still be accepted during a cache window of up to roughly 15 seconds after revocation**, even when the binding proof/cert is valid. Sender-constraining reduces the risk of an attacker reusing only the token, **not the need for revocation if the key/cert itself is compromised**.

### 13.3. Respecting Expiration in Cache TTL

~~~text
max_positive_ttl = 15 seconds
clock_safety_margin = 2 seconds

ttl = max(0, min(
    max_positive_ttl,
    exp - synchronized_now_utc_seconds - clock_safety_margin
))
~~~

If `exp` is not returned via introspection, the RS needs an AS–RS contract on maximum TTL or should not cache. **Do not assign an infinite lifetime** and do not cache past `exp` to survive an outage.

The cache key should include issuer, resource audience, caller identity, and a safe token fingerprint; **binding metadata** must be tied to the right cache entry, never reusing another token's `cnf`. Avoid raw access tokens in logs/cache telemetry.

### 13.4. When a Key Is Compromised

If a DPoP or mTLS private key is compromised, rotating the key alone **is not enough** if old tokens bound to the compromised key remain active. The response should include:

1. Identify access/refresh tokens bound to the key/cert.
2. Revoke tokens/grants per AS policy and handle token families where appropriate.
3. Invalidate the compromised certificate/private key in PKI if applicable.
4. Issue a new key/cert and then issue new tokens with the corresponding binding via an authenticated flow.
5. Measure propagation lag to all RSs/caches, and audit requests that occurred during the exposure window.

**Do not promise “once rotation finishes, old tokens stop working”** if the AS still considers the token active and the RS has not checked or its revocation cache has not expired.

## 14. Key Security, Privacy, and Client Recovery

### 14.1. Key Isolation and Least Privilege

The goal is not only to generate an asymmetric key, but also to restrict **who is permitted to use the key**:

- The DPoP private key must not be sent to the AS/RS; the client signs proofs where the private key resides.
- Avoid reusing the same signing key for unrelated purposes.
- Backend signers should restrict permissions: which client, which endpoint, and which workload identity may request signing.
- Hardware-backed keys can reduce key export but do not prevent an attacker controlling the application from calling the signing API.
- Do not put private keys, tokens, or raw proof JWTs into APM/traces/debug logs.

### 14.2. Key Binding and User Identity

A key may represent an app instance or a device, **not by default proof of user identity**. The AS must still check grant/user authentication/client eligibility. Do not build unnecessary device tracking simply because a JWK thumbprint is available.

If storing public-key thumbprints, certificate identities, and device IDs, define:

- Data processing purpose and retention.
- Who has permission to view fingerprint/cert metadata.
- Whether revocation by **key family** is needed when a key is compromised.
- How to delete data after the token lifecycle ends while preserving necessary audit records.

### 14.3. Recovery When Token/Key Go Out of Sync

Several scenarios:

| Scenario | Risk | Handling Approach |
| --- | --- | --- |
| Client has token T1 but lost private key K1 | Cannot create a valid proof | Request a new token via an allowed flow with a new key |
| Client has key K1 but lost the access token | No credential to call RS | Request a token via valid grant/refresh, do not fabricate a token |
| AS has refresh token bound to K1 but client rotated to K2 | Refresh binding mismatch | Recovery/reauthorization per contract, do not drop binding |
| Cert C1 was replaced by C2 while old token is bound to C1 | Requests rejected even though token has not reached `exp` | Issue a new token bound to C2 or maintain bounded overlap with valid cert C1 |
| Mobile restore from backup without hardware key | Token remaining in backup is unusable | Clear old token, perform authorization/recovery |
| Gateway changes TLS topology | RS sees a different identity | Test trust assertion/mTLS binding end-to-end before rollout |

Good recovery must be **easy to operate for legitimate clients** while **not creating a shortcut for attackers** by allowing “rebinding an old token” via an unauthenticated header.

## 15. Bringing Token Binding into a Resource Server with Spring Security

In Spring Security, an RS receiving an **opaque Bearer token** can typically use `OpaqueTokenIntrospector` to verify the token via the AS:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_CLIENT_SECRET}
~~~

This credential belongs to the **RS backend when calling the AS**, not the client's access token. It must be protected with a secret manager, not committed to a repository or browser. The example assumes the AS supports Basic client authentication; if the AS requires mTLS/private-key JWT, the introspection client configuration must match.

### 15.1. Basic Scope Configuration

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));

    return http.build();
}
~~~

This snippet illustrates a **Bearer opaque token** pipeline and scope checks. Correct imports/dependencies for the Spring Security version are required.

**Important:** merely calling `opaqueToken(Customizer.withDefaults())` **does not automatically implement DPoP proof validation, DPoP token type, `jti` replay storage, or mTLS certificate binding**. Scope alone is not enough; check `iss`/`aud`, `exp`, `cnf`, method/URI, client cert, and ACL per contract.

### 15.2. Validation Path with an Opaque DPoP Token

Design pseudocode:

~~~text
function authenticate_dpop_request(request):
    access_token = extract_single_dpop_authorization_credential(request)
    proof = extract_single_dpop_proof(request)

    token_info = trusted_as_introspect(access_token)
    require token_info.active is Boolean true
    require expected_issuer_and_audience_policy(token_info)
    require token_info.expiry_and_scope_metadata_valid()
    require token_info.has_dpop_public_key_binding()

    proof_info = parse_dpop_proof_without_trusting_claims(proof)
    require allowed_alg_typ_and_valid_signature(proof_info)
    require public_key_thumbprint(proof_info) == token_info.cnf_jkt
    require correct_htm_and_htu_for_effective_request(proof_info, request)
    require correct_access_token_hash_ath(proof_info, access_token)
    require proof_iat_and_nonce_policy_pass(proof_info)
    require shared_replay_store.atomic_insert_if_absent(
        issuer, token_info.cnf_jkt, proof_info.jti, ttl=valid_replay_window
    )

    require token_info.granted_scopes_satisfy_route_policy()
    require caller_has_business_acl_for_requested_resource()
    return verified_principal(token_info)
~~~

This is **pseudocode**, not a complete Spring Security API or RFC 9449 implementation. **A proof must not be accepted solely on its own signature**: the public key signing the proof must match the binding from the AS. `ath` must be computed per RFC 9449 from the exact access token, not by hashing the raw HTTP header with the `DPoP` prefix.

The extent to which a library/framework supports DPoP must be verified for the specific version in use. If no trusted DPoP module is available yet, a dedicated, thoroughly tested verification component is required; do not add a filter that merely reads the `DPoP` header and treats the token as sender-constrained.

### 15.3. Validation Path with an Opaque mTLS-Bound Token

Pseudocode:

~~~text
function authenticate_mtls_bound_request(request):
    peer_certificate = trusted_tls_layer.authenticated_client_certificate()
    require peer_certificate exists and passes client_cert_policy

    token = extract_bearer_token(request)
    token_info = trusted_as_introspect(token)
    require token_info.active is Boolean true
    require expected_issuer_audience_scope_and_time(token_info)
    require token_info.has_certificate_thumbprint_binding()
    require sha256_thumbprint(peer_certificate) == token_info.cnf_x5t_s256

    require business_acl_for_resource()
    return verified_principal(token_info)
~~~

The RS must know which certificate was **authenticated by the TLS layer**. If the connection passes through a gateway, an **internal assertion with integrity and an authenticated source** is required; do not trust an `X-Client-Cert` set by an Internet caller.

### 15.4. Do Not Downgrade Due to Missing Metadata

This is a dangerous bug:

~~~text
if token_info.cnf missing:
    fallback_to_plain_bearer(token)   # SAI với endpoint bắt buộc binding
~~~

If endpoint/client policy requires a sender-constrained token and the AS does not return the appropriate metadata, you must **reject or report a configuration/integration error**. Do not accept the token just because `active:true` or because the framework constructs an authentication from scopes by default.

### 15.5. Unit Tests and Integration Tests for the Validator

`Clock` can be injected to test DPoP `iat`:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class ProofTimePolicy {
    private final Clock clock;
    private final Duration maxPast;
    private final Duration maxFuture;

    public ProofTimePolicy(
            Clock clock, Duration maxPast, Duration maxFuture) {
        this.clock = clock;
        this.maxPast = maxPast;
        this.maxFuture = maxFuture;
    }

    public boolean permits(long iatEpochSeconds) {
        Instant now = clock.instant();
        Instant iat = Instant.ofEpochSecond(iatEpochSeconds);
        return !iat.isBefore(now.minus(maxPast))
            && !iat.isAfter(now.plus(maxFuture));
    }
}
~~~

This is **only** the time-check portion of a DPoP validator; it does not check the proof JWT signature, key binding, `ath`, `htm`, `htu`, nonce, or `jti`. The values `maxPast/maxFuture` are determined by system policy, not defaults forced on every product.

## 16. Architecture Evaluation Framework by Risk and Cost

An engineering team should evaluate along the **specific token usage path**, not just by technology names.

### 16.1. Decision Questions

1. **Where could an attacker obtain the token?** Browser JS, mobile app, logs, internal services, CI secrets, proxies, or network?
2. **If a token is leaked, what is the maximum damage?** Reading public data only, reading PII, transferring funds, changing permissions, deleting data?
3. **Can clients reliably manage private keys/certs?** Do they have HSM/KMS/PKI, hardware keystores, or browser crypto?
4. **How many gateways/regions are on the network path?** Who knows the effective URI? Who sees the mTLS peer certificate?
5. **Do both the AS and RS support binding metadata?** `cnf.jkt`, `cnf.x5t#S256`, token type, nonce?
6. **What are the QPS and SLA?** Latency for signing/proof verification, replay store, TLS handshake, introspection?
7. **How quickly can revocation be deployed and measured?** Bound tokens still need revocation when a key is compromised.
8. **How many legacy clients exist in migration?** Can enforcement follow registration/client policy without downgrade?
9. **Who owns library updates, certificate/key rotation, and incident response?**

### 16.2. Illustrative Selection Matrix

| Context | Option Worth Considering | Why | Conditions |
| --- | --- | --- | --- |
| Internal read-only API, low-sensitivity data | Opaque Bearer + short TTL | Low cost, easy compatibility | AS–RS check scope/audience, no token logging, full ACL |
| Payments API from browser SPA | BFF holding token, or DPoP if model requires | Reduces token theft exposure / limits replay | BFF CSRF protection, or full DPoP key/proof/replay |
| Native mobile app accessing sensitive data | DPoP with OS key protection | Avoids mTLS-style client certificate distribution | Secure key lifecycle, nonce/clock/recovery |
| Service-to-service with existing PKI | mTLS certificate-bound token | Leverages service identity/CA | RS checks cert binding, TLS topology, cert rotation |
| Third-party integrations with many legacy SDKs | Migrate by client risk tier | Avoids breaking integrations all at once | Client registration policy, rollout/deprecation, no downgrade |
| Admin API modifying permissions | Sender-constrained + step-up/ACL if needed | High impact if token is leaked | Outage controls / strict validation |
| Public data, no caller identity needed | Do not use OAuth without reason | Avoids unnecessary complexity | Protect rate/abuse via other requirements |

**This is an illustrative analysis, not the “best choice” for every organization.** If an attacker completely controls the browser origin or backend signer, sender-constraining may not deliver the same benefit as when an attacker only steals token text.

### 16.3. Discussion Scoring Model

A team can score 1–5 per criterion:

| Criterion | Example Weight | Preference Direction |
| --- | ---: | --- |
| Reduction in abuse of token-only theft | 35% | Higher score is better |
| Fit with client/SDK/infrastructure | 20% | Higher score is easier to roll out |
| Availability and recovery operations | 15% | Fewer new single points of failure |
| Latency/QPS/cost | 15% | Cost-to-protection ratio |
| Key/cert/replay operational burden | 15% | Easier to monitor, rotate, and debug |

The weights above **are only an example for architecture workshops**. Without real benchmarks/threat model data, a scoring table does not prove which solution is safer.

## 17. Migration Roadmap from Bearer to Sender-Constrained

A reliable migration must **not resurrect proof-less credentials** once an endpoint is protected.

### Phase 1 — Inventory and Scoping

- List AS, RS, gateways, SDKs, browser/mobile/backend clients, grants, and audiences **within managed scope**.
- Identify token types currently issued by the AS and `Authorization` rules in use.
- Measure baseline: token leak incidents, expiry/revocation lag, AS introspection latency, client mix, QPS.
- Threat-model endpoints; group APIs by risk instead of migrating all at once.

### Phase 2 — Add Capabilities at AS/RS Without Broad Enforcement Yet

- AS supports issuing **bound** tokens and introspection metadata per contract.
- RS has a tested DPoP verifier or certificate-binding validator.
- Set up an HA replay store if DPoP requires it, aligning on the `jti` verification domain.
- Prepare key/cert rotation and recovery.
- Emit telemetry **without leaking tokens/proofs** to compare error rates.

During trial deployment, if a request carries a DPoP-bound token without a proof, **that token must be rejected immediately**; never “temporarily accept a bound token as Bearer” just because it is a rollout phase.

### Phase 3 — Canary with Identified Clients/Endpoints

Select a group of fully capable clients, issue bound tokens, and enforce at the RS:

~~~text
Client registration:
  client-A: requires_dpop=true
  client-B: requires_mtls_bound_token=true
  legacy-C: allowed_bearer=true  # chỉ ở endpoint/risk tier được phê duyệt

Resource Server:
  require token type/binding consistent with trusted client policy
  verify sender proof for all bound tokens
  deny downgrade based on caller-controlled headers
~~~

This is an illustrative schema, **not standard OAuth metadata names**. Policy flags must be stored in **trusted configuration** and checked against verified token metadata, not trusting JSON sent by the client on each request.

### Phase 4 — Enforce by Risk Policy

- Enable mandatory DPoP/mTLS on protected endpoints or by trusted client registration.
- Set deprecation deadlines for legacy clients; do not leave fallback policies open indefinitely.
- Use tokens issued for the **right audience**; downstream calls may require token exchange or a new client-credentials token.
- Test the case where an attacker sends `Authorization: Bearer` instead of DPoP to evade proof checks.
- Keep error classification clear to avoid causing a client refresh storm.

### Phase 5 — Operations and Removing Legacy Branches

- Test key/cert rotation, multi-region replay uniqueness, and backup restore.
- Measure crashes/timeouts, nonce challenges, `htu` mismatches, and cert renewal failures.
- Narrow/remove Bearer paths once clients have migrated and been verified.
- Create runbooks for key compromise or corrupted binding metadata.

### 17.1. Safe Rollback Rules

If a DPoP verifier release has a bug, rolling back code must **not default an endpoint back to accepting unbound Bearer tokens**. You can:

1. Switch routes requiring binding to deny/retry later.
2. Roll back to a previously tested verifier.
3. Temporarily restrict sensitive features; do not drop sender verification.
4. Fix the issue in key/nonce/URI mapping and redeploy with a canary.

Rollback means rolling back **operational functionality**, not rolling back **committed security guarantees**.

## 18. Threat Model for a Two-API and One-Gateway System

Suppose an organization has:

- **Authorization Server:** `https://auth.example.com`, issuing opaque access tokens.
- **Orders API:** audience `https://api.example.com/orders`, scope `orders.read`/`orders.write`.
- **Payments API:** audience `https://api.example.com/payments`, scope `payments.charge`.
- **shop-web:** browser client using Authorization Code + PKCE.
- **billing-worker:** backend confidential client with a CA and automated certificate issuance.
- **Gateway:** edge TLS termination, routing to internal RSs.

### 18.1. Case A — Read-Only Orders Using Bearer

The browser client is issued an opaque Bearer token by the AS for `orders.read`. The Orders RS introspects, checks audience/scope/expiry/ACL, limits token lifetime, and does not log `Authorization`.

**Trade-off:** simple and browser-compatible, but if the token is leaked via XSS/logs, an attacker can try using it within its lifetime. Consider BFF or DPoP when Orders data becomes more sensitive or the threat model shows token theft is feasible.

### 18.2. Case B — Payments Requiring DPoP for a Public Client

The AS issues an opaque DPoP token `T-pay` bound to key `K-shop`; the browser sends a fresh proof for every request to Payments. The RS verifies `cnf.jkt` from introspection, the proof key, `ath`, `htm`, `htu`, `iat`, `jti`, and nonce if required.

**Benefit:** an attacker who only obtains the token from logs cannot sign a proof with K-shop.

**Trade-off:** the browser needs a key lifecycle, Payments needs a shared replay store, the gateway must supply the correct external URI, and latency and failure modes increase. **Idempotency for transactions remains mandatory.**

### 18.3. Case C — billing-worker Using mTLS-Bound Tokens

Billing worker runs in a backend with PKI/secret management and is issued an opaque token for Payments by the AS, bound to cert C-billing. The worker opens mTLS when calling the gateway; the gateway verifies the cert and ensures the RS has trusted information to check the binding.

**Benefit:** leverages PKI and avoids a DPoP proof store when mTLS is the right fit.

**Trade-off:** cert rotation, CA truststore, TLS termination, and token issuance must stay synchronized; tokens bound to an old cert can stop working when the service rotates certs.

### 18.4. Case D — Gateway Accidentally Drops Binding

A gateway release forwards the Bearer access token but strips the DPoP header and supplies no verification result. The RS still checks `active:true` and `orders.write` but **does not check `cnf.jkt`**.

This is a **downgrade vulnerability**: the system has bound tokens on paper, yet runtime does not enforce proofs. Integration tests over the **actual production path** are required, not just standalone unit tests of the DPoP validator.

### 18.5. Case E — Cross-Audience API Call

The Orders API needs to call Payments. It must not forward the Orders token as-is to Payments simply because the token has a valid DPoP/cert binding. Payments must verify that the token **is intended for Payments**; Orders can use client credentials or token exchange per AS policy (RFC 8693).

**Token binding does not replace audience restriction.** A valid proof paired with a wrong-audience token is still rejected.

### 18.6. Case F — Replay Store Disconnects

The Payments RS receives an active DPoP token and a proof with a valid signature, but cannot write `jti` to the replay store. Because the endpoint is configured to require anti-replay, the RS **fails closed**, e.g., HTTP 503; it does not accept the proof solely because the signature is valid.

The operations team reviews replay store HA, bounded timeouts, alerts, and transaction retry/idempotency. Do not replace the request with Bearer to work around an outage.

### 18.7. Case G — Certificate Rotates While Token Is Still Valid

Billing worker switches from C1 to C2. The old token T1 is bound to C1, so requests with T1+C2 are rejected. The worker must obtain a new token T2 bound to C2 via a valid flow. If the system uses rolling deployments, it must manage C1/C2 overlap, token issuance, and revocation after the old cert is decommissioned.

### 18.8. Case H — DPoP Key Is Compromised

An attacker obtains both `T-pay` and private key `K-shop`. DPoP can no longer stop the attacker from creating new proofs with that key. The AS must revoke the corresponding token/grant, the client generates a new key and requests a new bound token; the RS measures the time until `active:false` is observed per the revocation SLO.

**Case study conclusion:** the appropriate binding mechanism is chosen based on the **likelihood of key theft**, the **client model**, and **actual verification infrastructure**, not by slogans claiming DPoP or mTLS is always better.

## 19. Token Binding Implementation Trade-offs Test Matrix

A good test suite must traverse **client → gateway/proxy → RS → AS** like the production flow. Unit tests checking only JWT signatures or thumbprints are not enough.

| Test | Scenario | Expected Result |
| --- | --- | --- |
| Valid Bearer on Bearer-allowed endpoint | Active token, correct scope/audience | RS accepts and checks ACL |
| Bearer on DPoP-required endpoint | Only `Authorization: Bearer` | Reject, no downgrade |
| Bearer on mTLS-bound-required endpoint | No authenticated cert | Reject |
| Opaque token missing binding metadata | Endpoint requires DPoP/mTLS | Reject or report integration error per policy |
| DPoP token type wrong scheme | DPoP token sent as Bearer | Reject |
| Missing DPoP proof | Has `Authorization: DPoP` without proof | Reject |
| Invalid DPoP JWT signature | Proof payload modified | Reject |
| Disallowed DPoP `typ`/`alg` | Proof does not follow RFC 9449 | Reject |
| DPoP proof key binding mismatch | Token bound to K1, proof signed by K2 | Reject |
| Incorrect DPoP `ath` | Proof for token A presented with token B | Reject |
| Incorrect DPoP `htm` | GET proof used for POST | Reject |
| Incorrect DPoP `htu` | Proof for another API | Reject |
| DPoP proof `iat` too old | Outside freshness window | Reject |
| DPoP proof `iat` far in future | Clock/time anomaly | Reject per policy |
| Missing DPoP `nonce` when required | AS/RS challenged with nonce | Reject/challenge per RFC |
| DPoP proof same `jti` used twice | Replay within freshness window | Subsequent attempt rejected |
| Concurrent DPoP `jti` on two pods | Multi-instance race | Atomic uniqueness prevents two acceptances |
| Repeated DPoP `jti` across two regions | Cross-region replay | Meets published replay-domain policy |
| DPoP replay store timeout | Cannot guarantee uniqueness | Fail closed when proof replay check is required |
| New DPoP proof on retry | Same token, new `jti` | May pass auth; idempotency handles business duplicate |
| mTLS token + matching cert | `x5t#S256` matches verified TLS cert | Proceed to check scope/ACL |
| mTLS token + different cert | Thumbprint mismatch | Reject |
| Expired cert | Token valid, cert invalid | Reject |
| Rotated cert with old token bound to old cert | T1+C2 | Reject; requires new token or contractual overlap |
| Forged certificate header | Client sends `X-Client-Cert` | RS does not trust unauthenticated header |
| Mesh cert differs from external client cert | Gateway terminates mTLS | Binding checked at designed trust boundary |
| Opaque token `active:false` | Introspection HTTP 200 + false | Reject |
| Introspection `active` wrong type | `"active":"true"` | Do not coerce to Boolean |
| Valid binding but wrong audience | Orders token calls Payments | Reject |
| Valid binding but missing scope | GET/POST requires different scope | HTTP 403 |
| Valid binding, wrong ACL | Caller lacks permission on order | Reject business authorization |
| Expired token | `now>=exp` | Reject regardless of proof/cert |
| Revoked token | AS returns inactive | Reject |
| Positive cache TTL expired | AS outage | Do not extend cache |
| Cache from different issuer | Different tenant/AS | Do not reuse result |
| Cache of token with different binding | Cached `cnf` of T1 applied to T2 | Do not reuse or accept |
| DPoP header stripped by gateway | RS receives no proof | Reject, do not grant access |
| External URI through proxy rewrite | Proof `htu` matches public URI | Validator does not mistake it for internal URI |
| Client-forged forwarded header | Arbitrary `X-Forwarded-Host` | Do not use untrusted data as verified URI |
| Client switches DPoP key mid-session | T1 bound to K1, proof K2 | Reject; follow recovery flow |
| Client loses key | Token still stored, cannot sign | Do not rebind token using untrusted input |
| Browser XSS calls signing API | Non-extractable key | Test confirms key cannot be exported, threat remains |
| AS timeout with no cache | Unverified opaque token | Fail closed, possibly 503 |
| Delayed revocation event | Cache still active | Must not exceed committed SLO |
| Retried POST with same idempotency key | New DPoP proof, old payload | Does not create duplicate side effects |
| Canary migration config | DPoP-required client uses Bearer | Do not downgrade via caller-chosen header |
| Verifier rollback | Older build or feature cut | Do not reopen Bearer path for binding-required APIs |
| System logs proof/token | HTTP, APM, gateway | Credentials and private keys do not appear |

### 19.1. Three Easily Overlooked Negative Tests

**Test 1 — Both token and proof are “valid” individually, but not bound together:**

~~~text
AS introspection T1: active=true, cnf.jkt=K1
DPoP proof P1: ký hợp lệ bằng K2, jti duy nhất, htu/htm đúng

K2 != K1 -> REJECT
~~~

**Test 2 — mTLS-bound token where proxy trusts an unauthenticated header:**

~~~text
Internet client gửi X-Client-Cert: <cert C1>
Gateway không hề thực hiện mTLS client authentication
RS nhìn header C1 và token bound C1

=> PHẢI REJECT, vì header không chứng minh TLS possession.
~~~

**Test 3 — Migration allowing scheme self-selection:**

~~~text
Endpoint Payments yêu cầu DPoP.
Attacker có token bị lộ, gửi Authorization: Bearer T1 thay vì DPoP.
Gateway thấy scheme Bearer và gọi pipeline Bearer cũ.

=> PHẢI REJECT: policy bắt buộc sender-constraining không đổi theo scheme.
~~~

## 20. Observability, SLOs, and Total Cost of Ownership

A token binding design can be cryptographically sound yet **hard to operate**. Therefore, both security risks and legitimate-client error rates must be tracked.

### 20.1. Metrics to Track

| Metric | Meaning |
| --- | --- |
| `bound_token_issuance_rate` | Share of access tokens issued by AS with actual binding |
| `sender_constraint_validation_failures` | Count of key/cert/proof binding failures at RS, by reason |
| `dpop_proof_replay_detected` | Count of proofs with duplicate `jti` within replay window |
| `dpop_nonce_challenge_rate` | Reflects client nonce/clock/migration support |
| `dpop_signature_verify_latency_ms` | CPU/latency for cryptographic verification |
| `replay_store_error_rate` | Rate of inability to guarantee `jti` uniqueness |
| `mtls_client_cert_failure_rate` | PKI/CA/cert expiry/binding mismatch failures |
| `token_introspection_p95_ms` | AS cost on the opaque token verification path |
| `token_positive_cache_hit_ratio` | Cache effectiveness and revocation trade-off |
| `revocation_state_visibility_lag_ms` | Time until RS observes revoked token |
| `auth_availability_slo` | Auth path availability, including AS/replay store/PKI |
| `client_migration_coverage` | Share of clients/traffic enforcing token binding |

These are **suggested metric names**, not RFC standards. Do not use raw access tokens, proofs, `jti`, emails, or private keys as metric labels. Both high cardinality and credential leakage create risks.

### 20.2. Illustrative SLOs

A payments API might set internal engineering targets:

~~~text
P99 token-and-proof authentication latency: < 30 ms
Revocation visible to all RS for new requests: < 10 seconds
DPoP replay-store availability: 99.99% monthly
Client certificate rotation-related outage: zero planned downtime
Binding enforcement: 100% protected payment requests
~~~

**These are example SLOs for discussion**, not actual commitments, benchmarks, or standard requirements. Measure with instrumentation and canary tests; feasibility depends on region topology, AS/PKI, QPS, and level of investment.

### 20.3. Total Cost of Ownership (TCO)

Cost categories:

1. **Development:** SDK signing, AS integration, RS validator, gateway configs, migration.
2. **Infrastructure:** shared replay store, KMS/HSM, certificate management, AS introspection capacity, metrics.
3. **Operations:** alerting, key/cert rotation, failed nonce/replay incident diagnosis, multi-region DR.
4. **Client support:** troubleshooting mobile keystores, browser clocks, partner SDKs, and cert deployment.
5. **Security assurance:** cryptographic review, pen tests, negative integration/chaos tests, audits.
6. **Availability loss:** false rejections or new outages due to replay store/PKI dependencies.

An approach that is **theoretically strong yet lacks a team operating keys/certs/replay stores** can create greater risk than a simpler, tightly managed, least-privilege Bearer approach. Invest proportionally when choosing a stronger mechanism.

## 21. Pre-Production Checklist for Token Binding

### 21.1. Policy and AS–RS Contract

1. **Threat model:** Is token theft clearly defined by client type, API sensitivity, and attacker capabilities?
2. **Token type:** Is it known which tokens use Bearer, DPoP, or certificate-bound policies rather than guessing from the opaque string?
3. **AS issuance:** Does the AS bind tokens accurately to the client key/certificate at issuance?
4. **RFC 7662:** Does the AS return `cnf.jkt` or `cnf.x5t#S256` when required by contract, and does the RS avoid assuming optional fields are always present?
5. **Introspection security:** Does the RS authenticate to the AS over TLS, and does the AS authorize callers and scope metadata?
6. **No downgrade:** When binding is required, are tokens missing proof/`cnf` rejected rather than accepted as plain Bearer?
7. **Issuer/audience:** Does the RS still check issuer, audience, expiry, scope, and ACL independently of binding?

### 21.2. Client Keys, Certificates, and API Gateway

8. **Private key:** Are keys generated/stored appropriately for the environment, without leaking into unprotected logs/backups?
9. **DPoP proof:** Does the RS check `typ`/signature/alg/`htm`/`htu`/`ath`/`iat`/nonce/`jti`?
10. **DPoP key binding:** Does the proof thumbprint match the trusted binding from the AS?
11. **Replay uniqueness:** Is the shared replay store atomic across all instances/regions within the replay domain?
12. **Replay store failure:** Does the system fail closed when proof uniqueness is mandatory?
13. **mTLS binding:** Does the RS check the thumbprint from the **authenticated TLS peer certificate**, not from forged headers?
14. **Gateway:** Are bypasses, spoofed forwarded headers, and route/URI confusion prevented?
15. **Service mesh:** Are mesh workload certs distinguished from the cert bound to the original client's access token?
16. **Key/cert rotation:** Are there runbooks/controlled overlaps and ways to issue new binding-compatible tokens?
17. **Recovery:** On key loss, device change, or partner cert rotation, is there no unauthenticated token-rebinding path?

### 21.3. Availability, Rollout, and Operations

18. **Latency:** Have proof verification, replay store, mTLS handshake, introspection, and real p95/p99 been benchmarked?
19. **Capacity:** Can replay `jti` storage, cache, AS, and PKI handle expected load plus bursts/failover?
20. **Clock:** Are AS/RS/client/PKI clocks managed; are freshness windows/nonce policies bounded?
21. **Revocation:** On token/key compromise, are tokens/grants revoked and is propagation lag measured to all RSs/caches?
22. **Cache:** Does the positive introspection cache hard TTL not exceed `exp`, and is it partitioned by issuer/audience/RS?
23. **Fail closed:** When AS/replay store/binding metadata fails, is authentication never downgraded?
24. **Business authorization:** Are ACL/tenant checks enforced at the service layer with idempotency for side effects?
25. **Migration:** Are there canaries, SDK guidance, client eligibility policies, and deadlines for legacy Bearer?
26. **Rollback:** Is there a rollback path that does not reopen sensitive APIs to unbound credentials?
27. **Observability:** Are metrics/logs free of raw tokens/proofs/keys, with clear failure reasons for diagnosis?
28. **Tests:** Are there negative tests through a real gateway for proof mismatch, cert spoofing, cross-audience, and multi-region races?
29. **DR:** Have replay state restore, AS failover, PKI rollover, and revocation consistency been tested?
30. **Ownership:** Are clear owners assigned for standard/library updates, certificates, key incidents, and operational SOPs?

## 22. Conclusion: Choose a Binding Mechanism Based on Real Bottlenecks

**Token binding implementation trade-offs** balance **reducing the risk of stolen-token reuse** against **the cost of proving the sender truly holds the key/certificate bound to the token**.

- **Bearer opaque tokens** offer easy compatibility, but whoever holds the token string can try presenting it. Short TTLs, minimal scope/audience, HTTPS, introspection, and revocation mitigate risk rather than providing proof-of-possession.
- **DPoP-bound opaque tokens** defend against attackers holding only token text using request-bound JWT proofs, but require managing private keys, `cnf.jkt`, `ath`, `htm`/`htu`, `iat`/nonce/`jti`, replay stores, and multi-instance operations.
- **mTLS certificate-bound opaque tokens** leverage PKI/service identity and can fit backends well, but require cert lifecycles, TLS topology, gateway trust boundaries, and checking `cnf.x5t#S256` against the exact authenticated certificate.

**No binding solves every OAuth problem.** The RS must still verify active token status via trusted introspection, issuer/audience/scope/expiry, revocation and cache controls, ACL/tenant rules, and fail-closed policies. A legitimate client can still intentionally repeat write operations; **business idempotency** is a separate defense layer. If an attacker can control both the client and the private key, the benefit of sender-constraining drops significantly.

The best implementation decision is one **justified by the threat model, enforceability along the real production path, negative-case testing, and measurable operational SLOs** — not merely by protocol names.

## Standard Reference Documents

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): grants, access/refresh tokens, clients, and token types.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer semantics, Authorization header, and token theft risks.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, and RS–AS contract.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens before `exp` and token-related grants.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS, certificate-bound tokens, `cnf.x5t#S256`.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof JWT, key binding, `jti`, `htm`, `htu`, `iat`, `ath`, nonce, and token type.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): sender-constraining measures, replay/refresh protection, and OAuth risk management.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): restricting audience per Resource Server.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegation/token exchange for downstream services.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims, signatures, and the NumericDate concept.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): protecting Authorization Code + PKCE, does not itself turn a Bearer token into sender-constrained.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): integrating introspection and mapping authorities for opaque access tokens.
