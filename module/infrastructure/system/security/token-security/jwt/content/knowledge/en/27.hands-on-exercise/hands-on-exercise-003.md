# Designing Token Issuance and Verification with Asymmetric Key Pairs

In a JWT model signed with asymmetric cryptography, the Authorization Server holds the private key to sign tokens; APIs/resource servers only need the corresponding public key to verify signatures. This separation allows multiple services to verify tokens without sharing a secret capable of issuing tokens. However, a valid signature only confirms integrity and signing origin under the selected key. The resource server must still validate issuer, audience, token profile, lifetime, claims, and resource access permissions.

This exercise belongs to the **Comprehensive Hands-on Exercises** chapter of the **Security – JSON Web Token (JWT)** module. The goal is to design an end-to-end issuance and verification flow—from key pair management, JWS signing, JWKS publication, and key selection via `kid`, to rotation, compromise handling, and testing. The content applies to any language, runtime, and framework; it does not depend on a specific language or framework.

## 1. Exercise Objectives and Architecture

We build a sample system comprising:

- **Authorization Server (AS):** Authenticates clients/users according to the chosen flow, evaluates token issuance policies, and signs access JWTs with a private key.
- **JWKS endpoint:** Publishes public keys so resource servers can fetch and verify signatures.
- **Resource Server (RS):** Receives bearer tokens, selects a public key from trust configuration/JWKS, verifies signatures, and validates claims.
- **Client:** Obtains access tokens and sends them to the API over HTTPS.

~~~mermaid
flowchart LR
    C["Client"] -->|"Request token"| AS["Authorization Server"]
    AS -->|"Sign JWS with private key"| T["Access JWT"]
    AS -->|"Publish public keys"| J["JWKS endpoint"]
    C -->|"Bearer access token"| API["Resource Server"]
    API -->|"Fetch/cache JWKS"| J
    API -->|"Verify signature + validate claims"| P["Authorization policy"]
    P --> R["Protected resource"]
~~~

### 1.1. Separation of Responsibilities

| Component | Holds Private Key? | Holds Public Key? | Responsibility |
| --- | --- | --- | --- |
| Authorization Server | Yes | Optionally | Issues tokens, signs tokens, manages key lifecycle |
| JWKS endpoint | No | Yes | Publishes the approved set of public keys |
| Resource Server | No | Yes/cached | Verifies signatures and claims, enforces authorization |
| Client | No | Not needed | Sends access tokens over a protected channel |
| KMS/HSM | Holds or controls non-exportable private key | Can export public key | Performs controlled signing operations |

The private key represents token-issuing authority. If every resource server held the private key, any compromised server could forge tokens trusted by the other servers. With an asymmetric model, resource servers need only the public key, so compromising a verifier does not automatically grant signing capability.

### 1.2. Target Outcomes

After this exercise, the system must demonstrate that:

1. The private key exists only at the issuer or an authorized signing KMS/HSM.
2. JWKS publishes only public keys and contains no private key material.
3. Tokens are signed using a preconfigured algorithm.
4. Resource servers select keys only from a trusted issuer/JWKS.
5. `kid` is used to select a key within the right key set, not as proof of trust.
6. Signature, `iss`, `aud`, `exp`, `nbf`, `typ`, and claims are checked according to profile.
7. Key rotation does not disrupt valid tokens, and an emergency procedure exists for key compromise.
8. Invalid signatures, wrong issuer/audience, expired tokens, and wrong keys are all rejected.

## 2. Choosing Algorithms and Key Formats

JWS supports multiple asymmetric signature algorithms. The issuer and verifier must agree on the algorithm, key type, and signature representation.

| JOSE `alg` | Key Family | Description | Notes |
| --- | --- | --- | --- |
| RS256 | RSA | RSASSA-PKCS1-v1_5 with SHA-256 | Widely compatible; requires key size meeting crypto policy |
| PS256 | RSA | RSA-PSS with SHA-256 | Requires both sides' libraries to support matching PSS parameters |
| ES256 | EC P-256 | ECDSA with SHA-256 | JWS uses raw `R \|\| S` signature, not ASN.1 DER |
| EdDSA | OKP, e.g., Ed25519 | Edwards-curve signature | Verify library and platform support for the corresponding profile |

Never choose an algorithm based on the `alg` value sent in the token. The issuer configures the signing algorithm; the verifier configures an allowlist of accepted algorithms.

### 2.1. Illustrative Lab Choice

