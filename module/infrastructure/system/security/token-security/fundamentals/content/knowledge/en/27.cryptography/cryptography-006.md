# Algorithm agility

## Learning objectives

In the **Cryptography** chapter of the **Token Security Fundamentals** module, **algorithm agility** (*the ability to transition cryptographic algorithms safely*) is the capability to **make controlled changes** to algorithms, parameters, keys, libraries, and protocols when new risks, compliance mandates, or operational needs arise—**without letting untrusted inputs downgrade protections**.

In OAuth 2.0 and OpenID Connect (OIDC), this is especially clear in JWT/JWS/JWE: an access token or ID token can declare `alg` in its header, yet **an unverified header has no authority to decide which algorithm the application will trust**. "Supporting every algorithm for easy compatibility" can reopen weak algorithms, confuse symmetric and asymmetric keys, or let another issuer's tokens cross authentication boundaries.

After this lesson, you will be able to:

1. Explain how **algorithm agility differs from arbitrary algorithm negotiation** and from merely swapping `kid`/signing keys.
2. Distinguish hashes, MACs, digital signatures, authenticated encryption, key agreement, and TLS in token systems.
3. Design **algorithm allowlists per issuer, token purpose, Client/Resource Server, and trust domain**, independent of unverified headers.
4. Compare `HS256`, `RS256`, `PS256`, `ES256`, and `EdDSA` along with key-type, key-size, library, and profile constraints.
5. Analyze `alg=none`, **RS256↔HS256 confusion**, downgrades, key confusion, `kid` injection, `jku`/`x5u`, and cross-JWT confusion.
6. Understand the differences among **JWS `alg`**, **JWE `alg`/`enc`**, JOSE `kid`/JWK/JWKS, and TLS cipher suites.
7. Plan phased migrations: inventory, prepare verifiers, publish keys, switch issuer signing, monitor, disable legacy algorithms, and bound rollbacks.
8. Apply these patterns in Java/Spring Security, separating signed ID tokens, JWT/opaque access tokens, Client assertions, DPoP proofs, and mTLS.
9. Test **happy paths, downgrades, operational failures, rotation, incidents, and per-object/tenant authorization**.

## 1. Cryptographic algorithms are not immutable forever

An access-token issuer may use RSA keys with `RS256` today, and later need to move to `PS256` or `ES256` for policy or operational reasons. If code hardcodes a single algorithm with no update plan, the system can hit downtime when the issuer changes signing schemes. Conversely, if a verifier accepts **whatever `alg` the JWT claims**, the system risks impersonation.

**Algorithm agility** is the ability to **migrate through governed, tested mechanisms**, not the ability to **automatically trust weaker mechanisms**.

~~~text
Before migration:
  AS signs JWTs with RS256 + private key A.
  RS accepts only RS256 and public key A from the trusted issuer.

Controlled transition phase:
  AS publishes public key B suitable for PS256.
  RS temporarily accepts {RS256, PS256} from the trusted issuer
    with explicit key types, key IDs, token profiles, and a deadline.
  AS starts issuing PS256 JWTs with private key B.

After migration:
  RS accepts only PS256 per policy.
  RS256 is removed from the allowlist; key A is retired.
~~~

**The example shows one transition option**, not a claim that PS256 is always optimal for every system or OP. If libraries, industry standards, or the AS lack support, choose an appropriate migration path rather than inventing an algorithm.

### Three "changes" that are not the same

| Activity | Primary change | Changes the algorithm? | Example |
|---|---|---|---|
| **Key rotation** | Swap **key pair/secret** while keeping the algorithm. | Not necessarily. | `RS256/key-A` → `RS256/key-B`. |
| **Algorithm migration** | Change allowed cryptographic algorithm or parameters. | Yes. | `RS256` → `PS256`. |
| **Protocol/format migration** | Change credential profile or representation. | May relate, though broader. | JWT access token → opaque token with introspection. |
| **Crypto provider migration** | Change library/JCA provider, KMS/HSM, hardware. | May keep the same `alg`. | Switch signing service while keeping `PS256`. |

Each activity requires different tests. **Changing `kid` alone in a JWT does not prove the algorithm or key material changed**, and **adding a new algorithm to an allowlist does not ensure the issuer actually emits tokens under it**.

## 2. Map your cryptography before designing agility

In a token platform, primitives serve distinct roles:

| Mechanism | Example | What does it prove/protect? | Does not automatically guarantee |
|---|---|---|---|
| **Hash** | SHA-256 | Produces digest with collision/preimage properties under security assumptions. | Does not prove who issued the message. |
| **HMAC/MAC** | HMAC-SHA-256 (`HS256` in JOSE). | Integrity/authenticity among parties holding the same secret. | Does not distinguish which shared-secret holder created the MAC. |
| **Asymmetric signature** | RSA-PSS, ECDSA, EdDSA. | Private key signs; matching public key verifies. | That the JWT payload is confidential or issuer/audience/scope are valid. |
| **Authenticated encryption (AEAD)** | AES-GCM. | Content confidentiality and ciphertext/tag tamper detection when used properly. | Which APIs the JWT subject may call. |
| **Key agreement/encapsulation** | ECDH-ES in an appropriate JOSE profile. | Establishes/wraps keys for encryption. | Client/RS authorization policies. |
| **CSPRNG** | `SecureRandom`/KMS RNG. | Generates unpredictable nonces, tokens, secrets, or key material. | That secrets will be stored safely afterward. |
| **TLS** | TLS 1.2/1.3 with appropriate cipher suites. | Protects transport channel and authenticates endpoints per trust store. | That JWT contents are valid or the Client was granted scopes. |

### Layers commonly appearing in Authorization Code + PKCE

~~~mermaid
flowchart TD
    C["OAuth Client"] -->|"Authorization Code + PKCE S256"| AS["Authorization Server"]
    AS -->|"JWS: private signing key"| AT["JWT access token"]
    AS -->|"Opaque access token per profile"| OP["Opaque token"]
    AT --> RS["Resource Server"]
    OP --> IN["Trusted introspection"]
    IN --> RS
    RS -->|"JWK public key + JOSE policy"| V["Verify issuer/signature or status"]
    V --> A["Validate aud, type, exp, scope, tenant/object"]
    A --> R["Permit or deny"]
~~~

**PKCE `S256` does not mean Access Tokens must use `HS256` or `RS256`.** PKCE uses SHA-256 to derive the **code challenge** from the code verifier; it is not the JWT signing algorithm. The `JWS alg` is an independent choice from TLS algorithms, storage encryption, or PKCE's hash function.

## 3. Trust boundary: who gets to choose the algorithm?

A JWT has a protected header:

~~~json
{
  "alg": "RS256",
  "kid": "signing-key-01",
  "typ": "at+jwt"
}
~~~

Header fields are **signature-protected**, yet **before signature verification**, they are merely sender-supplied data. The verifier may read `alg` and `kid` to **route to a policy-approved algorithm/key**, never treating them as **commands granting privileges**.

### Decision authority

| Property | Who holds decision authority? |
|---|---|
| Which issuers are trusted | Administrative trust configuration of the RP or RS. |
| Which token profiles are accepted | RP/RS per OIDC/OAuth and business contract. |
| Allowed signing algorithms | Verifier policy per issuer/profile, aligned with verified registrations/metadata. |
| Which key set to use | Trusted issuer → trusted metadata/`jwks_uri` or trusted key registration. |
| Which key `kid` selects | Verifier looks up **inside that trusted key set**, checking uniqueness/compatibility. |
| Whether `aud`, `scope`, `exp` are valid | Verifier per resource/client policy after signature verification. |
| Whether user can access a specific order | Resource Server and trusted business data/rules. |

### One-way flow rule

~~~text
Trusted policy -> decides accepted algorithms/keys/token types
Unverified JWT header -> may only hint selection within policy
Valid JWS signature -> permits trusting claims under policy
Validated claims -> proceeds to authorization, never auto-widens rights
~~~

Never do:

~~~text
JWT header alg -> automatically enable that algorithm
JWT header jku -> fetch arbitrary public key and trust it
JWT payload iss -> automatically trust an unregistered issuer
JWT payload scope -> bypass Resource Server policy
~~~

## 4. `alg=none`: unsigned tokens are not "flexibility"

JOSE defines `alg="none"` for specific **unsecured JWS** contexts, yet **OAuth/OIDC tokens requiring signer authentication** must not accept unsigned content merely because a JWT declares `alg=none`.

### Attacker-crafted token

~~~json
{
  "alg": "none",
  "typ": "JWT"
}
~~~

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "admin",
  "aud": "orders-api",
  "scope": "orders:delete",
  "exp": 1893456600
}
~~~

If a verifier simply decodes the payload and skips signature verification because the header says `none`, an attacker can **write arbitrary claims**. Defenses:

1. **The token profile must require signatures** when that is the AS/RP/RS contract.
2. Allowlist only approved signing algorithms.
3. Never let a JWT header switch into an "unverified" mode.
4. After verifying, continue checking issuer, audience, token type, and expiration.
5. Test unsigned tokens, missing signatures, and malformed compact serializations.

You cannot fix this by "hiding `alg` from JSON." The JWT/JWS processor must actively **reject** anything outside the profile, even when structured to mimic a real token.

## 5. Algorithm confusion: RSA public key misused as HMAC secret

A classic flaw arises when a library or custom code accepts both **`HS256` and `RS256`** without enforcing proper key-type binding.

### Vulnerability model

~~~text
Valid system:
  AS signs RS256 using an RSA private key.
  RS verifies using the public RSA key from JWKS.

