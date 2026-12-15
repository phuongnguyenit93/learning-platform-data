# When a Token Needs Confidentiality

## Learning Objectives

In the **Token encryption** chapter of the **Token Security Fundamentals** module, **confidentiality** is the property that protects **token contents from being read by unauthorized parties**. A properly signed JWT accepted by a Resource Server does not mean the JWT's contents are hidden. Anyone holding a standard **JWS Compact** can Base64URL-decode the payload and read claims such as `sub`, `email`, `scope`, `aud`, and `tenant_id` without knowing the signing key.

Conversely, encrypting a token **does not by itself grant access**: someone holding a copy of an encrypted bearer access token can still send the **raw ciphertext string** to the Resource Server and be served if the token is still valid and not sender-constrained. Protecting content confidentiality must be addressed **together with** signatures/integrity, issuer, audience, scope, token lifetime, storage, revocation, and replay protection.

After this lesson, you will be able to:

1. Identify **when data-protection requirements for claims** genuinely require JWE, and when **signed JWT combined with TLS**, **opaque tokens**, or **claim minimization** are sufficient.
2. Distinguish **Base64URL encoding, JWS signing, JWE authenticated encryption, HTTPS/TLS, encryption at rest**, and **tokenization**.
3. Analyze **who can see the token**, who can decrypt it, and what data still leaks via metadata or log records.
4. Explain the components of **JWE Compact**, key management `alg`, content encryption `enc`, recipient key selector `kid`, IV, ciphertext, and authentication tag.
5. Design a **nested JWT (sign then encrypt)** according to an appropriate profile and validate **JWE decryption/tag, JWS signature, token type, issuer, audience, expiry, and scope**.
6. Manage decryption/recipient keys with JWKS, KMS/HSM, key lifecycle, rotation, and key compromise scenarios.
7. Choose models for **OIDC encrypted ID tokens**, OAuth JWT/JWE/opaque access tokens, BFF, and multi-resource/multi-tenant architectures.
8. Defend against **decryption oracle, algorithm downgrade, `zip` compression side channels, SSRF/key substitution, log leakage, and ciphertext replay**.
9. Build HTTP, JSON, and Java/Nimbus JOSE examples and Spring Security integration within proper capability boundaries, along with a testing matrix.

## 1. What Does Confidentiality Protect?

In token security, **three properties** must be distinguished:

| Property | Question | Common Mechanism | Mechanism That Does Not Suffice Alone |
|---|---|---|---|
| **Confidentiality** | Who can read the payload/claims? | JWE, opaque token + introspection, encryption at rest, TLS in transit. | Plain signed JWS, Base64URL. |
| **Integrity / authenticity** | Was the token modified? Was it issued by the right issuer? | JWS signature/MAC, authenticated encryption in a context bound to a trusted key/issuer, TLS for the channel. | Base64URL encoding alone, self-asserted claims. |
| **Authorization** | What can the Principal/Client do on which resource? | Validating issuer/audience/type/scope, sender binding, owner/tenant/object permissions. | Verifying JWS or decrypting JWE alone. |

For example: a JWT access token intended for `orders-api` has claims `scope=orders:read` and `sub=user-123`. If the Client sends it to the API over HTTPS, **passive network eavesdroppers** cannot read the token on the TLS link, but the Client, TLS-terminating proxies, the application, and anyone holding **a copy of the token** can still **decode** the JWS payload.

### Three Goals Often Conflated

~~~text
Goal A: Prevent network eavesdroppers from reading the token
  -> HTTPS/TLS and endpoint certificate verification.

Goal B: Prevent a party holding the token string from
        reading email/PII/claims inside
  -> Encrypt the JWE payload for a designated recipient,
     or use an opaque token + backend metadata lookup.

Goal C: Prevent an attacker from using a copied token as access authority
  -> Keep tokens confidential, enforce scope/audience/TTL, sender-constrained tokens,
     revocation/RS policy, and profile-specific replay protection.
~~~

**Goals B and C are not identical.** JWE hides the payload from parties without the key, but an encrypted **bearer token** is still a credential that can be replayed verbatim.

## 2. A Signed JWT Is Not an Encrypted JWT

### JWS Compact Serialization

JWS Compact typically has **three parts**:

~~~text
BASE64URL(protected_header)
.
BASE64URL(payload)
.
BASE64URL(signature)
~~~

Illustrative header:

~~~json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "as-signing-2026-11"
}
~~~

Illustrative payload:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "tenant_id": "tenant-a",
  "exp": 1893456600
}
~~~

**A signature protects the payload from undetected modification**, provided the verifier properly validates the algorithm, issuer key, and claims. It **does not encrypt** `sub`, `tenant_id`, or `scope`. Base64URL data is merely a representation of bytes using URL-safe characters.

### JWE Compact Serialization

JWE Compact typically has **five parts**:

~~~text
BASE64URL(protected_header)
.
BASE64URL(encrypted_key)
.
BASE64URL(initialization_vector)
.
BASE64URL(ciphertext)
.
BASE64URL(authentication_tag)
~~~

JWE allows a party holding the matching **recipient decryption key** to decrypt the contents while verifying the authentication tag to detect tampering. The JWE protected header remains observable in Base64URL form and must be treated as untrusted input until cryptographic verification steps succeed.

### Visual Comparison

~~~mermaid
flowchart LR
    A["Original claims"] --> B["JWS: sign"]
    B --> C["Payload readable; cannot be tampered with if verified properly"]
    A --> D["JWE: authenticated encryption"]
    D --> E["Parties without decryption key cannot read payload"]
    C --> F["Access control always requires validating claims/permissions"]
    E --> F
~~~

**Do not rely on dot count as the sole security check**: the library must parse according to the exact JWS/JWE profile, reject formats that violate the token contract, and handle detached/nested/multi-recipient formats if and only if the profile allows them.

## 3. When Does a Token Truly Need Confidentiality?

There is no rule stating "every token must be encrypted" or "signed tokens never need encryption." Examine the **contents**, **parties that will hold the token**, **storage lifecycle**, and **privacy obligations**.

| Context | Risk if JWT Is Only Signed | Design Direction |
|---|---|---|
| **JWT contains email, account info, sensitive identifiers** | Client/intermediary can read claims even without the signing key. | **Minimize claims first**; if still necessary to hide from string holders, use JWE/opaque and restrict recipients. |
| **Access token traverses multiple proxy/gateway layers** | Token-handling parties can decode identity, role, tenant. | Include only minimal claims, separate trust domains, consider opaque or end-to-end JWE to the exact RS. |
| **OIDC Client needs to receive an encrypted ID token** | ID token contains identity claims readable by the Client/string observers. | Configure an **encrypted ID token** per Client registration/OP support; sign then encrypt per profile. |
| **Multi-tenant RS uses internal partitioning claims** | Claims exposing organizational structure, tenant, or data classification leak. | Minimize claims; if confidential data must reach the RS, encrypt for that RS and enforce authorization. |
| **Token may be captured in telemetry/traces** | JWS payload can be decoded later from leaked logs. | **Never logging tokens** is the primary control; JWE does not exempt log redaction. |
| **Backend BFF holds tokens and browser only holds opaque session cookie** | Browser does not need to know tokens/claims. | BFF keeps tokens server-side with `HttpOnly` cookie; JWE may not be needed within this trust domain. |
| **Token carries only a random ID, looked up server-side** | String does not inherently expose internal claims. | Opaque token + secure storage/introspection; still must be protected since a bearer token grants access. |
| **Only tamper resistance for claims is needed** | No requirement to hide payload among parties holding the token. | JWS signature, trusted issuer/audience/type, TLS, and claim minimization. |

### The Most Important Decision Question

> Is there any party that **must hold/forward the token string yet must not be allowed to learn one or more claims inside it**?

If yes, consider **JWE for the designated recipient** or an **opaque/reference token**. If no, a **JWS with minimal claims**, reasonable TTL, and TLS may satisfy the system's remaining confidentiality requirements. This is a threat-model decision, not a default of the OAuth 2.0 specification.

## 4. Threat Modeling: Who Sees the Token String?

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant C as OAuth Client / BFF
    participant AS as Authorization Server
    participant G as API Gateway
    participant RS as Resource Server
    AS-->>C: Issue access token (JWS, JWE, or opaque)
    C->>G: HTTPS Authorization: Bearer token
    G->>RS: Forward token over protected channel
    RS->>RS: Validate token, check aud/scope and data
    RS-->>C: Authorized response
    C-->>B: Minimal data needed for display
    Note over C,RS: Anyone with a JWS token can decode claims; JWE restricts payload readers via recipient key
~~~

A token may appear at:

- **AS**: where claims are constructed, signed/encrypted, and refresh/grant state is stored.
- **Client**: where access tokens are received, stored, and forwarded; for an SPA handling tokens directly, JavaScript can inspect the token.
- **BFF/gateway/proxy**: TLS termination points, auth interceptors, tracing, HTTP access logs.
- **RS**: the party that actually validates the token and makes API access decisions.
- **Browser extensions, malware, XSS, crash dumps, backups, debug tooling**: out-of-design leakage channels.

Encrypting contents for the RS **does not eliminate copies of the token** at the Client/gateway. Those parties may be unable to read the claims, yet can still **resend** or leak the bearer token string.

### Classifying Data Before Putting It into a Token

| Data | Should It Go into an Access Token? | Notes |
|---|---|---|
| `iss`, `aud`, `exp`, `iat`, `client_id` | Usually required by token profile. | Should not be treated as strictly secret fields; must be validated. |
| `scope`, minimal authority | When RS needs it for decisions. | Do not include the entire ACL or every job title unnecessarily. |
| Opaque/pairwise `sub` identifier | May be needed. | Avoid using email/national ID numbers as a public subject. |
| Email, phone number, address | Usually **not needed** in an API access token. | Use UserInfo/backend query with authorization or a dedicated profile. |
| Card numbers, medical records, passwords, client secrets | **Do not put in tokens** as a default solution. | Even encryption does not turn a token into a suitable secret store. |
| Tenant/organization metadata | Only necessary claims. | If sensitive, evaluate minimization, opaque/JWE; RS still checks tenant permissions. |
| Full object permissions | Avoid if frequently changing or large. | Permission state can become stale before `exp`; RS needs object-level checks. |

**The first principle is data minimization, not encrypting everything and stuffing more data into tokens.**

## 5. TLS, Encryption at Rest, and JWE Protect Different Boundaries

