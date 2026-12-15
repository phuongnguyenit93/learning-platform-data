# Designing JWKS and Key Rotation Workflows

## 1. Exercise Objectives

In this hands-on exercise, you will design a public key distribution system using a JSON Web Key Set (JWKS) and build an operationally safe JWT signing key rotation workflow. The exercise covers trust requirements, JWK/JWKS design, verifier configuration, caching, token issuance, planned rotation, emergency rotation, testing, and runbooks.

Use-case scenario:

- An Authorization Server issues JWT access tokens.
- Billing API and Reporting API verify tokens using public keys.
- The Authorization Server signs tokens using a protected private key.
- Resource servers fetch public keys from a JWKS endpoint over HTTPS.
- Signing keys must be rotated periodically and replaced urgently if compromised.

You will produce the following deliverables:

1. Trust relationship diagram across issuer, JWKS endpoint, and resource servers.
2. Key inventory with algorithm policy, key IDs, and lifecycle statuses.
3. JWKS document publishing only the necessary public keys.
4. JWT verification rules bound to issuer, audience, algorithm, and key ID.
5. Publish-before-use plan and overlap window for rotation.
6. Emergency revocation workflow for a compromised signing key.
7. Test matrix proving old/new tokens are handled properly and untrusted tokens are rejected.
8. Runbooks and operational metrics for monitoring rotation.

The scope is general JWT security, independent of any specific programming language or framework. Examples use RSA with `RS256` for illustration. Production systems may select another algorithm based on cryptographic policy, interoperability, and token profile.

## 2. System Context and Requirements

### 2.1. Assumed Architecture

~~~mermaid
flowchart LR
    AS["Authorization Server"] -->|"Sign JWT with private key"| T["Client receives access token"]
    AS -->|"Publish public keys"| J["HTTPS JWKS endpoint"]
    J -->|"Fetch and cache JWKS"| B["Billing API"]
    J -->|"Fetch and cache JWKS"| R["Reporting API"]
    T -->|"Access token"| B
    T -->|"Access token"| R
    B -->|"Verify signature + claims"| P1["Billing policy"]
    R -->|"Verify signature + claims"| P2["Reporting policy"]
~~~

The Authorization Server and resource servers have distinct roles:

- The Authorization Server holds the private signing key and creates signatures.
- The JWKS endpoint publishes the corresponding public keys.
- Resource servers only need public keys to verify asymmetric signatures.
- Each resource server must still check issuer, audience, timestamps, token type, and access permissions.

JWKS solves only public key distribution. It does not validate JWTs, enforce audience, or grant permissions on its own.

### 2.2. Functional Requirements

The system must:

- Issue JWT access tokens with a protected header containing `alg` and `kid`.
- Publish current and upcoming public keys via JWKS.
- Allow verifiers to identify the right key by issuer and `kid`.
- Verify signatures using an allowlisted algorithm.
- Support tokens signed by the old key during the overlap period.
- Transition to a new key without disrupting API traffic.
- Remove the old key once corresponding tokens no longer require verification.
- Provide an emergency procedure if a private key is leaked.

### 2.3. Security Requirements

- Private keys must never appear in a public JWKS.
- Each signing key has a stable, unique `kid` within the issuer's scope and is never reused.
- Keys are bound to the right issuer, algorithm, and purpose.
- Never fetch a JWKS URL from an unverified JWT.
- Never select a key globally by `kid` alone.
- Never accept a token-selected algorithm outside the allowlist.
- Never bypass signature verification when the JWKS endpoint fails.
- Never treat removing a key from JWKS as instant revocation across verifiers caching that key.

## 3. Defining Trust Boundaries

Before generating keys, explicitly document who is trusted and why.

### 3.1. Issuer Identity

Example issuer:

~~~text
https://identity.example.test
~~~

Resource servers must configure this issuer from a trust registry or governed configuration. When verifying a JWT, the `iss` claim must match the selected issuer exactly.

Do not use an unverified `iss` value to dynamically construct metadata or JWKS URLs. If supporting multiple issuers, each issuer requires a dedicated trust record containing its verified metadata/JWKS URL and policy.

### 3.2. JWKS URI

Example:

~~~text
https://identity.example.test/.well-known/jwks.json
~~~

The JWKS URI is obtained from trusted configuration or verified issuer metadata. Resource servers connect only to approved endpoints over HTTPS with TLS certificate/hostname verification.

Do not accept `jku` or `x5u` sent inside a JWT as a default trusted key source. An attacker-crafted token could point to an internal network address or attacker-controlled host, causing SSRF or key substitution.

### 3.3. Environment Separation

Development, staging, and production must have separate issuers, key sets, and trust configurations. Never share private signing keys across environments.

Example:

| Environment | Issuer | Key Namespace |
| --- | --- | --- |
| Development | https://id.dev.example.test | dev-signing-* |
| Staging | https://id.staging.example.test | staging-signing-* |
| Production | https://identity.example.test | prod-signing-* |

Production resource servers trust only approved production issuers and key sets.

## 4. Designing the Key Inventory

The key inventory is the authoritative list of keys, purposes, owners, statuses, and lifecycle schedules. JWKS is a public key publication artifact, not a substitute for an administrative inventory.

### 4.1. Fields to Manage