Attacker:
  Fetches the RSA public key (which is public).
  Creates a JWT with alg=HS256.
  Uses the RSA public key bytes as an HMAC "secret".

Flawed verifier:
  Sees header alg=HS256 and calls HMAC verify
  using the same key variable holding the RSA public key.
  If misconfigured, it may accept the attacker-forged MAC.
~~~

**This is not a flaw in RSA or HMAC when used properly.** It is a bug from **mixing two algorithm classes and key types** at the verifier.

### Countermeasures

| Rule | Reason |
|---|---|
| If the issuer signs `RS256`, verifier **allows only `RS256`** during that policy phase. | Attacker header cannot pick HS256. |
| Public RSA/EC keys serve strictly as **asymmetric verification keys**. | Cannot accidentally be fed as an HMAC secret. |
| JWK `kty`/`use`/`key_ops`/`alg` must match profile. | Blocks key-type/usage confusion. |
| Maintained JOSE library with explicit algorithm allowlists. | Avoids hand-rolled cryptographic branching. |
| Negative test with forged HS256 token signed with public key bytes. | Catches regressions. |

**Never write `verifySignature(jwt, key)` and let it guess every algorithm from the header.** Key type, purpose, and algorithm must be dictated by a **trusted verification policy**.

## 6. Downgrade attacks during migration

Algorithm agility can inadvertently enable downgrades:

~~~text
Month 1:
  Verifier accepts RS256.

Month 2:
  Verifier accepts RS256 + PS256 for transition.
  Issuer begins signing PS256.

Month 6:
  Verifier still allows RS256 "just in case."
  An old Client is still permitted to issue/accept RS256 tokens,
  or an old/weak key leaks.

=> Transition policy never ends.
~~~

### Forms of downgrade

- **Open-ended algorithm fallback**: legacy algorithm remains accepted indefinitely.
- **"Try all algorithms"**: if the new `alg` fails, the verifier tries others to make the token pass.
- **Cross-issuer key fallback**: when `kid` is missing, try keys from another issuer.
- **HMAC fallback**: switching from asymmetric to shared secrets for convenience.
- **Unsigned fallback**: decoding claims and continuing when verification fails.
- **TLS fallback**: disabling certificate validation or falling back to HTTP when JWKS/token endpoints error.
- **Tenant-specific bypass**: adding an exception for a "legacy tenant" without scoping/typing/expiring it.

### Prevention

A transition phase must have an **owner, allowlist, permitted signer list, deadline, and usage metrics**. Once the last signer moves and old tokens expire/leave trust per policy, **remove the old algorithm from verifiers**. If long-term compatibility with a legacy token producer is unavoidable, isolate it inside a dedicated trust domain/adapter with formal risk acceptance rather than making the exception a system-wide default.

## 7. Comparing common JOSE signature algorithms

| JOSE `alg` | Primitive | Key type | Strengths | Conditions/cautions |
|---|---|---|---|---|
| **`HS256`** | HMAC-SHA-256. | Shared symmetric secret, `kty=oct`. | Efficient and simple among mutually trusting parties protecting the secret. | Any verifier holding the secret **can also mint tokens**; unsuitable for public RSs needing verify-only. |
| **`RS256`** | RSASSA-PKCS1-v1_5 + SHA-256. | RSA private/public. | Broad compatibility; verifiers need only the public key. | Manage RSA key size, proper profile padding, library support; never confuse with HMAC. |
| **`PS256`** | RSASSA-PSS + SHA-256. | RSA private/public. | PSS signature with sound security properties when implemented properly. | Verify JWA PSS parameters, library, HSM, and issuer/RS support. |
| **`ES256`** | ECDSA P-256 + SHA-256. | EC key on P-256. | Compact public keys/signatures, popular in JOSE. | Curve validation, secure ECDSA nonces, JOSE signature encoding differs from DER; use proper library. |
| **`EdDSA`** | Edwards-curve signature per JOSE profile. | OKP (e.g., Ed25519). | Convenient in some systems/hardware; signers avoid manual ECDSA nonce handling. | Use only when AS/RP/RS, crypto providers, profiles, and internal standards actually support it. |

### Do not pick algorithms by signature length alone

The decision also depends on:

1. **Threat model**: who issues tokens, who only verifies, number of RSs, and trust boundaries.
2. **Profile**: OIDC ID token, RFC 9068 access token, Client assertion, DPoP.
3. **KMS/HSM/JCA providers** and algorithm availability in current infrastructure.
4. **Approved algorithms and parameters** per organizational/regulatory compliance.
5. **Signing/verification speed, JWT size, network/CDN caching, and device capability**.
6. **Migration and rollback roadmap**: issuing and validating older tokens during TTL windows.
7. **Upgradeability of Clients and Resource Servers**, especially external ones.

Minimum RSA key sizes must satisfy policy-approved security strength (e.g., 2048-bit RSA or higher in many deployments), though exact requirements depend on profile, key cryptoperiod, and policy. **Never generate new 1024-bit RSA keys** just for "smaller tokens and faster signing." Never assume every library or recipient supports EdDSA/ES256.

### Shared-secret JWTs are rarely ideal for many RSs

If an AS signs JWTs with `HS256` and distributes **the same HMAC key** to 10 Resource Servers to verify, any compromised RS can **mint new JWTs appearing signed by the AS**. With separate AS/RSs, **asymmetric** signing is usually preferable: RSs hold only public keys. If `HS*` is used, enforce **trusted secret distribution**, strict signer/verifier boundaries, and safe rotation.

## 8. JWK/JWKS: algorithms must match keys

A JWKS might look like:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "rsa-legacy-a",
      "use": "sig",
      "alg": "RS256",
      "n": "<BASE64URL_RSA_MODULUS>",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "kid": "rsa-pss-b",
      "use": "sig",
      "alg": "PS256",
      "n": "<BASE64URL_RSA_MODULUS_NEW>",
      "e": "AQAB"
    },
    {
      "kty": "EC",
      "kid": "ec-p256-c",
      "use": "sig",
      "alg": "ES256",
      "crv": "P-256",
      "x": "<BASE64URL_X>",
      "y": "<BASE64URL_Y>"
    }
  ]
}
~~~

**Bracketed key values are placeholders** and cannot verify real tokens. Public JWKSs must contain only **public key parameters** for verification—never RSA `d/p/q`, EC private `d`, or symmetric HMAC secrets.

### Fields that must align

| Attribute | Proper usage |
|---|---|
| **`kid`** | Hint to pick the **right key in the issuer's key set**. Not a secret, not a global identity. |
| **`kty`** | `RSA` for `RS*`/`PS*`, `EC` with matching curve for `ES*`, `OKP` for EdDSA per profile, `oct` for symmetric keys. |
| **`use`** | `sig` for signatures, `enc` for encryption when present. Never verify signatures with an encryption key outside policy. |
| **`key_ops`** | Described operations like `sign`, `verify`, `encrypt`, `decrypt`; must be consistent with `use` if both appear. |
| **`alg`** | Intended algorithm for the key if published; **does not widen the verifier's allowlist**. |
| **`crv`** | Verify curve compatibility, e.g., `ES256` with `P-256`. |
| **`x5c`/`x5t#S256`** | Certificate/thumbprint metadata; does not replace trusted issuer/key-source policy. |
| **Private parameters** | Stay strictly at signing/decryption holders; **never publish in public JWKS**. |

### Never assume `kid` is globally unique

~~~text
Issuer A:
  kid=signing-v2, key=A2

Issuer B:
  kid=signing-v2, key=B2

Wrong:
  globalKeys["signing-v2"] = whichever key arrived first.

Right:
  verifier maintains separate key sets per issuer/trust domain,
  matching kid only within the corresponding issuer's keys.
~~~

If `kid` is absent or duplicate `kid`s create ambiguity, follow the registered profile rather than **arbitrarily picking the first array element**. Some profiles/issuers may allow selecting a single matching key when `kid` is omitted; configure this explicitly.

## 9. Discovery metadata and trusted key sources

An OIDC Client/RP can discover OP configuration:

~~~http
GET /.well-known/openid-configuration HTTP/1.1
Host: auth.example.test
Accept: application/json
~~~

~~~json
{
  "issuer": "https://auth.example.test",
  "jwks_uri": "https://auth.example.test/oauth2/jwks",
  "id_token_signing_alg_values_supported": ["RS256", "PS256"],
  "authorization_endpoint": "https://auth.example.test/oauth2/authorize",
  "token_endpoint": "https://auth.example.test/oauth2/token"
}
~~~

This is **illustrative metadata**. `id_token_signing_alg_values_supported` advertises OP signing capabilities for **ID tokens**; it does not automatically authorize a Resource Server to accept all those algorithms for **access tokens**. Client-registered/negotiated algorithms, key policies, and token profiles must be checked separately.

### Trust in a chain

~~~mermaid
flowchart TD
    I["Registered trusted issuer"] --> M["Fetch discovery/AS metadata over HTTPS"]
    M --> Q{"Metadata issuer matches expected issuer?"}
    Q -- No --> D["Reject"]
    Q -- Yes --> J["jwks_uri from trusted metadata"]
    J --> K["Fetch/cache JWKS with TLS and bounds"]
    K --> P["Filter key type/use/kid/alg per verifier policy"]
    P --> V{"Verify JWS signature?"}
    V -- No --> D
    V -- Yes --> C["Validate claims + token purpose + audience/scope"]
    C --> A["Authorization at API/RP"]
~~~

**Never extract a JWKS URL from an unverified token's `iss` claim and automatically trust a new issuer.** Trust anchors begin from **configured issuers**, never from attacker-supplied payload strings.

### `jku`/`x5u` injection and SSRF