| Protection Layer | What It Hides | What It Does Not Hide Alone |
|---|---|---|
| **TLS from Client to gateway/RS** | HTTP contents while traversing the TLS hop. | A TLS-terminating gateway sees the request and bearer token. |
| **mTLS** | Protects the channel and authenticates the client certificate as configured. | Does not encrypt JWT contents for token holders; does not automatically enforce certificate-bound access tokens. |
| **Database/disk encryption** | Data at rest on the storage device/layer without the key. | Applications/queries/logs authorized to read decrypted data. |
| **JWE encrypted token** | JWE payload from parties **without the recipient decryption key**. | Header metadata, token length, traffic patterns; does not prevent bearer replay. |
| **Opaque token + introspection** | Claims are not visible from the random token string. | Anyone holding the string can present it if bearer semantics allow. |
| **JWS signed token** | Does not hide payload; ensures integrity/origin authenticity when verified properly. | PII in payload is immediately readable. |

### TLS Termination Example

~~~text
Browser --HTTPS--> Gateway --HTTPS--> Orders API

JWT JWS:
  Gateway can decode claims in the access token.

JWT JWE (recipient Orders API):
  Gateway only sees JWE header/ciphertext if it lacks the key.
  Orders API has the private key to decrypt.

However, Gateway can still:
  forward the ciphertext token;
  write the raw token to logs if misconfigured;
  replay the bearer token while the token remains valid.
~~~

**Choosing JWE does not allow turning off TLS.** OAuth bearer tokens, client authentication, and revocation/introspection still require HTTPS/TLS per profile and for transport protection.

## 6. How Does JWE Work?

JWE uses a **key management** mechanism to obtain a Content Encryption Key (CEK), then uses **authenticated content encryption** (AEAD or a JOSE-supported authenticated encryption scheme) to protect the plaintext. In **JWE Compact Serialization**, five components are separated by dots.

~~~mermaid
flowchart TD
    P["Plaintext JWT or data to encrypt"] --> E["Authenticated content encryption (enc)"]
    K["CEK via key-management algorithm (alg)"] --> E
    H["Protected header alg / enc / kid"] --> A["Additional Authenticated Data"]
    A --> E
    E --> C["Ciphertext + authentication tag + IV"]
    K --> EK["Encrypted key or key-agreement output"]
    C --> J["JWE Compact (5 parts)"]
    EK --> J
    H --> J
    J --> D["Recipient decrypts + verifies tag per trusted key/policy"]
~~~

### Illustrative Protected Header

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "orders-decrypt-2026-11",
  "cty": "JWT"
}
~~~

| Header | Role | Notes |
|---|---|---|
| **`alg`** | Key management/CEK protection algorithm, e.g., `RSA-OAEP-256`. | **Different** from `alg=RS256` used for JWS signing. |
| **`enc`** | Content encryption algorithm, e.g., `A256GCM`. | Must be allowlisted per profile, not chosen arbitrarily from the header. |
| **`kid`** | Hint to select the recipient decryption key in the appropriate key store. | Not proof that the key belongs to a trusted issuer. |
| **`cty`** | Content type, e.g., `JWT` for nested JWT per profile. | Does not replace validating inner JWS/type/claims. |
| **`zip`** | Optional plaintext compression before encryption when supported. | Requires evaluating compression side channels; disabled by default. |

### About `encrypted_key`

With `RSA-OAEP-256`, the CEK can be encrypted using the recipient's public key; the recipient's private key is used to decrypt the CEK. However, **not every JWE `alg` produces a non-empty `encrypted_key`**: for example, `dir` or certain direct key-agreement modes leave that part empty per the specification. Do not use the byte length of this part to decide token validity; the JOSE library must parse according to the exact algorithm/profile.

### What Does the GCM Authentication Tag Mean?

AES-GCM protects confidentiality and detects modification of ciphertext/AAD under the correct **CEK**, provided nonce/key usage and assumptions are respected. The protected header is included in **authenticated data** in JWE Compact; thus an attacker cannot arbitrarily alter `alg`, `enc`, or `kid` while keeping a valid tag.

Nevertheless, **before the tag is verified**, do not trust header values; use them only to select **from registered recipient keys/allowlists**.

## 7. JWE `alg` and `enc` Choices

### `alg`: Key Management

| JOSE Algorithm | General Meaning | Implementation Notes |
|---|---|---|
| **`RSA-OAEP-256`** | Encrypts/wraps the CEK for a recipient with an RSA public key. | Choose appropriate key size/security policy; recipient holds the private key. |
| **`ECDH-ES`** | Direct elliptic-curve key agreement per profile. | Must validate curve, ephemeral public key, and key derivation. |
| **`ECDH-ES+A256KW`** | ECDH-ES derives a key-encryption key to wrap the CEK. | Format/curve/KDF/recipient support must align. |
| **`dir`** | CEK is used directly from a pre-shared symmetric key per mechanism. | Never publish the shared secret; distribution/rotation is harder across many parties. |
| **`A256KW`** | AES Key Wrap protects the CEK. | Requires a secret key-encryption key and separate lifecycle management. |

`RSA1_5` (RSAES-PKCS1-v1_5) appears in the historical registry but carries **padding-oracle/decryption-oracle** risks if weakly implemented. For new designs, prefer modern key-management algorithms approved by profile/policy and do not enable `RSA1_5` unconditionally for "compatibility."

### `enc`: Authenticated Content Encryption

| JOSE Algorithm | Role | Cautions |
|---|---|---|
| **`A128GCM`** | AES-GCM 128-bit CEK. | Safe nonce/IV management; tag must be verified. |
| **`A256GCM`** | AES-GCM 256-bit CEK. | CSPRNG/non-reused nonce per scheme; secure key management. |
| **`A128CBC-HS256`** | AES-CBC combined with HMAC per JWE specification, not plain CBC. | Never hand-assemble CBC/HMAC or omit MAC; use only if profile/implementation is sound. |
| **`A256CBC-HS512`** | AES-CBC combined with HMAC per JWA profile. | Watch for side channels and error messages; consider AEAD like GCM where suitable. |

### Avoid Inventing a Custom "JWT Encryption Algorithm"

Do not do:

~~~text
base64(plaintext + shared_secret)
AES-ECB(secret, jwt)
encrypt(jwt) and drop the authentication tag
AES-CBC with a fixed IV and unauthenticated ciphertext
JWS signature treated as "encryption"
~~~

**Use a vetted JOSE library**, explicitly configuring `alg`/`enc` and key type/length. Do not reimplement crypto primitives or invent ad-hoc ciphertext formats.

## 8. JWE Hides Contents, Not All Metadata

The JWE Compact protected header is typically **unencrypted**. Anyone observing the JWE string can still infer:

- That the token is a JWE, how many segments it has, and `alg`, `enc`, and `kid` if placed in the protected header.
- The approximate size of the ciphertext, from which approximate **plaintext length** can be inferred.
- When the token was issued/sent, request frequency, and endpoints used.
- Where the token appears in logs/telemetry if the application is misconfigured.
- Certain protocol metadata at HTTP/TLS or gateways authorized to inspect traffic.

### Avoid PII in Headers

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "user-123@example.test"
}
~~~

This is an **anti-pattern**: even though the payload is encrypted, `kid` leaks the email address. Choose **opaque** key identifiers without unnecessary user/account/tenant secrets. If sensitive multi-tenant metadata exists, do not stuff it into an unencrypted JOSE header assuming JWE hides everything.

### Compression Side Channels

If plaintext containing **attacker-controlled data** near secrets is compressed before encryption, ciphertext length can leak correlations about secrets under certain threat models. Therefore:

- Do not enable `zip` merely to shrink token size without assessing length leakage.
- Avoid mixing secrets and attacker input in the same compression context.
- If size optimization is needed, **minimizing claims or switching to opaque tokens** is usually cleaner.
- Cap decompressed message size to prevent decompression bombs if the profile permits compression.

## 9. When to Choose Opaque Tokens Instead of JWE?

An **opaque access token** is typically a random string carrying no readable claims. The RS can query the AS via **RFC 7662 Token Introspection** or look up trusted state per contract.

~~~text
Client holds:
  access_token = "opaque_random_value"

Resource Server:
  POST /introspect token=<OPAQUE_ACCESS_TOKEN>
  AS (after RS authentication/authorization) returns active, aud, scope, sub...
~~~

### Example Introspection Response

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "client_id": "shop-web",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456600
}
~~~

**The Client only sees an opaque string, not claims.** However, an RS authorized to call introspection can still view the metadata returned by the AS; RS permissions must be scoped appropriately and avoid returning unnecessary data.

### Comparing Options

| Criterion | JWS Access Token | JWE/Nested JWT Access Token | Opaque Access Token |
|---|---|---|---|
| Are claims in the string readable by a token holder? | **Yes**, with standard JWS payload. | **No**, if properly encrypted and key is absent. | **No readable claims** from the random string. |
| Can RS verify offline? | Typically yes with public JWKS. | Possible if RS has the decryption key and required verification keys. | Typically requires introspection/lookup. |
| Key complexity | Signing key/JWKS. | Signing and encryption/recipient keys, plus key lifecycle. | Token state/introspection server and caller credentials. |
| Rapid revocation | Needs denylist/state or short TTL if offline. | **Similar** if RS decrypts/verifies offline. | Possible via introspection/state, subject to cache latency. |
| Token size | Usually shorter than equivalent JWE. | Usually longer due to encrypted key, IV, tag, and nested token. | Usually short, length by design. |
| Can a party holding the token replay it? | Yes if bearer and unblocked. | **Yes**, ciphertext is still a bearer credential. | **Yes**, opaque string is still a bearer credential. |

**If the sole goal is preventing the Client from reading claims**, an opaque token can be simpler than JWE when RS/AS already support introspection and the network/availability tradeoffs are acceptable.

## 10. Do Not Turn JWTs into a PII Warehouse

Even a JWE should not become storage for a full user profile:

~~~text
Access token only needs:
  iss, aud, sub, exp, minimal scope
  (and other claims per the access-token profile)

Not needed:
  list of 2,000 orders
  full billing address
  national ID numbers
  entire organizational RBAC/ACL policy
  refresh token or client secret nested inside claims
~~~

### Risks of Claims Containing Dynamic Data

Claims are captured at issuance time. Even when encrypted, a role/permission or tenancy claim can become **stale** before `exp` when a user's privileges change. The Resource Server must enforce current authorization policies, especially for sensitive operations.

### Design Pattern

~~~text
Access token:
  opaque subject
  single-API audience
  minimal scope
  short lifetime
  optional grant/version identifier

Resource Server:
  verify token
  check owner/tenant/object in backend
  query only necessary PII after authorization succeeds
~~~

This is the **data minimization + least privilege** strategy, which generally pays off even when **JWE is not used**.