| Field | Meaning |
| --- | --- |
| issuer | Issuer owning the key set. |
| kid | Key ID placed in JWT headers. |
| kty | Key type, e.g., RSA or EC. |
| alg | Signing algorithm permitted for the key. |
| use/key_ops | Key purpose or permitted operations. |
| created_at | Timestamp when the key was created. |
| publish_at | Timestamp when the public key is published. |
| signing_start_at | Timestamp when signing with the key begins. |
| signing_stop_at | Timestamp when signing new tokens stops. |
| verify_until | Timestamp when verification demand for old tokens ends. |
| status | `planned`, `published`, `active_signing`, `verify_only`, `retired`, or `compromised`. |
| owner | Operations team responsible. |
| storage_reference | Reference to HSM/KMS/secret store; never store raw private keys directly in inventory. |

### 4.2. Lifecycle States

| Status | Allowed to Sign New Tokens? | Allowed to Verify Old Tokens? | Public Key Published? |
| --- | --- | --- | --- |
| planned | No | No | Not yet |
| published | Not yet | Available to warm verifiers | Yes |
| active_signing | Yes | Yes | Yes |
| verify_only | No | Yes | Yes |
| retired | No | No longer needed | No |
| compromised | Strictly no | Per emergency policy, typically must reject | Typically removed from JWKS with deny propagation |

The `verify_only` state is crucial during planned rotation: the private key is no longer used to sign new tokens, while the public key remains published to verify previously issued access tokens.

### 4.3. Never Reuse `kid`

`kid` is a key identifier, not an arbitrarily recyclable version number. Never reuse an old `kid` for new key material. If the same `kid` maps to different keys between caches and the issuer, verifiers may select the wrong key or behave inconsistently.

Assign `kid` values uniquely within an issuer's scope, optionally incorporating date/month or version codes. Never embed secrets, personal data, or sensitive internal details in `kid`.

## 5. Choosing Algorithms and Generating Key Pairs

### 5.1. RSA and `RS256` Example

In this lab, select:

~~~text
Key type: RSA
Signature algorithm: RS256
Illustrative modulus size: 3072 bits
Public exponent: 65537
~~~

A 3072-bit size is an illustrative choice under lab policy, not a universal mandate for all systems. RFC 7518 requires at least 2048-bit RSA keys for the relevant RSA JWA algorithms. Organizations must follow current cryptographic policies while balancing security, performance, and compatibility.

### 5.2. Generating a Private Key in the Lab Environment

If using OpenSSL to create RSA fixtures in an isolated exercise environment:

~~~bash
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out signing-current-private.pem
openssl pkey -in signing-current-private.pem -pubout -out signing-current-public.pem
~~~

Generate the next key via an independent key generation run with a distinct name and `kid`. Never copy the current private key to act as the next key.

The files in this example are for lab use only. Production should store private keys in an HSM, KMS, or key management system with access control, auditing, backups, and appropriate recovery procedures.

### 5.3. Private Key Protection Rules

- Only issuer components authorized to sign may access the private key.
- Resource servers do not need private signing keys.
- Never publish private keys in JWKS.
- Never commit PEMs, private JWKs, or secrets to source control.
- Never record key material in logs, traces, crash dumps, or tickets.
- Restrict private key export; prefer signing inside HSM/KMS if architecture supports it.
- Separate permissions for key creation, rotation approval, and key usage.
- Audit signing, rotation, disabling, and revocation operations.

### 5.4. One Key, One Algorithm, and One Purpose

Bind each key to a single policy-approved algorithm. Never reuse the same key arbitrarily across multiple algorithms or purposes. Signing keys and encryption keys must remain separate.

When migrating from `RS256` to `PS256` or `ES256`, generate a new key appropriate for the new algorithm with a new `kid`. Do not merely change `alg` in the header while reusing the old key without evaluating compatibility and policy.

## 6. Converting Public Keys to JWK

A JWKS is a JSON object with a `keys` member containing an array of JSON Web Keys. Each JWK represents one key. For an RSA public key, the main parameters are:

- `kty`: `RSA`.
- `n`: modulus in `Base64URLUInt` format.
- `e`: public exponent in `Base64URLUInt` format.
- `kid`: key identifier.
- `alg`: associated algorithm if policy publishes this field.
- `use`: `sig` for signatures, or `key_ops` containing `verify` per JWK rules.

Do not craft JWKs manually by slicing PEM strings or Base64-encoding whole files. Use a proven JOSE/JWK tool or library to convert public keys into standards-compliant JWKs.

### 6.1. Sample Public JWK

~~~json
{
  "kty": "RSA",
  "kid": "prod-signing-2026-11-a",
  "use": "sig",
  "alg": "RS256",
  "n": "base64url-encoded-rsa-modulus",
  "e": "AQAB"
}
~~~

The `n` value in the example is a placeholder, not a key capable of verifying signatures. `e = AQAB` is the common Base64URL representation of the integer 65537.

### 6.2. Do Not Publish Private Parameters

An RSA private JWK may contain parameters such as `d`, `p`, `q`, `dp`, `dq`, `qi`, and other CRT parameters. These fields must never appear in a public JWKS.

For EC private JWKs, never publish parameter `d`. Publish only the public components required for the key type.

Prior to publishing, run automated checks ensuring the JWKS contains no private key material.

### 6.3. `use` and `key_ops`

A JWK may use `use` to indicate purpose, e.g., `sig`, or `key_ops` to list permitted operations, e.g., `verify` for a public key. RFC 7517 recommends not using both `use` and `key_ops` simultaneously; if both appear, they must be consistent.

In the lab, choose `use = sig` on public JWKs for simplicity. If your organization uses `key_ops`, publish `verify` and omit `sign` operations on public JWKs.

