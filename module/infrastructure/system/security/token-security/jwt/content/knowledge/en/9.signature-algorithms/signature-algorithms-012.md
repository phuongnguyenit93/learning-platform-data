# Distinguishing a Valid Signature from a Contextually Valid Token

## 1. A Valid Signature Alone Is Not Enough to Accept a JWT

A **JSON Web Token (JWT)** can carry claims about the subject, intended recipient, expiration, access scope, and business context. For JWTs signed under **JSON Web Signature (JWS)**, recipients can verify the signature to detect content tampering and confirm the signature was produced with the matching key.

However, signature verification answers only a single cryptographic question: **is the signature over these bytes valid for the algorithm and key currently being used?** It does not answer:

- Does that key genuinely belong to the issuer this API trusts?
- Was the token issued for the current API?
- Is the token of the right type and intended purpose?
- Is the token still within its validity window?
- Do the claims satisfy the API's contract?
- Is the subject authorized to perform the action on the specific resource?

For example, a token validly signed by the identity system for the user profile API. If the payments API receives that token and checks only the signature, it might accept a token minted for a completely different purpose. The signature is still valid, yet using the token at the payments API is out of context.

**A valid signature is a necessary condition in many signed JWT profiles; a contextually valid token must also pass all checks for trust source, purpose, time bounds, claims, and access authorization.**

## 2. What Does a JWS Signature Prove?

With JWS Compact Serialization, the signing input is constructed from the Base64URL-encoded header and Base64URL-encoded payload:

~~~text
BASE64URL(UTF8(protected header))
  + "."
  + BASE64URL(payload)
~~~

The signature is computed using the selected JWS algorithm over this signing input. When verification succeeds, the recipient knows the signed bytes have not changed since the signature was generated, assuming proper algorithm and key implementation.

Example token payload:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.profile.example.org",
  "exp": 1893456900,
  "role": "profile_reader"
}
~~~

If the signature is valid under a verified signing key belonging to a trusted issuer, the API can trust that the issuer signed this exact payload. Yet the API must still verify whether the token is meant for itself, whether claims satisfy the profile, and whether the role permits the specific operation.

### 2.1. A Valid Signature Does Not Prove Every Claim Is Ground Truth

A signature proves key-based signing origin and data integrity, not that the issuer sourced data from authoritative business records. If a misconfigured issuer signs `role=admin` based on self-reported client input, the signature is still cryptographically valid.

Consequently, claim trustworthiness also depends on:

- Subject and client authentication processes at the issuer.
- Authoritative data sources used to populate each claim.
- Policies governing issuance of scopes, roles, tenants, and entitlements.
- Signing key management and access controls limiting who may invoke the key.
- The contract between issuer and consumer defining claim semantics.

### 2.2. A Valid Signature Does Not Make the Payload Confidential

JWS provides integrity and key-based signing authenticity, not payload encryption. Holders of the token can generally decode the payload segment and read claims. If confidentiality is required, use an appropriate encryption mechanism such as JWE under a properly designed key model.

Encryption also does not replace issuer verification and access policy. A successfully decrypted payload must still pass token constraints.

## 3. Verification Layers Required to Accept a JWT

A resource server should treat token acceptance as an interconnected chain of checks. Exact steps depend on the token profile, yet can be organized into layers:

| Layer | Question | Example Checks |
| --- | --- | --- |
| Structure | Is data properly formatted and within bounds? | Segment count, encoding, valid JSON, size limits |
| Algorithm | Is the algorithm permitted by the system? | Algorithm allowlist, matching key type |
| Key and Issuer | Does the verification key belong to a trusted issuer? | Issuer configuration, trusted JWKS, key use |
| Signature | Is the signature valid over the exact signing input? | JWS verification |
| Token Type | Does the token match the expected purpose and profile? | `typ`, rules separating access tokens from ID tokens |
| Issuer and Audience | Was it emitted by the right issuer for this API? | `iss`, `aud` |
| Time | Is the token active and not expired? | `exp`, `nbf`, `iat`, clock skew |
| Schema and Semantics | Do claims meet the contract? | Required claims, data types, value ranges |
| Authorization | Is the subject permitted this action on this resource? | Scope, entitlement, tenant, ownership, policy |