To make the lab easy to integrate across JOSE libraries, we use **RS256** as an illustrative configuration. In real environments, PS256, ES256, or EdDSA may be chosen when libraries, cryptographic policies, and partner systems uniformly support them.

Requirements:

- Use only algorithms in the allowlist.
- Reject `none`.
- Do not mix HMAC and asymmetric signature algorithms in the same ambiguous verification configuration.
- Do not let tokens dictate arbitrary key types or algorithms.
- Do not reuse the same key pair across unrelated cryptographic purposes.

### 2.2. Generating an RSA Key Pair for the Lab Environment

A common cryptographic tool can be used to generate an RSA key. For example, with OpenSSL:

~~~bash
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out issuer-private.pem
openssl pkey -in issuer-private.pem -pubout -out issuer-public.pem
~~~

These two commands generate a private key and extract the corresponding public key. This is a lab example; production key sizes and algorithms must follow organizational cryptographic baselines, compatibility requirements, and key governance policies.

**Do not place `issuer-private.pem` into repositories, container images, CI artifacts, or shared directories.** In production, prefer KMS/HSM or a secret/key store with access control, auditing, and rotation. If using files in a lab, restrict read permissions and delete the keys upon completion.

### 2.3. Distinguishing Private Keys from Public Keys

For RSA JWK:

- Public key contains `kty`, `n`, `e`, and appropriate metadata.
- Private key additionally contains `d`, `p`, `q`, `dp`, `dq`, `qi`, and optionally `oth`.

For EC JWK:

- Public key contains `kty`, `crv`, `x`, `y`.
- Private key additionally contains `d`.

For OKP JWK:

- Public key contains `kty`, `crv`, `x`.
- Private key additionally contains `d`.

A public JWKS must contain only public components. Never publish private members such as `d`, `p`, `q`, `dp`, `dq`, `qi`, or `k` on a public endpoint.

## 3. Designing the Key Registry at the Authorization Server

The issuer needs a registry managing keys and the state of each key. It should not simply store a single "current private key" variable without metadata or transition procedures.

Illustrative logical configuration:

~~~yaml
issuer: https://identity.example
signing:
  active_key:
    kid: rsa-2026-01
    algorithm: RS256
    private_key_reference: kms://identity/signing/rsa-2026-01
  allowed_algorithms:
    - RS256
token_profile:
  type: at+jwt
  audience:
    - https://orders-api.example
  lifetime_seconds: 300
~~~

This is an illustrative configuration, not a standard schema. `private_key_reference` points to a key store/KMS; it is not the private key content itself. Only the issuer is allowed to use the key reference for signing.

### 3.1. Key Metadata

Each key should include at minimum:

- `kid`: unique identifier within the issuer's key set.
- `alg`: algorithm permitted for use with the key.
- `kty` and `crv` if applicable.
- Status: pending, active, retiring, retired, or compromised.
- Timestamps for creation, start of use, stop signing, and JWKS removal.
- Storage location of the private key or KMS/HSM reference.
- Owner, usage permissions, and audit history.

`kid` is not a secret and does not prove a token is valid. It only helps select a candidate key. The resource server must still verify the signature and claims.

### 3.2. Separating Keys by Environment and Purpose

Do not share the same key pair between:

- Development and production.
- Staging and production.
- Multiple independent issuers.
- JWT signing and unrelated encryption purposes.
- User tokens and a system with a separate trust boundary if policy requires isolation.

If a test key is leaked, the impact must not spill into production. Audience and issuer should also be separated per environment.

## 4. Publishing Public Keys via JWKS

A JWKS is a JSON Web Key Set, an object containing a `keys` array. The Authorization Server can publish public signing keys at an endpoint specified by metadata/discovery or trust configuration.

Condensed JWKS example:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "key_ops": ["verify"],
      "alg": "RS256",
      "kid": "rsa-2026-01",
      "n": "<BASE64URL_RSA_MODULUS>",
      "e": "AQAB"
    }
  ]
}
~~~

The values of `n` and `kid` are illustrative placeholders; an actual JWKS must contain the properly JWK-serialized public key modulus. Never include private parameters in a public JWKS.

### 4.1. Important JWK Fields