### 6.4. Validating JWKs Before Publishing

Verify:

- Valid JSON with expected member types.
- `kty` compatible with the algorithm.
- `kid` unique within the key set per policy.
- `alg` on the allowlist if `alg` is published.
- `use`/`key_ops` matching the intended purpose.
- Valid RSA modulus and exponent.
- Absence of private parameters.
- No duplicate or ambiguous keys.
- Public key successfully verifies a test signature created by the corresponding private key.

## 7. Building the JWKS Document

### 7.1. JWKS with One Active Signing Key

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "prod-signing-2026-11-a",
      "use": "sig",
      "alg": "RS256",
      "n": "current-public-modulus",
      "e": "AQAB"
    }
  ]
}
~~~

### 7.2. JWKS During the Overlap Phase

When preparing rotation, publish the new public key before the issuer starts signing tokens with the new key:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "prod-signing-2026-11-a",
      "use": "sig",
      "alg": "RS256",
      "n": "old-public-modulus",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "kid": "prod-signing-2027-02-b",
      "use": "sig",
      "alg": "RS256",
      "n": "new-public-modulus",
      "e": "AQAB"
    }
  ]
}
~~~

Resource servers can verify old tokens with key A and new tokens with key B during overlap. Both public keys must belong to the same trusted issuer and follow the exact algorithm policy.

### 7.3. JWKS Is Not an Arbitrary Key Dump

Do not publish:

- Keys from other issuers.
- Test keys in production.
- Private key material.
- Keys that are no longer needed.
- Encryption keys on an endpoint dedicated to signature verification unless required by profile.
- Multiple keys sharing duplicate `kid` values that introduce ambiguity.

If an issuer supports multiple key purposes, explicitly specify consumers and key usages; never let resource servers pick arbitrary keys.

## 8. Configuring the JWKS Endpoint and Metadata

### 8.1. Stable Endpoint

Example:

~~~text
GET https://identity.example.test/.well-known/jwks.json
~~~

The endpoint must:

- Use HTTPS.
- Have a stable hostname bound to the issuer.
- Return JWKS JSON matching the schema.
- Not require user tokens to fetch public keys.
- Never expose private material.
- Have availability and capacity commensurate with verifier demand.
- Include explicit cache headers and update mechanisms.

### 8.2. Discovery Metadata

Authorization Server metadata may publish `jwks_uri`. Resource servers fetch metadata through the issuer's trust bootstrap, then verify that `issuer` in the metadata matches the configured issuer exactly.

Do not trust metadata merely because it was fetched from a URL inside a token. Issuer and metadata endpoints must come from a trust registry or an approved onboarding process.

### 8.3. HTTP Caching

The JWKS endpoint can utilize HTTP caching:

- `Cache-Control` with an appropriate `max-age`.
- `ETag` for verifiers to use conditional GET requests.
- `Last-Modified` if supported by infrastructure.
- Deterministic response body when the key set has not changed.

Example response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/jwk-set+json
Cache-Control: public, max-age=300
ETag: "jwks-version-42"
~~~

The example illustrates a 5-minute cache policy; actual numbers must reflect key distribution speed, rotation frequency, and incident response requirements.

When JWKS has not changed, the server may return `304 Not Modified` for valid conditional requests. Verifiers must update freshness per HTTP cache semantics rather than extending stale periods indefinitely.

### 8.4. Caching Does Not Replace Trust Validation

Verifiers cache JWKS fetched only from trusted issuers over HTTPS with TLS validation. Cache keys must be namespaced by verified issuer and JWKS URI, never by `kid` alone.

If a cache is corrupted, mismatches the issuer, or expires beyond stale policy, do not use cached keys to accept tokens. Emergency deny/revocation requires a mechanism that bypasses normal cache windows.

## 9. JWT Verification Flow Using JWKS

A resource server verifies a JWT in this general order:

1. The endpoint determines the expected token profile.
2. Select the issuer from trust configuration.
3. Parse the compact JWT and read the JOSE header as untrusted data.
4. Check that `alg` is in the profile's allowlist.
5. Read `kid` to select a candidate in the JWKS bound to the issuer.
6. If `kid` is not found, perform a single policy-bounded refresh.
7. Verify the JWK has compatible key type, `use`/`key_ops`, and `alg`.
8. Verify the signature using the public key.
9. After the signature is valid, check `iss`, `aud`, `exp`, `nbf`, `iat`, and profile claims.
10. Check revocation/sender binding if required by the architecture.
11. Enforce authorization by scope, tenant, resource, and action.

### 9.1. `kid` Is Only a Key Selector

`kid` does not prove the issuer and does not prove a valid signature. If `kid` is absent from the selected issuer's JWKS after an allowed refresh, reject the token. Never search for keys with the same `kid` in another issuer's JWKS.

### 9.2. Unknown-`kid` Refresh

A token with an unfamiliar `kid` could be a post-rotation token or a forged token. Verifiers may refresh JWKS per policy, but require:

- Single-flight coalescing so concurrent requests with the same `kid` do not trigger multiple refreshes.
- Rate limits on refreshes.
- Short, controlled negative caching.
- Timeouts and response size limits.
- Never fetching token-supplied URLs.
- Never falling back to arbitrary keys.

If a refresh succeeds and `kid` is still absent, reject the token. If the endpoint is unreachable and no trusted cached key exists, reject because the signature cannot be verified.

