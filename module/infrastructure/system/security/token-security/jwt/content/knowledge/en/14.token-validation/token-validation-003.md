# Reading Untrusted Headers Only for Controlled Key Selection Rules

## 1. JWT Headers Guide Verification Selection—They Do Not Create Trust

In a JWT, the JOSE header describes how the token is protected and may include information helping the recipient locate the right key. For example, a JWS may carry **alg: RS256** and **kid: signing-key-2026-01**. The verifier needs to read those values to know which algorithm the token declares and which key in the known key set it points to.

However, the header resides inside the token supplied by the sender. An attacker can craft a JWT string with any header, including algorithm names, key IDs, URLs, certificates, or token types. Therefore, before the signature or encryption protection is verified, the header is **untrusted data**.

The key principle of this lesson:

> **Read the header only to match against policy and select a key candidate within a preconfigured trust boundary. Do not let the header create policy, establish trust sources, expand access, or determine identity.**

This draws a boundary between two distinct actions:

- **Selecting a verification candidate:** using strictly parsed header fields, such as alg and kid, to locate an appropriate key within a pre-trusted key set.
- **Verifying the token:** using the selected key to check the JWS signature or perform JWE cryptographic operations, then validating issuer, audience, time, token type, and other conditions.

Finding a key by kid does not prove the token was created by the key owner. Seeing a valid alg in the header does not prove the signature is valid. Only when cryptographic verification succeeds and the entire token contract is validated may claims be used as trusted data.

This content applies to JWT/JOSE security in general, independent of programming language, framework, or authentication library.

## 2. Position of the Header in the Verification Flow

For a signed JWT in JWS Compact form, the three parts typically take the form:

~~~text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
~~~

The protected header is Base64URL-encoded for transport in the Compact string. Decoding it only makes the JSON readable; the signature has not yet been verified, so every field could still be arbitrarily crafted by the sender.

High-level processing flow:

~~~mermaid
flowchart TD
    A["Receive untrusted JWT"] --> B["Select policy by endpoint and trusted context"]
    B --> C["Check limits and parse protected header"]
    C --> D{"Header syntactically and type-valid?"}
    D -- "No" --> X["Reject"]
    D -- "Yes" --> E["Match alg against policy allowlist"]
    E --> F{"Algorithm allowed?"}
    F -- "No" --> X
    F -- "Yes" --> G["Use kid/metadata as hint to select key in trusted store"]
    G --> H{"Exactly one valid key candidate?"}
    H -- "No" --> X
    H -- "Yes" --> I["Verify signature or process cryptography per profile"]
    I --> J{"Cryptographic proof valid?"}
    J -- "No" --> X
    J -- "Yes" --> K["Verify issuer, audience, time, token type, and claims"]
    K --> L{"Entire policy satisfied?"}
    L -- "No" --> X
    L -- "Yes" --> M["Build verified token context"]
~~~

**The policy must exist prior to reading the header.** For example, the invoices endpoint is already configured to accept only access tokens issued by a specific issuer, using RS256, with signing keys fetched from a JWKS pinned to that issuer. The header only helps check whether the token matches the policy and which key in the JWKS should be tried.

Never work in reverse by reading the header first to decide which issuer to trust, which algorithms to allow, or where to fetch keys from.

## 3. Establish Trust Policy Before Parsing

Before accepting tokens, the verifier needs a trusted configuration. A policy may include:

| Component | Rule to establish in advance |
| --- | --- |
| Ingestion point | Which endpoint or request type is permitted to receive which JWT type |
| Issuer | Exact trusted issuer and how the issuer is bound to a key store |
| Algorithm | Algorithm allowlist per profile; distinguish signature algorithms from encryption algorithms |
| Key source | Configured JWKS or key store bound to the issuer; symmetric secret source if HMAC is used |
| Key conditions | Accepted key type, usage, size, curve, or key algorithm |
| Header | Required, optional, and forbidden fields, plus supported typ/crit values |
| Lookup | Handling of missing, unfound, or duplicate kid; candidate count limits |
| Key refresh | Cache, expiration, refreshing on new keys, and refresh rate limiting |
| Claims | Audience, time, token type, and required claims |

