# Client Key Possession

**Chapter:** Token binding  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In OAuth 2.0, a **bearer access token** operates on the principle: whoever holds the token can present it to call the API as long as the token remains valid. If the opaque token string is extracted from logs, memory, a proxy, or a compromised Client, an attacker can attempt to replay it. **Token binding / sender-constraining** reduces that risk by requiring the party using the token to **prove they control a private key** that the Authorization Server (AS) has bound to the token.

In this lesson on **“Client Key Possession”**, we focus on the question: **how does the device/application hold the private key, how does it prove key possession when requesting and using a token, and what can the Resource Server (RS) verify?** Two OAuth mechanisms used for illustration are **mTLS certificate-bound access tokens (RFC 8705)** and **DPoP — Demonstrating Proof of Possession (RFC 9449)**.

**Key point:** an **opaque access token can still be key-bound**. The access token remains a string with no readable claims; the AS stores state and binding metadata, and the RS typically queries it via **introspection (RFC 7662)**. With DPoP, **the signed JWT is the per-request proof**, and the access token itself does not have to be a JWT. At the same time, “having a proof signed with a key” **does not by itself prove that this is a verified physical device or the legitimate user**; stronger conclusions require separate enrollment/attestation mechanisms and policies.

## 1. What does “Client Key Possession” mean?

A Client on a phone, computer, dedicated hardware, or backend can have an **asymmetric key pair**:

```text
private key  -> chỉ bên được ủy quyền được dùng để ký
public key   -> có thể chia sẻ để phía nhận xác minh chữ ký
key identity -> thông tin định danh khóa, ví dụ JWK thumbprint
```

The device/application **proves possession of the private key** by performing a cryptographic operation that someone with only the public key cannot produce, such as **signing a fresh DPoP proof** or **completing an mTLS handshake** with the corresponding private key. The private key may reside in software or in the device's key management system; the level of protection depends on the platform and actual configuration.

| Concept | Exact meaning |
|---|---|
| **Key possession** | The sender is able to use the appropriate private key to generate proof. |
| **Sender-constrained access token** | The access token can only be used at the RS when the sender presents **proof of possession of the bound key/certificate**. |
| **Device-bound key** | A key managed by the system per device/installation; it may be non-exportable or export-restricted, depending on the platform. |
| **Hardware-backed key** | Key operations are protected by hardware (e.g., TPM/Secure Enclave/TEE) according to platform capabilities and configuration. |
| **Device attestation** | Additional evidence about device/environment/key properties, verified by an authoritative attestation infrastructure if supported. |
| **User authentication** | Identifying who the user is, e.g., via a login session; **different from** proving key possession. |

**A valid signature is not a certificate of “the user's genuine device”.** Software on a server can also hold a private key and sign. To enforce “only a registered device may be used,” the AS needs a **process to bind the key to the account/Client/device** and may require attestation, device posture checks, permission limits, and revocation.

## 2. Why is using only an opaque bearer token not enough?

Suppose `orders-mobile` requests an opaque token `A` with audience `api://orders` and scope `orders:read`:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_EXAMPLE_ACCESS_TOKEN
```

The RS introspects the token and the AS returns:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-mobile",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

This is an **active** token with no sender binding evidence in the example. If an attacker obtains a copy of `opa_EXAMPLE_ACCESS_TOKEN`, they can send it again to the RS. Introspection does not distinguish the party holding the token from the Client to which the token was issued.

### Attack model

```mermaid
sequenceDiagram
    autonumber
    participant D as Thiết bị Client hợp lệ
    participant L as Proxy/log bị lộ
    participant A as Attacker
    participant RS as Resource Server
    participant AS as Authorization Server
    D->>L: Authorization Bearer token A
    L-->>A: Rò raw token A
    A->>RS: Phát lại token A
    RS->>AS: Introspection A
    AS-->>RS: active=true, aud/scope đúng
    Note over RS,AS: Bearer không chứng minh private-key possession
    RS-->>A: Có thể chấp nhận nếu chỉ kiểm bearer
```

**Scope, audience, and lifetime remain important**, but they primarily limit the **API, operations, and attack window**. They do not replace cryptographic proof that the sender possesses the private key that the AS bound to the token.

### Comparison before and after key binding

| Condition | Plain bearer access token | Key-bound token |
|---|---|---|
| Attacker obtains only the token string. | Can replay while the token is valid and has sufficient permissions. | Insufficient if the RS requires a proof/certificate for the matching key. |
| Attacker obtains both the token **and** the private key. | The token can be abused. | Can also be abused; key protection and revocation are needed. |
| Device is compromised; malware calls the signing API validly. | Can abuse the token. | Can abuse the ability to **use** the private key even if the key cannot be exported. |
| RS only checks `active: true`. | Still lacks audience/scope/authorization checks. | Also lacks **sender binding**. |
| Token is expired or revoked. | Must be rejected. | Must still be rejected even if the proof signature is valid. |

**Key possession adds a layer of verification; it does not replace token validation or authorization.**

## 3. General flow: from a key on the device to a key-bound token

A typical flow has the following steps:

1. **The device/Client generates or is provisioned a key pair** according to policy. The private key is protected; the public key or thumbprint may be published.
2. **The Client executes a valid OAuth grant** with the AS while presenting evidence matching the binding mechanism (DPoP proof or mTLS).
3. **The AS checks the grant and binding**, determines the Client/subject, scope, audience, and expiration; issues the access token and **attaches binding metadata to the exact key/certificate**.
4. **The Client calls the RS**, presenting the access token and the key proof for the current request/connection.
5. **The RS verifies the token** via introspection (if opaque), checking `active`, audience, scope, expiration, and binding metadata.
6. **The RS verifies possession**: a DPoP proof signed by the matching key or an mTLS certificate matching the token.
7. **The RS checks business permissions** of the subject on the data; only then does it execute the operation.

```mermaid
flowchart LR
    K["Thiết bị: private key"] -->|"Ký proof / mTLS"| AS["Authorization Server"]
    AS -->|"Opaque token A + binding metadata"| D["Thiết bị Client"]
    D -->|"Token A + proof hiện tại"| RS["Resource Server"]
    RS <-->|"Introspection token A"| AS
    RS -->|"Kiểm token, key binding, quyền"| API["API resource"]