### 9.3. Verification Pseudocode

~~~text
function verifyAccessToken(token, endpointPolicy):
    issuer = endpointPolicy.trustedIssuer
    profile = endpointPolicy.tokenProfile

    header = parseUntrustedHeader(token)
    if header.alg not in profile.allowedAlgorithms:
        return REJECT

    key = jwksCache.find(
        issuer = issuer,
        kid = header.kid,
        algorithm = header.alg
    )

    if key is missing:
        refreshTrustedJwksSingleFlight(issuer)
        key = jwksCache.find(issuer, header.kid, header.alg)

    if key is missing:
        return REJECT_KEY_NOT_FOUND

    if not keyMatchesPolicy(key, profile, header.alg):
        return REJECT

    if not verifyJwsSignature(token, key, header.alg):
        return REJECT_SIGNATURE_INVALID

    claims = readVerifiedClaims(token)
    if claims.iss != issuer:
        return REJECT
    if not audienceMatches(claims.aud, endpointPolicy.expectedAudience):
        return REJECT
    if not requiredClaimsAndTimeAreValid(claims, profile):
        return REJECT

    return VERIFIED_TOKEN(claims)
~~~

This is workflow pseudocode, not the API of a specific library. Full profile checks must conform to the token standard used by the system.

## 10. Planning a Scheduled Key Rotation

Planned rotation replaces signing keys on schedule while unexpired old tokens remain valid and verifiers continue verifying legitimate tokens.

### 10.1. Publish-Before-Use Principle

Safe sequence:

~~~text
Generate key B
   |
   v
Publish public key B into JWKS
   |
   v
Wait for verifiers to refresh/cache key B
   |
   v
Issuer starts signing new tokens with private key B
   |
   v
Stop signing new tokens with private key A
   |
   v
Keep public key A in JWKS to verify old tokens
   |
   v
Tokens signed with A expire + clock skew
   |
   v
Remove public key A from JWKS and retire key
~~~

Never start signing with key B before public key B is published and given sufficient time to propagate to verifiers. Otherwise, new tokens could reach resource servers unaware of key B.

### 10.2. Rotation Phases

| Phase | Key A | Key B | JWKS |
| --- | --- | --- | --- |
| Stable | `active_signing` | `planned` | A only |
| Pre-publish | `active_signing` | `published` | A + B |
| Cutover | `verify_only` | `active_signing` | A + B |
| Overlap | `verify_only` | `active_signing` | A + B |
| Retire A | `retired` | `active_signing` | B only |

Pre-publish and overlap serve distinct purposes. Pre-publish informs verifiers of the new key before new tokens appear; overlap allows tokens signed by both old and new keys to verify.

### 10.3. Calculating the Overlap Window

The retention period for the old public key must cover every unexpired valid token signed with the old key.

A conservative planning approach:

\[
T_{overlap} \geq T_{max\_token\_lifetime}
 + T_{clock\_skew}
 + T_{distribution\_margin}
 + T_{operational\_margin}
\]

Where:

- `T_max_token_lifetime`: longest access token lifetime signed with key A.
- `T_clock_skew`: time leeway permitted by verifiers.
- `T_distribution_margin`: time needed for JWKS updates and verifier refreshes.
- `T_operational_margin`: buffer for rollouts, queues, and deployment incidents.

This is an operational estimate, not a mandatory standard formula. Measure from the time the issuer stops signing with A and the largest `exp` of tokens issued with A. Public key A may be removed only after all valid tokens using A have expired under time policy and verifiers have updated their key sets.

Hypothetical example:

| Parameter | Value |
| --- | ---: |
| Maximum access token lifetime | 15 minutes |
| Clock skew | 30 seconds |
| JWKS propagation/refresh margin | 5 minutes |
| Operational margin | 5 minutes |
| Minimum overlap planning | 25 minutes 30 seconds |

In practice, if a token issued immediately before cutover has a later-than-expected `exp`, use the observed/guaranteed maximum `exp` rather than relying solely on nominal TTL. Also factor in allowed stale caches and deployment time across all verifiers.

### 10.4. Illustrative Rotation Schedule

Suppose key A stops signing at 10:00 UTC and tokens live up to 15 minutes:

| Time | Action |
| --- | --- |
| 09:30 | Generate key B and verify public/private pair. |
| 09:35 | Publish B alongside A to JWKS. |
| 09:35–10:00 | Confirm verifiers can retrieve B via cache refresh/synthetic tests. |
| 10:00 | Issuer switches to signing new tokens with B. |
| 10:00 | Mark A as `verify_only`; stop signing new tokens with A. |
| After max `exp` of A tokens + skew and margin | Confirm no valid tokens requiring A remain. |
| After confirmation | Remove A from JWKS and retire private key per retention policy. |

Specific times are examples only. Never delete A simply because a fixed interval elapsed if actual token lifetimes or clock policies are longer.

## 11. Step-by-Step Rotation Execution

### Step 1: Inventory and Confirm Current State

Record:

- Issuer and JWKS URI.
- Currently signing `kid`.
- Algorithm and key type.
- Maximum token lifetime.
- Verifier clock skew.
- Cache TTL/stale policy.
- List of resource servers/regions requiring updates.
- Scheduled rotation date and approver.

Verify the current key is uncompromised and safe for continued use during transition.

### Step 2: Generate the New Key

Generate key pair B via an approved workflow. Assign a never-used `kid`. Store the private key in HSM/KMS/secret store. Export the public key and convert it to a JWK.