## 11. Nested JWT: Sign First, Encrypt Second

If a party needs **both** to verify that a token was issued by a trusted issuer **and** to hide contents from non-recipients, the common architecture is:

1. AS/OP constructs claims per profile.
2. AS/OP creates a **JWS** using the **issuer's private signing key**.
3. AS/OP retrieves the **registered recipient's public encryption key**.
4. AS/OP builds a **JWE** containing the entire JWS as the plaintext to encrypt.
5. Recipient uses its private decryption key, checks the JWE tag, and recovers the **inner JWS**.
6. Recipient **verifies the JWS signature** using the trusted issuer's public signing key.
7. Recipient **validates token profile, issuer, audience, timestamps, nonce/scope**, and required rules.

### Diagram

~~~mermaid
sequenceDiagram
    participant AS as Authorization Server / OP
    participant Enc as JWE Encrypter
    participant C as Recipient Client / RS
    AS->>AS: Build minimal validated claims
    AS->>AS: Sign JWS with AS private signing key
    AS->>Enc: Inner compact JWS
    Enc->>Enc: Fetch recipient public encryption key from trusted registration
    Enc-->>C: Outer compact JWE, cty=JWT
    C->>C: Select trusted recipient private decryption key
    C->>C: Decrypt + verify JWE authentication tag
    C->>C: Verify inner JWS with trusted AS public signing key
    C->>C: Validate iss/aud/type/exp/nonce/scope as appropriate
    C-->>AS: Processing outcome (logical)
~~~

### Two Keys That Must Not Be Confused

| Layer | Who Owns the Private Key? | Where Is the Public Key Used? | What Is `kid` For? |
|---|---|---|---|
| **Inner JWS signing** | Issuer/AS/OP. | Recipient verifier fetches from trusted **issuer JWKS**. | Inner JWS header selects **AS signing key**. |
| **Outer JWE encryption** | Recipient holds the **private decryption key**. | Issuer retrieves from **recipient/client key registration**. | Outer JWE header selects **recipient encryption key**. |

**Why inner signature verification is mandatory:** if the recipient's public encryption key is published, **anyone with that public key can construct a cryptographically valid JWE** for the recipient. Successful decryption and tag verification **do not prove the AS issued that token**. The inner JWS must provide issuer authentication per contract.

### Headers and Structure

Inner JWS header:

~~~json
{
  "alg": "PS256",
  "kid": "as-signing-key-v5",
  "typ": "at+jwt"
}
~~~

Outer JWE protected header:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "orders-api-encryption-v2",
  "cty": "JWT"
}
~~~

`cty=JWT` indicates nested JWT content per JOSE convention, but **cannot substitute for actual format and signature checks**. If the profile requires signed + encrypted, a JWE plaintext containing only unsigned claims must be rejected.

### Ordering and Profile

JWS and JWE allow different compositions depending on protocol. **Sign then encrypt** is the commonly used model and is how OIDC describes encrypted ID tokens. Do not assume every application/JWT must nest in this order; follow the **actual profile/registration** and verify every required layer properly.

## 12. OIDC Encrypted ID Token

OpenID Connect can support **encrypted ID tokens** when the Relying Party registers appropriate algorithms. This is useful when the ID token contains user information that intermediaries should not read.

### Illustrative Registration Metadata

~~~json
{
  "client_id": "shop-web",
  "id_token_signed_response_alg": "PS256",
  "id_token_encrypted_response_alg": "RSA-OAEP-256",
  "id_token_encrypted_response_enc": "A256GCM",
  "jwks_uri": "https://shop.example.test/.well-known/jwks.json"
}
~~~

This is **illustrative Client registration metadata**, not a specific provider's response. Property names/values must follow OIDC Dynamic Client Registration and the active OP profile. The OP must never take a recipient `jwks_uri` from an **arbitrary callback query or JWT header** when sending sensitive tokens.

### Role of the Keys

~~~text
OP signs ID token:
  OP private signing key
  kid=op-signing-2026-11

OP encrypts signed ID token:
  Recipient public encryption key from shop-web's registration
  kid=shop-idtoken-decrypt-v2

shop-web receives JWE:
  Decrypt with shop-web's private key (v2)
  Verify inner signed JWT with OP trusted signing keys
  Validate iss, aud=shop-web, exp, iat, nonce/azp as applicable
~~~

### Do Not Use an ID Token as an Access Token

An ID token **confirms an authentication event for the RP**; it is not a bearer access credential for APIs. Even when properly encrypted and signed, the Orders Resource Server must **reject** an ID token with `aud=shop-web` when the API requires an access token with `aud=orders-api` and the matching profile.

### Impact on the Client

- The RP must maintain a protected private decryption key with adequate algorithm and key size.
- The OP must know the **correct Client's** public encryption key before issuing JWE.
- When the Client rotates its decryption key, it must pre-register the new key and coordinate key overlap/TTL so decryption capability is not lost.
- The application must **scrub plaintext ID tokens from logs/telemetry**, including post-decryption logs.
- Encrypting the ID token alone does not revoke OP SSO sessions, refresh tokens, or OAuth grants.

## 13. Encrypted OAuth Access Tokens

OAuth 2.0 **does not require access tokens to be JWT or JWE**. For an access token designed as an encrypted JWT for a specific Resource Server, AS and RS must share an **explicit contract**:

~~~text
AS:
  issue signed access JWT with profile-compliant iss/aud/scope/exp/type;
  wrap into JWE for orders-api's public key;
  deliver outer JWE ciphertext to Client.

Client:
  store and forward the token;
  cannot decrypt without the recipient private key;
  must still protect the token string because it is a bearer credential.

Orders API:
  receive JWE;
  use private decryption key to decrypt;
  verify inner JWS issuer/signature;
  validate aud=orders-api, type, exp, scope;
  authorize owner/tenant/object and revocation status if needed.
~~~

### Note on the JWT Access-Token Profile

If the system uses **RFC 9068 JWT Profile for OAuth 2.0 Access Tokens**, preserve the profile's rules for **signed JWT access tokens** when constructing the inner JWT. Wrapping it in a JWE must be defined by a **token format/nesting contract** supported by all participating parties; encryption must never be treated as an exemption to skip validating `typ`, `iss`, or `aud`.

### One Token for Multiple Resource Servers?

If a token must serve multiple RSs while encrypted for **one** recipient:

- Only the RS with the matching private key can decrypt it.
- A second RS cannot decrypt simply because it shares `scope` or `iss`.
- Sharing the **private decryption key across all RSs** can defeat recipient isolation.
- Consider **separate tokens per resource/audience**, or an opaque + introspection/token-exchange architecture as needed.
- JWE JSON Serialization can support multiple recipients, but **protocols/APIs must explicitly support that serialization**; do not assume OAuth bearer endpoints or Spring decoders understand that format.

**Separating tokens by audience/resource** usually creates clearer boundaries than "one JWE for every API" and reduces blast radius if one RS is compromised.

## 14. BFF: Is JWE Always Necessary?

In a **Backend for Frontend** architecture, the browser usually holds only an **opaque `HttpOnly` session cookie** while access/refresh tokens are stored at the BFF:

~~~text
Browser:
  __Host-shop_session=<RANDOM_SESSION_ID>

BFF:
  access token for orders-api
  user/client refresh token
  backend-protected client credentials

AS / Orders API:
  use OAuth tokens per profile
~~~

If the BFF and Orders API reside in the same trust domain, token claims contain only minimal information, and all connections are protected by TLS, **JWE may not add benefits commensurate with its complexity**. If tokens pass through an intermediary **not permitted to read claims** or policy requires end-to-end confidentiality to Orders, JWE or opaque tokens may be warranted.

### Two Separate Objectives

| Objective | Commonly Preferred Control |
|---|---|
| Prevent browser JavaScript from reading OAuth tokens | BFF + server token storage + `HttpOnly` session cookie. |
| Prevent gateway/Client holding the token from reading claims | Opaque token or JWE for a designated recipient. |
| Prevent attacker from replaying session cookie | Protected session ID, Secure/SameSite/CSRF, server invalidation, TLS, and monitoring. |
| Prevent attacker from replaying stolen access token | Sender binding (DPoP/mTLS), TTL, revocation/RS checks, secret hygiene. |

**JWE does not replace session/cookie security**, nor does it justify storing refresh tokens directly in JavaScript on the excuse that they are "encrypted."

## 15. Encryption Does Not Stop an Access Token from Being Bearer

An access token may be a long **JWE ciphertext**:

~~~http
GET /orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <ENCRYPTED_ACCESS_TOKEN>
~~~

The Resource Server will **decrypt and verify the token**. Yet if an attacker copies the raw `<ENCRYPTED_ACCESS_TOKEN>` string, the attacker does not need to know the plaintext to **re-present** the token to the same endpoint.

### Replay Before and After Token Theft

~~~mermaid
sequenceDiagram
    participant C as Legitimate Client
    participant X as Attacker with ciphertext copy
    participant RS as Resource Server
    C->>RS: Bearer JWE access token
    RS->>RS: Decrypt + verify; authorize
    RS-->>C: 200 if permitted
    X->>RS: Replay raw Bearer JWE string
    RS->>RS: Same token can still decrypt/verify
    RS-->>X: May be served without sender binding/revocation
    Note over X,RS: Claims do not need to be known to replay a bearer token
~~~

### Controls to Reduce Replay

1. Keep tokens out of logs, URLs, crash dumps, browser history, telemetry, and untrusted sources.
2. **Short access token TTL**, with refresh tokens protected separately.
3. **Narrow audience/scope/resource** as appropriate.
4. **DPoP-bound tokens (RFC 9449)** or **mTLS certificate-bound tokens (RFC 8705)** when required by the threat model and supported by participants.
5. **Revocation state/introspection/denylist** if tokens must be cut off before `exp`.
6. **Object-level authorization** must still verify principal, tenant, and requested record.

**Never claim "JWE prevents replay."** The AEAD tag prevents ciphertext tampering, **not replaying the valid ciphertext itself**.

## 16. Refresh Tokens Should Be Stored Secretly, Not Stuffed into JWE Access Tokens

A **refresh token** allows a Client to obtain new access tokens at the token endpoint. In many systems it is a random opaque credential managed by the AS; in some implementations it may carry internal structure or be encrypted by the AS.

### Rules

