# Key Confusion

## 1. What Is Key Confusion and Why Is It Dangerous in Token Security?

Within the **Threats** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson examines **key confusion**: a flaw occurring when a token verifier confuses **the key, algorithm, key source, key purpose, or trust domain**. Consequently, a token not signed by an authorized authority can be treated as trustworthy, or a token meant for a different protocol/recipient can be wrongly accepted.

In OAuth 2.0/OpenID Connect (OIDC), an Authorization Server (AS)/OpenID Provider (OP) can sign JWT access tokens or ID tokens. Resource Servers (RSs) and Relying Parties (RPs) must verify them using **the right trusted key in the right context**. If a verifier lets the JWT decide which key to use, the trust boundary is inverted.

System example:

~~~text
Authorization Server (AS)
    Private signing key K_AS
        |
        +--> signs JWT access token
                     |
                     v
                 Orders API
        trusted issuer + trusted public JWKS
                     |
                     v
           signature + claims + action/resource policy
~~~

A flawed design might do:

~~~text
Attacker-sent JWT
    |
    +--> header alg selects algorithm
    +--> header kid selects key
    +--> header jku selects key download location
    |
    v
Verifier trusts these fields as policy
    |
    v
Forged token is ALLOWED
~~~

**Core principle:** *A JWT header is untrusted data until the entire JWT is verified. It may assist in locating a key **within a keyset the application already trusts**, but it must never create trust roots, accepted algorithms, or access permissions.*

### 1.1. Typical Consequences

- **Token forgery:** an attacker produces a signature/MAC accepted by the verifier due to key-type or algorithm confusion.
- **Issuer/tenant mix-up:** issuer A's key is used to accept a JWT claiming issuer B.
- **Token-type confusion:** an ID token, DPoP proof, or client assertion is accepted as an OAuth access token.
- **Key-purpose confusion:** a client's public key used for verifying client assertions becomes a trusted key for AS access tokens.
- **Fetching keys from untrusted sources:** `jku`, `x5u`, or `jwk` in the header tricks the verifier into trusting an attacker's key.
- **SSRF/arbitrary redirection:** the verifier downloads keys from a URI declared in an unverified token.
- **Fail-open when keys are missing:** the system skips verification or falls back to a default key outside trust policy.

Not every flaw lets an attacker bypass a well-configured system. **Exploitability depends on the verifier and independent controls.**

### 1.2. What You Will Learn

After this lesson, you will be able to:

1. Distinguish **key confusion**, **algorithm confusion**, **key substitution**, **key compromise**, and **cross-JWT confusion**.
2. Explain how `alg`, `kid`, `jwk`, `jku`, `x5u`, `x5c`, `crit`, `typ`, and `cty` affect JOSE verification.
3. Understand the risk of confusing RSA/EC/OKP public keys with HMAC secrets—especially `RS256` processed as `HS256`.
4. Design **trusted issuer → trusted key set → allowed algorithm → expected token type/audience**.
5. Isolate key sets across issuers, tenants, OAuth clients, DPoP holders, AS/RP/RS roles, and environments.
6. Apply Spring Security/Nimbus JWT decoders with **server-enforced policy** rather than caller-selected headers.
7. Build a test matrix covering key confusion, key rotation, JWKS caching, and fallback paths.
8. Respond when a system is discovered to have accepted JWTs under the wrong key.

## 2. Distinguishing Frequently Conflated Concepts

| Concept | Core Failure | Example |
|---|---|---|
| **Key confusion** | Verifier selects or applies the **wrong key** | An OAuth client's key is used to verify an issuer access token |
| **Algorithm confusion** | Verifier lets the token switch algorithms/key usage | Switches from asymmetric signature to symmetric MAC against policy |
| **Key substitution** | Trusted key source is swapped for another key | `jku` points to attacker's JWKS and verifier trusts keys there |
| **Key compromise** | Attacker holds private key, HMAC secret, or signer access | Private AS signing key is copied from a backup |
| **Cross-issuer confusion** | Another issuer's key/token is accepted | Shared `kid` across two issuers causes wrong lookup |
| **Cross-JWT confusion** | Token meant for **one purpose** is accepted for another | ID token accepted by an API as an access token |
| **Audience confusion** | Token meant for another resource/client is accepted | `aud=payments` yet Orders API ALLOWS |
| **Key rotation error** | Old/new keys or caches are mismanaged | Verifier keeps trusting an emergency-blocked key |

These flaws **can interlock**, yet are not identical.

For example, if an attacker actually steals the **AS private signing key**, forged tokens can pass even when the verifier picks the right key. That is **key compromise**. Conversely, if the attacker holds only **their own private key**, yet the verifier lets the token declare the attacker's public key as the trust anchor, that is **key substitution/key confusion**.

### 2.1. Roles in OAuth 2.0/OIDC

~~~text
AS / OP:
    Issues and may sign access tokens and ID tokens.
    Protects private signing keys.

RS:
    Receives access tokens to protect APIs.
    Trusts the right public verification key or introspection service.

OAuth Client / RP:
    Initiates flows; may hold a client authentication key.
    RP verifies ID tokens per OP and client registration.

DPoP holder:
    Holds private key to prove sender possession.
    This is NOT an OP signing key.
~~~

Seeing "RSA" on both key pairs **does not make them interchangeable**. Role, issuer, audience, algorithm, key purpose, and registration must all align.

### 2.2. JWS, JWE, and JWT Are Not a Single Algorithm

- **JWT** is a claim-set format; it may be protected by JWS/JWE or another profile.
- **JWS** uses digital signatures or MACs to protect data integrity and origin.
- **JWE** provides authenticated encryption under JOSE mechanisms.
- **JWKS** is a set of JSON Web Keys, typically **public verification keys** for an AS/OP.

**Signing does not mean encryption.** A JWS JWT normally has a readable payload after Base64url decoding; JWS `alg` and JWE `alg`/`enc` have different semantics. Never use a JWE decryption key as a JWS verification secret.

## 3. Proper Trust Chain: Never Let a JWT Choose Its Verifier

A secure Resource Server should start from **pre-trusted configuration**:

~~~mermaid
flowchart TD
    A[Incoming OAuth access token] --> B[Trusted API resource configuration]
    B --> C[Expected issuer and trusted metadata/JWKS]
    C --> D[Allowed algorithms and appropriate key types]
    D --> E[Select matching key from this trusted set]
    E --> F{Signature or MAC valid?}
    F -- No --> X[Reject]
    F -- Yes --> G[Validate iss, aud, typ/profile, exp/nbf, scope]
    G --> H{Token is suitable for this API?}
    H -- No --> X
    H -- Yes --> I[Authorization: subject/action/resource/tenant]
    I --> J{Permission granted?}
    J -- No --> X
    J -- Yes --> K[Allow]
~~~

This diagram is a **decision model**. A library may parse headers to look up a key prior to signature checks—technically necessary—yet **that never grants headers authority to alter issuer, JWKS URL, or algorithm policy**.

### 3.1. Trusted vs. Untrusted Inputs

| Data | Pre-Verification Status | Proper Usage |
|---|---|---|
| Route/resource server config | Trusted when properly managed | Defines issuer, expected audience, allowed `alg` |
| OAuth/OIDC issuer metadata | Trusted after valid discovery/issuer/TLS/source checks | Supplies permitted `jwks_uri` |
| Client registration | Trusted when updated through authenticated workflows | Defines client JWKS/auth method |
| JWT protected header `kid`, `alg` | **Untrusted** | Selects keys/`alg` strictly within locked-down policy |
| JWT header `jku`, `x5u`, `jwk` | **Untrusted** | Never grants authority to these sources/keys |
| JWT claims `iss`, `aud`, `sub`, `scope` | **Untrusted** | Used for decisions only post-crypto-verification |
| Public JWKS from attacker URL | Untrusted | Never add to key set just because JWT asks |
| Security key blocklist/epoch | Trusted with valid source, version, and freshness | Removes revoked/compromised keys |

### 3.2. Crucial Rule for Multiple Issuers

An API can accept **multiple issuers**, provided it enforces an **allowlist** and bindings:

~~~text
Issuer A:
    iss = https://idp-a.example.com
    trust set = JWKS_A
    allowed alg = RS256
    audiences = orders-api

Issuer B:
    iss = https://idp-b.example.com
    trust set = JWKS_B
    allowed alg = ES256
    audiences = orders-api
~~~

Never merge `JWKS_A + JWKS_B` into an un-namespaced pool and trust arbitrary `iss` claims. A valid signature under key A **does not prove** a token belongs to issuer B. In multi-issuer setups, bind the key used to the **exact issuer** and its permitted configuration.

### 3.3. Trust Boundary and Decision Order

A logical defensive flow:

~~~text
1. API determines accepted token profile, audience, issuer allowlist.
2. Load trusted issuer/key config from server-side sources.
3. Parse JOSE header within strict limits (size, depth, alg, kid).
4. Pick candidate from trusted key set and exclude blocked keys.
5. Cryptographically verify using allowed algorithm/key type.
6. Check claims and token purpose/profile.
7. Check authorization on action/resource/tenant.
8. ALLOW only if every gate PASSES.
~~~

If no matching trusted key exists, **REJECT**. Never fall back to "JWT decoded cleanly, trust claims temporarily" or "try HMAC for convenience."

## 4. `alg` Confusion: Confusing Asymmetric Signatures with HMAC

### 4.1. RSA Signing and HMAC Differ in Key Custody

**RS256** uses RSA signatures with SHA-256:

~~~text
AS:
    RS256 signing private key K1_private

RS:
    RS256 verification public key K1_public
~~~

**HS256** uses HMAC-SHA-256:

~~~text
Issuer / Verifier:
    both know one secret K_HS

Anyone holding K_HS can produce a valid MAC.
~~~

When an RS receives the AS's public key to verify RS256, **it gains no ability to forge RS256 signatures**. That separation of signing and verification is the core advantage of asymmetric cryptography.

### 4.2. Confusing RS256 with HS256

A vulnerability class seen in older/hand-rolled JWT verifiers:

~~~text
Actual server policy:
    JWT must be RS256 signed with AS private key.
    RS holds only the public key PEM.

Broken verifier:
    Trusts alg requested by JWT header.
    When header asks for HS256, feeds public PEM bytes as HMAC secret.
    Treats valid MAC as an issuer signature.
~~~

Since public keys are distributed openly, a verifier mistaking one for an HMAC secret lets an attacker compute a valid MAC for arbitrary payloads. This is **algorithm/key-type confusion**—no private RSA key theft required.

**Exploitation requires a genuine verifier flaw.** Modern JOSE libraries normally enforce compatible key types and algorithm pinning. Do not assume every server accepting RS256 is vulnerable.

### 4.3. Exact Defenses

- Pin **allowed signing algorithms** in server config per issuer/token profile.
- Never select the verifier algorithm solely from JWT header `alg`.
- Never allow RSA/EC/OKP public key material to act as an HMAC secret.
- Enforce JWK `kty`, key material, `use`, `key_ops`, and `alg` per policy without treating JWT fields as authority.
- If a profile uses HS256, the secret must be a **dedicated high-entropy secret**, never a public key PEM.
- Disallow `alg=none` for OAuth access tokens/ID tokens requiring signatures, outside an **explicitly designed unsecured-token profile** elsewhere.
- Add negative tests for algorithm mismatch and key-type mismatch.

### 4.4. Why Can "Valid Signature" Still Be the Wrong Conclusion?