A token is accepted only when all mandatory conditions of the profile and API policy pass. Never treat a successful signature verification result as the final authorization decision.

## 4. Selecting Algorithm and Verification Key from Trusted Configuration

### 4.1. Never Let the Header Decide Algorithm Policy

The JOSE header carries the `alg` parameter indicating the algorithm used. Because the header arrives inside the input token, it is untrusted data prior to signature verification.

The resource server must pre-configure permitted algorithms for the issuer and token type being handled. Upon reading `alg`, the server accepts only values in the allowlist compatible with the configured key type.

For instance, if the profile permits only RS256, tokens declaring `alg=none` or another algorithm must be rejected. Never automatically accept every algorithm a library happens to support.

Never let the same verification flow interpret an RSA public key as an HMAC secret key or vice versa. Algorithm/key confusion bugs allow attackers to craft signatures accepted by verifiers in unintended ways.

### 4.2. Keys Must Be Bound to the Issuer

Verifying a signature with just any key is insufficient to conclude the token originated from the expected issuer. The resource server must know which keys are authorized to verify tokens for which issuer.

With asymmetric signatures:

- The issuer retains the private key for signing.
- The resource server uses the matching public key for verification.
- The public key must come from a trusted source bound to the issuer, such as a pre-registered configuration or JWKS endpoint.
- Policy must check key usage purpose, compatible algorithm, and key status.

With HMAC, signer and verifier hold the same secret. Any component possessing the secret can produce valid signatures. Sharing one HMAC secret across many APIs widens the set of parties capable of issuing tokens. Weigh the trust model and blast radius before choosing.

### 4.3. `kid` Is Only a Key Lookup Hint

`kid` helps select a key within an issuer's key set, particularly during key rotation. However, `kid` resides in the unverified header; it must never be treated as proof the key belongs to the issuer.

Safety rules:

- Look up `kid` strictly within the key set bound to the configured issuer.
- Never fetch keys from arbitrary URLs in the token such as `jku` or `x5u`.
- Never trust a key merely because its `kid` matches the value in the token.
- If no valid key is found or the key does not match the algorithm/profile, reject the token.
- Maintain JWKS caching and refresh workflows to support rotation without accepting keys outside trusted sources.

If a system accepts tokens from multiple issuers, never share a single undifferentiated keystore. Bind issuer, keys, and token profiles explicitly in configuration.

## 5. Verifying Issuer and Audience After Checking the Signature

### 5.1. `iss` — Which Issuer Emitted the Token?

The `iss` claim identifies the issuing party per the JWT contract. The consumer must match it against issuers authorized to mint tokens for the API.

Do not merely check whether `iss` exists or is a non-empty string. For example, an orders API trusts only `https://identity.example.org`; a token carrying `iss` set to `https://unknown.example.net` must be rejected even if its signature verifies under some key.

With multiple issuers, each issuer requires an explicitly configured key set, algorithm, and profile. You may use the unverified `iss` value as an index into a static list of known issuers, yet never establish dynamic trust or fetch keys from an arbitrary address simply because the token names that issuer. After signature verification, still validate `iss` strictly against configuration.

### 5.2. `aud` — Whom Is the Token Intended For?

The `aud` claim identifies the intended recipient. The resource server must confirm its own identifier appears in the permitted audience per profile.

Example:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.profile.example.org",
  "exp": 1893456900
}
~~~

This token is intended for the profile API. The payments API must not accept it simply because the signature is valid and the issuer is trusted. The token must carry an audience matching the payments API.

Per RFC 7519, `aud` can be either a single string or an array of strings. The consumer must validate format and profile semantics while matching audience values strictly; never use loose substring or prefix matching.

### 5.3. Why Must `iss` and `aud` Be Checked Together?