- Do not send refresh tokens to Resource Servers.
- Do not embed a refresh token inside an access token or ID token as a claim for transport convenience.
- Do not place refresh tokens in URLs, browser logs, HTML, analytics, or HTTP request tracing.
- Confidential Clients/BFFs keep refresh tokens in protected server-side storage with encryption at rest/ACLs and policy-driven rotation.
- Native/public Clients need refresh token rotation or sender constraining per profile/BCP, along with appropriate secure storage.
- **Revoke the refresh token/token family** when the user disconnects or reuse is detected per policy.
- Even if a refresh token is **internally encrypted** by the AS, the Client must treat the entire ciphertext string as a **usable secret**.

### Distinguishing "Encrypting Refresh Token Contents" from "Protecting Refresh Tokens"

~~~text
AS issues opaque/random R, stores hash/verifier server-side:
  Client cannot read claims because the string contains no claims.
  If an attacker obtains R, they can still attempt exchange per binding/policy.

AS issues self-contained encrypted R:
  Client cannot read R's payload without the decryption key.
  If an attacker obtains R, they can still attempt exchange at the AS.
~~~

Therefore, confidentiality **does not replace** Client binding, replay/reuse detection, and revocation. When verifying token types at the AS, **do not rely on a five-part string shape to assume every JWE is an access token**.

## 17. Recipient Trust: Who Is Allowed to Hold the Decryption Key?

JWE achieves confidentiality only if the **private decryption key is not held by parties that are not supposed to read the contents**.

### Key Ownership

| Key | Owner | Can Be Public? | Usage |
|---|---|---|---|
| AS JWS signing **private** key | AS/KMS/HSM. | No. | Sign tokens. |
| AS JWS signing **public** JWK | Trusted issuer JWKS. | Yes. | RP/RS verify signature. |
| Recipient JWE encryption **public** key | Client/RS, registered with AS. | Yes if profile allows. | AS encrypts for recipient. |
| Recipient JWE decryption **private** key | Recipient/keystore/HSM. | **No.** | Recipient decrypts token. |
| Symmetric JWE direct key | Parties authorized to share the secret. | **No.** | Content encryption/key management per profile. |

### Trust Mistake Example

~~~text
API Gateway must not read Orders claims.

Wrong:
  AS encrypts JWE to Gateway's public key.
  Gateway decrypts and forwards plaintext JWT to Orders API.

Correct for end-to-end confidentiality goal:
  AS encrypts JWE to Orders API's public key.
  Gateway only forwards ciphertext if architecture allows.
  Orders holds the private key, decrypts, and verifies per profile.
~~~

The "correct" model applies only if **Orders is indeed a recipient capable of decrypting** and the system does not designate the gateway as a trusted security enforcement point that needs to inspect claims. If the Gateway must enforce scope/audience, you need a **deliberate alternative architecture**, not indiscriminate private-key sharing.

### Do Not Choose Recipients via Untrusted Requests

The AS must not accept an arbitrary `recipient_jwks_uri` from a browser/callback/token request and encrypt an ID token containing PII to an attacker's public key. Public encryption keys must come from **verified registration/metadata and policy** for the exact Client/RS.

## 18. Managing `kid` and Key Rotation for JWE

A JWE protected header may contain:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "orders-decrypt-v3"
}
~~~

`kid` hints at selecting the **recipient key version**; it is not proof of token origin. When rotating:

~~~mermaid
flowchart TD
    A["Recipient generates decryption key pair B"] --> B["Register/publish trusted public encryption key B"]
    B --> C["Issuer learns B and is authorized to use B"]
    C --> D["Issuer encrypts new JWEs with B, kid=B"]
    D --> E["Recipient keeps private A + B during required overlap"]
    E --> F["Tokens encrypted for A expire/are revoked"]
    F --> G["Retire/delete private A per key policy"]
~~~

### Rotation Is Harder Than Rotating Signing Keys Alone

If **an old private decryption key is lost**, still-valid JWEs encrypted for that old key may become **undecryptable**. With signing key rotation, verifiers only need the old public key during overlap; with JWE, the recipient needs the **old private decryption key** for as long as old data/tokens must be processed (unless reissuance is an option).

### Planned vs Compromised Key

| Case | Approach |
|---|---|
| **Planned rotation** | Pre-register public B, issuer switches encryption to B, retain private A for a bounded window for old tokens, retire after TTL/retention. |
| **Private decryption key A compromised** | Stop encrypting to A, rotate to B, assess old JWEs whose contents were exposed, revoke/reissue tokens/grants, and distrust private A per threat model. |
| **Complete loss of private A** | Cannot decrypt remaining stored JWE A tokens; need token reissuance/session recovery plan, never disable tag validation. |
| **Colliding `kid` A/B** | Never pick keys arbitrarily; each key material version must have a distinct ID, namespaced by recipient/profile. |

**A key leak can compromise the confidentiality of previously captured ciphertexts**: if an attacker collected JWEs and later obtains the private decryption key, they can decrypt the corresponding historical records depending on algorithm/key agreement. Do not claim every RSA-OAEP JWE provides forward secrecy like a TLS 1.3 session.

## 19. Confidentiality Across Trust Domains and Multi-Tenant Systems

Suppose a platform serves:

~~~text
Tenant A:
  RS = orders-tenant-a
  JWE recipient key = encrypt-A

Tenant B:
  RS = orders-tenant-b
  JWE recipient key = encrypt-B
~~~

If the AS encrypts a Tenant A token for key B because a key cache lacks tenant/client/audience scoping, it can **leak claims to an unauthorized recipient**. Encryption key selection must be bound to **trusted recipient registration, audience/resource, and tenant/trust boundary**, not a generic `kid` alone.

### Invariants

1. **Recipient ID and public encryption key** come from trusted registration.
2. **AS issuer ID** and signing key come from a separate AS key registry.
3. **`kid`** in the outer JWE is resolved within the right recipient key set; inner JWS `kid` within the right issuer signing key set.
4. **`aud`** of the inner JWT must target the exact Resource Server/Client.
5. One key shared across multiple tenants is acceptable only when an **approved shared trust boundary** exists with accepted cross-tenant exposure risk.
6. Tenant claims do not replace **data-source authorization**.
7. Never treat "successfully decrypted" as proof that the request is allowed to read that tenant's data.

### Multiple Recipients

If a JWE needs multiple recipients, do not assume multiple `kid` values can be concatenated into a JWE Compact. **JWE JSON Serialization** supports representing multiple recipients per JOSE, provided receiving parties support that exact format/profile. For OAuth access tokens, simplification typically comes from **per-audience/per-recipient tokens** or opaque tokens/introspection.

## 20. Encrypt-Then-Store Differs from the JWE Token Format

**Encrypting tokens in a database** can use envelope encryption/AES-GCM/secret manager at the storage layer even when the external token is JWS or opaque:

~~~text
BFF receives refresh token R:
  token type = opaque
  cleartext R exists only transiently in a trusted process
  KMS encrypts/data key protects R stored in the database

When refresh is needed:
  BFF is authorized to decrypt that specific record R
  calls token endpoint over TLS
  clears plaintext references to the extent the runtime permits
~~~

That is **encryption at rest**, and does not turn R into a **JWE** wire format.

### Two Encryption Layers Can Coexist

| Layer | Encrypted Object | Who Decrypts? |
|---|---|---|
| **JWE** | Contents of a self-contained token exchanged between systems. | Designated recipient per JOSE key/profile. |
| **Database envelope encryption** | Bytes of a token/record stored in the database. | Backend authorized for the KMS/data key. |

Even when a token is a JWE ciphertext, **never treat it as harmless if leaked**: the ciphertext can still act as a bearer credential. You may continue to encrypt **the token string itself in storage** to reduce credential leakage from database backups per threat model.

### Operational Storage Hygiene

- Separate KMS keys for token storage from JWE recipient decryption keys when roles differ.
- Storage key rotation and data re-encryption need not synchronize with JOSE `kid`/token rotation.
- Restrict IAM/ACLs for token tables, telemetry, backups, and KMS keys.
- Never use encryption at rest as an excuse to log plaintext refresh/access tokens.
- Maintain deletion/retention plans, incident response, and auditing for unauthorized token store access.

## 21. Java/Nimbus JOSE: Sign Access JWT Then Encrypt into JWE

This example illustrates an **issuer (AS)** issuing a **nested access JWT** for Orders API:

- **Inner JWS** signed with the AS's RSA private signing key using `PS256`.
- **Outer JWE** encrypted with Orders' RSA public encryption key using `RSA-OAEP-256` and `A256GCM`.
- The two key pairs are **distinct**, serving two different roles.
- Keys are supplied via **trusted KMS/keystore/registration**; never generate keys transiently per request or hardcode private keys.

### Illustrative Code with Nimbus JOSE + JWT

~~~java
import com.nimbusds.jose.EncryptionMethod;
import com.nimbusds.jose.JOSEObjectType;
import com.nimbusds.jose.JWEAlgorithm;
import com.nimbusds.jose.JWEHeader;
import com.nimbusds.jose.JWEObject;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.Payload;
import com.nimbusds.jose.crypto.RSAEncrypter;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.util.Date;
import java.util.List;

final class EncryptedAccessTokenIssuer {
    private final RSAPrivateKey trustedAsSigningPrivateKey;
    private final RSAPublicKey registeredOrdersEncryptionPublicKey;

    EncryptedAccessTokenIssuer(
            RSAPrivateKey trustedAsSigningPrivateKey,
            RSAPublicKey registeredOrdersEncryptionPublicKey) {
        this.trustedAsSigningPrivateKey = trustedAsSigningPrivateKey;
        this.registeredOrdersEncryptionPublicKey =
                registeredOrdersEncryptionPublicKey;
    }

    String issueExample(String subject) throws Exception {
        Date now = new Date();
        Date expiresAt = new Date(now.getTime() + 5 * 60_000L);

        // Real claims must be built by the AS from trusted grant/client policy.
        JWTClaimsSet claims = new JWTClaimsSet.Builder()
                .issuer("https://auth.example.test")
                .subject(subject)
                .audience(List.of("orders-api"))
                .issueTime(now)
                .expirationTime(expiresAt)
                .claim("client_id", "shop-web")
                .claim("scope", "orders:read")
                .build();

        SignedJWT signed = new SignedJWT(
                new JWSHeader.Builder(JWSAlgorithm.PS256)
                        .type(new JOSEObjectType("at+jwt"))
                        .keyID("as-signing-v5")
                        .build(),
                claims);
        signed.sign(new RSASSASigner(trustedAsSigningPrivateKey));

        JWEObject encrypted = new JWEObject(
                new JWEHeader.Builder(
                        JWEAlgorithm.RSA_OAEP_256,
                        EncryptionMethod.A256GCM)
                        .keyID("orders-encryption-v2")
                        .contentType("JWT")
                        .build(),
                new Payload(signed.serialize()));

        encrypted.encrypt(
                new RSAEncrypter(registeredOrdersEncryptionPublicKey));
        return encrypted.serialize();
    }
}
~~~

