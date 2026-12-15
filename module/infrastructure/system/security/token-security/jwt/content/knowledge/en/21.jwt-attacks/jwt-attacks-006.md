# Untrusted Embedded JWK Keys and Issuer Spoofing

> **Module:** `SECURITY_TOKEN_SECURITY_JWT` — **Security - JSON Web Token (JWT)**. **Chapter:** JWT Attacks. This article applies to all JWT verification systems, independent of programming language, platform, or framework.

## 1. Core Problem: A Valid Signature Does Not Prove a Trusted Issuer

A JWS-signed JWT can carry key or key-source information in its JOSE header. Several parameters allow embedding a public key directly, a URL to a JWK Set, or an X.509 certificate in the header. These parameters are useful in protocols with explicit trust rules, yet they become an attack vector if a verifier automatically trusts a key supplied by the token itself.

An attacker can generate their own key pair, sign a JWT with their private key, embed the corresponding public key in the header, and set the `iss` claim to a legitimate issuer trusted by the system. If the resource server extracts the public key from the header and checks only the signature, signature verification succeeds—yet it proves only that the token was signed by the private key corresponding to the attacker's chosen public key.

This is a **key trust / issuer binding** flaw: the verifier confuses "the signature matches this key" with "this key is used by a trusted issuer to sign tokens."

A digital signature provides origin authenticity only when the verifier has independent grounds to trust that the public key belongs to the right issuer. Placing the public key inside the token itself does not create that trust basis.

## 2. JOSE Parameters Related to Embedded Keys

Several JOSE header parameters frequently appear in this class of attack:

| Header parameter | Meaning | Risk if trusted directly |
| --- | --- | --- |
| `jwk` | JWK containing the key corresponding to the JWS signature | Attacker embeds their own public key in the token |
| `jku` | URL pointing to a JWK Set (JWKS) | Verifier fetches keys from an attacker-controlled server or SSRF target URL |
| `x5u` | URL pointing to an X.509 certificate or certificate chain | Verifier fetches certificates from an untrusted source, risking SSRF or key substitution |
| `x5c` | Array of Base64 DER-encoded X.509 certificates | Verifier treats a token-supplied certificate as a trust anchor without verifying chain/identity |
| `kid` | Key ID to select a key within a key set | Abused as an uncontrolled file path, query, or selector |

These values are header data provided by the token creator. Even though the header is covered by the signature, the verifier still cannot use that signature to prove the signing key is trustworthy: the attacker can create both the header and the signature using their own key.

JWS Compact Serialization places the protected header inside the token, yet "protected" only means the header is covered by the JWS signature/MAC. It does not turn header data into a trusted configuration source.

## 3. Issuer Spoofing Scenario Using an Embedded JWK

### 3.1. Conditions for Attack Success

A vulnerable implementation often follows this flow:

1. Receive the JWT from the request.
2. Read the header and find the `jwk` parameter.
3. Use the public key in `jwk` to verify the signature.
4. Because the signature validates, continue reading `iss`, `sub`, `aud`, and permissions.
5. Accept the token without checking whether the public key belongs to a trusted issuer.

The attacker can generate a key pair and token:

~~~json
{
  "alg": "RS256",
  "kid": "attacker-key",
  "jwk": {
    "kty": "RSA",
    "n": "ATTACKER_PUBLIC_MODULUS",
    "e": "AQAB"
  }
}
~~~

A forged payload may declare:

~~~json
{
  "iss": "https://issuer.example.net",
  "sub": "administrator",
  "aud": "https://api.example.net",
  "scope": "admin:all",
  "iat": 1900000000,
  "exp": 1900003600
}
~~~

The attacker signs the payload with the private key corresponding to the embedded JWK. If the verifier treats that JWK as a trusted key, the signature is mathematically valid. However, the real issuer never issued the token and does not control that private key.

The modulus and claim values in the example are illustrative placeholders, not usable keys or tokens.

### 3.2. Why Is Checking `iss` After Verification Still Insufficient If the Wrong Key Was Selected?

Suppose the verifier takes the key from `jwk` in the header, verifies the signature successfully, and then checks `iss` by string-comparing it against the expected issuer. The attacker can simply put the exact expected issuer string in the payload. The `iss` claim was also signed by the attacker with their own key; it was never attested by the real issuer.

The proper sequence requires an **independent trust anchor**:

- the issuer is configured or selected from a list of trusted issuers;
- the public key is fetched from the JWKS/metadata bound to that issuer over a trusted channel;
- the signature is verified using a key from that source;
- after the signature validates, the `iss` claim must match the expected issuer exactly;
- continue validating audience, timestamps, token type, and policy.

Never use an unverified claim as evidence to trust that same claim.

## 4. Distinguishing Signature Verification from Key-Source Verification

Two distinct questions must be answered separately:

1. **Does the signature match the public key being used?** This is a cryptographic check.
2. **Why does the verifier trust that this public key belongs to an issuer authorized to mint tokens?** This is a provenance and trust-policy check.

| Scenario | Signature | Key source | Outcome |
| --- | --- | --- | --- |
| Token signed by a key in the configured issuer's JWKS | Valid | Trusted and bound to the right issuer | May proceed to claim validation |
| Token embedding an attacker-generated JWK | Valid for the embedded key | No trust anchor | Reject |
| Token using a key fetched from an arbitrary `jku` | May be valid | Token-controlled URL | Reject or do not fetch per policy |
| Token using a self-signed `x5c` certificate | May be valid | No trust chain / issuer binding | Reject |
| Token using a valid key, yet `iss` mismatches expected issuer | Valid | Key has trusted origin, wrong context | Reject |

A JWK thumbprint can stably identify a key, yet a thumbprint by itself does not prove who owns the key or which issuer is permitted to use it. Trust must come from configuration, metadata, a certificate path, or an independently verified binding mechanism.

## 5. Safe Handling of the `jwk` Header

### 5.1. Never Use Embedded JWKs as Default Issuer Keys

For access tokens or ID Tokens expected to be issued by a specific issuer, the verifier should obtain verification keys from the trusted source configured for that issuer. Never replace the key source with the `jwk` parameter inside the token.

Generally appropriate policy:

- reject the `jwk` header if the token profile does not allow it;
- never treat an embedded key as a trust anchor merely because signature verification passes;
- if a profile permits embedded JWKs, require an independent binding rule proving the key belongs to the right subject or purpose;
- never infer an issuer from an embedded public key;
- never accept private key material inside an externally received JWK.

A public key JWK may contain fields such as `kty`, `n`/`e`, or `crv`/`x`/`y`. If a JWK contains private components like `d`, `p`, `q`, `dp`, `dq`, `qi`, or `k` for symmetric keys, the verifier must not accept it as a normal public key. Such data can leak secrets or cause library confusion.

### 5.2. A Signed Header Does Not Equal a Trustworthy Header

An attacker can sign a header containing a JWK using the matching private key. Therefore:

- verifying the signature before using claims is mandatory;
- yet using the key inside the header to verify the signature itself still does not prove the issuer;
- the header must be interpreted under a pre-known profile and policy;
- never let the header choose the trust source, algorithm, or token type.

The header is an input for selecting processing behavior within a preconfigured option set. It is not where a token declares the verifier's trust policy.

## 6. Handling `jku`: Token-Supplied JWKS URLs

### 6.1. Key Substitution Risk

`jku` is a URL to a resource containing a JWK Set. If the verifier automatically fetches this URL from the JWT header, an attacker can point it to an attacker-controlled JWKS containing the public key matching a forged signature.

Example header:

~~~json
{
  "alg": "RS256",
  "kid": "attacker-key",
  "jku": "https://attacker.example/keys.json"
}
~~~

If the server downloads the JWKS from that URL and uses its key to verify the token, the attacker controls both the token and the key source.

HTTPS protects only the connection to the specified hostname. It does not prove that hostname belongs to the issuer trusted by the system.

### 6.2. SSRF and Internal Resource Access

If the `jku` URL is fetched server-side, an attacker can try pointing it to:

- loopback or private IP addresses;
- cloud metadata endpoints;
- non-public internal services;
- administrative ports or services speaking other protocols;
- hostnames controlled via DNS or altered through redirects.

This is a Server-Side Request Forgery (SSRF) surface. Even if the response is not a valid JWKS, the outbound request itself can probe internal networks, reach metadata, or exhaust resources.

### 6.3. Safe Policy

For standard issuer-signed JWTs:

1. Never fetch arbitrary token-supplied `jku` values.
2. Configure issuers and JWKS URIs outside the token.
3. If using OIDC Discovery, start from a registered/trusted issuer; fetch metadata over HTTPS and verify that the `issuer` field matches exactly.
4. Use only the `jwks_uri` obtained from trusted metadata or managed configuration.
5. Enforce egress allowlists, timeouts, response-size caps, and redirect policies.
6. Cache JWKS keyed by verified issuer; never mix keys across issuers.
7. Never let token headers alter the configured trust source.