~~~json
{
  "alg": "RS256",
  "kid": "attacker-key",
  "jku": "https://attacker.invalid/keys.json",
  "x5u": "http://169.254.169.254/metadata"
}
~~~

If a verifier automatically fetches `jku`/`x5u` from a JWS header, an attacker can serve their own keys and force the verifier to trust them, or trigger **server-side request forgery (SSRF)**. By default, **do not follow** these URLs outside a profile enforcing strict allowlists/trust validation. Enforce URL, DNS/IP/redirect, response size/time, and source-trust limits if a profile requires fetching.

## 10. Bind algorithms to the exact token purpose

Accepting the same signing algorithm from an issuer **does not mean accepting every JWT signed by that issuer**. JWT is a container; **ID tokens, access tokens, Client assertions, DPoP proofs, and logout tokens** serve different purposes.

| Token/JWS | Recipient | Notable header/profile | Non-signature checks |
|---|---|---|---|
| **OIDC ID token** | Relying Party/Client. | Signing `alg` accepted by OP/RP; OIDC profile. | `iss`, `aud` containing `client_id`, `exp`/`iat`, `azp`/`nonce`/hashes when applicable. |
| **JWT access token** | Resource Server named in `aud`. | RFC 9068 mandates token type handling, typically `typ=at+jwt`. | `iss`, `aud`, timestamps, scope, and object/tenant authorization. |
| **JWT Client assertion** | AS token endpoint. | RFC 7523 and client auth profile. | `iss`/`sub`, AS `aud`, `exp`/`iat`/`jti` per policy, registered client keys. |
| **DPoP proof JWT** | AS/RS requiring proof per RFC 9449. | `typ=dpop+jwt`, allowed asymmetric `alg`, public JWK in header. | `htm`, `htu`, `iat`, `jti`, `ath`/nonce when applicable, key-token binding. |
| **OIDC Logout Token** | RP back-channel logout consumer. | Logout Token profile, OP key trust. | Issuer/audience, `events` claim, time/ID; never confuse with ID/access tokens. |
| **Refresh token** | AS token endpoint. | Usually opaque; if JWT-formatted, its own profile. | Grant/family/client binding, expiry, rotation/revocation; never sent to RS. |

### Cross-JWT confusion

~~~text
ID token:
  iss = https://auth.example.test
  aud = shop-web
  sub = user-123
  valid RS256 signature

Orders Resource Server:
  Expected audience = orders-api
  Expected token type = access token

=> REJECT. Never use an ID token to call Orders API.
~~~

**Algorithm agility must never break type separation**: even as an issuer shifts from RS256 to PS256, verifiers must enforce **exact token type and intended audience**. A token with a valid signature and valid `sub` but wrong `aud` must still be rejected.

## 11. ID tokens and OIDC algorithm policy

### Checks required

When an RP receives an asymmetrically signed ID token:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "shop-web",
  "exp": 1893456600,
  "iat": 1893456000,
  "nonce": "<NONCE_FROM_ORIGINAL_REQUEST>"
}
~~~

1. RP determines the **trusted OP/issuer bound to the authorization transaction**, never trusting arbitrary token issuers.
2. Fetches **trusted signing keys** from `jwks_uri` in verified OIDC metadata.
3. Permits only **OIDC ID token signing `alg`** per registration/policy and matching key type.
4. Verifies the JWS signature before trusting claims.
5. Verifies `iss` matches, `aud` contains the **Client ID**, and `azp` when OIDC rules require it.
6. Validates `exp`/`iat`, `nonce` if sent/required by profile, and `auth_time` when `max_age` or policy requires it.
7. Validates `at_hash`/`c_hash` when required by flow/profile; do not mandate unconditionally across all Code flows.
8. Never uses the ID token as an authorization credential for the Orders API.

### ID token migration involving Client registration

An OP may advertise multiple algorithms, while a **specific Client** registers a single ID token signing algorithm. When changing algorithms, ensure:

- Client libraries/JWK processors support it.
- Client registration/metadata stay consistent.
- The HSM/issuer actually signs new tokens with the expected `alg`.
- The RP verifies new key caches are warm before disabling the old `alg`.
- OIDC rules such as `nonce`, `aud`, and `azp` remain intact across the `alg` change.

## 12. JWT access tokens and Resource Server policy

Suppose Orders API accepts JWT access tokens only from `https://auth.example.test`:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456600
}
~~~

**The payload is illustrative**, not a signed token. If the issuer changes `alg`, the RS must:

1. Accept only the configured issuer and that issuer's keys/JWKS.
2. Accept only signing algorithms **allowlisted for Orders JWT access tokens**.
3. If following **RFC 9068**, check token type `at+jwt`/profile equivalent and mandatory claims.
4. Verify the signature and matching key/`kid`/key use.
5. Validate `aud=orders-api`, `exp`, `nbf`, `iss`, and time constraints.
6. Validate `scope=orders:read` for read actions; tenant, owner, and object-level permissions remain Orders' responsibility.
7. If the RS requires revocation state, add introspection/denylist/grant version checks; a valid signature does not prove the token was not revoked.
8. If the token is DPoP/mTLS-bound, enforce sender proof/certificate checks accordingly.

### A note for testers

**A valid JWT signature does not mean valid authorization.** Any change in algorithms or keys must **preserve audience, token-type, and authorization policies**—never switch an old validator to "decode claims only" for migration convenience.

## 13. Opaque tokens and AS-side algorithm agility

OAuth 2.0 **does not require** access tokens to be JWTs. A system using **opaque access tokens** can query status via **RFC 7662 introspection**:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_AUTH>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>
~~~

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": "orders-api",
  "scope": "orders:read",
  "sub": "user-123",
  "exp": 1893456600
}
~~~

With opaque tokens, the **RS cannot inspect JWS `alg`/`kid` to verify the token**, because there is no JWS to decode. AS algorithm agility can happen inside storage/token generators, RS→AS transport, internal token verifiers, or internal signing mechanisms, yet **does not turn an opaque string into a JWT**.

### Mistakes when changing token formats

- **JWT → opaque:** if RSs keep trying to decode JWTs, requests break; establish an introspection/state contract and RS credentials.
- **Opaque → JWT:** if RSs check only `exp` while skipping signature/issuer/audience, migration opens severe vulnerabilities.
- **RS accepting both formats:** enforce explicit policy so parser selection cannot weaken authentication or create an `"unknown token = trusted"` fallback.
- Introspection responses may be cached; revocation/TTL and audience must still be enforced by the RS.

## 14. JWE: two algorithm dimensions to govern

**JWS** protects integrity and signer authenticity; **JWE** protects content confidentiality via authenticated encryption. In JWE, headers normally contain **two** key algorithm fields:

- **`alg`**: **key management/agreement algorithm** (e.g., `RSA-OAEP-256` or an `ECDH-ES` profile).
- **`enc`**: **authenticated content encryption algorithm** (e.g., `A256GCM`).

### Illustrative header

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "recipient-encryption-key-2026",
  "cty": "JWT"
}
~~~

JWE Compact Serialization normally has **five components**:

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

**Never confuse `alg=RSA-OAEP-256` in JWE with `alg=RS256` in JWS.** One uses a public key to encrypt/wrap a key; the other uses a private key to sign data.

### Principles for JWE agility

1. Accept only **profile/policy-approved `alg`/`enc` pairs**, never arbitrary headers.
2. Use **authenticated encryption** and validate tags strictly; avoid unauthenticated CBC without an accompanying MAC.
3. With AES-GCM, ensure **no nonce/IV reuse under the same key** per scheme rules; pick libraries that manage this properly.
4. Separate **signing keys** from **recipient decryption keys** by purpose; never publish private decryption keys in public JWKS.
5. Carefully evaluate legacy key-management algorithms such as `RSA1_5` against security recommendations/profiles; never keep weak algorithms merely because they exist in the JWA registry.
6. When changing `enc`/`alg`, test interoperability, key IDs, KMS/HSM support, token size, canonicalization, and error messages that do not leak sensitive data.
7. If a JWT is **signed then encrypted** or **encrypted then signed** per profile, verify **all mandatory layers**; successful decryption does not automatically authenticate claims/issuer.
8. Be cautious with **compression + secrets + attacker-controlled plaintext** due to side-channel risks; never enable `zip` merely to shrink tokens without threat modeling.

### Policy separation example

~~~yaml
# Illustrative policy; NOT a default Spring/JOSE config.
trusted_issuer: https://auth.example.test
token_type: id_token_encrypted
allowed_key_management_algorithms: [RSA-OAEP-256]
allowed_content_encryption_algorithms: [A256GCM]
require_inner_signed_jwt: true
inner_signed_jwt_algorithms: [PS256]
recipient_private_key_source: protected-keystore
~~~

This is **pseudoconfig** for policy thinking; profiles may stipulate different sign/encrypt ordering and claims. Never pass custom-named YAML fields expecting a framework to enforce them automatically.

## 15. Client authentication via JWT assertions has its own algorithm policy

OAuth Clients can authenticate to the AS token endpoint via registered methods such as:

| Method | Primary credential | Algorithm policy |
|---|---|---|
| **`client_secret_basic`** | Client ID and shared secret via HTTPS Basic. | Not a JWT signing `alg`; must protect secret/TLS. |
| **`client_secret_post`** | Shared secret in POST body over HTTPS. | Not a JOSE `alg`; restrict body logging. |
| **`client_secret_jwt`** | JWT client assertion HMAC-signed with shared secret. | Only HMAC algorithms/profiles supported by Client/AS; high-entropy unexposed secret. |
| **`private_key_jwt`** | JWT client assertion signed with Client's private key. | AS allowlists asymmetric `alg` and verifies with the **public key registered for that exact Client**. |
| **mTLS client authentication** | Client's TLS client certificate and private key. | TLS/X.509 policy, distinct from JWT access-token `alg`. |

