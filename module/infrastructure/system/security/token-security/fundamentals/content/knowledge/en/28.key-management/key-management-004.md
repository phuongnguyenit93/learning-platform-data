# Key identifier

## Learning Objectives

In the **Key management** chapter of the **Token Security Fundamentals** module, a **key identifier** is an identifier helping issuers and verifiers locate the right cryptographic key across multiple versions, usages, and trust domains. In JSON Object Signing and Encryption (JOSE), the most common field is **`kid` — Key ID**. It can appear in the **JWS/JWE header** and inside each **JSON Web Key (JWK)** of a **JSON Web Key Set (JWKS)**.

Key point: **`kid` is only a hint for selecting a key — not a signature, password, proof of key validity, or resource access permission**. A token bearing `kid=production-signing-key` does not become trusted merely because of that name. The recipient must still select the key from a **trusted source**, verify the right algorithm and key type, verify the cryptographic signature/authentication, and then validate the token's claims and policies.

This lesson connects directly to **JWT, opaque tokens, access tokens, refresh tokens, OAuth 2.0/OIDC**, issuance workflows, issuer/audience/scope verification, key lifecycle, storage, revocation, and preventing token theft/replay. The focus is on managing **key identifiers** safely rather than describing every encryption algorithm in general.

After this lesson, you will be able to:

1. Read `kid` in JWS/JWE protected headers and JWKs; describe how a verifier looks up keys from a **trusted JWKS**.
2. Distinguish `kid` from **`jti`, `sub`, `client_id`, `iss`, `aud`, JWK thumbprint (RFC 7638), `x5t#S256`**, and KMS/HSM key versions.
3. Design identifier uniqueness scoped by **issuer, key set, tenant, key purpose, and policy**, avoiding treating `kid` as a global ID.
4. Select the right key when `kid` is missing, duplicated, or not found, or when the issuer is rotating signing keys.
5. Prevent **key confusion, algorithm confusion, `kid` injection, `jku`/`x5u` SSRF, and unknown-`kid` cache-refresh DoS**.
6. Distinguish key IDs serving **JWS signatures**, **JWE encryption**, **client authentication**, and **DPoP/mTLS sender binding**.
7. Design **issuance, public JWKS, caching, overlap, key compromise, auditing, and disaster recovery**.
8. Apply Java/Spring Security and implement a test matrix covering negative cases.

## 1. Why does a key need an identifier?

An Authorization Server (AS) may sign tokens with multiple keys:

~~~text
Issuer: https://auth.example.test

Key A:
  kid = orders-signing-2026-09
  algorithm = RS256
  status = verify-only (stopped signing new tokens)

Key B:
  kid = orders-signing-2026-11
  algorithm = PS256
  status = active-signing

Client/Resource Server:
  receives JWT header kid=orders-signing-2026-11
  selects public key B from JWKS belonging to trusted issuer
  verifies signature and claims
~~~

Without a key identifier, the verifier has to identify the key by other means within a set of keys. When the key set is large or rotating, this adds complexity and risks choosing the wrong key. **`kid`** helps **narrow down candidates**, reduces trial-and-error, and aids key-lifecycle observability.

However, two concepts must be distinguished:

- **Key identification:** the answer to “which key are we referring to?”.
- **Key trust:** the answer to “does that key belong to a trusted issuer/Client and is it permitted for this operation?”.

You must never infer the second answer from the first.

### In JOSE, is `kid` mandatory?

Per JOSE, `kid` is an **optional** parameter. A deployment may have only one valid key and thus omit `kid`; conversely, a profile or organizational convention may **require** `kid` to support multiple keys and rotation. Therefore:

- Do not claim every valid JWT **must** carry `kid`.
- Do not infer that omitting `kid` allows automatically picking **any** key.
- Align key selection rules across **issuer/client registration and verifier policy**.

## 2. Where does `kid` appear?

### JWS — signed JWT

A JWS Compact Serialization has three parts:

~~~text
BASE64URL(protected_header)
.
BASE64URL(payload)
.
BASE64URL(signature)
~~~

The decoded protected header might look like:

~~~json
{
  "typ": "at+jwt",
  "alg": "PS256",
  "kid": "orders-signing-2026-11"
}
~~~

This is an example header of a **JWT access token** under a profile requiring token-type identification. `alg` describes the signing algorithm, `kid` hints the key, `typ` distinguishes the JWT type per contract; **all three are untrusted before verification**.

### JWK — an individual key published in a JWKS

~~~json
{
  "kty": "RSA",
  "kid": "orders-signing-2026-11",
  "use": "sig",
  "alg": "PS256",
  "n": "<BASE64URL_RSA_PUBLIC_MODULUS>",
  "e": "AQAB"
}
~~~

The `n` string above is a **placeholder**, not a valid modulus for real systems. A public JWK only needs **public key** parameters for verification; never publish RSA private `d`/`p`/`q`/`dp`/`dq`/`qi` or other secrets.

### JWKS — key set of a trusted source

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "orders-signing-2026-09",
      "use": "sig",
      "alg": "RS256",
      "n": "<OLD_PUBLIC_MODULUS>",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "kid": "orders-signing-2026-11",
      "use": "sig",
      "alg": "PS256",
      "n": "<NEW_PUBLIC_MODULUS>",
      "e": "AQAB"
    }
  ]
}
~~~

The `keys` property holds multiple JWKs. The two `kid`s illustrate two **different key versions**; there is no requirement that `kid` contain dates or service names. Private key data does not belong in a public JWKS.

### JWE — encrypted token

`kid` can also help select the **encryption/decryption** key in JWE:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "shop-recipient-enc-2026-11",
  "cty": "JWT"
}
~~~

In this JWE example, `alg` is the key management/wrapping algorithm and `enc` is the content encryption algorithm. **`kid` may refer to the recipient's key**, not the AS signing key. Never mix `use=enc` keys with `use=sig` unless profile/policy permits.

## 3. `kid` does not prove signature or identity

Suppose an attacker crafts a JWT header:

~~~json
{
  "alg": "PS256",
  "kid": "orders-signing-2026-11"
}
~~~

and payload:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "admin",
  "aud": "orders-api",
  "scope": "orders:delete",
  "exp": 1893456600
}
~~~

If the attacker **does not hold the issuer's private signing key**, guessing `kid` and crafting plausible claims still **cannot produce a valid signature**. Public JWKS and `kid` names can be downloaded publicly; security relies on the **private key** and verification rules, not keeping `kid` secret.

~~~text
Wrong:
  if header.kid == "orders-signing-2026-11":
      trust(header.payload)

Right (conceptual):
  select expected issuer and token profile from trusted context
  check header alg against configured allowlist
  locate matching key within trusted issuer key set
  verify cryptographic signature
  validate claims, revocation state if required, authorization
~~~

**`kid` is token-supplied data** when sitting in a request's JWS/JWE header. Although the protected header will be covered by the signature/MAC upon successful verification, the verifier must **read it before verification completes**; at that moment all header values are untrusted input.

### Risks of treating `kid` as a secret

- Hiding `kid` names does not stop attackers from forging JWTs if the verifier skips signature checks.
- Changing `kid` while **keeping the same compromised private key** does not remediate key exposure.
- Relying on `kid` instead of `iss`, `aud`, or `sub` breaks trust boundaries.
- Logging unverified `kid` values into unbounded metrics can cause **high-cardinality DoS**.

## 4. Distinguishing `kid` from other identifiers

| Field/Concept | What does it identify? | Who sets/checks it? | Does it replace `kid`? |
|---|---|---|---|
| **`kid`** | A **cryptographic key**, usually within a specific key set. | Issuer/Key manager sets, verifier uses as a hint. | This is the field under study. |
| **`jti`** | **A specific JWT** (JWT ID). | Issuer sets if profile uses; RS/AS may use for replay/denylist. | **No.** One key can sign millions of JWTs with distinct `jti`s. |
| **`iss`** | **Issuer** that minted the token. | AS/OP supplies; RP/RS matches against exact trusted issuer. | No. `kid` can collide across two issuers. |
| **`sub`** | Subject/principal of the token within issuer context. | AS/OP supplies, verifier checks per profile. | No. A user can rotate tokens/keys while keeping the same `sub`. |
| **`aud`** | Audience/intended recipient of the JWT. | AS/OP grants, verifier checks token is meant for it. | No. One key can sign tokens for multiple audiences. |
| **`client_id`** | Registered OAuth Client. | AS issues/registers; checked per OAuth flow. | No. One Client can rotate multiple keys of its own. |
| **`scope`** | Scope of granted permissions. | AS grants per Client/user/resource policy; RS enforces. | No. `kid` is not a permission. |
| **`nonce`** | OIDC transaction link or proof per profile. | Client/AS/RS use per transaction. | No. It does not identify the signing key. |
| **`cnf.jkt`** | Thumbprint of the public JWK bound to a DPoP token. | AS issues binding, RS verifies proof and token. | No. RFC 7638 key fingerprint, not a `kid` label. |
| **`x5t#S256`** | SHA-256 thumbprint of an X.509 certificate. | Used in JWK/JWS/mTLS profiles per context. | No. Certificate hash differs from `kid`. |
| **KMS key version ID** | Version of a key object inside KMS/HSM infrastructure. | Key management service. | Not by default; can be mapped to `kid`. |
| **JWK thumbprint** | Fingerprint computed from canonicalized required public JWK members. | JOSE library or key manager computes per RFC 7638. | May be chosen as `kid` by design, though not mandatory. |