### Points Not to Copy Verbatim to Production

1. The example does not perform full **OAuth token issuance/authorization grant validation**, consent, refresh-token rules, revocation, client binding, or tenant policy.
2. `subject` in the code is illustrative only; **never** take subject/role/scope from a Client request and sign it unchecked.
3. IDs `as-signing-v5` and `orders-encryption-v2` must map to **exact key versions in a trusted registry**, never user-supplied strings.
4. The AS's RSA private key and Orders' public encryption key must be managed/verified appropriately; **never** let a recipient pick an arbitrary public key URL.
5. Never pass `signed.serialize()` to logs; `signed` holds an **inner JWS with readable claims** in AS memory.
6. The example uses Nimbus APIs in standard JOSE library style; exact version/dependencies must be tested. HSM signing/CEK management may require different signer/encrypter implementations.
7. Choosing `PS256` and `RSA-OAEP-256/A256GCM` is just **one controlled configuration**, not a guarantee that every AS/RS supports it by default.
8. If applying RFC 9068, ensure **all required claims and the token-type profile** are issued; do not treat the demo snippet as a full RFC implementation.

### Why Not Just JWE the Claims?

With a public encryption key, an attacker can also produce a JWE ciphertext for Orders if they know the public key. **The inner JWS signature** binds the contents to the AS/private signing key after decryption. That is why the example **does not skip the signing step**.

## 22. Java/Nimbus JOSE: Decrypt Then Verify Inner JWS

The Resource Server receives ciphertext and must **fail closed** if the algorithm, key, authentication tag, or signature is invalid. In practice, use a library + trusted key resolver and complete claim/token-type validators.

### Fixed-Algorithm Example with Trusted Keys

~~~java
import com.nimbusds.jose.EncryptionMethod;
import com.nimbusds.jose.JOSEException;
import com.nimbusds.jose.JOSEObjectType;
import com.nimbusds.jose.JWEAlgorithm;
import com.nimbusds.jose.JWEObject;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.crypto.RSADecrypter;
import com.nimbusds.jose.crypto.RSASSAVerifier;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.text.ParseException;
import java.time.Clock;
import java.util.Date;

final class OrdersEncryptedAccessTokenValidator {
    private static final String TRUSTED_ISSUER =
            "https://auth.example.test";
    private static final String REQUIRED_AUDIENCE = "orders-api";

    private final RSAPrivateKey ordersRecipientPrivateKey;
    private final RSAPublicKey asTrustedSigningPublicKey;
    private final Clock clock;

    OrdersEncryptedAccessTokenValidator(
            RSAPrivateKey ordersRecipientPrivateKey,
            RSAPublicKey asTrustedSigningPublicKey,
            Clock clock) {
        this.ordersRecipientPrivateKey = ordersRecipientPrivateKey;
        this.asTrustedSigningPublicKey = asTrustedSigningPublicKey;
        this.clock = clock;
    }

    JWTClaimsSet decryptAndVerify(String compactJwe)
            throws ParseException, JOSEException {

        // Token length/format limits, trusted issuer and key selection
        // should be configured upstream in a production implementation.
        JWEObject outer = JWEObject.parse(compactJwe);
        if (!JWEAlgorithm.RSA_OAEP_256.equals(
                    outer.getHeader().getAlgorithm())
                || !EncryptionMethod.A256GCM.equals(
                    outer.getHeader().getEncryptionMethod())
                || !"orders-encryption-v2".equals(
                    outer.getHeader().getKeyID())
                || !"JWT".equals(
                    outer.getHeader().getContentType())) {
            throw new SecurityException("Rejected token format");
        }

        // Never release plaintext or claims if decrypt/tag check fails.
        outer.decrypt(new RSADecrypter(ordersRecipientPrivateKey));
        SignedJWT inner = SignedJWT.parse(outer.getPayload().toString());
        if (!JWSAlgorithm.PS256.equals(inner.getHeader().getAlgorithm())
                || !new JOSEObjectType("at+jwt")
                        .equals(inner.getHeader().getType())
                || !"as-signing-v5".equals(inner.getHeader().getKeyID())
                || !inner.verify(
                        new RSASSAVerifier(asTrustedSigningPublicKey))) {
            throw new SecurityException("Rejected token signature");
        }

        JWTClaimsSet claims = inner.getJWTClaimsSet();
        Date now = Date.from(clock.instant());
        if (!TRUSTED_ISSUER.equals(claims.getIssuer())
                || !claims.getAudience().contains(REQUIRED_AUDIENCE)
                || claims.getExpirationTime() == null
                || !claims.getExpirationTime().after(now)
                || (claims.getNotBeforeTime() != null
                    && claims.getNotBeforeTime().after(now))) {
            throw new SecurityException("Rejected access token claims");
        }
        return claims;
    }
}
~~~

### Mandatory Warnings for the Example

This is an **educational example with two fixed trusted keys**; it is not a complete JWT validator to use as-is in production:

- Production needs **resolvers** for trusted recipient `kid` and issuer signing `kid`, with rotation/cache/algorithm pinning and ambiguity protection.
- Needs **issuer, audience, token type, expiration, `nbf`, `iat`, `jti`, Client binding, scope, tenant, revocation state, and sender proof** per profile; the code illustrates only a subset.
- Clock skew should be set by policy. The sample uses current time without adding/subtracting leeway; do not apply mechanically to every system.
- Needs handling for null claims, malformed tokens, max token size, parsing depth, exception classification, and memory/CPU budgets.
- If signed per **RFC 9068 JWT access token**, enforce the profile's required claims/validators and reject wrong-type nested JWTs, not just `typ`.
- Decrypted JWS tokens may still contain PII; **never log raw plaintext/JWS/claims**.
- If the access token is DPoP-/mTLS-bound, verifying the inner JWS does not prove the caller holds the corresponding key.
- If the application does not need to process claims, do not call decrypt merely to "debug" or expose plaintext tokens to users.

### Preventing Decryption/Oracle Leaks

Do not return errors to the Client like:

~~~text
400 "RSA private key mismatch"
400 "AES-GCM tag invalid"
400 "Inner JWS valid but user email=alice@example.test"
400 "Valid user exists but scope missing"
~~~

This is **information disclosure**. The Resource Server should return a uniform authentication failure response matching the profile on the public surface, while **server-side logs** record only secret-free reason codes alongside metrics/alerts. Do not introduce timing/oracle leaks through hand-rolled decryption branches.

## 23. Spring Security: Do Not Mistake a Standard JwtDecoder for JWE

Spring Security Resource Server configured with:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

typically handles **JWT/JWS signature verification** and does not automatically **decrypt JWE**, select recipient private keys, and verify nested JWS across the full profile. If the AS switches access tokens from JWS to JWE, the Client/RS **must have an explicit design**; merely changing issuer metadata or declaring JWKS does not turn the decoder into a JWE processor.

### Valid Wrapper Architecture

~~~mermaid
flowchart TD
    A["HTTP Authorization: Bearer JWE"] --> B["Custom trusted JWE processor"]
    B --> C{"JWE alg/enc/kid and auth tag valid?"}
    C -- No --> X["Reject authentication"]
    C -- Yes --> D["Inner compact JWS"]
    D --> E["Trusted Spring JWT decoder / JOSE verifier"]
    E --> F{"Inner signature + typ/iss/aud/exp/claims valid?"}
    F -- No --> X
    F -- Yes --> G["Scope/authority mapping + method authorization"]
    G --> H{"Owner/tenant/object permission valid?"}
    H -- No --> X
    H -- Yes --> I["Permit request"]
~~~

A custom adapter can pass a safely decrypted **inner JWS** through a `JwtDecoder` that validates issuer/JWKS/audience and returns a `Jwt` object. In production, ensure the adapter actually sits on the **authentication path of every API endpoint**, configure the SecurityFilterChain properly, and verify no filter chain accepts raw JWE as a normal signed JWT or bypasses signatures.

### Interface Sketch

~~~java
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;

// Pseudointerface: not a complete @Bean/SecurityFilterChain.
final class EncryptedJwtDecoderAdapter implements JwtDecoder {
    private final JwtDecoder trustedInnerJwtDecoder;
    private final TrustedJweProcessor jweProcessor;

    EncryptedJwtDecoderAdapter(
            JwtDecoder trustedInnerJwtDecoder,
            TrustedJweProcessor jweProcessor) {
        this.trustedInnerJwtDecoder = trustedInnerJwtDecoder;
        this.jweProcessor = jweProcessor;
    }

    @Override
    public Jwt decode(String encryptedAccessToken) {
        String signedInnerJwt =
                jweProcessor.decryptAndRequireSignedInnerJwt(
                        encryptedAccessToken);
        return trustedInnerJwtDecoder.decode(signedInnerJwt);
    }
}
~~~

`TrustedJweProcessor` is an **unimplemented conceptual interface**; this is **not a runnable copy-paste snippet**. It must pin `alg`/`enc`/recipient keys, verify the tag, bound inputs, and reject invalid nesting. `trustedInnerJwtDecoder` must pin the trusted issuer, key source/algorithm, audience, type, expiry, and claims; the application still needs scope/tenant/owner authorization. If using Spring OAuth2 Client or OIDC login, **encrypted ID token support** has separate integration with OP/Client registration and libraries; do not substitute this resource-server adapter for the full OIDC Client stack.

### When You Want to Avoid a Custom Cryptography Pipeline

Consider **opaque access tokens + introspection** or a token format officially supported by Spring/RS. Simplicity in crypto parsing, cache/key lifecycle, and operations is a valid security criterion, not a "lack of modernity."

## 24. Decryption Oracles and Encryption Implementation Flaws

A **decryption oracle** occurs when a system inadvertently leaks information through its responses or processing timing when receiving attacker-modified ciphertexts. Classic examples include RSA PKCS#1 v1.5 padding oracles, AES-CBC padding/error oracles, or overly granular branching before tag verification.

### Defenses

1. **Support only `alg`/`enc` registered by profile/recipient**; never downgrade from RSA-OAEP to RSA1_5 based on the header.
2. Prefer a maintained JOSE library with **AEAD/tag validation** and proper error handling.
3. Never decrypt/parse/use plaintext if the **authentication tag or mandatory cryptographic checks have not passed**.
4. Use only **trusted recipient private keys**; never derive local filesystem/KMS key names directly from a user-supplied `kid`.
5. **Bound token size**, recipient count, JSON nesting, compression/decompression size, and CPU.
6. **Do not expose granular reasons** about padding/tag/key in HTTP errors to unauthorized callers.
7. Protect with **rate limiting and anomaly detection** against bursts of invalid ciphertexts.
8. Define behavior when KMS/HSM is unavailable: **fail closed** per security policy, never return unverified claims.
9. Test invalid tags, truncated IVs, wrong keys, altered headers, unsupported alg/enc, and malformed nested JWTs.

