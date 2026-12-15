# Algorithm Confusion

In a system using JWTs for authentication and authorization, the message **"signature valid"** is only meaningful when the Resource Server (RS) has selected the **right algorithm, right key type, and right trusted key source**. A particularly dangerous flaw is **algorithm confusion**: the program lets unverified token-supplied data dictate how the signature is verified, inadvertently applying an algorithm or key type **outside the intended security policy**.

The famous example shifts from an **RSA signature** (`RS256`, using a private key to sign and a public key to verify) to **HMAC** (`HS256`, using the same shared secret to create and verify a MAC). If a verifier expects to check `RS256` using a **public RSA key**, yet allows those exact public-key bytes to be used as an **HMAC secret** when the JWT header specifies `HS256`, an attacker knowing the public key can compute a valid MAC under that misinterpretation. Result: the program reports "valid" even though **the Authorization Server (AS) never signed the token**.

This is not a flaw in RSA or HMAC when used properly, but a flaw in **binding algorithms, keys, and trust policies**. Modern libraries enforce key-type and algorithm checks, yet flawed integration, legacy libraries, custom decoders, or "accept any algorithm" configurations still create risk.

The **"Algorithm Confusion"** lesson sits in the **Threats** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module: mastering the trust model and secure token lifecycle, JWT vs. opaque tokens, access vs. refresh tokens, OAuth 2.0/OIDC, issuance and validation of claims, scopes, audiences, storage, revocation, and preventing token theft or replay. This lesson focuses on **how algorithms and trust boundaries are misunderstood**, along with defenses, testing, and operations—not merely memorizing an attack name.

> **Foundational principle:** **The JWT header `alg` is untrusted input, not an authorization command to change verification policy.** Allowed algorithms, key types, and issuer/key registries must be determined by the **verifier's trusted configuration and token profile**; the token may only nominate an option **within already-permitted policy**.

## 1. Recap: Trust Model of a JWT Access Token

A typical flow:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant JWKS as Trusted issuer JWKS
    participant RS as Orders Resource Server
    C->>AS: Request access token with valid grant
    AS->>AS: Evaluate client, grant, scopes, audience
    AS-->>C: JWT signed with private signing key
    C->>RS: Authorization: Bearer JWT
    RS->>JWKS: Fetch public verification keys from trusted issuer
    JWKS-->>RS: Allowed issuer public keys
    RS->>RS: Check alg + key type + signature
    RS->>RS: Check iss, aud, exp, token type, scope, revocation
    RS->>RS: Check tenant + object authorization
    RS-->>C: 200 or 401/403 depending on outcome
~~~

An illustrative JWT access token splits into three **JWS Compact** parts:

~~~text
BASE64URL(UTF8(protected_header))
.
BASE64URL(payload)
.
BASE64URL(signature_or_MAC)
~~~

The protected header may contain:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "issuer-signing-2026-11"
}
~~~

Illustrative payload:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "iat": 1800000000,
  "exp": 1800000900,
  "jti": "access-token-42"
}
~~~

**The JSON blocks above are illustrative**, not signed into a JWT. Recipients **can decode** Base64url to inspect `alg`, `kid`, and claims prior to verification, but **must never trust those values** for authorization or expanding trust.

### 1.1. "Valid JWT" Requires Multiple Checks

For a JWT access token, enforce at minimum:

1. **Format/profile:** valid JWS/JWT type, size bounds, and permitted nesting.
2. **Allowed algorithm:** `alg` is in the configured allowlist for the issuer/token type.
3. **Trusted key:** `kid` selects a key **belonging to the right issuer**, with matching `kty`, `use`/`key_ops`, and algorithm compatibility.
4. **Cryptographic verification:** JWS signing input and signature/MAC verify under the right algorithm and trusted key.
5. **Token claims:** `iss`, `aud`, `exp`, `nbf`, `iat`, `scope`, `client_id`, token type, and profile per policy.
6. **State:** revocation/grant/session version, and sender constraints if required.
7. **Authorization:** actual permissions for the operation, tenant, and resource object.

**Algorithm confusion** breaks steps 2–4. Fixing that flaw **must never skip the remaining steps**.

### 1.2. Who Decides the Algorithm?

The **Authorization Server** chooses the algorithm when minting tokens per issuer policy. The **Resource Server** must define **which algorithms it agrees to trust** in its verification configuration. Both sides require an **independently governed contract decoupled from token contents**.

A JWT stating `alg=HS256` cannot force Orders API to accept HS256 if the AS/Orders API contract allows only **RS256**. Likewise, a JWT stating `alg=none` cannot tell the RS to skip signature verification.

## 2. Terminology: Algorithm Confusion, Key Confusion, and Token Confusion

| Term | Core Failure | Example |
| --- | --- | --- |
| **Algorithm confusion** | Verifier executes an algorithm outside expected policy or uses the wrong key type for an algorithm | Expects RS256 yet runs HS256 with public RSA key bytes |
| **Key confusion / key substitution** | Selects a key from an untrusted source or wrong purpose | Fetches public key from an attacker's `jku` |
| **Issuer confusion** | Uses keys/claims from another issuer to grant access | JWT from issuer B accepted by issuer A's RS |
| **Cross-JWT / token-type confusion** | Uses a valid JWT in the wrong role | OIDC ID token accepted as an OAuth access token |
| **Format confusion** | Parser mixes up JWS/JWE, detached/unencoded payloads, or nested layers | Decrypts JWE and skips inner JWS verification |
| **Authorization confusion** | Treats a valid signature as access to all resources | `scope=orders.read` accesses another tenant's order |

These flaws **can combine**, though they are not synonymous. For instance, a JWT validly signed by issuer B and wrongly accepted by RS A is **issuer/key trust confusion**, even with no RSA-to-HMAC switch.

### 2.1. Labels Do Not Define the Entire Mechanism

Security articles sometimes use "JWT algorithm confusion" narrowly for **HS256/RS256**. In practice, inspect more broadly: algorithm downgrades, parsers trusting unverified headers, overly broad key sets, JWS vs. JWE, multi-issuer setups, and token purposes.

### 2.2. Strong Algorithms Cannot Rescue Broken Trust Policies

RSA 3072-bit, Ed25519, or AES-GCM provide zero safety if an application:

- Verifies using a **public key supplied by the attacker**;
- Skips signature verification when `kid` is missing;
- Accepts a Payments access token to call Orders;
- Accepts an **ID token** as an access token;
- Lets an arbitrary `alg` in the token drive code paths.

Cryptographic guarantees only hold after **the right key and right purpose** are enforced.

## 3. HS256 and RS256 Differ in Key Custody

Both algorithms can be secure when used correctly, yet their trust models differ sharply:

| Criterion | **HS256** | **RS256** |
| --- | --- | --- |
| Primitive | HMAC with SHA-256 | RSASSA-PKCS1-v1_5 signature with SHA-256 |
| Key type | Shared symmetric secret | Private signing key + public verification key |
| Who creates MAC/signature? | **Anyone knowing the secret** | Holder of the **private signing key** |
| Who verifies? | Party with the **same shared secret** | Party with the **public verification key** |
| Can the verification key be published? | **No**: the secret is confidential | **Yes**: the public key is designed to be public |
| Risk if an RS is compromised | Shared secret may allow forging MACs | Public verification key alone cannot forge signatures |
| Fit for multiple RSs/trust domains? | Requires tight shared-secret custody | Easier separation of signing and verification |

### 3.1. Signing Properly with RS256

~~~text
AS:
  JWS alg=RS256
  private_RSA_key_AS -> Sign(JWS signing input)

RS:
  trusted_public_RSA_key_AS -> Verify(signature)

Someone knowing the public RSA key:
  -> can verify
  -> cannot create an issuer RSA signature
~~~

### 3.2. Using HS256 Properly

~~~text
AS:
  JWS alg=HS256
  shared_HMAC_secret -> MAC(JWS signing input)

RS:
  same shared_HMAC_secret -> Verify MAC

Someone knowing the HMAC secret:
  -> can create new MACs
~~~

**There is no "HS256 public verification key"** equivalent to RSA. If an RS only needs to read and validate access tokens, granting it shared signing capability is a trust-architecture decision, not a harmless speed optimization.

### 3.3. Why Is a Public Key Not a Secret?

In OAuth JWT access tokens using RS256, **the AS's JWKS is typically public** so RSs can retrieve public verification keys. An implementation feeding public RSA key bytes into an **HMAC secret** turns something public into a "secret," breaking the MAC security assumption.

## 4. Classic Scenario: Confusing RS256 with HS256

Suppose Orders API is designed to accept only **RS256** JWTs from `https://auth.example.com`. The RS has the issuer's trusted public key for verification.

An anti-pattern (pseudocode—**never use**) looks like:

~~~text
function verifyJwt_WRONG(rawJwt, issuerPublicKeyBytes):
    header = decodeBase64url(rawJwt.header)
    algorithm = header.alg  // attacker-controlled before verification
    return GenericVerify(
        jwt = rawJwt,
        algorithm = algorithm,
        keyBytes = issuerPublicKeyBytes
    )
~~~

If `GenericVerify` allows both RSA and HMAC and **does not check key types**, selecting `HS256` in the token can make it interpret the **public RSA bytes as an HMAC shared secret**. Exploitation requires breaking neither SHA-256 nor RSA factoring; the verifier picked the **wrong tool**.

~~~mermaid
flowchart TD
    A["RS expects RS256 from issuer AS"] --> B["Public RSA verification key from trusted JWKS"]
    C["Untrusted JWT header alg=HS256"] --> D["Verifier trusts header to pick algorithm"]
    B --> D
    D --> E["Flaw: interprets public RSA key bytes\nas HMAC shared secret"]
    E --> F["May accept MAC not created by AS\nif implementation is confused"]
    F --> G["Risk of forged JWT / privilege escalation"]
~~~

### 4.1. Conditions Required for the Flaw to Occur

**Not every library is vulnerable.** Typical exploitation requires one or more of:

1. The verifier **permits both HS256 and RS256** even though the issuer contract specifies only RS256.
2. A verification API takes a **generic key parameter** without enforcing that an `RSA public key` pairs only with RSA algorithms.
3. The application passes **public key bytes** into an HMAC secret slot.
4. The verifier branches solely on **`alg` from the JWT header** instead of an independent allowlist.
5. A "cryptographically valid" verdict is turned into an authenticated principal/authority without strong trust/claims controls.

Modern JOSE libraries typically type keys as `RSAKey`, `OctetSequenceKey`, `ECKey` and reject mismatches; however, **custom integration glue** can still bypass those checks. Never rely solely on "modern libraries are probably safe" in place of actual tests.

### 4.2. This Is Not Simply "HS256 Is Weaker Than RS256"

HMAC-SHA256 with a high-entropy secret and proper handling **is not inherently weak**. The flaw is that the RS **has no actual confidential shared secret**; it feeds a **public RSA key** as the secret for another algorithm. If a system genuinely uses an HS256 issuer, it must maintain an independent **secret manager, namespace, and key policy for HS256**.

### 4.3. Rejecting HS256 Must Happen Before Issuing a Principal

For Orders API with an `RS256-only` policy:

~~~text
JWS header alg=RS256 + trusted RSA key + valid signature
  -> proceed to claims/authorization checks

JWS header alg=HS256
  -> reject: algorithm not allowed

JWS header alg=none
  -> reject: required signature absent