A signature/MAC is meaningful only with the **right algorithm, right key purpose, and right trusted source**. If a server verifies HMAC with a non-secret public key, "MAC valid" does not prove the AS issued the token.

Never hand-roll JWS verification by Base64-decoding and comparing strings or picking crypto providers manually. Use tested libraries, pin algorithm constraints explicitly, and validate full token profiles.

## 5. `kid` Confusion: A Key Name Is Not Proof of Origin

`kid` (Key ID) is a JOSE header field commonly used to **locate a candidate key** in a key set. It is not a signature, certificate, or globally unique identifier.

Example:

~~~json
{
  "alg": "RS256",
  "kid": "2026-prod-01",
  "typ": "at+jwt"
}
~~~

With this JWT, the verifier can search for `kid=2026-prod-01` inside the **trusted JWKS of an allowed issuer**. However, an attacker can put any `kid` into an unverified JWT; key lookup must be bounded by server configuration.

### 5.1. Two Issuers Can Use the Same `kid`

~~~text
Issuer A / JWKS_A:
    kid = current
    public key = KA

Issuer B / JWKS_B:
    kid = current
    public key = KB
~~~

If an API caches JWKS by bare `kid`:

~~~text
publicKeyCache["current"] = KA
~~~

requests for issuer B may be verified against KA, or attackers can abuse fallback logic to cross issuer boundaries. Use an **issuer-scoped key registry**, usually tracking key-set identity and key fingerprints rather than a global `kid`.

### 5.2. Same `kid` with Different Key Material

Key rotation must never swap the public key under `kid=current` without valid cache/versioning rules. Otherwise an RS cluster can see:

- Node 1 holding `kid=current → K_old` in cache.
- Node 2 holding `kid=current → K_new`.
- Two regions getting different verification outcomes for the same JWT.

In planned rotations, use distinct versioned `kid` values per profile and maintain proper overlap. In emergencies, track trust/key fingerprints to block compromised material rather than deleting a single string entry.

### 5.3. `kid` Injection into Filesystems or Databases

Another flaw occurs when custom verifiers use `kid` directly:

~~~text
Untrusted JWT header kid
    -> builds file path in key directory
    -> reads file from input path

or

Untrusted JWT header kid
    -> concatenated into SQL query
    -> selects key outside allowed scope
~~~

This introduces **input-validation/injection risks** in key resolution. Resolve `kid` only via a **registered map** or parameterized query, never as a raw filename, SQL fragment, or command.

Example safer approach:

~~~java
// Pseudocode: registry holds only keys approved for the issuer.
TrustedKeyRef key = registry.findByIssuerAndKid(
    expectedIssuer,
    parsedKid);

if (key == null || key.isBlocked()) {
    throw new InvalidTokenException("Unknown or blocked signing key");
}
~~~

**Never** accept `expectedIssuer` from a user-controlled query parameter as a trusted issuer; it must come from an allowlist or route-specific trust policy.

### 5.4. Never Fall Back to Unbounded "Try All Keys"

Some JWT libraries try a matching subset of keys when `kid` is absent or unmatched. That is acceptable only if the **candidate key set is already strictly scoped to the right issuer, algorithm, key use, and profile**. Never try keys across all issuers, tenants, and client registrations.

If a token fails cryptographic proof against keys in the required trust set, reject it. Never use "we're rotating keys" to justify accepting arbitrary signatures.

### 5.5. `kid` and Key Compromise

When private K1 leaks, blocking only `kid=old-1` may fail if **the same public K1** is also published under `kid=legacy` or if a verifier ignores `kid`. Emergency response must block by **trusted key material/fingerprint** and policy version while purging JWKS caches.

## 6. `jku`, `x5u`, and `jwk`: Headers Cannot Select Trust Roots

JOSE defines several key/certificate reference headers. While useful in specific profiles, they are **never implicitly trusted instructions** from arbitrary caller JWTs.

### 6.1. `jku`: URL Pointing to a JWK Set

Example header:

~~~json
{
  "alg": "RS256",
  "kid": "attacker-controlled-1",
  "jku": "https://keys.attacker.example/jwks.json"
}
~~~

If a verifier fetches JWKS from the token's `jku` and trusts it immediately **without pre-established trust binding**, an attacker can publish their own public key and sign JWTs with their matching private key. Matching the attacker's public key **does not prove the required issuer minted the token**.

This is **key substitution**. Not every JWT with `jku` is malicious; the issue is **who gets to decide whether that URL is trustworthy**.

### 6.2. SSRF from Dynamic Key Fetching

If `jku`/`x5u` act as arbitrary HTTP URLs:

~~~text
Untrusted JWT header
    -> backend HTTP client runs
    -> sends request to attacker-chosen address
~~~

Beyond key substitution, the verifier becomes an **SSRF primitive** hitting internal services, metadata endpoints, or unauthorized hosts.

Defenses:

- Use `jwks_uri` from **trusted issuer metadata/configuration**, not token-supplied URLs.
- If a specialized profile truly demands remote key references, enforce an **exact allowlist**, TLS, redirect/host validation, DNS/IP/network controls, content-type validation, and size/time limits.
- Block redirects to out-of-policy hosts/IPs/ports; account for DNS rebinding and proxy behavior.
- Never leak sensitive key-fetch errors/bodies to callers.
- Never let a token from tenant A force the backend to fetch tenant B's JWKS.

### 6.3. `x5u`: URL Pointing to a Certificate or Chain

`x5u` references a certificate chain; a certificate hosted at a caller-supplied URL **does not make it trusted by the issuer**. If supported, enforce PKI profiles, chain validation, key usage, hostname/trust policies where applicable, and **issuer-to-key binding**.

Never equate "valid chain under a public CA" with "authorized to sign OAuth access tokens for this AS." A PKI chain alone does not grant OAuth issuer authority.

### 6.4. `jwk`: Public JWK Embedded Directly in the Header

A header can embed a public JWK directly. In certain protocols like **DPoP**, embedding a public JWK in the proof **is expected**. However:

~~~json
{
  "alg": "RS256",
  "jwk": {
    "kty": "RSA",
    "kid": "self-chosen-public-key",
    "n": "<ATTACKER_PUBLIC_MODULUS>",
    "e": "AQAB"
  }
}
~~~

If an API uses this embedded key to verify a JWT access token as proof of issuer signing, the attacker chooses the key the server trusts. **That is key confusion.**

In DPoP, the embedded public JWK verifies **the client's proof of possession**, while the proof must still bind to the token and HTTP request (`cnf.jkt`, `htm`, `htu`, `ath`, `iat`, `jti`, and nonce when used). **Never promote a public DPoP JWK into an AS issuer signing key.**

### 6.5. `x5c`: Embedded Certificate Chain

`x5c` embeds a certificate chain inside the header. By itself, it does not prove the chain may sign JWTs for the AS. If supported:

1. Validate the chain/path against trusted anchors per profile.
2. Check key usage/purpose, validity timestamps, and certificate policies where applicable.
3. Bind the leaf public key to a **registered issuer/client key identity**.
4. Never treat a self-declared chain as a trust anchor.
5. Validate JWT algorithms and claims as normal.

### 6.6. Which Headers Should Be Permitted?

An API accepting only AS-signed JWT access tokens via registered JWKS **normally has no reason** to let tokens specify `jku`, `x5u`, or arbitrary `jwk` keys. Reject or ignore out-of-profile headers per library/policy, and **never let them expand the trust set**.

## 7. `alg=none`, `crit`, `typ`, and `cty`: Profile Confusion Is Also Risky

### 7.1. `alg=none` Is Unsuitable for Signature-Verified JWT Access Tokens

`none` is a JOSE algorithm identifier for unsecured JWSs in profiles that allow them. An OAuth RS requiring issuer-signed JWT access tokens **must never accept an unsigned token just because the header says `none`**.

Other use cases may employ unsecured JWTs under dedicated contracts, yet that never permits sending unsecured tokens through Bearer APIs requiring signatures.

### 7.2. `crit` and Unrecognized Header Extensions

JWS `crit` lists header parameters the verifier **must understand and process** during verification. If a JWT names a critical extension the verifier does not support, reject it per JOSE profile. Never ignore extensions affecting signing inputs, canonicalization, or semantics.

Conceptual example:

~~~json
{
  "alg": "RS256",
  "kid": "k1",
  "crit": ["custom-verified-header"]
}
~~~

If the implementation has no idea what `custom-verified-header` means, it must not silently treat it as decorative metadata.

### 7.3. `typ` Helps Prevent Cross-JWT Confusion

`typ` identifies the JOSE object type; token profiles may require specific values.

For example, the **RFC 9068** JWT access token profile uses `typ=at+jwt` (or equivalent per profile rules). An OIDC ID token has a **different purpose and audience**.

Not every JWT on earth shares one `typ`, and `typ` alone is not complete security. Yet **type/profile binding** helps stop tokens from one system being accepted in another context.

### 7.4. `cty` in Nested JWT/JWE

`cty` (content type) indicates a nested JWT payload per profile. For example, a JWE wrapping a JWS:

~~~text
Outer JWE:
    decrypt using the right recipient's decryption key.
        |
        v
Inner JWS:
    verify signing key of the right issuer.
        |
        v
Validate claims + audience + token type + scope.
~~~

**Successful decryption does not mean the inner JWT was signed by the right issuer.** A classic flaw is decrypting the outer JWE and trusting plaintext claims while skipping the inner signature check in profiles requiring nested signed JWTs.

Conversely, never use a JWS verification key to decrypt a JWE or accept a JWE `enc` algorithm as a JWS `alg`. Key purposes (`sig`/`enc`) must be enforced.

### 7.5. Header Validity and Payload Validity Are Two Separate Gates

Even when:

~~~text
alg = RS256 in allowlist
kid = issuer's key
signature = valid
~~~

the token must still be rejected if `iss`, `aud`, `exp`, `nbf`, `typ`, or scopes/policies fail. **Key confusion fixes do not replace token validation and business authorization.**

## 8. `use`, `key_ops`, `kty`, `alg` in JWKs: Which Role Belongs to a Key?

A JSON Web Key may declare:

~~~json
{
  "kty": "RSA",
  "use": "sig",
  "key_ops": ["verify"],
  "alg": "RS256",
  "kid": "issuer-signing-01",
  "n": "<PUBLIC_MODULUS>",
  "e": "AQAB"
}
~~~

These fields help specify purpose and algorithm compatibility, **but only within an already-trusted key set**. An attacker can publish their own JWK with `use=sig`, `alg=RS256`, `kid=issuer-signing-01`; that grants zero authority to sign AS access tokens.

### 8.1. `kty`: Never Coerce Incompatible Key Material

Basic key types:

| `kty` | Typical Algorithms | Key Considerations |
|---|---|---|
| `RSA` | RS256, PS256 per policy | Public RSA verifies; private RSA signs |
| `EC` | ES256/ES384 per curve/profile | Curve must match algorithm and validation |
| `OKP` | EdDSA with Ed25519/Ed448 per profile | Never use as RSA/HMAC secret |
| `oct` | HS256 and secret-based algorithms | Symmetric secret; never expose in public JWKS |

RSA/EC/OKP public keys **can never legitimately become HMAC secrets** just because a JWT header swaps the algorithm.

### 8.2. `use` and `key_ops` Cannot Authenticate Alone

A JWK with `use=enc` must not verify signatures when policy requires `sig`. A JWK with `key_ops=["encrypt"]` is invalid for `verify`. When JWK metadata conflicts, the key resolver should reject per policy/profile.