### Distinguishing example

~~~text
One user (sub=user-123)
  logs in via Client (client_id=shop-web)
  receives 2 access tokens (jti=token-A, jti=token-B)
  both having audience orders-api
  both signed by AS using private key K
  => headers of both tokens can share kid=signing-v4
~~~

In **logout/revocation**, `jti` or grant/token-family state can identify tokens to block. **`kid` is unsuitable for “logging out user-123”**: removing the signing key impacts all JWTs relying on it, not just this user.

## 5. Trust chain: issuer → metadata → JWKS → `kid` → key

For OpenID Connect, the RP typically knows the **trusted issuer** and can retrieve Provider Configuration from the appropriate OIDC Discovery endpoint. Metadata advertises the OP's `jwks_uri`:

~~~http
GET /.well-known/openid-configuration HTTP/1.1
Host: auth.example.test
Accept: application/json
~~~

~~~json
{
  "issuer": "https://auth.example.test",
  "jwks_uri": "https://auth.example.test/oauth2/jwks",
  "authorization_endpoint": "https://auth.example.test/oauth2/authorize",
  "token_endpoint": "https://auth.example.test/oauth2/token",
  "id_token_signing_alg_values_supported": ["RS256", "PS256"]
}
~~~

**The metadata above is an example**, not a real server. Per OIDC Discovery, the RP checks that `issuer` in metadata **matches the expected issuer**. For OAuth JWT access tokens, RSs can use metadata/`jwks_uri` per the AS/RS contract; do not assume advertised ID token algorithms are the policy for every API.

~~~mermaid
flowchart TD
    A["Configured trusted issuer"] --> B["Fetch/check AS/OP metadata over HTTPS"]
    B --> C{"metadata.issuer matches expected issuer?"}
    C -- No --> X["Reject provider/token"]
    C -- Yes --> D["Select trusted jwks_uri"]
    D --> E["Fetch/cache JWK Set for that issuer"]
    E --> F["Read JWT alg/kid as untrusted input"]
    F --> G{"Alg in allowlist; key matches kid/kty/use?"}
    G -- No --> X
    G -- Yes --> H["Verify signature with trusted public key"]
    H --> I{"Signature valid?"}
    I -- No --> X
    I -- Yes --> J["Check iss, aud, typ, exp, scope, nonce as applicable"]
    J --> K{"Policy allows?"}
    K -- No --> X
    K -- Yes --> L["Accept token for specific purpose"]
~~~

### Critical boundaries

**Do NOT** do:

~~~text
unverified JWT -> read iss -> trust that issuer automatically
unverified JWT -> read jku -> fetch JWKS from that URL
unverified JWT -> read kid -> search the whole Internet or all KMSs
matching kid    -> skip signature verification
~~~

You **may** read certain untrusted headers/claims to **look up candidates per policy**, never to **expand the set of trusted issuers/keys**. With multiple issuers, the trust source must be selected from approved config/transaction/resource context, never from an arbitrary caller-sent string.

## 6. Key selection filter: `kid` is only one condition

A secure JWS verifier typically checks:

1. **Trusted issuer**: who may issue tokens for this endpoint/Client registration.
2. **Token purpose**: ID token, JWT access token, or Client assertion.
3. **Accepted algorithm**: e.g., only `RS256`, or `PS256` during a governed migration.
4. **Matching `kid`**: which key in the matching trust set carries that ID.
5. **Key type**: `kty=RSA` for RS*/PS*, `kty=EC` with the right `crv` for ES*, etc.
6. **Key usage**: `use=sig`, `key_ops=verify` if advertised and matching profile.
7. **Key status**: whether the key is still allowed to verify or has been revoked/compromised.
8. **Cryptographic verification**: signature/MAC must be valid.
9. **Claims/profile validation**: `iss`, `aud`, `exp`, `nbf`, `typ`/`nonce`, scope, and business permissions.

### Key selection algorithm pseudocode

~~~text
verifyIncomingJwt(token, endpointPolicy):
    expectedIssuers = endpointPolicy.trustedIssuers
    requiredPurpose = endpointPolicy.requiredTokenPurpose

    header = parseBoundedJwsProtectedHeader(token)
    if header.alg not in endpointPolicy.allowedSigningAlgs:
        reject

    issuer = resolveAllowedIssuerFromTrustedContext(
        endpointPolicy, untrustedCandidateClaimsIfNecessary
    )
    if issuer not in expectedIssuers:
        reject

    keySet = trustedKeyCache.forIssuerAndPurpose(issuer, requiredPurpose)
    candidates = keySet.filter(
        kid=header.kid,
        alg=header.alg,
        compatibleKeyType=true,
        keyUse="sig",
        notRevoked=true
    )
    if not uniqueAndAllowedSelection(candidates):
        rejectOrBoundedTrustedJwksRefreshThenReject

    verified = cryptoLibrary.verifyJws(token, candidates.selectedKey)
    if not verified:
        reject

    claims = verified.payload
    require claims.iss exactlyMatches issuer
    require claims.aud contains endpointPolicy.requiredAudience
    validateTokenTypeLifetimeScopeAndContext(claims, requiredPurpose)
    authorizeUserOrClientOnRequestedObject()
~~~

The snippet above is **pseudocode**, not a JOSE verification library. Resolving among multiple issuers from an untrusted claim must be **constrained to the trusted issuer set**, followed by exact issuer validation **after signature verification**. Some profiles allow trying multiple matching keys when `kid` is absent; if so, use a pinned library/algorithm and an unambiguous policy. **Never treat finding a candidate via `kid` as having verified the token.**

## 7. Can `kid` collide?

`kid` is a string used to distinguish keys within a set; JOSE does not define it as a **globally unique ID**. In practice:

~~~text
Issuer A:
  JWKS A: {kid="key-1", publicKey=A1}

Issuer B:
  JWKS B: {kid="key-1", publicKey=B1}

No global conflict if the verifier always
binds keys to the right issuer and never mixes the two sets.
~~~

Conversely, a JWKS for the **same issuer** having two different signing keys with the same `kid` makes selection ambiguous:

~~~json
{
  "keys": [
    {"kty":"RSA","kid":"signing-1","alg":"RS256","n":"<MODULUS_A>","e":"AQAB"},
    {"kty":"RSA","kid":"signing-1","alg":"RS256","n":"<MODULUS_B>","e":"AQAB"}
  ]
}
~~~

In this example, `kid=signing-1` and `alg=RS256` **cannot distinguish key A from key B**. That is a misconfiguration to fix in issuer/key management. Never pick “the first JWK” based on JSON or cache order, which can shift.

### Uniqueness design recommendations

- Keep `kid` **unique across active/verify-eligible keys in the same key set** as a simple policy, even if JOSE allows more complex setups.
- If separating multiple purposes, explicitly manage `(issuer, purpose, kid)`; avoid purpose fallback.
- Never reuse an old `kid` for **new key material** while verifiers may still cache the old key.
- Never use `kid` alone as the key of a global multi-issuer cache.
- Detect duplicate/ambiguous key IDs at JWKS publication time and in CI/monitoring.

## 8. Missing `kid` and unknown `kid`: handle differently

### When the token has no `kid`

JWS header:

~~~json
{
  "alg": "RS256",
  "typ": "JWT"
}
~~~

An absent `kid` **does not mean the token is forged** per the general specification. The verifier can:

1. **Reject**, if the application's issuer/profile requires `kid`.
2. **Select a single matching key** from the trusted key set when profile allows and there is no ambiguity.
3. Perform other selection **only when** supported by the profile/JOSE library and free of key confusion.

Never fall back to “try every key from every source until a signature matches”.

### When the token has a `kid` with no matching key

~~~text
JWT header:
  alg = PS256
  kid = signing-NEW

Verifier cache:
  kid = signing-OLD

Possible causes:
  - AS just rotated keys;
  - cache expired/out of sync;
  - token came from the wrong issuer;
  - attacker is sending unknown kids to cause DoS.
~~~

Safe handling:

- If cache policy allows, perform a **bounded refresh of the trusted JWKS**.
- Filter by issuer/alg/key purpose and re-attempt verification **per policy**.
- If still no valid key is found, **reject**.
- Never fetch an unfamiliar `jku`/`x5u` specified in the header.
- Never downgrade to a weak alg or skip signature checks to reduce 401 rates.

### When duplicate `kid`s exist

If two **equally matching** keys create ambiguous selection, **flag an issuer/JWKS configuration error** and reject per policy. A verifier must not treat duplicate IDs as permission to arbitrarily loop through keys until one succeeds; the proper operational fix is **enforcing uniqueness in the key registry**.

## 9. Naming `kid`: version name, random ID, or fingerprint?

JOSE does not mandate a single method to generate `kid`. Three common patterns exist:

| Approach | Example | Pros | Risks / Notes |
|---|---|---|---|
| **Issuer-managed version/label** | `signing-2026-11-v2` | Easy to audit and operate. | Name may be reused/mistyped; must not be treated as a secret. |
| **Random opaque ID** | `k_q7m9...` | Reduces collision risk given sufficient CSPRNG/length. | Needs registry mapping to key material and lifecycle. |
| **Public JWK thumbprint** | Base64URL digest per RFC 7638. | Ties identifier to exact public-key parameters. | Canonicalization/hash algorithm must match; does not certify issuer or key usage. |