JWS header alg=PS256 (unregistered)
  -> reject: not in this issuer/token profile allowlist
~~~

**PS256 is also a standardized signature algorithm**, not a "bad" algorithm; current token policy simply does not permit it yet. To migrate from RS256 to PS256, **update the contract and key registry in a controlled rollout**.

## 5. `alg=none`: Accepting Unsigned JWTs

JOSE defines **Unsecured JWS** with `alg=none` for specialized contexts. However, a **Resource Server requiring AS-signed JWT access tokens** must **reject** tokens lacking proper cryptographic authentication.

Illustrative header:

~~~json
{
  "alg": "none",
  "typ": "JWT"
}
~~~

If a parser decodes claims and accepts `alg=none` or skips verification when the signature segment is empty, an attacker can inject arbitrary `sub`, `scope`, or `role` values. This is generally classified as **signature bypass/downgrade** rather than RS/HS key confusion, yet shares the root cause: **letting an untrusted header dictate protection strength**.

### 5.1. Do Not Misstate "`none` Is Globally Banned Everywhere"

Certain standards/applications define rules for unsecured objects under **separate protective conditions**. Do not claim `none` is universally illegal across all of JOSE. What matters here: **the OAuth signed JWT access-token profile and RS policy mandate an authenticated issuer signature**, so `none` is prohibited at that trust boundary.

### 5.2. Never Fall Back to "If JWKS Fails, Decode Unverified"

~~~text
try:
    claims = verifySignedJwt(rawToken)
catch jwksUnavailable:
    claims = base64urlDecode(rawToken.payload)
    return authenticated(claims)    // WRONG, NEVER DO THIS
~~~

Availability issues never justify dropping authentication. If verification cannot succeed under policy or valid cached keys, **fail closed**.

## 6. `alg` Differs from `kid`, `kty`, `use`, and `key_ops`

| Field | Where? | Meaning | Risk if Misused |
| --- | --- | --- | --- |
| `alg` | JWS/JWE header, sometimes JWK metadata | Algorithm used/declared | Letting token pick an algorithm outside allowlist |
| `kid` | JOSE header/JWK | Identifier hinting key selection | Selecting wrong issuer's key, ID collisions, key injection |
| `kty` | JWK | Key type: RSA, EC, OKP, oct… | Using RSA public bytes as HMAC secret |
| `use` | JWK (optional) | Purpose `sig` or `enc` | Using encryption key for signature |
| `key_ops` | JWK (optional) | Operations `sign`, `verify`, `encrypt`… | Permitting wrong key operation |
| `typ` | JOSE header | Object/token profile type | Using ID token/proof as access token |
| `cty` | JOSE header | Inner payload type, critical for nested JWTs | Skipping inner signature after decryption |

**JWK metadata is trustworthy only when sourced from a trusted key registry**; an attacker-embedded JWK in a token header never becomes a trusted key on its own.

### 6.1. A `kid` Does Not Authenticate Key Provenance

A protected header:

~~~json
{
  "alg": "RS256",
  "kid": "issuer-sign-2026-11"
}
~~~

does not prove the key belongs to the AS. `kid` **filters keys inside the set of keys the RS already trusts**. Signature verification with the selected key and issuer claims still follow.

### 6.2. `kid` Can Collide Across Two Issuers

~~~text
Trusted issuer A: kid=signing-1 -> publicKey A
Trusted issuer B: kid=signing-1 -> publicKey B
~~~

If an RS maintains a global map `kid -> publicKey`, a token can be verified using **another issuer's key**. Registries must namespace `(issuer, token purpose, kid, key fingerprint)`, and **`iss` must match the issuer whose trusted keys were used** after verification.

### 6.3. When a JWK Omits `alg`

JWK `alg` is optional metadata in many profiles. **Omitting JWK `alg` does not mean accepting every algorithm.** The RS must still restrict `alg` via an **issuer-specific allowlist** and verify key material compatibility (`kty`, curves, key size, `use`/`key_ops`).

### 6.4. During Key Rotation

The AS can prepublish K2, sign with active K1, then stop signing with K1 and switch active signing to K2. The RS may retain public K1 during a **retired verify-only window**. This is **key lifecycle**, not a reason to open `alg` to all algorithms:

~~~text
Allowed: issuer=AS, alg=RS256, kid in {K1, K2}
Not allowed: any issuer, any alg, any kid
~~~

Upon key compromise, the RS must support **emergency distrust** rather than waiting for old tokens to expire naturally.

## 7. Minimum Trust Chain: From Issuer to Public Verification Key

A verifier should separate two concepts:

**Trust configuration** — external to the token:

~~~yaml
trusted_issuer: https://auth.example.com
jwks_uri: https://auth.example.com/oauth2/jwks
token_profile: oauth2-access-token
expected_audience: https://api.example.com/orders
accepted_jws_algorithms:
  - RS256
accepted_key_types:
  - RSA
require_signature: true
~~~

**Untrusted token input** — supplied by the caller:

~~~text
JWT.header.alg
JWT.header.kid
JWT.header.typ
JWT.payload.iss
JWT.payload.aud
JWT.payload.scope
~~~

The token can provide **hints** to select an already-registered policy, but **must never add issuers, JWKS URLs, or algorithms to the trust registry**. Finally, the RS verifies the signature under that policy and checks claims.

### 7.1. Never Use Unverified `iss` to Open Unbounded Trust

In a multi-issuer RS, unverified `iss` can be parsed as a **routing hint** to look up a **pre-configured issuer allowlist**, then verified with that issuer's keyset and matched against `iss` afterward. Never take `iss=https://attacker.example` and call an arbitrary metadata URL to dynamically onboard a new identity provider.

### 7.2. JWKS URI Is Trust Configuration, Not a Promise from the JWT

Public JWKS is typically fetched over HTTPS from known issuer metadata (RFC 8414/OIDC discovery). Validate certificates/hostnames, exact domain/issuer, and cache/rotation policies. A JWKS response containing a public RSA key **does not** mean that RSA key may serve as an HMAC secret.

### 7.3. Token Validity and Key Validity Are Two Distinct Layers

Keeping public K1 trusted during a rotation overlap does not make a JWT with a past `exp` valid again. Conversely, an unexpired token signed by a compromised/distrusted K1 must be rejected. **Key trust, token claims, and revocation state** are independent conditions.

## 8. Key-Source Confusion: `jku`, `x5u`, and `jwk` in JOSE Headers

A closely related flaw class is **key-source confusion**. Tokens can carry header parameters referencing keys or certificates; if a verifier blindly obeys them, an attacker controls the **public key source**, making attacker-signed signatures pass.

Example caller-crafted header:

~~~json
{
  "alg": "RS256",
  "kid": "some-key",
  "jku": "https://attacker.example/keys.json"
}
~~~

**If** the RS treats `jku` as a trusted JWKS URL, it hands the trust decision to an unverified token. The signature matches the **attacker's key**, not a trusted AS signature.

### 8.1. `jku` Cannot Arbitrarily Expand Key Trust

Under JOSE, `jku` is a URL pointing to a JWK Set. It **grants no permission** for the application to fetch arbitrary URLs from untrusted tokens. Handling:

1. Use only **issuer-specific, allowlisted JWKS sources** registered by administrators or trusted metadata.
2. If a profile genuinely uses `jku`, match URLs against a trusted registry/policy, enforce TLS, and block redirects to disallowed hosts.
3. Never let tokens add new key sources dynamically.
4. Bound refresh frequency/rates and network behavior.

### 8.2. `x5u` and Certificate Chains

`x5u` points to a certificate chain; a certificate hosted at a caller-specified URL **does not become a trusted issuer certificate**. If supported, enforce a PKI profile, chain validation, key usage, hostname/trust policy where applicable, and **issuer-to-key binding**.

Never confuse "certificate signed by a public CA" with "key authorized to sign OAuth access tokens for this AS." A website's TLS certificate **does not automatically become an Authorization Server signing key**.

### 8.3. Embedded `jwk` in Headers

Some JOSE contexts carry a public JWK directly in the header. That remains **sender-supplied data**. For AS-signed access tokens, never verify with an embedded key from the token and treat it as an AS issuer key unless an **independent trust-binding profile** permits and validates it.

**Important contrast:** A DPoP proof JWT per RFC 9449 intentionally embeds a public JWK in its header because the proof must demonstrate possession of the private DPoP key; **however, the proof JWK is not the access token's issuer signing key**. Using "DPoP allows embedded JWKs" to trust embedded JWKs in arbitrary JWT access tokens is a profile-confusion bug.

### 8.4. SSRF and Key Swapping via DNS/Redirects

If a verifier fetches URLs from headers, attackers can exploit it as an **SSRF entry point**. Defense requires more than checking `startsWith("https://")`: enforce source allowlists, block internal URLs/disallowed redirects, validate destination hosts, and restrict outbound network access from the token-validation service.

### 8.5. `kid` Misused as a File Path or Query

An anti-pattern:

~~~text
keyFile = "/keys/" + token.header.kid + ".pem"
loadFile(keyFile)
~~~

When unvalidated `kid` values are concatenated into filesystem paths, SQL queries, or HTTP URLs, **path traversal, injection, SSRF, or key substitution** can result. Never use `kid` in arbitrary paths/commands; look it up in a **key registry of known identifiers** with length and format bounds.

### 8.6. Distinguishing Three Key Sources

| Source | Automatically Trusted for Verifying AS Access Tokens? | Handling |
| --- | --- | --- |
| Configured trusted AS JWKS | **Conditionally yes** | TLS/issuer/purpose/alg/key checks |
| Public JWK embedded in arbitrary JWT header | **No** | Allowed only in dedicated profiles, e.g., DPoP proofs |
| Self-declared `jku` URL in JWT | **No** | Never fetch arbitrarily; accept only if bound to a trusted registry |
| Public key from another issuer | **No** for current issuer | Namespace issuer/key and verify `iss` |
| RS private decryption key | **No** (not AS signing key) | Use strictly for JWE decryption, never JWS verification |

## 9. JWS and JWE: `alg` Means Different Things

JOSE uses **`alg`** in both JWS and JWE, yet:

- In **JWS**, `alg` selects the **signature/MAC** algorithm.
- In **JWE**, `alg` selects **key management/agreement/wrapping** for the content-encryption key (CEK).
- In **JWE**, `enc` selects **content encryption**, such as AES-GCM.

Illustrative **JWS protected header**:

~~~json
{
  "alg": "PS256",
  "typ": "at+jwt",
  "kid": "as-sign-2026-11"
}
~~~

Illustrative **JWE protected header**:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "cty": "JWT",
  "kid": "orders-decrypt-2026-11"
}
~~~

**`RSA-OAEP-256` is a key-management/encryption algorithm, not an RSA signature algorithm.** `A256GCM` cannot replace `PS256` for verifying issuer signatures.

### 9.1. An Encrypted Access Token Does Not Prove the Issuer

If a token is a **JWE encrypted under the RS's public encryption key**, anyone knowing that public key can craft valid ciphertext for the RS. Successful decryption **does not prove** the AS issued the token. An **issuer-authenticated layer** is required:

~~~text
Typically:
    outer JWE( inner JWS( claims ) )

RS:
    decrypt outer JWE + verify AEAD tag
    verify inner JWS with AS trusted signing key
    validate token claims & authorization
~~~

Decrypting and immediately reading `role=admin` is an **issuer-authentication bypass**. Algorithm confusion can occur when a parser sees `alg=RSA-OAEP-256` and mistakes it for source authentication.