### Example `private_key_jwt` assertion

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
client_id=billing-worker&
client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&
client_assertion=<URL_FORM_ENCODED_SIGNED_CLIENT_ASSERTION>
~~~

The client assertion might have the protected header:

~~~json
{
  "alg": "PS256",
  "kid": "billing-client-key-v3",
  "typ": "JWT"
}
~~~

And illustrative payload:

~~~json
{
  "iss": "billing-worker",
  "sub": "billing-worker",
  "aud": "https://auth.example.test/oauth2/token",
  "iat": 1893456000,
  "exp": 1893456060,
  "jti": "unique-assertion-id"
}
~~~

**All values and timestamps are examples**, not a signed JWT. Depending on profile, the AS must verify `iss`/`sub` representing the Client, `aud` matching the AS, expiration, registered algorithm/key, and replay defense on `jti`/assertions per policy. Never accept Client A's JWT assertion merely because its signature verifies against a key in the **OP JWKS**.

### Key boundaries between Client and AS

~~~text
AS signs access tokens:
  AS private signing key
  -> Resource Server verifies via trusted AS public JWKS.

Client authenticates via private_key_jwt:
  Client private signing key
  -> AS verifies via public key registered for that exact client_id.
~~~

These two key sources **must never be mixed**. Switching the **access token** signing algorithm does not necessarily require changing the **Client assertion** algorithm. Conversely, changing a Client's `private_key_jwt` algorithm requires AS support and updating registration/key policy, without automatically affecting RSs.

## 16. DPoP proof: another JWT with a distinct trust boundary

**Demonstrating Proof of Possession (DPoP, RFC 9449)** uses a JWT proof to prove the Client can use the associated private key and bind the request. A DPoP proof is neither an access token nor an OIDC ID token.

### Illustrative DPoP protected header

~~~json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<PUBLIC_X>",
    "y": "<PUBLIC_Y>"
  }
}
~~~

### Illustrative DPoP proof payload

~~~json
{
  "htm": "GET",
  "htu": "https://api.example.test/orders",
  "iat": 1893456000,
  "jti": "proof-unique-id",
  "ath": "<HASH_OF_ACCESS_TOKEN>"
}
~~~

In DPoP, the public JWK may be embedded directly in the proof header per RFC 9449. This **differs** from fetching AS signing keys from a trusted OP JWKS:

1. RS/AS accept only **profile-appropriate asymmetric DPoP signing algorithms**, rejecting `none` or HMAC for proofs.
2. The verifier verifies the proof signature using the **public key inside the proof** per the DPoP mechanism.
3. Crucially: for a **DPoP-bound access token**, the key in the proof must **match the token's key binding** (normally `cnf.jkt` via JWK thumbprint), and the token must match issuer/audience/scope.
4. Verify `htm`, `htu`, `iat`, `jti`, `ath`, and `nonce` when required, alongside replay caches and clock skew.
5. **A valid DPoP signature under any arbitrary key is insufficient.** Without binding checks, an attacker can craft proofs with their own key for a token bound to a different key.

### DPoP migration

Switching from `ES256` to another DPoP algorithm (where supported by profile and libraries) may require **changing the key pair, JWK thumbprint, and token binding**. Never assume a new DPoP proof using a different key proves possession of an old access token bound to the prior key's `cnf.jkt`. You may need to request fresh access tokens and plan parallel validity for existing bound sessions.

### DPoP does not replace revocation either

If an attacker controls the device/key capable of signing proofs, sender constraints alone cannot prevent misuse. Key storage protection, logout, grant revocation, TTLs, replay caches, and RS authorization remain mandatory.

## 17. TLS/mTLS also need agility, independently of JOSE `alg`

JWKS are fetched over HTTPS and tokens travel over TLS; mTLS can authenticate Clients and bind access tokens to certificates. The algorithms in:

- TLS key exchange / cipher suites.
- Certificate signatures and X.509 chains.
- mTLS client authentication.
- JWT/JWS `alg`.
- JWE `alg`/`enc`.

**are not the same control field.**

### Example

~~~text
AS issues JWT access token:
  JWS alg = PS256

Client connects to RS:
  TLS 1.3 negotiated per policy
  mTLS certificate uses PKI-appropriate key/alg

RS verifies:
  JWT signature PS256, issuer, aud, exp, scope
  certificate thumbprint matches cnf["x5t#S256"] when mTLS-bound
  object/tenant permissions
~~~

JWT signing can migrate from `RS256` to `PS256` **without** changing TLS cipher suites; yet if a certificate-bound access token rolls over to a new Client certificate, token binding and session/cert rollover must be handled separately.

### Non-negotiable invariants

1. Never disable TLS hostname/certificate verification when a new JWKS endpoint fails.
2. Never fall back to plaintext HTTP because a signing/token endpoint algorithm is incompatible.
3. Never treat **mTLS client auth at the AS** as automatically making access tokens **certificate-bound at the RS**; the AS must issue the binding and the RS must enforce it.
4. Never let a reverse proxy/TLS terminator drop or spoof **verified client certificate identity**; trust certificate metadata only from trusted proxies over authenticated internal paths.
5. Manage CA chains, expiration, renewal, trust stores, cipher suites, and protocol versions under a separate TLS policy.
6. Allow only X.509/TLS algorithms approved by libraries/PKI; never turn on all legacy ciphers blindly.

## 18. Crypto inventory: knowing where algorithms are used

Before migrating, inventory more than just the AS:

| Component | What to collect | Example |
|---|---|---|
| **AS/OP token issuer** | JWT types, signing `alg`, `kid`, key sizes, KMS/HSM, TTL, JWKS rotation. | ID token RS256; access token RS256. |
| **OIDC Relying Parties** | Registered clients, libraries, accepted ID token `alg`, cache/JWKS source. | `shop-web` accepts only RS256. |
| **Resource Servers** | JWT/opaque, issuer/audience/type allowlists, signature provider. | Orders RS supports RS256 and PS256 after upgrade. |
| **Service Clients** | `private_key_jwt`/`client_secret_jwt`/mTLS, key registries, rotation. | Billing Worker uses PS256 assertions. |
| **DPoP Clients/RS** | Accepted proof `alg`, key binding, thumbprints, replay caches. | DPoP ES256, `cnf.jkt`. |
| **Encryption recipients** | JWE `alg`/`enc`, private decryption keys, profile interoperability. | RSA-OAEP-256 / A256GCM. |
| **TLS/PKI** | TLS versions, cert algorithms, trust stores, terminators. | mTLS at API gateway. |
| **Build/runtime** | JDK/JCA providers, crypto library versions, FIPS policies, HSM support. | Java 17+ and Nimbus/JOSE. |
| **Key stores** | Owners, usage, creation, activation, expiry, revocation, backups. | signing-key A/B in KMS. |
| **Clients/RS unable to update immediately** | Partners, mobile, IoT, external API consumers. | Legacy mobile app lacks PS256 support. |

### Classify by trust domain

Avoid inventory entries like:

~~~text
all-services: allowedAlgorithms = [HS256, RS256, PS256, ES256, EdDSA]
~~~

Be specific:

~~~yaml
# Illustrative POLICY MODEL, not an active Spring config.
trusted_issuer: https://auth.example.test
token_profiles:
  oidc_id_token_for_shop:
    expected_audience: shop-web
    allowed_signing_algorithms: [PS256]
  oauth_jwt_access_token_for_orders:
    expected_audience: orders-api
    expected_typ: at+jwt
    allowed_signing_algorithms: [PS256]
  oauth_client_assertion_billing:
    registered_client: billing-worker
    allowed_signing_algorithms: [PS256]
  dpop_proof:
    allowed_asymmetric_algorithms: [ES256]
~~~

**Every entry must map to a real enforcement component.** A neat allowlist in documentation is worthless if production code still processes any `alg` read from the token.

## 19. Phased algorithm migration process

Never enable a new algorithm and disable the old one simultaneously across the entire system while live tokens or un-upgraded recipients remain. A controlled roadmap:

### Phase 0 — Define target and rollback path

- Document why the algorithm is changing: security review, compliance, new library/HSM, or interoperability policy.
- Identify **token types**, issuers, RS/RPs, Clients, key IDs, TTLs, and profile specs.
- Define the **target algorithm**, acceptance criteria, risk owner, and legacy sunset deadline.
- Finalize the **rollback plan**: under what conditions you may revert to the old signer; if a key was compromised, **never roll back to the exposed key**.
- Design observability that never leaks tokens or private keys.

### Phase 1 — Prepare verifiers

- Upgrade JOSE/JWT libraries, crypto providers, trust stores, and KMS/HSM compatibility.
- Configure **old + new** allowlists scoped strictly to **specific issuers/profiles** during the transition.
- Enforce signature, key type, `kid`, issuer/audience/`typ`/expiration/scope checks.
- Test malformed, `none`/HS confusion, unknown `kid`, and dependency failures.
- Roll out via canary/rolling deployment with clear monitoring.

### Phase 2 — Prepare the new signing key

- Generate the new key pair inside a protected **KMS/HSM/keystore**.
- Assign a fresh `kid`; never reuse an old `kid` for different key material.
- Publish the **new public key** in the trusted JWKS before the AS begins signing, if possible.
- Allow verifiers time to refresh caches; bound key counts and cache TTLs.
- Never publish private keys, `d`, or symmetric secrets in public JWKS.

### Phase 3 — Begin issuing tokens with the new algorithm