Example illustrative policy for an API accepting only JWS access tokens:

~~~yaml
trustedTokenProfile:
  issuer: https://identity.example.org/
  expectedAudience: https://api.example.org/invoices
  tokenType: at+jwt
  serialization: JWS-Compact
  allowedAlgorithms:
    - RS256
  trustedKeySet:
    source: configured-issuer-jwks
    issuerBinding: https://identity.example.org/
    refreshOnUnknownKid: true
    minimumRefreshIntervalSeconds: 60
  keySelection:
    requireCompatibleKeyType: true
    requireSignatureUseWhenPresent: true
    requireVerifyOperationWhenPresent: true
    rejectAmbiguousCandidates: true
    maxCandidates: 2
~~~

This is an illustrative configuration, not a standard JWT or JOSE syntax. Field names and limits must be tailored to the system. The mandatory point is that the algorithm list, issuer, and key source all originate from trusted configuration.

If a service serves multiple issuers, each allowed issuer must be mapped to a corresponding policy and key store. An unverified issuer value may be used as a **routing hint** into a preconfigured static mapping table, but after signature verification the iss claim must be checked again for an exact match. Do not use values from the token to auto-discover new issuers, construct arbitrary URLs, or fetch metadata without bounds.

## 4. Parse Protected Headers with Strict Limits

Before using any header field, constrain the input:

1. Verify the token matches the serialization type allowed by the endpoint, has the exact part count, and stays within size limits.
2. Decode the protected header segment using a strict Base64URL decoder.
3. Validate UTF-8 bytes and parse into a JSON object.
4. Reject duplicate property names so two parsers cannot interpret the header differently.
5. Limit depth, property count, string length, and total header size.
6. Validate the data type of each field according to the JOSE specification.
7. Only then match header values against the trusted policy.

The header JSON must be an object. The following example must be rejected because it has two alg properties:

~~~json
{
  "alg": "RS256",
  "kid": "key-a",
  "alg": "none"
}
~~~

One parser might take the first value while another takes the last. If different components in a system interpret them differently, an attacker can exploit that inconsistency. Rejecting duplicate field names is the clear and safe choice.

Do not automatically strip unexpected characters, normalize headers, or retry parsing with permissive modes. If syntax does not match the selected profile, reject the token.

## 5. Header Fields and Usage Restrictions

Not every JOSE header field can be used for key selection. Distinguish values useful for matching from values that can trigger dangerous behavior if trusted blindly.

| Field | Meaning | Safe pre-verification usage |
| --- | --- | --- |
| **alg** | Protection algorithm for JWS; key management algorithm in JWE | Must match the configured allowlist exactly; never auto-expand algorithms |
| **kid** | Key identifier assigned by the issuer | Use as a lookup hint in the trusted key set bound to the issuer; not a URL or proof of key possession |
| **typ** | Content/token type | May be used to reject unsuitable token types; does not prove identity or signature |
| **cty** | Inner content type, commonly useful for nested JWTs | Use only to select permitted processing; bound layer count and verify each layer |
| **crit** | List of mandatory extension header parameters | Must understand and enforce every listed extension; reject if any element is unsupported |
| **jku** | URL of a JWK Set | Do not automatically fetch token-supplied URLs; can cause SSRF or alter trust sources |
| **jwk** | A JWK embedded in the header | Do not treat an embedded key as trusted merely because it is inside the token |
| **x5u** | X.509 certificate URL | Do not automatically access URLs; if required by profile, use dedicated source and certificate policy |
| **x5c** | X.509 certificate chain | Do not trust merely because certificates are embedded; must verify chain and configured trust anchor policy |
| **x5t / x5t#S256** | Certificate thumbprint | May be used to match a pre-trusted certificate; does not replace signature or trust-chain verification |
| **zip** | Compression method in some JWEs | Process only if allowed by profile; bound decompression output |