```

**Binding must be enforced at both ends:** the AS must **issue a key-bound token**, and the RS must **verify key proof when the token is used**. If the AS binds the key but the RS skips checking it, the token can be **downgraded** into a bearer token.

## 4. Where does the private key live on the device?

There are multiple levels of key protection; not all of them should be indiscriminately called “hardware-backed”.

| Key storage location | Benefits | Limitations to understand |
|---|---|---|
| **Exportable software key** | Broad platform compatibility, easy to implement. | Malware, improper backups, logs/debugging, or file copying can expose the private key. |
| **OS keystore/keychain** | The operating system manages ACLs and key operations, and may restrict export. | Not every key in a keystore is guaranteed to be hardware-backed; depends on the API/device. |
| **Secure Enclave / TPM / TEE / StrongBox** | Can protect private key usage and restrict extraction from hardware. | Properties, algorithms, certifications, and attack resistance vary across devices. |
| **Remote KMS/HSM** | Suitable for confidential backend Clients; centralized signing permissions and audit. | The key resides in a remote service, **not synonymous with belonging to a handheld device**. |
| **WebCrypto non-extractable key** | Reduces the chance of JavaScript reading private key bytes via standard APIs. | Does not prove the key is hardware-backed; an XSS script can still call the signing API if permitted. |

**Non-exportable ≠ non-usable by an attacker.** A non-exportable key can still be **abused to sign** if an attacker has compromised the process, browser, operating system, or permission to call the keystore. Therefore, threat modeling is needed at both levels: **stealing private key bytes** and **abusing signing capability on the device**.

### Evaluating the level of key protection

Implementation questions to answer:

- Is the key generated **on the device** or imported/provisioned from another system?
- Can the private key be **exported/backed up/synced** to a new device?
- Does the signing API require **user presence/biometric/PIN**, or does it only check application permissions?
- Is the key affected when the app is reinstalled, the device is changed, a backup is restored, or the OS is reset?
- Is there trustworthy **attestation** proving hardware/key properties, and does the AS actually verify it?
- When the key becomes unusable, how will the app **re-register and request a new token**?

Do not assume every device has security hardware or that every DPoP/mTLS algorithm is supported by hardware keystores. The architecture must choose a clear **support and fallback policy**, without silently dropping sender binding when a security API is unavailable.

## 5. Key generation and registration across the device lifecycle

A Client may generate its own key upon installation or first login. For example:

```text
Installation I1:
  keypair K1 = generate_asymmetric_keypair()
  private K1 -> protected keystore / signing service
  public K1  -> dùng trong DPoP proof hoặc đăng ký theo policy

Installation I2 (thiết bị khác):
  keypair K2 mới, không tự chia sẻ private K1
```

You should not use **a single hardcoded private key for all application installations**, because compromising one device could affect the entire Client. A **per-installation/per-device** key helps isolate incident scope, but registration limits and revocation per account/tenant must be defined.

### Distinguishing two ways of using a public key

- **DPoP:** the public JWK is typically placed in the **protected header of the proof**; the AS/RS computes the **JWK thumbprint** and matches it against the binding stored with the access token. An AS may have an additional device key registration flow, but RFC 9449 does not by default require the device to register a hardware identifier beforehand.
- **mTLS certificate-bound token:** the AS/RS uses the **Client certificate authenticated on the TLS connection** and the thumbprint information bound to the token. Certificate issuance/acceptance depends on PKI and mTLS policy.

**Knowing the public key is not enough to issue a token**. The AS still must verify the grant, Client, consent/subject (if any), audience, scope, and any separate attestation/enrollment requirements. Do not allow “self-declaring a new key” to hijack another user's session/token.

### Account-based key registration: when is it needed?

If the application needs a **manage logged-in devices** feature, there may be an internal record:

```json
{
  "user_id": "user-demo-123",
  "client_id": "orders-mobile",
  "installation_id": "installation-demo-456",
  "key_thumbprint": "JWK_THUMBPRINT_DEMO",
  "status": "active",
  "created_at": "2030-01-01T00:00:00Z"
}
```

This is an **illustrative application schema**, not an OAuth required field or proof of a physical device. A self-reported `installation_id` from the Client **is not a trusted device identity**; the AS must bind it to the login session/Client and enrollment policy before treating the record as approved.

## 6. DPoP: how the device proves key possession when requesting a token

According to **RFC 9449**, the Client creates a **DPoP proof JWT**, signed with a private key controlled by the Client. When calling the AS token endpoint, the Client sends the proof in the `DPoP` header. The AS verifies the proof and binds the issued token to the **JWK thumbprint** of the public key.

### DPoP proof at the token endpoint

Illustrative protected header:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "PUBLIC_X_BASE64URL_DEMO",
    "y": "PUBLIC_Y_BASE64URL_DEMO"
  }
}
```