Still, **never trust `use`/`key_ops` on an external JWK alone** to promote it into a trusted signer. Key source, issuer binding, and registration govern authority.

### 8.3. Never Expose HMAC Secrets in Public JWKSs

A symmetric `oct` JWK carries secret key material. Publishing it at a public `jwks_uri` exposes MAC-forging capability rather than merely publishing a verification key.

**Public JWKSs for RS256/ES256/EdDSA should contain only public verification material**, excluding private RSA parameters (`d`, `p`, `q`) and `oct` secrets. Finding a secret published in JWKS is a **key compromise** incident, not a mere naming bug.

### 8.4. Right Curve and Key Type Are Still Insufficient

ES256 must not accept arbitrary EC public keys: enforce permitted curves, keys, and profiles. Standard libraries handle JOSE signature encoding/verification; never hand-convert ECDSA signatures or match keys by substrings of `crv`.

### 8.5. Libraries Must Bind Algorithm Alongside Key

Per JWT Best Current Practices, verification logic must ensure **the same key is paired only with its intended algorithm** and enforce key/algorithm consistency. Never allow one key to accept multiple algorithms against policy or switch between symmetric and asymmetric verification per token.

## 9. Cross-Issuer and Multi-Tenant Key Confusion

In multi-tenant SaaS systems, an API may trust multiple OPs or OAuth issuers—a prime spot for **valid key, wrong issuer** bugs.

### 9.1. Trust Domain Mix-Up Example

~~~text
Tenant A login:
    issuer = https://idp-a.example
    kid = key-1
    public key = KA

Tenant B login:
    issuer = https://idp-b.example
    kid = key-1
    public key = KB

Broken Orders API:
    merges KA, KB into global key map
    verifies signature with any matching key
    then trusts tenant/issuer claims in JWT
~~~

If tenants can configure their own issuers, **tenant A must never impersonate tenant B** by signing a JWT claiming `tenant=B` with tenant A's key.

### 9.2. Trusted Sources for Identifying the Issuer

Acceptable sources include:

- A fixed allowlist of issuers per deployment/API.
- Trusted tenant config bound to the route, verified hostname, or established tenant context.
- An authentication manager resolver configured with trusted issuer mappings.
- Issuer metadata/discovery validated against expected URIs and TLS/profiles.

Some frameworks read unverified `iss` to **pick a candidate decoder** from an allowlist. That is solely a **routing hint**, not a final verdict; post-verification checks must confirm the token's issuer matches the chosen decoder and the context's allowed issuers.

### 9.3. JWT `iss` Alone Does Not Grant Tenant Access

Even when issuer A validly signs a JWT and the API trusts issuer A, a claim `tenant_id=T-B` does not grant read access to T-B's data. Maintain a trusted **`issuer + subject/client → tenant membership`** mapping alongside object/action authorization.

### 9.4. Dev/Staging/Prod Environments

A misconfiguration:

~~~text
Production RS trusted issuer:
    https://login.prod.example

But key resolver imports both:
    prod JWKS
    staging JWKS
~~~

If a staging signing key leaks or the staging issuer lets users self-create accounts, a production RS trusting those keys risks forged tokens. **Isolate key sets by environment and issuer**; never reuse HMAC signing secrets between dev and prod.

### 9.5. Issuer Aliases and Federation

Organizations may have URL aliases, custom domains, and federation. Every alias must live in an **explicit trust policy**. Never assume two issuers are equivalent just because they share a parent DNS domain or reuse `kid`.

When federation requires trusting partner keys, separate **issuer trust for that token type** from **permission to access resources/tenants**. A valid external signature does not grant internal admin rights.

## 10. Cross-JWT Confusion: Which Key Validates ID Tokens, Access Tokens, and Client Assertions?

A system produces several JWTs with nearly identical claim layouts:

~~~text
ID token
    -> RP/OIDC client verifies user authenticated at OP.

OAuth access token (JWT profile)
    -> Resource Server accepts to guard APIs per audience/scope.

Client assertion (private_key_jwt)
    -> Authorization Server authenticates OAuth client.

DPoP proof JWT
    -> AS/RS verifies client holds a private key.

Logout token JWT
    -> RP receives OIDC Back-Channel Logout from OP.
~~~

**They are not interchangeable**, even when all contain `iss`, `sub`, `aud`, `iat`, `exp`, `jti`, signatures, and JWT formatting.

### 10.1. ID Token Accepted by an API as an Access Token

Suppose Alice signs into Shop Web via OIDC:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "alice-123",
  "aud": "shop-web",
  "iat": 1893492000,
  "exp": 1893495600
}
~~~

This ID token targets **client `shop-web`**. If Orders API checks only the OP signature and uses `sub=alice-123` to admit requests, it ignored **token purpose and audience**.

Orders API must require an **access token** issued for Orders API:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "alice-123",
  "aud": "https://orders.example.com",
  "scope": "orders:read",
  "iat": 1893492000,
  "exp": 1893495600
}
~~~

Even when signed with the same OP key, they carry **different recipients and semantics**. Resource Servers must enforce JWT access token profiles/`typ`, audience, scopes, client context, and token-specific validation per contract.

### 10.2. `private_key_jwt` Client Assertion Treated as an Access Token

In OAuth client authentication, a confidential client signs a JWT assertion with the **client's private key**:

~~~text
Client expense-sync:
    own private key C1_private

AS token endpoint:
    trusts registered public C1 to verify client assertion
~~~

This is a **client authentication key**, not an AS signing key. If Orders API mistakenly imports all registered client JWKSs into its issuer JWT verification set, a client can use its own key to sign something shaped like an access token. Keep trust stores separated:

~~~text
AS signing key K_AS:
    verify access tokens / ID tokens per issuer and profile.

Client key C1:
    verify client assertions of client C1 at AS token endpoint.
~~~

**Never merge both trust stores** simply because both contain RSA JWKs or `kid` fields.

### 10.3. `iss` and `sub` in Client Assertions

In a JWT client assertion, `iss`/`sub` generally bind to the **client identifier**, and `aud` targets the **authorization server/token endpoint** per profile. In access tokens, those claims mean different things. Verify assertion type, audience, expiry, `jti` replay, and client registration—not signature alone.

### 10.4. Logout Tokens Are Not Access Tokens

OIDC Back-Channel Logout tokens carry `events` for logout, processed by RPs under dedicated claim rules. If an API accepts a logout JWT as a bearer access token because the OP signature passed, that is cross-JWT confusion.

### 10.5. JWT Access Tokens Are Not Refresh Tokens

Refresh tokens are presented by clients to the AS token endpoint under dedicated lifecycle/rotation rules. Never treat a validly signed JWT access token as a refresh token just because it has `sub` and `exp`. Likewise, RSs must reject refresh tokens sent as Bearer credentials for business resources.

## 11. DPoP Proofs: Protocol-Mandated Embedded `jwk`, Not Issuer Trust

DPoP clearly illustrates **the same `jwk` header carrying completely different trust semantics**.

### 11.1. Structure of a DPoP Proof

Illustrative DPoP proof JWT:

~~~json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<CLIENT_PUBLIC_X>",
    "y": "<CLIENT_PUBLIC_Y>"
  }
}
~~~

The proof JWT is signed by the client's **holder private key**. The public JWK in the proof lets the verifier confirm the client signed with that key.

However, the proof protects an access token only when the AS/RS also verifies:

~~~text
DPoP proof signature and public key
    +
HTTP method htm
    +
HTTP target htu
    +
iat freshness
    +
jti replay protection
    +
ath binding to access token at RS
    +
cnf.jkt on token matches proof public key thumbprint
    +
nonce when required
~~~

### 11.2. Key Confusion Between DPoP and Issuer JWTs

Wrong:

~~~text
Orders API receives access token T1 and DPoP proof P1.
API uses public JWK inside P1 to "verify" T1.
~~~

Right:

~~~text
T1:
    verify with trusted AS issuer signing key.
    validate iss/aud/exp/scope/cnf.

P1:
    verify with public DPoP holder key inside proof.
    validate htm/htu/iat/jti/ath/nonce.

Binding:
    public key thumbprint of P1 == cnf.jkt of T1.
~~~

**A DPoP proof authenticates the holder key, not which issuer may mint access tokens.** Swapping those two key sources is key confusion, even when both use ES256.

### 11.3. Never Use a Proof's `kid` to Pick an AS Key

A proof may omit `kid` or carry a profile-specific hint. Never feed that hint into the OP's JWKS lookup. AS public keys and DPoP public keys live in **two separate trust spaces**.

### 11.4. Stolen DPoP Key Differs from Compromised AS Signing Key

If an attacker steals a DPoP holder private key and its bound token, they can generate fresh proofs while other conditions hold. Yet that **does not allow** signing arbitrary AS access tokens. Incident response revokes/rebinds the holder's tokens and handles device compromise; by contrast, AS signing-key compromise requires emergency distrust at every RS/RP.

### 11.5. Sender-Constrained Tokens Do Not Replace Authorization

Even when both token and proof pass, Orders API must still verify Alice can view the **specific order**. `scope=orders:read` does not make Alice the owner of every order.

## 12. mTLS-Bound Tokens and Certificate Key Confusion

OAuth mTLS uses client certificates/private keys for client authentication and sender-constrained access tokens.

### 12.1. Key Binding by Certificate Fingerprint

An access token may carry `cnf` binding a certificate thumbprint—for instance, a key confirmation claim per profile:

~~~json
{
  "iss": "https://login.example.com",
  "aud": "https://orders.example.com",
  "cnf": {
    "x5t#S256": "<CLIENT_CERT_SHA256_THUMBPRINT>"
  },
  "exp": 1893495600
}
~~~

The RS verifies the access token using the **AS signing key**, then matches the mTLS connection's certificate against the bound thumbprint. The client certificate **is not an AS signing key**, nor does it override token claims.

### 12.2. Three Confusions to Avoid

1. **Confusing the client certificate's public key with the issuer JWT signing key:** a CA-signed client cert has zero authority to mint access tokens.
2. **Confusing the TLS server certificate with the mTLS client certificate:** reaching the right server endpoint does not authenticate the token holder.
3. **Checking only the cert chain while skipping `cnf` binding:** fails to prove the sender holds the exact certificate bound to the token.

### 12.3. Proxies and Trust Boundaries

When TLS terminates at a reverse proxy, downstream RSs may receive client-certificate details over a protected internal channel. Never trust an arbitrary internet `X-Client-Cert` header. The proxy must:

- Authenticate the real client certificate.
- Strip/overwrite client-supplied identity headers.
- Forward identity to the RS over an authenticated, authorized internal channel.
- Ensure the RS binds the exact certificate thumbprint to the token.

Never rely solely on a request-asserted `subject=trusted` string.

### 12.4. Compromised Client Certificate

If a client certificate's private key is stolen, replace the cert and revoke/rotate bound tokens per policy. Do not try to fix a **client mTLS key** compromise by rotating the AS JWT signing key. Conversely, if the AS key is compromised, revoking client certs does not stop access token forgery.

## 13. JWE and Nested JWTs: Confusing Encryption Keys with Signing Keys

An encrypted JWT can involve two or more key layers:

~~~mermaid
flowchart TD
    A[Incoming compact JWE] --> B[Identify trusted recipient decryption profile]
    B --> C[Decrypt with authorized JWE key]
    C --> D[Inner JWS JWT if required by profile]
    D --> E[Verify AS signature with trusted signing key]
    E --> F[Validate token type, iss, aud, exp, scope]
    F --> G[Business authorization]