### 5.1. alg Is a Declaration to Match Against Policy

The **alg** field states which algorithm the token claims to use. The verifier needs this value to choose the corresponding verification check, but must not treat it as an instruction empowered to modify policy.

For example, if an endpoint allows only RS256:

- **alg: RS256:** proceed if the candidate key and other conditions also match.
- **alg: HS256:** reject because it is not in the allowlist, even if some key bytes could be interpreted as an HMAC secret.
- **alg: none:** reject in profiles requiring signatures.
- Missing, mistyped, or unsupported **alg**: reject.

Do not try multiple algorithms until one verification succeeds. Do not downgrade to a weaker algorithm when a key fails to match. Algorithm selection must be tied to the endpoint, issuer, and profile, not the token sender's preference.

### 5.2. kid Is Only an Identifier Scoped to a Key Store

**kid** helps distinguish keys within a JWK Set or key store. It is often useful when an issuer rotates keys, but it has no global meaning and is not necessarily unique across issuers or key stores.

Therefore:

- Look up kid in the exact key store bound to the current policy's issuer.
- Do not use kid as a filename, arbitrary table name, URL, network path, or unbounded query.
- Do not perform case conversion, Unicode normalization, or alteration of kid before matching, unless explicitly defined by the key contract.
- If kid is absent from the store, perform only a controlled refresh procedure; afterward, still look up within the trusted source.
- If multiple keys share the same kid and are equally eligible, reject due to ambiguity or apply a disambiguation rule explicitly defined in policy. Never arbitrarily take the first key.

kid is not a secret, not a signature, and does not prove the sender possesses the corresponding key.

### 5.3. typ and cty Only Aid Classification

The **typ** field helps distinguish token types—for example, the JWT access token profile may use **at+jwt**. However, an attacker can also set typ to a desired value. Thus, typ is only an additional classification condition; the token must still pass cryptographic and claims verification.

The **cty** field can indicate that the payload contains another JWT in a nested JWT model. If nested tokens are supported, outer/inner types, processing order, and layer limits must be predefined. Do not let an arbitrary cty trigger an arbitrary parser or protocol.

## 6. Selecting Algorithm and Key Under Concurrent Constraints

A key is an eligible candidate only when it simultaneously satisfies the algorithm policy and key attributes. Do not merely match kid and pass any key into the verification library.

### 6.1. Binding Algorithm to Key Type

| Algorithm family | Compatible key type | Points to check |
| --- | --- | --- |
| RS256, RS384, RS512 | RSA | RSA public key, minimum key size per policy, JWK algorithm if present |
| PS256, PS384, PS512 | RSA | Standard PSS parameters, key size, and explicit allowlist |
| ES256, ES384, ES512 | EC | Matching curve, valid coordinates, and allowed algorithm |
| EdDSA | Supported OKP/Edwards curve | Curve and key format matching profile |
| HS256, HS384, HS512 | Symmetric secret | Strong secret from secret store; never use a public key as an HMAC secret |

These are common algorithm examples, not an automatically permitted list. The system must select a small set of algorithms appropriate to its needs and deployment.

A severe design flaw is **algorithm confusion**: for example, the bytes of an RSA public key are interpreted as an HMAC secret when a token switches alg from RS256 to HS256. To prevent this, algorithms and key types must be bound independently; never use the same key material for two incompatible roles.

For JWE, distinguish:

- **alg:** key management or content key establishment algorithm.
- **enc:** content encryption algorithm.

JWE policy must allowlist both dimensions appropriately, bind key type to alg, and validate IV, ciphertext, and authentication tag sizes/types per algorithm. Do not apply JWS alg semantics to JWE.

### 6.2. Matching JWK Metadata

If the key source is a JWKS, a JWK may contain fields such as **kty**, **kid**, **use**, **key_ops**, **alg**, **crv**, **n**, **e**, **x**, and **y**. Key selection should check:

1. **kty:** key type must be compatible with the allowed algorithm.
2. **kid:** if policy requires kid, it must match exactly within the right issuer/JWKS.
3. **use:** if present, must suit the purpose. For JWS signature verification, the value is typically sig.
4. **key_ops:** if present, must permit the needed operation, e.g., verify for JWS. If both use and key_ops appear, they must be consistent.
5. **alg:** if the JWK restricts the algorithm, the value must match the algorithm being verified.
6. **crv / n / e / x / y:** key material and parameters must be valid for the allowed key type, curve, and size.
7. **Private key material:** public JWKS must not contain secret/private components such as d, p, q, dp, dq, qi, or k for symmetric keys.

Not all fields must appear in every JWK. Policy must apply rules by key type and profile while rejecting keys with invalid structure, wrong usage, or unpublished private material.

For HMAC, secrets should not be published in a public JWK Set. The verifier retrieves the secret from a trusted secret store and restricts which components may access it.

## 7. Key Sources Must Be Trusted Independently of the Header

### 7.1. JWKS Bound to Configured Issuers

In the common model, an issuer publishes a JWK Set at an endpoint identified via trusted configuration or verified metadata discovery. The recipient stores the relationship:

~~~text
trusted issuer
    -> verified discovery/endpoint configuration
        -> accepted JWKS URI
            -> validated JWK set
                -> key candidate matching alg and kid
~~~

This relationship must be established upfront or via a controlled discovery process. Never take **jku** or **x5u** from an unverified header and issue an HTTP request to that address. Doing so can cause **Server-Side Request Forgery (SSRF)**, expose internal resources, or allow an attacker to supply their own key.

If the system supports discovery:

- Start only from issuers already on the trusted list.
- Verify the exact issuer in metadata and bind the JWKS URI to that issuer.
- Require HTTPS and verify TLS certificates.
- Enforce egress allowlists, redirect controls, DNS/IP validation, and block access to internal network ranges or sensitive addresses.
- Bound timeouts, response size, key count, retry count, and refresh rate.
- Parse JWKS strictly; validate each JWK before caching.

### 7.2. Do Not Treat Keys Embedded in the Token as Trust Sources

A JWS may carry a **jwk** field or an **x5c** certificate chain. This data sits inside a message created by the sender. If the verifier treats the embedded key as trusted and verifies the signature with that same key, anyone can generate a key pair, sign a token, and embed their own public key in the header.

If a profile requires using embedded keys/certificates, it must define how to link to a preconfigured trust anchor and verify the certificate chain, key usage, validity period, revocation, and identity. The mere presence of a certificate or key in a token does not establish a trust anchor.

## 8. Controlled Key Selection Process

A practical process can be broken down into the following steps:

1. **Select policy:** based on endpoint and trusted context.
2. **Parse header within bounds:** read only the protected header matching the serialization, rejecting ambiguous JSON.
3. **Check alg:** must belong to the policy's allowlist. For JWE, check alg and enc separately.
4. **Select key store:** obtain from issuer/policy configuration; never from a header URL.
5. **Filter candidates:** use kid if present, then check kty, use, key_ops, alg, curve/size, and key status.
6. **Limit candidate count:** never try an unbounded number of keys. Without kid, allow only a clearly defined fallback rule, such as exactly one eligible active key.
7. **Handle not-found:** optionally refresh JWKS once within rate limits, then re-check. If still no matching key exists, reject.
8. **Handle ambiguity:** if multiple equivalent candidates exist without a trusted resolution rule, reject.
9. **Cryptographic verification:** use the selected key and policy-permitted algorithm.
10. **Verify claims:** validate issuer, audience, time, token type, and remaining conditions.

### 8.1. Pseudocode for JWS Key Selection