A trusted issuer may emit multiple token types for multiple services. A token from a valid issuer meant for a different service remains invalid at the current API. Conversely, a token whose `aud` matches the API yet comes from an untrusted issuer must also be rejected.

Check simultaneously:

- Is the issuer authorized to issue tokens for this profile?
- Does the audience match the resource server handling the request?
- Is the `issuer + audience` combination configured and permitted?

## 6. Confirming Token Type and Intended Purpose

### 6.1. Avoiding Token Substitution and Cross-JWT Confusion

A token can be validly signed yet issued for a different purpose. If an API mistakenly accepts a token of another type, this is **token substitution** or **cross-JWT confusion**.

Examples:

- Using an OpenID Connect ID token as an access token to invoke an API.
- Using an access token issued for the profile API at the payments API.
- Using a token minted for one action type, such as a transaction-authorization token, at a regular endpoint.
- Using a token from a different issuer that happens to share claim names.

A valid signature does not prevent these mix-ups. The consumer must know in advance which token type the endpoint accepts and validate the token against that exact profile.

### 6.2. Using `typ` and Profile Indicators Properly

The JOSE header may contain `typ` to indicate content type. For instance, RFC 9068 specifies that JWT access tokens can use media type `at+jwt` to distinguish them from JWTs used for other purposes.

`typ` is only one part of token-type verification. It never replaces signature verification, `iss`, `aud`, timestamps, or required claims. Never accept a token solely because `typ` holds an expected value.

If a profile specifies a particular token type, validate both headers and claims against the full profile. Never share one overly broad validation pipeline across access tokens, ID tokens, refresh tokens, or internal tokens serving different purposes.

### 6.3. Rejecting Unsecured JWTs in Profiles Requiring Signatures

JWS defines the `none` algorithm for unprotected payloads. Any profile requiring signed tokens must reject `alg=none` tokens and any token lacking the configured protection mechanism. Never downgrade from signed to unsigned merely because a token or client asks for it.

## 7. Validating Timestamps and Token Lifecycle

A signature can remain valid long after a token expires. Therefore, signature verification never replaces time validation.

| Claim | Meaning | Typical Validation Required |
| --- | --- | --- |
| `exp` | Expiration time | Reject when current time reaches or exceeds `exp`, accounting for profile clock skew |
| `nbf` | Not-before time | Reject prior to `nbf`, accounting for permitted clock skew |
| `iat` | Issued-at time | Sanity check, not unreasonably far in the future; enforce max token age if profile requires |
| `jti` | JWT ID | Usable for auditing, revocation, or anti-replay when paired with backing state tracking |

`iat` does not define token expiration on its own. Presence of `jti` also does not automatically make a token single-use; the resource server needs state storage or an appropriate anti-replay mechanism to enforce one-time use.

`exp`, `nbf`, and `iat` use NumericDate per RFC 7519, i.e., seconds from the Unix epoch. Never interpret them as datetime strings or milliseconds unless the profile specifies an explicit conversion.

Allowed clock skew should be small and explicitly configured. Allowing excessive skew lets expired tokens remain accepted longer than intended.

## 8. Validating Claim Schema and Semantics

Once a token passes cryptographic and basic contextual checks, the consumer must confirm the Claims Set satisfies the contract:

- All required claims per token profile and API are present.
- Exact JSON data types; no arbitrary type coercion.
- Values lie within valid ranges, formats, and size limits.
- No duplicate claim names per safe parser rules.
- Custom claims interpreted strictly per issuer and profile.
- Cross-claim relationships are consistent, e.g., tenant and resource context.

Example of a validly signed token where `exp` is a string:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "exp": "1893456900",
  "tenant_id": "tenant_17"
}
~~~

If the profile mandates NumericDate, `exp` must be a JSON number. A string containing digits is not equivalent to a number. Consumers should not coerce types to turn a schema-invalid token into a valid one.

Custom claims like `tenant_id`, `roles`, or `permissions` require a contract defining issuing source, type, semantics, and scope. Familiar-looking claim names do not guarantee identical semantics across issuers.