~~~

### 13.1. Ciphertext Authenticity Does Not Replace Issuer Signatures

A JWE uses authenticated encryption to protect integrity among key holders, yet **who can create ciphertext** depends on the key-management profile. If attackers or other services can encrypt under an RS's public encryption key, successful decryption **does not prove only the AS created those contents**.

When a profile mandates **sign-then-encrypt**, the RS must verify the AS's inner JWS signature post-decryption; never trust claims solely because JWE decryption and tag verification succeeded.

### 13.2. Separate `sig` and `enc` Purposes

~~~text
K_SIGN_PRIVATE:
    AS signs inner JWS.

K_SIGN_PUBLIC:
    RS verifies inner JWS.

K_ENC_PUBLIC:
    AS or sender encrypts JWE to RS.

K_DEC_PRIVATE:
    RS decrypts JWE.
~~~

Using `K_DEC_PRIVATE` to verify issuer signatures or `K_SIGN_PUBLIC` to decrypt tokens confuses key use. JOSE libraries must separate JWS algorithms, JWE key-management algorithms, and content encryption `enc`.

### 13.3. Never Let `alg` or `enc` Arbitrarily Alter Policy

In JWE, `alg` specifies **key management**, while `enc` specifies **content encryption**. Both must belong to an allowlist defined per recipient/profile; never let the JWT select weak/unintended algorithms or decrypt with keys from another trust domain.

### 13.4. Separate Outer vs. Inner Claims

If a nested JWT carries outer metadata and inner claims, know **which layer authenticates which claim**. Never treat outer unverified hints as trusted `sub`, `aud`, or `scope` in place of the inner signed token, and retain appropriate `typ`/`cty`/profile checks.

### 13.5. When a JWE Key Leaks

Leaking a private decryption key exposes confidential claims and requires data-impact review and re-encryption, yet **does not automatically** let attackers sign inner JWSs if the issuer signing key is separate. This is a **different-purpose key compromise**, not automatically a JWT signer compromise.

## 14. Authorization Server and Client Keys: Isolate Key Registries by Purpose

An Authorization Server can manage multiple key sets:

~~~text
AS token signing keys:
    K_AS1_public/priv, K_AS2_public/priv

Registered client credentials:
    Client C1: client secret or C1_public for private_key_jwt
    Client C2: C2_public for private_key_jwt

OIDC RP public keys:
    May be used for ID token/JAR encryption or client authentication
    per registration and profile.

DPoP holder keys:
    D1_public distinct per holder/token binding.

TLS/mTLS trust:
    Certificate verification and transport identity.
~~~

### 14.1. Give Every Key a Namespace and Purpose

Instead of:

~~~text
allTrustedKeysByKid["shared"] = <SOME_PUBLIC_KEY>
~~~

model:

~~~text
KeyTrustContext:
    issuer
    keyOwner / clientRegistration
    tokenPurpose
    acceptedAlgorithms
    keyId and/or keyFingerprint
    lifecycleState
    validity/rotationPolicy
    tenant/environment boundary
~~~

A key valid for **client authentication** never becomes valid for **access token issuance**.

### 14.2. Clients Must Never Modify AS Signing Keys

Suppose a client registers a public JWK for `private_key_jwt`. If an API lets that client edit the **issuer metadata's `jwks_uri`** or push a JWK into the AS signing key registry, an attacker could elevate their own key into a trusted AS signer.

Separate **client registration administration** from **issuer signing key publication**; both require validation and auditing.

### 14.3. Dynamic Client Registration

Dynamic client registration follows its own policy; a client may register public keys for **client-specific features**. However, successfully registering a client JWK **never authorizes tokens signed by that client to pass as AS access tokens**.

### 14.4. Token Exchange, Delegation, and Actor Claims

In token exchange (RFC 8693), a token from one issuer/type can be exchanged for another via a **trusted AS**. The RS must not treat the input token as equivalent to the output token just because the subject or key algorithm matches. Token exchange is a **bounded issuance/delegation step**, not "allow any validly signed token at every API."

### 14.5. Key Reuse Expands Blast Radius

Sharing a private signing key across multiple issuers, token types, or environments means one compromise impacts everything. Even where reuse is profile-valid, enforce explicit token type/issuer/audience checks; in multi-tenant or multi-trust-domain setups, prefer key separation matching your threat model.

## 15. Java/Spring Security: Selecting Keys from Trusted Issuers

Spring Security Resource Server verifies OAuth JWT access tokens using configured issuers or JWKSs. In Java systems, the priority is not writing a custom parser, but **configuring the right trust policy and custom claim checks**.

### 15.1. Initial Single-Issuer Configuration

~~~yaml
# application.yml — Resource Server example for Orders API
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com
~~~

With a matching issuer location, the framework fetches metadata/JWKS from the **configured issuer**. Yet this config alone **does not guarantee**:

- The JWT audience targets Orders API.
- The JWT matches the access-token profile/`typ`.
- Scopes suffice for the specific action.
- The principal may access the requested order/tenant.
- Compromised keys are purged from caches/trust sets.
- Multi-issuer configs isolate keys across issuers.

### 15.2. Decoder with Trusted JWKS URI and Pinned Algorithm

Spring Security servlet example (check exact version and dependencies):

~~~java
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

@Configuration
public class OrdersResourceServerJwtConfig {
    private static final String ISSUER =
        "https://login.example.com";

    private static final String JWKS =
        "https://login.example.com/.well-known/jwks.json";

    private static final String AUD =
        "https://orders.example.com";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(JWKS)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        OAuth2TokenValidator<Jwt> audValidator = jwt -> {
            if (jwt.getAudience().contains(AUD)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "Wrong audience",
                    null));
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(ISSUER),
                audValidator));

        return decoder;
    }
}
~~~

Meaning:

1. `JWKS` comes from **server configuration**, never a caller's `jku`.
2. `RS256` is the permitted algorithm per issuer contract.
3. The validator checks `iss` and timestamps per framework defaults.
4. The API adds explicit **audience** validation.
5. JWTs are verified against the decoder's trust set—**never insert client public JWKs into it**.

This illustrates trust pinning, **not a complete production Spring Security setup**. Add `SecurityFilterChain`, token profile/type checks (if required by profile), scopes, exception handling, TLS/HTTP hardening, emergency key-cache policies, and business authorization. Verify APIs against your exact Spring/Nimbus version before deploying.

### 15.3. Checking Token Type Against Agreed Profiles

A Resource Server using RFC 9068 JWT access tokens can require `typ=at+jwt` (or spec/profile equivalent) and mandatory claims. Example **additional check**:

~~~java
// Illustrates adding a validator in the chain after the decoder
// verifies the cryptographic signature with the trusted key set.
OAuth2TokenValidator<Jwt> accessTokenTypeValidator = jwt -> {
    Object typ = jwt.getHeaders().get("typ");
    if ("at+jwt".equals(typ) || "application/at+jwt".equals(typ)) {
        return OAuth2TokenValidatorResult.success();
    }
    return OAuth2TokenValidatorResult.failure(
        new OAuth2Error(
            "invalid_token",
            "Unexpected JWT type",
            null));
};
~~~

**Note:** `typ` may be normalized by libraries, and other profiles define different contracts. Never force all ID tokens/JWTs to carry `at+jwt`; this check targets **RFC 9068 access tokens**. Fix the expected token type via **resource server policy**; never let callers pass a custom header switching an endpoint into "ID token mode." Some Nimbus/Spring Security versions enforce `typ` **inside the JWT processor before custom validators run**; when deploying `at+jwt`, configure JOSE type verification accordingly and test the real decoder rather than assuming a post-validator alone suffices.

### 15.4. Never "Fix" Key Confusion by Parsing First and Looking Up Arbitrary Keys

Anti-pattern:

~~~java
// WRONG — pseudocode illustrating a pattern to avoid.
UnverifiedJwt claims = decodeWithoutVerification(rawBearerToken);
String issuer = claims.getIssuer();
String jwksUrl = claims.getHeader("jku");

TrustedKeys keys = download(jwksUrl); // Caller can pick URL.
verifyWithAnyKey(rawBearerToken, keys);
~~~

Right direction:

~~~java
// Architectural pseudocode; not a built-in Spring API.
TrustedApiPolicy policy = policyStore.forResource("orders-api");
JwtDecoder decoder = decoderRegistry.forAllowedIssuer(
    policy,
    issuerRoutingHintFromJwt);

VerifiedJwt verified = decoder.verify(rawBearerToken);

policy.requireIssuer(verified.issuer());
policy.requireAudience(verified.audience());
policy.requireAccessTokenType(verified.headerType());
policy.requireAllowedScopes(verified.scopes());
policy.requireCurrentKeyTrust(verified.keyIdentity());

ordersAuthorization.requireActionOnResource(
    verified.principal(), "orders:read", requestedOrder);
~~~

If `issuerRoutingHintFromJwt` is used, it is solely a **hint to select an allowlisted decoder**. `decoder.verify` and subsequent checks must confirm the claimed issuer matches the **decoder's issuer** and the keyset actually used. Never call `decode` alone as proof of authentication.

### 15.5. One Decoder per Trust Domain with Multiple Issuers

Clean layout:

~~~text
TrustedDecoderRegistry:
    idp-A:
        issuer = https://idp-a.example
        jwks = trusted Jwks A
        algorithms = RS256
        audience policy = orders-api

    idp-B:
        issuer = https://idp-b.example
        jwks = trusted Jwks B
        algorithms = ES256
        audience policy = orders-api
~~~

An `AuthenticationManagerResolver` can route by claimed issuer, yet **must check an allowlist** before building decoders so attacker-sent tokens cannot trigger arbitrary issuer discovery/JWKS calls. Enforce issuer/audience/profile post-verification.

### 15.6. Never Rely on Post-Validators to Fully Replace Key Resolvers

A post-verification validator can inspect `kid`/claims, yet may miss **the same key material under another alias** or key-type/algorithm flaws inside the decoder. Key source, accepted algorithms, and trust-root bindings must be enforced **directly at cryptographic verification/key resolution**.

## 16. Java/Nimbus JOSE: Structuring Key Selection Properly

When deep customization is required, preserve these invariants:

~~~text
Trusted profile:
    expectedIssuer
    trustedJwksUri
    approvedAlgorithms
    permittedKeyTypes
    keyPurpose
    expectedAudience
    expectedTokenType
    keyTrustPolicyVersion

Candidate key selection:
    Parse untrusted protected header.
    Filter ONLY keys from profile trustedJwksUri.
    Check key type, use/key_ops and algorithm compatibility.
    Reject blocked or stale keys.
    Cryptographically verify signature.

Claims:
    Check iss/aud/time/type/scope/authorization.
~~~

### 16.1. Never Share a `JWKSource` Between Issuers and Clients

A **`JWKSource`** for AS signing public keys plays a completely different role from a **`JWKSource`** for individual OAuth clients. Putting both sets into one `AllKeys` store behind an un-contexted JWT processor leads directly to client-key-as-issuer-key confusion.

Design separate verifiers:

~~~text
IssuerJwtVerifier:
    expected AS/OP issuer.
    issuer JWKS only.

ClientAssertionVerifier:
    expected client_id.
    registered client JWKS only.
    token endpoint aud and assertion rules.