Illustrative proof payload:

```json
{
  "jti": "proof-token-req-unique-001",
  "htm": "POST",
  "htu": "https://auth.example.test/oauth2/token",
  "iat": 2000000000
}
```

The public key coordinates/ID/timestamp above are **placeholders**, not a real key or signed JWT. The proof at the token endpoint **does not include `ath`** because no access token is being presented yet to access a resource.

Abbreviated request:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: BASE64URL_HEADER.BASE64URL_PAYLOAD.BASE64URL_SIGNATURE

grant_type=authorization_code&code=CODE_DEMO&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&client_id=orders-mobile&code_verifier=VERIFIER_DEMO
```

**This illustrates a public Client using PKCE.** The AS still must verify that the authorization code has not been used, and check the Client/redirect URI and `code_verifier`. DPoP **does not replace PKCE** or user authentication.

If the AS approves the grant and the proof, it can return a **DPoP-bound opaque access token**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_DEMO_DPOP_BOUND_TOKEN",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "orders:read"
}
```

**`token_type: DPoP` is important.** The Client and RS must not arbitrarily switch to the Bearer scheme and skip the proof simply because the access token looks like a normal opaque string.

## 7. DPoP: proving again when calling the Resource Server

When calling an API with a DPoP-bound access token, the device **generates a fresh per-request proof** with the corresponding private key, then sends **both the token and the proof**.

Example proof for the orders API:

```json
{
  "jti": "proof-resource-req-unique-002",
  "htm": "GET",
  "htu": "https://orders.example.test/orders/42",
  "iat": 2000000010,
  "ath": "BASE64URL_SHA256_ACCESS_TOKEN_DEMO"
}
```

`ath` binds the proof to the **access token presented in the request**. It is the SHA-256 hash of the access token string as specified by DPoP, Base64URL-encoded; **it is not a hash of the private key**, nor is it the token's JWT ID.

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: DPoP opa_DEMO_DPOP_BOUND_TOKEN
DPoP: NEW_HEADER.NEW_PAYLOAD.NEW_SIGNATURE
```

### What must the Resource Server check?

1. **Verify the token:** introspect the opaque token via a trusted AS; `active` must be Boolean `true`.
2. **Check audience and scope:** e.g., `aud` contains `api://orders`, `scope` includes `orders:read`; check expiration and token policy.
3. **Check sender binding metadata:** the token was bound by the AS to the right DPoP public key, without silent downgrade.
4. **Verify the proof's JWS signature:** use the public `jwk` in the protected header and an allowed asymmetric algorithm.
5. **Compare the JWK thumbprint:** the proof key must match the trusted `cnf.jkt` from the AS/token metadata.
6. **Check request binding:** `htm` matches the method, `htu` matches the URI per RFC 9449, and `ath` matches the presented access token.
7. **Check freshness and anti-replay:** `iat` is within the allowed window, `jti` has not been used during this period; check nonce if required by the RS.
8. **Business authorization:** verify user/tenant/ownership, not just the token and signature.

### Introspection metadata for a DPoP-bound opaque token

The AS can provide:

```json
{
  "active": true,
  "token_type": "DPoP",
  "client_id": "orders-mobile",
  "sub": "user-demo-123",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600,
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT_DEMO"
  }
}
```

Metadata fields such as `cnf.jkt` depend on the profile and AS–RS contract; RFC 7662 requires `active`, but **does not automatically guarantee every AS returns `cnf`**. If an API requires a DPoP-bound token and lacks trusted binding metadata, the RS **must not treat it as an unbound bearer token and allow access**.

### Things not to confuse

- **JWK thumbprint** identifies the **public key** according to JWK canonicalization rules (RFC 7638); it does not prove the private key is stored in hardware.
- **Proof signature** proves the caller had permission to use the private key at signing time; if malware controls the app and calls the signing API, the proof can still be valid.
- **`active: true`** only states that the AS recognizes the token; the RS must still verify **binding with the current request's proof**.

## 8. mTLS: how the device proves certificate key possession

**RFC 8705** describes **certificate-bound access tokens**. With this mechanism, the access token is bound to a Client certificate via the **certificate's thumbprint**, and the RS verifies that the party presenting the token is connected via **mTLS with the matching certificate**.

### Conceptual mTLS flow

```text
Thiết bị/Client:
  - có private key chứng chỉ X
  - trình chứng chỉ X qua mTLS với AS khi xin token

Authorization Server:
  - kiểm grant và các ràng buộc cần thiết
  - phát token A ràng buộc SHA-256 thumbprint của X

Khi Client gọi Resource Server:
  - thiết lập mTLS với chứng chỉ X
  - trình access token A
  - RS xác minh token active/scope/aud/exp
  - RS so thumbprint chứng chỉ TLS đã xác thực với binding của A
```

