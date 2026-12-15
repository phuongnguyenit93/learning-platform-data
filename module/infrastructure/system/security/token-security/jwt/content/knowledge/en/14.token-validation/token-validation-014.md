# Distinguishing Decode from Verify in Library APIs

## 1. Why Must Decode and Verify Be Distinguished?

When working with JSON Web Tokens (JWT), many libraries expose operations named `decode`, `parse`, `verify`, or `decrypt`. These names sound similar yet perform vastly different security tasks.

- **Decode/parse:** reads token structure, decodes Base64url, and converts JSON into data for inspection.
- **Verify:** validates the JWS signature using a trusted verification key and algorithm.
- **Decrypt/authenticate:** decrypts a JWE while verifying the authentication tag per the content encryption algorithm.
- **Validate claims:** verifies claims such as issuer, audience, expiration, and business conditions.
- **Authorize:** decides whether the authenticated principal is allowed to perform an action or access a resource.

A JWT payload is readable after decoding yet remains unauthenticated. An attacker can craft a token, modify claims, recompute Base64url, and send that token to the system. Successful parsing proves only that the data matches a structure the library can read; it does not prove the data came from a trusted issuer.

**Key principle:** never use decode-only output as grounds for authenticating users, services, or access rights. Use claims only after the token passes required cryptographic verification and policy checks.

This lesson belongs to the **Token Verification** chapter of the **Security - JSON Web Token (JWT)** module (`SECURITY_TOKEN_SECURITY_JWT`). The content applies to JWT/JOSE generally, independent of programming language or framework.

## 2. What Does Decode Perform?

### 2.1. Reading Structure and Base64url

A JWS Compact typically has three parts:

```text
BASE64URL(protected-header)
.
BASE64URL(payload)
.
BASE64URL(signature)
```

A decode operation typically:

1. Splits the token on dots.
2. Base64url-decodes the header.
3. Base64url-decodes the payload.
4. Parses JSON into data structures.
5. Optionally returns the header, payload, or both.

These steps require no secret key. Anyone holding the token can read the header and payload of a typical JWS because Base64url is encoding, not encryption.

Example payload:

```json
{
  "iss": "https://issuer.example",
  "sub": "user-42",
  "aud": "billing-api",
  "role": "admin",
  "exp": 1924992000
}
```

After decoding, an application can see `role = admin`. Yet without verifying the signature, there is no basis to believe the issuer actually issued that claim.

### 2.2. Decode Does Not Prove Integrity

Suppose the original token contains:

```json
{
  "sub": "user-42",
  "role": "user"
}
```

An attacker can craft a different payload:

```json
{
  "sub": "user-42",
  "role": "admin"
}
```

They can Base64url-encode the new JSON and assemble a JWT-shaped string. They do not need to produce a valid signature for a decode-only operation to read that payload.

If the application simply decodes and trusts claims, an attacker can self-assert any identity, role, audience, or expiration.

### 2.3. Decode Can Still Fail on Syntax Errors

Decode-only may still catch formatting errors such as:

- Missing or extra token segments.
- Invalid Base64url.
- Syntactically invalid JSON.
- Header or payload not matching expected data types.
- Token exceeding size limits.

These checks are useful for parsing, yet **do not replace verify**. A token with valid JSON can still carry a forged signature, wrong issuer, or expired timestamp.

## 3. What Does Verify Perform?

### 3.1. Verifying JWS Signatures

JWS (JSON Web Signature) protects content with a digital signature or MAC depending on the algorithm. For JWS Compact, the signing input is constructed from:

```text
BASE64URL(protected-header) + "." + BASE64URL(payload)
```

The verifier uses the matching algorithm and key to check the signature:

- With asymmetric algorithms like `RS256` or `ES256`, the issuer signs with the private key and the recipient verifies with the corresponding public key.
- With MAC algorithms like `HS256`, parties share a secret key; every party holding the key can produce a valid MAC.
- If the signature is invalid, the token must be rejected.

Successful verification indicates the signature/MAC matches the data and key used in the check. It does not automatically mean all claims fit the application context.

### 3.2. Verify Must Be Bound to Trusted Policy