DPoPProofVerifier:
    proof embedded public JWK.
    sender binding + method/URI/ath/jti/iat.

JweRecipient:
    expected recipient decryption keys.
    content encryption and inner JWT profile.
~~~

These components **must never** share one key map keyed by bare `kid`.

### 16.2. JWK Thumbprints and Lifecycle State

`kid` is a label; **JWK thumbprints** per RFC 7638 identify public key material per profile. When a key leaks or is revoked, tie security policy to key fingerprint/issuer rather than just a `kid` string.

Note that a thumbprint also **does not prove authority**: attackers can hash their own public keys. Thumbprints matter only inside a **trusted key registry** paired with issuer, purpose, and policy status.

### 16.3. ECDSA/EdDSA Signing Algorithms

If the AS uses ES256/EdDSA, apply the same rules:

- Accept only approved algorithms.
- Verify `kty`/curve/key strength per JOSE profile.
- Never convert EC/OKP public keys into HMAC secrets.
- Never let callers pick curves or key material outside the trust set.
- Rely on JOSE libraries for proper signature encoding/verification.

Never build a "universal verifier" that tries RSA, EC, EdDSA, and HMAC across all keys until one passes. Every token type/issuer requires a **specific algorithm/key-type policy**.

### 16.4. Bound Parser Resource Consumption

Attackers can send JWTs with:

- Huge headers.
- Unusual `kid` strings.
- Overly long `x5c` chains.
- Deeply nested JWTs.
- Numerous JWKS URLs/redirects.

Enforce library/framework limits on size, timeouts, nesting depth, key counts, and cache-refresh rates to prevent DoS. Parser failures must **fail closed**; never skip verification on parse errors.

### 16.5. Independent Policy Verification

Configuration audit routine:

~~~text
For each Resource Server:
    Enumerate configured trusted issuers.
    Enumerate allowed JWS algorithms per issuer.
    Enumerate trusted JWK sources.
    Enumerate accepted token types/audiences.
    Ensure no client-owned/DPoP/other issuer keys enter AS trust.
    Ensure all keys have lifecycle state/rotation story.
    Ensure unknown kid/alg/jku cannot trigger fail-open.
~~~

## 17. JWKS Rotation, Caches, and Operational Key Confusion

### 17.1. Planned Rotation

A planned rotation sequence:

~~~text
T0: K1 public is in JWKS; AS signs with K1.
T1: Prepublish public K2.
T2: RS/RP can fetch K2.
T3: AS switches signing to K2.
T4: Retain public K1 until valid K1 tokens expire.
T5: Retire K1 from trusted JWKS per policy.
~~~

**Switching signing keys** and **updating verifiers** are separate steps. If RSs don't have K2 yet, valid new tokens get 401s; never resolve that by accepting signatures from arbitrary keys.

### 17.2. Emergency Key Compromise

When private K1 leaks or KMS signing access is compromised:

- Cut off the compromised signing capability.
- Generate a genuinely fresh K2 and protect it.
- **Distrust K1** across every RS/RP, including JWKS caches and local configs.
- Measure propagation and handle offline regions per fail policy.
- Never block only one `kid` if the same key exists under aliases.
- Do not wait for K1 tokens to expire naturally if security objectives require earlier blocking.

### 17.3. Key Confusion from Stale Caches and `kid` Reuse

~~~text
Node A:
    kid=current -> K1 public.

Node B:
    kid=current -> K2 public.

K1 compromised:
    security policy = BLOCKED K1.
~~~

Without key identity/version/fingerprint binding, some nodes may keep trusting K1 under the `current` label. Avoid reusing `kid` for new key material without explicit semantics, and enforce monotonic key-trust state during emergencies.

### 17.4. Cache Refresh Only on Unknown `kid`

Some verifiers refresh JWKS only when encountering an unknown `kid`. Yet an attacker holding private K1 keeps using the old `kid` **already cached**, triggering zero refreshes. Therefore, emergency distrust needs an independent **push/invalidation/freshness path** decoupled from unknown-`kid` fallbacks.

### 17.5. Key Cache Fill Race

~~~text
T0: RS fetches stale JWKS from CDN; request still in flight.
T1: Security event BLOCKED K1; cache evicted.
T2: T0 fetch completes, writing public K1 back into cache.
T3: RS resumes accepting K1.
~~~

Calling `cache.evict()` alone is insufficient. Require **version-aware cache writes**, a separate blocked-fingerprint list, authoritative trust state, and readiness/fail-closed policies.

### 17.6. Cross-Region Restores Must Not Resurrect Blocked Keys

Yesterday's key-registry backup has `K1=ACTIVE`. Today K1 was compromised and marked `BLOCKED`. A DR restore from yesterday's backup must never reactivate K1. Replay security tombstones/versions from an authoritative journal before serving sensitive traffic.

### 17.7. Never Use Arbitrary Key Lookups as Availability Fallbacks

Wrong:

~~~text
Trusted JWKS unavailable.
    -> Try "jku" URL from JWT.
    -> Or trust locally cached client JWKS.
    -> Or skip verification until issuer recovers.
~~~

The right path is failing closed or using a trusted, sufficiently fresh snapshot/introspection mechanism per risk policy. **Availability tradeoffs must be explicitly assessed**, never turning an outage into a key-confusion hole.

## 18. Logging, Auditing, and Detecting Key Confusion Signals

### 18.1. Signals to Monitor

| Signal | What to Investigate |
|---|---|
| Sudden spike in JWTs with out-of-allowlist `alg` | Misconfiguration, scanning, or attacker probing |
| Unknown/unmatched `kid`s against issuer JWKS | Rotation lag, forged tokens, issuer mismatch |
| Requests carrying out-of-profile `jku`/`x5u` | Is dangerous dynamic fetching happening? |
| JWT with embedded `jwk` sent to Bearer API | Are DPoP/client public keys confused with issuer signers? |
| Issuer A's key used for token claiming issuer B | Cross-issuer key lookup |
| Both HMAC secrets and public RSA keys in same key resolver | Potential HS/RS confusion |
| OIDC ID token appearing in RS `Authorization` header | Cross-JWT confusion or client integration bug |
| `typ=dpop+jwt` accepted by API as access token | Broken token-purpose validation |
| New JWKS source added without approval | Key substitution / metadata compromise |
| An RS lags hours updating key trust | Stale cache / partition / DR bootstrap issue |
| Client registration key matches issuer public key material | Key reuse / suspicious configuration |
| Failed JWT checks retried automatically with another verifier | Potential fail-open/fallback path |

### 18.2. Log Metadata Without Storing Bearer Tokens

Policy-compliant audit fields:

~~~text
requestCorrelationId
resourceServerId / region
expectedIssuer
claimedIssuer (untrusted; must be labeled unverified)
tokenTypeHint / headerAlg / kid as untrusted metadata
keySelectionContext
trustedKeyFingerprint used
trustPolicyVersion
validationOutcome
failureCategory = WRONG_ALG | UNKNOWN_KID | WRONG_ISSUER | WRONG_AUD
~~~

Never log:

~~~text
Authorization: Bearer <RAW_ACCESS_TOKEN>
refresh_token=<SECRET>
id_token=<JWT_WITH_USER_CLAIMS>
privateSigningKey=<SECRET>
HMACSecret=<SECRET>
DPoPPrivateKey=<SECRET>
client_secret=<SECRET>
~~~

`kid`, claimed issuers, client IDs, and key fingerprints can also be sensitive metadata requiring retention/access controls. An attacker-supplied `kid` may carry control characters; **escape/normalize before logging** to prevent log injection.

### 18.3. A Passing JWT Signature Can Be a False Signal

If a verifier picks a **key from the wrong source**, `signature_valid=true` does not prove a valid token. Auditability requires tracking:

~~~text
signedWithKey = trusted issuer key?
selectedBy = configured issuer JWKS, not arbitrary header URL?
algorithm = approved for this issuer/token type?
claims = valid for resource?
principal = allowed for object/action?
~~~

### 18.4. Security Alerts When Key Trust Changes

Security logs must capture changes to:

- Issuer registrations and trusted JWKS URIs.
- Key set additions/removals and public key fingerprints.
- Allowed JWS algorithm lists.
- Client JWT authentication JWKSs.
- DPoP proof key-binding policies.
- Emergency blocked keys and cache-invalidation lag.

An attacker does not need the AS private key if they can alter an RS's trusted JWKS. Therefore, **permission to modify trust configuration** is as sensitive as issuer-signing capability itself.

## 19. Threat Model: Key Confusion at Every Hop Along the Token Path

| Entry Point / Boundary | Key Confusion Flaw | Potential Impact | Defensive Control |
|---|---|---|---|
| **Bearer token parser** | Header `alg` directly dictates verifier algorithm | HS/RS confusion or unsecured JWT accepted | Server-side algorithm allowlist |
| **JWKS selector** | Global key lookup by `kid` alone | Keys mixed across issuers/tenants | Issuer-scoped registry + key identity |
| **JWK source** | Token supplies `jku` as trusted source | Key substitution, SSRF | Configured trusted JWKS URI |
| **Certificate loader** | Token `x5u`/`x5c` acts as trust anchor | Arbitrary cert acts as issuer signer | PKI policy + issuer/key binding |
| **Embedded JWK** | Token's `jwk` verifies access token | Attacker self-issues key trust | Trust only issuer public key set |
| **JWK metadata** | Trusts `use=sig` on any JWK | Wrong-purpose key accepted | Trusted source + `use`/`key_ops` policy |
| **`alg=none` path** | Allows signatureless Bearer API calls | Self-asserted JWTs accepted | Reject unsecured JWTs in profile |
| **Critical extensions** | Ignores unsupported `crit` | Signing semantics misinterpreted | Reject unknown critical headers |
| **Issuer resolver** | Fetches JWKS from arbitrary claimed `iss` | Trusts arbitrary issuers or SSRF | Trusted allowlist + issuer recheck |
| **Token type** | API accepts ID token as access token | Login artifact calls APIs | Explicit access-token profile + `aud` |
| **Client assertion** | Client public key acts as AS signer | Client self-signs API tokens | Separate issuer/client key stores |
| **DPoP proof** | DPoP embedded JWK becomes AS key | Holder proof mistaken for token issuer | Separate proof check + `cnf` |
| **mTLS client** | Client cert signs issuer JWTs | Client identity becomes token issuer | Key purpose & certificate binding |
| **JWE recipient** | Decryption key treated as signing trust | Successful decryption mistaken for issuer authenticity | Inner JWS check when profile requires |
| **Tenant routing** | Unverified tenant claim selects arbitrary trust/policy | Cross-tenant impersonation | Tenant/issuer authorization binding |
| **Environment** | Prod trusts staging keys | Staging leak hits prod | Isolate dev/stage/prod |
| **Key rotation** | Reuses `kid`, stale caches | Nodes pick different keys | Version/fingerprint-aware rotation |
| **Emergency revoke** | Blocks one `kid`, misses same-key alias | Compromised K1 still works | Distrust actual key material |
| **Network failure** | Unknown key → accept unsigned token | Outage causes auth bypass | Fail closed |
| **Audit/logging** | Logs raw JWTs and dynamic key sources | Credential leak / hard-to-trace SSRF | Redaction + key-trust telemetry |
| **Authorization** | Verified JWT → grants all scopes/resources | BOLA/IDOR and role abuse | Resource/action/tenant checks |

### 19.1. Define Attacker Control Explicitly

A thorough threat model asks what the attacker controls:

~~~text
Level 1: JWT bytes (headers, payload, signature) sent to RS.
Level 2: Attacker's public JWK/JWKS endpoint.
Level 3: Public key inside a registered OAuth client.
Level 4: Client holder private key (DPoP/private_key_jwt).
Level 5: Permission to alter RS issuer/key configuration.
Level 6: Private AS signing key or KMS Sign capability.
~~~

These levels **do not strictly nest**; having a client private key does not imply having an AS private key. Each level has distinct attack paths and controls. Never label a verifier trusting the wrong public key as key compromise, and never minimize actual issuer private-key theft as mere key confusion.

### 19.2. Three-Layer Defense

**Crypto trust:** right issuer, JWKS, key, algorithm, and key lifecycle.

**Token context:** right token type, audience, claims/expiry, scope, and OAuth/OIDC profile.

**Business authorization:** right subject, client, tenant, resource, and action.

A token must clear **all three**. If the crypto layer breaks, business checks can reduce blast radius but cannot restore assurance that the real issuer minted the token.

### 19.3. Confusing Reverse Proxy Headers

If a Resource Server trusts `X-Authenticated-Issuer` or `X-Verified-Client-Cert` on any request, an attacker can bypass key-selection or TLS-binding logic with forged headers. Gateways/proxies must authenticate and **strip/overwrite** caller-supplied headers, passing verified info over a protected internal channel.

Use identity headers only within a clearly engineered trust boundary—never treat any `X-` header as proof of verification.

### 19.4. JWKS Source Compromise vs. Private Key Compromise

If an attacker alters an issuer's JWKS to add their public `KX`, RSs may trust attacker-signed `KX` tokens even though private key `K1` stays safe. Check:

- Who manages and publishes metadata/JWKS?
- Could DNS/TLS/CDN/proxies be compromised?
- Does the RS pin issuer/key policies appropriately?
- Are key-registry changes audited and approved?
- Post-remediation, have JWKS caches and token trust converged?

**Thus, the key trust source itself is a critical security asset**, not merely private key storage.

## 20. Key Confusion Test Matrix: Negative Cases Are Mandatory

Tests verifying "valid JWT is accepted" miss most key-confusion flaws. Submit **structurally valid tokens with the wrong trust context** and verify the system rejects every one.

### 20.1. JWS Algorithm and Key Type

| Test | Expected Result |
|---|---|
| RS256 JWT signed by AS, right issuer/audience | Passes crypto/token checks; proceeds to business policy |
| `alg=HS256` sent to RS256-only API | Rejects; never uses RSA public PEM as HMAC secret |
| `alg=none` with valid-looking claims payload | Rejects |
| `alg=PS256` when policy allows only RS256 | Rejects despite shared RSA family |
| `alg=ES256` when issuer uses only RSA | Rejects |
| JWK `kty=oct` placed in public JWKS | Fails security review; never publish secrets |
| EC key with wrong curve for algorithm | Rejects |
| EdDSA/OKP key passed to HMAC/RSA verifier | Rejects |
| JWK `use=enc` presented as signing key | Rejects per key purpose/profile |
| JWK `key_ops` unsuitable for verification | Rejects or skips key |
| JWT declares unknown critical header | Rejects |
| JWT lacks protected signature when profile mandates it | Rejects |
| Validly signed JWT with past `exp` | Rejects |
| JWT with lifetime exceeding policy maximum | Rejects if policy applies |

### 20.2. `kid` and JWKS Lookup

| Test | Expected Result |
|---|---|
| Issuers A and B share `kid=current` | Keys never mix across issuers |
| JWT declares another issuer's `kid` | Never uses key outside expected trust set |
| Nonexistent `kid` | Rejects; refreshes only from trusted JWKS URI if permitted |
| `kid` with path/SQL special characters | Never reads arbitrary files or injects raw SQL |
| Excessively long `kid` | Bounded or safely rejected |
| Missing `kid` when issuer JWKS has one matching key | Behavior per profile/library policy; never tries foreign issuer keys |
| Missing `kid` when JWKS holds multiple keys | Never accepts blindly; tries only trusted compatible keys if allowed |
| Same key material published under two `kid`s | Security policy tracks fingerprint accurately |
| Compromised K1 blocked, header swaps `kid` | Never re-enables trust in K1 |
| Stale JWKS cache after K1 revocation | RS blocks K1 via emergency trust state |
| Key K2 unknown to RS during rotation | Never skips verification to boost availability |

### 20.3. `jku`, `x5u`, `jwk`, `x5c`

| Test | Expected Result |
|---|---|
| JWT carries `jku` pointing to attacker URL | Verifier never fetches or trusts that source |
| JWT carries `jku` pointing to internal IP/hostname | No SSRF triggered by verifier |
| JWKS URL HTTP 30x redirects outside allowlist | Never follows redirect past trust policy |
| `x5u` points to attacker certificate | Never treated as AS issuer signer |
| JWT embeds attacker's public `jwk` | RS never uses it to verify access tokens |
| JWT embeds valid `x5c` chain with wrong issuer binding | Rejects |
| JWT declares `jku` matching trusted URL with weird query string | URL input cannot override trusted source |
| JWT with numerous unknown headers/extensions | Bounded parsing / rejects unsupported `crit` |
| Public JWK exposes private fields in JWKS | Triggers key-leak alert and incident handling |
| Unexpected JWKS changes from DNS/metadata | Detects publisher trust/source tampering |

### 20.4. OAuth/OIDC Token Purpose and Key Scopes

| Test | Expected Result |
|---|---|
| OP-signed ID token sent to Orders API | Rejects: wrong audience/type |
| RFC 9068 access token sent to OIDC ID-token validator | Rejects per token type/nonce/aud profile |
| `private_key_jwt` client assertion sent as bearer AT | Rejects; client key is not issuer key |
| DPoP proof sent as access token | Rejects |
| DPoP proof public JWK used as AS key | Never happens |
| DPoP proof with wrong method/URI | Rejects |
| DPoP `ath` mismatches access token | Rejects |
| DPoP proof `jti` replayed | Rejects per replay policy |
| mTLS-bound token used with different certificate | Rejects sender mismatch |
| Client mTLS certificate used to sign AS tokens | Distrusted by RS |
| JWT with `aud=payments` sent to Orders API | Rejects |
| JWT signed by issuer A claiming `iss=issuer B` | Rejects |
| JWT with `scope=orders:read` targeting Bob's resource | Rejects per resource authorization |
| Staging JWT sent to production API | Rejects with proper issuer/trust isolation |
| OAuth refresh token sent to RS | Rejects wrong credential/type |

### 20.5. Caching, Multi-Region, and Failure Modes

| Test | Expected Result |
|---|---|
| Region A marks K1 BLOCKED while Region B still caches K1 | Region B stops allowing outside freshness budget |
| Stale JWKS cache fill arrives after fresh invalidation | K1 is never overwritten back to trusted |
| Duplicate consumer event | Idempotent; key block remains intact |
| `K1 trusted v17` event arrives after `K1 blocked v18` | Never resurrects K1 |
| Newly scaled RS boots from image with old keys | Readiness requires current security state |
| Metadata/issuer endpoint unavailable | Never falls back to header `jku` |
| CDN JWKS serves stale key set | Block policy/freshness enforces SLO |
| RS restores old key-registry snapshot | Replays compromised-key tombstones |
| OAuth client rotates its public key | AS assertion verifier updates without disturbing RS issuer verifier |
| Key publisher compromised | Detection/auditing and trust recovery scoped to right issuer |
| Token carries unverified `iss` for unknown host | Never initiates arbitrary outbound connections |

### 20.6. Fixture Design Principles

In tests, create **synthetic keys**:

~~~text
K_AS_TEST    = issuer signing fixture key.
K_CLIENT_A   = client assertion fixture key.
K_DPOP_A     = DPoP holder fixture key.
K_TENANT_B   = other issuer fixture key.
~~~

Test each token against its expected trust source:

~~~text
valid issuer token:
    K_AS_TEST -> ACCEPT if claims/business policy pass.

wrong source:
    K_CLIENT_A -> REJECT even if RSA signature is valid under K_CLIENT_A.

wrong issuer:
    K_TENANT_B -> REJECT under issuer A verifier.

wrong purpose:
    K_DPOP_A -> REJECT as AS access token signer.
~~~

**Never use production signing keys to mint forged JWTs and replay them against production APIs** outside an explicitly approved, controlled security exercise. Negative tests in isolated environments suffice to verify implementations.

## 21. Integration Test Plan: Multi-Issuer Spring Security Verifier

A staging/test scenario:

1. Stand up mock ASs for issuer A and issuer B with independent JWKSs.
2. Assign the **same `kid`** to two distinct public keys to test namespacing logic.
3. Configure Orders API to trust issuer A for tenant A and issuer B for tenant B via allowlist.
4. Send valid JWT A; verify crypto/claims pass and order ownership runs.
5. Send JWT B to tenant A; confirm rejection despite B's valid signature.
6. Send ID token A to Orders API; confirm `aud=client A` is rejected.
7. Send `alg=HS256` token to an `RS256`-only API; confirm rejection.
8. Send token with `jku` pointing to a test-controlled JWKS; confirm zero key fetches outside trusted config.
9. Create an OAuth client fixture with key C1; confirm RS does not trust C1 as an AS signing key.
10. Simulate K1→K2 rotation, stale caches, K1 revocation, and stale restores.
11. Confirm regions/instances converge on trust policy and never fail open when metadata is unreachable.
12. Enable auditing while ensuring logs contain zero raw tokens or private keys.

### 21.1. Proving Fail-Closed Behavior

When no key is found:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <TOKEN_WITH_UNTRUSTED_KEY>
~~~

The RS must **never ALLOW**. Typically authentication failures return HTTP 401 / Bearer `invalid_token` per API profile/contract. During temporary trust-service outages, HTTP 503 may fit the architecture; the essential invariant is never turning an outage into authentication success.

### 21.2. Proving Full Token Profile Validation

Do not verify signature alone:

~~~text
signature valid using trusted issuer key   YES
issuer matches trusted issuer              YES
audience contains Orders API               YES
token type/profile matches access token    YES
expiry/nbf valid                           YES
scope sufficient                           YES
subject has permission on order 123        NO

=> REJECT by authorization policy.
~~~

### 21.3. Never Rely on Callback UIs to Test Cryptography

An app displaying "login succeeded" or redirecting the browser to Orders API does not prove the RS used the **right issuer signing key**. Tests must inspect **cryptographic verification paths** and RS request outcomes, not merely UI screens.

### 21.4. Verify the Exact Rejection Reason

A JWT returning 401 due to wrong `aud` **does not prove** the verifier rejected the attacker's public key. Build a fixture with valid-looking claims and the wrong key, then assert the matching failure category in logs without leaking secrets.

## 22. Code Review and Configuration Review Checklist

### 22.1. Mandatory Questions