Example introspection (illustrative profile schema):

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"],
  "cnf": {
    "x5t#S256": "BASE64URL_CERT_SHA256_THUMBPRINT_DEMO"
  }
}
```

Here, `x5t#S256` is the **certificate thumbprint**, different from `jkt`, which is the **public JWK thumbprint** used in DPoP.

### Common confusion: mTLS Client authentication at the AS vs. sender binding at the RS

A Client can use mTLS to **authenticate to the token endpoint** while the AS still issues a regular bearer token. To achieve an **mTLS-bound access token**, the AS must **bind the token to the certificate** and **the RS must re-verify certificate matching when the token is presented**. Merely seeing an mTLS connection in token endpoint logs does not prove all subsequent tokens are certificate-bound.

### Deployment limitations on devices

mTLS can be difficult to operate in browser/mobile environments and when there is TLS termination, certificate selection, certificate rotation, or intermediary networks. You should not assume **every reverse proxy forwards certificate evidence reliably**. If mTLS terminates at a gateway, the backend does not automatically see the Client certificate; the architecture must place the sender binding check appropriately or pass a protected context.

## 9. How do DPoP, mTLS, and private_key_jwt differ?

| Mechanism | Private key proof | What is the token bound with? | Party required to verify |
|---|---|---|---|
| **DPoP (RFC 9449)** | Per-request signed JWT proof, with `htm`/`htu`/`iat`/`jti`, and `ath` when calling RS. | JWK thumbprint, typically `cnf.jkt`. | AS when issuing token, **RS when token is used**. |
| **mTLS-bound token (RFC 8705)** | Possession of certificate private key in TLS handshake. | Certificate thumbprint, typically `cnf["x5t#S256"]`. | AS when binding, **RS when token is used**. |
| **`private_key_jwt`** | Signed JWT client assertion to authenticate the OAuth Client at the AS. | **Does not automatically** bind the access token. | **AS/token endpoint**; RS only checks sender binding if separately implemented. |
| **PKCE (RFC 7636)** | `code_verifier` proves the Client holds the verifier of an authorization request. | Protects **authorization code exchange**, not each access token use. | AS/token endpoint when exchanging the code. |

**Do not equate key ownership with user authentication, hardware attestation, or Client authentication.** These mechanisms can complement each other, but each has its own purpose and verification point.

## 10. DPoP replay: a key on the device is not enough if a proof is replayed

Suppose a device has a secure private key and generated proof `P1` for `GET /orders/42`. If an attacker copies **the entire request including token + proof**, the signature, `ath`, `htm`, and `htu` remain valid when the request is resent as-is.

Therefore, **DPoP also requires freshness checks and anti-replay of proofs**:

```text
T0: Client gửi access token A + DPoP proof P1 (jti=J1)
T1: RS kiểm đúng và ghi nhận J1 đã được sử dụng
T2: Attacker replay cùng A + P1
T3: RS kiểm replay store, phát hiện J1 đã dùng -> từ chối
```

### The replay store must be atomic

An internal replay store key can be based on:

```text
replay_id = HMAC(server_secret,
    encode_unambiguously(trusted_RS_namespace, jkt, jti))
```

Write `replay_id` using an **atomic insert-if-absent** operation with a TTL **covering the entire window during which the proof can be accepted**, including clock skew policy. If using Redis, this can be illustrated as `SET replay_id used NX PX ttl_ms`. Two RS nodes must not use two independent local in-memory stores that allow the same `jti` through both nodes.

**Do not use “read first then write” as two separate operations**; a race condition can allow two requests with the same `jti` to pass verification. When the replay store is unavailable, the RS must **fail closed** for endpoints requiring anti-replay, rather than assuming there is no duplicate `jti`.

### Server nonce

