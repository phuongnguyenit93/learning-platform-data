# `aud`: JWT Audience and String vs. String Array Forms

## 1. What Does `aud` Represent?

In a JSON Web Token (JWT), **`aud` (audience)** is a *registered claim* that identifies one or more **intended recipients** of the token. A recipient is typically an API, resource server, application, or principal responsible for processing the token, depending on the protocol using the JWT.

According to [RFC 7519, Section 4.1.3](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.3), when a JWT contains an `aud` claim, each principal processing the token must identify itself in the audience. If that principal is not listed in `aud`, the token must be rejected.

For example, an access token issued to call `inventory-api` might carry:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-7821",
  "aud": "https://api.example.com/inventory"
}
```

The `aud` value indicates that the token was issued for the resource identified as `https://api.example.com/inventory`. A payments API must not accept this token simply because the signature is valid or because the token came from the same issuer.

`aud` helps the recipient answer the question: **"Was this token issued for use at the exact resource or application that I represent?"** This claim is part of the token acceptance policy and helps prevent a token from being used at the wrong service (*token substitution* or *cross-service token use*).

## 2. Two Valid Forms of `aud`

RFC 7519 defines each audience value as a `StringOrURI`. The `aud` claim can be represented in two JSON forms:

### Form 1: A Single String

When a JWT has only one audience, `aud` can be a single string:

```json
{
  "aud": "https://api.example.com/inventory"
}
```

This form is appropriate when the token is intended for only one specific API or receiving application.

### Form 2: An Array of Strings

When a JWT has multiple audiences, `aud` is represented as an array of strings:

```json
{
  "aud": [
    "https://api.example.com/inventory",
    "https://api.example.com/reporting"
  ]
}
```

This token declares two intended recipients. Each recipient processing the token must find its own identifier in the array; a service not named in the array must reject the token.

| JSON form | Meaning | How the recipient checks |
| --- | --- | --- |
| `"aud": "inventory-api"` | Single audience | Compare string against the service's audience identifier |
| `"aud": ["inventory-api", "reporting-api"]` | Multiple audiences | Check whether the service's identifier is an element of the array |
| `"aud": []` | No recipients listed | No audience matches; reject |
| `"aud": 123` | Invalid data type | Reject invalid token |
| `"aud": {"name": "inventory-api"}` | Invalid data type | Reject invalid token |

An application receiving JWTs should properly handle both the string and array-of-strings forms if the profile or protocol it supports allows both. Do not assume `aud` is always an array or always a string. A specific profile may impose stricter rules; in that case, follow that profile.

## 3. `StringOrURI` and Exact Audience Comparison

