# Rules for Rejecting Unsupported Claims or Parameters

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Token Contracts  
> **Scope:** Rules for handling JWT data and features at the protocol/system level, independent of Java, Spring, or any specific framework.

A system receiving JWTs may encounter claims or JOSE parameters it has never seen before. For example, the issuer adds a **tenant_region** claim, a JWT carries a **crit** header requiring a new extension, or a token uses a serialization format the API does not support. If the recipient blindly ignores every unknown field, it may silently bypass a security condition. If it rejects every unknown field, the system easily breaks whenever the issuer adds metadata irrelevant to the recipient.

A token contract must clearly distinguish:

- **Unrecognized claim:** a payload attribute the recipient does not understand yet.
- **Known but invalid claim:** missing, wrong type, out of domain, or violating the contract.
- **Unrecognized JOSE header parameter:** a parameter in the protected/unprotected header that the implementation does not support.
- **Unsupported feature or format:** an algorithm, serialization, compression, nested JWT, or extension the recipient does not implement.
- **Critical parameter:** an extension marked as mandatory to understand and process.

These cases do not share the same handling. The safe rule is **ignore data only when it genuinely has no security impact and ignoring it is allowed by the standard/contract; reject whenever the semantics demanded by the token cannot be fully enforced**.

## 1. Distinguishing Unknown Claims, Invalid Claims, and Unsupported Features

### 1.1. Unrecognized Claims

A JWT payload is a Claims Set. Per RFC 7519, when a recipient encounters a claim it does not understand, it must **reject the JWT or ignore that claim**. A recipient **must not use an ununderstood claim to make decisions**.

Example:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": "https://api.orders.example.com",
  "exp": 1794800600,
  "tenant_region": "ap-southeast"
}
~~~

If the orders API does not use **tenant_region**, the contract allows ignoring it, and all mandatory claims are valid, the API may proceed. However, the API must not infer regional access privileges from a claim it does not understand.

Conversely, if the issuer adds an unknown claim meaning “allow access only if the device is managed,” older recipients do not understand that condition. If the issuer expects the new constraint to be enforced, the token profile/contract and compatibility mechanism must change; you cannot merely add a claim and assume every recipient will enforce it.

### 1.2. Known but Invalid Claims

Claims that are known yet violate the contract must be rejected, never treated as optional metadata:

| Case | Example | Handling |
|---|---|---|
| Missing mandatory claim | Profile requires **exp**, token omits exp | Reject |
| Wrong JSON type | **exp** is a string instead of NumericDate | Reject |
| Out-of-domain value | **token_use** only permits **access**, token carries **admin** | Reject |
| Empty/out-of-bounds value | Empty **sub** or overly long **jti** | Reject per schema |
| Conflicts with contract | **aud** does not contain receiving API | Reject |
| New unsupported enum value | Claim **assurance_level** holds a value unknown to policy | Reject if the claim participates in security decisions |

Never turn a wrongly typed claim into an ignored claim. For example, if **exp** has the wrong type, the recipient cannot treat it as “token has no exp” and proceed; that violates the time contract.

### 1.3. Unsupported Features or Formats

A token may demand processing the recipient does not implement:

- An **alg** algorithm or JWE **alg + enc** pair outside the allowlist.
- A JOSE header extension marked critical that the recipient does not understand.
- JWS/JWE JSON Serialization when the endpoint only supports Compact Serialization.
- Detached payloads or unencoded payloads when unsupported by the recipient.
- Nested JWT when disallowed by the contract or when the recipient does not know the layer order.
- JWE compression or an unsupported content encryption method.

If the format's full semantics cannot be executed, the recipient must reject. Never skip encryption, signature verification, or mandatory extensions.

## 2. Policy for Unrecognized Claims

### 2.1. When Can a Claim Be Ignored?

An unrecognized claim may be ignored only when all of the following hold:

1. The claim is not part of the token profile/contract's mandatory claim set.
2. The claim does not participate in validating issuer, audience, expiration, token type, permissions, or other security constraints at the recipient.
3. The applicable standard/profile allows ignoring that claim.
4. Ignoring it does not cause the recipient to behave differently from the issuer's security intent.

Example: the issuer adds **preferred_language** for UI localization; the orders API does not use this claim in access decisions. If the contract permits extended claims, the API may ignore it.

### 2.2. When Must It Be Rejected?

Reject the JWT if:

- The unknown claim belongs to a mandatory set the recipient must understand.
- The contract enforces a claim-name allowlist and the token contains an unlisted claim.
- The unknown claim is part of a mandatory profile/extension defining token semantics.
- A known claim has the wrong type, wrong format, or out-of-range value.
- It cannot be determined whether ignoring the claim alters a security decision.

For claims governing permissions, tenant, identity, authentication assurance, or device posture, avoid an “ignore if unknown” mode. Define explicit schemas and versioning instead.

### 2.3. Never Use an Ununderstood Claim to Grant Permissions

Suppose a token contains:

~~~json
{
  "sub": "user-42",
  "permissions": ["orders:read"],
  "emergency_admin": true
}
~~~

If the API does not know what **emergency_admin** means, it must never interpret this claim as administrative privilege or use it to bypass authorization checks. If a claim is outside the contract, either ignore it per policy or reject the token; all authorization decisions must rest on defined claims and policies.

### 2.4. Unknown Claims and Contract Versioning

When introducing a new claim, issuer and recipients must agree:

- Is the new claim optional or mandatory?
- Can legacy recipients ignore it?
- Does the new claim affect authorization or acceptance conditions?
- Which token profile/version requires the new claim?
- What is the rollout sequence and when will legacy recipients be retired?

If a new claim changes security semantics, create a new contract/profile version or a distinguishable new token type. Never silently change the meaning of an existing claim or rely on a new claim that legacy recipients are unaware of.

## 3. JOSE Header Parameters: Unknown vs. Critical

### 3.1. Non-Critical Header Parameters

A JOSE header may contain standard or extension parameters. Under JOSE rules, a header parameter unrecognized by an implementation may be ignored **unless it is listed in the critical header parameter list**. However, a token profile or contract may impose a stricter policy and reject parameters outside an allowlist.

Example header:

~~~json
{
  "alg": "RS256",
  "kid": "signing-2026-01",
  "x-display-hint": "compact"
}
~~~

If **x-display-hint** is metadata that does not affect token protection and is not in **crit**, the implementation may ignore it per rules/profile. The recipient must never assign security meaning to it.

### 3.2. Header Parameters Marked Critical

The **crit** parameter lists header parameters that the recipient is required to understand and process. If the recipient does not understand any listed parameter, it must reject the JOSE object.

Example:

~~~json
{
  "alg": "RS256",
  "kid": "signing-2026-01",
  "crit": ["example-policy"],
  "example-policy": "strict-v2"
}
~~~

If the recipient does not support **example-policy**, it must reject. Never ignore **crit** and verify the signature as if the extension did not exist.

A valid critical header parameter must be processed correctly:

- **crit** must be an array of parameter names per JOSE syntax.
- Every listed name must actually be present in the appropriate JOSE Header.
- The recipient must understand and implement the semantics of each listed parameter.
- If a critical parameter is unsupported or malformed, reject.
- Do not mark a parameter as critical merely to signal importance; it must genuinely alter how the object is interpreted or processed.

### 3.3. Handling Table for Common Headers