When a DPoP nonce is required, the server sends a challenge so the Client generates a fresh proof containing the nonce. Example response from the RS:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: SERVER_NONCE_DEMO
```

The nonce helps control freshness according to AS/RS policy, but **does not replace signature, `jti`, `ath`, or key binding**. For the AS token endpoint, nonce error response rules differ from the RS protected resource; the Client must follow the profile of the endpoint being called.

### Limitation: an attacker racing to send an unused proof

If an attacker obtains **both the token and a fresh proof before the RS consumes it**, they may try to send the request **ahead of** the legitimate Client. The replay store will block the second copy, but cannot inherently tell who the legitimate party was on first use. DPoP also does not directly sign the entire request body. **TLS, Client protection, business validation, and idempotency** are still required.

## 11. Compromised device holding a key: what sender binding does not solve

A key-bound token addresses the scenario where **an attacker only has the token string** most effectively, rather than eliminating all possibilities of abuse at the endpoint.

### Scenarios requiring separate assessment

| Scenario | What can happen? | How to mitigate risk |
|---|---|---|
| Raw access token leaked in logs, private key not leaked. | Attacker cannot forge a matching proof/certificate. | Enforce sender binding at the RS, revoke leaked tokens, stop logging credentials. |
| Private key is exportable and copied. | Attacker can generate new proofs from elsewhere. | Prefer non-exportable/hardware-backed keys where suitable, revoke/rotate keys and tokens. |
| Malware controls an application that has signing permission. | Can request the keystore to produce valid signatures even if the key is non-exportable. | Protect device/app, restrict signing permissions, require user confirmation for sensitive operations where feasible. |
| Device is lost while still unlocked. | Whoever holds the device can use the active session and issued keys. | Remotely revoke sessions/tokens/device registrations, local lock, and recovery mechanisms. |
| Public key is replaced during enrollment. | Token may be bound to the attacker's key. | Authenticate enrollment, bind to user/Client/tenant, and detect key changes. |
| Attacker copies token together with a signed proof. | Can race first use or replay if the RS does not store `jti`. | Freshness, atomic replay store, nonce, TLS. |
| App XSS can call the WebCrypto signing API. | Even if the private key cannot be extracted, scripts can still sign/call APIs. | Prevent XSS, appropriate CSP/isolated execution, use BFF when suitable. |

### Attestation is a separate verification layer

**Device attestation** can help the AS evaluate whether a key was generated by a certain platform/hardware, software state, or legitimate app, depending on supported infrastructure. However, attestation:

- **Is not automatically included** in DPoP or OAuth mTLS;
- Has its own trust chain, expiration, freshness, and risks to verify;
- Does not guarantee the device stays malware-free permanently after attestation;
- Can affect privacy due to device identifiers/attributes.

Thus, **proof of possession** answers *“can the sender use this private key?”*, while **attestation** can help answer *“what kind of key/environment is this, under what constraints?”*. Neither **directly proves that the person holding the device is the account owner**.

## 12. Managing key rotation, device loss, and recovery

A key pair on a device should not be used forever without a replacement plan. Cases to handle include: changing devices, uninstalling the app, corrupted keys, keystore reset, certificate renewal, suspected key compromise, account compromise, and key expiration.

### With DPoP-bound access tokens

A token `A` bound to thumbprint `jkt(K1)` **cannot be turned into a token bound to `K2` simply by the Client changing the proof header**:

```text
Token A:   bound_key = K1
Proof P2:  signed_with = K2
Result:    key thumbprint mismatch -> deny
```

To replace a device/key:

1. **Re-authenticate or execute the recovery/enrollment flow** permitted by the AS.
2. Register/evaluate the new public key per policy and prove possession of the new key.
3. **Request a new access token** bound to `K2`; do not “patch” the old token on the Client.
4. Revoke/invalidate old tokens bound to `K1` if there is a risk of key/device loss.
5. Adjust the old device's refresh token/session/registration per the AS contract.
6. Verify that RS/gateways receive the new state within the committed TTL/invalidation window.

### With mTLS-bound access tokens

Changing a certificate from `X1` to `X2` also changes the thumbprint. The RS must reject old tokens bound to `X1` if the Client only holds certificate `X2`, unless the AS issues a new token with the proper binding or there is an explicitly designed migration mechanism.

### Losing a private key is not the same as forgetting a password

If a private key was created **non-exportable** and lost with the device, the AS cannot “recover the private key” from the public key, and the Client must not try to export it over an insecure path. **Access recovery** must go through a new **authentication/recovery flow**, generating a new key and re-issuing tokens, with anti-account-takeover policies.

**Do not fall back to unbound bearer tokens** when a key is lost just to keep the app running, if the API mandates sender-constrained tokens.

## 13. Relationship between device key and refresh token

Access tokens are short-lived; refresh tokens may last longer. If a device has a key-bound access token but its refresh token is leaked, an attacker can try to request new tokens unless the AS has corresponding refresh token protections.

### Questions that must be answered

- Is the refresh token **sender-constrained** to the device's key, or does binding only apply to the access token?
- Does the AS use **refresh token rotation** and **reuse detection** per RFC 9700?
- Is the refresh token bound to a specific **Client, session, grant, and installation**?
- When a device is lost, does revoking the device's tokens include the associated **refresh token/family**?
- When key `K1` is replaced by `K2`, does the AS require a **new grant/consent/recovery** or allow authenticated migration?

### A scenario to test

```text
Device I1 owns K1:
  access token A1 -> DPoP bound to K1
  refresh token R1 -> policy của AS

Attacker lấy R1 nhưng không có K1:
  nếu R1 cũng sender-constrained -> không vượt proof với key khác
  nếu R1 là bearer -> có thể thử refresh; cần rotation/reuse detection,
                       Client binding và chính sách bảo vệ khác
```

Do not assume **every refresh token is automatically key-bound** just because the returned access token has `token_type=DPoP`; you must check the exact AS profile and policy. If the AS issues **DPoP-bound refresh tokens** per RFC 9449, using the refresh token requires a valid proof.

## 14. How should RS introspection, token storage, and cache work together?

For opaque tokens, the AS can store an internal record:

```json
{
  "token_lookup_tag": "HMAC_TOKEN_INDEX_DEMO",
  "client_id": "orders-mobile",
  "subject_id": "user-demo-123",
  "audiences": ["api://orders"],
  "scopes": ["orders:read"],
  "expires_at": "2030-01-01T00:10:00Z",
  "revoked": false,
  "binding_type": "DPoP",
  "jwk_thumbprint": "BASE64URL_JKT_DEMO"
}
```

This is an **illustrative Token Store schema**, not a mandatory RFC 7662 schema. The raw opaque access token does not need to be stored in the lookup column; the AS can use an HMAC/hash index depending on the threat model. The key thumbprint is not the raw private key.

### Verification path at the RS

```mermaid
sequenceDiagram
    autonumber
    participant D as Thiết bị sở hữu K1
    participant RS as Resource Server
    participant AS as Authorization Server
    participant Store as Token Store
    D->>D: Ký DPoP proof bằng K1
    D->>RS: Access token A + DPoP proof mới
    RS->>AS: Introspection A
    AS->>Store: Lookup, kiểm hạn, revoked, binding
    AS-->>RS: active=true, aud, scope, cnf.jkt
    RS->>RS: Verify proof chữ ký và cnf.jkt
    RS->>RS: Kiểm htm/htu/ath/iat/jti/nonce
    RS->>RS: Kiểm tenant và quyền trên tài nguyên
    RS-->>D: Kết quả được phép