- Route **canary issuers/clients/regions** to receive tokens signed with the target `alg`.
- Observe verification success rates broken down by verified algorithm, `kid`, and RS/RP.
- Gradually ramp traffic; verify mobile/offline Clients and external partners.
- Never use `"if PS256 fails, try HS256/none"` as a fallback.
- Tokens already issued under the old `alg` may still verify within the **defined overlap**, assuming no compromise.

### Phase 4 — Stop old signing, end overlap

- Stop **minting new tokens** with the legacy algorithm/key.
- Wait out full token TTL, clock skew, cache propagation, and consumer lag per profile; account for long-lived tokens.
- Remove the legacy algorithm from **verifier allowlists** once verified no valid tokens remain needing it.
- Remove the old public key from JWKS and destroy/retire the private key per key policy.
- Prevent configs/Clients from re-enabling the old algorithm without change control.

### Phase 5 — Post-migration verification

- Confirm RSs accept only the target algorithm per issuer/token type.
- Confirm zero **legacy issuers, signing keys, test-only bypasses, debug flags**, or staging settings leaking into production.
- Archive rollout evidence, test results, key usage metrics, and policy approvals.
- Schedule ongoing crypto dependency/key lifecycle reviews in future maintenance cycles.

## 20. Migration diagram: never switch the signer before verifiers are ready

~~~mermaid
sequenceDiagram
    participant Ops as Security / Platform
    participant AS as Authorization Server
    participant JWKS as Trusted JWKS endpoint
    participant R1 as Orders Resource Server
    participant RP as Shop OIDC Relying Party
    Ops->>R1: Update allowlist RS256+PS256; keep issuer/aud/type
    Ops->>RP: Update ID-token policy RS256+PS256 if profile needs
    Ops->>AS: Generate signing key B, kid B (PS256)
    AS->>JWKS: Publish public keys A and B
    R1->>JWKS: Bounded key set refresh
    RP->>JWKS: Bounded key set refresh
    Ops->>AS: Start signing PS256 with B for ready profiles
    AS-->>R1: JWT access token PS256, kid B
    R1->>R1: Verify PS256 + iss/aud/typ/scope/tenant
    AS-->>RP: PS256 ID token if Client registration approved
    RP->>RP: Verify PS256 + OIDC claims/nonce/audience
    Ops->>Ops: Measure old tokens, TTL/cache, and consumer compatibility
    Ops->>AS: Stop signing RS256/key A
    Ops->>R1: After deadline: allow PS256 only
    Ops->>RP: After deadline: allow PS256 only
    AS->>JWKS: Remove public key A after valid overlap expires
~~~

**There is no universal "all Clients first" order across all deployments.** If Client registration specifies a single signing `alg`, **coordinate updating registration** before the OP switches token algorithms. With multiple issuers/tenants, migrate only subsets whose verifiers are ready; prevent cross-trust-domain token acceptance.

### Why calculate TTL?

~~~text
T1: AS issues access JWT A with RS256, exp=T1+10m.
T2: AS switches to signing PS256, T2=T1+2m.
T3: RS immediately removes RS256 at T2.

=> JWT A may be prematurely rejected despite being valid under the prior design.

In a planned migration (no compromise):
  Keep RS256 verifier open for a window calculated from
  token TTL + clock skew + propagation/cache lag + safety margin.
~~~

**There is no universal fixed overlap duration for every system.** Refresh tokens can live much longer yet are **not necessarily** signed with the same JWT algorithm; inventory exact profiles and real lifetimes before setting sunset dates.

## 21. Overlap does not mean verifiers may "try every key"

A verifier supporting two algorithms during migration must follow an **explicit two-branch policy**, not search blindly for any path to accept the token.

~~~text
Input JWT (untrusted): protected header alg, kid

Trusted policy for Orders:
  issuer = https://auth.example.test
  type = at+jwt
  algorithms = {RS256 until retirement, PS256}
  key source = trusted AS JWKS
  required aud = orders-api

Selection:
  1. Is header alg in allowlist? No -> reject.
  2. Does kid point to matching key in issuer JWKS? No -> bounded refresh/reject.
  3. Do kty/use/curve/alg match? No -> reject.
  4. Signature verifies? No -> reject.
  5. iss/aud/type/exp/scope/tenant/object valid? No -> reject.
~~~

### "Fallbacks" to reject

| On failure | Dangerous fallback | Replace with |
|---|---|---|
| PS256 signature fails | Try HS256 with RSA public key. | Reject and log safe error code. |
| Unknown `kid` | Fetch arbitrary `jku` from JWT. | Bounded refresh of trusted JWKS, then reject if still unknown. |
| `iss` mismatch | Compare hostname via `startsWith`. | Exact issuer trust check per profile. |
| Unsupported algorithm | Skip signature, decode claims only. | Upgrade library/complete migration or fail closed. |
| JWKS endpoint 503 | Trust cached keys indefinitely. | Use valid cached keys per policy; fail closed without trusted keys. |
| Wrong API audience | Skip audience check for "compatibility." | Issue tokens for the right resource/audience. |
| ID token sent instead of access token | Accept because same key/`alg` used. | Check token purpose, `typ`/claims, and audience. |
| Token lacks scope | Grant default access because signature valid. | Enforce explicit authorization, default deny. |

### Legacy exceptions

If a legacy IoT device cannot upgrade and still needs RS256, **never open RS256 across all issuers/tokens**. Consider isolating the Client/issuer/RS endpoint, narrowing scopes and TTLs, limiting exposure, and assigning an owner and sunset date. If risk is unacceptable, the right answer is **decommissioning support**, not enabling a downgrade.

## 22. Emergency key compromise vs. planned algorithm migration

When a **private signing key is leaked**, an attacker can forge JWTs with that key. You cannot wait out a long overlap window as in a routine algorithm upgrade.

### Response procedure

1. **Stop signing with the compromised key**, revoke usage permissions in KMS/HSM, and preserve evidence.
2. Generate/activate a new key; if the old algorithm was also deemed weak, select a new algorithm **per policy**.
3. Update JWKS/trust policy; **invalidate caches** at RP/RS as quickly as risk demands.
4. Remove/deny the exposed key—never just change `kid` while reusing the old private material.
5. Assess **unexpired JWTs signed by the exposed key**; you may need to reject/reissue per policy even if users face disruption.
6. Audit issuance/audit/RS access logs for forged tokens and unauthorized activity.
7. Address other affected credentials: refresh tokens, Client assertion keys, mTLS keys, DPoP keys per respective owners.
8. Communicate incident status and verify zero verifiers still accept the compromised key.

~~~mermaid
flowchart TD
    A["Suspected private signing key compromise"] --> B["Scope issuer, key ID, token types"]
    B --> C["Stop key usage; generate new secure key"]
    C --> D["Update trusted JWKS/key policy and purge caches"]
    D --> E["Assess revoking/reissuing tokens signed by old key"]
    E --> F["Monitor all RS/RP verifying new key"]
    F --> G["Investigate leak source and audit key access"]
    G --> H["Close incident after testing compromised key rejection"]
~~~

**A JWT signed by a compromised key can carry a mathematically valid signature**, so signature checking alone cannot spot forged tokens here. Update **trust state, key revocation, grant/token policies, and investigate**.

## 23. Multi-issuer, multi-tenant, and cross-algorithm confusion

Multi-tenant platforms may operate multiple ASs/OPs or one OP with multiple issuer paths:

~~~text
Tenant A:
  issuer = https://auth.example.test/tenant-a
  signing algorithm = PS256
  key IDs = a-2026-1, a-2026-2

Tenant B:
  issuer = https://auth.example.test/tenant-b
  signing algorithm = ES256
  key IDs = b-2026-1, b-2026-2
~~~

### Never use an overly broad organization-wide allowlist

~~~yaml
# Anti-pattern: global policy ignoring token/issuer.
all_jwt_accepted_algorithms: [HS256, RS256, PS256, ES256, EdDSA]
accept_key_from_any_jwks: true
~~~

Instead:

1. **Trusted issuer registrations** are governed centrally; never trust issuers dynamically from tokens.
2. Each issuer has its **own** key source/JWKS cache, algorithm allowlist, token profiles, and migration deadlines.
3. Look up `kid` strictly within **that issuer's key set**, never a shared global map keyed by `kid`.
4. A token with `iss=A` and `aud=orders-api-B` is invalid even if signed by a supported algorithm.
5. Never share the same `HS256` secret across tenants/clients unless trust boundaries are explicitly evaluated and approved.
6. Owner/tenant data must be verified by the RS; never trust a caller-supplied `X-Tenant-Id` header.
7. For multi-OP OIDC callbacks, implement issuer/authorization-response binding against AS mix-up.

### A token can be cryptographically valid yet unauthorized

~~~text
JWT:
  iss = tenant-a OP
  alg = PS256 (allowed)
  signature = valid
  aud = orders-api
  scope = orders:read
  sub = user-123

Requested order:
  owner = user-999
  tenant = tenant-b

=> DENY unless explicit cross-tenant/owner override exists.
~~~

**Algorithm agility must never relax business authorization.** Changing signing keys and algorithms only changes how cryptographic verification is performed.

## 24. Spring Security: accepting only registered JWT signing algorithms

Example **Spring Security Resource Server** accepting JWT access tokens for Orders API. During an `RS256` → `PS256` migration window, config permits **strictly those two algorithms** for the **trusted issuer**, never adding `HS256` or `none`.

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
class OrdersAlgorithmMigrationConfig {
    private static final String ISSUER =
            "https://auth.example.test";
    private static final String TRUSTED_JWKS =
            "https://auth.example.test/oauth2/jwks";
    private static final String AUDIENCE = "orders-api";