### 9.2. Nested JWTs: `typ` and `cty`

A nested JWT may carry:

- **Outer JWE:** `alg`/`enc` and `cty=JWT`.
- **Inner JWS:** signing `alg`, and `typ=at+jwt` if an RFC 9068 JWT access token.

Never treat `cty=JWT` as proof the inner object is valid. After decryption, parse the **inner JWS**, verify its signature, and enforce token profile checks.

### 9.3. Danger of Multi-Layer Fallbacks

A dangerous code path:

~~~text
try verify JWS
else try decrypt JWE
else decode base64url payload
else accept JSON claims
~~~

Never try multiple interpretations until one "produces data" and promote it to a security principal. Each API requires a single **allowed token format/nesting profile**: signed JWS, nested JWE(JWS), opaque reference token, or an approved application-specific profile.

### 9.4. JWE `alg=dir` Is Not `alg=none`

In JWE, `dir` means using a **shared content-encryption key directly**; the encrypted-key segment in Compact Serialization is empty, yet the payload **remains encrypted and authenticated** per `enc`. Do not apply JWS `alg=none` rules to treat any empty segment as an unsecured JWT.

### 9.5. Encryption/Decryption Keys Must Differ from Issuer Signing Keys by Purpose

AS private signing keys must only **sign**. RS private decryption keys only **decrypt/unwrap**. A public key for JWE recipient encryption **is not an issuer verification key**, even when both have `kty=RSA`.

## 10. Cross-JWT Confusion: Right Algorithm, Wrong Token Type

Several distinct artifacts can all be JWS/JWTs:

| Object | Who Signs? | Intended Consumer | Specific Checks |
| --- | --- | --- | --- |
| **OAuth JWT access token** | AS | Resource Server / API | `typ=at+jwt` per RFC 9068, `iss`, `aud`, `scope`, `exp` |
| **OIDC ID token** | OpenID Provider | **OIDC client** | `iss`, client `aud`, `nonce` per flow, `exp`, OIDC rules |
| **JWT client assertion** | OAuth client | AS token endpoint | Client identity, token endpoint `aud`, `exp`, replay controls |
| **DPoP proof JWT** | Client holding DPoP key | AS/RS verifying sender proof | `typ=dpop+jwt`, `jwk`, `htm`, `htu`, `iat`, `jti`, `ath` |
| **JWT request object / JAR** | Client per profile | AS authorization endpoint | Request-object issuer/aud/alg/policy |
| **Refresh token** | AS (opaque/JWT per AS) | AS token endpoint | Rotation/reuse detection/client/grant binding |

An RS checking only "valid signature under some known key" without checking **token type and audience** can misaccept tokens:

~~~text
ID token with aud=reports-web
    --Sent as Authorization: Bearer-->
Orders API expecting aud=orders-api

If Orders checks signature only and accepts:
    -> token substitution / authorization bug
~~~

This is **cross-JWT confusion**, related to algorithm/key trust though **not necessarily involving an algorithm switch**. Require **explicit typing** and **mutually exclusive validation rules** per RFC 8725.

### 10.1. ID Tokens Never Replace Access Tokens

An OIDC ID token proves authentication to the **client**. An access token grants access to a **resource server** within audience/scope bounds. Even when signed by the same issuer key, **Orders API must never accept an ID token as an access token**.

### 10.2. DPoP Embedded JWK Does Not Authorize Issuer Verification

A DPoP proof is signed by a **client key** carrying its public JWK in the header, whereas a DPoP-bound access token is **issued by the AS and verified independently**. The RS must:

1. Verify the access token against trusted AS keys (or introspection).
2. Verify the DPoP proof against the proof's embedded public JWK per RFC 9449.
3. Match the proof key thumbprint against the access token's `cnf.jkt`.
4. Validate `htm`, `htu`, `iat`, `jti`, `ath`, and server nonce if required.
5. Enforce scope, audience, and ownership.

A client can sign valid DPoP proofs itself, yet **cannot mint JWT access tokens** using that public JWK.

### 10.3. JWT Client Assertions Use OAuth Client Keys

In `private_key_jwt` (OAuth client authentication), the AS verifies the JWT assertion using the **client's registered public key**, not the issuer's access-token signing key. Merging these two key domains lets clients abuse trust boundaries.

### 10.4. Refresh Tokens Have Different Usage State from Access Tokens

Reuse of a rotated refresh token must be detected by the AS via **rotation family/state**, whether signed with HS256, RS256, or opaque. Correct algorithm verification **does not create** single-use semantics. Never let an RS accept refresh tokens as Bearer access tokens.

## 11. Multi-Issuer and Multi-Tenant: Trust Confusion Beyond `alg`

An RS may support two issuers:

~~~text
Issuer A:
  iss=https://auth-a.example.com
  accepted_alg=RS256
  jwks_uri=https://auth-a.example.com/jwks

Issuer B:
  iss=https://auth-b.example.com
  accepted_alg=ES256
  jwks_uri=https://auth-b.example.com/jwks
~~~

Flaw:

~~~text
GLOBAL_ACCEPTED_ALGS = {RS256, ES256, HS256}
GLOBAL_JWKS = keysA + keysB
lookupKeyByKidWithoutIssuer()
~~~

Supporting RS256 and ES256 simultaneously is not inherently wrong, provided **each token is bound to one specific issuer/profile before trusting a key, and the algorithm is in that issuer's policy**.

### 11.1. Multi-Issuer Routing via Untrusted Claims

Applications can parse unverified `iss` as a **hint to select an allowlisted authentication manager**. If `iss` is outside the allowlist, **reject immediately** without outbound network discovery to arbitrary hosts. After signature verification, match `iss` against the issuer whose keys were used.

### 11.2. Never Trust Tenant Claims in Place of Authorization Data

Even with a token validly signed by issuer B, `tenant_id=blue` does not grant access to tenant red's records. The RS must verify **membership/entitlement and object-level ownership** from trusted sources. Algorithm confusion and broken object authorization can happen independently or together.

### 11.3. Same `kid` Across Multiple JWKSs Does Not Mean Same Key

`kid` is scoped by the issuer, not globally unique. Key lookup should include issuer + purpose + key fingerprint and verify `kty`/`alg` compatibility; avoid mutable global registries controlled by token headers.

### 11.4. Token Exchange and Downstream Services

When a gateway/BFF converts an access token for resource A into one for resource B, use **controlled token exchange/delegation** per profile and protect the delegation chain. Never edit `aud` or re-sign with a non-AS key to "reuse" a token; altering `aud` breaks a JWS signature, and key confusion could trick a flawed verifier into accepting the forged edit.

## 12. Checking `alg` Properly Means Checking *Policy*, Not Just a String

A robust policy answers:

1. **What kind of token is this?** JWS access token, nested JWE, DPoP proof, ID token, assertion, or opaque?
2. **Which trust domain does the issuer/signer belong to?** Who is authorized to issue that object?
3. **Which algorithms are permitted in that domain?** `RS256`, `PS256`, `ES256`, `EdDSA`, or HMAC per approved agreement.
4. **Which keys are permitted with that algorithm?** RSA vs. EC vs. symmetric octet, key strength, `use`, and `key_ops`.
5. **Where are keys sourced?** Trusted issuer JWKS, client registration, DPoP proof key per RFC, recipient encryption registry, etc.
6. **What happens on mismatch?** **Reject**—never fall back to another algorithm/key.

### 12.1. Do Not Assume "RS256-Only" Is the Universal Law for All JWTs

RS256 is not the only secure choice. `PS256`, `ES256`, or `EdDSA` may be allowed in suitable profiles when library-supported. What matters is **having an explicit contract and verifying matching keys/algorithms**, not blindly copying a generic "good algorithms" list.

### 12.2. Standardize Algorithm Identifiers

JOSE uses exact, case-sensitive identifiers like `RS256`, `PS256`, `ES256`, and `HS256`. Never map ambiguous labels like `rsa`, `sha256`, or `RSA-OAEP` to pick signature modes. `SHA-256` is a hash function; **knowing only the hash name does not distinguish HMAC, RSA-PSS, or RSASSA-PKCS1-v1_5**.

### 12.3. Enforce Key Type and Purpose

Example policy:

| JWS `alg` | Matching Key | Rejected If… |
| --- | --- | --- |
| `HS256` | Shared symmetric key with proper entropy/custody | RSA public key bytes or secret unregistered for issuer |
| `RS256` | Issuer's RSA public verification key | Symmetric octet key, wrong issuer, insufficient key size |
| `PS256` | RSA public verification key under PSS policy | Only RS256 is allowed yet token demands PS256 |
| `ES256` | EC public key on matching curve | RSA/OKP key or wrong curve |
| `EdDSA` | Supported JOSE profile key type/curve | EC P-256/RSA key or unsupported library |
| `none` | No cryptographic signature | Signed access-token profile requires issuer signature |

Mathematically, one RSA key can support multiple signature schemes, yet **policy** must specify which `alg` values are permitted per key/issuer/token type; never reason "an RSA key should accept both RS256 and PS256 automatically."

### 12.4. Check `crit` and Unusual Payload Profiles

JOSE supports critical headers; if `crit` names an extension the verifier does not understand and process, **reject** per RFC. Some JWS profiles use unencoded payloads (`b64=false` per RFC 7797) or detached payloads; standard parsers must not silently accept them in OAuth JWT access-token profiles without a contract. Misinterpreting signing inputs causes **verification confusion**.

### 12.5. Never "Try Until Some Key Works"

~~~text
for every key in all issuers:
    for every algorithm supported by crypto library:
        if verify(token, key, algorithm):
            accept()
~~~

This is an anti-pattern. The verifier must lock down **issuer/profile/algorithm policy first**, testing only keys permitted by that policy—never turning crypto library capabilities into trust policy.

## 13. Threat Modeling: Attack Conditions, Consequences, and Defenses

| Weakness | Attacker Control | Amplifying Conditions | Consequence | Defense |
| --- | --- | --- | --- | --- |
| RS/HS confusion | JWT `alg` and token bytes | Verifier uses RSA public bytes as HMAC key | Issuer token forgery | Algorithm allowlist + typed keys |
| `alg=none` bypass | Header/payload | App does not require signature | Arbitrary claims | Mandate signed profile |
| `jku`/`x5u` key injection | URL header | Verifier fetches non-allowlisted URLs | Forged trust, SSRF | Trusted key registry / URL policy |
| Embedded `jwk` confusion | JWK header | RS trusts arbitrary caller key | Attacker-signed JWT accepted | Separate token/profile/key binding |
| `kid` injection | Identifier header | Key ID concatenated into path/query | File access / injection / key substitution | Key registry lookup, validation |
| Multi-issuer mix-up | `iss`, `kid` | Global key pool, missing issuer binding | Cross-tenant/issuer access | Per-issuer key/alg validation |
| Nested JWT skipped layer | Outer JWE or JWS | Decrypts without verifying issuer, or vice versa | Token forgery/bypass | Verify all layers |
| JWT type confusion | Object/claims type | Checks signature only | ID token / DPoP assertion used as AT | `typ`, `aud`, mutually exclusive rules |
| Stale key rotation | `kid` header, replay | JWKS cache/rollback, loose trust window | Forged JWT accepted post-compromise | Emergency distrust, cache policy |
| Fail-open fallback | Invalid/unknown key | Availability logic skips crypto | Unverified token accepted | Fail closed, bounded refresh |