~~~text
function selectTrustedJwsKey(rawToken, endpointContext):
    policy = trustedPolicyFor(endpointContext)
    require policy expects signed JWT

    compact = strictParseJwsCompactWithinLimits(rawToken)
    header = strictParseProtectedHeader(compact.protectedHeader)

    require header.alg is a string
    require header.alg in policy.allowedSignatureAlgorithms
    require all header.crit parameters are understood and permitted
    require header.typ matches policy.requiredType when type is required

    keySet = trustedKeySetFor(policy.issuer)
    candidates = keySet.keys

    if header.kid exists:
        candidates = candidates where key.kid exactly matches header.kid
    else:
        require policy permits kid-less selection

    candidates = candidates where key.kty is compatible with header.alg
    candidates = candidates where key.use is absent or permits signature use
    candidates = candidates where key.key_ops is absent or permits verify
    candidates = candidates where key.alg is absent or equals header.alg
    candidates = candidates where key material and size meet policy

    require count(candidates) >= 1
    require count(candidates) <= policy.maxKeyCandidates
    require candidates are not ambiguous under policy

    return candidates[0]

function validateJws(rawToken, endpointContext):
    policy = trustedPolicyFor(endpointContext)
    key = selectTrustedJwsKey(rawToken, endpointContext)
    require verifyJwsSignatureWithOriginalInput(rawToken, key)
    claims = parseVerifiedPayload(rawToken)
    require validateIssuerAudienceTimeAndTokenProfile(claims, policy)
    return ValidatedTokenContext(claims, policy.id)
~~~

The pseudocode only illustrates the logic. Without kid, policy may allow finding a single matching key in a small configured set; if multiple keys match or too many keys would need to be tried, reject. Never silently drop the kid requirement if the contract mandates kid.

The chosen JOSE library may handle part of the key selection process. Even so, the application must explicitly configure the algorithm allowlist, key source, issuer binding, and kid/metadata handling; never assume library defaults match the system's trust model.

## 9. JWKS Refresh, Caching, and Key Rotation

Signing keys change over time. An issuer may publish a new key before signing with it, retain the old key during a transition period, and remove it once old tokens expire. The verifier needs an appropriate caching strategy that both supports rotation and limits abuse via repeated key refreshes.

### 9.1. When kid Is Not Found

An attacker can send many tokens with random kids to force the recipient to fetch the JWKS continuously. This is a form of **refresh amplification**. Controls needed:

- Rate-limit refreshes per issuer and time window.
- Coalesce concurrent refreshes (single-flight) so multiple requests wait on one fetch.
- Bound timeouts, response sizes, retry counts, and redirect counts.
- Optionally negative-cache nonexistent kids briefly, with bounded TTL and capacity to prevent negative-cache exhaustion.
- If no matching key is found after one valid refresh, reject the token.

Do not fetch a different URL just because kid was not found. Never treat a network error as a reason to skip verification or trust a token-supplied key.

### 9.2. Cache Design

Key caches should be scoped by **verified issuer and JWKS source**, not merely by kid. Data to manage includes:

- Configured/verified key source URI.
- Fetch timestamp, cache TTL, and stale-serving policy during temporary source failures.
- Key set version or fingerprint to detect changes.
- Per-key status, including keys disabled by internal policy.
- Capacity limits and safe eviction mechanisms.

Do not use stale caches indefinitely. If serving stale keys when JWKS is temporarily unreachable is allowed, define a maximum window and evaluate the risk of revoked keys. For emergencies, ensure capability exists to invalidate a key or flush caches across all verification points.

### 9.3. Safe Key Rotation

A common rotation workflow:

1. The issuer generates a new key and publishes the new public key in the JWKS.
2. Recipients have time to fetch and cache the new key.
3. The issuer begins signing new tokens with the new key and corresponding kid.
4. During the transition period, the issuer continues publishing the old key to verify still-valid previously signed tokens.
5. After old tokens expire plus reasonable clock skew and cache time, the issuer removes the old key.
6. Recipients update their caches per TTL and bounded refresh rules.

If a private key is compromised, do not wait for the normal transition process: immediately invalidate the affected key, remove it from the accepted key set, flush caches, and handle issued tokens/sessions per the incident response plan.

## 10. Dangerous Key Selection Practices