Verify public key B verifies a test signature created by private key B. Never place the private key in JWKS or review artifacts.

### Step 3: Publish the New Public Key

Update JWKS to contain both A and B. Keep key A active. Verify the response:

- Valid JSON.
- Contains both expected `kid` values.
- No private parameters.
- Correct `Content-Type`.
- Valid TLS certificate.
- Appropriate `ETag`/cache headers.

### Step 4: Distribute and Verify Verifiers

Use a synthetic token signed with B in a controlled environment or a test endpoint to confirm resource servers have retrieved public key B.

There is no need to issue real user tokens just to check key distribution. Monitor cache refreshes, unknown `kid` counts, and key lookup results in every region.

### Step 5: Switch Issuer to Key B

Change the active signing key at the issuer. Ensure new token headers contain `kid` B and the policy-compliant `alg`. Send test tokens to each resource server.

Do not change issuer, audience, algorithm, and key simultaneously unless necessary; changing one group at a time isolates faults.

### Step 6: Transition A to `verify_only`

The issuer stops signing new tokens with A. Public key A remains in JWKS so resource servers can verify unexpired old tokens.

Record the timestamp of the last token signed with A and the maximum possible `exp` issued. This anchors when A can be safely retired.

### Step 7: End Overlap

Once all tokens signed with A have expired under clock policy and margins, verify:

- No valid tokens issued with A remain.
- No client or issuer instance still signs with A.
- Verifiers have updated their JWKS.
- No rollback dependency requires keeping A.

Then remove A from JWKS and retire the private key per retention/destruction policy.

### Step 8: Post-Rotation Verification

Test:

- New tokens signed with B are accepted.
- Old tokens signed with A are handled according to remaining validity.
- Expired tokens signed with A are rejected.
- Tokens using non-existent `kid` are rejected.
- Tokens with wrong issuer/audience/algorithm are rejected.
- No private key material exists in JWKS.

## 12. Rollback During Planned Rotation

Rollback is safe only if key A has not been compromised and remains within trust policy.

If the issuer switches to B and detects an error:

1. Halt cutover if not yet complete.
2. Identify whether the fault is in issuer signing, JWKS publication, caching, or verifiers.
3. If reverting to A is necessary, verify private key A remains safe and permitted.
4. Ensure public key A is still present in the issuer's JWKS.
5. Switch issuer signing back to A with approval.
6. Keep public key B in JWKS if unexpired tokens signed with B were already issued.
7. Do not remove B until tokens signed with B expire per policy.
8. Schedule a new rotation after remediating the root cause.

Never roll back to a private key suspected of compromise. When a key is leaked, treat it as an emergency rotation, not a normal rollback.

## 13. Emergency Rotation on Private Key Compromise

Emergency rotation aims to stop a leaked key from being used to sign forged tokens. It differs from planned rotation because it prioritizes containment and may reject some valid unexpired tokens.

### 13.1. Compromise Indicators

- Private key appears in logs, repositories, or public artifacts.
- HSM/KMS audit shows anomalous signing operations.
- Unexplained tokens signed with the current `kid` appear.
- Secret store or issuer host is compromised.
- Unauthorized personnel gain access to the private key.
- Signing operations spike or originate from unfamiliar workloads.

### 13.2. Containment Procedure

1. Activate incident response and identify the affected `kid`.
2. Stop all signing operations using the compromised private key.
3. Disable or revoke the key in HSM/KMS/secret store per procedure.
4. Generate an emergency new key pair with a new `kid`.
5. Publish the new public key via authenticated JWKS.
6. Distribute an emergency deny for the compromised `kid` to all verifiers.
7. Refresh or invalidate caches via emergency mechanisms.
8. Revoke related grants/sessions/refresh tokens if the threat model requires.
9. Assess access tokens issued with the leaked key.
10. Inspect logs/audits to identify forged tokens and blast radius.
11. Monitor verifier acceptance and unknown `kid`/signature failures after containment.
12. Document timeline, decisions, and evidence.

### 13.3. Removing a Key from JWKS Is Not Immediate Revocation

Resource servers may already cache the compromised public key. If you only delete the key from JWKS, unrefreshed verifiers can continue verifying signatures forged by an attacker using the leaked private key.

Therefore, an emergency deny/invalid-key mechanism that propagates to verifiers faster than normal cache TTL is required, such as:

- `kid` denylist scoped by issuer.
- Authenticated cache invalidation/push event.
- Emergency configuration update.
- Controlled restart/reload if required by the architecture.
- Introspection or online status for flows needing rapid revocation.
- Short access token TTLs and grant/session revocation to limit exposure.

If verifiers are offline and do not receive revocation signals, you cannot claim a compromised key is immediately invalidated everywhere. Propagation must be measured and confirmed across every verifier.

### 13.4. Impact on Issued Tokens

Tokens validly signed before compromise may still be unexpired. Tokens forged by an attacker after stealing the private key can also be cryptographically valid.

An emergency deny by `kid` may reject both legitimate old tokens and newly forged tokens sharing that `kid`. This is an accepted containment trade-off that must be communicated during an incident.

With purely offline JWTs, immediate per-token revocation is hard to achieve without a denylist, introspection, or another online state mechanism. JWKS distributes public keys only; it is not a full revocation system.

## 14. Caching, Refreshing, and Consistency Across Verifiers

### 14.1. Cache by Issuer and JWKS URI