| Header parameter | Role | If unsupported or invalid |
|---|---|---|
| **alg** | JWS/JWE algorithm | Reject if missing, unrecognized, or outside allowlist |
| **enc** | JWE content encryption algorithm | Reject if JWE uses an unsupported enc |
| **typ** | Object type / token profile | Reject if it does not match the token type accepted by the endpoint |
| **cty** | Content type, may indicate nested JWT | Reject if profile requires semantics unsupported by recipient |
| **kid** | Key identifier hint | Reject if no matching key is found in trusted sources after bounded refresh |
| **crit** | List of critical extensions | Reject if malformed or contains an ununderstood extension |
| **b64** | Controls Base64url payload encoding in the corresponding JWS extension | If required value/semantics are unsupported, reject; this extension must follow critical rules |
| **zip** | Compression in JWE | Reject if unsupported or disallowed by profile; enforce decompression limits |
| **jku / x5u** | URIs referencing key/certificate sources | Never fetch arbitrary URIs; reject if profile requires use without a trusted source |
| **x5c** | X.509 certificate chain | Process only if profile supports it with chain/trust-anchor validation rules; never trust merely because attached |
| **epk** | Ephemeral public key in some JWE key agreement modes | Reject if required by algorithm/profile but unsupported by recipient |

This list does not replace the JOSE/JWA registry. Specific handling depends on object type, protected/unprotected header placement, and profile. The key principle is **never treat mandatory algorithm parameters as ignorable metadata**.

### 3.4. Distinguishing Ignoring a Parameter from Ignoring Semantics

A non-critical parameter may be ignored when permitted by the standard and when it does not alter how the recipient protects or interprets the token. However, if a parameter dictates how to verify, decrypt, decompress, or process claims, the recipient must not ignore those semantics.

Examples:

- Ununderstood non-security display hint: may ignore if profile allows.
- Ununderstood **crit** extension requiring device checks: must reject.
- Unsupported **alg**: must reject.
- Unsupported JWE **enc**: must reject.
- Unsupported **b64=false** or detached payload extension: must reject instead of parsing as standard Compact JWS.

## 4. Rejecting Unsupported Algorithms, Keys, and Data Sources

### 4.1. Unsupported Algorithms

Recipients must use a pre-configured allowlist. Never pick an algorithm solely from the **alg** value supplied by the token.

| Scenario | Handling |
|---|---|
| **alg** not in allowlist | Reject |
| **alg** missing in JWS/JWE form requiring it | Reject |
| Token uses **none** at an endpoint requiring signature/MAC | Reject |
| JWE uses unsupported **alg** or **enc** | Reject |
| Algorithm is supported but incompatible with key type | Reject |
| Verification fails with selected algorithm | Reject; do not try another algorithm |

Never fall back from RS256 to HS256, from JWE to JWS, or from signature verification to skipping signatures. Such fallbacks turn misconfigurations or invalid tokens into security downgrade opportunities.

### 4.2. Unsupported or Missing Keys

The following cases must be handled safely:

- **kid** not found in trusted JWKS: may refresh JWKS per bounded policy; if still missing, reject.
- Key has incompatible **kty**, **alg**, **use**, or **key_ops**: reject.
- Key is revoked or marked compromised: reject, even if the token has not expired.
- JWKS source unavailable: apply defined availability/cache policy; never switch to a token-specified URL.
- Duplicate key identifiers or conflicting key metadata: reject or apply defined conflict rules; never pick randomly.

### 4.3. Token-Supplied URLs and Certificates

Headers like **jku**, **x5u**, or **x5c** may relate to key/certificate distribution. They do not establish trust by themselves.

- Never fetch **jku/x5u** from arbitrary URLs in unverified tokens; doing so can enable SSRF or cause the system to trust attacker-controlled keys.
- If a profile permits key references, use only sources bound to the issuer/contract and apply network, redirect, DNS, and cache controls.
- Never treat an attached **x5c** as a trusted certificate merely because the chain parses; verify the chain, key usage, validity period, and trust anchor per policy.
- Never fall back to a secondary key source outside the allowlist when the primary source fails.

## 5. Unsupported Formats and Serializations

### 5.1. Compact and JSON Serialization

JWS/JWE may use Compact Serialization or JSON Serialization per standards. A receiving endpoint may implement only one form.