### 13.1. Algorithm Confusion Does Not Automatically Equal Exploit

Receiving a JWT header with `HS256` in an `RS256`-only system is an **algorithm probe**. Exploitation requires the implementation to misinterpret the secret/key/trust and promote it to authentication success. **A token rejected before signature verification is not a vulnerability**; it is the desired defensive behavior.

### 13.2. Observe Security Decisions, Not Only Exceptions

Tests should confirm:

- No `Authentication`/principal/authority is created after a mismatch.
- Zero data queries or side effects occur.
- Every fallback branch rejects.
- Error responses leak no secrets, JWKS internals, or raw tokens.
- Metrics categorize failures without recording attacker-supplied `kid` strings as raw labels.

### 13.3. Right Key vs. Right Permissions

Even with a valid `RS256` AS signature, a token may target another resource, be revoked, be expired, or lack scopes. **Algorithm hardening is one essential layer, not final authorization.**

## 14. Java 17: Policy Gate Against Arbitrary Algorithm Selection

A clean pattern demonstrating **trusted configuration independent of the token** enforces policy before handing a JWS to a JOSE library. The example below is a **policy gate**, **not a complete JWT verifier**:

~~~java
import java.util.Map;
import java.util.Objects;

public final class TrustedJwtAlgorithmPolicy {
    // Example: trusted key metadata comes from an issuer registry,
    // NEVER directly from key material or issuer strings in the token.
    public record KeyRecord(
            String trustedIssuer,
            String kid,
            String allowedAlgorithm,
            String keyType,
            boolean allowedForVerification) {}

    private final String issuer;
    private final Map<String, KeyRecord> trustedKeysByKid;

    public TrustedJwtAlgorithmPolicy(
            String issuer,
            Map<String, KeyRecord> trustedKeysByKid) {
        this.issuer = Objects.requireNonNull(issuer);
        this.trustedKeysByKid = Map.copyOf(trustedKeysByKid);
    }

    /**
     * Returns trusted key metadata if the header matches policy.
     * This method does NOT parse JWTs or verify signatures.
     */
    public KeyRecord requireAllowedJwsHeader(
            String tokenAlg,
            String tokenKid) {
        if (!"RS256".equals(tokenAlg)) {
            throw new SecurityException("JWS algorithm not allowed");
        }
        if (tokenKid == null || tokenKid.length() > 128
                || tokenKid.isBlank()) {
            throw new SecurityException("Invalid key identifier");
        }

        KeyRecord key = trustedKeysByKid.get(tokenKid);
        if (key == null
                || !issuer.equals(key.trustedIssuer())
                || !tokenKid.equals(key.kid())
                || !tokenAlg.equals(key.allowedAlgorithm())
                || !"RSA".equals(key.keyType())
                || !key.allowedForVerification()) {
            throw new SecurityException("Untrusted key/algorithm");
        }
        return key;
    }
}
~~~

### 14.1. What Is Right in This Example

- The **RS256-only** policy belongs to trusted issuer configuration, not the JWT header.
- Key lookup checks **known `kid`s** inside the issuer registry; untrusted `kid` is only a lookup index/hint.
- Metadata from the trusted key record must match **issuer, `alg`, key type, and verification permission**.
- No HMAC fallback exists if the token specifies `HS256`.
- `Map.copyOf` provides an in-process config snapshot, not a full rotation/distributed trust mechanism.

### 14.2. What This Example Does **Not** Do Yet

It **does not verify cryptographic JWS signatures**, parse protected headers with JOSE, check `crit`, `b64`, or nested structures, or check JWT `iss`, `aud`, `exp`, and `scope`. Production systems must use a **maintained JOSE/JWT library** and construct a pipeline: **policy → signature verification → claims/authorization**.

**Never treat a returned `KeyRecord` as an authenticated `Authentication`.** It only confirms metadata acceptable for the signature-verification step.

### 14.3. Never Hand-Roll JWS Signing Inputs

JWS signatures are computed/verified over signing inputs per RFC 7515. If an application decodes and re-encodes JSON headers or payloads on its own before verification, it can alter the byte sequence and break special profiles. Use a JOSE library for cryptographic verification rather than manually concatenating bytes or calling raw HMAC/RSA primitives.

## 15. Spring Boot 3 / Spring Security 6: Pinning RS256 and Checking Audience

A Spring Security **OAuth2 Resource Server** can configure a trusted issuer/JWK Set URI and **explicitly constrain accepted verification algorithms**. Example for Orders API with one issuer and **RS256**-signed access tokens:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.com
~~~

Crucial point: declaring an issuer tells the verifier its **trust domain**, yet production deployments still need explicit algorithm/audience/type policies and integration tests.

### 15.1. Decoder Example with Allowlisted Signing Algorithm

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

final class OrdersAudienceValidator
        implements OAuth2TokenValidator<Jwt> {
    private static final String EXPECTED_AUD =
        "https://api.example.com/orders";

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        List<String> audiences = jwt.getAudience();
        if (audiences != null
                && audiences.contains(EXPECTED_AUD)) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error(
                "invalid_token", "Wrong audience", null));
    }
}

@Configuration
public class OrdersJwtDecoderConfig {
    private static final String TRUSTED_ISSUER =
        "https://auth.example.com";
    private static final String TRUSTED_JWKS_URI =
        "https://auth.example.com/oauth2/jwks";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(TRUSTED_JWKS_URI)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(TRUSTED_ISSUER),
                new OrdersAudienceValidator()
            )
        );
        return decoder;
    }
}
~~~

**Security significance:**

- `alg=HS256` JWTs are **rejected** regardless of caller header changes; the decoder enforces a trusted RS256 policy.
- Keys come from the **application-configured JWKS URI**, never from a JWT header URL.
- Issuer and audience are validated in JWT validators.
- Tokens must also pass **expiry/`nbf`** via default validators, plus scope/type/tenant/authorization checks per application policy.

**Technical note:** This snippet illustrates one configuration and does not replace **compiling and testing against your exact Spring Security version**. Framework versions differ in default `typ` handling; when enforcing RFC 9068 JWT access tokens with `typ=at+jwt`, configure **type validation suitable for your library version** (potentially a dedicated type verifier/validator) and run integration tests. Never strip `typ` or drop checks just to make tokens parse.