| Field | Meaning | Usage in Verifier |
| --- | --- | --- |
| `kty` | Key type | Must match the algorithm |
| `kid` | Key ID | Selects a candidate in the issuer's key set |
| `use` | Key usage | If present, must be `sig` for signature verification |
| `key_ops` | Permitted operations | If present, must include `verify` |
| `alg` | Algorithm bound to key | If present, must match the allowlist/profile |
| `n`, `e` | RSA public components | Used to construct the RSA public key |
| `crv`, `x`, `y` | EC public components | Used to construct the EC public key |
| `crv`, `x` | OKP public components | Used to construct the OKP public key |

Do not rely solely on `kid`. The verifier must check key type, algorithm compatibility, `use`, `key_ops`, and key parameter quality against the profile.

### 4.2. Protecting the JWKS Source

Public keys do not need to be kept secret, but the authenticity of the key distribution source is critical. If an attacker replaces the JWKS with a public key they control, the verifier might accept forged tokens signed by the corresponding private key.

- Configure the issuer and JWKS URI from a governed source.
- Use HTTPS and verify certificates.
- If using OIDC Discovery, the `issuer` field in the metadata must match the configured issuer.
- Do not fetch arbitrary `jku` or `x5u` URLs from tokens to override the key source.
- Control redirects, DNS/network egress, timeouts, and response sizes.
- Cache JWKS scoped by trusted issuer and URI.
- Audit changes to the JWKS endpoint or trust profile.

## 5. Issuing an Access JWT with the Private Key

The issuer signs a token only after authenticating the client/user and evaluating authorization issuance policies. Do not expose an arbitrary signing endpoint where callers submit any payload and receive a signature.

### 5.1. Selecting Minimum Claims

Example access token claims:

~~~json
{
  "iss": "https://identity.example",
  "sub": "demo-user-01",
  "aud": "https://orders-api.example",
  "client_id": "web-client",
  "scope": "orders:read orders:create",
  "iat": 2000000000,
  "nbf": 2000000000,
  "exp": 2000000300,
  "jti": "demo-jwt-0001"
}
~~~

This is a synthetic claims set for the lab. Fixed timestamps are suitable only when tests use a controlled clock; never use them directly as production timestamps.

Principles:

- `iss` must be the configured issuer identifier.
- `sub` must identify the subject within the issuer's namespace.
- `aud` must specify the exact granted resource server or resource set.
- `exp` should be required in time-bounded access token profiles.
- `iat` records issuance time; `nbf` is used when a not-before effective time is needed.
- `jti` can support token identification/revocation per policy.
- `scope` contains only permissions granted under the grant and policy.
- Do not put PII or unnecessary business data into the token.

A signed JWT is not an encrypted JWT. A JWS payload is readable; if content confidentiality is needed, evaluate JWE or a separate data protection mechanism.

### 5.2. Protected Header

Example JOSE Protected Header:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "rsa-2026-01"
}
~~~

`typ: at+jwt` aligns with the JWT Profile for OAuth 2.0 Access Tokens when the issuer/resource server implements RFC 9068. If using another profile, standardize the type per that profile. Do not invent an arbitrary `typ` value and assume every verifier interprets it the same way.

`kid` points to the active key. The header is included in the protected signing input; after signing, `kid` or `alg` cannot be changed while keeping the signature valid.

### 5.3. Signing Input

For JWS Compact, the signing input has the form:

~~~text
BASE64URL(UTF8(protected_header))
.
BASE64URL(payload)
~~~

The issuer uses the private key and configured algorithm to sign this exact byte sequence. The result is Base64URL-encoded into the signature segment:

~~~text
BASE64URL(protected_header).BASE64URL(payload).BASE64URL(signature)
~~~

Do not edit the JSON header or payload after generating the signature. Changing whitespace, member order, claim values, or encoding alters the signing input and invalidates the signature.

### 5.4. Issuance Pseudocode

~~~text
function issue_access_token(authenticated_principal, client, requested_scope):
    grant = authorize_token_request(
        principal = authenticated_principal,
        client = client,
        requested_scope = requested_scope
    )
    require(grant.allowed)

    key = signing_registry.active_key()
    require(key.status == "active")
    require(key.algorithm in issuer.allowed_algorithms)

    now = trusted_clock.unix_seconds()
    claims = {
        "iss": issuer.identifier,
        "sub": grant.subject,
        "aud": grant.audience,
        "client_id": client.id,
        "scope": grant.scope,
        "iat": now,
        "exp": now + grant.access_token_lifetime,
        "jti": secure_random_identifier()
    }

    header = {
        "alg": key.algorithm,
        "typ": issuer.access_token_type,
        "kid": key.kid
    }

    token = JOSE_sign(
        protected_header = header,
        payload = claims,
        private_key_reference = key.private_key_reference
    )

    audit("access_token.issued", safe_metadata_only)
    return token