Cache keys should be bound to the verified issuer and JWKS source. Never use `kid` as the sole cache key, because multiple issuers can share the same `kid`.

### 14.2. Refreshing on Unknown `kid`

When receiving an unfamiliar `kid`:

1. Check the current JWKS cache.
2. If not found, check negative cache/rate limits.
3. Perform one controlled refresh.
4. Parse and validate the JWKS response.
5. Atomically update the cache if the response is valid.
6. Look up `kid` again.
7. If still absent, reject.

Never allow concurrent requests to trigger a flood of JWKS fetches. Use single-flight coalescing or an equivalent mechanism.

### 14.3. Do Not Overwrite Good Cache with Error Responses

If the JWKS endpoint returns HTTP 500 or malformed JSON, do not replace a valid cached key set with an empty or broken one. Retain the old cache only within approved freshness/stale policy. If policy forbids stale keys, reject when unable to verify.

### 14.4. Multi-Region Synchronization

Each region must observe:

- Fetched JWKS version/ETag.
- Cache freshness.
- Timestamp of last successful refresh.
- Currently cached Key IDs.
- Emergency deny version.
- Verifier software/configuration version.

Never mark a rotation complete merely because one region received the new key. Confirmation is required from all verifiers serving tokens.

## 15. Testing JWKS and Key Rotation

### 15.1. JWK/JWKS Schema Tests

- JWKS has a `keys` array member.
- JWKs contain `kty`, `kid`, and required public parameters.
- `kid` is unique per policy.
- `alg`/`use`/`key_ops` are compatible.
- No RSA private parameters present.
- No EC private parameter `d` present.
- Public key verifies a matching test signature.
- Malformed JWKS or duplicate `kid` rejected per policy.

### 15.2. Key Selection and Trust Tests

- JWT with current `kid` and valid signature.
- JWT with next `kid` after pre-publish.
- JWT with non-existent `kid`.
- Two issuers sharing the same `kid` with different keys.
- JWT with `alg` outside allowlist.
- JWK with unsuitable key type or `use`.
- JWT with `jku`/`x5u` pointing to an untrusted URL.
- Token issuer not matching trust configuration.

### 15.3. Planned Rotation Tests

| Test | Condition | Expected Outcome |
| --- | --- | --- |
| R-01 | JWKS has A only, token signed with A | Accept if token/claims valid. |
| R-02 | JWKS has A+B, token signed with A | Accept during overlap. |
| R-03 | JWKS has A+B, token signed with B | Accept after verifier fetches B. |
| R-04 | Issuer starts signing with B before publishing B | Test detects verifier lacks key and rotation gate blocks cutover. |
| R-05 | Token signed with A still valid after cutover | Accept during overlap unless emergency denied. |
| R-06 | Token signed with A expired | Reject. |
| R-07 | A retired from JWKS and A tokens expired | No longer needed to verify A. |
| R-08 | Token using random `kid` | Reject; refresh is rate-limited. |

### 15.4. Emergency Rotation Tests

- Compromised private key is disabled.
- Issuer stops signing with the old `kid`.
- Emergency deny reaches all verifiers.
- Verifiers with stale caches still reject the denied `kid`.
- Tokens signed with the new key are accepted after new public key distribution.
- Unexpired old tokens using the denied `kid` are rejected per containment policy.
- JWKS outage does not cause verifiers to bypass the denylist.
- Audits record approver, timestamps, and propagation status.

### 15.5. Cache and Dependency Tests

- JWKS endpoint timeout.
- JWKS returns `304 Not Modified`.
- JWKS `ETag` changes after publishing new key.
- Invalid or expired endpoint TLS certificate.
- DNS failure or redirect outside allowlist.
- Cache stale past limit.
- Two concurrent requests hitting an unknown `kid`.
- One region refreshes successfully while another fails.
- Emergency invalidation occurs while a verifier is processing a request.

### 15.6. No Private Key Leakage Tests

Check:

- Public JWKS response.
- Metadata endpoint.
- Application logs.
- Traces and metrics.
- Error reports.
- CI artifacts.
- Key store backups/exports.

No private key material or secrets may appear in public or unauthorized locations.

## 16. Operational Metrics and Alerts

Rotation must be observable as a stateful change.

### 16.1. Recommended Metrics

~~~text
jwks_refresh_total{issuer_alias, outcome}
jwks_refresh_duration_seconds
jwks_cache_events_total{issuer_alias, result}
jwt_key_lookup_total{issuer_alias, result}
jwt_key_not_found_total{issuer_alias, profile}
jwt_signature_verifications_total{issuer_alias, outcome, algorithm}
jwt_unknown_kid_refresh_limited_total{issuer_alias}
jwt_emergency_key_deny_total{issuer_alias, outcome}
~~~

Label values must be bounded. Do not place raw `kid`, raw tokens, subjects, or arbitrary issuer URLs into metric labels.

### 16.2. Required Alerts

- Increase in JWKS refresh failures.
- Key-not-found errors rising after issuer begins signing with a new key.
- Spike in invalid signatures after rotation.
- Verifiers failing to obtain the new key before the cutover deadline.
- Cache staleness exceeding policy.
- Unusual increase in rate-limited unknown-`kid` refreshes.
- Incomplete emergency deny propagation.
- Public JWKS containing unexpected keys or signs of private parameters.

### 16.3. Synthetic Verification

Issue dedicated test tokens signed with the new key, scoped to a test-endpoint audience and lacking business permissions. Send tokens to verifiers/canaries to confirm key distribution without using broadly privileged production tokens.