### The JWE AEAD Tag Is Necessary but Not Sufficient

~~~text
Attacker flips one bit of ciphertext:
  AES-GCM tag verification -> must fail.

Attacker replays stolen valid ciphertext verbatim:
  Tag remains valid; token may still be accepted if bearer.

Attacker encrypts a new JWE using recipient public key:
  Tag may be valid, but trusted issuer's inner JWS is absent.
  -> Must reject because source authentication is invalid.
~~~

Do not collapse these three cases into a single statement that "JWE is always secure."

## 25. Algorithm Agility and Untrusted JOSE Headers

### Illustrative Allowlist

~~~yaml
# Pseudoconfig for security architecture, NOT a Spring schema.
token_profile: orders-encrypted-access-token
trusted_issuer: https://auth.example.test
required_audience: orders-api
required_inner_type: at+jwt
outer_jwe:
  accepted_key_management_algorithms: [RSA-OAEP-256]
  accepted_content_encryption_algorithms: [A256GCM]
  recipient_key_store: orders-protected-keystore
inner_jws:
  accepted_signature_algorithms: [PS256]
  signing_key_source: trusted-issuer-jwks
require_nested_signed_jwt: true
~~~

**Every line is a policy model, not an active configuration just by placing it in `application.yml`.** It must be enforced by the JWE/JWS/RS security filter library. And the policy **must match actual registration/capabilities**, without arbitrarily enabling new algorithms.

### Fallbacks That Must Be Forbidden

| Event | Dangerous Fallback | Correct Behavior |
|---|---|---|
| Cannot decrypt with key matching `kid` | Try every other tenant's private key. | Look up only the right recipient/policy; reject if insufficient. |
| JWE `alg=RSA1_5` | Enable RSA1_5 to avoid errors. | Reject if outside allowlist; perform controlled migration. |
| Unsupported JWE `enc` | Skip tag or parse ciphertext as Base64. | Reject token; never permit unverified claims. |
| Inner JWS `alg=none` | "Outer JWE already protected it." | Reject when profile requires signed inner JWT. |
| Wrong inner JWS issuer | Use `iss` in inner token to look up another issuer. | Trusted issuer only, exact claims validation. |
| Unknown header `jku`/`x5u` | Fetch attacker public key via URL. | Never trust URLs/headers outside policy. |
| Gateway cannot decrypt JWE | Pass through to API unauthenticated. | Fail closed or choose another approved architecture. |
| Resource Server sees another Client's JWE | Share private decryption key cross-client. | Match recipient/audience; use token exchange/opaque if needed. |

### Key Confusion in Nested JWTs

Outer JWE `kid` selects the decryption key at the **Resource Server/Client recipient**; inner JWS `kid` selects the public signing key in the **issuer JWKS**. They must not share an unnamespaced `keysByKid` map. Ideally:

~~~text
recipientDecryptionKeys[(recipient_id, enc_alg, kid)]
trustedIssuerSigningKeys[(issuer, token_profile, sig_alg, kid)]
~~~

**There is no rule that "outer kid matching inner kid makes the token more trustworthy."** Matching key names across two domains is not security evidence either.

## 26. Revocation, Expiry, and Incident Response for Encrypted Tokens

A JWE access token has the same **token lifecycle** as other access tokens: it is issued, stored/transmitted, validated, expired, or revoked via supported mechanisms. **Payload encryption does not create revocation state.**

### Cases

| Incident | Primary Control | Key Point to Remember |
|---|---|---|
| **Bearer JWE copied** | Revoke access/refresh/grant per AS policy; RS denylist/introspection/TTL; lock sender proof if applicable. | Attacker can replay without decrypting. |
| **Recipient private decryption key compromised** | Rotate recipient key, stop issuing ciphertexts for old key, assess historical JWEs, and constrain recipient trust. | Previously captured token ciphertexts may be decrypted. |
| **Issuer private signing key compromised** | Stop signer, rotate signing key, invalidate JWKS caches/trust, assess forged tokens issued. | JWE does not prevent an attacker from forging inner JWSs if they have the signing key. |
| **Refresh token compromised** | Revoke token family/grant per policy, audit reuse/new token issuance. | Encrypting access tokens does not protect a leaked refresh token. |
| **HSM/KMS key inaccessible** | Availability/fail-closed procedure and governed recovery. | Never drop decryption/tag/signature checks to keep returning API 200s. |

### 200 OK Does Not Mean the JWT Is Dead at Every RS

If a Client sends an **RFC 7009 revocation** and the AS returns 200, you cannot assume every offline RS knows the corresponding JWE token was revoked. With **self-contained encrypted JWTs**, an RS can decrypt+verify offline until `exp` unless revocation state is checked. Measure **RS propagation latency** or design denylist/state checks when early cutoff is needed.

### Revoking One User's Access Does Not Mean Rotating the JWE Recipient Key

A JWE recipient key may decrypt millions of tokens across many users. When a user logs out/disconnects, act on that user's **session/token/grant**; do not pull an API-wide recipient private key unless a key incident occurred. Conversely, a **compromised recipient key** is broader than a single user and may require reissuing/re-encrypting many tokens.

### Runbook for Plaintext Claims Exposure

1. Identify the leak source: JWS payload, logs, decoded tokens, application APM, backups, data leak, or key compromise.
2. Classify sensitive claims and **which parties saw them**, including Client/gateway, not just external attackers.
3. If only JWS claims were logged, fix **data minimization/log redaction**; JWE can be an additional control but does not replace log hygiene.
4. If an unexpired bearer credential leaked, trigger appropriate **revocation/RS policy**.
5. If a private decryption key leaked, rotate and assess **historically stored ciphertexts**; protect key backup/retention plans.
6. If a signing private key leaked, act at the **issuer trust/JWS verification layer**, not just by changing JWE `kid`.
7. Audit at metadata level, avoiding re-exposing secrets during investigation.

## 27. Operational Observability and Meaningful Metrics

Do not log plaintext tokens just to debug JWE failures. Systems can measure using **classified error codes and non-sensitive identifiers**:

~~~json
{
  "event": "token.validation",
  "profile": "orders-encrypted-access-token",
  "trusted_issuer": "https://auth.example.test",
  "recipient_key_version": "orders-encryption-v2",
  "outer_alg": "RSA-OAEP-256",
  "outer_enc": "A256GCM",
  "inner_sig_alg": "PS256",
  "result": "rejected",
  "reason": "invalid_audience",
  "correlation_id": "token-check-42"
}
~~~

This is a **sample audit record**. Fields `outer_alg`, `outer_enc`, and `kid` from an unverified token are **claimed values** only until cryptographic verification finishes; escape/bound/normalize them so attackers cannot inject arbitrary strings as metric labels. `recipient_key_version` must be recorded only after the server resolves the key version from a trusted registry.

### Useful Metrics

| Metric | Meaning | Caution |
|---|---|---|
| **JWE decrypt success/failure by recipient key version** | Detects wrong keys, unsynchronized rotation, malformed ciphertexts. | Never log ciphertext or private key. |
| **Invalid AEAD tag count** | Detects tampering/probing or transport corruption. | Do not expose detailed tag failure reasons to callers. |
| **Inner JWS signature rejection** | Wrong trusted issuer/signing key or forged token. | Never fall back to unsigned. |
| **Unsupported `alg`/`enc` count** | Protocol drift or attacker downgrade attempts. | Do not add legacy algorithms indiscriminately. |
| **Plaintext claims access audit** | Who is authorized to decrypt tokens? | Restrict access; do not log excess claim values. |
| **KMS/HSM decrypt latency/error** | Dependency availability and capacity. | Never fail open. |
| **Token length / request rejection** | Oversized JWE hitting HTTP/proxy limits and DoS. | Do not let huge tokens exhaust memory. |
| **Recipient key retirement coverage** | Are any RSs/Clients still needing the old private key? | Do not destroy old keys prematurely during planned rotation. |
| **AS issuance by token profile/recipient key** | Is any issuer still emitting ciphertexts for a retired key? | Do not confuse aliases with immutable versions. |
| **RS authorization denied after decrypt** | Token crypto valid, but missing aud/scope/owner/tenant. | Expected control enforcement, not an encryption bug. |

### Why "100% JWE Decrypt Success" Is Insufficient

If a verifier only decrypts and skips verifying inner JWS/issuer/audience, an attacker can build a **new JWE with the recipient public key** containing self-asserted claims, and decrypt-success metrics still look green. Therefore you need **separate signature, claims, token-type, and authorization metrics**.

## 28. Confidentiality and Token Encryption Test Matrix

Assume trusted AS `https://auth.example.test` issues a nested JWT access token for `orders-api`: inner JWS `PS256` with AS signing key, outer JWE `RSA-OAEP-256` / `A256GCM` with Orders' public recipient key. The Client holds the token string and calls Orders over HTTPS. All tests must use **test keys, test accounts, and fixture data**, never real tokens/PII.