Do not let the token decide which algorithm or key is accepted. The recipient must configure:

- Permitted JWS algorithm list.
- Trusted verification key source.
- Expected issuer and issuer-to-key-set mapping.
- Expected audience.
- Claim and token-type validation rules.
- Time policy, clock skew, and revocation status if applicable.

The header is parsed before signature verification, so values like `alg` and `kid` initially remain untrusted data. They may serve as lookup hints within a configured trust store, but must never expand key sources or policies.

### 3.3. Verify Does Not Always Check All Claims

Some libraries check `exp`, `nbf`, `iss`, or `aud` inside the same verify call. Other libraries verify only the signature and return the payload for the application to validate.

Therefore, read the API contract and explicitly configure required checks. Never assume a function named `verify` automatically checks every claim the system needs.

## 4. API Names Are Not Standardized Across Libraries

This is a common pitfall when switching from one library to another. Function names are not a universal JWT standard.

| Common operation name | What it might do | What to confirm in library docs |
| --- | --- | --- |
| `decode` | Only parses and Base64url-decodes | Does it verify signature by default? Is there an option that disables verify? |
| `parse` | Reads token structure | Does it check any signature, tag, or claims? |
| `verify` | Verifies JWS signature | Does it check issuer, audience, expiration, and algorithms? |
| `validate` | Validates claims or policy | Did it verify the signature beforehand or only accept a pre-parsed payload? |
| `decrypt` | Decrypts JWE | Does it authenticate the authentication tag before returning plaintext? |
| `decodeAndVerify` | Parses and verifies in one call | Which algorithms, keys, and claims are configured? |

Some libraries name an operation `decode` when it both parses and verifies signatures given proper keys and configuration. Other libraries use `decode` strictly for unverified reading, reserving `verify` for validation.

Similarly, `verify` usually refers to JWS signatures; JWE requires authenticated decryption. A library may wrap these steps into a composite API, yet cryptographically they remain distinct tasks.

**Never choose an API based solely on function name.** Before integrating, confirm precisely:

1. Does the function verify signatures or only parse?
2. Which algorithms does it accept, and is that list restricted by the application?
3. Where are keys fetched from, and are they bound to the issuer/recipient?
4. Which claims are validated automatically?
5. Is JWE supported, and is the authentication tag checked before returning plaintext?
6. Which options could disable security checks?

## 5. Distinguishing Four Token Processing Layers

Separate these layers cleanly to avoid mistaking one operation's result for another's.

| Layer | Question to answer | Example |
| --- | --- | --- |
| Parsing / decode | Does the token have readable structure? | Split compact parts, parse JSON |
| Cryptographic verification / authenticated decryption | Does content match signature or authentication tag under a trusted key? | Verify JWS, decrypt-and-authenticate JWE |
| Claims validation | Does the token have the right issuer, audience, expiration, and token type? | Check `iss`, `aud`, `exp`, `nbf` |
| Authorization | Is the principal permitted to perform this action? | Check scope, role, tenant, and resource permissions |

```mermaid
flowchart TD
    A[Receive token] --> B[Parse / decode structure]
    B -->|Invalid format| X[Reject]
    B --> C{Token type}
    C -->|JWS| D[Verify signature / MAC]
    C -->|JWE| E[Decrypt and authenticate tag]
    D -->|Invalid| X
    E -->|Invalid| X
    D --> F[Validate claims]
    E --> F
    F -->|Wrong issuer, audience, expiry, or type| X
    F --> G[Authorization]
    G -->|Insufficient permissions| Y[Deny access]
    G -->|Conditions met| Z[Allow per policy]
```

The diagram shows the general flow. Some libraries combine parsing, cryptographic verification, and partial claims validation into a single API. Even with combined APIs, the application must know which conditions were checked and which remain.

## 6. Decode and Verify for JWS

### 6.1. Insecure Flow: Decode and Trust Payload

```text
// INSECURE PSEUDOCODE
payload = JWT.decode(token)
if payload.role == "admin":
    grantAdminAccess()
```

Problems:

- No signature verification.
- No issuer verification.
- No audience check.
- Can trust attacker-crafted claims.
- Can bypass expiration or token type.

Decode-only should only be used for inspection, diagnostics, or displaying untrusted data; never use it as an authentication step.

### 6.2. Safe Flow: Verify with Trusted Configuration

```text
// CONCEPTUAL PSEUDOCODE
verifiedClaims = JOSE.verifyJWS(
    token = receivedToken,
    trustedIssuerKeys = configuredIssuerKeySet,
    allowedAlgorithms = ["ES256"],
    expectedIssuer = "https://issuer.example",
    expectedAudience = "billing-api",
    validateExpiry = true,
    validateNotBefore = true
)

authorize(
    subject = verifiedClaims.sub,
    scopes = verifiedClaims.scope,
    resource = requestedResource
)
```

This is an illustrative API, not a specific library's function signature. If a library only verifies signatures without checking claims, the application must invoke a separate claims validation step before authorization.

### 6.3. Headers Remain Untrusted Until Verified

Recipients often must read the header to learn the algorithm or `kid` for key selection. Still, the header is unauthenticated until signature verification succeeds.

Safe handling:

- Pick the issuer or trust domain from endpoint config, client, or authenticated context.
- Look up `kid` only within that issuer's trusted key set.
- Verify `alg` belongs to the profile's allowlist.
- Never fetch arbitrary `jku`/`x5u` from the token to retrieve keys.
- Never trust embedded JWKs in headers without verifying binding to a trust anchor.
- Never let the token pick a key or algorithm outside policy.

`kid` is a lookup helper identifier, not proof the key belongs to the issuer.

## 7. Decode and Verify for JWE

### 7.1. JWE Does Not Verify Signatures Like JWS

JWE (JSON Web Encryption) encrypts content. A JWE typically has five segments in Compact Serialization:

```text
protected.encrypted_key.iv.ciphertext.tag
```

For JWE, the corresponding workflow is:

1. Parse structure and protected header.
2. Match `alg`, `enc`, and recipient against policy.
3. Recover or derive the CEK per key-management algorithm `alg`.
4. Decrypt content and verify the authentication tag per `enc`.
5. Use plaintext only after authenticated decryption succeeds.

A JWE parse/decode operation cannot read the payload without the proper decryption key. Still, succeeding in parsing the header does not prove the token is valid.

### 7.2. Authentication Tag Is Not an Issuer Signature

A JWE tag authenticates data under the encryption key and parameters. With symmetric keys, every holder of the key can forge a valid tag. With public-key encryption for a recipient, anyone possessing the recipient's public key can create a new JWE sent to them.

Therefore, **successful decrypt-and-authenticate does not by itself prove the issuer minted the payload**. If source authentication is needed, use a nested JWT: the issuer signs a JWS first, then JWE encrypts that JWS.

### 7.3. Nested JWT Flow

```mermaid
flowchart TD
    A[Claims] --> B[Issuer signs JWS]
    B --> C[Inner JWS]
    C --> D[Encrypt into JWE]
    D --> E[Recipient receives token]
    E --> F[Decrypt and verify JWE tag]
    F --> G[Verify inner JWS signature]
    G --> H[Validate claims]
    H --> I[Authorization]
```

Processing order:

- Authenticate the JWE and extract plaintext.
- Verify the inner JWS signature using the trusted issuer key.
- Check issuer, audience, expiration, token type, and permissions.
- Only then make access decisions.

A `cty: "JWT"` value can indicate nested JWT content, yet the header value alone never replaces verifying the JWS signature.

## 8. Claims Validation Is a Separate Step Requiring Configuration

Even with a valid signature, a token may still be unsuitable for the current application.

| Claim | What to check? | Risk if omitted |
| --- | --- | --- |
| `iss` | Does the issuer match the trusted source? | Accepting tokens from another issuer |
| `aud` | Is the token intended for the current API/service? | Tokens valid elsewhere misused here |
| `exp` | Is the token still within validity? | Accepting expired tokens |
| `nbf` | Has the allowed start time arrived? | Accepting future-dated tokens |
| `iat` | Is issuance time reasonable per policy? | Hard to catch stale tokens or abnormal timestamps when required by policy |
| `sub` | Does the subject exist and fit context? | Wrong or ambiguous identity assignment |
| `jti` | Is tracking, revocation, or anti-replay needed? | Failing to detect token reuse when required by business rules |
| `typ` | Is the token the right type accepted by the endpoint? | Confusing access tokens, ID tokens, or other JWT types |

