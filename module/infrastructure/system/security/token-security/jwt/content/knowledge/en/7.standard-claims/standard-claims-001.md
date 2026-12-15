# `iss`: Identifying and Strictly Matching the JWT Issuer

## 1. What Question Does `iss` Answer?

In a JSON Web Token (JWT), **`iss` (issuer)** is a *registered claim* used to identify the **principal that issued the token**. It is one of the key pieces of information that the receiving system uses to decide whether a token comes from a source permitted to be trusted.

For example, an API may accept only access tokens issued by the identity system `https://identity.example.com/realms/acme`. If it receives a JWT with `iss` set to `https://identity.example.com/realms/other`, the API must treat it as a different issuer, even if the two tokens have the same structure.

According to [RFC 7519, Section 4.1.1](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.1):

- `iss` identifies the principal that issued the JWT. That principal may be an identity service, an authorization server, an organization, or a component authorized to issue tokens, depending on the architecture.
- The value of `iss` is a case-sensitive **`StringOrURI`** string.
- RFC 7519 itself **does not require every JWT to include `iss`**. However, a protocol using JWTs or an application policy may require this claim. For instance, profiles for authentication tokens or access tokens generally enforce stricter issuer rules.

Core takeaway: **a token self-declares who issued it via `iss`, but that declaration is trustworthy only after the token has been verified with appropriate cryptographic mechanisms and trust policies**. Seeing a familiar URL in the payload proves nothing on its own.

## 2. Example of `iss` in the Payload

A JWS-formatted JWT (a token with a signature or message authentication code) typically has a payload like this:

```json
{
  "iss": "https://identity.example.com/realms/acme",
  "sub": "user-7821",
  "aud": "inventory-api",
  "iat": 1893452400,
  "exp": 1893456000
}
```

In this example:

| Component | Meaning | Question the recipient must evaluate |
| --- | --- | --- |
| `iss` | Token issuer | Is this issuer in the trusted allowlist? |
| `sub` | Subject the token refers to | Who is this subject within the scope of that issuer? |
| `aud` | Intended token recipient | Was this token issued for `inventory-api`? |
| `iat` | Issued-at timestamp | Is the timing information consistent with policy? |
| `exp` | Expiration timestamp | Has the token expired or not? |

The `iat` and `exp` timestamps here are illustrative examples in NumericDate format (seconds since the Unix epoch), not tokens used in a production system.

The JWS header may also contain `alg` (algorithm) and `kid` (key identifier). They **do not replace** `iss`: `kid` only helps select a key from the allowed key set, while `alg` is not proof of the issuer and must not dictate the verification policy on its own.

## 3. What Does "Exact Matching" of the Issuer Mean?

An application receiving JWTs needs one or more **pre-configured trusted issuer values**. For each token, the system compares the `iss` in the verified payload against the expected value using an exact string comparison.

Suppose the trusted issuer is configured as:

```text
https://identity.example.com/realms/acme
```

| `iss` appearing in token | Comparison result against the issuer above | Reason |
| --- | --- | --- |
| `https://identity.example.com/realms/acme` | Match | Exact same character sequence |
| `https://identity.example.com/realms/acme/` | Mismatch | Extra trailing `/` |
| `https://IDENTITY.example.com/realms/acme` | Mismatch | Case difference |
| `http://identity.example.com/realms/acme` | Mismatch | Different scheme (`http` vs. `https`) |
| `https://identity.example.com/realms/other` | Mismatch | Different path/tenant |
| `https://identity.example.com/realms/acme?x=1` | Mismatch | Extra query string |
| `https://identity.example.com.evil.test/realms/acme` | Mismatch | Different hostname, despite a similar-looking prefix |