1. **Where does the issuer come from?** Server allowlist or arbitrary unverified claim?
2. **Where does the JWKS URI come from?** Trusted issuer metadata or token `jku`/`x5u`?
3. Are **allowed `alg` values** pinned per issuer/type?
4. Are **key types** strictly checked (HMAC vs. RSA/EC/OKP)?
5. Could **public vs. private material** be mixed up in secret/key stores?
6. Are **key uses** (`sig`/`enc`/`verify`/`decrypt`) enforced?
7. Is the **`kid` cache namespace** bound to issuer/key-set identity?
8. Are **multiple aliases for the same key** tracked by fingerprint during revocation?
9. Is an **untrusted `jwk`** ever used as an AS signing trust root?
10. Are unknown **`crit`** parameters handled/rejected properly?
11. Are **token types** separated across access, ID, DPoP, client assertion, and logout JWTs?
12. Does **audience** match the exact resource, client, or token endpoint?
13. Are **scopes and authorization** enforced on action, resource, and tenant?
14. Do **multi-issuer** setups enforce allowlists/bindings without mixing staging and prod?
15. Can **rotation** accept K2 before the AS starts using it?
16. Are **compromised keys** blocked across all verifiers and caches?
17. Does the **fail mode** fail closed on unknown keys or JWKS timeouts?
18. Do **audits** record which trusted key fingerprint/issuer/algorithm was used?
19. Do **tests** cover HS/RS, `alg=none`, wrong issuer, wrong key, `jku`, and DPoP negative cases?
20. Can **incident response** restore issuer trust independently of attacker token claims?

### 22.2. Code Patterns Warranting Immediate Review

~~~text
readJwtHeader(rawToken).get("jku") -> httpGet(...)
readJwtClaims(rawToken).get("iss") -> fetchAnyDiscovery(...)
keyCache.get(kid)                 -> without issuer boundary
if signatureFails then allow
if jwksTimeout then skipVerification
if unknownKid then trust embedded jwk
if alg == HS256 then use publicPemAsHmacSecret
allIssuerKeys.addAll(clientRegisteredKeys)
if jwtDecodes then authenticated = true
if tokenHasScope then skipObjectOwnershipCheck
~~~

These patterns demand deep execution-path review, even if a given snippet behaves differently in some codebases. Their common thread: **unverified data promoted to authority**.

## 23. Practical Scenarios: Testing Reasoning and Defensive Design

### Scenario A — Public Key Used as HMAC Secret

Orders API should trust only RS256 JWTs, yet a custom verifier accepts header `alg=HS256` and uses the public RSA PEM as an HMAC secret.

**Question:** Does the attacker need to steal the RSA private key?

**Answer:** In a broken verifier like this, no. The public RSA PEM can be downloaded straight from JWKS. Pin `RS256`, bind key types, and never convert asymmetric public keys into symmetric secrets.

### Scenario B — JWT Requests `alg=none`

A JWT with valid claims and header `alg=none` with no signature arrives at a Bearer-protected API.

**Question:** Can we trust it because `iss` and `aud` look right?

**Answer:** No. The claims are unauthenticated; APIs requiring signed access tokens must reject unsecured JWTs.

### Scenario C — Two Issuers Share `kid`

Issuers A and B both use `kid=current` with different public keys. An RS caches solely by `"current"`.

**Question:** What is the problem?

**Answer:** The key cache lacks issuer namespacing, risking cross-verification or inconsistency. Scope key lookups by issuer, key set, algorithm, and purpose.

### Scenario D — JWKS URL Inside the Token

A JWT header contains `jku=https://attacker.example/jwks`. The RS downloads that JWK and verifies the token signature.

**Question:** Does a passing signature prove the AS signed it?

**Answer:** No. Attackers can host their own public key and sign with their private key. The RS must trust only JWKSs from verified issuer configuration/discovery.

### Scenario E — Remote Key Lookup Becomes SSRF

A verifier fetches `x5u` from an arbitrary token-supplied URL, causing the backend to hit internal network endpoints against policy.

**Question:** Is this a key bug or a network bug?

**Answer:** Both aspects apply: **key-source trust confusion** and **SSRF**. Never fetch arbitrary URLs from unverified headers; enforce redirect/host/network controls if remote references are truly required.

### Scenario F — Embedded JWK in Access Token

An attacker sends a Bearer JWT containing an embedded `jwk` with the attacker's public key. A custom RS uses that key to verify the JWT.

**Question:** Why is this unsafe?

**Answer:** The attacker supplies the very key the verifier trusts. Access-token signatures must be verified using issuer signing keys from a trusted registry, never self-declared JWKs.

### Scenario G — Embedded JWK in DPoP

A valid DPoP proof also carries a client-held public JWK.

**Question:** Is every token containing `jwk` invalid?

**Answer:** No. DPoP needs the public JWK to verify holder proof; the RS must still verify the **access token separately with the AS signing key**, then bind the proof thumbprint to `cnf.jkt` and the request.

### Scenario H — DPoP Proof Submitted as Access Token

A client sends a JWT with `typ=dpop+jwt` in the `Authorization: Bearer` header.

**Question:** What should the Resource Server do?

**Answer:** Reject for wrong token type/profile. A DPoP proof demonstrates holder-key possession for an HTTP request, not an access token authorizing API calls.

### Scenario I — ID Token Accepted by an API

Shop Web's OP-signed ID token has `aud=shop-web`; Orders API shares the OP JWKS and checks only the signature.

**Question:** Is a valid signature enough?

**Answer:** No. ID tokens belong to the RP, not as OAuth access tokens for Orders API. Enforce expected audience, token type/profile, and authorization.

### Scenario J — Client Assertion with Valid Signature

Client `expense-sync` signs a JWT assertion using private C1. Orders API verifies the assertion using C1's public key registered at the AS.

**Question:** Can API access be granted?

**Answer:** No. C1 is registered for **client authentication**, not issuer access-token signing. Separate the trust stores.

### Scenario K — Issuer B Spoofs Claim A

A JWT is signed with issuer B's key, yet its payload sets `iss=https://issuer-a.example`.

**Question:** If the RS trusts both issuers, should it ALLOW?

**Answer:** No. Signatures must bind to the **exact claimed and permitted issuer**. Never accept a B-signed token as issued by A.

### Scenario L — Staging Keys in Production

A production RS accidentally imports staging JWKS alongside production. Staging clients can mint tokens in the test environment.

**Question:** What is the risk?

**Answer:** Environmental trust boundaries are blurred. Even if the staging key hasn't leaked, production must not trust staging tokens against policy.

### Scenario M — SQL-Fragment `kid`

A custom key lookup concatenates raw JWT `kid` into an SQL query to find keys.

**Question:** Is "filtering quotes" enough?

**Answer:** No. Use parameterized queries and an issuer-scoped key registry; bound length/format and never place raw unverified values in SQL, filenames, or commands.

### Scenario N — JWKS Contains a `use=enc` Key

A verifier picks a JWK from its trust registry registered for encryption rather than signing.

**Question:** Can this key verify JWS JWTs?

**Answer:** Not if it violates purpose/policy; validate `use`, `key_ops`, algorithm/key type, and trusted registration. Never misuse a JWK solely because its key material parses.

### Scenario O — Valid Certificate Chain That Isn't the Issuer

A JWT carries `x5c` with a cert signed by a public CA, yet the key is not registered as an OP signing key.

**Question:** Is a valid cert chain sufficient?

**Answer:** No. PKI validity does not grant authority to sign access tokens for a specific issuer. Require trusted issuer/key binding.

### Scenario P — Unknown `crit`

A JWS header specifies a custom critical parameter unknown to the library.

**Question:** Should we ignore it and verify the signature anyway?

**Answer:** No. JOSE critical extensions must be understood and processed properly; unknown critical parameters must be rejected per spec/profile.

### Scenario Q — Nested JWE Decrypts Cleanly

A Resource Server decrypts an outer JWE using its own private key, then trusts `sub`/`scope` in the plaintext without verifying the inner JWS required by profile.

**Question:** What is wrong?

**Answer:** Decryption/authenticated ciphertext does not prove **the issuer signed the contents**. In sign-then-encrypt profiles, verify the inner JWS before checking claims.

### Scenario R — K1 Signing Key Compromised

AS `K1_private` is compromised; the RS still uses the right trusted `K1_public`.

**Question:** Is this key confusion?

**Answer:** The core issue is **key compromise**. Key lookup worked correctly, yet the signer lost exclusivity. Execute emergency distrust of K1 and rotate keys rather than merely fixing algorithm parsers.

### Scenario S — One `kid` Blocked While Same Key Has Another Alias

Security blocks `kid=old`, while the same public key K1 still appears under `kid=legacy`.

**Question:** Is key K1 completely blocked?

**Answer:** Not necessarily. Block by **key material/fingerprint** across the issuer trust set and purge all aliases/caches.

### Scenario T — KMS Key Safe, JWKS Publisher Compromised

Private K1 stays safe inside an HSM, yet an attacker inserts their public `KX` into the JWKS.

**Question:** Can forged `KX` JWTs be accepted?

**Answer:** Yes, if the RS trusts the compromised JWKS without adequate controls. This is key substitution / trust-source compromise without stealing `K1_private`.

### Scenario U — OAuth Client Registers a Public Key

Client C1 is allowed to update its own `private_key_jwt` public key in client registration.

**Question:** Should C1 be able to add that key to the AS JWT signing JWKS?

**Answer:** No. Client authentication trust and issuer signing trust are separate authority domains. Only approved issuer/key-management workflows may alter the AS JWKS.

### Scenario V — JWKS Timeout, Verifier Tries `jku`

The trusted AS JWKS endpoint temporarily stops responding. The RS falls back to `jku` in the token to avoid 401 errors.

**Question:** Is this safe?

**Answer:** No. That is fail-open / key-source substitution. Rely on sufficiently fresh trusted caches or return errors/fail closed per policy, never trusting token-selected sources.

### Scenario W — Valid Issuer JWT, Wrong Tenant

An access token has the right issuer, audience, signature, and `scope=orders:read`, yet the user requests an order in another tenant.

**Question:** Do key-confusion fixes stop this?

**Answer:** No. Enforce business authorization by principal, tenant, and resource ownership. Valid authentication never grants universal permissions.

### Scenario X — Client Cert Compromised

A client's mTLS private key is copied; the AS JWT signing key remains safe.

**Question:** Must we rotate the AS signing key?

**Answer:** Not automatically. Handle the client certificate/private key and cert-bound tokens, and assess client impersonation. Rotate the AS key only if evidence or risk assessment indicates it was also impacted.

### Scenario Y — Valid `alg` Using Another Issuer's Key

An API pins RS256 and selects a valid RSA public key, yet pulls it from issuer B's JWKS while the JWT claims issuer A.

**Question:** Did algorithm pinning solve key confusion?

**Answer:** No. Correct algorithm **does not replace issuer-to-key binding**. Verify against issuer A's trusted key set, then validate expected issuer and audience.

### Scenario Z — Missing `kid` on a Valid JWT

An issuer profile omits `kid` when operating a single signing key and verifiers hold a single trusted key.

**Question:** Is omitting `kid` always a vulnerability?

**Answer:** Not automatically. JWS does not make `kid` a universal security requirement; key selection can remain safe when **source, issuer, algorithm, and purpose** are tightly bounded and signatures verify properly. Multi-key/rotating systems should enforce explicit policies.

## 24. Incident Response Playbook When Key Confusion Is Detected

A key-confusion flaw can linger silently for a long time if apps log only "signature valid." Upon discovery, prioritize **stopping acceptance of tokens from the wrong trust source** and determining which unexpected API actions were permitted.

### 24.1. Step 1 — Identify the Broken Trust Boundary

Classify:

~~~text
Algorithm/key-type confusion:
    HS256/RS256, none, EC/RSA/OKP mismatch.

Key-source substitution:
    jku, x5u, jwk, x5c, JWKS/metadata publisher.

Issuer/client/tenant confusion:
    key from another issuer or client used as token signer.