    @Bean
    JwtDecoder ordersJwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withJwkSetUri(TRUSTED_JWKS)
                .jwsAlgorithm(SignatureAlgorithm.RS256) // Legacy, temporary
                .jwsAlgorithm(SignatureAlgorithm.PS256) // Target
                .build();

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            if (jwt.getAudience().contains(AUDIENCE)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token",
                            "Incorrect access-token audience", null));
        };

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(ISSUER),
                audience));
        return decoder;
    }
}
~~~

### Limitations and conditions of use

- This is a **Spring Security 6-style** example where the corresponding `NimbusJwtDecoder.withJwkSetUri` and `jwsAlgorithm` APIs are supported; match your project's actual version and dependencies.
- **`TRUSTED_JWKS` must never come from a JWT header or user request**; verify it matches the trusted issuer/metadata. This example configures it directly to avoid source confusion.
- Once migration finishes, **delete the line allowing RS256**, redeploy, test, and retire old keys once eligible.
- **Issuer and audience** are checked explicitly. **This example does not yet implement full RFC 9068 `typ=at+jwt` validation, DPoP/mTLS sender proofs, scope, tenant, or object authorization.** Add the corresponding validators and authorization layers.
- If the library handles `typ` differently from your access-token profile by default, configure and test token-type validation per framework version—**never simply disable token-type checking**.
- If tokens are **opaque**, never pass an opaque string into `NimbusJwtDecoder`.
- If the AS begins issuing `ES256` instead of `PS256`, **never casually add ES256 just because signatures fail**. Go through change control: policy, key type, curve, and library support.

### After migration completes

~~~java
NimbusJwtDecoder decoder = NimbusJwtDecoder
        .withJwkSetUri(TRUSTED_JWKS)
        .jwsAlgorithm(SignatureAlgorithm.PS256)
        .build();

// Keep tested issuer, audience, type/profile,
// scope, and authorization policy validators intact.
~~~

**Important:** `jwsAlgorithm` controls what the verifier accepts; it **does not** make the AS sign tokens with PS256. AS signing configuration must be deployed and verified independently.

## 25. Java: algorithm policy must bind to a token profile

When adding application-level checks, express algorithm policy **as strongly typed configuration** rather than assembling strings per request.

~~~java
import java.util.Map;
import java.util.Set;

enum TokenPurpose {
    OIDC_ID_TOKEN,
    OAUTH_ACCESS_TOKEN,
    CLIENT_ASSERTION,
    DPOP_PROOF
}

record TrustedAlgorithmPolicy(
    String issuerOrClientRegistration,
    TokenPurpose purpose,
    Set<String> allowedAlgs
) {
    TrustedAlgorithmPolicy {
        allowedAlgs = Set.copyOf(allowedAlgs);
        if (allowedAlgs.isEmpty()) {
            throw new IllegalArgumentException("No allowed algorithms");
        }
    }

    boolean canAttemptVerification(String untrustedHeaderAlg) {
        // This is ONLY a pre-filter, NOT signature verification.
        return allowedAlgs.contains(untrustedHeaderAlg);
    }
}

final class TokenAlgorithmPolicies {
    static final TrustedAlgorithmPolicy ORDERS_ACCESS =
            new TrustedAlgorithmPolicy(
                "https://auth.example.test",
                TokenPurpose.OAUTH_ACCESS_TOKEN,
                Set.of("PS256")); // POST-migration state.

    static final TrustedAlgorithmPolicy SHOP_ID =
            new TrustedAlgorithmPolicy(
                "https://auth.example.test",
                TokenPurpose.OIDC_ID_TOKEN,
                Set.of("PS256"));
}
~~~

### Proper usage

~~~text
trustedPolicy = resolveTrustedPolicyFromConfiguredEndpointAndTokenPurpose()
untrustedHeader = parseBoundedProtectedHeaderWithoutTrustingClaims()

if not trustedPolicy.canAttemptVerification(untrustedHeader.alg):
    reject

trustedKeys = resolveTrustedKeysForPolicy(trustedPolicy)
verifySignatureWithAllowedAlgorithmAndMatchingKey(trustedKeys, jwt)
validateClaimsAfterSignature(iss, aud, typ, exp, nonce, ...)
authorizeActionOnObjectAndTenant()
~~~

**The block above is pseudocode following the Java policy class**, not runnable JOSE library code. Never take `TokenPurpose` from an unverified `purpose` claim as a trust policy; the resource endpoint and OIDC transaction determine token purpose upfront. Headers can be parsed for initial routing yet **grant zero authority** until signature and claims are validated.

### Separate signing policy and verification policy

~~~yaml
# Model policy, not a built-in framework schema.
issuer:
  name: https://auth.example.test
  signing:
    active_algorithm: PS256
    active_kid: signing-b
  verification:
    allowed_algorithms: [PS256]
  migration:
    legacy_algorithm: RS256
    legacy_acceptance_deadline: disabled
~~~

A **signer** should have **one exact active algorithm per token profile**, whereas a **verifier** may temporarily accept multiple algorithms during a migration window. Never let a signer switch between old and new algorithms based on a Client-supplied header unless a profile registration/migration policy explicitly designs and tests it.

## 26. Lifecycle management of keys, secrets, and libraries

**Algorithm agility cannot be separated from key management.** You can pick a great algorithm and still fail if private signing keys get committed to Git, shared across every service, or baked into container registries.

### Key lifecycle

~~~mermaid
flowchart TD
    A["Select algorithm/profile + security level"] --> B["Generate key in KMS/HSM/keystore"]
    B --> C["Register key ID, usage, owner, activation time"]
    C --> D["Publish matching public material/trust metadata"]
    D --> E["Activate signer / verifier policy"]
    E --> F["Audit usage, expiration, and dependencies"]
    F --> G["Rotate / migrate with bounded overlap"]
    G --> H["Revoke, retire, destroy private material per policy"]
~~~

### Management rules

| Key/secret type | Who holds sensitive material? | What to avoid |
|---|---|---|
| **AS JWT signing private key** | KMS/HSM/trusted signing service. | Putting `d`/private key in public JWKS; giving private signing keys to RSs. |
| **AS JWT public key** | May be published in trusted JWKS. | Treating public keys as HMAC secrets or fetching from arbitrary `jku` headers. |
| **Client `private_key_jwt` key** | Confidential Client and its keystore. | AS verifying with OP JWKS instead of Client registration. |
| **Client `client_secret_jwt` HMAC secret** | Client/AS per shared-secret model. | Distributing to public SPAs, logging, sharing one secret across all Clients. |
| **JWE recipient private key** | Held by recipient to decrypt. | Publishing in public JWK Set; reusing as a signing key contrary to policy. |
| **DPoP private key** | Held by Client; AS/RS verify proof/binding. | Swapping keys without rebinding tokens; logging/exporting private material. |
| **TLS/mTLS private key** | Trusted endpoint/load balancer/workload. | Letting every container share one uncontrolled key; skipping hostname validation. |

### Why `kid` and algorithms cannot replace secret management

`kid` is an **issuer-assigned identifier for a key**, carrying no standalone security guarantee. Renaming `kid=A` to `kid=B` while **keeping the same private key** does nothing to eliminate exposure if that key leaked. Likewise, editing `alg` on paper without verifying the HSM signs under the new algorithm and verifiers enforce it is not a real migration.

### Security assurance and crypto providers

When selecting a new option, evaluate:

- **Key generation:** CSPRNG/hardware generation, key-size policies, approved formats/curves.
- **Key protection:** signing permissions, rate limits, auditing, dual control, non-exportable keys where feasible.
- **Algorithm parameterization:** never inject custom salts/IVs/nonces into JWS; let a vetted JOSE library handle formats and parameters.
- **JCA/JCE provider:** verify the algorithm actually runs on the deployed JDK/HSM, not just compiles in the IDE.
- **FIPS/compliance requirements:** use only policy-approved algorithms/providers; **never label an entire system FIPS-compliant merely because an `alg` includes AES or RSA**.
- **Crypto library maintenance:** patched versions, test vectors, proper `crit` and algorithm/key constraint handling, SBOM/vulnerability response.
- **Backup/restore:** recovery keys need dedicated permissions/retention; restores must never inadvertently re-enable revoked keys.

### Readiness for longer-term shifts

Cryptographic agility also helps when replacing primitives due to cryptographic advances, including future **post-quantum cryptography** roadmaps. Never insert unstandardized post-quantum algorithm names lacking JOSE/OIDC profile and ecosystem support into production allowlists. Start with inventory, threat model, approved profiles, interoperability, and a test plan like any migration.

## 27. Operational observability and algorithm rollout failures

A migration is complete only when you can prove **new tokens are issued properly, recipients verify them properly, and the old algorithm is dead**.

### Metrics to track

| Metric/observation | Question to answer |
|---|---|
| **Signing operations by issuer/profile/algorithm/key version** | Which algorithm is the AS signing with, and are legacy signatures still emitted? |
| **Verified JWTs by issuer/profile/`alg`/`kid`** | How broadly are RSs/RPs actually accepting the new `alg`? |
| **Rejected JWTs: `unsupported_algorithm`** | Which partners still send old algorithms, or is an attacker probing downgrades? |
| **Rejected JWTs: `signature_invalid`** | Are there key mismatches, signing bugs, or tampered tokens? |
| **Rejected JWTs: `unknown_kid`** | Are JWKS caches, key rollover, or DoS causing issues? |
| **Rejected JWTs: `issuer`/`audience`/`type_invalid`** | Did the migration accidentally break authn/authz policies? |
| **JWKS fetch/cache age/errors** | Do verifiers hold fresh keys and stable trusted sources? |
| **Token age/time-to-expiry per legacy algorithm** | How many valid legacy tokens remain in the overlap window? |
| **KMS/HSM signing failures/latency** | Does the new algorithm introduce operational failures or load spikes? |
| **Legacy algorithm accepted past deadline** | Did a node or tenant miss removing the old allowlist? |