~~~

The pseudocode describes the logic. `JOSE_sign` must use a maintained library/cryptographic provider or delegate signing via KMS/HSM. Do not implement signature algorithms manually using raw arithmetic operations.

## 6. Verifying an Access JWT with the Public Key

The resource server receives the bearer token and performs verification before using claims to grant permissions.

### 6.1. Verification Procedure

1. Enforce token size limits and check that the JWS Compact token has exactly three segments.
2. Parse the protected header using strict JSON; treat the header as untrusted data.
3. Determine the accepted trust profile/issuer from configuration.
4. Check that `alg` is in the configured allowlist; do not let the token choose the algorithm.
5. Use `kid` as a hint to select a candidate key from the JWKS belonging to the right issuer.
6. Check JWK `kty`, `use`, `key_ops`, `alg`, and key parameters.
7. Verify the signature over the exact signing input.
8. Only after the signature is valid, trust the claims.
9. Validate `iss`, `aud`, token type, `exp`, `nbf`, `iat`, and schema according to profile.
10. Check scopes/permissions and permissions on the resource.
11. Log an audit event with request ID and safe failure code, without logging the raw token.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant RS as Resource Server
    participant JWKS as Trusted JWKS
    C->>RS: Request + Bearer JWT
    RS->>RS: Parse header and check alg allowlist
    RS->>JWKS: Select public key by issuer + kid
    JWKS-->>RS: Public key candidate
    RS->>RS: Verify JWS signature
    RS->>RS: Validate iss, aud, typ, exp, nbf
    RS->>RS: Authorize scope and resource
    RS-->>C: Response or 401/403
~~~

### 6.2. Verification Pseudocode

~~~text
function verify_access_token(compact_token, api_profile):
    enforce_token_size_limit(compact_token)
    parts = split_preserving_empty_segments(compact_token, ".")
    require(length(parts) == 3)

    header = strict_decode_and_parse_jose_header(parts[0])
    require(header.alg in api_profile.allowed_algorithms)
    require(header.alg != "none")

    issuer_hint = read_untrusted_issuer_for_registry_lookup(parts[1])
    issuer_profile = trusted_issuer_registry.find_exact(issuer_hint)
    require(issuer_profile exists)
    require(issuer_profile is allowed_for(api_profile))

    jwks = load_cached_jwks_from_trusted_profile(issuer_profile)
    key = select_key(
        jwks,
        kid = header.kid,
        alg = header.alg,
        use = "sig",
        key_ops = "verify"
    )

    if key is missing:
        refresh_jwks_with_rate_limit(issuer_profile)
        key = select_key_from_refreshed_jwks(...)

    require(key exists)
    require(verify_jws_signature(compact_token, key, api_profile.allowed_algorithms))

    claims = parse_verified_claims_strictly(parts[1])
    require(claims.iss == issuer_profile.issuer)
    require(audience_matches(claims.aud, api_profile.audiences))
    require(token_type_matches(header.typ, api_profile.token_profile))
    require(time_claims_valid(claims, api_profile.clock_skew))
    validate_claim_schema(claims, api_profile)

    principal = map_verified_claims_to_principal(claims, issuer_profile)
    require(authorize_resource(principal, api_profile.resource_policy))
    return principal
~~~

This is language-neutral pseudocode. For an API accepting only a single issuer, the fixed issuer profile can be taken from configuration without reading an unverified `iss` to select the profile. With multiple issuers, an unverified `iss` may be used only for an exact lookup in an allowlist; after signature verification, `iss` must still be re-checked.

### 6.3. Do Not Use `kid` as Proof of Authentication

`kid` is sent by the token and is unverified. It only helps find a candidate key in the trusted key set.

- Do not use `kid` to load an arbitrary URL.
- Do not search keys globally without distinguishing issuers.
- Do not fall back to another issuer's key if signature verification fails.
- If multiple keys share a `kid` within the same key set, handle per an explicit policy; do not pick arbitrarily.
- After verification, `iss` must match the trust profile used.

### 6.4. Algorithm Confusion

A dangerous vulnerability is letting the token choose the algorithm the verifier uses, or using a public key as an HMAC secret when a token switches from an asymmetric algorithm to a MAC algorithm.

Prevention:

- Configure an algorithm allowlist at the verifier.
- Bind key types to algorithms.
- Do not mix HMAC secrets and public keys in the same uncontrolled key-selection flow.
- Reject `none` for access tokens requiring signatures.
- Do not automatically fall back to another algorithm when verification fails.

## 7. Validating Claims After a Valid Signature

A valid signature does not prove the token is meant for the current API or that the principal has permission on the resource.

| Check | Condition |
| --- | --- |
| Issuer | `iss` matches the trusted issuer exactly |
| Audience | `aud` contains a resource identifier accepted by the API |
| Token type | `typ`/profile matches the access token type required by the API |
| Expiration | `exp` is present if required by profile and the token is unexpired |
| Not Before | `nbf` is satisfied if the claim is present |
| Issued At | `iat` meets policy and is not unreasonably in the future |
| Subject | `sub` is interpreted within the issuer namespace |
| Client | Client/application is permitted per policy |
| Scope | Scopes are sufficient for the operation |
| Tenant/resource | Principal has permission on the specific object/tenant |

### 7.1. Audience Must Match the Resource Server

A token with a valid signature whose `aud` is intended for the HR API must not be automatically accepted at the Orders API. If multiple APIs trust the same issuer, each API must still validate its own audience.

### 7.2. Token Type Must Be Correct

Do not use an ID Token in place of an access token. If implementing JWT access tokens per RFC 9068, verify the profile's requirements, including `typ: at+jwt` in the JOSE header and required claims. If using another profile, explicitly document the type and validation rules in the trust configuration.

### 7.3. Resource-Level Authorization

The `orders:read` scope does not automatically allow reading every order. The Orders service must still check ownership, tenant, status, and business policy. The JWT supplies the security context; the resource owner makes the final decision on its data.

## 8. Managing Private Keys with KMS/HSM

In production, private keys should be protected by a key management system appropriate for the risk level. A KMS/HSM can allow the issuer to request signing without exporting the private key into the application.

### 8.1. Protection Principles

- Private keys do not reside in source code, container images, or logs.
- Only issuer workloads are permitted to invoke signing operations.
- Separate key administration permissions from key usage permissions where possible.
- Restrict algorithms and key purposes.
- Audit signing operations, policy changes, and rotations.
- Protect backups/recovery according to key store requirements.
- Have procedures for revocation, disabling, and compromise response.

### 8.2. A Signing Service Is Not an Arbitrary Signing Endpoint

If the issuer uses a signing service, that service must accept structured requests and verify:

- Whether the calling workload is authorized to request signing.
- Whether the issuer profile and audience are permitted.
- Whether the token lifetime is within limits.
- Whether scopes/claims are granted under policy.
- Whether the active key matches the issuer and algorithm.

Never build an API like `sign(arbitrary_payload)` for untrusted callers. If a compromised workload can request signing arbitrary claims, even a private key stored inside an HSM can be abused as a signing oracle.

### 8.3. Secret-Free Auditing

Safe to audit:

- Key ID and key version.
- Workload/service that requested signing.
- Timestamp and outcome.
- Issuer profile and token profile.
- Request/event ID.

Do not write private keys, raw tokens, secrets, or full sensitive payloads to audit logs.

## 9. Non-Disruptive Key Rotation

Normal rotation requires an overlap period between old and new public keys. Resource servers may cache JWKS, so changes at the issuer do not appear instantaneously across every verifier.

### 9.1. Rollover Process

~~~mermaid
flowchart LR
    A["Generate new key pair"] --> B["Publish new public key in JWKS"]
    B --> C["Wait for verifiers to refresh/cache key"]
    C --> D["Issuer begins signing with new private key"]
    D --> E["Keep old public key in JWKS"]
    E --> F["Old tokens expire + grace period ends"]
    F --> G["Remove old public key"]
    G --> H["Delete/retire old private key per retention policy"]
~~~

Steps:

1. Generate a new key pair and assign a new `kid`.
2. Add the new public key to the JWKS.
3. Wait long enough for resource servers to receive the new key via refresh/cache.
4. Switch the issuer to sign new tokens using the new private key.
5. Continue publishing the old public key to verify previously signed tokens.
6. Wait for old tokens to expire, plus leeway and any necessary propagation/cache margin.
7. Remove the old public key from JWKS and retire the private key per policy.

### 9.2. Calculating the Overlap Period

The retention window for the old public key must account for:

- Maximum lifetime of tokens signed with the old key.
- Clock skew/leeway permitted by resource servers.
- JWKS cache duration and refresh latency.
- Configuration rollout time across all resource servers.
- In-flight requests or queues that may still carry old tokens.