Do not attempt to "make it safe" by blocking only private URLs while still fetching arbitrary public URLs from headers. An attacker can still control a public hostname and serve their own keys.

## 7. Handling `x5u` and `x5c`

### 7.1. `x5u`: Certificate URL from the Token

`x5u` points to a resource containing an X.509 certificate or certificate chain. If the verifier fetches this URL freely, the same risks as `jku` arise:

- key substitution via attacker-controlled certificates;
- SSRF;
- redirects to internal addresses;
- oversized or slow responses causing DoS;
- cache and DNS discrepancies across nodes.

Never treat `x5u` inside a token as an automatic trust source. If a profile requires certificate URLs, enforce source allowlists, TLS validation, redirect/egress controls, and independent certificate validation rules.

### 7.2. `x5c`: Embedded Certificate Chain

`x5c` contains an array of Base64 DER-encoded X.509 certificates. The mere presence of a certificate in the token does not make it trustworthy.

The verifier must perform appropriate certificate path validation:

- build and validate the chain up to a configured trust anchor;
- check validity periods;
- check key usage and extended key usage for signing suitability;
- enforce permitted algorithms and key lengths;
- verify Subject/SAN identity under issuer-binding rules;
- check revocation if required by policy;
- cap certificate count, size, and chain depth;
- never treat a leaf certificate or self-signed certificate as a trusted root.

Even a certificate chain valid under a public CA does not automatically prove that organization is an authorized JWT issuer for the system. Map certificate/issuer identities to the application's trust policy.

### 7.3. Do Not Confuse a Valid Certificate with a Valid Issuer

PKI verifies the relationship between a certificate and a CA. The application must also verify whether the organization/subject in the certificate is authorized to issue this token type for that audience.

For instance, a valid TLS certificate for a company hostname is not automatically an authorized signing certificate for access tokens. Key usage, EKU, identity, issuer mapping, and token profile must all align.

## 8. `kid` Is a Selector, Not a Trust Source

`kid` is typically used to select one JWK inside an existing JWKS. It does not prove a key belongs to the issuer and must not be interpreted as a path or command.

Dangerous mistakes:

- concatenating `kid` directly into a file path;
- using `kid` as an SQL fragment or table name;
- using `kid` to construct a key-fetch URL;
- searching across all issuers without namespacing;
- accepting multiple keys with the same `kid` without a unique-selection rule;
- falling back to embedded `jwk` or `jku` when a key is not found.

Safe policy:

- bound the length and character set of `kid`;
- look up inside the JWKS bound to the resolved issuer;
- require a unique key match per policy;
- cache by issuer/key ID and compatible algorithm;
- never treat `kid` as code, a path, or a URL;
- when a key is missing, refresh JWKS from the configured source under rate limits;
- if still missing, reject the token.

Never try every key across every issuer until one verifies the signature. That approach causes issuer confusion and risks accepting tokens in the wrong trust domain.

## 9. Issuer Binding and Anti-Issuer-Confusion

### 9.1. `iss` Is Unverified Before Signature Verification

The `iss` claim resides in the payload. Prior to signature verification, it is untrusted data controlled by the token creator.

A multi-issuer system may need to read unverified `iss` to select a candidate configuration. When doing so:

- use that value solely to look up in a configured issuer allowlist;
- never construct discovery URLs dynamically from an arbitrary issuer;
- never fetch metadata/JWKS from unapproved hosts;
- after signature verification, verify `iss` matches the selected issuer exactly;
- namespace caches, key sets, and policies by issuer;
- validate audience and token type corresponding to that issuer.

Never use an unverified `iss` to decide to "trust a new issuer" or dynamically register trust.

### 9.2. Avoiding Cross-Issuer Key Confusion

If two issuers share the same `kid`, that does not mean Issuer A's key can verify Issuer B's tokens. Every key lookup must be issuer-namespaced.

Additionally, distinguish among:

- the issuer of an ID Token;
- the issuer of an access token;
- the issuer of a JWT client assertion;
- the issuer of a DPoP proof or internal token.

These token types may share the JWT format yet have distinct trust models and validation rules. Use separate token profiles, enforce `typ`/audience, and avoid reusing an overly broad validator across all JWT types.