```

**Introspection `active:true` does not replace proof validation.** Conversely, a proof with a valid signature also **does not replace** checking that the token is still active and issued for the target RS.

### Introspection cache differs from replay cache

| Cache type | What does it store? | Security limits |
|---|---|---|
| **Positive introspection cache** | Token metadata: `active`, scope, aud, exp, `cnf`. | Respect AS, `Cache-Control: no-store`, TTL must not exceed token expiration and revocation budget. |
| **DPoP proof replay store** | Identifier of used `jti`/key/RS. | Retain long enough until the end of the valid proof window; atomic writes, shared appropriately across nodes. |
| **API response cache** | Business data returned to user/tenant. | Do not leak data across principals; obey HTTP caching and authorization. |

**Do not cache a “verified proof” to allow reusing the same proof on a subsequent request.** Every DPoP request must prove key possession with a fresh proof. Do not treat a still-valid active introspection cache entry as permission to skip the sender-binding check.

### When the AS is unavailable

The RS must not infer that a token is active from the fact that the proof signature is valid. If introspection times out and no valid permitted cache entry exists, **fail closed**; 503 may be returned per the API contract. If the replay store cannot verify `jti` uniqueness, the RS must also not silently disable anti-replay to allow the request.

## 15. Proxies, gateways, and the “Client Key Possession” boundary

In practice, the RS may sit behind a CDN, reverse proxy, API Gateway, or service mesh. This affects **the key verification point**, not just the routing of a bearer token.

### DPoP through a gateway that rewrites URLs

For example, the Client signs a proof:

```text
htm = GET
htu = https://api.example.test/orders/42
```

The gateway forwards the request to the backend:

```text
GET http://orders.internal.example.test/v1/orders/42
```

The `htu` of a DPoP proof must be checked against the **public URI following RFC 9449 rules**, not simply compared with the internal post-rewrite URL. If the gateway verifies DPoP, the backend may only trust the result over an **authenticated internal connection/context**. If the backend verifies it itself, it must have a way to determine the public URI reliably; do not take a Client-supplied `X-Forwarded-Host` as the source of truth.

### mTLS terminated at the gateway

When a gateway terminates mTLS, the backend does not directly see the external connection's Client certificate. **Client-sent `X-Client-Cert` or `X-Client-Thumbprint` headers are spoofable data.** The gateway must strip external headers, authenticate the real cert, and pass the result across a protected trust boundary (e.g., internal mTLS, signed context/route-bound metadata).

### Gateway audience differs from target RS audience

A token intended for `api://orders` must not be accepted at `api://payments` just because they share the same gateway hostname. Both **audience** and **sender binding** must match the **actual target resource/route**, depending on whether the gateway acts as the RS or verifies on behalf of the backend.

## 16. Pseudocode for verifying a token-bound request at the Resource Server

The purpose of the pseudocode is to illustrate **order and conditions**, not to replace JOSE, TLS, or OAuth middleware libraries in production.

```text
function authorize_device_bound_request(http_request):
    route = match_trusted_route(http_request)
    if route missing_or_unprotected_by_policy:
        return deny_by_default

    token, scheme = parse_exactly_one_authorization_header(http_request)
    if token missing_or_invalid:
        return 401

    result = introspect_from_trusted_AS_or_permitted_valid_cache(token)
    if result.unavailable_or_malformed:
        return 503   # Không thể xác minh, không được fail open
    if result.active is not boolean_true:
        return 401

    if result.issuer_or_tenant_not_accepted_by(route):
        return 401
    if not audience_contains_exact(result.aud, route.expected_audience):
        return 401
    if time_claims_invalid(result):
        return 401
    if not has_all_exact_scopes(result.scope, route.required_scopes):
        return 403

    if result.token_type == DPoP:
        if scheme != DPoP or result.cnf.jkt missing:
            return 401
        proof = parse_and_verify_JWS_proof(http_request.DPoP_header)
        if proof invalid_signature_or_invalid_claims:
            return 401
        if thumbprint(proof.public_jwk) != result.cnf.jkt:
            return 401
        if not proof_matches_request_method_URI_and_token_hash(proof):
            return 401
        if proof_too_old_or_nonce_invalid:
            return appropriate_DPoP_challenge_or_deny
        if not atomically_mark_new_proof_jti(proof):
            return 401

    else if result.binding_type == MTLS_CERT:
        if authenticated_client_cert_missing:
            return 401
        if sha256_thumbprint(authenticated_client_cert) !=
           result.cnf["x5t#S256"]:
            return 401

    else:
        if route.requires_sender_constrained_token:
            return 401
        if scheme != Bearer:
            return 401
        # Token bearer thuần chỉ được chấp nhận ở route policy cho phép.

    if not business_permission_allows(result.subject, route.resource):
        return 403
    return forward_or_execute_resource_request()
```