Do not remove the old public key immediately when the issuer starts signing with the new key; valid issued tokens still need to be verified during their lifetimes.

### 9.3. Unknown `kid`

When a verifier encounters a `kid` not in its cache:

1. Refresh JWKS only for the issuer identified from the trust profile.
2. Rate-limit refresh frequency and synchronize requests to avoid request storms.
3. Re-select the key from the updated JWKS.
4. If the key is still missing, reject the token.
5. Never fetch `jku`/`x5u` from the token to search for replacement keys.

### 9.4. Key Compromise Differs from Normal Rotation

If a private key is leaked:

- Disable the compromised signing key immediately per incident policy.
- Stop issuing tokens with that key.
- Switch to a new key pair.
- Remove the compromised key from the accepted key set and purge/refresh verifier caches.
- Evaluate tokens signed with the leaked key; consider introspection, denylists, session/version checks, or requiring re-authentication.
- Investigate signing operations and the scope of potentially forged tokens.

Removing a key from JWKS may not invalidate it immediately if verifiers still cache the old public key. For compromise incidents, an emergency mechanism outside normal cache timing is needed: configuring a denied key ID, purging caches, or updating the trust registry. Never keep a compromised key active merely to avoid disruption.

## 10. JWKS Caching and Availability

Resource servers typically cache JWKS to avoid calling the issuer on every request. Caching must balance performance against timely receipt of rotations/compromises.

### 10.1. Cache by Issuer and Source

Cache keys should include the issuer identifier and trusted JWKS URI. Do not cache solely by `kid`, as multiple issuers can use the same `kid`.

Items suitable for caching:

- Validated public JWKs.
- Fetch timestamp and HTTP cache metadata.
- Key fingerprint and key attributes.
- In-progress refresh state.
- Trust profile version.

### 10.2. When the JWKS Endpoint Is Unavailable

Policy must define:

- Whether to continue using trusted cached keys.
- Maximum duration for stale cache.
- When to reject tokens because new keys cannot be verified.
- How emergency compromise notifications are received.
- How to distinguish an issuer outage from a token with an unknown `kid`.

Do not use stale keys indefinitely. Nor should keys be loaded from untrusted sources simply to maintain availability.

### 10.3. Caching Does Not Replace Key Lifecycle Management

Caching speeds up verification, but does not manage private key state. The issuer must still maintain a registry of active/retiring/compromised keys and a rotation schedule. Resource servers must receive trust configuration changes through a controlled mechanism.

## 11. End-to-End Lab

Conduct the lab in an isolated environment using synthetic issuer, audience, keys, and data.

### Step 1 — Declare the Trust Profile

Choose:

~~~text
issuer   = https://identity.example
audience = https://orders-api.example
algorithm = RS256
token_type = at+jwt
key_id = rsa-2026-01
token_lifetime = 300 seconds
~~~

The resource server trusts only this issuer and audience in the lab environment.

### Step 2 — Generate the Key Pair

Generate the private/public key using a cryptographic tool or test KMS/HSM. Verify that the public key actually corresponds to the private key and record the key ID.

### Step 3 — Place the Public Key into JWKS

Convert the public key to a JWK and publish it in the test JWKS. Verify that the endpoint contains only public parameters. Ensure no private members such as `d`, `p`, `q`, `dp`, `dq`, `qi`, or `k` are present.

### Step 4 — Configure the Issuer to Sign Tokens

The issuer uses:

- Active `kid`.
- `RS256` algorithm per allowlist.
- Private key reference in the key store.
- Claims `iss`, `sub`, `aud`, `iat`, `exp`, `jti`, and minimal scope.
- Token type per profile.

### Step 5 — Issue an Access JWT

Authenticate the principal/client in the lab, apply issuance policy, and sign the JWS. Keep the token only in test memory or secret-safe output; do not write raw tokens to logs.

### Step 6 — Verify at the Resource Server

The resource server fetches JWKS via the trusted URL, selects the key by issuer and `kid`, verifies the signature, and then validates claims and access permissions.

### Step 7 — Test Rejection Cases

- Modify one byte in the payload.
- Replace the signature.
- Change `kid` to a non-existent value.
- Change `alg` to a disallowed algorithm.
- Use a token with a different audience.
- Use an expired token.
- Use a token with a different issuer.
- Send an ID Token to an endpoint that accepts only access tokens.