| Format | Characteristics | Behavior when unsupported by contract |
|---|---|---|
| JWS Compact | Three dot-separated parts | Reject if endpoint accepts only another form |
| JWE Compact | Five dot-separated parts | Reject if JWE Compact is unsupported |
| JWS JSON Serialization | JSON representation, may support multiple signatures | Reject if contract allows Compact only |
| JWE JSON Serialization | JSON representation, may have multiple recipients | Reject if contract allows Compact only |
| Detached/unencoded payload | Payload omitted from standard Compact position or not Base64url-encoded per extension | Reject if full semantics are unsupported |
| Nested JWT | One JOSE object containing another JWT | Reject if no nested verification profile/logic exists |

Never guess a format from part of a string and try multiple parsers until one accepts. The contract must declare permitted serializations, and the parser must reject all others.

### 5.2. Detached Payloads and the b64 Extension

JWS can use the **b64** extension to change payload representation; unencoded payloads are indicated by **b64=false** and must obey the corresponding critical header rules. Some configurations also use detached payloads.

If the recipient does not support the extension or lacks the external payload to verify, it must reject. Never interpret the token as standard Compact JWS, since the signed input and verified data would diverge.

### 5.3. Compression and Decompression Limits

JWE may carry a **zip** parameter per the compression extension. If the recipient does not support the declared compression algorithm, reject. If supported:

- Enable only when required by the profile/contract.
- Bound decompressed plaintext size and compression ratio.
- Bound CPU, memory, and processing time.
- Avoid decompressing before completing required authentication steps in the JWE workflow.
- Prevent small compressed inputs from expanding into huge payloads (decompression bombs).

If the system does not need compression, the simplest rule is to reject JWEs containing **zip** rather than expanding the attack surface.

## 6. Fail-Closed and No-Fallback Principles

### 6.1. What Does Fail-Closed Mean in a Token Contract?

Fail-closed means **whenever it cannot be established that a token satisfies the full contract, grant no authorization based on that token**. Examples:

- Ununderstood critical header extension → reject.
- Signature verification fails → reject.
- No trusted key found → reject.
- Ununderstood mandatory claim or security-relevant claim → reject.
- Unsupported serialization/profile → reject.
- Unable to determine revocation state when policy mandates online checks → handle per defined fail-closed policy, typically reject.

Fail-closed does not mean every system error must crash the entire service. Controlled authentication errors, bounded trusted caches, or dedicated fallback mechanisms may be used. However, never turn an inability to understand a token into a “valid” result.

### 6.2. Do Not Retry Alternatives Until One Succeeds

Never implement logic like:

~~~text
try parse as JWS
if failed: try as JWE
if failed: try another algorithm
if failed: skip unknown header
if failed: accept claims that were understood
~~~

This approach creates uncontrolled execution paths and leads to algorithm confusion, parser differentials, or bypassed security checks.

The flow should be:

~~~text
contract = select from trusted receiver configuration
format = require one of contract.accepted_formats
algorithm = require one of contract.allowed_algorithms
key = select only from contract.trusted_key_sources
profile = require contract.accepted_token_profile
critical_extensions = require all supported
verify/decrypt according to that exact contract
validate required claims and authorization
otherwise reject
~~~

Select the contract from the receiving endpoint's trusted configuration, never from unverified claims/headers.

### 6.3. Fail-Open Only by Explicit Design

Some systems may consider a fallback mode when a state service is unavailable, such as an introspection cache. If used, it must be strictly bounded:

- Cached data was already authenticated and remains within allowed TTL.
- The token has not yet expired against current time.
- Actions permitted during fallback are pre-defined.
- Time bounds, monitoring, and recovery plans are in place.

Never use fail-open to bypass signature, issuer, audience, token type, critical extensions, or mandatory claims. Those are core conditions of the token contract.

## 7. Error Handling and Caller Responses