### 9.3. Audience Does Not Replace Issuer Binding

`aud` identifies the intended recipient. A token with the right audience whose signature was verified with an attacker-chosen key remains untrusted. Conversely, a signature using the right issuer's key with the wrong audience must also be rejected.

Issuer, key source, audience, algorithm, and token profile are independent requirements that must all succeed.

## 10. Secure Verification Key Selection Workflow

A typical workflow for an issuer-signed access token:

1. Identify which token type and trusted issuer set the endpoint expects.
2. Check size limits and Compact Serialization structure.
3. Parse the protected header as untrusted data.
4. Check that `alg` belongs to the token profile's fixed allowlist.
5. Select the candidate issuer solely from configuration/allowlist; never blindly trust `iss` or header URLs.
6. Retrieve the JWKS from the configured source for that issuer.
7. Select the key by `kid` inside that exact JWKS; validate key type, `use`, `key_ops`, `alg`, curve, and size.
8. Verify the signature with the trusted key.
9. After verification, validate exact `iss`, `aud`, `exp`, `nbf`, `iat`, token type, and required claims.
10. Only then use subject, scope, roles, or tenant for authorization.

If the header includes `jwk`, `jku`, or `x5u` disallowed by the token profile, reject or ignore per the defined profile; never use them to replace the trusted key source. If the profile uses `x5c`, verify the certificate path and issuer mapping per policy.

## 11. Validating JWKs Retrieved from a Trusted JWKS

Even a JWKS coming from a configured endpoint requires structural and policy validation. Not every key in a JWKS is permitted to verify every JWT type.

| Property | What to verify |
| --- | --- |
| `kty` | Key type matches permitted algorithms |
| `kid` | Valid selector, unambiguous within the issuer/key set |
| `use` | If present, purpose is `sig` for signatures |
| `key_ops` | If present, operations allow `verify` |
| `alg` | If present, matches configured algorithm |
| `crv` | Curve belongs to allowlist when using EC/OKP |
| Key size | RSA modulus or key parameters meet policy thresholds |
| Public/private material | Public JWKS contains no private components |
| Key status | Not revoked or excluded per metadata/policy |
| Issuer namespace | Key belongs to the exact issuer and token profile |

Never choose the algorithm solely from the token-supplied `alg` header. The server must define the allowlist first, then verify that the key matches that algorithm. Avoid algorithm confusion such as using RSA public key bytes as an HMAC secret or accepting `none` in a secure token profile.

An RFC 7638 JWK thumbprint is useful for comparing/identifying keys, yet a thumbprint does not by itself verify issuance authority. It is meaningful only when checked against an independently trusted binding or registry.

## 12. Key Rotation and JWKS Caching

Key rotation is routine operation. Verifiers must support multiple valid keys during transition windows without broadening trust sources.

A secure process:

- the issuer publishes the new key in the trusted JWKS before signing with it;
- the verifier fetches and caches the JWKS keyed by issuer;
- new tokens carry the new key's `kid`;
- during overlap, the JWKS can contain both old and new keys;
- after older tokens expire and grace windows close, the issuer removes the old key;
- the verifier updates caches according to TTL and controlled refresh mechanics.

When encountering an unknown `kid`:

1. Never fall back to `jwk` or `jku` inside the token.
2. Refresh the JWKS from the configured URI once under rate-limit/single-flight controls.
3. Re-check `kid` against the refreshed key set.
4. If still absent, reject the token.
5. Record metrics/reason codes without logging intact tokens.

If an attacker sends thousands of tokens with random `kid` values, the verifier must not fetch JWKS per request. Use short negative caching, rate-limited refreshes, timeouts, and stampede protection for the JWKS endpoint.

## 13. When Embedded JWKs Are Permitted: DPoP and Bound Profiles

Do not turn "never have a JWK in the header" into a blanket rule for every JWT. Some protocols intentionally place a client public JWK inside a proof JWT to identify the key for which the client is proving possession.

Example: DPoP (RFC 9449):

- The DPoP proof carries a `jwk` header containing the client's public key.
- The proof is signed with the corresponding private key.
- The resource server verifies the proof signature with that public key.
- The DPoP-bound access token carries a `cnf` claim containing the thumbprint `jkt` of the public key bound by the authorization server.
- The resource server verifies that the proof JWK's thumbprint matches the binding in the access token.
- It then checks `htm`, `htu`, `iat`, `jti`, `nonce` if required, and `ath` per DPoP rules.