Key points to remember:

- `exp` and `nbf` are typically checked against the system clock; permit only small configured clock skew.
- `iat` does not automatically mean expiration. If a maximum age is needed, the app must set an explicit policy.
- `jti` is merely an identifier. Detecting replay or revocation requires an appropriate state mechanism or revocation list.
- Not every JWT carries the same set of claims. The issuer profile and protocol dictate which claims are required.
- A valid signature does not equate to valid claims in every context.

## 9. Dangerous Options in Library APIs

Many libraries offer options for testing, migration, or legacy compatibility. If accidentally enabled in production paths, those options can disable verification.

| Option or usage | Risk | Remediation |
| --- | --- | --- |
| Disabling signature checks (`verify_signature = false` or equivalent) | Payload is trusted without a valid signature | Never use for production authentication |
| Allowing `none` without signature | Token lacks signature protection | Reject unless an approved specialized protocol explicitly defines a profile |
| Unconstrained algorithms | Token can request out-of-policy algorithms | Configure static allowlist |
| Using symmetric secrets where public keys are expected | Can cause algorithm/key confusion | Bind key types and algorithms |
| Trusting `kid` to load keys from arbitrary sources | Key substitution, SSRF, or malicious key loading | Look up in configured trust store |
| Skipping `iss`/`aud` checks | Tokens from other issuers or recipients accepted | Configure expected issuer and audience |
| Skipping `exp`/`nbf` checks | Expired or not-yet-valid tokens remain usable | Enable time checks per policy |
| Decode-only in authentication middleware | Fails to verify origin and integrity | Use verify/decrypt API appropriate to token type |
| Calling decrypt while ignoring tag errors | Accepts tampered ciphertext | Require authenticated decryption success |

Never copy test-doc examples straight into production if those examples disable verification for simplicity.

## 10. Designing a Clean Token Processing Layer

A well-designed internal API should reflect trust state explicitly rather than returning a payload stripped of provenance.

Example conceptual result types:

```text
UntrustedDecodedToken
    header
    payload

VerifiedJws
    verifiedHeader
    verifiedClaims
    issuerKeyId

AuthenticatedJwe
    protectedHeader
    authenticatedPlaintext

ValidatedToken
    verifiedOrAuthenticatedContent
    validatedIssuer
    validatedAudience
    validatedTimeWindow
    tokenType
```

You do not have to use these exact type names. The idea is to avoid passing a freshly decoded payload across application components and accidentally treating it as authenticated claims.

### 10.1. General Processing Flow

```text
function authenticateIncomingToken(token, endpointPolicy):
    parsed = parseTokenStructure(token)

    if parsed.type == JWS:
        content = verifyJWS(
            token,
            trustedKeys = endpointPolicy.issuerKeys,
            allowedAlgorithms = endpointPolicy.allowedJwsAlgorithms
        )

    else if parsed.type == JWE:
        content = decryptAndAuthenticateJWE(
            token,
            trustedRecipientKeys = endpointPolicy.recipientKeys,
            allowedKeyManagementAlgorithms = endpointPolicy.allowedJweAlgs,
            allowedContentEncryptionAlgorithms = endpointPolicy.allowedJweEncs
        )

    else:
        reject()

    if content contains nested JWS:
        content = verifyInnerJWS(content, endpointPolicy)

    claims = validateClaims(
        content,
        expectedIssuer = endpointPolicy.issuer,
        expectedAudience = endpointPolicy.audience,
        timePolicy = endpointPolicy.timePolicy
    )

    return authorizeAccordingToApplicationPolicy(claims)
```

This is architectural pseudocode. Real implementations must determine token type from endpoint/profile, process nested JWTs per contract, and never probe JWS/JWE or multiple algorithms until one succeeds.

