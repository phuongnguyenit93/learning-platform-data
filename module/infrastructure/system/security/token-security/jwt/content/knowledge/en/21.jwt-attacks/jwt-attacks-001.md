# `alg=none` Forgery and Signature Verification Bypass

## 1. Attack Overview

A JSON Web Token (JWT) is typically protected by a digital signature or MAC so that the recipient can detect tampering with its contents. A critical verification flaw occurs when a verifier accepts a JWT with the JOSE header `"alg": "none"` even though the application requires a signed token.

The value `none` is defined for an **Unsecured JWS**: content without a cryptographic signature. If a system uses this token for authentication or authorization as if the signature had been verified, an attacker can craft a JWT with arbitrary claims—such as changing `sub` or adding an administrative role—and send it to the API.

This is commonly referred to as an **alg=none attack**, **unsecured JWT acceptance**, or **signature verification bypass**.

Key points:

- `alg: none` produces no signature and provides no cryptographic integrity.
- An attacker does not need to know the private key or JWT signing secret to construct an unsecured JWT.
- The attack succeeds only if the application or library accepts an unsigned token in a context that requires an authenticated token.
- Not all JWT libraries are vulnerable; many modern libraries reject `none` by default or require explicit configuration to allow it.

## 2. How Is a Normal JWT Protected?

A signed JWT typically uses JWS Compact Serialization with three dot-separated segments:

~~~text
BASE64URL(protected-header).
BASE64URL(payload).
BASE64URL(signature)
~~~

In a signed JWS, the protected header declares an algorithm such as `RS256`, `PS256`, or `ES256`; the payload contains claims; and the final segment contains the signature/MAC computed over the signing input.

The verifier must:

1. Select the trusted issuer and key from configuration or verified metadata.
2. Permit only the configured algorithm(s).
3. Verify the signature/MAC using the appropriate key.
4. Only after verification succeeds, trust the claims to validate the issuer, audience, timestamps, token type, and permissions.

If signature verification is skipped, the JSON payload is merely sender-supplied data. Successfully Base64URL-decoding it does not prove the token is authentic.

## 3. What Does `alg=none` Mean According to the Standard?

In JOSE, `alg` is the header parameter declaring the algorithm protecting the JWS. The value `none` is defined for cases where no signature/MAC is applied. It is not an encryption algorithm, nor is it shorthand for "signature does not need to be checked."

An Unsecured JWS still has the three-part compact structure, except the signature segment is an empty string:

~~~text
BASE64URL(protected-header).
BASE64URL(payload).
~~~

Example protected header:

~~~json
{
  "alg": "none",
  "typ": "JWT"
}
~~~

Example payload:

~~~json
{
  "iss": "https://identity.example.test/",
  "sub": "user-42",
  "aud": "https://api.example.test/",
  "role": "admin",
  "iat": 1893452400,
  "exp": 1893456000
}
~~~

The two JSON objects above can be Base64URL-encoded and joined by dots, ending with a trailing dot to represent an empty signature. Because there is no signature, anyone can construct a different header and payload and re-encode them.

RFC 7519 describes Unsecured JWTs in Section 6 and permits their use only when integrity protection is unnecessary or is guaranteed by other means external to the JWT. Bearer access tokens used for standard authentication or authorization require integrity protection; therefore, `none` must never be accepted for that purpose.

## 4. Token Forgery Scenario

Suppose a system exposes an API restricted to administrators. The API is expected to accept only tokens signed with a trusted key.

A legitimate initial token has the following claims:

~~~json
{
  "sub": "user-42",
  "role": "user",
  "aud": "https://api.example.test/admin",
  "exp": 1893456000
}
~~~

An attacker does not possess the signing key but wants to impersonate an administrator. If the verifier has a flaw that accepts unsecured JWTs, the attacker can craft a token with the header:

~~~json
{
  "alg": "none",
  "typ": "JWT"
}
~~~

and the payload:

~~~json
{
  "sub": "attacker-controlled",
  "role": "admin",
  "aud": "https://api.example.test/admin",
  "exp": 1893456000
}
~~~

The token is sent with an empty signature segment. If the API only decodes the payload, or the validator allows `none` and still constructs a principal from the claims, the API may treat the attacker as an admin.

### Conceptual Exploitation Steps

1. Identify where the application accepts the JWT—in a header, cookie, or another channel.
2. Inspect how the verifier handles the algorithm specified in the JOSE header.
3. Construct a new JWT with `alg` set to `none` and the target claims.
4. Use JWS Compact Serialization with an empty signature.
5. Send the token to the protected endpoint.
6. If the application does not enforce a valid signature, observe whether the token is accepted.

Perform testing only on systems authorized for testing. Do not send forged tokens to third-party services or out-of-scope systems.

## 5. Conditions Required for the Attack to Succeed

Merely having a JWT with `alg=none` does not mean a system is exploitable. There must be a flaw on the token-accepting side.

Common conditions include:

- The application uses JWTs for authentication or authorization.
- The verifier accepts unsecured JWS tokens in a context requiring a signature.
- Allowed algorithms are not explicitly restricted by the application, or the library is configured to permit `none`.
- Claims from an unverified token are used to derive identity, roles, or access decisions.
- No other independent verification layer blocks the request.

Conversely, the attack fails if the verifier enforces an allowlist of signing algorithms, rejects `none`, requires a valid signature, and uses claims only after verification succeeds.

| Flaw | Consequence |
| --- | --- |
| Decoding the JWT and reading the payload only | The sender can modify any claim without a key |
| Relying on token-supplied `alg` to decide whether to verify | The attacker can choose unsigned mode if the verifier allows it |
| Configuring the library to allow `none` in a bearer token flow | Unsigned tokens may be accepted |
| Falling back to unverified decoding when signature verification fails | Forged tokens can slip through the fallback branch |
| Accepting tokens without a signature simply because the parser handles them | No integrity protection is enforced |

## 6. Why Can Claims Be Modified Without a Key?

JWS Compact Serialization signs the signing input formed from the Base64URL-encoded protected header and payload. For a signed token, altering either segment invalidates the existing signature.

With `alg=none`, the signature segment is empty by the definition of an unsecured JWS. There is no MAC or signature for the verifier to check whether the header and payload originated from the issuer. An attacker can craft a new payload, replace `sub`, add roles or scopes, change `aud`, or pick an `exp` matching the verifier's clock.

Those values still have to pass any other claim checks if present, but claim checks do not replace cryptographic integrity. If the attacker constructs a payload that satisfies the remaining conditions, those conditions do not prove the token was issued by the issuer.

## 7. Distinguishing `alg=none` Attacks from Algorithm Confusion

These two vulnerability classes are often mentioned together, but they are not the same:

| Criterion | `alg=none` attack | Algorithm confusion |
| --- | --- | --- |
| Core issue | Verifier accepts an unsigned token | Verifier misinterprets the algorithm or uses the wrong key type |
| Typical exploit | Sending an unsecured JWT with an empty signature | For example, treating an RSA public key as an HMAC secret when processing HS256 |
| Requires a valid signing key? | Not needed if the verifier accepts unsecured JWTs | Depends on variant; usually exploits how the verifier uses keys |
| Primary defense | Reject `none` and require a valid signature | Bind algorithms to key types and trusted configuration |

Do not lump everything into a single "JWT alg modification" bug. Check separately for unsecured JWT acceptance, algorithm allowlisting, key binding, and any fallback branches.

## 8. Security Impact

If unsigned tokens are accepted in an authentication flow, the impact can be severe:

- **Authentication bypass:** creating a fake identity or impersonating another user.
- **Privilege escalation:** adding privileged roles or scopes.
- **Unauthorized access:** accessing APIs or data not granted to the caller.
- **Tenant isolation failure:** modifying tenant/organization claims if the application trusts them.
- **Audit corruption:** forged activity is logged under another user's identity.
- **Business impact:** performing sensitive actions such as approvals, configuration changes, or reading private data.