All must be rejected. No token must ever be accepted for the wrong audience or wrong type simply because its signature is valid.

### Step 8 — Rotation

Generate a second key pair with a new `kid`. Publish the new public key, wait for cache refresh, switch the issuer to sign with the new key, verify both old and new tokens during overlap, and then retire the old key once old tokens expire.

### Step 9 — Incident Testing

In the lab, simulate disabling or removing a key from the trust configuration. Confirm the verifier receives the change via the emergency mechanism and rejects tokens signed with the compromised key per incident policy.

## 12. Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Token signed with private key matching public key in JWKS | Valid signature; proceed to claim validation |
| Token payload modified after signing | Invalid signature |
| Token signed with a different private key | Invalid signature |
| Non-existent `kid` | Rate-limited JWKS refresh; then reject |
| Duplicate `kid` in another issuer | Do not select the other issuer's key |
| `alg` not in allowlist | Reject before verification |
| `alg: none` | Reject |
| RSA public key used as HMAC secret | Reject due to algorithm/key-type mismatch |
| JWK with `use` other than `sig` | Reject |
| JWK `key_ops` does not permit `verify` | Reject |
| JWKS contains private members | Deployment check fails; do not publish |
| Issuer not in trust registry | Reject |
| Verified `iss` does not match profile | Reject |
| Audience does not match API | Reject |
| ID Token sent as access token | Reject |
| Token expired or before `nbf` | Reject |
| Insufficient scope | 403 or rejection per API contract |
| Subject lacks permission on object | Reject |
| JWKS endpoint times out while cached key remains valid per policy | Handle according to defined stale-cache policy |
| JWKS returns wrong issuer metadata | Reject metadata |
| Normal rotation | Both new and unexpired old tokens verify during overlap |
| Old key retired after overlap | Expired old tokens are no longer accepted |
| Compromised key | Key ID blocked per incident policy; cache updated urgently |
| Private key appears in logs/artifacts | Test fails and triggers alert |

## 13. Operations and Observability

Record operational outcomes using safe metadata:

~~~json
{
  "event": "jwt.signature_verification",
  "request_id": "req-lab-0001",
  "issuer_profile": "identity-lab",
  "kid": "rsa-2026-01",
  "algorithm": "RS256",
  "result": "success",
  "duration_ms": 4
}
~~~

Do not log raw JWTs, private keys, secrets, full claims, or unnecessary personal data.

Metrics to monitor:

- Tokens signed per issuer/key version.
- Verification successes/failures by issuer and failure code.
- Unknown `kid` rate and JWKS refreshes.
- JWKS fetch latency, cache hit ratio, and stale-cache usage.
- Signing latency at KMS/HSM.
- Count of active/retiring/compromised keys.
- Key rotation propagation time to resource servers.
- Unusual spikes in signature failures.

Do not use raw tokens, subjects, or high-cardinality token references as metric labels. Use redacted logs/traces to investigate individual requests.

## 14. Common Design Mistakes

### Mistake 1 — Sharing the Private Key Across All Resource Servers

Any compromised resource server can forge tokens.

**Fix:** Private keys reside only at the issuer/KMS/HSM; verifiers receive only public keys.

### Mistake 2 — Using `kid` to Load a URL from the Token

Headers can be controlled by attackers to trigger URL fetches or substitute key sources.

**Fix:** Look up `kid` only within the JWKS bound to the trusted issuer.

### Mistake 3 — Accepting Any `alg` Supported by the Library

Verifiers can fall prey to algorithm confusion or accept weak/unsuitable algorithms.

**Fix:** Pin an algorithm allowlist and bind it to key types.

### Mistake 4 — Checking Only the Signature

A token can be validly signed yet intended for another API or already expired.

**Fix:** Validate issuer, audience, token type, timestamps, schema, scopes, and resource permissions.

### Mistake 5 — Removing the Old Public Key Too Early

Unexpired old tokens exist, but verifiers no longer have the public key to verify them.

**Fix:** Keep the old public key during an overlap long enough for maximum token lifetime, clock skew, and JWKS caching.

### Mistake 6 — Keeping a Compromised Public Key Due to Cache

Verifiers continue trusting a leaked key to avoid disruption.

**Fix:** Have an emergency deny/purge mechanism; compromise requires different handling than normal rotation.

### Mistake 7 — Publishing a Private JWK in JWKS

The endpoint inadvertently exposes token-signing authority.

**Fix:** Public JWKS must contain only public parameters; add automated tests verifying no private members exist.