## 11. Error Handling and Logging

Parsing, signature, tag, claims, and authorization errors must be distinguished internally for diagnostics without leaking sensitive details to clients.

| Error group | Examples | Outcome |
| --- | --- | --- |
| Parse/decode | Wrong part count, Base64url, or JSON | Reject token |
| Cryptographic verification | Bad JWS signature or disallowed algorithm | Reject token |
| JWE authenticated decryption | Unable to recover CEK or invalid tag | Reject token |
| Claims validation | Wrong issuer, audience, or expiration | Reject token |
| Authorization | Principal lacks sufficient permissions | Deny action |

Principles:

- Never return plaintext or unauthenticated claims in errors.
- Never log full tokens, signatures, CEKs, private keys, or sensitive plaintext.
- Do not create external response differences among cryptographic errors in ways that could form an oracle.
- You may log internal error codes, profiles, config-derived issuers, and sanitized key IDs.
- Never use decode-only data for high-trust audit logs.

## 12. Testing to Prove Correct API Usage

Tests must clearly separate decode-only, verify, and claims validation.

| Test case | Decode-only | Verify / authenticated decrypt |
| --- | --- | --- |
| Valid token | Parses successfully | Must verify successfully if matching policy |
| Tampered payload with valid structure | Still parses | Must reject due to invalid signature/tag |
| Forged signature or wrong key | Parses | Must reject |
| `alg` outside allowlist | Reads header | Must reject |
| Unexpected issuer | Reads `iss` claim | Claims validation must reject |
| Wrong audience | Reads `aud` claim | Claims validation must reject |
| Expired token | Reads `exp` claim | Claims validation must reject |
| Token with future `nbf` | Reads claim | Claims validation must reject |
| Tampered JWE tag | Parses header/parts | Authenticated decryption must reject |
| JWE with nested invalid JWS | Parses after decryption in test env | Inner JWS verify must reject |
| Valid signature, unauthorized principal | Reads claims | Verify/claims pass; authorization must deny |

Important negative tests:

1. Create a token with a modified payload keeping the old signature.
2. Create a token signed by a key outside the trusted issuer.
3. Change `alg` to an out-of-allowlist algorithm.
4. Use a valid signature with wrong `iss` or `aud`.
5. Use an expired token or one before `nbf`.
6. Modify the JWE authentication tag.
7. Use a nested JWE containing an invalid-signature JWS.
8. Verify decode-only code paths are never used by middleware or protected endpoints to grant permissions.

Test with mock tokens and test keys. Check both library defaults and behavior after configuring options.

## 13. JWT API Integration Checklist

- [ ] Read exact documentation for the library version in use.
- [ ] Confirmed whether decode/parse only reads data or also verifies.
- [ ] Confirmed which signature checks the verify API performs and whether it validates claims automatically.
- [ ] For JWS, configured trusted keys and algorithm allowlist.
- [ ] For JWE, used authenticated decryption without ignoring authentication tags.
- [ ] Never used decode-only output to authenticate identity or grant permissions.
- [ ] Never trusted headers or claims before cryptographic verification succeeds.
- [ ] Verified `iss`, `aud`, `exp`, `nbf`, token type, and required claims.
- [ ] Handled nested JWTs in the right order: decrypt first, then verify inner signature.
- [ ] Never enabled `none`, disabled verify, or used algorithm fallbacks in production.
- [ ] Mapped `kid` solely to configured trusted key sources.
- [ ] Handled parse, verify, decrypt, claims, and authorization errors properly.
- [ ] Added negative tests for tampered payloads, bad signatures, bad tags, wrong issuer/audience, and expired tokens.
- [ ] Kept tokens, plaintext, and secret keys out of logs.

**Conclusion:** Decode only reads token structure and data; it does not prove a token is valid. JWS verify checks the signature or MAC, while JWE must be decrypted with authentication tag verification. Even after cryptographic checks, claims and authorization still need checking. Because API names vary across libraries, verify actual behavior, configure allowlists and trusted keys, and test both valid tokens and forged tokens. Never use decode-only results as grounds for granting access.

### Reference Standards

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