Never use synthetic tokens that have access to real data.

## 17. Planned Rotation Runbook

### Before Rotation

1. Confirm issuer, current key, `kid`, and algorithm.
2. Calculate maximum token lifetime, clock skew, cache freshness/staleness, and distribution margin.
3. Generate new key and verify public/private pair.
4. Assign a new, previously unused `kid`.
5. Publish the new public key to JWKS alongside the old key.
6. Check response, TLS, ETag, and cache headers.
7. Confirm all verifiers/regions have received the new key.
8. Approve cutover only after synthetic verification succeeds.

### During Rotation

1. Switch the issuer to sign with the new key.
2. Verify new tokens carry the new `kid`.
3. Verify resource servers accept new tokens.
4. Monitor invalid signatures, key-not-found errors, and JWKS refreshes.
5. Mark the old key `verify_only`.
6. Record the largest `exp` of the last token signed with the old key.

### After Rotation

1. Wait until the final expiration time plus calculated clock skew and margins.
2. Confirm no issuer instance is still signing with the old key.
3. Confirm verifiers have updated their JWKS.
4. Remove the old key from JWKS.
5. Retire the private key per policy.
6. Archive audit records and test results.

## 18. Emergency Key Compromise Runbook

1. Confirm scope of compromise and affected `kid`.
2. Stop signing with the leaked private key.
3. Disable the key in HSM/KMS or secret store.
4. Generate a new key with a new `kid`.
5. Publish the new public key and verify distribution.
6. Broadcast emergency deny for the old `kid` to all verifiers.
7. Invalidate caches or force refreshes via emergency mechanisms.
8. Revoke grants/sessions/refresh tokens per threat model.
9. Assess issued tokens and potentially accessed data.
10. Test synthetic new tokens and confirm tokens using the old `kid` are rejected.
11. Monitor propagation, signature failures, and verifier availability.
12. Record timeline, evidence, and containment decisions.

Never wait out token lifetimes to handle key compromise. Planned overlap does not apply to leaked private keys.

## 19. Phased Hands-On Exercises

Perform the following tasks in a lab environment:

### Task A: Design the Trust Model

- Identify the issuer and JWKS URI.
- Identify which audiences Billing API and Reporting API have.
- Identify which resource servers are permitted to fetch JWKS.
- Separate trust configurations for dev, staging, and production.
- Diagram signing, publishing, fetching, and verification flows.

### Task B: Build the Key Inventory

- Generate key A and key B in two independent generation runs.
- Record `kty`, `alg`, `kid`, owner, storage reference, and status.
- Define permissions for who can sign, publish, and approve rotations.
- Define triggers for planned rotation and emergency revocation.

### Task C: Build the JWKS

- Convert public key A to a JWK.
- Create a JWKS containing only A.
- Verify no private parameters are present.
- Publish on a lab HTTPS endpoint.
- Verify a test JWT signed with A.

### Task D: Simulate Planned Rotation

- Publish B alongside A.
- Confirm verifiers fetch B.
- Switch the issuer to sign with B.
- Verify tokens signed with A and B during overlap.
- Record the timestamp of the last token signed with A.
- Calculate retirement time for A from max `exp`, skew, and propagation margin.
- Remove A from JWKS once conditions are met.

### Task E: Simulate Unknown `kid`

- Send a token with a non-existent `kid`.
- Observe one controlled JWKS refresh.
- Send multiple concurrent requests with the same unfamiliar `kid`.
- Send multiple random `kid` values.
- Confirm single-flight, negative caching, and rate limiting work.
- Confirm all tokens without a matching key are rejected.

### Task F: Simulate Compromise

- Mark key A as compromised.
- Stop signing with A.
- Broadcast emergency deny for A.
- Confirm verifiers caching A still reject tokens using A.
- Distribute emergency key B or C.
- Confirm new tokens work and tokens using the compromised key are rejected.
- Document impact on unexpired old tokens.

### Task G: Verify Operations

- Check refresh, cache, key lookup, and signature verification metrics.
- Build dashboards per issuer/resource alias.
- Create alerts when a new key fails to reach verifiers before cutover.
- Run the planned rotation runbook.
- Run the emergency compromise runbook.
- Confirm logs contain neither private keys nor raw tokens.

## 20. Exercise Completion Criteria

The exercise is considered complete with evidence for all of the following conditions:

| Criterion | Evidence |
| --- | --- |
| Clear trust model | Diagram of issuer, JWKS endpoint, and resource servers. |
| Complete key inventory | Includes owner, `kid`, `alg`, status, and lifecycle schedule. |
| Protected private keys | Private keys reside in controlled key store/HSM/KMS or lab secret store; never appear in JWKS. |
| Valid JWKS | Schema-compliant JSON, valid public parameters, no private material. |
| Proper key selection | Verifier selects keys by issuer + `kid` + algorithm. |
| Proper token verification | Checks signature, `iss`, `aud`, `exp`, and token profile. |
| Publish-before-use | New key is in JWKS and received by verifiers before issuer signs new tokens. |
| Sufficient overlap | Calculations based on max `exp`, clock skew, caching/propagation, and margin. |
| Planned retirement | Old key is removed only when no valid tokens require verification. |
| Emergency containment | Compromised key is disabled and deny propagation confirmed. |
| Fail closed | Unknown `kid`, JWKS outage, or signature failure never results in ALLOW. |
| Observability | Metrics, dashboards, alerts, and runbooks exist. |
| Regression tests | Old/new tokens, wrong keys, unknown `kid`, and compromised `kid` yield expected outcomes. |