| Anti-pattern | Risk | Correct handling |
| --- | --- | --- |
| Using any alg declared by the header | Algorithm confusion, downgrade, or accepting weak algorithms | Match against allowlist bound to endpoint and issuer |
| Using kid as a URL or file path | SSRF, path traversal, or unintended resource access | Look up kid only in trusted key store |
| Fetching jku/x5u arbitrarily | SSRF and attacker-controlled keys | Use configured, controlled JWKS URI/certificate sources |
| Trusting embedded jwk/x5c in token | Sender supplies their own key to verify their own signature | Bind to trust anchor and verify chain independently |
| Matching only kid, ignoring kty/use/key_ops | Selecting wrong key or using key for wrong purpose | Verify all compatible key attributes |
| Searching and trying unbounded keys | High CPU usage, DoS risk, inconsistent behavior | Bound candidates and reject on ambiguity |
| Caching keys globally by kid only | Collisions across issuers, tenants, or JWKS sources | Key caches by issuer and verified key source |
| Skipping signature check when key is missing | Accepting tokens without cryptographic proof | Reject after bounded refresh process |
| Using an RSA public key as HMAC secret | Algorithm confusion | Separate key types, key sources, and algorithm allowlists |
| Treating typ as proof of correct token type | Forged tokens can claim desired typ | Use typ as secondary check; verify issuer/audience/profile |

## 11. Example Scenarios and Decisions

Suppose the invoices API has a policy: issuer is **https://identity.example.org/**, audience is **https://api.example.org/invoices**, only RS256 is permitted, and keys come from the JWKS bound to that issuer.

| Header or scenario | Decision | Explanation |
| --- | --- | --- |
| alg=RS256, kid=key-2026-a; exactly one matching RSA signing key in trusted JWKS | Proceed to signature verification | Header matches policy and one valid key candidate was found |
| alg=HS256 | Reject | Algorithm not in allowlist; do not attempt reinterpreting key material |
| alg=none | Reject | Endpoint requires a signature |
| kid=unknown-123 | Rate-limited refresh, re-lookup once, then reject if still missing | kid grants no permission to fetch from a new key source |
| Duplicate kid on two equally eligible keys | Reject due to ambiguity | Do not select a key arbitrarily |
| Missing kid and policy disallows kid-less lookup | Reject | Do not silently drop key-identifier requirements |
| jku points to an internal address | Ignore/reject per profile; send no request | Prevents SSRF and token-controlled key sources |
| jwk contains a sender-generated public key | Do not trust as trust anchor | Embedded key does not prove identity |
| typ=at+jwt but invalid signature | Reject | typ does not replace signature verification |
| Valid header, valid signature, but aud claim is profile API | Reject token at claims step | Token was not issued for the invoices API |

These examples demonstrate that the header contributes only part of the decision. The final result depends on keys, cryptographic verification, and the claims contract together.

## 12. Testing Header Parsing and Key Selection Rules

Each layer should have unit tests, followed by end-to-end integration tests:

| Group | Test cases |
| --- | --- |
| Header syntax | Missing header, invalid Base64URL, bad UTF-8, non-object JSON root, duplicate properties, oversized/overly deep JSON |
| Data types | Mistyped alg/kid/typ, non-array crit, non-string crit elements |
| Algorithms | alg in allowlist, outside allowlist, none, wrong casing, alg unsuitable for token type |
| kid | Valid kid, nonexistent, oversized, empty, collision across issuers, duplicate within same JWKS, missing kid |
| Key metadata | Wrong kty, wrong use, key_ops lacking verify, conflicting JWK alg, invalid curve or size |
| Key source | Trusted JWKS URI, arbitrary jku, arbitrary x5u, redirects, TLS errors, DNS resolving to internal address |
| Refresh/cache | Many concurrent unknown kids, continuous refresh, JWKS timeout, expired cache, new key, removed old key |
| Cryptography & claims | Valid/invalid signature, wrong issuer, wrong audience, expired token, valid typ with invalid signature |
| Multi-issuer | Same kid across two issuers, unknown issuer, issuer hint mismatching iss claim after verification |