| # | Test Scenario | Expected Result | Significance |
|---|---|---|---|
| 1 | Signed-only JWS access token Base64URL-decoded | Payload is visible; signature still requires verification. | JWS does not keep claims confidential. |
| 2 | Valid JWE inspected with Base64URL decoder | Only header metadata/ciphertext visible; inner claims unreadable without key. | JWE confidentiality. |
| 3 | Valid JWE with right recipient key and valid inner signature | Decrypt, verify, validate claims, then check permissions. | Standard flow. |
| 4 | JWE encrypted for another Client; Orders lacks private key | Reject; do not try other tenants' keys. | Recipient isolation. |
| 5 | JWE header declares `alg` outside allowlist | Reject before/during policy parse; no downgrade. | Algorithm pinning. |
| 6 | JWE header declares `enc` outside allowlist | Reject; do not attempt unauthenticated decryption. | Content encryption policy. |
| 7 | JWE `RSA1_5` when policy allows only `RSA-OAEP-256` | Reject. | Legacy algorithm protection. |
| 8 | JWE `kid` matches, but ciphertext was built for a different key | Decrypt/tag fails; reject. | Key material binding. |
| 9 | JWE header `kid` does not exist | Do not try all private keys; reject per policy. | Unknown key selection. |
| 10 | JWE recipient `kid` collides with tenant B | Do not fetch tenant B's key for a tenant A request. | Multi-tenant isolation. |
| 11 | Attacker flips one bit of ciphertext | Tag verification failure. | Tamper detection. |
| 12 | Attacker modifies JWE protected header `alg`/`kid` | Fails policy/tag validation. | Protected header integrity. |
| 13 | Attacker modifies/strips JWE authentication tag | Reject; emit no plaintext. | Mandatory AEAD tag. |
| 14 | JWE IV missing or malformed | Reject; do not substitute a fixed IV. | Nonce/format validation. |
| 15 | Encrypt two messages with intentionally reused GCM IV/key in test | Test catches design violation; never used in production. | AEAD nonce safety. |
| 16 | JWE plaintext is merely unsigned JSON claims | Reject if profile requires signed inner JWT. | Source authentication. |
| 17 | Attacker uses Orders public key to build JWE with self-signed inner JWS | Reject inner JWS signature. | Public-key encryptability. |
| 18 | Outer JWE decrypts cleanly, inner JWS `alg=none` | Reject. | Nested JWT signature. |
| 19 | Outer JWE decrypts cleanly, inner JWS signed by a different issuer | Reject per trusted issuer/signing keys. | Issuer trust. |
| 20 | Inner JWS signature valid, but `iss` is wrong | Reject. | Issuer claims validation. |
| 21 | Inner JWS has `aud=billing-api` sent to Orders | Reject. | Audience validation. |
| 22 | ID token `aud=shop-web` wrapped in JWE and sent to Orders | Reject due to token purpose/audience. | Cross-JWT confusion. |
| 23 | Inner JWT past `exp` despite valid decrypt/signature | Reject. | Expiry. |
| 24 | Inner JWT has `nbf` in the future | Reject per clock-skew policy. | Time validation. |
| 25 | JWT has valid issuer/audience, but lacks `orders:read` | Deny read operation. | Scope enforcement. |
| 26 | JWT has valid scope, but order belongs to tenant B | Reject unless explicit cross-tenant permission exists. | Object authorization. |
| 27 | Stolen JWE replayed verbatim | Demonstrates bearer replay still possible unless sender-bound. | Confidentiality != PoP. |
| 28 | Unexpired encrypted access token after refresh token revocation | Test RS revocation state/TTL; do not assume instant death. | Revocation semantics. |
| 29 | Opaque token without JWS header sent to JWE decoder | Reject or route per trusted token-profile contract. | Format separation. |
| 30 | Opaque token introspection returns `active=false` | RS rejects. | Opaque revocation. |
| 31 | Gateway without recipient private key attempts to decode JWE | Cannot read claims; cannot bypass RS authentication. | Trust boundary. |
| 32 | Gateway logs raw Bearer JWE in access log | Test **FAILS**: credential logged despite ciphertext. | Credential hygiene. |
| 33 | App logs decrypted inner JWS or claims in error log | Test **FAILS**: PII leakage. | Post-decryption leakage. |
| 34 | JWE header `kid` contains user email | Test **FAILS** header metadata confidentiality. | Sensitive header. |
| 35 | `zip` enabled with secret and attacker-chosen data | Test threat model/length leak; do not enable by default. | Compression side channel. |
| 36 | Oversized JWE ciphertext or compressed bomb | Bounded parser/size reject, no exhaustion. | Availability security. |
| 37 | Decryption/key error returns granular padding/tag details | Test **FAILS**: error uniformity fix required. | Oracle prevention. |
| 38 | Attacker sends thousands of invalid ciphertexts | Rate limit/monitor; do not overload HSM. | Abuse resistance. |
| 39 | JWE header `jku` points to attacker host | Never trust/fetch outside recipient/issuer policy. | Key substitution / SSRF. |
| 40 | JWE `kid` used directly as KMS ARN from caller | Rejected/queried against allowlisted registry. | Confused deputy. |
| 41 | AS encrypts to unregistered Client public key | Reject issuance/registration error. | Recipient trust. |
| 42 | Planned recipient key rotation A→B, public B pre-published | Token B decrypts, A remains valid during overlap. | Safe key rotation. |
| 43 | Private recipient key A destroyed before JWE A expires | Token A fails decrypt; detects missing plan. | Key retirement window. |
| 44 | Private recipient key A compromised | Incident rotate, assess historical ciphertexts, reissue/revoke. | Confidentiality breach. |
| 45 | AS signing key compromised, recipient key intact | Check inner JWS trust, block old key per incident. | Authenticity compromise. |
| 46 | OIDC RP registration requires encrypted ID token, OP returns plain JWS | RP must enforce contract/profile, not silently relax policy. | OIDC integration. |
| 47 | RP decrypts encrypted ID token but skips checking `nonce` when flow requires | Test **FAILS**: OIDC transaction binding. | Authentication semantics. |
| 48 | Client Credentials grant token encrypted, client secret still leaked | Attacker can still request new tokens; rotate/disable credential. | Client security. |
| 49 | DPoP-bound encrypted access token with wrong proof key | RS rejects per `cnf.jkt` and proof validation. | Sender binding. |
| 50 | mTLS-bound encrypted access token with wrong certificate | RS rejects even though JWE/JWS are valid. | Certificate binding. |
| 51 | Two APIs share private decryption key despite needing recipient isolation | Trust boundary test/recommend key separation. | Blast radius. |
| 52 | Spring Resource Server receives JWE with default JWT decoder | Needs reviewed JWE adapter or compatible token format. | Framework capability. |
| 53 | Adapter decrypts then skips inner `typ`/`aud` | Test **FAILS**, add validators. | Token-purpose protection. |
| 54 | KMS/HSM decrypt unavailable | Fail closed, clear availability policy; never return unverified claims. | Dependency failure. |
| 55 | Logs/metrics receive huge `alg`/`kid` from malicious header | No high-cardinality/log injection. | Telemetry safety. |
| 56 | Multi-tenant Key Registry fetches public key from Client B on A's request | Test **FAILS**, recipient registration binding must be exact. | Encryption-to-wrong-recipient. |

### Grouping Results

A test suite checking only **"decryption success"** is insufficient. Groups to separate:

1. **Confidentiality tests:** JWS payload readable, JWE payload unreadable without key, no PII leaked in headers/logs.
2. **Cryptographic integrity tests:** wrong key/tag/header, invalid inner JWS, algorithm/key confusion.
3. **Token validation tests:** type, issuer, audience, lifetime, nonce/scope, revoked/inactive state.
4. **Authorization tests:** user/client/tenant/object/resource policy.
5. **Operational tests:** rotation, cache, key outage, performance/size limits, telemetry.
6. **Compromise/replay tests:** stolen bearer ciphertext, Client credential theft, sender-bound tokens, and incident response.

## 29. Practice Scenarios

**Scenario A — JWS is signed, why is email still readable?** An API uses `RS256` and HTTPS, yet a Client copies the JWT into a decoder tool and sees `email`/`tenant_id`. Is the signature broken?

**Explanation:** No. A JWS signature does not hide the payload. If the Client must not see those claims, **minimize claims, switch to opaque tokens, or use JWE for the exact recipient**. HTTPS protects transit, not contents against someone holding the token.

**Scenario B — Encrypted token can go in URL?** A developer says a Bearer JWE cannot be read, so placing `access_token` in the query string is fine for convenience. Correct?

**Explanation:** No. The ciphertext string is still a replayable credential. URLs appear in browser history, access logs, proxies, and analytics. Use the HTTP `Authorization` header over TLS and keep credentials out of URLs.

**Scenario C — Gateway lacks the private key.** Client sends an encrypted access token for Orders API through a gateway. The gateway cannot read `scope`. Is the design broken?

**Explanation:** Not necessarily. If the goal is hiding claims from the gateway, that fulfills confidentiality; however, if the gateway **must perform authorization**, the architecture must change: trusted introspection, gateway-specific tokens, or RS-side authorization. Do not share the private key with the gateway without changing the trust model.

**Scenario D — Public key is public.** Orders publishes its public encryption key in a JWK. An attacker uses it to build a JWE containing `role=admin`. Orders decrypts it successfully. Should access be granted?

**Explanation:** No. **Anyone can encrypt with a public encryption key.** Orders must verify the **trusted AS's inner JWS signature** and all claims/authorization.

**Scenario E — Token is JWE, yet replayed.** An attacker copies an entire unexpired encrypted bearer token without having the private decryption key. Can the API serve the attacker?

**Explanation:** Potentially yes if the token is only bearer, unrevoked at the RS, and not sender-constrained. JWE keeps contents confidential, **not immune to verbatim ciphertext replay**.

**Scenario F — Token holds medical records.** A team encrypts a JWT and puts full lab results inside the access token because "it is AES-GCM." Appropriate?

**Explanation:** Usually not. **Minimize claims**, keeping only subject/scope/audience, and let the RS query data after authorization. Encryption does not replace data-protection policies or lifecycle/retention controls.

**Scenario G — Encrypting JWE with untrusted Client key.** A browser allows submitting a JWKS URL that the OP uses to encrypt the user's ID token. What is the risk?

**Explanation:** An attacker can supply their own public key; the OP will send ciphertext the attacker can decrypt. Public encryption keys must be bound to **trusted Client registration** and appropriate policy.

**Scenario H — Confusing `alg`.** A JWE has `alg=RSA-OAEP-256`, `enc=A256GCM`. A developer assumes `RSA-OAEP-256` is the JWT signing algorithm. Why is that wrong?

**Explanation:** In JWE, `alg` is the **key management algorithm**, and `enc` is content encryption. In JWS, `alg` is the signature/MAC algorithm. The two serve different purposes.

**Scenario I — Invalid inner JWS.** A JWE decrypts, but the inner JWS was signed by a different issuer's private key. Should it be trusted because the outer tag passed?

**Explanation:** No. The AEAD tag proves only ciphertext integrity under the CEK; the inner signature/issuer must match the trusted AS per profile.

**Scenario J — Private decryption key lost.** After rotation, Orders deletes private key A immediately, while the AS still issues JWEs for public A in one region. What happens?

**Explanation:** Orders cannot decrypt A tokens; coordinate prepublication, rollout regions, TTL/overlap, and retire A only after issuance and token lifetimes are cleared.

**Scenario K — Private decryption key compromised.** An attacker collects thousands of JWE ciphertexts and later obtains private key A. Does changing `kid` fix it?

**Explanation:** No. You must rotate **key material**, stop encrypting with A, assess old ciphertexts, apply revocation/reissuance, and handle exposed claims. Renaming the ID does not change the key.

