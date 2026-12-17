# Verifying Signatures and Permitted Algorithms

In OpenID Connect (OIDC), an ID token is proof of authentication issued by an OpenID Provider (OP) to a client. Before trusting claims such as `sub`, `email`, or `auth_time`, the client must verify the token's signature using a trusted public key and accept only algorithms configured for that issuer. Merely decoding the JWT payload or seeing `alg` in the header does not prove the token is valid.

Signature verification detects token tampering and checks that the token was signed with the key corresponding to the OP. However, a valid signature is only part of the process: the client must still verify the issuer, audience, expiration, nonce, and other OIDC conditions. This guidance applies to web applications, SPAs, mobile apps, desktop apps, and OIDC clients in general; library APIs may vary, but the verification principles do not depend on Java or any specific framework.

## 1. How Is an ID Token Signed?

An ID token is typically represented as a JSON Web Token (JWT). In the common case, the token is a signed JWS with three Base64URL-encoded parts separated by dots:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

- **Header:** contains JOSE metadata such as the signing algorithm `alg` and possibly a key ID `kid`.
- **Payload:** contains OIDC claims such as `iss`, `sub`, `aud`, `exp`, `iat`, `nonce`.
- **Signature:** the signature computed over the signing input formed from the encoded header and payload.

Example header:

```json
{
  "alg": "RS256",
  "kid": "op-signing-key-2026-01",
  "typ": "JWT"
}
```

This example only illustrates a token using RSA with SHA-256. `kid` is a hint for selecting a key from the issuer's key set; it is not proof that the key or token is trustworthy. The entire header and payload are untrusted input until the signature is verified.

For JWS, the verifier computes or checks the signature over the exact signing input according to the selected algorithm. Do not parse the JSON and re-serialize the header/payload to reconstruct the signed data, because what was signed is the raw byte sequence of the two original Base64URL segments. A reputable JOSE/JWT library should handle this.

### Signing Is Not Encryption

JWS protects integrity and authenticates the issuing source when keys are managed properly; it does not conceal the payload. Anyone holding the token can usually Base64URL-decode the header and payload to read claims. Do not put unnecessary secrets into an ID token merely because the token is signed.

OIDC also allows ID tokens to be encrypted using JSON Web Encryption (JWE). When an ID token is both signed and encrypted, it may be a nested JWT: the client decrypts the JWE layer with the appropriate key, then verifies the signature of the inner JWS. Successful decryption does not replace signature and claim verification. OP metadata and client configuration determine the signing/encryption algorithms used.

## 2. Public Key Sources: Issuer Metadata and JWKS

An OP typically publishes an OpenID Provider Configuration document at a discovery address constructed from the known issuer. The metadata contains `issuer` and `jwks_uri` fields; `jwks_uri` points to the JSON Web Key Set (JWKS) containing the public keys the OP uses for signature verification.

Abbreviated metadata example:

```json
{
  "issuer": "https://id.example.com",
  "jwks_uri": "https://id.example.com/.well-known/jwks.json",
  "id_token_signing_alg_values_supported": ["RS256", "ES256"]
}
```