Actual scope depends on how the application uses claims, audience checks, authorization policies, and other defense layers. Trace the full path from token intake to access decision; the mere fact that a parser can read `none` does not by itself prove every action is reachable.

## 9. Prevention: Verifier-Side Algorithm Allowlisting

The most important defense is for the verifier to enforce an **algorithm allowlist configured from a trusted source**. Never let an unverified token dictate which algorithms the application will accept.

Example policy:

~~~text
expectedIssuer = "https://identity.example.com/"
allowedAlgorithms = ["RS256"]
requireSignature = true
allowUnsecuredJwt = false
~~~

This is an illustrative policy, not a mandatory configuration for every system. Choose algorithms that match your key architecture and issuer profile.

Rules to follow:

1. Select allowed algorithms from verifier configuration, never deriving the allowlist from the JWT header.
2. Reject any `alg` not in the allowlist.
3. Reject `alg` equal to `none` in all standard signed access-token/JWT flows.
4. Bind each algorithm to its corresponding key type.
5. Require a signature/MAC to be present and verified successfully.
6. Never include a fallback branch to unverified decoding.

RFC 8725 Section 3.1 requires applications to validate the algorithm and accept only algorithms configured for that context. The list of permitted algorithms must be specified by the application, not controlled by an attacker via the token.

## 10. Prevention: Trust Claims Only After Verification Succeeds

A secure workflow must strictly separate token parsing from token verification:

~~~text
header, payload, signature = parseCompactJws(rawToken)

if header.alg not in configuredAllowedAlgorithms:
    reject("unsupported signing algorithm")

if header.alg == "none":
    reject("unsecured JWT is not accepted")

key = resolveTrustedKey(configuredIssuer, header.kid, header.alg)

if signature is empty:
    reject("signature is required")

if not verifyJws(header, payload, signature, key, header.alg):
    reject("invalid signature")

claims = parseClaims(payload)
validateIssuerAudienceTimeAndTokenType(claims)
authorize(claims)
~~~

This is illustrative pseudocode. In real implementations, prefer the verification API of a trusted JWT/JOSE library and explicitly configure the algorithm, issuer, audience, token type, and key. Do not hand-roll signature algorithms.

**Parsing is not verification.** A parser may inspect the header/payload to assist with key selection or diagnostics, but unverified claims must never be used to grant identity, roles, or permissions.

## 11. Prevention: Bind Algorithms to Keys and Issuers

Beyond rejecting `none`, the verifier must avoid key/algorithm selection flaws:

- Configure permitted algorithms separately for each issuer.
- Load keys only from a trusted JWKS URI or configured key source.
- Never use a URL inside an unverified token to fetch arbitrary keys.
- Validate `kty`, `use`, `key_ops`, `alg`, and required key properties.
- Never use an RSA public key as an HMAC secret.
- Never automatically fall back from asymmetric to symmetric algorithms or vice versa.
- Never select a weaker algorithm simply because a stronger one failed.
- Never use `kid` to bypass signature verification; `kid` only assists in locating candidate keys.

The algorithm declared in the header is untrusted input until the JWS is verified. Verifier configuration must predetermine the token type and valid algorithm set.

## 12. When Is an Unsecured JWT Ever Permitted?

RFC 7519 defines Unsecured JWTs, but that does not mean applications should accept them in every context.

It may only be considered in an environment where:

- Integrity protection is unnecessary or is independently guaranteed by another trusted mechanism.
- Both parties have explicitly agreed on a profile permitting unsecured JWTs.
- The unsecured flow is strictly isolated from bearer authentication, authorization, and signature-required tokens.
- An unsecured token cannot be confused with a signed token or replayed at another resource server.