Per the `StringOrURI` rule in [RFC 7519, Section 2](https://www.rfc-editor.org/rfc/rfc7519#section-2), values are compared **case-sensitively, without transformation or normalization**. Therefore:

- Do not use prefix, suffix, substring, or `contains` checks to validate the issuer.
- Do not lowercase values, strip trailing `/`, decode and re-encode URLs, or apply URL equivalence rules before comparison.
- Do not assume two issuers are identical simply because DNS resolves domain names case-insensitively.
- Do not infer `iss` from `Host`, `Origin`, the request URL, or the IP address to which the token was sent. Those values describe different things.

`StringOrURI` permits string values that do not contain `:`; if it **contains `:`**, the value must be a URI. Under RFC 7519, `iss` **does not have to be an HTTP-reachable URL**. In systems whose convention is an HTTPS URL for the issuer, follow that convention, but do not turn the claim into an arbitrary network endpoint.

## 4. Why Comparing `iss` Alone Is Still Not Enough

A JWT payload can be read via Base64URL decoding without knowing any secret or signing key. An attacker can also craft a payload containing the `iss` of a legitimate issuer:

```json
{
  "iss": "https://identity.example.com/realms/acme",
  "sub": "administrator",
  "aud": "inventory-api"
}
```

This JSON string **is not proof** that the token was issued by that issuer. To accept a JWT as authentication or authorization evidence, the recipient must verify at least the following layers, depending on the token format and protocol in use:

1. **Allowed issuer:** `iss` must match a trusted issuer for the specific token type and receiving context.
2. **Cryptographic proof:** verify the JWS signature/MAC using keys managed by or bound to the trusted issuer; allow only algorithms permitted by policy. For JWE-protected JWTs, apply the corresponding cryptographic protection checks and establish the issuer according to the protocol, rather than merely reading the decrypted payload.
3. **Intended audience:** compare `aud` against the API or service processing the token; a valid token from the issuer that was issued for another service must still be rejected.
4. **Valid timing:** verify `exp`, `nbf`, and other time constraints if used, according to an explicit policy.
5. **Correct purpose and context:** distinguish token types (e.g., access token vs. ID token), and check subject bindings, scopes, tenant, or other claims required by the protocol.

In public-key deployments, keys may be retrieved from the JWKS document of an issuer that **has already been configured or verified as trusted**. Simply because a token provides `iss`, `kid`, `jku`, or a plausible-looking path does not mean the system is allowed to connect to an arbitrary address or trust keys proposed by the token itself.

A helpful mental model:

```mermaid
flowchart TD
    A[Receive JWT] --> B[Read unverified metadata to select candidate policy]
    B --> C{Issuer in trusted configuration?}
    C -- No --> X[Reject]
    C -- Yes --> D[Verify cryptographic protection with allowed keys and algorithms]
    D --> E{Verification succeeded?}
    E -- No --> X
    E -- Yes --> F[Compare iss exactly against expected issuer]
    F --> G{iss matches?}
    G -- No --> X
    G -- Yes --> H[Check aud, timestamps, token type, and permissions]
    H --> I{All policy checks pass?}
    I -- No --> X
    I -- Yes --> J[Accept token]
```

The diagram illustrates receiving a signed JWT. Depending on the library and system architecture, the sequence of decoding, key selection, verification, and claim checking may be packaged differently; the mandatory condition is **never using unverified claims to make a final trust decision**.

## 5. Verification Flow with a Fixed Issuer

Suppose `inventory-api` accepts only JWS tokens from issuer `https://identity.example.com/realms/acme`, using allowed signing algorithms and a set of verification keys provided by trusted configuration.

```text
EXPECTED_ISSUER = "https://identity.example.com/realms/acme"
EXPECTED_AUDIENCE = "inventory-api"
ALLOWED_ALGORITHMS = {"RS256"}
TRUSTED_VERIFICATION_KEYS = keys_configured_for(EXPECTED_ISSUER)

function validateIncomingToken(token):
    # Conceptual illustration; not a specific library API.
    verifiedClaims = verifySignedJwt(
        token,
        keys = TRUSTED_VERIFICATION_KEYS,
        allowedAlgorithms = ALLOWED_ALGORITHMS
    )

    if verificationFailed(verifiedClaims):
        reject("invalid signature or token format")

    if verifiedClaims.iss !== EXPECTED_ISSUER:
        reject("unexpected issuer")

    if not audienceContains(verifiedClaims.aud, EXPECTED_AUDIENCE):
        reject("wrong audience")

    if tokenIsExpiredOrNotYetValid(verifiedClaims):
        reject("token outside valid time window")

    if not requiredTokenTypeAndPermissionsMatch(verifiedClaims):
        reject("invalid token context")

    accept(verifiedClaims)
```

Under JWT rules, `aud` can be a string or an array of strings; the validation function must handle both forms properly. `tokenIsExpiredOrNotYetValid` and the permission checks are conceptual functions that depend on application conventions. In practice, reputable JWT libraries perform parts of these steps automatically, but integrators must still ensure the issuer, audience, algorithm, and key configurations are correct.

For a single fixed issuer, binding the verification keys directly to the expected issuer in configuration avoids using an unverified `iss` as the source for determining trusted keys.

## 6. Multiple Issuers and Multi-Tenancy: Trust Boundaries Must Be Explicit

A system may accept tokens from multiple issuers or multiple tenants. In that case, the recipient must maintain a managed mapping, for example:

| Allowed issuer | Verification keys for that issuer | Valid audience in this example |
| --- | --- | --- |
| `https://identity.example.com/realms/acme` | Trusted key set for tenant `acme` | `inventory-api` |
| `https://identity.example.com/realms/partner` | Trusted key set for tenant `partner` | `partner-integration-api` |

A sound implementation reads the **unverified `iss` only to look up a candidate** in a fixed issuer list, rejects immediately if no candidate exists, and then verifies the token using the keys and algorithms belonging to that candidate. Finally, it checks `iss` again on the **verified** claims and validates audience, timestamps, token type, and permissions.

What must never be done is accepting any `iss`, fetching metadata/JWKS from the corresponding URL, and implicitly trusting the discovered keys. That allows an attacker to stand up their own issuer, publish their own keys, and sign a token that the system will accept. Fetching URLs from untrusted claims or headers can also introduce unintended internal network access risks (SSRF).

### Distinguishing Identities by the `(iss, sub)` Pair

A `sub` value generally has meaning only within the scope of the issuer that minted the token. Two issuers may both issue `sub = "user-42"`, yet they are **not implicitly the same user**:

```text
("https://issuer-a.example.test", "user-42")
("https://issuer-b.example.test", "user-42")
```

Therefore, when the identity model must prevent collisions across issuers, the `(iss, sub)` pair can serve as the internal identity-linking key after verification and normalization according to **the application's own rules**. Do not merge users solely based on `sub`, email, display name, or similarity between two issuers.

In multi-tenant systems, keep in mind that `iss` is not always the tenant ID itself. Some architectures use a separate issuer per tenant; others share a single issuer and distinguish tenants using another claim or context. Verify against the actual token model—do not infer the tenant from a path segment of `iss` unless the integration contract explicitly defines it.

## 7. Common Security Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Only decoding the payload and comparing `iss` | Accepts self-asserted claims from an attacker | Verify cryptographic protection with trusted keys before accepting claims |
| Checking `iss` with `startsWith` or `contains` | May accept forged issuers with a matching prefix | Compare exactly against allowlisted values |
| Modifying letter case or trailing `/` | Accidentally merges distinct issuers | Preserve original strings and compare case-sensitively |
| Using an arbitrary `iss` or `jku` to fetch keys and trusting them immediately | Token supplies its own trust anchor; SSRF risk | Only use administrator-approved issuers and key sources |
| Selecting keys globally by `kid` without issuer binding | Key confusion across issuers | Scope `kid` lookup to the trusted issuer's key set |
| Verifying signature while ignoring `iss` | May accept tokens from a signing source outside application policy | Check issuer on verified claims |
| Matching `iss` while ignoring `aud` | Token issued for another app gets reused at this API | Verify audience independently of issuer |
| Accepting missing `iss` in an environment that requires an issuer | Fails to establish issuer per policy | Reject when a required claim is missing or has the wrong type |
| Accepting identity tokens at an API solely because the issuer is valid | Token purpose confusion | Check token type, audience, and protocol rules |

Specifically, **`iss` points to an entity named as the issuer; it does not prove that entity produced the token**. Trust comes from a configured relationship with the issuer, valid keys or cryptographic protection, and contextual checks. This is a critical principle for preventing a token from being replayed into the wrong system (*token substitution* or *cross-issuer confusion*).

## 8. Real-World Scenario

An organization has two login systems:

- Internal employees receive tokens from `https://login.example.test/workforce`.
- Partners receive tokens from `https://login.example.test/partners`.

Both token types can carry `sub = "12345"`, use the same JWT format, and even share the claim name `role`. The HR administration API is accessible only to employees.

If the API only checks that a token has a valid signature from **any** issuer known to the organization and then relies on `role = "admin"`, a partner token could be mistaken for an employee token. The right verification approach is to bind the administration API to the expected internal issuer, its corresponding key set, the API's audience, and specific permissions. When a partner token arrives, the API rejects it even though the token is completely valid in the partner system.

This scenario demonstrates that **"a technically valid JWT" is different from "a JWT authorized for use at the current resource"**. `iss` is a key condition for distinguishing the two, though it does not replace the remaining conditions.

## 9. Recommended Test Cases

For an API that accepts only the issuer `https://identity.example.com/realms/acme`, test at a minimum:

| Case | Expected outcome | What it proves |
| --- | --- | --- |
| Validly signed token, correct `iss`, correct `aud`, valid lifetime and permissions | Accept | Full policy works |
| Validly signed token, but `iss` belongs to another tenant | Reject | Issuer/tenant isolation |
| Token has correct `iss` but invalid signature | Reject | Does not trust unverified payload |
| Token has correct `iss` but signed with another issuer's key | Reject | Key binding per issuer |
| Token has correct `iss` but different `aud` | Reject | Does not accept tokens issued for other services |
| `iss` has an extra `/`, different casing, or modified hostname | Reject | Exact string matching |
| `iss` is missing, `null`, a number, or a JSON object | Reject when `iss` is required | Presence and data type validation |
| Header points `jku` or `kid` to an unauthorized key source | Reject; do not trust the suggested source | Prevents self-specified trust roots |
| Expired or not-yet-valid token | Reject | Independent time validation |
| Valid token from the right issuer but wrong token type | Reject | Token purpose isolation |

If multiple issuers are supported, expand tests to ensure each issuer can use only the key set, audience, and permissions configured for that specific issuer.

## 10. Takeaways for Designing JWT Policy

1. **Determine the expected issuer from trusted configuration** per API, environment, tenant, or integration partner.
2. **Verify cryptographic protection before trusting claims.** If unverified `iss` must be inspected to pick a configuration, use it solely as a lookup hint against an allowlist, never to conclude the token is trustworthy.
3. **Compare `iss` exactly**, case-sensitively, without automatic URI normalization.
4. **Bind keys and algorithms to the trusted issuer**, and also check `aud`, timestamps, token type, and business rules.
5. **Fail closed (reject by default)** when `iss` is missing or mismatched in systems requiring an issuer; log safely without dumping sensitive full JWTs into logs.

### Standard References

- [RFC 7519 — JSON Web Token (JWT), Sections 2 and 4.1.1](https://www.rfc-editor.org/rfc/rfc7519): definitions of `StringOrURI` and `iss`.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): practices for verifying algorithms, keys, issuer, audience, and preventing JWT type confusion.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): example profile enforcing mandatory rules and issuer verification for JWT access tokens.

**Conclusion:** `iss` identifies **who claims to have issued the JWT**. Accept that claim only when it exactly matches an allowed issuer and is backed by cryptographic verification plus the full token usage policy.