### Logging properly

~~~json
{
  "event": "jwt.verification",
  "trusted_issuer": "https://auth.example.test",
  "token_profile": "orders-access-token",
  "claimed_alg": "PS256",
  "matched_key_version": "signing-b",
  "verification_result": "rejected",
  "reason": "invalid_audience",
  "deployment": "orders-rs-v42",
  "correlation_id": "verify-event-314"
}
~~~

**`claimed_alg` comes from an untrusted header** whenever verification fails. When aggregating it in metrics, **bound string length/cardinality** so attackers cannot blow up Prometheus with millions of arbitrary `kid`/`alg` labels. Avoid logging raw JWTs, ID/access/refresh tokens, Client secrets, DPoP private keys, authorization codes, or session cookies.

### What telemetry alone does not prove

- **`JWKS fetch 200`** does not prove the JWKS belongs to the trusted issuer or matches the active private signing key.
- **`signature_success`** does not prove audience, token type, scope, or owner/tenant are valid.
- **`0 RS256 tokens today`** does not prove no old tokens remain on offline devices if TTLs are long or logs miss regions.
- **`AS already signs PS256`** does not prove all RPs/RSs already support the new algorithm.
- **`key removed from JWKS`** does not prove every verifier purged caches or stopped pinning the old key.

### When JWKS is unreachable

Verifiers may use **policy-valid cached public keys**, yet must never:

~~~text
JWKS timeout -> skip signature check
unknown kid -> accept payload if exp looks fresh
invalid signature -> retry against unrelated key URLs
~~~

When safe verification is impossible, **fail closed** with an appropriate error and maintain clear availability/recovery procedures. Never retain revoked cached keys indefinitely.

## 28. Algorithm agility test matrix

Assume AS `https://auth.example.test` migrates JWT access tokens for `orders-api` from `RS256/key-A` to `PS256/key-B`, ending overlap at T4. OIDC Client `shop-web` updates its signing-`alg` policy accordingly. Every test below should use **genuinely signed or intentionally modified JWT test data**, never merely decoding payloads.

| # | Scenario | Expected outcome | Goal |
|---|---|---|---|
| 1 | `RS256` JWT, valid A, pre-migration | Verifies if issuer/`aud`/type/claims valid. | Baseline. |
| 2 | `PS256` JWT, valid B, before verifier ready | Rejected; never skip verify. | Migration ordering. |
| 3 | Public key B published before AS signs | Verifier preloads/caches B. | JWKS staging. |
| 4 | During overlap, valid RS256/A JWT | Accepted only within policy scope/deadline. | Controlled compatibility. |
| 5 | During overlap, valid PS256/B JWT | Accepted if claims and profile valid. | New algorithm. |
| 6 | After T4, unexpired RS256/A JWT with policy off | Rejected under new policy; verify TTL plan. | Retirement enforcement. |
| 7 | After T4, valid PS256/B JWT | Accepted per policy. | Post-migration baseline. |
| 8 | JWT header `alg=none` | Rejected in signed-token profile. | Unsigned JWT attack. |
| 9 | JWT header `alg=HS256` with RSA public key as HMAC secret | Rejected. | RSA/HMAC confusion. |
| 10 | JWT header `alg=rs256` wrong case | Rejected if outside exact registry/allowlist. | Strict `alg` matching. |
| 11 | JWT `alg` outside allowlist even with valid signature for that `alg` | Rejected. | Policy precedence. |
| 12 | JWT header altered to `alg=PS256` while signed RS256 | Rejected. | Header tamper / mismatched signature. |
| 13 | Non-existent `kid` | Bounded trusted JWKS refresh/reject, never fail-open. | Unknown key handling. |
| 14 | Thousands of random `kid`s | Rate-limit/coalesce refreshes, no DoS. | Unknown-`kid` flood. |
| 15 | JWT `jku` points to attacker host | Neither trusted nor fetched outside policy; forged token rejected. | Key substitution. |
| 16 | JWT `x5u` points to internal metadata IP | No SSRF / auto-fetch. | Network trust boundary. |
| 17 | JWKS holds JWK `use=enc` while JWT signed `PS256` | Reject wrong key usage. | Key usage separation. |
| 18 | JWK `kty=EC` while JWT `alg=PS256` | Rejected. | Key type/algorithm binding. |
| 19 | JWK `crv=P-384` while JWT `alg=ES256` | Rejected per profile mapping. | Curve constraint. |
| 20 | JWKS has two signing keys with duplicate `kid` | Never pick arbitrarily. | Deterministic selection. |
| 21 | Issuers A and B share same `kid` | Verify only with each token's own issuer keys. | Multi-issuer isolation. |
| 22 | JWT `iss` differs from exact trusted issuer | Rejected. | Issuer validation. |
| 23 | JWT access token `aud=billing-api` sent to Orders | Rejected. | Audience check. |
| 24 | OIDC ID token `aud=shop-web` sent to Orders | Rejected despite valid signature. | Cross-JWT confusion. |
| 25 | JWT access token with wrong `typ` for RFC 9068 profile | Rejected per RS profile. | Token type enforcement. |
| 26 | Valid issuer/`aud`/`alg`, expired `exp` | Rejected. | Expiration validation. |
| 27 | Valid issuer/`aud`/`alg`, missing `orders:read` | Deny read operation. | Scope policy. |
| 28 | Valid scope, order belongs to another tenant | Rejected. | Object/tenant authorization. |
| 29 | JWT has `crit` extension library ignores/misunderstands | Rejected. | JOSE critical headers. |
| 30 | JWS `b64=false` unsupported by profile | Rejected rather than ambiguous parse. | Unencoded payload profile. |
| 31 | JWKS endpoint returns malformed or huge JSON | Bounded parse/reject, no crash/DoS. | Robustness. |
| 32 | JWKS endpoint invalid TLS certificate | Never disable certificate validation. | Transport trust. |
| 33 | JWKS 503 with valid cached key | Use cache per policy only; trust no new keys. | Resilience. |
| 34 | JWKS 503 with unknown key | Reject token. | Fail closed. |
| 35 | AS issues PS256 while one RS knows only RS256 | RS rejects; caught in canary before broad rollout. | Compatibility. |
| 36 | AS stopped signing RS256 yet RP still permits it forever | Policy deadline violation alert; fix policy. | Eliminate legacy acceptance. |
| 37 | Private signing key A leaked during overlap | Emergency revoke/purge caches; do not keep A for planned TTL. | Compromise response. |
| 38 | KMS PS256 signing error triggers auto-switch to `alg=none` | Forbidden; fail closed/safe failover. | Unsafe fallback. |
| 39 | `private_key_jwt` Client A valid key, wrong assertion `aud` | AS rejects. | Client authentication policy. |
| 40 | Client A assertion verified with Client B's key | AS rejects. | Client key isolation. |
| 41 | DPoP proof uses `HS256` | Rejected per proof profile. | Asymmetric `alg` requirement. |
| 42 | Valid DPoP proof, JWK mismatches `cnf.jkt` | Rejected. | Token-key binding. |
| 43 | Valid DPoP proof, wrong `htu`/`htm`/`ath` | Rejected. | Request binding. |
| 44 | JWE `alg`/`enc` outside allowlist | Refuse decryption per profile. | Encryption agility. |
| 45 | JWE invalid tag or violated nonce policy | Reject/flag error; emit no plaintext. | Authenticated encryption. |
| 46 | JWE recipient decryption key published publicly | Incident + key revocation/rotation. | Private key secrecy. |
| 47 | mTLS-bound access token with mismatched cert thumbprint | RS rejects despite valid JWT signature. | Sender binding. |
| 48 | Validly signed Client Credentials token, Client disabled | Enforce policy/status; never blindly reissue grant. | Token lifecycle. |
| 49 | Opaque access token sent to JWS decoder | Never fake-decode; use introspection if profile permits. | Token format distinction. |
| 50 | Two deployed versions hold mismatched `alg` policies post-migration | Test detects and reconciles inconsistent configs. | Rollout consistency. |

### How to build high-quality tests

1. **Separate positive/negative test fixtures** by issuer, profile, `alg`, key ID, and expiration.
2. Build JWT test tokens using a trusted JOSE library; when testing invalid signatures/`alg` tampering, **run strictly in isolated test environments**.
3. Exercise the **AS signing pipeline, RP/RS verifiers, JWKS caches, and KMS/HSM integration**—not just a single Java method unit test.
4. Measure **signing/verification successes, rejection reasons, latency, cache refreshes, and TTLs** before, during, and after migration.
5. Verify policy across **every region/tenant/deployment**, including mobile/offline/partner Clients.
6. Test rollbacks **strictly** with keys/algorithms still deemed secure; never design a rollback restoring compromised keys.
7. Record test results **without saving raw tokens, secrets, private keys, or Authorization headers** in CI/artifacts.

## 29. Self-practice scenarios

**Scenario A — "Read `alg` and verify accordingly."** An API receives a JWT with `alg=HS256`, while the AS is registered to sign `RS256`. A developer wants the verifier to adapt dynamically to the header for flexibility. What is wrong?

**Explanation:** Token headers are untrusted input. Verifiers must enforce allowlists and matching key types per trusted issuer/profile. Accepting HS256 dynamically from the header invites RSA/HMAC confusion.