This is not recommended for OAuth access tokens, OpenID Connect ID Tokens, or JWTs used for authorization decisions. Without a specific, analyzed, and approved requirement, the safe policy is to reject `alg=none`.

## 13. Testing for the Vulnerability

Include negative tests at the verifier layer as well as integration tests through real endpoints.

| Case | Expected outcome | Goal |
| --- | --- | --- |
| JWT signed with an allowlisted algorithm and valid signature | Accept if claims and policy pass | Valid flow |
| JWT with `alg=none` and empty signature | Reject | Prevent unsecured JWTs |
| JWT with `alg=none` and non-empty signature | Reject | Avoid misinterpreting unsecured JWS |
| JWT with `alg` changed from an allowed algorithm to `none` | Reject | Prevent downgrade to unsigned |
| JWT with an algorithm outside the allowlist | Reject | Algorithm allowlist |
| JWT with an invalid signature | Reject | Integrity verification |
| JWT missing the signature segment in a signature-required flow | Reject | Signature required |
| JWT with mixed-case `alg` such as `None` | Reject if not a configured algorithm identifier | Exact matching |
| JWT with admin claims but no valid signature | Reject | Do not trust self-asserted payloads |
| JWT with valid signature but wrong issuer | Reject | Issuer validation |
| JWT with valid signature but wrong audience | Reject | Audience validation |
| JWT signed with a key not belonging to a trusted issuer | Reject | Trusted key selection |
| JWT signed with a valid algorithm but wrong key type | Reject | Algorithm/key binding |
| Invalid token hitting a decode-only fallback branch | Request must be rejected | Fallback regression |
| Unsecured token sent to every authentication/authorization endpoint | Consistently rejected | Cover all entry points |

### Testing Compact Serialization

An Unsecured JWS has three segments with an empty third segment. Tests should confirm that the verifier does not confuse "valid compact format" with "verified signature."

~~~text
protectedHeader = BASE64URL({"alg":"none","typ":"JWT"})
payload = BASE64URL({"sub":"attacker","role":"admin","exp":1893456000})
unsecuredToken = protectedHeader + "." + payload + "."

assert verifyAccessToken(unsecuredToken) == REJECTED
~~~

This test illustrates token structure to verify rejection behavior. Do not use such a token as a credential in production environments.

## 14. Incident Response When `alg=none` Acceptance Is Detected

If a verifier actually accepts unsecured JWTs in an authentication flow, treat it as a vulnerability capable of enabling identity and privilege forgery.

Response steps:

1. **Block immediately:** configure the verifier to reject `none` and enforce a valid signature using an algorithm allowlist.
2. **Roll out consistently:** verify that every resource server, gateway, worker, and endpoint enforces the updated policy.
3. **Check for traces:** search logs for requests with header `alg` equal to `none`, empty signatures, or anomalous token patterns.
4. **Assess actions taken:** review accounts, roles, tenants, and sensitive operations recorded from related requests.
5. **Revoke sessions/credentials:** revoke affected tokens, refresh tokens, or sessions according to the investigation scope.
6. **Fix root causes:** remove decode-only paths, unverified fallbacks, and configurations allowing unsecured JWTs.
7. **Add regression tests:** ensure `none` tokens are always rejected across all verification paths.
8. **Monitor post-remediation:** alert if requests continue sending unsigned tokens or non-allowlisted algorithms.

Simply rotating signing keys **does not fix** `alg=none` acceptance, because forged tokens do not need a signing key. Rotate keys only if there is evidence that a key/secret was actually compromised or incident policy requires it; the primary focus must remain fixing the verifier and revoking affected credentials/sessions.

## 15. Common Implementation Mistakes