Abbreviated JWKS example:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "op-signing-key-2026-01",
      "alg": "RS256",
      "n": "BASE64URL_MODULUS",
      "e": "AQAB"
    }
  ]
}
```

The key values in this example are placeholders. A public JWKS should contain only the key components needed for verification; private keys must never be published. A JWK may include `kty` (key type), `use` (intended use), `key_ops` (permitted operations), `kid` (key ID), and `alg` (algorithm bound to the key) along with public key parameters.

The client must retrieve metadata from a preconfigured issuer or one trusted via an onboarding workflow. Do not take an arbitrary issuer from an unverified token and automatically access its discovery URL. Similarly, do not use `jku` or `x5u` supplied by an unverified JWT header as a key-fetching URL. Doing so can cause SSRF or make the client verify with an attacker-controlled key.

## 3. Selecting the Right Key Using `kid` and JWK Attributes

Upon receiving an ID token, the client may read the header to inspect `kid` and `alg`, but must treat them as untrusted data. The client uses `kid` to look up candidate keys in the JWKS fetched from the trusted issuer, then verifies that the key matches the expected algorithm and verification purpose.

A secure key selection flow typically includes:

1. Determine the expected issuer from the OIDC configuration/transaction and fetch its metadata over HTTPS.
2. Fetch the JWKS from the exact `jwks_uri` in the trusted metadata; apply caching and key-update policies.
3. Read `kid` from the header if present and find the matching JWK. Do not concatenate `kid` into file paths, hostnames, or URLs.
4. Check that `kty` matches the algorithm; for example, RSA uses an RSA key, ECDSA uses an EC key with the matching curve.
5. If the JWK has `use`, its value must match signature usage (`sig`); if it has `key_ops`, the verify operation (`verify`) must be permitted.
6. If the JWK has `alg`, its value must be compatible with the client's permitted algorithm and the token header.
7. Use a JOSE library to verify the signature over the original signing input.

If `kid` is absent, the client must follow standard/library key selection rules across matching keys; do not arbitrarily pick the first key. If multiple keys match and a single verification key cannot be uniquely determined, reject the token. If `kid` is not found, the client may perform a single refresh of the JWKS from the trusted source to handle recent OP key rotation, then reject if no matching key is found.

Never accept a JWK merely because it appeared in the returned JSON. The key must come from the right issuer, the right JWKS URI, have the right type and usage, and be paired with an algorithm within the allowed policy.

## 4. Signing Algorithm Allowlist

The `alg` header only states what algorithm the token claims was used to sign it. The client must maintain its own policy specifying permitted ID token algorithms for that issuer/client. Never let the token decide which algorithm the library will accept.

Some JWS signing algorithms you may encounter:

| Algorithm Family | Example | Key Type | Notes |
|---|---|---|---|
| RSA PKCS#1 v1.5 | `RS256` | RSA key | OIDC Core requires clients to support `RS256` for baseline interoperability. |
| RSA-PSS | `PS256` | RSA key | Requires both OP and client to support matching PSS parameters. |
| ECDSA | `ES256` | EC key, matching curve (P-256 for ES256) | Choose the right curve and handle signatures per JOSE specifications. |
| HMAC | `HS256` | Shared secret | Both OP and client must hold the same secret; evaluate trust boundaries and secret management carefully. |
| Edwards-curve | `EdDSA` | Matching OKP key | Use only when supported by the library, OP, and client policy. |

The list above does not mean every OP supports every algorithm. The `id_token_signing_alg_values_supported` metadata indicates the signing algorithms the OP advertises; the client must still enforce its own allowlist along with library, platform, and client-registration constraints. OIDC Core requires clients to support `RS256`, though a deployment may restrict its active configuration to a smaller set of algorithms agreed upon by the OP and client.

### Rules for Building an Allowlist

- Accept only algorithms explicitly configured for the issuer and token type.
- Check that `alg` in the header is in the allowlist before verification; never accept `none` for ID tokens.
- Bind each algorithm to its corresponding key type; do not use an RSA public key as an HMAC secret or vice versa.
- Do not automatically downgrade to a weaker algorithm when verification fails.
- Do not enable algorithms merely because a library allows them by default; disable unneeded algorithms.
- Update the allowlist under change control when the OP updates its metadata or cryptographic policy.

## 5. Algorithm Confusion and Key Confusion Vulnerabilities

A critical vulnerability occurs when an application reads `alg` from the token and lets the verification library verify using whatever algorithm the token requests. An attacker can exploit differences between asymmetric and symmetric algorithms, or how the application supplies keys, to make forged signatures pass validation.

### Confusing RS256 with HS256

With `RS256`, the OP signs using an RSA private key and the client verifies using an RSA public key. With `HS256`, the same secret is used to create and verify the MAC. If a client accidentally treats the RSA public key as an HMAC secret when a token claims `HS256`, an attacker can compute a valid MAC using that public data in a misconfigured implementation.

The defense is to pin allowed algorithms via trusted configuration, bind algorithms to key types, disallow library auto-inference from the token, and avoid sharing a single key configuration across incompatible algorithm families.

### Accepting `alg: none`

`none` indicates an unsigned JWS. OIDC ID tokens must be signed; clients must never accept unsigned ID tokens. Explicitly reject `alg: none` even if a general-purpose library supports unsecured JWTs for other use cases.

### Trusting Keys or URLs Supplied by the Token

Do not fetch keys from arbitrary URLs in unverified headers such as `jku` or `x5u`, do not accept embedded keys supplied by the sender as trust anchors, and do not access URLs constructed from `kid`. Verification keys must be retrieved from the JWKS bound to the trusted issuer or provisioned out-of-band according to the deployment model.

## 6. Key Rotation and JWKS Caching

OPs need to rotate keys periodically or when an old key may be compromised. Clients must support key rotation without accepting forged keys and without disrupting valid verifications.

A common operational workflow:

1. The OP publishes the new public key in JWKS before starting to sign tokens with the new key.
2. The client fetches and caches the JWKS according to HTTP cache headers or a defined expiration policy.
3. The OP switches to signing with the new private key; during the transition period, the JWKS may contain both the old and new keys.
4. When the client encounters an unknown `kid`, it refreshes the JWKS from the trusted `jwks_uri` once, subject to rate limiting.
5. After tokens signed with the new key verify reliably and old tokens have expired, the OP can remove the old key per policy.

Clients should not refetch the JWKS for every single token, as that creates unnecessary load. Conversely, caching indefinitely can prevent clients from seeing new keys or cause them to keep trusting revoked keys. Balance TTL, cache headers, refresh-on-unknown-`kid` capability, and DoS rate limits.

When `kid` is unknown, perform only a single controlled refresh; do not let every token with a random `kid` trigger multiple network requests. If no matching key is found after refreshing, reject the token and log a safe error. Never bypass verification or fall back to an incompatible old key merely to avoid disruption.

## 7. Signature Verification Within the Overall ID Token Flow

Signatures must be checked in the full OIDC context. A general flow:

1. Receive the ID token from the token endpoint response or the location defined by the OIDC flow.
2. Determine the expected issuer from trusted configuration/transaction state; never take a trust anchor from an unverified token.
3. Read the header for `alg` and `kid`, then verify that the algorithm is in the allowlist.
4. Retrieve the matching public key from the issuer's JWKS, check key attributes, and verify the JWS/JWE according to the profile.
5. If the signature is invalid, the algorithm is disallowed, the key does not match, or decryption fails, reject the token.
6. After signature validation succeeds, verify that `iss` matches the expected issuer exactly.
7. Verify that `aud` contains the client ID; verify `azp` per OIDC rules when multiple audiences are present or the claim appears.
8. Verify `exp`, `iat`, `nonce`, and required flow-specific claims such as `auth_time`, `at_hash`, or `c_hash` when applicable.
9. Only after all checks succeed should `sub` and other claims be used to establish a session or map an account.

Detailed ordering between checks may be handled by an OIDC library, but unverified claims must never be used to make trust decisions. Reading an unverified header to select candidate algorithms/keys from a configured allowlist is acceptable; treating its contents as proof of authenticity is not.

### Why a Valid Signature Is Still Not Enough

A token may be validly signed by a trusted OP yet issued for another client (wrong `aud`), expired (`exp`), from an unexpected issuer (`iss`), or carrying a nonce from a different transaction. The signature only proves the token has not been altered since it was signed by the corresponding key; the remaining claims determine whether the token may be used in the current transaction.

An ID token is also not an access token. The client verifies the ID token for itself; a resource server verifies an access token against API audience and policy. Do not send an ID token to an API instead of an access token.

## 8. Safe Verification Pseudocode Example

The following pseudocode illustrates key constraints independently of any specific library or language:

```text
verify_id_token(id_token, expected_issuer, client_id, transaction):
    metadata = trusted_metadata_for(expected_issuer)
    require metadata.issuer == expected_issuer

    header = parse_jose_header_without_trusting_it(id_token)
    require header.alg in configured_id_token_algorithm_allowlist
    require header.alg != "none"

    jwks = cached_jwks(metadata.jwks_uri)
    key = select_compatible_key(
        jwks,
        kid = header.kid,
        algorithm = header.alg,
        operation = "verify"
    )

    if key is missing:
        jwks = refresh_trusted_jwks_once(metadata.jwks_uri)
        key = select_compatible_key(jwks, header.kid, header.alg, "verify")

    require key is unique and compatible
    claims = jose_library_verify_signature(id_token, key, allowed_algorithms)

    require claims.iss == expected_issuer
    require client_id in claims.aud
    validate_azp_when_required(claims, client_id)
    require claims.exp is valid
    validate_iat_and_clock_skew(claims)
    validate_nonce_if_requested(claims, transaction.nonce)
    validate_other_oidc_claims_when_required(claims, transaction)

    return claims