**Scenario L — Encrypted access token revoked?** The AS accepts a refresh token revocation and returns 200; the RS receives a JWE access token with 10 minutes left and only decrypts/verifies offline. Will it reject immediately?

**Explanation:** Not by default. You need RS state/denylist/introspection or an acceptable TTL, because encryption does not provide revocation state.

**Scenario M — BFF stores encrypted token in database.** A BFF encrypts an opaque refresh token with KMS before writing to DB. Must the string sent to the AS be a JWE?

**Explanation:** Not necessarily. That is **encryption at rest**; the BFF must decrypt the stored value to send the proper opaque refresh token in the OAuth request. JWE is a separate JOSE token/message format.

**Scenario N — Encrypted ID token without `nonce` check.** An RP decrypts/verifies the signature but ignores the `nonce` sent in the authorization request. Is this safe?

**Explanation:** No if the flow/profile requires `nonce`. Encryption does not replace OIDC transaction binding, issuer, audience, or code/token substitution checks.

**Scenario O — Multiple Resource Servers.** AS issues a JWE for Orders' public key, and the Client sends the same token to Billing. Can Billing use it too?

**Explanation:** No without an appropriate recipient key and audience. Issue separate tokens per resource or design token exchange/opaque introspection rather than sharing private keys across APIs arbitrarily.

**Scenario P — Signing key leaked, decryption key intact.** An attacker obtains the AS's private signing key and Orders' public encryption key. Can they forge a token that is both signed and encrypted?

**Explanation:** Yes. If the RS still trusts the compromised signing key, the attacker can forge the inner JWS and encrypt it for Orders. Rotate/retire the signing key and update verifier trust/caches; do not rely on JWE to fix a signing-key compromise.

**Scenario Q — `zip` to shrink tokens.** A team turns on compression for a JWT mixing secrets and attacker-controlled input and notices ciphertext length varies. What should be done?

**Explanation:** Assess compression side channels and length-based information leakage; disable compressing sensitive data mixed with attacker input by default, and consider minimizing claims or using opaque tokens.

**Scenario R — Spring configured only with `issuer-uri`.** A Resource Server verifies signed JWTs; the AS switches to nested JWE and the API returns 401. Should authentication be disabled to keep running?

**Explanation:** No. Standard JWT decoders do not automatically decrypt JWE; implement a reviewed JWE adapter with inner JWS validation or select a supported token format/opaque introspection. Never fail open.

## 30. Decision Table: JWE, Opaque Token, or JWS?

### Selection Flow

~~~mermaid
flowchart TD
    A["Need to pass credential to API/RP"] --> B{"Do claims contain unnecessary sensitive data?"}
    B -- Yes --> C["Remove/minimize claims first"]
    B -- No --> D["Identify parties holding the token string"]
    C --> D
    D --> E{"Must a party hold the token without reading payload?"}
    E -- No --> F["Minimal JWS + TLS may fit"]
    E -- Yes --> G{"Do AS/RS support secure opaque token + introspection?"}
    G -- Yes --> H["Consider opaque token; measure cache/availability"]
    G -- No --> I["Consider JWE for trusted recipient"]
    I --> J["When issuer authenticity is needed: sign JWS then encrypt JWE"]
    F --> K["Protect token, enforce iss/aud/scope/exp/revocation"]
    H --> K
    J --> K
    K --> L["Threat-model sender binding, key lifecycle, data privacy"]
~~~

### Four Questions You Must Answer Before Writing Code

1. **Who is allowed to read claims?** AS, Client, RP, Gateway, RS, telemetry, support operators, or external partners? Without defining recipients/trust boundaries, you cannot choose JWE keys properly.
2. **Which claims are truly needed?** If unneeded, **delete them** rather than adding JWE just to hide data that shouldn't be there.
3. **Who is responsible for authenticating the issuer and authorizing?** Decrypting JWE is insufficient; you need an inner signature/trust model, token profile, and business authorization.
4. **If a key is lost or AS/RS has a transient fault, what does the system do?** Key rotation, outages, reissuance, caching, revocation, and incident response must be designed up front.

### Examples by Scenario

| System | Requirement | Option to Consider | Rationale |
|---|---|---|---|
| Internal API needing only opaque `sub`, `scope`, `aud` | No requirement to hide claims from trusted RSs. | **JWS + TLS** with minimal claims. | Simple, fast public-key verification. |
| API needing fast access-token cutoff and hiding claims from Client | RS has introspection service. | **Opaque + introspection**, appropriate cache TTL. | Claims stay at AS; centralized revocation state. |
| Client/Proxy holds token but must not read sensitive data RS needs | Only RS is authorized to read. | **Nested JWS inside JWE** for recipient RS. | Preserves confidentiality to recipient and issuer authenticity via inner JWS. |
| OIDC RP requires encrypted ID token | OP and RP have suitable registration/key lifecycle. | **OIDC encrypted ID token** per profile. | Protects identity claims from parties lacking Client decryption key. |
| BFF avoids exposing tokens to browser | BFF keeps tokens server-side. | **BFF `HttpOnly` session cookie**; choose token format separately. | No need to encrypt "OAuth tokens sent to browser" if browser never receives them. |
| Multiple independent RSs access tokens without sharing decryption keys | Separate trust boundaries / distinct audiences. | **Separate per-resource tokens or opaque**. | Avoids private key sharing and cross-resource confusion. |
| Worker service leaked client secret | Attacker can request new tokens. | **Disable/rotate client credential** and clean up grants/tokens. | JWE does not prevent misuse of stolen client secrets. |

### Boundaries of Token-Format Selection

All of these choices must adhere to the **actual OAuth 2.0/OIDC profile** of the Authorization Server, Client registration, and Resource Server. Do not switch access token formats among JWS/JWE/opaque before all parties are updated and tested. A system may simultaneously use **JWS for ID tokens**, **opaque access tokens**, and **opaque refresh tokens**; there is no reason every token type must share the same encryption format.

## Token Confidentiality Implementation Checklist

1. **State the goal clearly:** whom the payload must be hidden from and in which flow; separate confidentiality from integrity, authentication, authorization, and replay.
2. **Minimize claims first:** keep passwords, secrets, unnecessary PII, and entire ACLs out of tokens.
3. **Distinguish formats:** Base64URL/JWS does not encrypt; JWE encrypts payload; opaque tokens carry no directly readable claims.
4. **Never drop TLS:** all tokens, Client auth, JWKS/metadata, token endpoints, introspection, and revocation run over policy-compliant transport.
5. **Select recipients carefully:** public encryption keys must belong to the exact registered trusted Client/Resource Server, never from arbitrary request/header input.
6. **Use authenticated encryption:** pin supported JWE `alg`/`enc`, verify tags, never hand-roll crypto or enable unsuitable RSA1_5/CBC modes.
7. **When issuer authenticity is needed, sign then encrypt:** inner JWS has trusted issuer signature; outer JWE targets only the designated recipient.
8. **Validate both layers:** outer key/alg/enc/tag and inner alg/signature/issuer/audience/type/time/nonce/scope per profile.
9. **Never mix keys:** AS signing private keys, recipient decryption private keys, Client assertion keys, DPoP/mTLS keys, and storage KMS keys have separate duties.
10. **`kid` is neither secret nor trust anchor:** resolve within the right issuer/recipient namespace; avoid duplicates, mutable aliases, or attacker-supplied trust.
11. **Analyze the metadata surface:** JWE headers and token length still leak; never put PII in `kid` and never enable `zip` unconditionally.
12. **Prevent decryption oracles:** uniform API errors, request/CPU limits, rate limits, never expose plaintext on tag/signature failure.
13. **Protect storage/logs:** JWE ciphertext is still a credential; never log bearer tokens, decrypted claims, private keys, or client secrets.
14. **Limit bearer replay:** TTL, audience/scope, revocation/denylist/introspection, DPoP/mTLS per threat model.
15. **Separate access/refresh/ID tokens:** refresh tokens go only to AS, ID tokens to RP, access tokens to the right RS and profile.
16. **Anchor multi-tenancy in trusted sources:** distinct issuer/client/recipient/audience/tenant; keys must never be misselected via colliding IDs.
17. **Plan key rotation:** pre-register new public key, coordinate issuer cutover, retain old private decryption key during valid overlap, retire per TTL/retention.
18. **Handle compromised keys:** private decryption leaks and signing-key leaks have distinct impacts; maintain runbooks to revoke/reissue/purge caches.
19. **Know framework support:** standard Spring JWS JWT decoders do not automatically become JWE decoders; use a reviewed adapter or opaque introspection.
20. **Test negative cases:** wrong key, wrong recipient, invalid tag, malicious header, unsigned inner token, bad audience, stale claims, replay, outage.
21. **Enforce object-level authorization:** even with valid decryption/signature, RS must verify ownership/tenant/permissions on each resource.
22. **Audit honestly:** "encrypted" does not mean "uncopyable" or "readable by no one except the user"; describe the exact trust boundaries and key holders accurately.

## Key Takeaways

**A token needs confidentiality when a party must hold/forward the token without being allowed to read data in its payload**, or when profiles/policies require protecting claims from non-recipients. **JWS signs tokens without encrypting claims**: Base64URL can be decoded. **JWE encrypts payloads** for recipients holding a private decryption key and uses authenticated encryption, yet still exposes some headers/length and **does not prevent bearer replay**. When both confidentiality and issuer authentication are needed, a core pattern is **signing a JWS with the AS's private key, then encrypting the JWS in a JWE with the recipient's public encryption key; the recipient decrypts, verifies the inner signature, and validates issuer, audience, token type, expiry, nonce/scope, and owner/tenant permissions**. Prefer **claim minimization, opaque tokens/introspection, or BFF** if they achieve the goal more simply. JWE does not replace HTTPS, secure storage, log redaction, refresh-token rotation, revocation, sender binding, or business authorization. **A compromised decryption key exposes previously captured ciphertexts; a compromised signing key enables token forgery** — manage both lifecycles and incident responses separately.

### References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7638 — JSON Web Key Thumbprint](https://www.rfc-editor.org/rfc/rfc7638)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JSON Web Token Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [OpenID Connect Core 1.0 — ID Tokens, signing and encryption](https://openid.net/specs/openid-connect-core-1_0.html)
- [OpenID Connect Dynamic Client Registration 1.0](https://openid.net/specs/openid-connect-registration-1_0.html)
- [OWASP — JSON Web Token for Java Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html)
- [OWASP — OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
- [OWASP — Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [Spring Security Reference — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring Security Reference — Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Nimbus JOSE + JWT — Documentation](https://connect2id.com/products/nimbus-jose-jwt)