### Mistake 8 — Signing Arbitrary Tokens via a Signing Service

Workloads can request signing arbitrary claims, creating a signing oracle.

**Fix:** The signing service authenticates callers and enforces token issuance policies before signing.

## 15. Production Deployment Checklist

### Issuer and Signing

- [ ] Issuer identifier is statically configured and governed.
- [ ] Private keys are kept in KMS/HSM or a controlled key store.
- [ ] Only necessary workloads have signing permissions.
- [ ] Signing algorithms are on the allowlist.
- [ ] `kid` is unique within the issuer's key set.
- [ ] Claims are minimal, audience is specific, and lifetime is reasonable.
- [ ] Signing service does not sign arbitrary payloads.
- [ ] Signing operation audits do not record tokens or key material.

### JWKS and Verifier

- [ ] JWKS publishes only public keys.
- [ ] JWKS URI comes from verified trust configuration/discovery.
- [ ] Verifier validates issuer and audience.
- [ ] `kid` selects candidates only within the right issuer's key set.
- [ ] `kty`, `use`, `key_ops`, `alg`, and key strength are validated.
- [ ] Verifier pins an algorithm allowlist and rejects `none`.
- [ ] Token type, `exp`, `nbf`, `iat`, and claims schema are validated.
- [ ] Authorization checks scopes and object-level permissions.
- [ ] Unknown `kid` refresh is rate-limited.

### Lifecycle and Operations

- [ ] Key inventory, owners, statuses, and rotation schedules exist.
- [ ] Overlap exists between old and new keys.
- [ ] JWKS cache has explicit TTL and stale policies.
- [ ] Emergency key compromise procedures exist.
- [ ] Keys/issuers/audiences are separated across environments.
- [ ] Metrics exist for signing, verification, JWKS, and rotation.
- [ ] Logs contain neither raw JWTs nor private keys.
- [ ] Test corpus covers signatures, claims, audience, rotation, and compromise.

## 16. Self-Check

| Question | Answer |
| --- | --- |
| Which component holds the private key to sign access JWTs? | The Authorization Server or an authorized signing service/KMS. |
| What type of key does a resource server need to hold? | The corresponding public key for verification. |
| Can a public key be used to generate a valid RSA signature? | No, when using a proper asymmetric signature algorithm. |
| May a public JWKS contain private member `d`? | **No.** Publish only public parameters. |
| Does `kid` prove a token is valid? | **No.** It only helps select a candidate key. |
| Should the `alg` header dictate the verifier's algorithm? | **No.** The verifier must pin an allowlist from configuration. |
| Is a valid signature sufficient to accept a token? | **No.** Issuer, audience, type, timestamps, claims, and authorization must also be checked. |
| Why keep the old public key during rotation? | To verify unexpired old tokens signed before the key switch. |
| Should a compromised key be kept during normal overlap? | **No.** An emergency disable/purge must run per incident policy. |
| Does a JWS token encrypt its payload? | **No.** Signatures protect integrity/authenticity; payloads are typically readable. |
| Does a KMS/HSM eliminate the need to enforce token-issuance policy? | **No.** KMS protects key operations; the issuer must still control who can request signing and which claims are issued. |

## 17. Takeaways

- The issuer signs with the private key; resource servers verify with the public key. Never share the private key with verifiers.
- The JWS signing input consists of the Base64URL-encoded protected header and payload; any modification after signing invalidates the signature.
- Choose algorithms from configured policy, not from the token; bind algorithms to key types and reject `none`.
- JWKS publishes only public parameters; the JWKS source must be bound to a trusted issuer.
- `kid` is a key selection hint within the right issuer's key set, not proof of authentication.
- Even after a valid signature, you must still verify `iss`, `aud`, `typ`, timestamps, schema, scopes, and resource permissions.
- Protect private keys with KMS/HSM, least privilege, auditing, and rotation procedures.
- Normal rotation requires overlap; key compromise requires emergency deny/purge and assessment of signed tokens.
- JWKS caching must have clear TTL, refresh controls, and stale policies.
- End-to-end testing includes valid tokens, invalid signatures, wrong audience/issuer/type, key rotation, and compromise.

### Standards and References

- [RFC 7515 – JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7517 – JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 7518 – JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8037 – CFRG Elliptic Curve Signatures in JOSE](https://www.rfc-editor.org/rfc/rfc8037)
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 – JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 8414 – OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [NIST SP 800-57 Part 1 – Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html)