In a production system, **do not rely on a Client-declared `token_type` value** to select the branch. A trusted AS/issuer source must provide the **token type and binding metadata** per contract. If the RS is not allowed to accept a bearer token on a sensitive route, an introspection result missing `cnf` is not a reason to “pass through the Bearer branch”.

### Error types to distinguish

| Error | Typically appropriate response | Notes |
|---|---|---|
| Missing/expired/revoked token, wrong audience. | 401 Unauthorized. | Do not leak user details or private key info. |
| Valid token but insufficient scope/permission. | 403 Forbidden. | Do not issue a higher-privilege token. |
| DPoP proof has wrong key or missing proof. | 401 with appropriate DPoP challenge. | No Bearer fallback. |
| Proof missing required nonce. | Challenge `use_dpop_nonce` per RFC 9449. | Client must create a fresh proof containing the nonce. |
| AS introspection timeout/5xx and no valid cache. | May return 503 Service Unavailable. | Dependency failure; do not conclude the token is inactive. |
| DPoP replay store cannot write. | Do not grant access; return appropriate service error. | Fail closed; do not assume `jti` is unused. |

## 17. Test suite for “Client Key Possession”

Suppose Client installation `I1` holds key `K1` and opaque token `A1` bound by the AS to `jkt(K1)`; the RS requires `orders:read` at audience `api://orders`.

### A. Key protection and token issuance

| Case | Expected outcome |
|---|---|
| I1 generates a key pair and protects the private key with a keystore per policy. | Public key can be used for verification; private key is not accidentally exposed in logs/backups. |
| Client requests a token with a valid DPoP proof and valid grant. | AS can issue an opaque token `token_type=DPoP` bound to `jkt(K1)`. |
| Client requests a token using a proof signed with `K2` but tries to reuse binding `K1` against policy. | AS must not attach/hijack another key; check grant/enrollment properly. |
| AS creates a token without storing binding metadata. | Must not be treated as a valid DPoP-bound token on APIs requiring binding. |
| Another installation `I2` generates `K2` independently. | Key/device registration and tokens of I2 are isolated from I1. |
| Attestation is missing or untrusted. | Do not assume the device is hardware-backed; policy decides whether to grant access. |

### B. DPoP proof at the RS

| Case | Expected outcome |
|---|---|
| A1 active, valid aud/scope, fresh proof signed with K1, valid `htm`/`htu`/`ath`. | Passes token/binding checks; proceeds to object-level authorization. |
| Attacker only copies A1 and creates a proof with K2. | **Reject** due to `cnf.jkt` mismatch. |
| Attacker sends A1 as `Authorization: Bearer`. | **Reject**; do not downgrade sender binding. |
| Proof signed with K1 but `ath` points to token B. | Reject because the proof is not bound to the presented token. |
| Proof for GET reused with POST. | Reject for wrong `htm`. |
| Proof for `/orders` used at `/payments`. | Reject for wrong `htu`/audience. |
| Previously used proof replayed with the same `jti`. | Reject when replay store confirms duplicate. |
| Same proof sent concurrently to two RS nodes. | Only once is `jti` reserved under atomic policy. |
| Proof captured **before** first use. | Test simulates first-use race; do not claim DPoP completely eliminates that risk. |
| Proof outside time window, invalid nonce. | Reject/challenge per profile; do not skip checks on clock errors. |

### C. mTLS, key lifecycle, and fault tolerance

| Case | Expected outcome |
|---|---|
| mTLS-bound A1 presented with matching certificate X1. | May be accepted if token and other permissions are valid. |
| A1 copied and presented with certificate X2. | Reject due to thumbprint mismatch. |
| Gateway terminates mTLS, Client sends fake `X-Client-Cert`. | Header is untrusted; gateway/RS uses only the authenticated certificate. |
| Device rotates key K1 → K2 while still sending token A1. | Reject mismatch; requires a new token bound to K2. |
| Device/key lost while old token is still valid. | Have recovery/enrollment and revocation flow for tokens/refresh/grants per policy. |
| Token expired/revoked while DPoP proof is validly signed. | Reject token; proof does not restore active status. |
| Introspection timeout, cache expired. | Fail closed; do not use DPoP signature as substitute for active proof. |
| Replay store unavailable. | Do not grant access on routes requiring anti-replay. |
| Gateway rewrites public URL, backend checks `htu`. | Verify per trusted URI contract; do not rely on spoofable headers or skip URI checks. |
| Attacker controls the app and calls the signing API with non-exportable K1. | Threat model recognizes in-place key usage risk; endpoint and device protection required. |

### Self-check questions

**1. Does a device having a non-exportable private key mean an attacker can never use the key?**  
No. Non-exportable can prevent exporting key bytes, but malware with appropriate privileges can still **request signing operations**; protection depends on the platform and isolation capabilities.