| Mistake | Why it is dangerous | Remediation |
| --- | --- | --- |
| Only decoding the JWT to extract claims | No integrity verification | Use a verify API and trust claims only after verification |
| Allowing `none` in the access token allowlist | Unsigned tokens can be accepted | Remove `none` from the allowlist |
| Trusting `alg` in the header to drive policy | Attacker controls the unverified header | Configure the allowlist outside the token |
| Trying decode-only after verification fails | Creates a bypass around verification | Reject outright when verification fails |
| Checking only `exp` and `sub` | Claims can be self-crafted by an attacker | Verify the signature first, then validate all claims |
| Assuming Base64URL is encryption | Payload is readable and modifiable when unsigned | Understand parse/encode properly and enforce cryptography |
| Assuming HTTPS makes tokens unforgeable | HTTPS does not replace JWT signatures | Verify JWS at the resource server |
| Using the same validator for all token types | Unsecured or wrong-profile tokens may enter other flows | Separate validators by issuer, audience, and token type |
| Checking only a single endpoint | Other endpoints may retain weak configuration | Inventory and test every JWT intake path |
| Rotating only the signing key after an incident | Does not stop the verifier from accepting `none` | Fix the algorithm/policy and audit session state |

## 16. Secure Verification Flow Diagram

~~~mermaid
flowchart TD
    A[Receive JWT] --> B[Parse structure, do not trust claims yet]
    B --> C[Read unverified alg and kid]
    C --> D{Is alg in allowlist?}
    D -- No --> X[Reject]
    D -- Yes --> E{Is alg none?}
    E -- Yes --> X
    E -- No --> F[Select trusted key by issuer and policy]
    F --> G{Matching key found?}
    G -- No --> X
    G -- Yes --> H[Verify signature]
    H --> I{Signature valid?}
    I -- No --> X
    I -- Yes --> J[Parse and verify claims]
    J --> K[Check iss, aud, exp, nbf, typ, and policy]
    K --> L{All checks pass?}
    L -- No --> X
    L -- Yes --> M[Allow further processing]
~~~

This diagram assumes the access token is a signed token and the profile requires signature verification. If a separate unsecured profile exists, it must be isolated and never used for standard bearer authentication or authorization.

## 17. Key Principles to Remember

1. `alg=none` denotes an Unsecured JWS; it has no signature/MAC and provides no integrity guarantee.
2. An unsecured JWT may have valid compact structure, yet that is not proof the token was authenticated by the issuer.
3. An attacker can craft a payload with arbitrary `sub`, roles, scopes, or audience if the verifier accepts unsigned tokens.
4. The vulnerability is exploitable only when the verifier or application accepts `none` in a context requiring a signature.
5. Never use claims before signature verification succeeds.
6. The algorithm allowlist must be configured from a trusted source, never taken from the token.
7. Bind algorithms to key types, issuers, and token profiles; never fall back when verification fails.
8. Distinguish `alg=none` attacks from algorithm confusion.
9. Test tokens with empty signatures, non-allowlisted algorithms, and all fallback branches.
10. When remediating, fix the verifier and revoke affected credentials/sessions; key rotation alone does not resolve `none` acceptance.

### Reference Standards

- [RFC 7519 — JSON Web Token, Section 6: Unsecured JWT](https://www.rfc-editor.org/rfc/rfc7519#section-6): defines JWTs without cryptographic protection.
- [RFC 7515 — JSON Web Signature, Section 6.1: Unsecured JWS](https://www.rfc-editor.org/rfc/rfc7515#section-6.1): compact serialization and empty signature for unsecured JWS.
- [RFC 8725 — JSON Web Token Best Current Practices, Section 3.1: Perform Algorithm Verification](https://www.rfc-editor.org/rfc/rfc8725#section-3.1): requires restricting and verifying algorithms.
- [RFC 8725 — Section 3.2: Use Appropriate Algorithms](https://www.rfc-editor.org/rfc/rfc8725#section-3.2): selecting algorithms suited to the application and context.

**Conclusion:** The `alg=none` attack exploits a verifier that accepts an unsigned JWT when the application expects an authenticated token. Proper defense consists of configuring a verifier-side algorithm allowlist, rejecting unsecured JWTs in authentication/authorization flows, verifying signatures before trusting claims, and testing every token-processing path.