### 7.1. Distinguishing Authentication Errors from Authorization Errors

| Outcome | Meaning | Conceptual response |
|---|---|---|
| Invalid signature, expired, wrong issuer/audience/type, invalid mandatory claim, or unsupported extension | No valid token for the receiving endpoint | Reject authentication; for OAuth Bearer, **401** with **invalid_token** per RFC 6750 may apply |
| Valid token but missing scope/permission for operation | Token authenticated but action is not permitted | Reject authorization; for OAuth Bearer, **403** with **insufficient_scope** when appropriate |
| Malformed token submission syntax or missing protocol transport | Request fails credential delivery rules | Return request error per applicable protocol |
| Mandatory state-verification service unavailable | Cannot complete policy-required check | Apply designed availability/fail-closed policy |

Exact status codes depend on protocol and context. Do not return **403** for every invalid token or **401** for every insufficient-permission case.

### 7.2. Do Not Leak Sensitive Details

Responses to callers should convey enough to know valid credentials must be re-sent, without disclosing:

- Which keys are active or which **kid** values are trusted.
- Internal algorithm details or JWKS sources.
- Which claims would pass policy.
- Payload contents or submitted token strings.
- Sensitive account/tenant state beyond protocol requirements.

In internal logs, record controlled reason codes such as **unsupported_critical_header**, **algorithm_not_allowed**, **claim_schema_invalid**, or **token_profile_mismatch**. Never log full bearer tokens, private keys, secrets, or sensitive data.

### 7.3. Observability and Alerting

Monitor these failure categories:

- Unknown claim rates by issuer/profile and sudden spikes after releases.
- Count of tokens carrying unsupported critical extensions.
- Algorithms/serializations/types outside allowlists.
- Missing **kid**, JWKS refresh failures, or invalid keys.
- Tokens with oversized payloads/headers, duplicate claims, or schema errors.
- Rejections broken down by contract version.

If an issuer begins sending a new extension and recipients start rejecting en masse, detect it early via telemetry to coordinate contract updates. Never resolve an outage by disabling critical header checks or loosening allowlists without review.

## 8. Process for Safely Extending a Contract

When an issuer wants to add a claim, header parameter, or token type:

1. **Identify purpose:** new metadata or security-impacting semantics?
2. **Determine standard:** registered claim/header parameter or custom extension? Must it be marked critical?
3. **Define schema:** data type, value domain, optionality, limits, and unsupported handling.
4. **Assess recipients:** must each API/client understand the extension or may it ignore it?
5. **Version:** if security semantics change, use a new token profile/contract version or a new token type.
6. **Compatible rollout:** update recipients before the issuer emits mandatory extensions; confirm readiness on both sides.
7. **Negative testing:** missing extension, wrongly typed extension, unsupported extension, and legacy versions.
8. **Monitor and retire:** track errors and plan sunsetting of old versions.

### 8.1. Example: Rolling Out an Optional Metadata Claim

The issuer wants to add **preferred_language** strictly for UI display:

- Current contract permits ignoring unrelated claims.
- Issuer can add the claim without altering security decisions.
- Legacy recipients ignore it; new recipients may use it for display.
- The claim is never used to grant permissions or select tenants.

This is a compatible extension if allowed by the profile and contract.

### 8.2. Example: Rolling Out a Mandatory Extension

The issuer wants to add a **device_assurance** extension requiring recipients to accept tokens only if the device meets an assurance level:

- Legacy recipients do not understand the extension and therefore cannot enforce the condition.
- Issuer must not emit tokens requiring the critical extension to legacy recipients.
- Deploy support for the extension across recipients first; test both valid and invalid values.
- Only once all recipients support it should the issuer emit tokens listing the extension in **crit**.
- If a recipient does not understand it or the extension is missing/invalid, the recipient rejects.

Never send a token carrying a mandatory condition while hoping legacy recipients will safely ignore it.