In this case, the embedded JWK is not used to prove the issuer of the access token. It is the client key proving possession; trust binding comes from the already verified access token and DPoP rules.

Similarly, a message-signing protocol may permit embedded key material if an independent registry, certificate chain, thumbprint pinning, or binding validates it. Follow the exact profile; never apply DPoP exceptions to ordinary JWT access tokens.

## 14. Pseudocode for Issuer-Signed JWT Verification

~~~text
function verifyIssuerJwt(token, endpointPolicy):
    require token.length <= endpointPolicy.maxTokenLength

    parts = splitPreservingEmptySegments(token, ".")
    require parts.count == 3

    header = parseProtectedHeader(parts[0])

    require header.alg in endpointPolicy.allowedAlgorithms
    require header.alg != "none"

    # Never use token-supplied keys or URLs as a trust source.
    require header.jwk is absent or endpointPolicy.explicitlyAllowsEmbeddedJwk == true
    require header.jku is absent or endpointPolicy.explicitlyAllowsJku == true
    require header.x5u is absent or endpointPolicy.explicitlyAllowsX5u == true

    unverifiedClaims = parseClaimsForCandidateSelection(parts[1])
    candidateIssuer = endpointPolicy.trustedIssuers.lookupExact(
        unverifiedClaims.iss
    )
    require candidateIssuer exists

    trustedJwks = jwksProvider.loadFromConfiguredSource(candidateIssuer)
    key = selectUniqueKey(
        trustedJwks,
        kid = header.kid,
        algorithm = header.alg
    )

    require key satisfiesKeyPolicy(key, candidateIssuer, endpointPolicy)
    require verifyJwsSignature(parts, key, header.alg)

    claims = parseVerifiedClaims(parts[1])
    require claims.iss == candidateIssuer.issuer
    require expectedAudience(endpointPolicy) in claims.aud
    require claims.exp is valid and not expired
    require claims satisfyTokenProfile(endpointPolicy)

    return VERIFIED_TOKEN(claims)
~~~

This pseudocode illustrates a typical issuer-signed flow. In practice, avoid parsing and trusting the payload before verification; if reading unverified `iss` to select a candidate issuer, restrict lookup to a static allowlist and still verify the signature using that issuer's key set before trusting any claim. For multi-issuer profiles, prefer routing endpoints or transactions to known issuers rather than arbitrary issuer discovery.

## 15. Correct Trust Chain Diagram

~~~mermaid
flowchart TD
    A["Receive JWT"] --> B["Parse header/payload as untrusted data"]
    B --> C["Select issuer from config/allowlist"]
    C --> D["Retrieve metadata/JWKS from trusted source"]
    D --> E["Select key in JWKS by kid and policy"]
    E --> F["Verify signature"]
    F --> G{"Signature valid?"}
    G -- "No" --> X["Reject"]
    G -- "Yes" --> H["Validate iss, aud, exp, nbf, typ"]
    H --> I{"Claims and profile valid?"}
    I -- "No" --> X
    I -- "Yes" --> J["Authorize by scope/resource"]
    
    K["Token-supplied jwk/jku/x5u"] -. "Do not auto-trust / do not fetch" .-> X
~~~

The trust chain starts from issuer configuration and a verified key source. The header merely helps pick a key within that trusted set; it must never establish a new trust source.

## 16. Responding When Tokens with Suspicious Embedded Keys Are Detected

If a system previously accepted header-embedded keys as trust anchors:

1. Identify affected verifier versions and endpoints.
2. Search logs for reason codes or telemetry involving `jwk`, `jku`, `x5u`, `x5c` headers and the key sources used.
3. Never log or retain intact tokens if they carry sensitive credentials; use protected fingerprints for investigation.
4. Update verifiers to accept keys solely from configured issuer key sets.
5. Evaluate revoking related sessions/grants and access tokens.
6. Rotate issuer keys if real private keys might have been compromised.
7. Audit accepted requests backed by tokens with anomalous key sources.
8. Add regression tests for forged issuers, key substitution, and SSRF.
9. Restrict egress if verifiers could fetch URLs from token headers.
10. Monitor `unknown_kid`, `untrusted_key_source`, and JWKS refresh counts.

Do not merely purge cached tokens and ignore requests/side effects that already occurred. If an attacker used forged tokens to perform operations, remediate at the business layer and audit.