**Scenario B — `alg=none`.** An unsigned JWT claims `sub=admin` and `scope=orders:write`. The parser decodes it cleanly. Should it be trusted?

**Explanation:** No. When the profile requires a signature, unsigned tokens must be rejected; decoding the payload proves neither issuer provenance nor authorization.

**Scenario C — RS256 → PS256 migration.** The OP begins signing PS256, yet an un-upgraded Resource Server returns 401. Should signature checks be disabled for a few days?

**Explanation:** No. Coordinate verifier readiness before signer cutover, or roll back safely to a known-secure signing scheme when keys are uncompromised. Never admit unverified tokens.

**Scenario D — Public JWKS already contains the new key.** A token carries `kid=B`, yet was signed with private key A. Since JWK B is in the JSON, should it be accepted?

**Explanation:** No. `kid` only selects a key; the signature must actually verify against the corresponding key. Key metadata never replaces signature validation.

**Scenario E — Two issuers share `kid`.** Tenants A and B both use `kid=key1` with different keys. The API caches keys globally by `kid`. What is the risk?

**Explanation:** Cross-issuer key confusion, accepting wrong tokens or causing flaky rejections. Caches/key selection must be isolated per trusted issuer/trust domain.

**Scenario F — Legacy `alg` retained forever.** Six months later, all new tokens use PS256, yet verifiers still accept RS256 system-wide. Is agility complete?

**Explanation:** No. Migrations require a deadline, proof that old tokens expired, and removing the old algorithm/key from allowlists. Keeping old algorithms indefinitely enlarges the attack surface.

**Scenario G — Key compromised.** RS256 private key A is stolen, yet the team wants to leave public key A in JWKS until old JWTs expire. Is that appropriate?

**Explanation:** Do not follow normal planned overlap. Trigger incident response, revoke key/trust, purge caches, evaluate revoking/reissuing JWTs, and investigate.

**Scenario H — ID token calling an API.** A token has a valid PS256 issuer/signature with `aud=shop-web`, and the Client calls Orders API (`aud=orders-api`). What happens?

**Explanation:** Orders must reject it. Sharing an issuer/JWKS/`alg` does not turn an ID token into an access token.

**Scenario I — DPoP proof with its own key.** An attacker generates a DPoP key, signs a perfect proof, and attaches someone else's DPoP-bound access token. Is it valid?

**Explanation:** No—the proof's public key/thumbprint must match the access token's `cnf.jkt` binding, and request/nonce/replay checks must pass.

**Scenario J — Client assertion using wrong key source.** The AS verifies `private_key_jwt` with the OP JWKS instead of the Client's registered public key. Is this right?

**Explanation:** No. JWT client assertions are signed by the Client; the AS must verify with the Client's registered keys alongside proper audience/issuer/subject claims.

**Scenario K — Switching JWE `enc`.** A team upgrades content encryption to `A256GCM`, yet edits only the `enc` header string while keeping the old ciphertext/tag. Is this right?

**Explanation:** No. The JWE encryption algorithm must actually be **executed** with matching key/nonce/tag formats; altering a header does not transform ciphertext into another algorithm.

**Scenario L — Valid JWT signature, wrong tenant.** A valid `PS256` JWT has `scope=orders:read`, yet the user requests an order belonging to a different tenant. Should data be returned?

**Explanation:** Not without explicit cross-tenant authorization. Algorithm agility does not waive owner/tenant/object checks.

**Scenario M — JWKS 503.** A token has an unknown `kid`, and the AS JWKS endpoint is unreachable. An engineer suggests accepting the token and verifying later. Should you?

**Explanation:** No. Without a trusted key to verify, reject the token or handle availability per policy; never pass unverified claims through.

**Scenario N — FIPS.** An organization turns on `EdDSA` for performance, yet HSM/JCA/compliance environments lack an approved profile. Should it go straight to production?

**Explanation:** No. Confirm requirements, provider support, interoperability, test vectors, auditing, and sign-off before migration.

**Scenario O — Rollback hits compromised key.** A new algorithm causes a spike in 401s. Last week's old key leaked in an incident. Can you roll back to the old key?

**Explanation:** No. Rollbacks may only return to **keys/algorithms still deemed safe**. Without a safe fallback, fail closed or recover with a different new key while handling availability.

**Scenario P — Public RSA key used as HMAC secret.** A developer says "public keys are public anyway, so they can be used as HMAC secrets." What is wrong?

**Explanation:** HMAC requires a **secret known only to authorized parties**; an RSA public key is public, so if a verifier uses it as an HMAC key, an attacker can compute matching MACs. Bind `HS*` to strong secrets and `RS*/PS*` to proper RSA keys.

## Algorithm agility implementation checklist

1. **Complete inventory:** AS/OP, RPs, RSs, Client assertions, DPoP, JWE, TLS/mTLS, HSM/KMS, key sizes, libraries, and partners.
2. **Define token profiles:** ID tokens, JWT access tokens, opaque access tokens, Client assertions, DPoP proofs, and logout tokens; never share one verifier across all JWTs.
3. **Lock trust anchors:** trusted issuers, Client registrations, and trusted key sources with exact issuer matching.
4. **Pin allowlists per issuer/profile:** JWT `alg` must come from allowlists, never enabled by unverified headers.
5. **Block `alg=none`/RS↔HS confusion:** mandatory signatures, key-type/algorithm checks, never treat public keys as symmetric secrets.
6. **Prevent key injection:** `kid` looks up only within the right key set; ignore arbitrary `jku`/`x5u`; bound JWKS refreshes and prevent SSRF.
7. **Validate JWK constraints:** `kty`, `use`, `key_ops`, `alg`, curve, key size, `kid` uniqueness, and private-material protection.
8. **Separate signing, encryption, and transport:** JWS `alg` differs from JWE `alg`/`enc` and TLS algorithms; test each layer.
9. **Separate keys by role:** AS signing keys, Client assertion keys, JWE decryption keys, DPoP keys, and mTLS private keys.
10. **Preserve full validation:** verify signature, issuer, audience, token type, timestamps, profile `nonce`/claims, scope, and object/tenant authorization.
11. **Time-bound migration plans:** verifier readiness before signer cutover, canary, publish-new-key-before-sign, finite planned overlap.
12. **Never downgrade during incidents:** tokens failing `alg`/`kid`/signature/JWKS checks reject per policy; no unsigned/HS/public-key-confusion fallbacks.
13. **Manage key lifecycles:** CSPRNG/KMS/HSM, non-exportability where applicable, activation, key IDs, auditing, rotation, revocation, and destruction.
14. **Govern cached JWKS:** TTL/ETag, unknown-`kid` refresh rate limits, fail closed without trusted keys, emergency purges on compromise.
15. **Monitor per consumer:** verified `alg`/`kid` by issuer/token type/region, legacy usage, cache failures, and authorization regressions.
16. **Never leave legacy `alg` on indefinitely:** turn off old signer, wait out valid token TTL/clock skew, drop from allowlist, remove old public keys.
17. **Distinguish incidents from planned migrations:** leaked private keys need immediate revocation/cache purge/trust updates rather than waiting out planned overlap.
18. **Isolate multi-tenant boundaries:** key caches and policies scoped by trusted issuer, grant/client/tenant; never use `kid` or `alg` as global identifiers.
19. **Verify Client/RS compatibility:** libraries/JDK/HSM, mobile/IoT, external consumers, compliance, TLS, and encrypted-token recipients.
20. **Test negative paths:** `none`/HS confusion, bad `iss`/`aud`/`typ`, duplicate `kid`, `jku` SSRF, invalid signatures, JWE tags, DPoP binding, key compromise.
21. **Operate without credential leaks:** log bounded metadata; never write raw JWTs, refresh tokens, Client secrets, or private keys to tracing/CI.
22. **Declare complete only after verification:** all RS/RPs enforce policy, legacy `alg`s are neither signed nor accepted outside controlled exceptions, and business permissions remain intact.

## Key takeaways

**Algorithm agility is the ability to transition cryptographic algorithms in a controlled manner—not accepting whatever `alg` value a JWT declares.** For OAuth 2.0/OIDC, policies must bind to **trusted issuer, token purpose, Client/Resource Server, algorithm, and key type**, before using `kid`/JWK/JWKS to verify signatures. Block **`alg=none` outside special profiles, RS256↔HS256 confusion, `jku`/`x5u` key substitution, SSRF, cross-issuer/cross-JWT confusion, and indefinite downgrades**. Key rotation, algorithm migration, JWE encryption agility, DPoP Client proofs, and mTLS each have **distinct lifecycles**. A solid transition has an **inventory, allowlist, verifiers deployed before signers, pre-published public keys, finite overlap, telemetry, negative tests, a sunset deadline for legacy algorithms, and a compromised-key playbook**. Ultimately, **a valid signature/algorithm still does not prove the token has the right audience, scope, lifetime, or user permissions on the target object/tenant**.

### References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7638 — JSON Web Key Thumbprint](https://www.rfc-editor.org/rfc/rfc7638)
- [RFC 7797 — JWS Unencoded Payload Option](https://www.rfc-editor.org/rfc/rfc7797)
- [RFC 8037 — CFRG Elliptic Curve Algorithms for JOSE](https://www.rfc-editor.org/rfc/rfc8037)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [OpenID Connect Core 1.0 — ID Token, client auth, and algorithms](https://openid.net/specs/openid-connect-core-1_0.html)
- [OpenID Connect Discovery 1.0 — Provider metadata and JWKS URI](https://openid.net/specs/openid-connect-discovery-1_0.html)
- [OWASP — JSON Web Token for Java Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html)
- [OWASP — OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
- [Spring Security Reference — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