**2. Why can a DPoP access token still be opaque?**  
Because the signed JWT is the **proof**, whereas the access token is the credential issued by the AS, which can be a random string; the AS stores the `cnf.jkt` binding and the RS receives metadata via introspection.

**3. Does a DPoP key thumbprint verify an actual physical device?**  
No. It identifies a public key; a separate enrollment/attestation layer can help assert properties about the device if implemented properly.

**4. What happens if the AS issues a DPoP-bound token but the RS does not verify the DPoP proof?**  
Binding is not enforced, and the access token risks being used like a bearer token. This is a serious design flaw.

**5. Does rotating the private key allow the old token to work with a new proof?**  
No. A token bound to K1 must be accompanied by proof for K1; for K2, a new token must be issued by the AS according to policy.

**6. Does a DPoP signature replace introspection for opaque tokens?**  
No. DPoP proves key possession and request binding; introspection verifies token status, audience, scope, expiration, and revocation.

## 18. Anti-patterns and how to avoid them

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Calling a WebCrypto key “hardware-backed” without evidence. | Misjudging protection level. | Distinguish non-extractable from hardware backing/attestation. |
| Sharing one private key across all devices. | A single key compromise affects many installations. | Per-installation keys or appropriate privilege domains. |
| Letting the Client self-report a “valid device_id” to get a token. | Allows device spoofing/session hijacking. | Authenticated enrollment bound to user/Client. |
| Checking only `active: true` when the token has `cnf`. | Leaked tokens can be replayed without key proof. | Enforce DPoP/mTLS at the RS. |
| Silently downgrading a DPoP token to Bearer when proof is missing. | Strips sender binding. | Reject and return an appropriate challenge. |
| Checking only proof signature while skipping `jkt` or `ath`. | Proof does not prove right to use **the presented token**. | Compare bound key and access token hash. |
| Trusting `X-Client-Cert`, `X-DPoP-Verified` from the Internet. | Trust boundary spoofing. | Strip headers; use internal mTLS or authenticated context. |
| Per-node RAM replay store without race protection. | Proofs can be replayed across other nodes. | Atomically reserve `jti` on a store/consistency mode as appropriate. |
| Replay cache TTL shorter than proof freshness window. | Old proofs can be accepted again. | TTL must cover the usable proof window. |
| Using DPoP on mobile then leaving the key in backups/telemetry. | Private key can be copied. | Keystore, least privilege, do not log/back up sensitive keys. |
| Disabling binding on key loss to “save the session”. | Valid tokens become easily abused bearer credentials. | Recovery, register new key, issue new token, revoke old token. |
| Assuming a valid signed proof means the user is authenticated. | Confusing possession with identity/consent. | Evaluate grant, user/tenant, and permissions independently. |
| Using sender binding instead of idempotency for sensitive POSTs. | Legitimate Client can execute duplicate business ops with fresh proofs. | Idempotency key, transaction, and business constraints. |
| Using positive introspection cache past `exp`/`no-store`. | Expired/revoked tokens are wrongly accepted. | Bounded TTL and revocation latency policy. |

## 19. Implementation checklist and key takeaways

Before deploying **Client Key Possession** in an OAuth opaque token system:

1. **Define the exact goal:** do you need to prevent token copying, prove a specific machine, guarantee hardware backing, or authenticate the user? Those are distinct requirements.
2. **Generate keys by trusted means**, protect the private key, and understand the platform's actual export/backup/attestation capabilities.
3. **Do not use self-reported device identifiers** as proof of key possession; enrollment bound to user/Client/tenant must be authenticated.
4. **The AS issues sender-constrained tokens with trusted binding metadata**; opaque tokens can store `cnf.jkt` or `cnf["x5t#S256"]` per profile.
5. **The RS verifies the token independently:** `active`, issuer/tenant, scope, audience, expiration, revocation, and data permissions.
6. **The RS verifies possession proof** for the current request/connection; do not enable DPoP/mTLS only at the token endpoint.
7. **DPoP must fully check** signature, `typ`/`jwk`, `htm`/`htu`, `ath` at the RS, `iat`/`jti`/nonce, `cnf.jkt`, and an atomic replay store.
8. **mTLS-bound tokens check certificate thumbprint**, without trusting self-declared certificate headers through a proxy.
9. **Design the key lifecycle:** rotation, lost device, damaged/compromised key, grant/recovery, and revocation of associated tokens/refresh tokens.
10. **Examine protection limits:** XSS/malware can still use local signing capability; first-use proof races and business side effects need separate defense layers.
11. **Establish a gateway/backend trust boundary**, align the public URI for DPoP, and prevent tokens from being used across wrong audiences/APIs.
12. **Caching and errors must fail closed**, protect raw tokens and private keys from logs, debugging, and APM/telemetry; measure revocation latency.

**Core takeaway:** **Client Key Possession** in token binding means the party presenting an access token must **prove the ability to use the private key/certificate matching the binding issued by the AS**, rather than merely holding the token string. **DPoP and mTLS** provide two different ways of sender-constraining; both can be used with **opaque access tokens**. However, a key residing on a device does not by itself prove the device is trustworthy or the legitimate user, nor does it replace **introspection, scope, audience, expiration, revocation, anti-replay, and business authorization**.

### Standards references

- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