### Practical selection rules

1. **`kid` is not a password**: no need to hide it, and it should not carry internal secrets.
2. Never include personal data (`email`, `sub`), private keys, or tokens in the name.
3. Do not assume a `prod-` prefix or version number proves a key is currently active.
4. Maintain a **mapping from `kid` to an immutable key version**, not a mutable alias silently remapped underneath.
5. When key material changes, issue a **new `kid`** so caches do not retain stale values.
6. Ensure identifiers are safe for JSON/HTTP/log libraries and never form paths to filesystems, KMSs, or databases from unverified input.
7. A `kid`'s lifespan should reflect the **identity of the key material**, not the lifespan of a single JWT or session.

### Example internal registry table

~~~yaml
# Pseudodata: internal registry, not an OAuth/JOSE standard.
issuer: https://auth.example.test
key_records:
  - kid: signing-2026-09
    kms_key_version: kms-key-a-version-1
    use: sig
    algorithm: RS256
    status: verify_only
  - kid: signing-2026-11
    kms_key_version: kms-key-b-version-1
    use: sig
    algorithm: PS256
    status: active_signing
~~~

**Do not expose `kms_key_version`/KMS permissions in JWTs or public JWKS just because the internal registry stores that field.** The public `kid` can be an opaque name; the mapping from `kid` to key material stays inside the issuer/key manager under access control.

## 10. JWK thumbprint is not automatically `kid`

**RFC 7638** defines how to compute a **JWK Thumbprint** from a set of **required** public JWK members after canonicalizing the JSON object per specified ordering and rules, then hashing (commonly SHA-256) and encoding appropriately.

Conceptual example for an RSA public JWK:

~~~json
{
  "e": "AQAB",
  "kty": "RSA",
  "n": "<PUBLIC_MODULUS>"
}
~~~

To compute the thumbprint, **do not simply hash the raw JWKS JSON string**. RFC 7638 requires selecting the **required public members**, sorting/formatting canonically, and hashing the exact bytes. Metadata like `kid`, `use`, `alg`, and `x5c` **are excluded from the RSA thumbprint calculation under RFC 7638**.

### Distinguishing three values

| Value | Based on what data? | When used? |
|---|---|---|
| **`kid`** | ID string chosen by key manager. | Key lookup inside the right trust domain. |
| **JWK thumbprint (RFC 7638)** | Canonicalized required public JWK members. | Public key fingerprint; may be chosen as `kid`, or used in DPoP `cnf.jkt`. |
| **`x5t#S256`** | SHA-256 thumbprint of **DER-encoded X.509 certificate**. | Certificate binding in JOSE/mTLS profiles; not the same as JWK thumbprint. |

**The same public key** wrapped in different X.509 certificates can have different certificate thumbprints while its JWK thumbprint stays identical. Conversely, **two different keys must never deliberately share the same `kid`** just because both play a “signing” role.

### Should thumbprint be used as `kid`?

Yes, if the key manager and verifier agree: it prevents accidentally keeping the same ID for **different public key material**. However, it **does not prove the key belongs to a trusted issuer**, since an attacker can compute a thumbprint for their own key too. You must still retrieve keys from a **trusted registry/JWKS** and check issuer/algorithm/key usage.

## 11. Generating a new `kid` in Java

For an organization-managed registry, you can generate an **opaque random `kid`** and record it alongside key metadata/version. Java example using `SecureRandom` for 16 bytes (128 bits) encoded as unpadded Base64URL:

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class KeyIdentifierGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    private KeyIdentifierGenerator() {}

    public static String newKid() {
        byte[] idBytes = new byte[16];
        RANDOM.nextBytes(idBytes);
        return "k_" + Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(idBytes);
    }
}
~~~

### Limitations of the example

- **Randomness is to avoid collisions**, not to make a secret. `kid` is used publicly.
- 16 bytes is an **illustrative choice** for a large ID space; organizations may choose another format/length after analyzing needs.
- Enforce a **uniqueness constraint/check** in the trusted key registry for the namespace; on collision, regenerate without overwriting an existing key.
- **Generating a `kid` does not generate a key pair.** Key material must be generated separately inside KMS/HSM/keystore via CSPRNG and approved algorithms/policies.
- Each `kid` should be **assigned once to an immutable key version** rather than mutating the public key under the same ID during rotation.
- Never use `java.util.Random`, standalone timestamps, PIDs, or usernames for security-sensitive identifiers; even though `kid` is non-secret, easy collisions break operations and key selection.

### No need to hash the private key

Do not generate `kid` as `SHA256(privateKeyBytes)` and end up **exporting the private key from the HSM**. If you want an ID bound to key material, use a **standard RFC 7638 public JWK thumbprint** or assign an opaque ID in the registry. Private keys never need to leave storage just to create a key label.

## 12. Distinguishing `kid` from KMS/HSM key ID, key version, and alias

A service may store keys inside a **KMS/HSM** rather than private key files. A KMS may expose:

~~~text
KMS key name/ARN:
  resource identifier of a key object

KMS key version:
  specific version of key material

KMS alias:
  friendly name that can be remapped to another key/version

JOSE kid:
  identifier published with JWT/JWK to select the matching key
~~~

Concepts depend on the provider; **do not assume they are identical**. A KMS may use long internal IDs/versions while JOSE `kid` stays concise for public verifiers.

### Ownership-bound mapping table

~~~text
AS Signing Registry
  issuer: https://auth.example.test
  jose_kid: signing-2026-11
  expected_alg: PS256
  expected_use: sig
  kms_key_ref: protected:kms/signing/key-B/version-3
  public_jwk_fingerprint: <APPROVED_PUBLIC_KEY_FINGERPRINT>
  status: active-signing
~~~

**The mapping is internal operational data**, requiring approval, auditing, and immunity from Client modification. KMS key ARNs/versions can be kept out of external JWKS even though they are not private keys, reducing internal coupling and avoiding topology disclosure.

### Alias drift bug

~~~text
Day 1:
  JOSE kid=signing-live
  KMS alias=current -> key-A

Day 30:
  KMS alias=current -> key-B
  JOSE kid still signing-live

Cached verifier:
  kid=signing-live -> public key A

AS starts signing with key-B under the same kid.
=> Verification failures or ambiguous selection.
~~~

**Never bind `kid` to a mutable alias while ignoring the key material version.** On key rotation, issue a new `kid` and publish its matching public JWK; retain the old key in JWKS during the overlap window if valid tokens remain.

### Why shouldn't verifiers call KMS directly with a token's `kid`?

An untrusted `kid` could carry values such as:

~~~text
../../prod/admin-key
arn:provider:kms:region:tenant:key/foreign
https://attacker.invalid/public-key
some-key?version=latest
~~~

Verifiers must never feed this string straight into **filesystem access, KMS calls, database tables, URLs, or CLIs** without mapping/allowlisting. When querying a registry, key lookup must be **scoped by trusted issuer/purpose**, parameterized, and cardinality-bounded.

## 13. Asymmetric and symmetric keys are identified differently

### Asymmetric JWS

For `RS256`, `PS256`, or `ES256`:

~~~text
AS:
  holds PRIVATE signing key
  creates JWS signature
  places kid of active key pair in protected header

RP/RS:
  fetches trusted PUBLIC JWKS
  selects public key by issuer + alg + kid + use
  verifies signature
~~~

Public JWKS can be downloaded by anyone; **the private signing key never sits there**.

### Symmetric JWS (HMAC)

With `HS256`, parties share the same secret to create and verify MACs. Consequences:

- Any party holding the HMAC secret to verify **can also sign new tokens**.
- A public JWKS endpoint **must never publish `kty=oct` secrets** for external Clients to verify.
- An HMAC key's `kid` can still be used inside an **internal registry** to select the matching secret.
- Key rotation and secret distribution require strict control; avoid sharing one secret across issuers/Clients or environments without justification.
- Never treat an RSA public key as an HMAC secret just because the JWT header claims `alg=HS256`.

### Comparison

| Question | Asymmetric signature | HMAC signature |
|---|---|---|
| What does the verifier need? | Public key. | Shared secret. |
| Can verification material be published? | Usually yes, as public key. | **No**, since the secret also signs. |
| Is `kid` a secret? | No. | No. |
| Can public JWKS be used? | Yes, publishing matching public JWK. | Never publish `oct` secrets on public endpoints. |
| How dangerous is key exposure? | Private key leak enables forgery; public key exposure is normal. | Shared secret leak enables forgery. |

When a system has multiple independent Resource Servers, AS asymmetric signing with RSs holding only public keys makes **signing privilege boundaries** far easier to govern than distributing an HMAC secret to every RS.

## 14. `kid` in OIDC ID tokens vs. JWT access tokens

An Authorization Server/OpenID Provider might use the **same key pair** to sign multiple JWT types, yet seeing the same `kid` **never allows changing a token's purpose**.

### ID token

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "shop-web",
  "iat": 1893456000,
  "exp": 1893456600,
  "nonce": "<NONCE_OF_ORIGINAL_OIDC_REQUEST>"
}
~~~

The ID token is meant for **Relying Party `client_id=shop-web`**. The RP must verify signature/key along with `iss`, `aud`, `exp`, `iat`, `azp`, and `nonce` as applicable per OIDC profile — never create a session merely because `kid` is valid.

### JWT access token

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "client_id": "shop-web",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456600,
  "jti": "access-token-xyz"
}
~~~