## 17. Security Testing

| Test case | Expected outcome |
| --- | --- |
| JWT signed by attacker key, embedding `jwk`, `iss` set to trusted issuer | Reject |
| JWT validly signed with a key in the configured issuer's JWKS | Proceed to claim checks |
| `jku` pointing to an attacker host | Do not fetch; reject if forbidden by profile |
| `jku` pointing to loopback/private/cloud metadata | No outbound request to target |
| `x5u` pointing to an unauthorized URL | Do not fetch |
| `x5c` containing an untrusted self-signed certificate | Reject |
| `x5c` valid chain whose identity does not map to the issuer | Reject |
| `kid` containing path traversal or excessive length | No file/path access; reject |
| Two issuers sharing the same `kid` | Namespaced lookup, no cross-key usage |
| Unknown `iss` | No arbitrary discovery/fetch; reject |
| Header `alg` outside allowlist | Reject before verification |
| JWK containing private key material | Reject per public-key policy |
| JWKS with key having incompatible `use`/`key_ops` | Key not selected |
| Continuous random `kid` values | No JWKS fetch storm |
| Old/new rotation keys during overlap | Accept only keys published under policy |
| DPoP proof with valid `jwk` and matching token `cnf.jkt` | Verify per DPoP profile |
| DPoP proof with attacker JWK mismatching token `cnf.jkt` | Reject |
| DPoP proof with wrong `htm`/`htu`/`ath` | Reject |

Test both the parser and the outbound HTTP client with fuzzing, redirects, simulated DNS rebinding, oversized responses, timeouts, and anomalous `kid` values. Confirm invalid tokens never cause the system to fetch untrusted URLs or consume unbounded resources.

## 18. Implementation Checklist

**Trust source and issuer:**

- [ ] Issuers are configured or reside in a trusted allowlist.
- [ ] Unverified `iss` or arbitrary discovery URLs are never auto-trusted.
- [ ] JWKS URIs come from trusted configuration/metadata.
- [ ] Caches and key lookups are namespaced by issuer.
- [ ] After verification, `iss` must match the expected issuer exactly.

**JOSE header and JWK:**

- [ ] Embedded `jwk` is never used as an issuer trust anchor.
- [ ] Token-supplied `jku`/`x5u` are never fetched arbitrarily.
- [ ] `x5c` undergoes certificate path, key usage, and issuer-mapping checks.
- [ ] `kid` is solely a selector within a trusted key set, never an arbitrary path/URL/query.
- [ ] `alg`, `kty`, `use`, `key_ops`, `crv`, and key size satisfy policy.
- [ ] Private key material is rejected in public JWKs.

**JWT verification:**

- [ ] Algorithms are allowlisted per token profile.
- [ ] Signatures are verified with keys from trusted sources.
- [ ] `aud`, `exp`, `nbf`, `iat`, `typ`, and required claims are validated.
- [ ] Validation policies are separated across ID Tokens, access tokens, assertions, and proofs.

**Operations:**

- [ ] JWKS fetches enforce timeouts, response-size limits, and redirect/egress policies.
- [ ] Unknown `kid` does not trigger refresh storms.
- [ ] Rotation supports controlled key overlap.
- [ ] Metrics track untrusted key sources and verification errors.
- [ ] Tests cover forged issuers, key substitution, SSRF, and cross-issuer confusion.
- [ ] Exceptions like DPoP embedded JWKs enforce independent binding per RFC.

## 19. References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JOSE header parameters `jwk`, `jku`, `x5u`, `x5c`, and `kid`.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS structure and key properties.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms and key requirements.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `aud`, `exp`, `iat` claims and JWT structure.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): computing thumbprints to identify JWKs; thumbprints do not create trust on their own.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): validating issuer, audience, algorithms, and distinguishing token profiles.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP's use of `jwk` in proofs bound via `cnf.jkt`.
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): certificate path and PKI verification.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): issuer metadata and `jwks_uri` in OIDC trust configuration.
- [OWASP Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): outbound request and SSRF controls.

**Remember:** A JWK inside a header may describe a key, yet it does not prove that the key belongs to the issuer. Verifiers must obtain trust anchors from verified configuration or metadata, pick keys inside the issuer-bound JWKS, validate algorithms and claims, and only then trust the token. Never fetch arbitrary `jku`/`x5u`, never trust `x5c` without chain validation, and accept embedded JWKs only in profiles with independent bindings such as DPoP.