### 15.2. Route Authorization After Authentication

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersApiSecurityConfig {
    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

Spring Security typically maps `scope`/`scp` to `SCOPE_...` authorities by convention, yet you must verify your AS token format and actual configuration. Holding `SCOPE_orders.read` **still does not authorize viewing all orders**, because resource-owner/tenant authorization must run at the service/data layer.

### 15.3. Limitations of the Example

This example does not yet include:

- Spring-version-specific RFC 9068 `typ=at+jwt` validation.
- `client_id`, `azp`, tenant, role/policy mapping, and per-object ownership.
- Maximum JWT lifetime (`exp - iat`) and custom clock-skew policies.
- Revocation, denylists, introspection, or DPoP/mTLS sender binding.
- Multiple issuers/regions, JWKS refresh/rotation, and trust-policy propagation.
- Custom JWE decryption; a standard signed-JWT decoder **is not automatically a nested JWE/JWS processor**.

These items must be **added per profile**, never used as excuses to widen algorithm allowlists.

## 16. Java 17: Validation Pipeline with Explicit Trust Steps

An easily auditable layout separates **trusted issuer policy** from **JWT caller data**:

~~~text
REQUEST /api/orders
  |
  v
MAX_SIZE / FORMAT / EXPECTED TOKEN PROFILE
  |
  v
LOAD trusted issuer policy from application config
  |  - allowed JWS algorithms
  |  - issuer JWKS
  |  - expected audience
  |  - token type
  v
PARSE UNTRUSTED JOSE HEADER (hints only)
  |
  v
REJECT alg outside policy, key type mismatch, unknown issuer/kid
  |
  v
CRYPTOGRAPHIC JWS SIGNATURE VERIFICATION
  |
  v
VALIDATE TRUSTED CLAIMS: iss, aud, exp, nbf, iat, scope
  |
  v
CHECK REVOKE / DPoP / mTLS / CLIENT BINDING IF REQUIRED
  |
  v
BUSINESS AUTHORIZATION: tenant, order ownership, action
  |
  v
ALLOW / DENY
~~~

### 16.1. What Never to Do

~~~java
// Illustrative anti-pattern; not a specific library API:
String algorithm = untrustedHeader.get("alg");
Object key = algorithm.startsWith("HS")
    ? issuerPublicKeyBytes
    : issuerPublicKey;

boolean authenticated = genericVerify(rawJwt, key, algorithm);
~~~

Broken in two ways: the header algorithm **is unconstrained by trust policy**, and **public RSA key bytes are coerced into an HMAC secret**.

### 16.2. Use Typed Key Objects with Restricted Purpose

In JOSE libraries, use `RSAKey`/public RSA verification keys for RSA signature validators, `OctetSequenceKey`/secret-manager keys for HMAC validators, and EC/OKP keys per profile. Never turn a key object into a raw byte array to try every algorithm just because the compiler allows it.

### 16.3. Create Security Principals Only After All Authentication Checks

Never populate `Authentication` or write a session from **unverified claims** intending to "promote" it later if the signature passes. Prior to verification, `scope`, `sub`, `role`, and `tenant_id` are untrusted input capable of misdirecting caching, routing, or auditing.

### 16.4. Flag Cross-Algorithm Fallbacks in Code Reviews

Method names or patterns worth scrutinizing:

~~~text
decodeJwtWithoutVerify
parseClaimsFirst
allowUnsignedJwt
verifyWithAnyKey
tryAllAlgorithms
onJwtExceptionReturnAnonymousWithRoles
loadJwksFromTokenUrl
trustEmbeddedJwk
~~~

These names are **review red flags**, not a list of standard APIs or guaranteed proof of a bug. Inspect actual execution paths and trust models.

## 17. Algorithm Migration: RS256 to PS256 or ES256

A planned migration may temporarily support **multiple algorithms**, without degenerating into "accept all":

~~~text
Before migration:
  issuer AS, key K1, allowed alg RS256

Prepublish:
  issuer AS, key K2, allowed alg PS256
  K1 still issues RS256 tokens

Cutover:
  AS begins signing new tokens with K2/PS256
  K1 retired: verifies only remaining RS256 JWTs within window

After old-token horizon:
  RS stops trusting K1/RS256 per policy
  K2/PS256 becomes the new signing profile
~~~

### 17.1. Never Reuse One Key Across All Algorithms Just Because the Crypto Provider Allows It

Even if an RSA public key can mathematically verify both RS256 and PS256, **RFC 8725 recommends using each key with a single algorithm** per the token-verification contract. During migrations, use **distinct key versions** and explicit `(issuer, kid, alg)` policies rather than letting the JWT choose.

### 17.2. Temporary Algorithm Allowlists Must Have Deadlines

Illustrative migration policy:

| Phase | Accepted `kid` | Corresponding `alg` | Behavior |
| --- | --- | --- | --- |
| Pre-cutover | K1 | RS256 | Only RS256 tokens valid |
| Overlap | K1, K2 | K1→RS256; K2→PS256 | Verifies both legacy and new tokens |
| Post-sunset | K2 | PS256 | Rejects K1 and RS256 once retired from profile |

**Never map** `K1 → any RSA alg` or `K2 → all JOSE algs`. `kid` is only a hint within the trusted issuer registry, never creating trust from the token header.

### 17.3. Tokens Claiming K1 After Cutover Date

An AS node running stale configuration might still emit RS256 tokens after cutover. Monitor actual last signing times and signer-side key policies. **Never open all algorithms to "avoid transient errors"**; fix AS node rollouts, keep controlled overlaps, and enforce key trust.

### 17.4. Compromise Differs from Normal Retirement

Normally retired K1 can continue verifying old tokens until expiry. If private K1 leaks, an attacker can sign fresh JWTs with backdated `iat`; enforce **emergency distrust** of K1 rather than merely checking `iat <= stopSigningAt`.

## 18. JWKS Caching, Unknown `kid`, and Operational Errors Turning into Bypasses

Resource Servers routinely cache JWKS:

~~~http
GET /oauth2/jwks HTTP/1.1
Host: auth.example.com
Accept: application/json
~~~

A trusted response may carry public signing keys K1 and K2 during overlap. Upon seeing an unknown `kid`:

1. Validate token size, format, headers, and rate limits.
2. Refresh **only** the **trusted issuer JWKS URI**—never any URL from the JWT header.
3. Verify key/algorithm compatibility and trust state.
4. If no trusted key is found, **reject the token**.

### 18.1. Unknown `kid` Does Not Mean Discovering New Trust

Attackers can craft thousands of JWTs with distinct `kid` values, forcing continuous JWKS refreshes if unthrottled. Apply cooldowns/negative caching per policy, bounded retries, rate limits, and JWKS payload size caps. Never put raw unknown `kid` values into Prometheus labels, which causes **cardinality DoS**.

### 18.2. Stale Cache After Key Compromise

If K1 leaks and the AS removes public K1 from JWKS, RSs may still hold K1 in cache. Emergency response requires **trust revocation propagation**, cache invalidation/forced refresh, trust-policy versioning, acknowledgments, or failing closed on stale nodes. **Removing a key from the JWKS response does not make every RS distrust it instantaneously.**

### 18.3. Fail Closed When JWKS Is Unavailable

If the RS holds a valid cached trusted public key within its key-freshness policy, it may continue verifying offline. Without required keys/trust state, never **fall back to parse-only** or accept unverified JWTs due to JWKS timeouts. Return `401` or dependency error `503` per API contract, never authorizing the request.

### 18.4. Keep Key Sources and Token Profiles Consistent Across Retries

Never let a retry attempt use a **broader algorithm set** or switch to another issuer's keyset to bypass an initial failure. A request has **one selected trust policy** for authentication, not "try verifying with every key until one succeeds."

## 19. Do Not Conflate Algorithm Validation with Revocation and Replay

Algorithm confusion targets **forging tokens or bypassing verification**. Yet a completely valid token can also be **stolen and replayed**:

~~~text
Case A: forged JWT via key/algorithm confusion
  -> problem: token was never truly issued by a trusted AS

Case B: copied valid JWT access token
  -> problem: caller holds someone else's Bearer credential

Case C: revoked JWT access token prior to exp
  -> problem: offline RS lacks state updates
~~~

Controls must address their **exact causes**:

| Threat | Defense |
| --- | --- |
| Algorithm/key confusion | Algorithm allowlist, trusted keys, key type & purpose checks |
| Token theft via logs/XSS | HTTPS, storage hygiene, redaction, browser hardening |
| Bearer replay | Short TTL, DPoP/mTLS sender binding per threat model |
| Refresh-token reuse | AS rotation/family reuse detection |
| Revoked token at offline RS | Denylist/introspection/session version/events per SLA |
| Cross-resource access | `aud`, `scope`, tenant/object authorization |

### 19.1. DPoP Proofs Do Not Fix Broken Issuer Verification

If an RS accepts a forged access token via algorithm confusion, an attacker submitting a fresh DPoP proof **does not make the access token legitimate**. The RS must verify the access token under the right issuer policy **and** the DPoP proof/key binding per RFC 9449.

### 19.2. JWT `jti` Is Not Single-Use by Default

An access token's `jti` supports denylisting and auditing, yet Bearer access tokens are routinely used across many API calls until expiry. By contrast, `jti` inside a DPoP proof carries proof replay-prevention semantics. **Do not put every JWT through a single-use replay store just to "be safer."**

### 19.3. Opaque Tokens Have No JWS `alg` to Confuse at the RS

For opaque tokens, the RS typically queries the AS **introspection endpoint** (RFC 7662), trusts responses over an **authenticated AS–RS channel**, and checks `active`/audience/scope. It does not handle JWT signing algorithms locally; however, the system still has a threat model covering token/introspection caller auth, TLS, replay, caching, revocation, issuer trust, and API authorization. Opaque tokens **do not eliminate all key/algorithm confusion across a system**, though they change the verification model at the RS.

## 20. Common Implementation Mistakes

### 20.1. "The token says `alg=RS256`, so the AS definitely signed it."

**False.** Anyone can construct the header. Only **cryptographic verification using the right trusted AS public key** proves signature under that key; `iss`, `aud`, and type/claims validation remain required.

### 20.2. "`alg` is in the protected header, so we can trust it right away."

**False.** JWS protected headers are integrity-protected **only after signature verification succeeds**. Until then, they are **untrusted input**. You may read `alg` to **reject or check against allowed policy**, never to open new policies.

### 20.3. "HS256 is weaker than RS256, so switching to RS256 fixes everything."

**Insufficient.** Both are standardized algorithms. Bugs arise from **wrong key types, exposed secrets, or unlocked algorithm policies**, not because HS256 is an inherently broken primitive.

### 20.4. "An RSA public key can double as an HMAC secret for convenience."

**Severely wrong.** Public keys are not secret. Using one as an HMAC secret lets attackers forge MACs. Enforce typed key objects and never share key material between symmetric and asymmetric modes.

### 20.5. "Our library supports HS256 and RS256, so the app should accept both."

**False.** Library capability is not issuer trust policy. Accept only algorithms **agreed upon and configured** per issuer and token profile.

### 20.6. "`kid` in a JWT is a file path to the key."

**Never do this.** `kid` is an unverified token string, not a trusted filesystem path, SQL fragment, or remote URL. Look up via an allowlisted registry of approved IDs.

### 20.7. "`jku` and `x5u` let a JWT point to its real key."

**False.** Self-declared URLs in tokens do not prove keys belong to the AS. If used at all, bind strictly to trusted sources/policies and prevent SSRF.

### 20.8. "A well-formed embedded `jwk` is the issuer's public key."

**False.** Attackers can generate their own key pairs. DPoP proofs use embedded JWKs under a dedicated profile; access tokens must still be verified with trusted **AS keys**.

### 20.9. "One `kid=1` works across all issuers."

**False.** `kid` is not globally unique. Namespace keys by issuer and purpose to avoid cross-issuer trust confusion.

### 20.10. "`iss` is in the payload, so the RS can trust it and fetch its JWKS."

**False if skipping an allowlist.** Unverified `iss` can only route to **pre-configured trusted issuers**; never dynamically trust arbitrary URLs.

### 20.11. "If the key isn't found, just decode claims."

**Extremely dangerous.** Base64url decoding is not signature verification. JWKS/KMS errors demand failing closed, never bypassing authentication.

### 20.12. "If the algorithm doesn't match, try another algorithm."

**False.** Tokens outside issuer policy must be rejected. Never cycle through HS256/RS256/PS256/ES256 with arbitrary keys until one passes.

### 20.13. "While rotating from RS256 to PS256, allow all RSA algorithms."

**False.** Use **separate key versions, explicit `kid→alg` mappings**, and sunset deadlines rather than temporarily opening all algorithms.

### 20.14. "`alg=none` can keep the API running while the AS is down."

**False.** Systems requiring signed access tokens must never relax policy during dependency outages. Reject unverified tokens.

### 20.15. "Decrypting a JWE is equivalent to verifying a JWS."

**False.** Anyone can encrypt to a recipient's public key; decryption and AEAD tags do not prove the AS issued the claims. Nested tokens must verify the inner issuer-authenticated layer.

### 20.16. "A validly signed ID token is an access token."

**False.** OIDC ID tokens target **clients** (`aud=client_id`). RSs need access tokens with the right token type and resource audience.

### 20.17. "A DPoP proof `jwk` can verify the access token."

**False.** The proof key belongs to the client for sender verification, whereas the access token relies on AS issuer trust. Their signatures mean different things.

### 20.18. "Valid signature means `scope=orders.delete` is definitely authorized."

**False.** Scope may not match the route, `aud` or tenant may be wrong, the user may be revoked, or the order may belong to someone else. Authentication and authorization are separate.

### 20.19. "A securely signed JWT doesn't need TLS."

**False.** Bearer tokens can be stolen and replayed verbatim, and signatures do not encrypt payloads. Use HTTPS and protect client storage and logs.

### 20.20. "JWKS has no private keys, so it can't be attacked."

**False.** Public JWKSs are indeed for verification; risks come from **tampered verifier trust sources**, stale caches, issuer mix-ups, or public-key-as-HMAC-secret flaws.

### 20.21. "After updating the JWT library, we don't need algorithm tests anymore."

**False.** Library upgrades patch known CVEs, yet apps still introduce custom adapters, dynamic issuer resolution, and misconfigurations. Enforce **negative tests**.

### 20.22. "Blocking `HS256` eliminates all confusion."

**False.** `none`, wrong keysets, `jku`/embedded `jwk`, key use, nested formats, issuer/type confusion, and algorithm migration bypasses remain. Defend across every layer.

### 20.23. "`RSA-OAEP-256` is an RSA signature mode."

**False.** `RSA-OAEP-256` is a JWE key-management algorithm. RS256/PS256 are JWS signature algorithms. Do not equate them because both start with RSA.

### 20.24. "No `alg` in a public JWK means accept any algorithm."

**False.** JWK `alg` can be optional; issuers and resource servers must enforce an **independent** allowlist.

### 20.25. "A token missing `exp` is still fine if the signature passes."

**Wrong for access-token profiles requiring `exp`.** Enforce lifetime, issuer, audience, and required claims; a signature does not grant eternal validity.

## 21. Practical Scenarios: From Minor Bug to Auth Incident

**Scenario A — RS256 issuer, HS256 token in request.**

Orders API is configured with an RSA public key. A request presents `alg=HS256`.

**Assessment:** Under an RS256-only policy, reject **before creating a principal**. If a custom generic verifier feeds public RSA bytes as an HMAC secret, treat it as a critical algorithm confusion flaw and replace the verifier.

**Scenario B — JWKS URI fetched from `jku`.**

The app sees `jku=https://unknown.example/keys` and fetches keys without trust checks.

**Assessment:** Key-source injection/SSRF. Keys must come from the trusted AS JWKS registry; header URLs must never expand trust.

**Scenario C — OIDC ID token sent as API Bearer.**

A browser client's ID token has the right OP `iss` and valid RS256 signature, yet `aud=web-client`.

**Assessment:** Orders RS must reject for **wrong token type/audience**, never assuming "same issuer signature = any role." Enforce separate type/profile validation.

**Scenario D — Multi-issuer collision.**

Issuers A and B both use `kid=main`; Orders RS uses a global key map without issuer scoping.

**Assessment:** Risks picking a public key from the wrong trust domain. Isolate issuer-specific authentication managers, alg/key sets, issuer claim validation, and audiences.

**Scenario E — K1 RS256 retired, K2 PS256 active.**

Old K1 tokens remain unexpired while new K2 tokens are issued.

**Assessment:** Temporarily verify **K1→RS256** and **K2→PS256** during overlap; reject `K1→HS256`, `K2→HS256`, or other token-declared algorithms.

**Scenario F — Private signing key K1 compromised.**

Attackers can mint tokens with valid RSA signatures for the old key even while K1 is in verify-only retirement.

**Assessment:** Signing-key compromise, not just algorithm confusion. Emergency-distrust K1 on RSs, invalidate tokens per policy, and purge JWKS caches.

**Scenario G — RS only decodes JWT for user ID.**

An API Gateway passes decoded `sub` via `X-User-Id` to a backend that trusts the header.

**Assessment:** Unverified issuer signature and no authenticated delegation. The gateway must verify completely, and backends must trust only protected anti-spoofing channels/contracts or verify tokens themselves.

**Scenario H — JWE with `alg=RSA-OAEP-256`, RS grants access post-decryption.**

Attackers can encrypt self-crafted claims using Orders RS's public encryption key.

**Assessment:** JWE decryption/tag does not prove the issuer. Require a signed inner JWT or issuer authentication per profile, then check claims and permissions.

**Scenario I — Access token bound to a DPoP key.**

A client sends a DPoP proof carrying an embedded `jwk` alongside an AS-issued JWT access token.

**Assessment:** Verify two distinct key sources: access-token signature with trusted AS keys, proof signature with the client DPoP JWK, then match `cnf.jkt` and request bindings. Never promote the proof key to issuer key.

**Scenario J — Developer sets "accept any JWT alg" in test and deploys it.**

Works smoothly with any sample IdP/token.

**Assessment:** Test convenience broke production trust policy. Separate test fixtures from production configs and fail startup if allowed algorithms are not explicitly declared.

**Scenario K — Unknown `kid` when a new key wasn't prepublished.**

AS signs with K2 while RS caches only K1.

**Assessment:** Key-distribution bug; never "fix" by skipping signatures. Prepublish new keys, bound trusted JWKS refreshes, and synchronize rollouts.

**Scenario L — Legacy library accepts `alg=none`.**

An error-handling branch skips signature checks when no signature segment exists.

**Assessment:** Signature bypass. Reject under signed-access-token policy, upgrade libraries, and remove custom fallbacks.

**Scenario M — Attacker-controlled `kid` concatenated into file path.**

Verifier loads keys from a header string without registry lookup.

**Assessment:** Risks key-file path injection; treat `kid` strictly as an allowlisted opaque key ID, never a filesystem path.

**Scenario N — RS accepts JWT access tokens from two enterprise customers.**

App parses `iss`, calls discovery/JWKS URLs on arbitrary hostnames, and trusts whatever responds.

**Assessment:** Dynamic trust vulnerability. Issuers must belong to an **admin-approved allowlist**, discovery must hit only trusted endpoints, and `iss` must match post-verification.

**Scenario O — JWT signed by right AS, wrong resource audience.**

Token `aud=payments-api` hits Orders, with a coincidentally matching scope `read`.

**Assessment:** Reject `aud` mismatch. Audience policy is an **independent** security boundary alongside algorithm correctness.

**Scenario P — JWT access token copied from logs.**

Valid RS256 token replayed by an attacker before `exp`.

**Assessment:** Not algorithm confusion; it is **Bearer replay**. Redact logs, shorten TTL, revoke, and add DPoP/mTLS sender binding where appropriate.

**Scenario Q — Opaque token mistaken for JWT because it contains dots.**

Application attempts Base64url decoding instead of introspection per contract.

**Assessment:** Format confusion. Token format is governed by the **client/issuer/resource contract**, not dot counts; route to the opaque introspection path.

**Scenario R — Proxy trusts client-forged `X-Verified-JWT: true`.**

Backend trusts the header and skips verification.

**Assessment:** Not pure algorithm confusion, yet produces the same authentication bypass. Strip/overwrite caller headers at trusted gateways, protect mTLS/internal assertions, and verify provenance.

**Scenario S — RS receives JWS(JWE) and verifies only the outer layer.**

AS signature over the ciphertext is valid, yet inner claims fail `exp` or `aud`.

**Assessment:** Incomplete nested token validation. Decrypt the inner JWE, check AEAD tags, claims, and resource authorization.

**Scenario T — Issuer signs with PS256 while RS contract is RS256-only.**

PS256 signature is mathematically valid and library-supported.

**Assessment:** RS rejects until a **migration policy** exists. This is a contract mismatch requiring coordinated rollout, not a reason to open all algorithms.

**Scenario U — JWT client assertion verified with AS public key.**

OAuth client sends an assertion to the token endpoint; AS checks it with the AS's own key instead of the registered client key.

**Assessment:** Wrong key domain. Client assertions require keys from **client registration**, validating `iss`/`sub`/`aud`/`exp`/`jti` per assertion profile. Never use the issuer access-token signing key everywhere.

**Scenario V — Logout occurred, yet RS still accepts verified JWT.**

RS256 algorithm is fine and `exp` hasn't elapsed, even though the user logged out.

**Assessment:** Passing crypto verification does not reflect revocation state. Implement state/revocation SLAs or short-lived ATs rather than tweaking algorithms for logout.

## 22. Detection and Observability Without Leaking Tokens

Measure events at **the exact validation boundaries**:

~~~text
jwt_algorithm_not_allowed_total
jwt_key_type_mismatch_total
jwt_untrusted_issuer_total
jwt_unknown_kid_total
jwt_jwks_refresh_failures_total
jwt_issuer_mismatch_total
jwt_audience_mismatch_total
jwt_signature_invalid_total
jwt_token_type_invalid_total
jwt_nested_format_invalid_total
jwt_token_rejected_expired_total
jwt_bearer_replay_suspected_total
jwt_revoke_state_unavailable_total
~~~

### 22.1. Never Emit Raw `alg`/`kid` as Unbounded Metric Labels

Attackers can craft headers with endless long/unique `kid` values. Using untrusted `kid` in metric labels triggers **cardinality exhaustion**. Bucket into `known_key_alias`, `unknown`, or `not_allowed`; normalize `alg` into fixed categories as well.

### 22.2. Never Log Raw JWTs or HMAC Secrets

JWT access tokens, refresh tokens, client assertions, ID tokens, and DPoP proofs can contain **credentials or PII**. Logs should contain only non-secret correlation IDs, route categories, known issuer aliases, failure categories, timestamps, rate-limit signals, and permitted trusted key-version aliases.

### 22.3. High-Priority Alert Signals

- Sudden spikes in JWTs carrying non-allowlisted `alg` values;
- Rising unknown `kid` values paired with JWKS refresh storms;
- Elevated JWT signature failures following rotation/migration;
- Any token succeeding under an algorithm **outside issuer policy** (treat immediately as an incident);
- Services receiving ID tokens or DPoP proofs on Bearer access-token paths;
- Unapproved modifications to JWKS or trust configuration;
- Verifier configs missing `allowedAlgorithms` or enabling unsupported algorithms.

**Do not treat every invalid JWT as proof of a successful attack.** Correlate allow/deny decisions, deployments, and traffic sources to distinguish probing, buggy clients, and compromised credentials.

### 22.4. Error Contract for Callers

Never return internals like "public key K1 was misused as an HMAC secret." For invalid tokens, typically return **`401` and `invalid_token` per RFC 6750** without leaking keys, secrets, claims, or stack traces. When an authenticated principal **lacks scope**, return **`403`/`insufficient_scope`** per API contract. JWKS/KMS outages can return dependency errors, **never becoming allow decisions**.

## 23. Incident Response When Algorithm Confusion Exploitation Is Suspected

This can constitute **issuer impersonation**, so prioritize stopping the API from accepting non-AS tokens:

~~~mermaid
flowchart TD
    A["Detect tokens accepted with\npolicy-violating alg/key"] --> B["Stop flawed verification path\nand fail closed"]
    B --> C["Identify affected issuers, RS nodes,\nkey types, and token profiles"]
    C --> D["Deploy verifier with allowlist\nand typed trusted keys"]
    D --> E["Verify deployments/caches/trust versions\nacross all instances"]
    E --> F["Audit affected access, privileges,\nrequests, and data"]
    F --> G["Revoke/suspend grants or keys\nif exposed/compromised per findings"]
    G --> H["Negative tests, monitoring,\npost-incident hardening"]
~~~

### 23.1. Classify the Incident Before Rotating Every Key

| Scenario | Primary Fix |
| --- | --- |
| Public RSA key used as HMAC secret | Fix verifier/key-type/algorithm allowlist; assess forged tokens (public key was already public) |
| Private AS signing key leaked | **Emergency distrust signing key**, rotate, handle real/forged JWTs |
| HMAC shared secret leaked | Rotate/disable shared secret at AS and all verifiers; block old-secret tokens |
| Trusted JWKS replaced with attacker keys | Restore trusted source, invalidate caches, enforce integrity/transport controls |
| `jku` made RS fetch attacker JWKS | Block dynamic trust/SSRF, patch code, audit affected traffic |
| OIDC ID token accepted at API | Fix type/audience validation, investigate cross-token usage |

**Never claim "rotating the RSA key fixes HS/RS confusion"** if code still accepts the new public key as an HMAC secret. **The root cause is verifier policy**, which must be fixed and tested.

### 23.2. Investigate Impact Without Adding Risk

- Identify JWT requests **accepted** with disallowed algorithms if audit logs classify them.
- Cross-check `sub`, `scope`, API methods, tenant IDs, and accessed data from trusted logs.
- Never paste raw tokens into incident tickets, dashboards, or chats; store evidence under secret/retention policies.
- When forged JWTs are suspected, audit resulting side effects—not just 401/403 counts.
- Coordinate AS owners, RS/API owners, and security/SRE teams to verify **every instance** runs the new verifier policy.

### 23.3. Why Might Tokens/Grants Need Revocation Even After Fixing the Verifier?

Algorithm confusion may have let attackers call unauthorized APIs, modify permissions, or create persisted records. Once the forgery path is closed, evaluate **compromised sessions, grants, stored secrets, data integrity**, and lingering permissions; patching the JWT library alone does not undo prior side effects.

### 23.4. Post-Remediation Verification

1. Tokens signed by the right issuer and allowed algorithm still work.
2. `HS256` tokens fail on an RS256-only policy.
3. `alg=none`, wrong issuers, wrong key types, untrusted `jku`, and bad signatures fail.
4. No parse-only fallbacks remain in error paths.
5. ID/DPoP/assertion tokens fail at API access-token endpoints.
6. JWKS outages and key rotations never widen algorithms or key sources.
7. All RS instances/regions report the expected trust-policy version.

## 24. Negative and Regression Test Matrix

For JWT security, a single **positive test** ("valid token returns 200") is inadequate. Algorithm confusion almost always hides in **negative paths**: malformed token formats, out-of-policy algorithms, cross-issuer keys, stale JWKS, or decoder fallbacks. Test suites must prove **zero authenticated principals or side effects** follow any failure.

### 24.1. Signature and Algorithm Policy

| Test Case | Expected Outcome |
| --- | --- |
| Token from trusted AS, `alg=RS256`, valid signature, matching profile | Passes cryptographic check; proceeds to claims/authorization |
| `alg=HS256` JWT sent to RS256-only resource server | Rejects algorithm before creating principal |
| `alg=none` JWT with empty/missing signature | Rejects because signed-AT profile requires signature |
| `alg=PS256` JWT when issuer policy allows only RS256 | Rejects out-of-allowlist algorithm without auto-accepting |
| `alg=ES256` JWT with trusted RSA key | Rejects key-type/algorithm mismatch |
| `alg=RS256` JWT when verifier holds only HMAC secret | Rejects mismatch without trying HS256 |
| `alg=RS256` JWT with invalid signature | Rejects |
| `alg=RS256` JWT with modified header/payload | Rejects signature |
| JWT header `alg` altered while keeping old signature | Rejects |
| Truncated/malformed JWT segments | Rejects parsing/format |
| `alg` null/absent in signed JWS profile | Rejects |
| Unknown/unsupported `alg` string | Rejects without fallback |
| Wrong-case `alg` differing from registry identifier | Rejects under exact matching |
| Low-entropy or hard-coded HMAC secret | Security config review fails; block deploy |
| Public RSA key bytes passed into HMAC API | Security regression test fails |
| Single RSA verification key allowed for any algorithm | Policy test fails if profile mandates 1 key → 1 alg |
| JWT with `crit` naming unsupported extension | Rejects per JOSE rules |
| JWT with `b64=false` outside allowed profile | Rejects |
| JWT with detached payload when API allows only standard Compact JWT | Rejects |

### 24.2. Key Selection, Issuer, and JWKS Trust

| Test Case | Expected Outcome |
| --- | --- |
| Valid JWT `kid`, key belongs to right AS | Verifies if remaining checks pass |
| Nonexistent JWT `kid` in trusted issuer keyset | Rejects after bounded trusted refresh |
| JWT shares `kid` with another issuer's key | Never picks wrong issuer |
| Duplicate `kid` with differing key bytes | Rejects ambiguous mapping |
| Attacker-supplied public `jwk` in JWT | Never trusted as AS verification key |
| JWT `jku` pointing to attacker host | Never fetches arbitrary URL or adds trust |
| JWT `x5u` pointing to non-allowlisted endpoint | Never fetches/trusts arbitrary certificate |
| JWT `kid` containing path-traversal-like string | Never used as filesystem path |
| JWT `kid` containing abnormally long string | Rejects or bounds parsing; no OOM |
| JWT `iss` pointing to unknown URL outside allowlist | Rejects; no dynamic discovery |
| JWT `iss` for issuer B signed validly by key B when API trusts only A | Rejects issuer mismatch |
| JWK with `use=enc` used to verify JWS | Rejects purpose mismatch |
| JWK `kty=oct` appearing in RSA-only signer registry | Rejects key-type mismatch |
| Trusted JWK omits optional `alg`, token `alg` outside policy | Rejects via explicit allowlist |
| Header `kid` spoofing a retired/compromised key | Never re-enables trust state |
| Invalid JWKS TLS certificate | Distrusts public key source |
| JWKS returns private key parameters | Security validation fails/incident; never publish |
| JWKS refresh from token-supplied URL | Integration test confirms **zero outbound requests** |
| JWKS unknown-`kid` flood | Rate-limited/bounded retries; no refresh storm or label explosion |

### 24.3. Token Type, Claims, and Authorization

| Test Case | Expected Outcome |
| --- | --- |
| RS256 JWT with valid signature, wrong `iss` | Rejects |
| RS256 JWT with valid signature, missing/wrong `aud` | Rejects |
| RS256 JWT with valid signature, expired `exp` | Rejects |
| RS256 JWT with valid signature, future `nbf` | Rejects per clock policy |
| RS256 JWT with valid signature, `iat` far in future | Rejects per policy |
| JWT `exp - iat` exceeds max access-token TTL | Rejects if profile enforces |
| JWT lacks `typ=at+jwt` when RFC 9068 profile mandates it | Rejects token type |
| OIDC ID token with client `aud` sent to Orders RS | Rejects token type/audience |
| JWT client assertion sent to Orders API | Rejects assertion-as-AT |
| DPoP proof JWT sent as OAuth access token | Rejects proof-as-AT |
| Validly signed AT JWT lacking `scope=orders.read` | Rejects resource action |
| Valid-scope AT JWT targeting another tenant's order | Rejects object authorization |
| Valid algorithm/claims AT whose grant was revoked | Rejects per revocation SLA |
| Old rotated refresh token replayed at token endpoint | AS handles reuse/family state |
| Unverified JWT promotes `sub=admin` to principal before crypto check | Test detects and confirms zero principal created |
| Bearer access token JWT sent legitimately multiple times | No false-positive single-use `jti` failure |
| DPoP proof `jti` replayed within window | Rejects proof replay |
| DPoP proof key mismatches AT `cnf.jkt` | Rejects sender binding |

### 24.4. Nested JWS/JWE and Encryption Algorithms

| Test Case | Expected Outcome |
| --- | --- |
| StE outer JWE decrypts cleanly, inner JWS signature valid | Proceeds with token validation |
| StE outer JWE decrypts cleanly, inner JWS self-signed by attacker | Rejects issuer signature |
| StE outer JWE decrypts cleanly, inner `alg=none` | Rejects |
| StE outer `alg=RSA-OAEP-256`, `enc=A256GCM` per policy | Accepts crypto layer if recipient key matches |
| Outer JWE has out-of-allowlist `enc` | Rejects without decrypting arbitrarily |
| JWE uses wrong recipient private key | Rejects |
| Tampered JWE GCM tag/ciphertext/AAD | Rejects |
| Valid JWE `alg=dir` with empty encrypted-key segment | Handles per profile; never mistakes for `none` |
| Inner JWS stripped from JWE and sent to nested-only endpoint | Rejects wrong token profile |
| EtS outer JWS verifies, inner JWE decryption fails | Rejects |
| EtS verifies outer JWS alone and allows API | Integration security test fails |
| Nested object declares `cty=JWT` without valid inner JWT | Rejects |
| Nested object exceeds allowed nesting depth | Rejects |
| JWE `zip` expands beyond payload size limit | Rejects per resource limits |

### 24.5. Key Lifecycle, Availability, and Incidents

| Test Case | Expected Outcome |
| --- | --- |
| Normal K1→K2 RS256 rotation | Both unexpired K1 JWTs and new K2 JWTs verify within window |
| Controlled RS256 K1→PS256 K2 migration | K1 accepts only RS256; K2 accepts only PS256 |
| Migration token uses HS256 with K1/K2 | Rejects |
| Emergency distrust of key K1 | K1-signed JWTs rejected despite unexpired `exp` |
| RS caches public K1 after emergency distrust | Stale node must not silently allow |
| JWKS outage with valid cached trusted key | Handled strictly per cache policy |
| JWKS outage with no valid key | Fails closed |
| Unknown `kid` causes refresh failure | Never bypasses signature |
| Parser exception or unsupported `alg` | Never falls back to Base64 decode-only |
| Backwards-compatibility "try all algs" branch | Regression test fails |
| Config omits required `allowedAlgorithms` | Fails startup/config validation per design |
| Spring/Nimbus library version upgrade | Security regression tests execute and pass |
| Sign/verify key has wrong `key_ops` | Rejects operation |
| DPoP/ID token key confused with AS issuer key | Rejects cross-purpose key |
| Valid token yet RS stops checking audience post-upgrade | Integration test fails |

### 24.6. Illustrative JUnit 5 Test for the Policy Gate

This is a **policy-layer unit test** for Section 14, not proof the JWT library verified signatures:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import org.junit.jupiter.api.Test;

public final class TrustedJwtAlgorithmPolicyTest {
    private final TrustedJwtAlgorithmPolicy policy =
        new TrustedJwtAlgorithmPolicy(
            "https://auth.example.com",
            Map.of(
                "as-rsa-k1",
                new TrustedJwtAlgorithmPolicy.KeyRecord(
                    "https://auth.example.com",
                    "as-rsa-k1",
                    "RS256",
                    "RSA",
                    true
                )
            )
        );

    @Test
    void onlyRegisteredRsaAlgorithmCanPassMetadataGate() {
        assertNotNull(policy.requireAllowedJwsHeader(
            "RS256", "as-rsa-k1"));

        assertThrows(SecurityException.class,
            () -> policy.requireAllowedJwsHeader(
                "HS256", "as-rsa-k1"));
        assertThrows(SecurityException.class,
            () -> policy.requireAllowedJwsHeader(
                "none", "as-rsa-k1"));
        assertThrows(SecurityException.class,
            () -> policy.requireAllowedJwsHeader(
                "PS256", "as-rsa-k1"));
        assertThrows(SecurityException.class,
            () -> policy.requireAllowedJwsHeader(
                "RS256", "untrusted-key"));
    }

    @Test
    void unknownKeyAndInvalidHeaderCannotBecomeAuthentication() {
        assertThrows(SecurityException.class,
            () -> policy.requireAllowedJwsHeader(
                "RS256", null));
        assertThrows(SecurityException.class,
            () -> policy.requireAllowedJwsHeader(
                "RS256", ""));
    }
}
~~~

**Add integration tests** with real signed JWTs from a test AS, trusted JWKs, `NimbusJwtDecoder`, invalid JWTs with altered `alg` headers, misconfigured key sets, and the Spring Security request pipeline. Policy unit tests alone cannot catch library-level verification flaws or broken JWKS caching.

## 25. Security Code Review Checklist

Critical questions when reviewing a **Resource Server JWT verifier**:

1. Where are **trusted issuers** allowlisted? Can token `iss` add issuers dynamically?
2. Are **allowed algorithms** configured per issuer/token profile or read from untrusted headers?
3. Are **typed key objects** used, validating `kty`, `use`, `key_ops`, and curve/size?
4. Is any signing key accepted for **multiple algorithms** without a policy mapping?
5. Are **RSA public key bytes ever used as an HMAC secret**, or symmetric/asymmetric checks mixed?
6. Is JWT `alg=none` rejected on signed-access-token paths?
7. Do unknown `alg`/`kid` values **fail closed** instead of falling back to parse-only?
8. Is `kid` ever concatenated directly into file paths, SQL statements, or URLs?
9. Is `jku`, `x5u`, or embedded `jwk` ever fetched/trusted dynamically?
10. Does the JWKS URI come from **trusted issuer metadata/config** with TLS checks and bounded refreshes?
11. Are key lookups namespaced by **issuer, purpose, algorithm, and `kid`**?
12. In multi-issuer setups, is `iss` matched **post-signature-verification** against the chosen issuer?
13. Does key rotation provide separate prepublish/retired overlap and emergency distrust?
14. Does `typ`/token profile block ID tokens, client assertions, and DPoP proofs from acting as access tokens?
15. For nested JWTs, are **both layers decrypted/verified** per profile?
16. Are JWS `alg` and JWE `alg`/`enc` validated separately?
17. Are **token length, nesting depth, decompressed size, and critical headers** bounded?
18. Are `iss`, `aud`, `exp`, `nbf`, `iat`, and max lifetime validated?
19. Does authority mapping from `scope`/`scp` follow the profile without applying unverified claims?
20. Does business authorization check **tenant, order owner, and operation** post-authentication?
21. Are token revocation and sender constraints (DPoP/mTLS) enforced when risk requires?
22. Is JWT signature verification ever bypassed when KMS/JWKS is unavailable or times out?
23. Do tests include **negative cases** for HS/RS confusion, `none`, wrong issuer, key injection, and stale caches?
24. Do logs/metrics avoid raw JWTs, shared secrets, private keys, and unbounded `kid` labels?
25. Are JWT/JOSE library security advisories tracked and tested on version upgrades?
26. When multiple token formats are supported, does **each endpoint enforce one clear policy** instead of a try-everything fallback?
27. Is there an **incident, compromise, and forced trust withdrawal** runbook across the RS cluster?
28. Does the team understand **signed ≠ encrypted ≠ authorized ≠ not revoked**?

### 25.1. Pre-Deployment Decision Rule

If any answer is "unknown" for **trusted issuer key source**, **algorithm allowlist**, or **whether crypto verification fails closed**, the system is not production-ready. Those uncertainties directly expose the API to **forged access tokens**.

### 25.2. Conditionally Acceptable Practices

Supporting multiple algorithms, keys, or issuers **is not inherently wrong** when intentionally required and partitioned by trust policy. Using HS256 **is not inherently wrong** when secret custody and trust domains fit. What is unacceptable is **letting tokens widen trust** beyond configured policy.

## 26. Decision Flow When Receiving an Untrusted JWT

The diagram below summarizes defense layers from **token format** to **API permission**. It does not replace code or a JWT library; instead it highlights where **unverified data** may act as a hint and where **trusted configuration** must govern.

~~~mermaid
flowchart TD
    A["Receive credential from HTTP request"] --> B{"Valid credential/profile\npermitted by endpoint?"}
    B -->|No| X["Reject / fail closed"]
    B -->|Yes| C["Select issuer policy from\ntrusted allowlist/config"]
    C --> D["Parse JOSE header with bounds\n(do not trust claims/header)"]
    D --> E{"alg, kid, kty, use,\nkey source match policy?"}
    E -->|No| X
    E -->|Yes| F["Verify JWS signature\nusing trusted issuer key"]
    F --> G{"Signature valid?"}
    G -->|No| X
    G -->|Yes| H["Check typ, iss, aud,\nexp, nbf, iat, scope"]
    H --> I{"Claims match contract?"}
    I -->|No| X
    I -->|Yes| J["Check revocation / DPoP / mTLS\nif required by profile"]
    J --> K{"Valid state and sender?"}
    K -->|No| X
    K -->|Yes| L["Business authorization:\ntenant / owner / action"]
    L --> M{"Authorized?"}
    M -->|No| X
    M -->|Yes| N["Allow API request"]
~~~

**For nested JWE(JWS),** add **recipient decryption/AEAD verification** before processing the inner JWS. **For opaque tokens**, replace JWS verification with an **authenticated introspection response** per contract. **Never apply the JWS flowchart mechanically** to every token format.

### 26.1. Where Are Unverified Hints Permitted?

Unverified `alg`, `kid`, and `iss` may be read **only to select an existing allowlisted branch**, which must reject if anything mismatches. Never:

- Use unverified `scope` to call internal services with admin rights;
- Use `iss` as a non-allowlisted dynamic URL;
- Use `kid` as a file path;
- Let `alg` authorize HMAC/RSA outside issuer policy;
- Treat a self-declared `jwk` as a trusted issuer key;
- Treat successful JWE decryption as issuer authentication.

### 26.2. Positive Verification Does Not End Authorization

Only after the signature verifies under the right key/alg can the RS inspect claims. Yet `scope=orders.read` is only a **coarse permission boundary**; access to the **specific order** and **specific tenant** must still be checked. When users are revoked or grants change, rely on updated state/TTL policies rather than the fact a JWT once had a valid signature.

### 26.3. When Unsure of Token Format, Do Not Guess by Dot Count

An opaque token can contain `.` characters, a nested JWE has five segments, and a JWS has three. **Format is a contract** between issuer, client, and resource—not a license for parsers to try every decoder. Each endpoint must know whether it expects a Bearer signed JWT, opaque introspection token, DPoP-bound JWT, or approved nested format.

## 27. Self-Check Questions

**Q1.** What is algorithm confusion?

**Answer:** A flaw where a verifier **selects or interprets an algorithm/key based on unverified token-supplied data** instead of trust policy—for example, expecting RS256 yet letting a token switch to HS256 and using RSA public key bytes as the HMAC secret.

**Q2.** Why isn't HS256 inherently weaker than RS256?

**Answer:** HS256 uses HMAC-SHA-256 with a strong **shared secret**; RS256 uses RSA signatures with public/private keys. Both are secure within their proper profiles. Typical bugs occur when the **secret is not actually secret** (an RSA public key used as HMAC secret) or when shared secrets cross trust boundaries.

**Q3.** If a JWT has `alg=RS256`, can we immediately trust it came from the AS?

**Answer:** No. Headers are sender-controlled; verify the signature with a **trusted AS public key** under issuer-specific algorithm/key policy, then validate claims.

**Q4.** Why is `kid` not proof of a trusted key?

**Answer:** `kid` is only a token-supplied identifier/hint. The public key must reside in the **trusted issuer JWKS/registry** with matching purpose/alg/key type; `kid` can collide across issuers.

**Q5.** If a JWT has `jku=https://attacker.example/jwks`, should the RS fetch and verify with it?

**Answer:** Never use arbitrary `jku` values as trust sources. If a profile permits `jku`, enforce an independent **allowlist and trust binding**; otherwise ignore or reject per profile, and prevent SSRF.

**Q6.** What does `alg=none` mean and when must it be rejected?

**Answer:** It denotes an unsecured JWS under JOSE for specialized contexts. **Signed OAuth JWT access tokens** require issuer signature authentication and must **reject `none`**.

**Q7.** In JWE, are `alg=RSA-OAEP-256` and `enc=A256GCM` signing algorithms?

**Answer:** No. JWE `alg` handles key management and `enc` handles content encryption. JWS signatures use `RS256`, `PS256`, `ES256`, HMAC, or other profile-approved algorithms.

**Q8.** Is decrypting a JWE containing `scope=admin` enough to authorize an API call?

**Answer:** No. Public-key recipient encryption does not prove the issuer; require a **trusted issuer signature or alternate source-authentication profile**, plus audience, scope, expiry, tenant, and revocation checks.

**Q9.** Why do DPoP proofs carry an embedded JWK while access tokens must not trust arbitrary embedded JWKs?

**Answer:** A DPoP proof JWK proves **the client holds the proof key** per RFC 9449 and binds to the access token via `cnf.jkt`. The access token **must be AS-issued** and verified independently against AS keys or introspection.

**Q10.** When migrating from RS256 to PS256, should we set `allowedAlgorithms = all`?

**Answer:** No. Use explicit key versions/trust policy—e.g., **K1→RS256** during overlap and **K2→PS256** for new tokens—with a sunset deadline, never opening HS256/ES256/`none` at the header's whim.

**Q11.** What if a token carries a valid signature for issuer A while claiming `iss=B`?

**Answer:** Reject issuer mismatch. A public key selected for trusted issuer A does not prove B issued the token. Never let `iss` claims create trust for B.

**Q12.** An OIDC provider's ID token is signed with the same key as access tokens. Can Orders API accept it?

**Answer:** Never accept solely on valid signature. ID tokens target the **OIDC client** (typically `aud=client_id`), not an OAuth access token for Orders RS. Enforce token type/profile, audience, and OAuth scopes.

**Q13.** Can a JWT with valid signature, `aud=payments-api`, and `scope=orders.read` enter Orders API?

**Answer:** No. Audience binds the **intended resource** independently of scope; wrong `aud` must be rejected.

**Q14.** During a JWKS outage, can we decode claims to keep serving requests?

**Answer:** No. Use valid cached trusted public keys per policy or return errors; never grant access when tokens cannot be verified.

**Q15.** An RS256 token hasn't reached `exp`, yet signing key K1 was compromised. Should we accept it until expiry?

**Answer:** Not automatically. Execute emergency distrust/incident response; compromised K1 lets attackers forge validly signed tokens, even with backdated `iat`.

**Q16.** Does fixing algorithm confusion stop stolen access tokens from being replayed?

**Answer:** No. Fixing algorithm confusion stops forged tokens via that path. Real Bearer tokens can still be copied; use TLS, storage hygiene, TTLs, revocation, and sender binding per threat model.

**Q17.** Why can't you tell whether code `jwt.getClaims()` is safe just by looking at that call?

**Answer:** You must verify claims are returned **only after cryptographic verification under trusted issuer policy**. Some APIs parse/decode JSON without verifying; promoting their output to an authenticated principal causes a bypass.

**Q18.** Is checking `kty=RSA` safe enough?

**Answer:** No. You still need trusted issuer, allowed `alg`, key size/purpose, the right public key, signature verification, and claims/authorization checks. An attacker's RSA key also has `kty=RSA`.

## 28. References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS signatures, protected headers, signing inputs, and key identification.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS, `kty`, `kid`, `use`, `key_ops`, and key-management metadata.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): HMAC, RSA, RSA-PSS, ECDSA, and JWE encryption/key-management algorithm identifiers.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): Claims `iss`, `aud`, `exp`, `nbf`, `iat`, `jti`, and signed/encrypted/nested JWTs.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): **Algorithm verification**, one algorithm per key, key/issuer validation, explicit typing, cross-JWT confusion, and related attacks.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `at+jwt`, expected claims, issuer/audience validation, and RS behavior.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/RS/client roles, access/refresh token semantics, and scopes.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): Issuer metadata/JWKS URI discovery in trusted configurations.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): Token security, theft, client authentication, and sender constraints.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential transport, TLS, and `invalid_token`/`insufficient_scope` semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): Revocation endpoints and token lifecycle.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Opaque token introspection, caller authentication, and token state validation.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): JWT client assertions and the distinction between issuer and client key trust.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): Proof JWK, `dpop+jwt`, `cnf.jkt`, HTTP request binding, and replay checks.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): Certificate-bound access tokens and mTLS client authentication.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE `alg` vs. `enc`, encryption recipients, and nested content.
- [RFC 7797 — JWS Unencoded Payload Option](https://www.rfc-editor.org/rfc/rfc7797): `b64=false`, critical headers, and signing input semantics.
- [RFC 8037 — CFRG Elliptic Curve Algorithms for JOSE](https://www.rfc-editor.org/rfc/rfc8037): OKP/EdDSA key types in JOSE.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token validation, signing algorithms, client audience, and `nonce`.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT signature validation, JWK Set URI, issuer/time/audience validators, and authorities.
- [Spring Security — OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): Authenticated introspection model instead of local JWT verification.
- [OWASP JSON Web Token for Java Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html): JWT security pitfalls, algorithm/key validation, storage, and revocation.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): Token validity does not replace object-level permissions.

**Remember:** **Algorithm confusion** occurs when an unverified JWT gets to control **which algorithm, key type, or key source** the verifier uses. The classic case is **RS256→HS256** in a flawed verifier, treating a public RSA key as an HMAC secret; related variants include `alg=none`, `kid`/`jku`/embedded `jwk` injection, issuer/key mix-up, and JWS/JWE/token-type confusion. Defenses rest on **issuer-specific algorithm allowlists, typed trusted keys, key purpose/rotation policies, full signature verification, explicit token typing, issuer/audience/time/scope checks, and fail-closed behavior**. A valid signature still **does not guarantee** a token is unrevoked, unstolen, or authorized for the target resource; the Resource Server must still enforce **sender binding/revocation where needed and business authorization**.