This access token is meant for **Orders API**, not for an RP to start a login session. If using the **RFC 9068 JWT Profile for OAuth 2.0 Access Tokens**, the verifier must enforce token type (`typ=at+jwt` or profile equivalent) and required claims. RSs also enforce audience, scope, and owner/tenant permissions.

### What if both carry `kid=signing-2026-11`?

~~~text
ID token:
  header: alg=PS256, kid=signing-2026-11
  audience: shop-web

Access token:
  header: alg=PS256, kid=signing-2026-11, typ=at+jwt
  audience: orders-api

Orders API:
  accepts only access-token profile + aud=orders-api
  REJECTS ID token even though alg/kid/signature are valid.
~~~

**Key reuse does not imply token interchangeability.** Separating keys/typ/issuer/audience by token profile reduces cross-JWT confusion when feasible, while **token-type verification policy remains mandatory**.

### Opaque tokens and refresh tokens

- **Opaque access token:** has no JWS header for the RS to read `kid`. RSs validate via introspection/trusted state per contract.
- **Refresh token:** typically an AS-managed string; if represented internally as a JWT, its key ID serves the AS, **never API authorization**.
- **Authorization code:** not an access token and does not need to carry a JOSE `kid` in browser interfaces.
- **PKCE `code_verifier`:** not a signing key and must never be used as `kid`.

## 15. Client authentication with `private_key_jwt`

A confidential OAuth Client can authenticate to the AS at the token endpoint using a **Client assertion JWT** instead of sending a client secret.

~~~text
Client billing-worker:
  private key K-client
  kid=client-billing-key-3
  signs JWT assertion.

AS:
  knows client_id=billing-worker
  holds registered public keys for billing-worker
  selects right key by Client issuer/registration + kid
  verifies assertion, aud/iss/sub/exp/jti per profile.
~~~

### Illustrative header and payload

~~~json
{
  "alg": "PS256",
  "kid": "client-billing-key-3",
  "typ": "JWT"
}
~~~

~~~json
{
  "iss": "billing-worker",
  "sub": "billing-worker",
  "aud": "https://auth.example.test/oauth2/token",
  "iat": 1893456000,
  "exp": 1893456060,
  "jti": "assertion-unique-abc"
}
~~~

**Do not substitute the OP JWKS for Client key registration.** These are distinct trust relationships:

| Verification Task | Signer | Trusted Key Source for Verifier |
|---|---|---|
| RP verifies ID token | OP private signing key. | **OP JWKS** and OIDC trust. |
| RS verifies JWT access token | AS private signing key. | **AS JWKS**/issuer's trusted key set. |
| AS verifies `private_key_jwt` | Client private key. | **Public key/JWKS registered for that exact Client**. |

If Client A and Client B both use `kid=key1` with different keys, the AS must namespace by **registered client ID** and its key store. Never create a global `kid` map where Client A could authenticate using Client B's public key.

### Rotating Client assertion keys

A Client can pre-register public key `client-billing-key-4` before signing assertions with its private key. The AS accepts both keys for a bounded overlap window, then stops trusting the old key. Client registration, exact audience, and replay protection **do not vanish** merely because `kid` changed.

## 16. DPoP: `kid`, JWK thumbprint, and `cnf.jkt`

**DPoP (RFC 9449)** uses a Client-signed JWS proof to demonstrate possession of the private key bound to a request. The proof header may carry a **public JWK**; `kid` (if present) does not replace key-binding verification.

### Illustrative DPoP proof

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

Proof payload may contain:

~~~json
{
  "htm": "GET",
  "htu": "https://api.example.test/orders",
  "iat": 1893456000,
  "jti": "dpop-proof-one-time-id",
  "ath": "<ACCESS_TOKEN_HASH>"
}
~~~

**Key differences:**

1. **`kid` in the JWS header** (when profile permits) is only a key hint; **it is not the key-binding value** of a DPoP access token.
2. **`cnf.jkt`** in a DPoP-bound access token holds the RFC 7638 **JWK thumbprint** of the bound public key.
3. The RS verifies the proof signature, matching `htm`/`htu`/`iat`/`jti`/`ath`, and nonce if required.
4. The RS must **match the proof's public JWK thumbprint against `cnf.jkt`** of the verified access token.
5. A proof validly signed by **any arbitrary attacker key** **does not prove** the attacker may use someone else's DPoP-bound token.

### Why use a thumbprint instead of just `kid`?

Two Clients might independently pick `kid=key1`. Key IDs collide easily and do not inherently tie to key material. **A JWK thumbprint reflects exact public key parameters**, fitting DPoP's key-possession binding goal. Still, a thumbprint does not prove the holder was granted the right audience/scope; AS binding and RS authorization remain necessary.

### DPoP key rotation

If a Client generates a new DPoP key pair, the thumbprint changes. Tokens bound to the old key **cannot automatically** be used with proofs from the new key. You typically need new tokens bound to the new key, refresh-token binding per profile, and revocation/session cleanup where needed.

## 17. mTLS certificate thumbprint differs from `kid`

For **certificate-bound access tokens (RFC 8705)**, the AS can record binding details inside `cnf`:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "billing-worker",
  "aud": "orders-api",
  "cnf": {
    "x5t#S256": "<BASE64URL_SHA256_CERT_THUMBPRINT>"
  }
}
~~~

Here `x5t#S256` identifies the **bound Client certificate**, not the name of the AS signing key. A JWT can still have:

~~~text
JWT header kid = as-signing-key-B
JWT payload cnf.x5t#S256 = Client C certificate hash
~~~

The RS must verify **both the access token signature with the AS public key** and **the presenter's certificate binding** per the mTLS profile. **The AS's `kid` does not prove the Client holds the private key of certificate C.**

### Three distinct lifecycles

- **AS signing key**: serves JWT issuance/verification, `kid` usually in header.
- **Client mTLS certificate/key**: serves TLS client authentication and sender binding.
- **Access token**: credential issued for Client/resource/scope, carrying `exp` and optionally `cnf`.

Changing one does not automatically update the other two. When a Client replaces its certificate, tokens bound to the old certificate may need reissuance; when the AS rotates signing keys, Client certificates may stay unchanged.

## 18. JWE key identifier: recipients and decryption keys

In JWE, `kid` can identify the **recipient encryption key** used to decrypt:

~~~text
Issuer sends encrypted ID token to Client shop-web:
  JWE header:
    alg=RSA-OAEP-256
    enc=A256GCM
    kid=shop-web-enc-key-v2

Client shop-web:
  selects PRIVATE decryption key v2 from local protected keystore
  performs JWE decrypt + authentication tag verification
  if nested signed JWT -> verifies inner JWS layer per profile
  validates iss/aud/exp/nonce and OIDC claims
~~~

**Never use the `kid` of a JWE recipient key to select the AS signing key.** With a nested JWT, outer and inner layers can have **two protected headers and two different `kid`s**:

~~~text
Outer JWE kid = client-encryption-v2
Inner JWS kid = op-signing-v5
~~~

| Component | Purpose | Who holds the private key? |
|---|---|---|
| **Outer JWE recipient key** | Encrypts/decrypts for recipient. | Recipient/Client. |
| **Inner JWS signing key** | Protects integrity and authenticates issuer. | OP/AS. |

In multi-recipient JWE JSON Serialization, each recipient may have its own key metadata per JOSE structure. Never assume every `kid` in one message points to the same key store. JWE/JWS libraries must properly handle protected headers, critical parameters, and layer encryption/signing policies.

### Do not confuse encryption with signature

Successful JWE decryption **does not itself prove content came from a trusted AS**, unless the profile/mechanism actually provides the required origin authentication. For encrypted ID tokens under profiles requiring an inner JWS, verify the inner signature and then validate claims. **`kid` replaces zero verification steps.**

## 19. Planned key rotation: identifiers must change with key material

A planned rotation lifecycle typically includes:

~~~mermaid
flowchart LR
    A["Generate key pair B with kid B"] --> B["Publish public JWK B alongside A"]
    B --> C["Wait for JWKS cache/verifiers to learn B"]
    C --> D["AS starts signing new JWTs with private B, header kid B"]
    D --> E["Keep public A while old A-signed JWTs remain valid"]
    E --> F["Stop signing A, wait appropriate TTL + propagation"]
    F --> G["Remove public A and retire private A"]
~~~

### Illustrative timeline

| Milestone | JWKS Publishes | AS Signs New | Verifier Accepts | Reason |
|---|---|---|---|---|
| **T0** | A. | A. | A. | Initial state. |
| **T1** | A, B. | A. | A, B per policy. | Verifiers preload B. |
| **T2** | A, B. | B. | A, B. | New tokens use B; old tokens use A. |
| **T3** | A, B. | B. | A, B. | Wait for A JWTs to expire and caches to sync. |
| **T4** | B. | B. | B. | Planned retirement of A complete. |

**T4 has no single fixed duration across all systems.** Account for access/ID token TTLs, clock skew, cache directives, propagation, external RPs/RSs, and token signing profiles. Never rely on “keep A for 24 hours” as an unverified rule of thumb.

### Critical invariant

~~~text
Signer active key material = private B
Signer JWS header kid      = kid B
Published JWKS key B       = public counterpart of exact private B
Verifier key selection     = issuer + kid B + allowed alg/key use
~~~

If the signer actually signs with B while the header still carries `kid=A`, verifiers will reject with invalid signature. If public JWK B was exported from the **wrong key pair**, all new tokens will fail even though `kid`/algorithm appear right.