## 21. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Publishing new key after signing new tokens | Verifiers unaware of the new key reject valid tokens. | Publish-before-use and confirm propagation. |
| Deleting old key immediately after cutover | Unexpired old tokens fail verification. | Keep old public key through a clearly calculated overlap. |
| Keeping old keys indefinitely | Widens the set of accepted verification keys and complicates lifecycle control. | Set `verify_until` and retire per policy. |
| Reusing `kid` | Caches may bind `kid` to different key material. | New `kid` for every new key. |
| Publishing private keys in JWKS | Attackers can forge tokens. | Publish only public parameters and run automated checks. |
| Using one key across multiple issuers | Expands trust unexpectedly and confuses provenance. | Separate keys per issuer/trust domain. |
| Selecting keys by `kid` alone | Could pick a key from a different issuer. | Look up by issuer, `kid`, `alg`, and profile. |
| Trusting `jku`/`x5u` from tokens | SSRF or key substitution. | Use only JWKS URIs from trust configuration. |
| Skipping signature verification on JWKS timeout | Forged tokens could be accepted. | Use caches only per policy; reject if no trusted key exists. |
| Treating JWKS removal as instant revocation | Verifiers with stale caches may still accept tokens. | Emergency deny and cache invalidation/push propagation. |
| Ignoring maximum token lifetime | Retires keys too early or keeps overlap too long. | Calculate from actual maximum token `exp`. |
| Skipping multi-region testing | One region may miss a new key or deny event. | Confirm every verifier/region. |
| Sharing dev and production keys | Test credentials could be accepted in production. | Separate issuers, keys, and trust configurations. |

## 22. JWKS and Rotation Operations Checklist

Before moving the design to production, confirm:

1. **Issuer trust:** Do issuer and JWKS URI come from a verified trust registry/metadata?
2. **Transport:** Is JWKS served over HTTPS with verified TLS?
3. **Key inventory:** Does each key have an owner, `kid`, algorithm, status, and expiration schedule?
4. **Private keys:** Can only the issuer sign; do resource servers receive only public keys?
5. **JWK schema:** Are `kty`, `n`, `e` or EC parameters, `kid`, `use`/`key_ops`, and `alg` valid?
6. **No private material:** Are JWKS and logs free of `d`, `p`, `q`, `dp`, `dq`, `qi`, or EC `d`?
7. **Key binding:** Is every key bound to the right issuer, profile, and algorithm?
8. **`kid` policy:** Are new `kid` values non-reusable and unambiguous?
9. **Verifier policy:** Are `alg` allowlist, issuer, audience, `typ`, and time claims validated?
10. **Cache:** Are TTL, ETag, stale policy, namespacing, and refresh rate limits clear?
11. **Unknown `kid`:** Are refreshes single-flight/negative-cached with limits?
12. **Publish-before-use:** Is the new key published and received by verifiers before cutover?
13. **Overlap:** Is old key retention derived from max token lifetime, clock skew, and propagation margin?
14. **Retirement:** Is the old key removed only after unexpired tokens no longer need it?
15. **Rollback:** Are rollback conditions defined and restricted to uncompromised old keys?
16. **Emergency rotation:** Are signing disablement, `kid` deny, and cache invalidation/push propagation implemented?
17. **Distributed rollout:** Do all instances/regions confirm key versions and emergency denies?
18. **Observability:** Are metrics present for key lookups, JWKS refreshes, signature failures, and unknown `kid`?
19. **Testing:** Are planned rotation, unknown `kid`, cache outage, and compromise tested?
20. **Auditing:** Are approvals, timelines, signing, publishing, disabling, and retirement recorded?

## 23. Key Takeaways

- JWKS publishes public keys; private signing keys must be protected and never appear in JWKS.
- Verifiers select keys from a trusted issuer's JWKS by `kid`, algorithm, and token profile.
- `kid` is a key selector, not proof of issuer authenticity or signature validity.
- Planned rotation must publish the new public key before the issuer signs tokens with the new key.
- Keep the old public key in `verify_only` state until all tokens signed by it expire under clock policy and propagation margin.
- Overlap must be calculated from maximum token lifetime, largest `exp`, clock skew, cache/refresh propagation, and deployment margin.
- Never reuse `kid` values and never use one key arbitrarily across multiple algorithms.
- JWKS caches must have freshness/stale policies, issuer namespacing, and rate-limited refreshes.
- Deleting a key from JWKS does not immediately invalidate cached keys; emergency compromise requires deny propagation and cache invalidation.
- Offline JWTs do not provide immediate revocation unless verifiers have online state or a denylist.
- Every verifier/region must be confirmed to have received the new key and emergency denies before considering rotation complete.
- After verifying the signature, resource servers must still validate issuer, audience, timestamps, token profile, and authorization.

**Technical references:** RFC 7515 (JSON Web Signature); RFC 7517 (JSON Web Key); RFC 7518 (JSON Web Algorithms); RFC 7519 (JSON Web Token); RFC 7638 (JSON Web Key Thumbprint); RFC 8414 (OAuth 2.0 Authorization Server Metadata); RFC 8725 (JSON Web Token Best Current Practices); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens). These standards define JOSE, JWK/JWKS, algorithms, and token profiles; overlap periods, cache policies, emergency denies, and operational workflows must be determined based on token lifetimes, architecture, and system threat models.