Each audience is a `StringOrURI` value per [RFC 7519, Section 2](https://www.rfc-editor.org/rfc/rfc7519#section-2):

- The value is represented as a JSON string.
- The string can be a URI or another string identifier.
- If the string contains a colon (`:`), it must conform to URI syntax.
- Value comparison is case-sensitive; do not automatically normalize before comparing.

Suppose an API is configured with the expected audience:

```text
https://api.example.com/inventory
```

| Value in token | Matches? | Explanation |
| --- | --- | --- |
| `https://api.example.com/inventory` | Yes | Exact match |
| `https://api.example.com/inventory/` | No | Extra trailing `/` |
| `https://API.example.com/inventory` | No | Different letter casing |
| `http://api.example.com/inventory` | No | Different scheme |
| `https://api.example.com/inventory-v2` | No | Different path |
| `https://api.example.com/inventory?mode=read` | No | Extra query string |
| `https://api.example.com.evil.test/inventory` | No | Different hostname |

Therefore, do not use `startsWith`, `endsWith`, `contains`, fuzzy matching, or arbitrary hostname checks to validate the audience. Also do not lowercase values, strip `/`, URL-decode, or normalize URIs before comparing. The audience identifier agreed upon by integrating parties must be kept intact and matched exactly.

`aud` does not have to be a network-reachable URL. A system may use an identifier like `inventory-api` or a stable URI. What matters is that the issuer and recipient agree on the same identifier, and that identifier is configured in the recipient's trust policy.

## 4. How the Recipient Determines Whether a Token Is Meant for It

Each API or application must know its **audience identifier** ahead of time. This value comes from deployment configuration or a managed integration contract, never from arbitrary request data.

Basic validation rules:

1. Verify the JWT structure and cryptographic protection according to the profile in use.
2. Read the `aud` claim from the verified claims.
3. Confirm the claim is present if policy or the profile requires an audience.
4. If `aud` is a string, compare it strictly against the expected audience identifier.
5. If `aud` is an array, check whether any string element exactly matches the expected audience identifier.
6. Reject if the claim has the wrong type, is missing when required, has no matching element, or violates profile-specific rules.

Pseudocode example:

```text
EXPECTED_AUDIENCE = "https://api.example.com/inventory"

function audienceMatches(claims):
    if claims.aud is missing:
        return false

    if claims.aud is a string:
        return claims.aud == EXPECTED_AUDIENCE

    if claims.aud is an array:
        if any element is not a string:
            return false

        return EXPECTED_AUDIENCE is an exact element of claims.aud

    return false

function acceptRequest(token):
    claims = verifyTokenAndReadClaims(token)

    if verification failed:
        reject("invalid token")

    if not audienceMatches(claims):
        reject("token was not issued for this recipient")

    # Continue checking issuer, timestamps, token type, and permissions.
    acceptOnlyIfAllRemainingPolicyChecksPass(claims)
```

This is policy-illustrating pseudocode, not a specific library's API. The example requires `aud` to be present, which is an appropriate choice for an API needing audience restriction. RFC 7519 treats `aud` as an optional claim at the generic JWT level, so a system that does not require it must define its alternative policy clearly. If a protocol or profile mandates `aud`, a missing claim must result in rejection.

## 5. What Does a Matching Audience in an Array Mean?

Under the general rules of RFC 7519, if a JWT contains an audience array, the principal processing the token must be identified in that list. For example:

```json
{
  "aud": [
    "https://api.example.com/inventory",
    "https://api.example.com/reporting"
  ]
}
```

- `inventory-api` may continue processing the token if its expected identifier is the first element and all other checks pass.
- `reporting-api` may continue processing the token if its expected identifier is the second element and all other checks pass.
- `billing-api` must not process this token if its identifier is not in the array.

Matching an element only establishes that the token was declared for that recipient. It **does not by itself grant authorization** for all operations, nor does it mean all services listed together in the array share the same access permissions.

Some profiles or systems may require a token to have strictly one audience to reduce its blast radius and confusion risk. That policy is stricter than the general JWT rule and must be enforced consistently on both the issuer and recipient sides. Do not assume that multi-element audience arrays are valid in every protocol.

## 6. Distinguishing `aud` from Other Claims and Metadata

`aud` often appears alongside other claims, but each claim answers a distinct question:

| Claim / metadata | Question | Example |
| --- | --- | --- |
| `iss` | Who issued the token? | `https://identity.example.com/` |
| `sub` | Which subject is the token about? | `user-7821` |
| `aud` | Who is the intended recipient of the token? | `https://api.example.com/inventory` |
| `scope` | Which operation scopes does the token allow per protocol/policy? | `inventory.read inventory.write` |
| `client_id` | Which client application requested the token in certain OAuth profiles? | `warehouse-portal` |
| HTTP `Host` | Which host was the current request sent to? | `api.example.com` |

Key points to remember:

- **`iss` does not replace `aud`:** the same issuer can mint tokens for multiple APIs. An API must still verify the token is meant for it.
- **`sub` does not replace `aud`:** identifying the user or subject does not indicate which service the token was issued to call.
- **`scope` does not replace `aud`:** a token carrying `inventory.read` scope but issued for another API must not be accepted automatically at `inventory-api`.
- **`client_id` is not synonymous with `aud`:** the client is the application requesting or using the token; the audience is the intended recipient of the token. The two values can differ.
- **HTTP `Host` does not confirm audience:** do not treat the request hostname as a trusted value to decide whether a token is valid. Use the audience identifier configured for the resource.

## 7. `aud` in Access Tokens vs. ID Tokens

The exact semantics of the audience depend on the protocol or profile producing the JWT.

### JWT Access Tokens

For access tokens, the audience typically identifies the **resource server or API** that the client is permitted to call. For example, a token intended for `orders-api` should not be accepted at `payments-api` just because both APIs trust the same authorization server.

[RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068) mandates `aud` as a required claim in its access token profile. Access token recipients must verify the audience against the resource server's identifier. This is an example of a specific profile adding stricter requirements than generic JWT.

### OpenID Connect ID Tokens

In OpenID Connect, the `aud` of an ID token identifies the **OAuth 2.0 client** to which the ID token was issued. The client must verify that its own client ID is present in the audience. When an ID token contains multiple audiences, OpenID Connect specifies additional checks, including the use of `azp` where applicable.

Therefore, do not mechanically apply access token `aud` interpretation to ID tokens or vice versa. Identify the token type and follow the corresponding profile. See [OpenID Connect Core, Sections 2 and 3.1.3.7](https://openid.net/specs/openid-connect-core-1_0.html#IDToken) for the rules governing ID tokens.

## 8. Risks of Ignoring or Mischecking `aud`

Suppose an organization operates two APIs:

- `orders-api` handles orders.
- `payments-api` handles payments.

The authorization server issues tokens scoped per resource:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-7821",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read"
}
```

The token above was issued for `orders-api`. If `payments-api` checks only the signature and issuer while ignoring `aud`, the payments API could accept a token issued for a different purpose. In that case, the token can be used out of context; similarly named scopes or inconsistent authorization rules further heighten the risk of unintended access.

`payments-api` must require its own audience, such as `https://api.example.com/payments`. Tokens carrying the `/orders` audience must be rejected even if both the signature and issuer are valid.

### Common Implementation Mistakes

| Anti-pattern | Risk | Mitigation |
| --- | --- | --- |
| Only decoding the payload and reading `aud` | An attacker can craft a payload declaring the desired audience | Verify cryptographic protection before trusting claims |
| Skipping `aud` because the signature is valid | Tokens intended for another API can be replayed at this API | Validate audience against the receiving resource |
| Checking only substring or prefix matches | Forged audiences can be treated as matches | Perform exact full-value comparisons |
| Supporting only the array form | Single-audience string tokens are mishandled or wrongly rejected | Support both forms if allowed by the profile |
| Supporting only the string form | Multi-audience array tokens are mishandled | Handle arrays and inspect each element |
| Coercing numbers, objects, or other types to strings | Malformed data can slip past checks unexpectedly | Enforce strict data-type checks |
| Trusting audience derived from HTTP `Host` or client-sent headers | Clients can influence the identifier used to validate the token | Use the expected audience from trusted configuration |
| Treating audience as authorization | A token valid for the API can still exceed its scope/role | Check permissions independently after audience |
| Accepting any audience from the same issuer | Tokens become interchangeable across services | Bind each API to its allowed audience(s) |

## 9. Overall Processing and Verification Flow

The flow below illustrates an API validating a JWT access token with a mandatory audience:

```mermaid
flowchart TD
    A[Receive JWT] --> B[Check structure and verify cryptographic protection]
    B --> C{Token verified?}
    C -- No --> X[Reject]
    C -- Yes --> D[Read verified claims]
    D --> E{aud present and right type?}
    E -- No --> X
    E -- Yes --> F[Match expected audience exactly]
    F --> G{Matching audience found?}
    G -- No --> X
    G -- Yes --> H[Check issuer and timestamps]
    H --> I[Check token type and permissions]
    I --> J{All policy checks pass?}
    J -- No --> X
    J -- Yes --> K[Accept token for request]
```

The internal order may vary by library or protocol, but the acceptance decision must rest on verified claims and explicit policies. Some components may check issuer, timestamps, and audience within a single token-verification step.

For encrypted JWTs (JWE), the system must also handle cryptographic protection and the corresponding profile properly before using claims. Never treat merely decrypted data as authenticated data.

## 10. Audience Test Scenarios

Suppose an API accepts only audience `https://api.example.com/inventory` and the profile allows both string and array forms.

| Case | Expected outcome | Test objective |
| --- | --- | --- |
| `aud` is the exact matching string | Pass audience check | Valid single-string form |
| `aud` is an array containing the exact matching element | Pass audience check | Valid multi-audience form |
| `aud` is an array containing only other APIs' audiences | Reject | Cross-API isolation |
| `aud` is a nearly identical string with an extra `/` | Reject | Exact comparison |
| `aud` differs in letter casing | Reject | Case sensitivity |
| `aud` is missing when required by the profile | Reject | Mandatory claim |
| `aud` is a number, object, or `null` | Reject | Data-type validation |
| `aud` is an empty array | Reject | No matching recipient |
| `aud` is an array containing a non-string element | Reject under strict format policy | No type coercion |
| Correct audience, but invalid signature | Reject entire token | Never trust unverified claims |
| Correct audience, but expired token | Reject entire token | Independent time validation |
| Correct audience, but insufficient scope/role | Reject request | Audience does not grant permissions |

If the system supports multiple audiences, add tests confirming each API accepts only its own identifier, and verify any audience-count limits defined by the profile.

## 11. Key Principles to Remember

1. `aud` identifies the intended recipients of the JWT; the processing principal must be identified in the audience when this claim is used.
2. `aud` can be a single `StringOrURI` string or an array of `StringOrURI` strings.
3. Compare audience strictly and case-sensitively; do not normalize URIs or use partial matching.
4. Expected audience identifiers must come from trusted configuration or integration contracts.
5. Verify cryptographic protection and inspect `aud` on verified claims; never trust values merely read from an unauthenticated payload.
6. `aud` does not replace `iss`, `sub`, lifetime, token type, scopes, or authorization checks.
7. Interpret `aud` according to the token type and profile: access tokens typically target resource servers, whereas OpenID Connect ID tokens target clients.

### Standard References

- [RFC 7519 — JSON Web Token (JWT), Sections 2 and 4.1.3](https://www.rfc-editor.org/rfc/rfc7519): definitions of `StringOrURI` and the `aud` claim.
- [RFC 8725 — JSON Web Token Best Current Practices, Section 3.9](https://www.rfc-editor.org/rfc/rfc8725#section-3.9): requirement to validate application-specific audience.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): audience rules in the JWT access token profile.
- [OpenID Connect Core 1.0, Sections 2 and 3.1.3.7](https://openid.net/specs/openid-connect-core-1_0.html#IDToken): audience and ID token validation steps.

**Conclusion:** `aud` specifies who a JWT is intended for. The recipient must verify that its own identifier matches the audience string or an element in the audience array exactly per the applicable profile, then continue validating all remaining security conditions and access permissions.