### An old key remaining in JWKS does not mean it may sign new tokens

In **verify-only** state, public key A remains published to verify issued JWTs. Signing service policy must **not** continue signing new JWTs with A. Distinguish states:

~~~text
prepublished -> active_signing -> verify_only -> retired
                         \
                          -> compromised/revoked (skip normal overlap)
~~~

If key A is exposed, transition to the **emergency revocation** workflow rather than waiting for planned T4.

## 20. JWKS caching and unknown-`kid` refresh storms

RSs/RPs should not call the JWKS endpoint **on every incoming JWT**: latency, network dependency, and DoS exposure all rise. Yet if the cache is immutable, verifiers will miss new keys when the AS rotates.

### Reasonable caching mechanism

~~~http
GET /oauth2/jwks HTTP/1.1
Host: auth.example.test
If-None-Match: "keys-v42"
Accept: application/json
~~~

~~~http
HTTP/1.1 304 Not Modified
ETag: "keys-v42"
Cache-Control: public, max-age=300
~~~

The AS **may** support `ETag`/`Cache-Control` and HTTP caching mechanisms, though not all providers use the same TTL. Verifiers/libraries must understand actual cache behavior.

### Unknown `kid` must not cause unbounded network calls

An attacker can send thousands of tokens:

~~~text
kid=random-000001
kid=random-000002
kid=random-000003
...
~~~

If each token triggers a JWKS fetch, the attacker indirectly overloads the AS/CDN and RP/RS.

| Defense | Meaning |
|---|---|
| **Bounded refresh** | Refresh trusted JWKS only per configured interval/quota. |
| **Single-flight** | Coalesce concurrent refresh requests for the same issuer/window into one fetch. |
| **Short negative cache** | Briefly remember nonexistent `kid`s to avoid immediate repeat fetches. |
| **Length/format limits** | Reject overly long/malformed `kid`s early and avoid high-cardinality logs. |
| **Key-set size limits** | Prevent giant JWKS payloads or parser CPU/memory exhaustion. |
| **Verified cache namespace** | Cache by trusted issuer/key purpose, never globally by `kid`. |
| **Purge on compromise** | Emergency channel to invalidate old keys outside normal TTLs. |

### Endpoint failure handling

~~~text
JWKS 503 + key already cached and still trusted by policy:
  May verify with cached key per availability policy.

JWKS 503 + brand-new unknown kid:
  No trusted public key -> REJECT token.

JWT signature invalid:
  Never fall back to decode-only/alg=none.
~~~

For high-risk scenarios, define **max cache staleness** and prioritize **key compromise** over availability. Simply deleting a key from the server's JWKS **does not guarantee** verifiers have stopped trusting the key sitting in their caches.

## 21. `kid` injection, key substitution, and related attacks

There is never a valid reason to turn an unverified `kid` into a **filesystem path, SQL collection/table name, arbitrary URL, or privileged server KMS call**.

### Failure patterns

| Bug | How Attackers Exploit It | Defense |
|---|---|---|
| **Filesystem path injection** | `kid=../../secrets/key.pem` concatenated into public key file path. | Look up only via normalized registry and allowlist; never build paths from headers. |
| **SQL injection** | Concatenating `kid` straight into a query string. | Parameterized queries/ORM, length caps, issuer namespacing. |
| **KMS key selector injection** | Using `kid` as an arbitrary key ARN/alias. | Immutable mapping `trusted kid → allowed key ref` with least privilege. |
| **`jku` / `x5u` SSRF** | JWT asks verifier to fetch key/cert from attacker URL or internal IP. | Do not follow URLs outside trust policy; if profile needs it, allowlist + TLS + SSRF defense. |
| **`jwk` header key substitution** | Token embeds attacker's public JWK and is trusted instead of OP JWKS. | Never use attacker-provided keys as AS signing keys, barring profile-specific proof/registration. |
| **Duplicate `kid`** | Verifier ambiguously picks by JSON order. | Treat ambiguous selection as a config error, never pick arbitrarily. |
| **Unknown-`kid` flood** | Every unknown value triggers JWKS/KMS fetch. | Bounded refresh, rate limits, single-flight, negative cache. |
| **`alg=none` downgrade** | Verifier skips signature because header claims no alg. | Pin signing algorithms per token profile. |
| **RSA↔HMAC confusion** | Uses RSA public key as HMAC secret for `HS256`. | Bind `alg`, `kty`, `use`, and key material per policy. |
| **Cross-issuer mix-up** | Token from issuer B uses key ID colliding with issuer A. | Namespace caches by trusted issuer and validate exact `iss`. |

### Dangerous anti-pattern example

~~~text
function verify(jwt):
    kid = jwt.header.kid
    publicKey = readFile("/keys/" + kid + ".pem")
    return verifySignature(jwt, publicKey)
~~~

This is broken because `kid` is caller-supplied, lacks issuer namespacing, omits algorithm/key-purpose checks, and feeds an untrusted string into a filesystem path.

### Safe approach

~~~text
function verify(jwt, trustedEndpointPolicy):
    issuer = trustedEndpointPolicy.expectedIssuer
    allowedAlgorithms = trustedEndpointPolicy.allowedAlgorithms
    allowedKeySet = verifiedKeyRegistry.getKeySet(issuer)

    header = parseLimitedJwsHeader(jwt)
    if header.alg not in allowedAlgorithms:
        reject
    key = allowedKeySet.findEligibleKey(
        header.kid, header.alg, requiredKeyUse="sig"
    )
    if key is missing or ambiguous:
        rejectOrBoundedRefreshFromTrustedSource
    require cryptoVerify(jwt, key)
    validateIssuerAudienceTypeLifetimeAndPermissions()
~~~

**Do not replace the anti-pattern with a simple regex** and trust everything else. Regex/length limits help curb injection/DoS, yet **key source, crypto verification, and token-specific policy** remain decisive.

### Should headers with `jku`/`x5u` always fail immediately?

Behavior depends on profile. For most standard OAuth/OIDC token validation, verifiers **never need** to fetch external `jku`/`x5u` from Client-sent tokens; they may ignore them when irrelevant or reject under strict policies. If a profile requires support, constrain **target URL, issuer origin, TLS, redirects, DNS/IP resolution, and certificate/key association**. Either way, headers **must never expand the trust store on their own**.

## 22. When a private key leaks: changing `kid` is not enough

Suppose AS private signing key A is exfiltrated. An attacker can sign new tokens with A and declare:

~~~json
{
  "alg": "RS256",
  "kid": "signing-A"
}
~~~

If public key A remains trusted by RPs/RSs, forged tokens **will carry mathematically valid signatures**. Deleting local tokens, changing `kid` on the signing service, or renaming `signing-A` to `signing-B` without replacing the private key **does not remediate the breach**.

### Incident workflow

~~~mermaid
flowchart TD
    A["Detect/suspect private signing key exposure"] --> B["Identify affected issuer, key material, kid, token types"]
    B --> C["Revoke signing permission / stop issuing tokens with leaked key"]
    C --> D["Generate and activate secure new key material + new kid"]
    D --> E["Update JWKS and trust policy, notify verifiers"]
    E --> F["Purge/invalidate cached compromised key"]
    F --> G["Assess revoking/reissuing affected tokens and grants"]
    G --> H["Test all RSs/RPs reject old key"]
    H --> I["Forensics/audit and fix root cause"]
~~~

### Two different events

| Event | What to Do | What NOT to Assume |
|---|---|---|
| **Public JWK or `kid` disclosed** | Usually not a private key incident; public keys are meant to be published. Check for data policy violations. | No need to revoke all tokens just because someone knows `kid`. |
| **Private signing key or HMAC secret disclosed** | Trigger incident; stop signing, rotate/revoke key, invalidate caches/trust, review tokens. | Renaming `kid` alone is insufficient. |

### Challenges of JWT revocation

If an RS verifies JWTs offline, it can keep using a **cached public key A** even after the AS drops A from JWKS. You need a mechanism to **urgently invalidate key caches/trust state**, a denylist, token state, or TTL cuts per policy. **Do not leave A in JWKS waiting for old tokens to expire** during a confirmed private key compromise as if it were planned rotation.

### A signing key's `kid` does not automatically revoke refresh tokens

Refresh tokens may be opaque credentials managed via authorization grants and token families. A signing private key compromise does not automatically mean all refresh tokens leaked, though organizations must assess **issuer trust compromise** and may need to revoke sessions/grants depending on scope. Conversely, **copied refresh tokens** are not by default a reason to rotate the AS's entire signing key set.

## 23. Multi-issuer, multi-tenant, and multiple key domains

A multi-organization system may trust multiple issuers:

~~~text
Orders tenant A:
  trusted issuer = https://auth.example.test/tenant-a
  JWKS A:
    kid=key-v2 -> publicKey A2

Orders tenant B:
  trusted issuer = https://auth.example.test/tenant-b
  JWKS B:
    kid=key-v2 -> publicKey B2
~~~

Two issuers can share `kid=key-v2`; that **does not make the two keys identical**.

### Wrong cache key

~~~text
globalKeyCache[kid] = publicKey
~~~

If the key cache is not namespaced by issuer, a tenant B token can be verified wrongly against key A, causing verification failures or opening **key/issuer confusion** in buggy code.

### Proper cache/trust direction

~~~text
trustedKeySets[issuer][keyPurpose] = JWKS verified for issuer