## 9. Rejection Test Matrix

| ID | Input | Contract condition | Expected outcome |
|---|---|---|---|
| R1 | Token with unrecognized metadata claim | Non-mandatory claim, profile allows ignoring, unused in decisions | May proceed after remaining checks |
| R2 | Unknown claim participating in authorization decision | Recipient does not support claim | Reject |
| R3 | Missing mandatory claim | Required by contract | Reject |
| R4 | Known claim with wrong type | Schema specifies concrete type | Reject |
| R5 | Enum claim with unsupported value | Value outside allowlist | Reject if claim has security significance |
| R6 | Unknown non-critical header parameter | Standard/profile allows ignoring and does not affect semantics | May ignore |
| R7 | Unknown header parameter listed in **crit** | Recipient does not support it | Reject |
| R8 | Malformed **crit** or lists absent parameter | Invalid JOSE header | Reject |
| R9 | **alg** outside allowlist | Contract permits specific algorithms only | Reject |
| R10 | Unsupported JWE **enc** | Contract permits defined enc only | Reject |
| R11 | **kid** missing after bounded JWKS refresh | No matching key | Reject |
| R12 | **jku** pointing to untrusted URL | No authorized key source | Do not fetch URL; reject if no trusted key can be selected |
| R13 | JWS JSON Serialization | Contract accepts Compact only | Reject |
| R14 | Detached/unencoded payload | Recipient does not support extension | Reject |
| R15 | JWE with **zip** when compression unsupported | Contract disallows zip | Reject |
| R16 | Nested JWT when contract disallows nesting | Accepts single-layer JWS only | Reject |
| R17 | Validly signed token with wrong profile | API accepts access tokens only, token is ID token | Reject |
| R18 | Mandatory introspection service unavailable | Policy requires online state | Reject or service error per policy; never auto-accept |

## 10. Rejection Policy Checklist

**Claims**

- [ ] Unknown claims distinguished from known schema-invalid claims.
- [ ] Unknown claims ignored only when standard/profile permits and they do not affect security decisions.
- [ ] Ununderstood claims never used to grant privileges or alter identity.
- [ ] Mandatory claims, security-relevant claims, and unsupported enum values handled explicitly.
- [ ] Schema/contract versioned whenever semantics change.

**JOSE Headers and Features**

- [ ] **crit** handled completely; unsupported critical extensions rejected.
- [ ] Non-critical header parameters ignored only when permitted by standard/profile.
- [ ] **alg**, **enc**, **typ**, **kid**, and key sources validated per contract.
- [ ] Arbitrary key URLs from tokens are never fetched.
- [ ] Serialization, detached payloads, nested JWTs, compression, and extensions accepted only when fully supported.

**Fail-Closed and Operations**

- [ ] No fallback to other algorithms, key sources, serializations, or token profiles.
- [ ] Authentication failures distinguished from insufficient permissions.
- [ ] Responses leak no internal details; logs contain no tokens/secrets.
- [ ] Telemetry exists per contract/profile along with negative tests for unsupported features.
- [ ] Rollout process precedes issuer emission of mandatory claims/extensions.

**Key takeaway:** Unknown claims may be ignored under JWT rules if unused in decisions and permitted by the profile. Critical headers, algorithms, keys, serializations, or mandatory semantics unsupported by the recipient must be rejected. **Failing to understand a security condition is never a reason to bypass that condition.**

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): Claims Set and handling unrecognized claims.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JOSE Header, **crit**, JWS serialization, and unencoded payload extension.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE Header, **crit**, **zip**, serialization, and authenticated encryption.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and key parameters.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms and related parameters.
- [RFC 7797 — JSON Web Signature (JWS) Unencoded Payload Option](https://www.rfc-editor.org/rfc/rfc7797): **b64** parameter and critical rules.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT verification practices, algorithm/key binding, and confusion prevention.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): Access token profile rules.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token error responses.