```

This is conceptual logic. In production implementations, use a vetted OIDC/JWT library to handle JOSE verification, JWK handling, time claims, and specification rules. Do not write custom cryptography or roll your own JWT parser without specialized justification and thorough testing.

## 9. Common Mistakes and Checklist

Mistakes to avoid:

- Merely Base64URL-decoding the payload and trusting claims without verifying the signature.
- Allowing any algorithm based on `alg` in the header.
- Accepting `alg: none` or automatically downgrading when signature verification fails.
- Confusing an RSA public key with an HMAC secret or failing to bind algorithms to key types.
- Fetching JWKS from a URL provided by an unverified token.
- Using `kid` as part of a file path or URL query without sanitization/control.
- Failing to refresh JWKS when the OP rotates keys, or hammering JWKS repeatedly on every unknown `kid`.
- Treating a valid signature as sufficient while skipping issuer, audience, expiration, and nonce checks.
- Using an ID token instead of an access token when calling APIs.

Before deploying an OIDC client to production, confirm:

1. The issuer is configured or discovered from a trusted source; `issuer` in metadata matches exactly.
2. `jwks_uri` is obtained from trusted metadata over HTTPS and cannot be overridden by a URL in the JWT header.
3. ID token signing algorithms have an explicit allowlist; `alg: none` and unsupported algorithms are rejected.
4. Algorithm and key type are compatible; JWK `kid`, `use`, `key_ops`, and `alg` are checked when present.
5. Signatures are verified over the original signing input using a trusted JOSE library.
6. JWKS is cached and has a rate-limited refresh flow when a new `kid` appears.
7. Old/new keys are handled via a rotation workflow with an overlap window.
8. After signature verification, the client validates `iss`, `aud`, `azp` when needed, `exp`, `iat`, `nonce`, and required OIDC claims.
9. Signed and encrypted ID tokens are processed in the proper order; decryption does not substitute for signature verification.
10. Tests cover invalid signatures, `alg: none`, disallowed algorithms, mismatched key types, unknown `kid`, wrong issuer, wrong audience, wrong nonce, and expired tokens.

An ID token signature is only trustworthy when algorithms are explicitly restricted and verification keys come from a trusted issuer. Combining an algorithm allowlist, proper key selection from JWKS, signature verification, and OIDC claim validation protects clients across all platforms against forged tokens, algorithm confusion, and out-of-context token reuse.