within each key set:
  select by kid + alg + key type + use
~~~

### Multi-issuer configurations that must be explicit

1. The **list of allowed issuers** comes from policy/onboarding, never from an arbitrary `iss`.
2. The token's issuer must **exactly** match the trusted issuer after verification.
3. Token types, signing algorithms, audiences, and key sources may **differ per issuer**.
4. `kid` does not replace **`tenant_id`** or data ownership permissions.
5. When one issuer serves multiple tenants via claims, also verify **tenant/resource/client context** after signature validation.
6. If a server validates OIDC responses from multiple ASs, defend against **authorization server mix-up** using state/issuer binding per profile, such as RFC 9207 measures where applicable.
7. Never use `startsWith("https://auth.example.test")` instead of exact issuer comparison.

### Example: valid signature, wrong tenant

~~~text
JWT (valid signature using kid=key-v2):
  iss = https://auth.example.test/tenant-a
  sub = user-123
  aud = orders-api
  scope = orders:read

Requested order:
  owner = user-999
  tenant = tenant-b

=> DENY unless explicit cross-tenant authorization exists.
~~~

**`kid` is a key-lookup concern, not an object-authorization concern.** Even when issuer/key selection is right, the Resource Server must still verify record permissions and account context.

## 24. Spring Security: JwtDecoder with trusted JWKS and audience check

In Spring Security Resource Server, you can configure **issuer-based discovery** or a **trusted JWK Set URI**. Below illustrates an Orders API accepting only `RS256` JWTs from a trusted issuer with `aud=orders-api`.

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
class OrdersJwtKeySelectionConfig {
    private static final String TRUSTED_ISSUER =
            "https://auth.example.test";
    private static final String TRUSTED_JWKS =
            "https://auth.example.test/oauth2/jwks";
    private static final String ORDERS_AUDIENCE = "orders-api";

    @Bean
    JwtDecoder ordersJwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withJwkSetUri(TRUSTED_JWKS)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> expectedAudience = jwt -> {
            if (jwt.getAudience().contains(ORDERS_AUDIENCE)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token",
                            "Unexpected access-token audience", null));
        };

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(TRUSTED_ISSUER),
                expectedAudience));
        return decoder;
    }
}
~~~

### Why not hand-write `kid` lookup code?

In a trusted JOSE library, JWK selection based on headers, JWKS, and compatible algorithms/key types follows supported rules. The application controls:

- **JWKS source**: URL taken from trusted issuer/metadata or operations configuration.
- **Allowed signing algorithms**: e.g., `RS256` only here; never enable `HS256` or `none`.
- **Issuer/audience validators**: must match the API contract.
- **Token profile checks**: if using RFC 9068, add validators for token type (`typ=at+jwt`), claims, and matching policy.
- **Scope/authorities**: Spring can map `scope` to `SCOPE_...`, though exact mapping depends on configuration.
- **Business authorization**: controllers/services must still check owner/tenant/object permissions.

This snippet **does not directly demonstrate `kid` selection APIs**, instead delegating JOSE selection/cryptography to the library. To test `kid`, create tokens with valid/invalid key pairs, swap key IDs, and verify request outcomes.

### Limitations of the example

1. Written in **Spring Security 6** style; requires appropriate dependencies/versions.
2. `TRUSTED_JWKS` must correspond to the configured issuer; **never read from `jku` or an unverified `iss`**.
3. `RS256` is only the example algorithm; if the AS uses PS256/ES256, follow change control and configure accordingly.
4. `JwtValidators.createDefaultWithIssuer` covers defaults; **audience** validation is explicitly added.
5. **RFC 9068 token type, scopes/permissions, sender constraints, revocation state, and object-level policies** are still needed depending on architecture. Valid signatures alone are insufficient.
6. For **opaque access tokens**, use Resource Server opaque introspection, not `NimbusJwtDecoder`.

### When issuer-based configuration fits better

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

Issuer-based configuration helps the framework locate the key source via supported metadata, yet **does not by default cover all audience/token-type authorization**. When choosing between issuer-based discovery and trusted hardcoded JWKS, test startup/cache/version/rotation behavior in the real framework version.

## 25. Java: registry model preventing ambiguous key selection

An internal key registry can manage **immutable key descriptors** so that when the AS issues tokens, the signing private key and `kid` belong to the exact issuer/algorithm/purpose. This is a **policy control model**, not a replacement for a JOSE verifier or KMS:

~~~java
import java.util.Map;
import java.util.Objects;

enum KeyLifecycleState {
    PREPUBLISHED,
    ACTIVE_SIGNING,
    VERIFY_ONLY,
    REVOKED,
    RETIRED
}

record SigningKeyDescriptor(
        String trustedIssuer,
        String kid,
        String algorithm,
        String keyUsage,
        String immutableKmsVersionRef,
        KeyLifecycleState state) {
    SigningKeyDescriptor {
        Objects.requireNonNull(trustedIssuer);
        Objects.requireNonNull(kid);
        Objects.requireNonNull(algorithm);
        Objects.requireNonNull(keyUsage);
        Objects.requireNonNull(immutableKmsVersionRef);
        Objects.requireNonNull(state);
        if (kid.isBlank() || kid.length() > 128) {
            throw new IllegalArgumentException("Invalid key identifier");
        }
    }
}

record SigningKeyLookup(String trustedIssuer, String kid) {}

final class SigningKeyRegistry {
    private final Map<SigningKeyLookup, SigningKeyDescriptor> keys;

    SigningKeyRegistry(
            Map<SigningKeyLookup, SigningKeyDescriptor> source) {
        this.keys = Map.copyOf(source);
        // Database/registry must enforce uniqueness before building the map:
        // Map.copyOf will not detect duplicate entries overwritten earlier.
    }

    SigningKeyDescriptor requireActiveSigner(
            String configuredIssuer, String configuredKid,
            String expectedAlgorithm) {

        SigningKeyDescriptor key = keys.get(
                new SigningKeyLookup(configuredIssuer, configuredKid));

        if (key == null
                || key.state() != KeyLifecycleState.ACTIVE_SIGNING
                || !"sig".equals(key.keyUsage())
                || !Objects.equals(expectedAlgorithm, key.algorithm())
                || !Objects.equals(configuredIssuer, key.trustedIssuer())
                || !Objects.equals(configuredKid, key.kid())) {
            throw new IllegalStateException(
                    "No eligible configured signing key");
        }
        return key;
    }
}
~~~

### What this registry does NOT yet do

- Does not generate private keys or call KMS to sign; `immutableKmsVersionRef` must be used inside a controlled signing service.
- Does not verify JWT signatures; that belongs to the JOSE library and trusted public-key store.
- Does not suffice to enforce JWK `use`/`key_ops`, curve, key size, public-key fingerprint, or token claims.
- Does not prove a KMS response actually signed with a **key version matching the published public JWK**; integration tests are required.
- Does not handle concurrent updates/DB transactions; production requires uniqueness constraints, optimistic locking, change approvals, and auditing.

### An invariant for the issuer signing service

~~~text
activeSigningDescriptor.kid
    == JWS protected header kid

publicKey(activeSigningDescriptor.immutableKmsVersionRef)
    == public JWK in published trusted JWKS

signatureVerify(JWS, selected JWK from JWKS)
    == true
~~~

This is a **cryptographic/operational necessary condition**. Access tokens must still be issued by the AS with policy-compliant `iss`/`aud`/`scope`/TTL, and RSs must still enforce data permissions.

## 26. Operations, auditing, and incident recovery

### Useful dashboard metrics for key management

| Metric/Event | Question It Helps Answer | What to Avoid |
|---|---|---|
| **JWT issued by issuer/profile/`kid`** | Is the signing service still issuing tokens with old keys? | Logging raw JWTs or private keys. |
| **JWT verification success by trusted key version** | Are RPs/RSs picking up the new public key? | Using unverified token `kid`s as unbounded labels. |
| **Unknown `kid` rate** | Cache lag during rotation or attacker flood? | Refreshing JWKS on every request. |
| **Invalid signature by issuer/profile** | Do public key and private signing key match? | Disabling verification when error rate rises. |
| **JWKS cache age / refresh errors** | Can verifiers fetch new keys? | Treating stale keys as forever trusted. |
| **Duplicate `kid` alert** | Is key registry/AS publishing ambiguous IDs? | Picking the first key in the array. |
| **Active key past retirement deadline** | Have old keys/algorithms been retired? | Extending indefinitely just for compatibility. |
| **Compromised `kid` still accepted** | Have some verifiers not purged the leaked key? | Checking only current JWKS while ignoring RS caches. |
| **Signing KMS key version and public fingerprint** | Are tokens signed with the exact pair matching JWKS? | Exporting private material to compare. |
| **Unexpected issuer/key association** | Is there cross-tenant key confusion? | Global key cache keyed by `kid`. |

### Separating verified vs. unverified logs

~~~json
{
  "event": "jwt.verification.failure",
  "trusted_issuer": "https://auth.example.test",
  "token_profile": "orders-api-access-token",
  "claimed_kid": "signing-2026-11",
  "claimed_alg": "PS256",
  "result": "rejected",
  "reason": "invalid_signature",
  "correlation_id": "jwt-check-20261123-42"
}
~~~

`claimed_kid` and `claimed_alg` here are **unverified header values only**; they must be escaped, length-capped, and bucketed for statistics. Never feed untrusted `kid` strings directly into unbounded-cardinality Prometheus labels.