## 9. Authorization: A Valid Token May Still Be Unauthorized for an Action

Token authentication answers whether a request carries an acceptable token for the API. Authorization answers whether the subject is allowed to execute a specific action on a specific resource.

Suppose a valid token contains:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "exp": 1893456900,
  "tenant_id": "tenant_17",
  "scope": "orders:read"
}
~~~

The token is acceptable at the orders API. Yet if the user invokes:

~~~text
GET /orders/order_999
~~~

The API still needs to verify:

1. Does the scope permit reading orders?
2. Does the order belong to `tenant_17`?
3. Is the user permitted to view that specific order based on ownership/sharing rules?
4. Is the order in a readable state?
5. Do any additional policies apply to this resource?

If the order belongs to a different tenant, the request must be denied even though signature, issuer, audience, and timestamps are all valid.

Never equate scopes with permission across all resources. Scopes generally constrain operation classes at the API level; object-level authorization still requires checking resource relationships and state.

## 10. End-to-End Verification Pipeline

A practical pipeline can be structured as follows:

~~~text
Receive JWT
   |
   v
Validate structure, size, and supported token format
   |
   v
Determine expected profile/issuer from trusted config
   |
   v
Read untrusted header for allowlist lookup
   |
   +--> Is alg permitted?
   +--> Is kid in issuer's key set?
   +--> Do key type/use match?
   |
   v
Verify JWS signature
   |
   v
Strictly validate iss and aud
   |
   v
Validate typ / token profile / purpose
   |
   v
Validate exp, nbf, iat, and token state if needed
   |
   v
Validate claim schema and semantics
   |
   v
Enforce scope, tenant, and resource permissions
   |
   v
Accept request or reject
~~~

Exact implementation order may vary by library and profile. Some header fields must be read early to select keys/algorithms, yet they remain untrusted data and must never broaden policy. Payload claims must never be used to grant access before the signature and token constraints are verified.

## 11. Example: Same Valid Signature, Different Acceptance Outcomes

Suppose issuer `https://identity.example.org` issues access tokens for two APIs:

- Profile API: `https://api.profile.example.org`
- Orders API: `https://api.orders.example.org`

Token A:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.profile.example.org",
  "exp": 1893456900,
  "scope": "profile:read"
}
~~~

Token B:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user_42",
  "aud": "https://api.orders.example.org",
  "exp": 1893456900,
  "scope": "orders:read"
}
~~~

Assume both tokens carry valid signatures under the issuer's key and remain unexpired:

| Receiver | Token A | Token B |
| --- | --- | --- |
| Profile API | Acceptable if remaining checks pass | Rejected due to wrong audience |
| Orders API | Rejected due to wrong audience | Acceptable if remaining checks pass |

Both tokens have valid signatures. The difference lies in usage context: audience and scope. If an API checked only the signature while skipping `aud`, Token A could be misused at the Orders API.

## 12. Proof of Possession and Sender-Constrained Tokens

A JWT bearer token can typically be used by any party holding it. A valid signature does not prove the current request came from the original client that received the token.

In certain architectures, tokens must be bound to proof of possession of a sender key or certificate (*sender-constrained tokens*). Examples:

- **Mutual TLS (mTLS) certificate-bound access tokens:** the token is bound to a client certificate; the resource server verifies the TLS connection and binding claim per profile.
- **Demonstrating Proof of Possession (DPoP):** the client sends a proof signed with its corresponding private key; the resource server validates the proof, token binding, and constraints such as HTTP method/URI per specification.

These mechanisms add proof about the request sender. They do not replace verifying the token signature, issuer, audience, timestamps, or resource authorization.

If a system does not use sender constraints, understand the risk of stolen bearer tokens and restrict lifetimes, scopes, storage locations, and transport channels accordingly.

## 13. Scenarios Requiring Rejection Despite a Valid Signature