Fuzz testing JSON headers and JWK Sets is useful for uncovering parser bugs, allocation issues, and library discrepancies. Network tests should confirm that zero HTTP requests are sent to URLs specified by unverified headers.

## 13. Operational Observability and Error Handling

Key selection errors must be logged sufficiently for operations without exposing tokens or secrets. Error codes may include:

- **HEADER_PARSE_FAILED:** malformed header or limit exceeded.
- **UNSUPPORTED_ALGORITHM:** alg not in allowlist.
- **KEY_NOT_FOUND:** no matching key after permitted lookup procedure.
- **AMBIGUOUS_KEY:** multiple candidates that policy cannot disambiguate.
- **KEY_METADATA_MISMATCH:** kty, use, key_ops, alg, or key parameters incompatible.
- **TRUSTED_KEY_SOURCE_UNAVAILABLE:** trusted JWKS source unreachable.
- **SIGNATURE_INVALID:** signature verification failed.
- **TOKEN_CLAIM_INVALID:** valid signature, but issuer, audience, time, or profile failed.

Monitor unknown-kid counts, JWKS refresh counts, JWKS fetch latency, cached key counts, parse failure rates, and verification failure rates. A sudden spike in unknown kids can indicate key probing or intentional refresh amplification.

Do not log full JWTs, Authorization headers, private keys, HMAC secrets, or sensitive claims. Do not log unverified kid/issuer values verbatim in a way that enables log injection; bound lengths and encode safely when logging sender-controlled data.

## 14. Pre-Production Checklist

1. [ ] Policy is selected from endpoint/trusted context before reading the header.
2. [ ] Header is parsed within size, depth, and field-count limits; JSON with duplicate properties is rejected.
3. [ ] alg is always matched against a token-profile-specific allowlist; never try arbitrary algorithms.
4. [ ] kid is looked up only in the key store bound to the issuer; never used as a URL or path.
5. [ ] kty, use, key_ops, alg, and key material parameters are checked for compatibility.
6. [ ] jku, x5u, jwk, and x5c are never trusted merely because they appear in the header.
7. [ ] JWKS URI and issuer are configured/verified independently; TLS, egress, redirects, DNS, timeouts, and response sizes are controlled.
8. [ ] Key candidates, refresh frequency, and concurrent fetches are all bounded.
9. [ ] Key cache is scoped to issuer/trusted source; rotation and key invalidation plans exist.
10. [ ] After key selection, signatures or cryptographic protections are still verified; claims are fully checked before use.
11. [ ] Tests cover algorithm confusion, unknown kid, arbitrary key sources, JWKS failures, and multi-issuer scenarios.
12. [ ] Logs contain no tokens or secrets; metrics track anomalous lookup and refresh behavior.

## 15. Relevant Standards

- **RFC 7515 — JSON Web Signature (JWS):** JOSE headers, protected headers, and JWS signatures.
- **RFC 7516 — JSON Web Encryption (JWE):** headers and key management/content encryption algorithms in JWE.
- **RFC 7517 — JSON Web Key (JWK):** JWK, JWKS, and key attributes such as kty, use, key_ops, alg, and kid.
- **RFC 7518 — JSON Web Algorithms (JWA):** JOSE cryptographic algorithm names and parameters.
- **RFC 7519 — JSON Web Token (JWT):** JWT Claims Set and token structure.
- **RFC 7638 — JSON Web Key (JWK) Thumbprint:** computing thumbprints from designated JWK members.
- **RFC 8725 — JSON Web Token Best Current Practices:** binding algorithms, key sources, issuer/audience, and preventing JWT confusion.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** authorization server metadata, including key endpoint information in the OAuth model.

**Key takeaway:** The header is input for matching and selecting a key candidate within an existing trusted set. **Policy determines algorithms and key sources; cryptographic verification determines whether the signature is valid; claims and context determine whether the token is accepted for the service.**