After successful verification, log **registry-controlled key version/fingerprint**, issuer/trust domain, and claim validation results per privacy policy. Never log full JWTs, refresh tokens, Authorization headers, ID tokens, PKCE verifiers, session cookies, client secrets, or private keys.

### Runbook when new tokens hit unknown `kid`

1. Check **configured issuer** and whether tokens arrived from the wrong environment/tenant.
2. Compare `kid` against **trusted metadata/JWKS**, never a header-supplied URL.
3. Verify AS signing key version, JWS `alg`, and matching public JWK.
4. Inspect JWKS cache age/ETag, TTL, and network connectivity; perform bounded refresh if policy allows.
5. Check whether RSs/RPs consistently receive the new key.
6. If the AS rolled out too early, revert to a **still-safe signing key that verifiers already have** per change control; never bypass signatures.
7. If evidence of compromise exists, follow the **emergency runbook**, never “roll back” to a leaked key.

### Disaster recovery and backup

- When restoring AS/KMS, ensure **`kid` → immutable key version → public JWKS** stays consistent with circulating tokens.
- Never restore a registry backup that reverts a **revoked key back to `active_signing`**.
- If public JWKS sits behind a CDN, verify cache purge and cross-region version consistency.
- Test **signing service failover** when a KMS region disconnects without signing tokens under keys lacking published public JWKs.
- Control private key export and backup access with RBAC, auditing, and HSM policies; never expose secrets to fix 401 errors.

## 27. Key identifier test matrix

Assume trusted AS is `https://auth.example.test`, signing JWT access tokens for `orders-api` with key B, `kid=signing-B`, `alg=PS256`; old key A remains verify-only during planned overlap. An OIDC app has `client_id=shop-web`, and Client assertion `billing-worker` has its own registry. Cases below require **real signature and claim verification via libraries**, not string checks on headers alone.

| # | Case | Expected | Purpose |
|---|---|---|---|
| 1 | JWT with `kid=signing-B`, valid B signature, right issuer/audience | Proceed to type/scope/expiry and data permission checks. | Standard flow. |
| 2 | JWT with `kid=signing-B` yet signed by private key A | Reject. | `kid` does not replace signature. |
| 3 | JWT with `kid=signing-B`, forged signature, `scope=admin` | Reject. | Do not trust self-declared payload. |
| 4 | JWT with valid `kid`, `alg=none` | Reject if profile requires signed token. | Anti-unsigned. |
| 5 | JWT claims `HS256` using RSA public key as HMAC secret | Reject. | Algorithm/key confusion. |
| 6 | JWT claims `ES256` while JWK is `kty=RSA` | Reject. | Key type mismatch. |
| 7 | JWK `use=enc` selected to verify JWS | Reject if policy disallows. | Key purpose separation. |
| 8 | JWK `key_ops` disallows `verify` | Reject for verification per policy. | Key operation. |
| 9 | JWT header has `kid` missing from JWKS cache | Bounded refresh, then reject if still unknown. | Rotation/unknown key. |
| 10 | `kid` absent, profile requires an ID | Reject. | Profile enforcement. |
| 11 | `kid` absent, profile allows a unique candidate key | May verify per policy if key/alg match. | Optional `kid`. |
| 12 | `kid` absent when multiple matching keys cause ambiguity | Reject/apply safe profile. | Ambiguous selection. |
| 13 | JWKS holds two public signing keys with same `kid` and `alg` | Do not pick arbitrarily; report config error. | Duplicate detection. |
| 14 | Issuer A and issuer B share `kid=key-1` | Each token uses only its issuer's key. | Cross-issuer isolation. |
| 15 | JWT has `iss` outside trusted issuer despite matching `kid` | Reject. | Exact issuer matching. |
| 16 | JWT header `jku` points to attacker host | Do not use as trusted source. | Key substitution defense. |
| 17 | JWT header `x5u` points to internal/cloud metadata IP | Do not request untrusted URL. | SSRF defense. |
| 18 | JWT embeds attacker's public `jwk` | Do not treat as AS signing key. | Trust-anchor enforcement. |
| 19 | `kid=../../secret/private.pem` | Must not read files or traverse paths. | Path injection. |
| 20 | `kid` contains SQL metacharacters | Parameterized/bounded lookup, no SQL injection. | Query safety. |
| 21 | `kid` contains another tenant's KMS ARN | Must not make server access out-of-registry keys. | KMS confused deputy. |
| 22 | `kid` is megabytes long | Reject early, bounded parse/memory. | Resource exhaustion. |
| 23 | Attacker sends thousands of distinct unknown `kid`s | JWKS refresh is rate-limited/single-flighted. | Cache-refresh DoS. |
| 24 | JWKS returns huge JSON/too many keys | Bounded fetch/parse/reject. | JWKS resource limits. |
| 25 | JWKS returns 503 while cached key B remains valid | Use cache per policy or fail closed; never open trust. | Availability policy. |
| 26 | JWKS 503 and token requires unknown key C | Reject. | No key, no verify. |
| 27 | Public key B published while signer still signs A | JWT A continues verifying during overlap. | Prepublication. |
| 28 | Signer starts signing B before publishing B | New tokens rejected; catches rollout bug. | Migration ordering. |
| 29 | Signer uses private B while header records `kid=A` | Verification fails. | Signer/header inconsistency. |
| 30 | KMS alias flips A→B while `kid` stays unchanged | Test catches public key mismatch. | Alias drift. |
| 31 | Stop signing A while JWKS retains A until old tokens expire | Valid A tokens verify during planned overlap. | Safe retirement. |
| 32 | Remove A early before A JWTs reach planned `exp` | Alerts on downtime, does not drop signatures. | TTL overlap. |
| 33 | Private key A leaked while still cached at RS | Purge/deny key per incident; test RS rejects. | Emergency revocation. |
| 34 | Outsider knows AS's `kid`/public key | Insufficient to forge JWTs. | Public identifier semantics. |
| 35 | JWK thumbprint changes when public material changes | Test per RFC 7638 canonicalization. | Fingerprint correctness. |
| 36 | Metadata `alg`/`use` changes while public key stays same | RSA public key thumbprint still uses mandatory members. | Thumbprint vs metadata. |
| 37 | Two certificates carry the same public key on distinct certs | May differ in `x5t#S256`; do not confuse `kid`/JWK thumbprint. | X.509 distinction. |
| 38 | JWT ID token `aud=shop-web` presented to Orders API | Reject despite valid `kid`/signature. | Cross-token confusion. |
| 39 | Access token `aud=billing-api` presented to Orders | Reject. | Audience validation. |
| 40 | Access token has valid `kid` but past `exp` | Reject. | Time validation. |
| 41 | Access token has valid `kid`, lacks `orders:read` | Deny order read request. | Scope enforcement. |
| 42 | Access token has valid claims yet order belongs to another tenant | Deny per owner/tenant. | Object authorization. |
| 43 | Client assertions A and B share `kid=key1` | AS uses the right Client registration, never another Client's key. | Client-key namespace. |
| 44 | Client assertion has valid key, wrong token endpoint `aud` | AS rejects. | Assertion claims. |
| 45 | DPoP proof has valid JWK not matching `cnf.jkt` | RS rejects. | Token-key binding. |
| 46 | DPoP proof reuses an already-seen `jti` | Reject per replay policy. | Proof replay. |
| 47 | mTLS-bound access token `cnf.x5t#S256` mismatches presented cert | Reject. | Certificate binding. |
| 48 | Outer JWE `kid` matches recipient while inner JWS signature is invalid | Reject nested JWT per profile. | Encryption/signing separation. |
| 49 | Opaque access token passed to JWT/JWKS verifier | Do not decode as JWT; use introspection per profile. | Token format separation. |
| 50 | One RS node still trusts retired `kid` past deadline | Detect and fix policy/cache on that node. | Consistent rollout. |
| 51 | Invalid JWT header has `kid` with control/newline chars | Must not inject logs; sanitize. | Telemetry safety. |
| 52 | Change `kid` in token without re-signing | Reject because protected header/signature mismatches. | Header integrity. |

### How to structure testing

1. Prepare separate **test keys**; never put production private keys in CI.
2. Mint valid tokens using a reputable JOSE library; tamper headers/signatures intentionally **only in isolated test environments**.
3. Exercise **issuing service, metadata/JWKS endpoint, cache, RP/RS validation, and Client assertion token endpoint** per profile.
4. Measure **success/failure by issuer/key version/alg**; avoid logging raw JWTs or unnormalized `kid`s as metric labels.
5. Simulate **rotation, clock skew, cache expiry, JWKS outages, regional replication, and key compromise**.
6. Run **negative cases** before, during, and after planned key overlap ends.
7. Verify **post-crypto RS authorization**, especially scope, audience, and owner/tenant data.
8. If production uses **Spring Security**, confirm via integration tests that the framework actually checks `iss`/`aud`/`typ`/scope as configured; do not treat a single decoder unit test as sufficient.

## 28. Self-practice scenarios

**Scenario A — Valid `kid`, forged signature.** A JWT carries `kid=signing-B` matching the AS JWKS, payload `sub=admin`, yet an attacker forged the signature. Will the API accept it?

**Explanation:** No. The key name merely selects public key B. The signature must have been produced by the matching private key and verified successfully; afterward, claims/audience/scope/permissions still must pass.