Token-purpose confusion:
    ID token, DPoP proof, client assertion treated as access token.

Key compromise:
    actual private/HMAC/Sign capability stolen; requires dedicated playbook.
~~~

An incident can involve **multiple branches simultaneously**; confirming whether key material actually leaked or only the verifier trusted the wrong key is vital to picking the right response.

### 24.2. Step 2 — Containment

Actions per incident:

- Pin allowed JWT signing algorithms per issuer/profile; turn off uncontrolled fallbacks.
- Remove arbitrary `jku`/`x5u` dynamic key fetching from verifiers, or lock down to a trusted allowlist if mandated by profile.
- Separate issuer JWKSs from client/DPoP key stores.
- Reject non-API token types via `typ`/audience/profile checks.
- Audit issuer/JWKS metadata and roll back **only** to trusted config sources—never roll back a critical security deny/tombstone.
- Flush stale JWKS caches/RS trust state and enforce readiness checks on fresh nodes.
- Where confidence is lacking, fail closed on sensitive endpoints instead of accepting tokens with unclear signature provenance.

If an attacker altered the public JWKS, secure the publisher, CI/CD, DNS, and IAM before distributing a fresh trust set; fixing a JWKS file while an attacker holds the control plane will not last.

### 24.3. Step 3 — Scope Impact

Internal tracking table:

| Category | What to Collect |
|---|---|
| **Accepted JWTs** | Claimed/expected issuer, key identity, algorithm, token type, audience, decision |
| **Affected verifiers** | API gateways, RS/RP nodes, batch workers, regions, versions |
| **Trust configuration** | JWKS URI, issuer allowlist, client registrations, deployment history |
| **Time window** | When the bug shipped, latest key/trust changes, time of discovery |
| **Sensitive actions** | Transactions, data exports, role changes, tenant access, token exchanges |
| **Key material exposure** | Whether HMAC/private keys actually leaked vs. wrong public key trusted |
| **Propagated credentials** | Access/refresh tokens, sessions/grants minted via the flawed path |
| **Containment evidence** | Synthetic negative probes and policy versions across every RS |

**You cannot reliably reconstruct all past events solely from `signature valid` logs**, because signature validity might reflect the wrong public key. Cross-reference issuance logs, security events, resource access logs, and business transaction state from independent, trustworthy sources.

### 24.4. Step 4 — Assess Issued Tokens/Grants and Active Sessions

If attackers exploited key confusion to call APIs, those tokens could have:

- Modified account settings or grants.
- Triggered token exchanges to mint downstream tokens.
- Established BFF/RP sessions from forged ID tokens.
- Executed transactions or read data before the fix shipped.
- Been cached by gateways, introspection caches, or custom services.

Therefore, evaluate **revoking in-scope sessions/grants/tokens** and whether **server-side state changes** need rollback or deeper investigation. Fixing the verifier does not undo data already read or transactions already executed.

### 24.5. Step 5 — Publish New Security Configuration

~~~text
Security policy version v21:
    trustedIssuer = https://login.example.com
    allowedAlg = RS256
    trustedJwksUri = https://login.example.com/.well-known/jwks.json
    expectedAud = https://orders.example.com
    acceptedTokenType = OAuth access token
    clientKeysInIssuerTrust = forbidden
    arbitraryHeaderKeySource = forbidden
    blockedKeyFingerprints = [if applicable]
~~~

Distribute via a trusted configuration/event control plane enforcing monotonic versioning and catch-up. Prevent stale `v20` snapshots from other regions from overwriting `v21` security policy.

### 24.6. Step 6 — Verify at Every Enforcement Point

Dedicated key-confusion probe suite:

~~~text
Expected issuer key, proper claims:
    ALLOW only if business permission passes.

Client-owned key, same valid-looking claims:
    REJECT.

Other issuer key, same kid:
    REJECT.

JWT header jku with attacker JWKS:
    REJECT without arbitrary fetch.

HS256 with RSA public PEM as alleged secret:
    REJECT.

ID token or DPoP proof in access-token slot:
    REJECT.
~~~

Test at gateways, every RS instance, across regions, and on direct paths bypassing gateways. A single 401 for wrong audience does not prove trusted key selection works; use fixtures distinguishing each root cause.

### 24.7. Step 7 — Monitor and Post-Incident Review

- Metrics for `wrong_alg`, `untrusted_key_source`, `issuer_mismatch`, `wrong_token_type`, and `blocked_key`.
- Convergence time for every RS adopting the new trust policy.
- Tokens/grants/sessions revoked after the incident.
- Anomalous resource actions within the incident window.
- Code reviews of crypto libraries, custom verifiers, and dynamic tenant onboarding.
- Verify no secrets enter logs and client JWKSs remain separate from issuer JWKSs.
- Add regression and chaos tests.

An investigation may conclude **no evidence of exploitation was observed**, which does not prove zero exploitation occurred if logs are incomplete. Document observation boundaries and uncertainty explicitly.

## 25. Reference Design and Summary Checklist

### 25.1. Reference JWT Access Token Verification Pattern

~~~mermaid
flowchart TD
    A[Bearer access token] --> B[Resource Server policy]
    B --> C[Trusted issuer allowlist]
    C --> D[Trusted issuer JWKS / key registry]
    D --> E[Algorithm and key type constraints]
    E --> F{Signature verified under trusted issuer key?}
    F -- No --> X[Reject]
    F -- Yes --> G[Token type and claims validation]
    G --> H{iss/aud/time/scope correct?}
    H -- No --> X
    H -- Yes --> I[Revocation / session / key trust state if required]
    I --> J{Still valid under security policy?}
    J -- No --> X
    J -- Yes --> K[Resource + action + tenant authorization]
    K --> L{Allowed?}
    L -- No --> X
    L -- Yes --> M[Allow]
~~~

In practice, integrated libraries may order validation steps slightly differently. What is invariant is **never trusting unverified claims/headers as authority** and never letting requests alter trusted issuers or key sources.

### 25.2. Right vs. Wrong Comparison Table

| Decision | Wrong | Right |
|---|---|---|
| Choosing algorithm | Whatever `alg` the token sends | Issuer/profile allowlist |
| Choosing JWKS | Untrusted `jku` | Trusted issuer metadata/config |
| Choosing issuer | Arbitrary `iss` claim | Allowlist/routing hint, then verify binding |
| Choosing key | Global cache by `kid` | Scoped by issuer/key-set/algorithm/purpose |
| Using `jwk` | Trust embedded key as issuer key | DPoP holder key for DPoP proofs only, bind `cnf` |
| Using HMAC | Public RSA PEM as secret | Dedicated high-entropy secret if profile uses HS256 |
| JWE | Decrypt and trust claims | Validate inner signature/profile when required |
| Multi-tenant | Tenant claim grants itself access | Trusted identity → tenant authorization |
| Key rotation | Reuse `kid`, skip versioning | Public key rollout + fingerprint/trust state |
| Key compromise | Remove one `kid` | Distrust actual key material across all verifiers |
| Unknown key | Skip signature or arbitrary fetch | Reject/fail closed, trusted refresh only |
| Token type | Every JWT is an access token | Separate ID/access/client/DPoP/logout tokens |
| API access | Valid signature means ALLOW | Crypto + claims + current permissions |

### 25.3. Short Production Checklist

1. Pin issuer/JWKS URLs and appropriate algorithms/key types.
2. Never treat unverified token headers or claims as authority.
3. Never use global `kid`; isolate issuers, clients, tenants, and environments.
4. Never trust self-declared `jku`, `x5u`, `jwk`, or `x5c` without profile-mandated trust binding.
5. Never use public asymmetric keys as HMAC secrets.
6. Reject unsigned JWTs and unknown `crit` headers in required profiles.
7. Separate ID tokens, access tokens, client assertions, DPoP proofs, and logout tokens.
8. Validate expected `aud`, `iss`, `exp`, `nbf`, `typ`/profile, and scope.
9. For DPoP/mTLS, validate sender proofs/bindings **separately** from AS signatures.
10. For nested JWEs, never skip inner JWS verification when required by profile.
11. Separate signing, encryption, client, and public JWKS keys and enforce purposes.
12. Maintain key rotation and emergency distrust covering JWKS caches and regions.
13. On unknown keys or metadata outages, fail closed per risk policy.
14. Run negative tests for HS/RS, `none`, cross-issuer, cross-JWT, `jku`, and key aliases.
15. Still enforce business authorization on resource, action, and tenant.

### 25.4. One-Minute Takeaways

~~~text
JWT header alg:
    Must be constrained by a server-side allowlist.

JWT header kid:
    Only a hint to pick a key within the trusted issuer key set.

JWT header jku/x5u/jwk:
    Never automatically becomes an AS trust source.

RSA/EC/OKP public key:
    Not an HMAC secret.

OAuth client private key:
    Not an issuer signing key.

DPoP holder public key:
    Verifies proofs, never AS access tokens.

ID token:
    Does not replace an access token.

Signature valid:
    Meaningful only with the right issuer/key/algorithm/profile.

Authentication valid:
    Does not replace resource/action/tenant authorization.
~~~

**Conclusion:** **Key confusion is a trust-boundary flaw**: the verifier lets unverified data decide **which key, algorithm, or party** has authority to issue tokens. The solution is not merely "check signatures," but **pinning trusted issuers, JWKS/key purpose, allowed algorithms, token profiles, and audiences from server-side policy**; isolating AS, client, DPoP/mTLS, JWE, and environments; and protecting key rotation, caches, and failure modes. In OAuth 2.0/OIDC, even after proving a signature came from the right source, the RS must still enforce expiry, scope, revocation when needed, and per-resource/action permissions.

## References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JOSE protected headers, `alg`, `kid`, `jku`, `x5u`, `x5c`, `jwk`, `crit`, and signature verification.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK Sets, `kty`, `kid`, `use`, `key_ops`, and public/private key material.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): `HS256`, `RS256`, `PS256`, `ES256`, and JOSE algorithms.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims, `iss`, `aud`, `exp`, `nbf`, `jti`, and token validation.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): content encryption, JWE `alg`/`enc`, nested JWTs, and key management.
- [RFC 7638 — JSON Web Key Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): public JWK thumbprints for identifying key material.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm verification, cross-JWT confusion, issuer/audience/key binding, and mutually exclusive validation rules.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token type, issuer, audience, and resource server profile.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS, RS, clients, access/refresh tokens, and grants.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): OAuth security boundaries, token protection, and client/AS threats.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): `private_key_jwt`-style JWT client assertions, client key/issuer/audience binding.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): trusted AS metadata and `jwks_uri`.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): issuer identification and mix-up defenses in authorization responses.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): DPoP holder JWK/proof, `cnf.jkt`, replay, and token binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): client certificate authentication, `cnf` certificate thumbprints, and sender-constrained tokens.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange, subject/actor, and authorization grant boundaries.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, OP/RP claims, and token validation.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): OP issuer metadata and JWKS sources.
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): logout token JWT purpose, `events`, and `sid`/`sub`.
- [Spring Security Reference — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): `NimbusJwtDecoder`, issuer/JWKS, and custom validators.
- [Spring Security Reference — Resource Server Multitenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html): multiple issuers and authentication manager resolution.
- [OWASP JSON Web Token for Java Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html): JWT verification, cryptographic keys, token handling, and common pitfalls.
- [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth clients, authorization codes, token trust, and security.
- [OWASP Server-Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): URL/host controls when backend components fetch network resources.