| Scenario | Reason for Rejection |
| --- | --- |
| Verification key does not belong to a trusted issuer | Cannot establish valid issuing provenance |
| `alg` not in allowlist | Algorithm policy violation |
| `iss` does not match configured issuer | Wrong issuing source |
| `aud` does not contain current API | Token intended for another resource |
| Token is an ID token yet endpoint expects an access token | Wrong token type/purpose |
| `exp` has passed | Token expired |
| `nbf` has not been reached | Token not yet active |
| Missing mandatory claim per profile | Fails contract |
| Claim has wrong type or semantics | Invalid Claims Set |
| Scope does not authorize operation | Lacks functional permission |
| Resource belongs to another tenant | Lacks permission on resource |
| Account state or entitlement revoked | No longer meets active policy |
| Sender constraint mismatch | Request fails proof-of-possession check |

These scenarios demonstrate that the signature is one protective layer in the pipeline, not an unrestricted license to use a token everywhere.

## 14. Multi-Layer Validation Testing

Test each condition individually as well as the end-to-end outcome:

| Test Case | Signature | Context/Claims | Result |
| --- | --- | --- | --- |
| Token matches issuer, audience, profile, unexpired | Valid | Valid | May proceed to authorization |
| Payload modified after signing | Invalid | Irrelevant | Reject |
| Signature valid under untrusted key | Mathematically valid | Wrong source | Reject |
| Valid signature, wrong audience | Valid | Wrong audience | Reject |
| Valid signature, wrong token type | Valid | Wrong profile | Reject |
| Valid signature, expired token | Valid | Invalid time | Reject |
| Valid signature, missing required claim | Valid | Invalid schema | Reject |
| Valid signature, insufficient scope | Valid | Lacks permission | Reject operation |
| Valid signature, cross-tenant resource | Valid | Wrong resource permission | Reject operation |
| Bearer token replayed by another client when sender constraint required | Valid | Proof/binding mismatch | Reject |

Beyond isolated cases, test token substitution across issuers, audiences, and token types; key rotation; nonexistent `kid`; unsupported `alg`; and malformed or unavailable JWKS endpoints.

## 15. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Calling verify-signature and immediately accepting | Wrong-audience, expired, or wrong-type tokens accepted | Build validation per token profile |
| Trusting `alg` from the header | Can accept weak algorithms or wrong key types | Configured algorithm allowlist |
| Sharing one keystore across all issuers | Valid key, misattributed source | Bind keys to issuers |
| Fetching arbitrary `jku`/`x5u` from token | Risk of trusting sender-controlled keys | Use configured key sources |
| Skipping `aud` | Tokens for other APIs accepted | Validate audience strictly |
| Failing to distinguish access tokens from ID tokens | Cross-JWT confusion | Validate token type and profile |
| Checking only `iat` without checking `exp` | Tokens can be used past lifetime | Enforce full lifecycle checks |
| Assuming `jti` automatically stops replay | Tokens can still be replayed | Maintain state/replay-protection store |
| Treating scopes as permission on every resource | Cross-tenant or cross-object access | Enforce resource-level authorization |
| Assuming signature guarantees business correctness of claims | Misissued or over-privileged tokens still accepted | Control issuance workflows and claim sources |

## 16. Key Takeaways

A valid JWS signature proves the signed data was not altered and matches the verification key used. To conclude a token is usable, the resource server must also verify that the key belongs to a trusted issuer and validate algorithm, token type, audience, timestamps, schema, and claim semantics.

Even when a token passes full validation, the API must still enforce authorization for the specific action and resource. For bearer tokens, a signature also does not prove the current request sender is the legitimate subject; when required, use sender-constraint mechanisms like mTLS or DPoP.

**Never stop at the question "is the signature valid?" Determine whether the token was issued by a party you trust, intended for the right API, used for the right purpose, currently valid, and authorized for the current action.**

## References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signing input, protected header, and JWS signature verification flow.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): Claims Set, `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`, and NumericDate.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): validating algorithms, issuer/audience, token types, and preventing cross-JWT confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and token-type identification via `typ`.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): binding access tokens to client certificates.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession mechanism for access tokens.