**Scenario B — Every issuer uses `kid=key1`.** Two OPs publish different keys both named `key1`. An RS uses a global cache `cache[kid]`. Is there a problem?

**Explanation:** Yes. `kid` only has meaning within a specific trust domain/key set. Caches must be scoped by trusted issuer and purpose; never pick another issuer's key to verify.

**Scenario C — No `kid`.** An ID token is validly signed with RS256, yet its header omits `kid`. Is it invalid by default?

**Explanation:** Not under the general JOSE spec since `kid` is optional. However, **specific profiles may mandate it**; if absent, the verifier needs a safe key-selection rule, usually accepting only when unambiguous.

**Scenario D — `kid` collision during rotation.** The AS publishes two JWKs with `kid=signing-live`, different public keys, and the same `alg`. The verifier picks the first record. What needs fixing?

**Explanation:** Key management must assign a new ID for new key material, and the verifier must never arbitrarily pick an ambiguous key by order. Cache invalidation/coordinated transition may be required if wrong tokens were already issued.

**Scenario E — KMS alias changes while JOSE ID stays the same.** Alias `current` moves from key-A to key-B, yet JWT headers continue sending `kid=A`. Why does the API return 401?

**Explanation:** Key B signed the token while verifiers load public key A for `kid=A`, causing a signature mismatch. The signing registry must map immutable KMS versions → exact `kid` → matching published public JWK.

**Scenario F — Using thumbprint as `kid`.** A team computes SHA-256 over a JWK JSON string including `alg`/`use`/`kid` and calls it an RFC 7638 thumbprint. Is that right?

**Explanation:** No. RFC 7638 requires selecting only the mandatory public JWK members and standard canonicalization/serialization. Use a standard library rather than hashing arbitrary JSON.

**Scenario G — `kid` exposed.** A developer sees `kid=signing-B` in logs and proposes rotating the signing private key because “the key ID leaked”. Is that necessary?

**Explanation:** Usually no; `kid` is inherently a public identifier. Key compromise response is only needed if evidence shows **private material** leaked or another policy was violated.

**Scenario H — Private key exposed.** A team renames `kid=A` to `kid=B` while keeping the same private key. Is the issue fixed?

**Explanation:** No. Attackers can still sign with the old private key while verifiers trust its public key. You need a new key pair, trust/cache invalidation, and handling for issued tokens.

**Scenario I — Unknown ID causes DoS.** An attacker sends one million JWTs with `kid=random-...`; the RS fetches JWKS each time. What should be done?

**Explanation:** Rate-limit/negative-cache/single-flight JWKS refreshes per trusted issuer, bound header/key IDs, and reject when no valid key exists. Never drop signature checks for availability.

**Scenario J — ID token calls Orders API.** An ID token and an access token share the same `kid` and key pair. The ID token has `aud=shop-web`. May Orders accept it?

**Explanation:** No. Orders requires an access token matching the API's token profile and audience. A valid `kid`/signature proves only the cryptographic layer, not token purpose.

**Scenario K — Client assertion uses wrong registry.** Client A sends `private_key_jwt` bearing `kid=client-1`, and the AS uses Client B's key because the `kid` matches. Why is this wrong?

**Explanation:** The AS must look up keys inside **Client A's registration** and validate assertion claims. `kid` does not globally identify a Client.

**Scenario L — DPoP proof validly signed with attacker's key.** An attacker steals a victim's DPoP-bound access token without the corresponding private key, creates another proof key with the victim's `kid` name. Can the token be used?

**Explanation:** No, when the RS enforces DPoP properly: comparing the proof's public JWK thumbprint against `cnf.jkt` from the token and verifying the request proof. Matching `kid` names do not make thumbprints match.

**Scenario M — JWE decrypted.** A client picks the right decryption key via outer `kid`, decrypts to a JWT, yet skips verifying the inner signature. Is that safe?

**Explanation:** Not when the profile requires an inner signed JWT. JWE key selection/decryption and JWS signature verification are two separate layers, followed by OIDC/OAuth claim validation.

**Scenario N — Reusing a retired `kid`.** Two years later, the AS reassigns `kid=key-2024` to another key because “no old tokens remain”. Should this be done?

**Explanation:** Discouraged. Caches/offline components/backups may still retain the old mapping; consistent governance issues a fresh `kid` for every key material version.

**Scenario O — Grant revoked while key remains in JWKS.** A user disconnects an app while their JWT access token is unexpired. Should the signing key's `kid` be removed from JWKS?

**Explanation:** No. Removing the signing key affects every token signed by it. User-level revocation needs grant/token state, denylists/introspection/TTLs per architecture.

**Scenario P — Wrong audience despite right key.** An access token carries `kid=B`, valid signature, and `aud=billing-api`. Should Orders API allow reading orders?

**Explanation:** No. Orders must verify `aud=orders-api` along with scope, expiration, issuer, token type, and object/tenant permissions.

## Key identifier implementation checklist

1. **Remember its meaning:** `kid` is a key-selection hint, not a signature, secret, user identity, or access permission.
2. **Establish the trust anchor:** trusted issuer, Client registration, and approved key sources; never expand from unverified URLs/claims.
3. **Select keys in the right namespace:** issuer, token purpose, alg/key type/use, then `kid`; no global `kid` map.
4. **Manage uniqueness:** one `kid` represents one key material version; no ambiguous collisions in the same key set, no reusing key IDs on rotation.
5. **Choose ID generation:** governed label, random opaque ID, or RFC 7638 JWK thumbprint; never derive IDs from private keys.
6. **Distinguish identifiers:** `kid`, `jti`, `client_id`, `sub`, `iss`, `aud`, `cnf.jkt`, `x5t#S256`, and KMS version serve different roles.
7. **Keep private keys secret:** publish appropriate public JWKs with zero RSA/EC private parameters or HMAC secrets in public JWKS.
8. **Pin algorithms:** header `alg` is accepted only if within the verifier's allowlist for that issuer/profile; no `none`/RS↔HS confusion.
9. **Check key usage:** `kty`, `crv`, `use`, `key_ops`, and `alg`/key size match.
10. **Prevent injection/SSRF:** never turn `kid` directly into paths/SQL/ARNs; never fetch arbitrary `jku`/`x5u`; bound input lengths.
11. **Clarify missing/duplicate/unknown `kid`:** unambiguous policy, bounded refresh, reject when no trusted key exists.
12. **Design rotation:** publish new public JWK first, sign with new key + new `kid`, retain old key verify-only for planned overlap matching TTLs.
13. **Design key compromise:** stop compromised signer, replace material, purge verifier caches/trust, revoke/reissue tokens when needed.
14. **Isolate client assertion keys:** `private_key_jwt` looks up keys in Client registration, never OP signing JWKS.
15. **Distinguish DPoP/mTLS:** `cnf.jkt` and `cnf.x5t#S256` are sender bindings, not AS `kid`.
16. **Distinguish JWE/JWS:** outer `kid` may choose recipient decryption key, inner `kid` chooses signing key; verify layers properly.
17. **Manage KMS/HSM versions:** immutable, auditable mapping; prevent alias drift from desyncing signing headers and JWKS.
18. **Configure RP/RS properly:** use JOSE library/Spring decoder enforcing trusted issuer, audience, type/profile, exp/nbf, and scope.
19. **RS still authorizes:** object owner/tenant, business rules, sender proofs, and revocation state where required by design.
20. **Operate without leaking credentials:** log normalized `kid`/alg only as needed, avoiding high-cardinality labels and raw token/secret logs.
21. **Test end-to-end:** rotation, duplicate/missing IDs, unknown ID floods, invalid signatures, key injection, multi-issuer, JWE/DPoP/mTLS, JWT/opaque distinction.
22. **Distinguish technical completion from verification:** a JWKS returning 200 or a `kid` being present does not replace real signature and claim verification.

## Key takeaways

**Key identifier (`kid`) answers “which key to use?”, not “is the token valid, trusted, or authorized?”.** In OAuth 2.0/OIDC, verifiers must start from the **trusted issuer/Client registration**, obtain the **trusted key set**, use `kid` as a hint to select the matching JWK with compatible algorithm/key type/usage, and **verify the signature or cryptographic mechanism** before trusting claims. `kid` can collide across issuers, can be omitted per JOSE profiles, and is not a secret. Never confuse it with **`jti`, `client_id`, JWK thumbprint, certificate thumbprint, KMS key version, or sender binding**. Every new key material version should receive a new `kid`; rotation needs public-key prepublication and bounded overlap, while compromise needs emergency trust/cache updates. Defend against **unknown-`kid` DoS, path/SQL/KMS injection, `jku`/`x5u` SSRF, algorithm confusion, and cross-issuer key mixing**. Even with valid `kid` and signature, the Resource Server must still check **issuer, audience, token type, expiration, scope, revocation when applicable, and per-record/tenant permissions**.

### References

- [RFC 7515 — JSON Web Signature (JWS), Key ID header](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7517 — JSON Web Key (JWK), kid and key set](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication](https://www.rfc-editor.org/rfc/rfc7523)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9207 — Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [OpenID Connect Discovery 1.0 — Provider metadata and jwks_uri](https://openid.net/specs/openid-connect-discovery-1_0.html)
- [OpenID Connect Core 1.0 — ID token validation](https://openid.net/specs/openid-connect-core-1_0.html)
- [OWASP — JSON Web Token for Java Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html)
- [OWASP — OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
- [Spring Security Reference — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
