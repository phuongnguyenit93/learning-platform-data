# `at_hash` and `c_hash` When Required by the Flow or Profile

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **ID Token Validation** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication; understand authorization codes, PKCE, scopes, access tokens, and ID tokens; validate tokens, manage sessions, handle consent, refresh, and revocation; and defend against attacks across web, mobile, and service applications.

This is protocol-level security knowledge applicable across multiple platforms. The content does not depend on Java, Spring, or Spring Security.

In OpenID Connect (OIDC), an ID Token is a JWT issued by an OpenID Provider (OP) so that an RP can verify the authentication result. Certain OIDC flows can return an ID Token together with an authorization code or access token directly from the Authorization Endpoint. In those cases, the RP must ensure the ID Token and the accompanying artifacts belong to the same response and have not been swapped from other transactions. OIDC defines two hash claims for this binding: **`c_hash`** for the authorization code and **`at_hash`** for the access token.

These two claims are part of the signed ID Token contents. They allow the RP to recompute the hash from the code or access token received in the same response and compare it against the claim. When a flow or security profile requires the claim to be present, a missing claim is a validation failure; when the claim is present, the RP must validate it according to the corresponding rules. The mere presence of the claim must never be treated as sufficient proof to trust a token if its signature and other standard claims have not yet been verified.

After completing this lesson, learners can:

- Explain how `at_hash` and `c_hash` bind an ID Token to an access token or authorization code.
- Identify when OIDC Core requires these claims in an Authorization Endpoint response.
- Compute the hash value using the hash algorithm corresponding to the ID Token's JWS `alg`.
- Validate the claim when mandatory or whenever present in the token.
- Distinguish the role of `at_hash`/`c_hash` from JWT signatures, `nonce`, `state`, and PKCE.
- Safely handle missing claims, mismatched hashes, or indeterminable algorithms.

## Why Bind the ID Token to the Code and Access Token?

An ID Token, authorization code, and access token may be transmitted over different channels. An ID Token is a signed JWT; the code and access token are separate values issued by the OP/authorization server. If a client receives transaction A's ID Token but inadvertently pairs it with transaction B's code or access token, the client could process artifacts that do not belong to the same authorization outcome.

`c_hash` and `at_hash` create a cryptographic link between the ID Token and its corresponding value within the same authorization response:

- `c_hash` is the hash of the authorization code. The RP uses it to verify that the received code matches the code bound to the ID Token.
- `at_hash` is the hash of the access token. The RP uses it to verify that the received access token matches the token bound to the ID Token.

Because these claims reside inside the payload protected by the ID Token's signature, a party cannot swap the code/access token and modify the hash claim while preserving a valid OP signature. This mechanism detects tampering or accidental mixing of authorization response components.

Neither claim encrypts the code or access token, replaces signature validation, or makes an access token automatically valid at an API. They solely verify the relationship between an ID Token and its accompanying artifact within the OIDC context.

## What Are `at_hash` and `c_hash`?

| Claim | Bound Artifact | Used to Verify |
|---|---|---|
| `at_hash` | Access token | The access token in the same authorization response or token response corresponding to the ID Token |
| `c_hash` | Authorization code | The code in the same authorization response corresponding to the ID Token |

These claims are unpadded Base64url strings constructed from the left-most half of a hash output. The hash algorithm is chosen based on the ID Token's JWS signing algorithm (`alg`) per OIDC rules.

For example, for an ID Token signed with `RS256` or `ES256`, the corresponding hash algorithm is SHA-256. The SHA-256 digest is 32 bytes; take the first 16 bytes, then Base64url-encode them and omit `=` padding.

Both claims may appear in an ID Token payload as follows:

```json
{
  "iss": "https://identity.example",
  "sub": "user-1842",
  "aud": "web-client-123",
  "exp": 1893456000,
  "iat": 1893452400,
  "nonce": "n-82f...",
  "at_hash": "H7v2...base64url...Q",
  "c_hash": "m4P9...base64url...w"
}
```

This is an illustrative payload; the hash strings are not calculated from real tokens. The RP uses these claims only after verifying the ID Token's signature and trust conditions.

## When Are These Claims Required?

Whether `at_hash` or `c_hash` is needed depends on where the ID Token is issued and which artifacts are returned alongside it. Distinguish Authorization Endpoint responses from Token Endpoint responses.

### ID Token Returned from the Authorization Endpoint

In the Implicit Flow and Hybrid Flow, the OP can return the ID Token directly in the authorization response via the front-channel. When an ID Token is returned together with an access token or authorization code, the corresponding hash claim serves as the binding:

| Case | Requirement per OIDC Core |
|---|---|
| ID Token returned from Authorization Endpoint with access token | `at_hash` is required in the ID Token. |
| ID Token returned from Authorization Endpoint with authorization code | `c_hash` is required in the ID Token. |
| ID Token returned with both access token and authorization code | Both `at_hash` and `c_hash` are required. |

Hybrid Flow examples:

- `response_type=code id_token`: the authorization response contains a code and an ID Token; the RP validates `c_hash` in the ID Token against the received code.
- `response_type=code id_token token`: the authorization response contains a code, access token, and ID Token; the RP validates both `c_hash` and `at_hash`.
- `response_type=id_token token`: the authorization response contains an ID Token and access token; the RP validates `at_hash`.

These are the response types described in OIDC Core. For new implementations, prefer the Authorization Code Flow with PKCE per modern security best practices; response types returning tokens over the front-channel are mainly necessary to understand for legacy systems or profiles with specific requirements.

### ID Token Returned from the Token Endpoint

In the pure Authorization Code Flow (`response_type=code`), the authorization endpoint returns a code. The client exchanges the code at the Token Endpoint and receives an ID Token and access token in the token response. Per OIDC Core, `at_hash` is not required in an ID Token returned from the Token Endpoint; however, if the claim is present, the RP must validate it against the corresponding access token in the same token response.

`c_hash` is not a default requirement for an ID Token in the token response of a pure Authorization Code Flow, because the code was already sent to the Token Endpoint for exchange and the ID Token was not returned alongside the code in the authorization response. If a specific security profile or deployment contract imposes additional requirements, the RP must adhere to that profile.

### When a Security Profile Sets Stricter Requirements

An OIDC profile or deployment contract may require `at_hash`/`c_hash` in specific situations beyond OIDC Core's baseline minimum. The RP must read and enforce the selected profile. Never assume the claims are always mandatory in every flow, nor skip verifying them simply because the baseline flow does not mandate them.

Safe operational rules:

- If the flow/profile requires the claim and it is missing, reject verification.
- If the claim is present in the ID Token, validate it against the exact accompanying artifact.
- If the flow/profile does not require it and the claim is absent, do not manufacture an error solely for the missing claim.
- If the flow, ID Token issuance endpoint, or applicable profile cannot be determined, do not skip checks; determine the OIDC contract before trusting the outcome.

## How to Compute `at_hash` and `c_hash`

The computation rule for both claims is identical; only the input data differs. For `at_hash`, the input is the access token string. For `c_hash`, the input is the authorization code string.

General procedure:

1. Verify that the ID Token is a valid JWS and confirm the signing algorithm `alg` is permitted.
2. Select the hash function matching the JWS algorithm per OIDC rules.
3. Take the ASCII byte representation of the access token or authorization code exactly as received in the response.
4. Compute the hash over those bytes.
5. Take the left-most half of the hash output.
6. Encode those bytes using Base64url, omitting `=` padding.
7. Compare the result against the claim in the ID Token.

This can be expressed by the formulas:

\[
\text{at\_hash} = \text{BASE64URL} (\text{LEFT\_HALF} (H(\text{ASCII}(\text{access\_token}))))
\]

\[
\text{c\_hash} = \text{BASE64URL} (\text{LEFT\_HALF} (H(\text{ASCII}(\text{authorization\_code}))))
\]

Where `H` is the hash function corresponding to the ID Token's JWS `alg`. `LEFT_HALF` takes the first half of the hash digest bytes. Base64url uses the URL-safe alphabet and omits padding.

### Illustrative Algorithm Mapping Table

| JWS `alg` | Hash Function Used for Claim Hash |
|---|---|
| `RS256`, `PS256`, `ES256`, `HS256` | SHA-256 |
| `RS384`, `PS384`, `ES384`, `HS384` | SHA-384 |
| `RS512`, `PS512`, `ES512`, `HS512` | SHA-512 |

The table above illustrates common algorithm families. Systems must use the exact mapping specified by OIDC for the supported algorithms; never guess a hash from an algorithm name or accept algorithms outside the allowlist. For newer algorithms or specialized profiles, use an up-to-date OIDC/JWT library with explicit configuration.

Size example with SHA-256:

```text
SHA-256(access_token)         -> 32 bytes
Take first 16 bytes           -> 16 bytes
Base64url without padding     -> at_hash string
```

Do not hash the entire JWT ID Token string to produce `at_hash`; the input is the access token value. Likewise, `c_hash` is computed from the authorization code, not the callback URL or the entire authorization response. Do not use HMAC, do not hash a URL-encoded string, and do not append whitespace or newlines to the input.

## Claim Verification Flow

The RP must verify `at_hash`/`c_hash` in the context of the exact response and transaction. A processing sequence may include:

1. **Identify the response and flow.** Know whether the ID Token came from the Authorization Endpoint or Token Endpoint; determine which code/access token was returned in the same response; identify the OIDC flow and applicable profile.
2. **Determine the trusted issuer.** Only process ID Tokens from a configured OP or one discovered via trusted metadata.
3. **Check structure and algorithm.** Parse the JWT safely; accept only token types and JWS algorithms in the allowlist. Never let an arbitrary `alg` value permit weak algorithms or `none`.
4. **Verify the signature.** Fetch the appropriate key from the trusted issuer's JWKS; verify the signature before trusting the payload and hash claims.
5. **Validate standard OIDC claims.** Check `iss`, `aud`, `azp` when applicable, `exp`, `iat`, `nonce`, and other validation conditions required by the RP.
6. **Determine mandatory hash claims.** Based on the ID Token source, response type, and profile. If `at_hash` or `c_hash` is required and missing, reject.
7. **Compute and compare.** Use the exact access token/code from the same response, pick the hash per JWS `alg`, take the left half, and Base64url-encode without padding. Compare the full value against the claim.
8. **Proceed only if all checks pass.** On a mismatch or missing mandatory claim, do not use the ID Token to create a session and do not treat the accompanying code/access token as a valid response.

```mermaid
flowchart TD
    A[Receive ID Token and response artifacts] --> B[Identify flow, endpoint, and profile]
    B --> C[Check alg allowlist and verify signature]
    C --> D{Signature valid?}
    D -->|No| X[Reject response]
    D -->|Yes| E[Check iss, aud, exp, nonce, and standard claims]
    E --> F{Hash claim required?}
    F -->|Yes| G{Corresponding claim present?}
    G -->|No| X
    G -->|Yes| H[Compute hash from same-response code/access token]
    F -->|No| I{Hash claim present?}
    I -->|No| J[No check needed for absent claim]
    I -->|Yes| H
    H --> K{Values match?}
    K -->|No| X
    K -->|Yes| L[Accept token-response binding]
    J --> L
    L --> M[Continue flow and remaining checks]
```

Exact ordering may differ in standard libraries, but claims must never be trusted before verifying the signature and issuer context. Use a vetted OIDC library rather than rolling your own JWT parser or hash verification for production.

## Examples by Flow

### Hybrid Flow Returning Code and ID Token

The client sends `response_type=code id_token`. The authorization response contains a code and an ID Token. The RP verifies the ID Token's signature and standard claims, then computes `c_hash` from the authorization code received in the same response and compares them. If `c_hash` is required and missing or mismatched, the RP rejects the entire response.

```text
Authorization response:
  code = C123...
  id_token = JWT(... c_hash = HASH(C123...) ...)

RP:
  expected = BASE64URL(LEFT_HALF(H(ASCII("C123..."))))
  compare(expected, id_token.c_hash)
```

### Hybrid Flow Returning Code, Access Token, and ID Token

With `response_type=code id_token token`, the authorization response includes code, access token, and ID Token. The RP validates `c_hash` against the code and `at_hash` against the access token. Both values must come from the exact same response/transaction; never validate against a refreshed access token or a code from another tab.

### Implicit Flow Returning Access Token and ID Token

With a response type containing `id_token token`, the OP returns an ID Token along with an access token from the Authorization Endpoint. The RP validates `at_hash` against the access token returned in the same response. `c_hash` is not required when the response does not contain an authorization code.

The Implicit Flow exposes tokens over the front-channel and carries token-leakage risks in browsers/URLs. For new applications, prefer the Authorization Code Flow with PKCE and avoid choosing a flow merely to obtain `at_hash`/`c_hash`.

### Pure Authorization Code Flow

With `response_type=code`, the authorization endpoint returns only a code. The client validates `state`, exchanges the code at the Token Endpoint using the PKCE verifier (and client authentication if confidential). The Token Endpoint returns an ID Token and access token. `at_hash` is not required per OIDC Core in an ID Token returned from the Token Endpoint, but if present, the RP must validate it against the access token in the same token response. `c_hash` is not a default requirement of the code-only flow.

## Distinguishing from Other Protection Mechanisms

`at_hash` and `c_hash` do not replace other protection mechanisms in OAuth/OIDC:

| Mechanism | Binding | Verification Point |
|---|---|---|
| ID Token JWS signature | ID Token was issued by the issuer holding the matching signing key and payload was not modified | RP verifies signature with trusted key |
| `at_hash` | ID Token is bound to the accompanying access token | RP compares hash against access token in the corresponding response |
| `c_hash` | ID Token is bound to the accompanying authorization code | RP compares hash against code in the authorization response |
| `nonce` | ID Token is bound to the RP's authentication request | RP compares `nonce` claim against nonce stored in transaction |
| `state` | Authorization response is bound to the initiated request and session | Client verifies callback against transaction/browser session |
| PKCE | Authorization code is bound to the client holding `code_verifier` | Authorization server verifies verifier at Token Endpoint |

Even when `at_hash` is valid, the resource server must still validate the access token against the API contract: issuer, audience, signature or introspection, expiration, scopes, and business permissions. `at_hash` only proves the access token matches the ID Token in the response; it does not prove the token is still valid or authorized to call a specific API.

Similarly, a valid `c_hash` does not replace `state`, redirect URI, PKCE, or exchanging the code at the Token Endpoint. Codes must still be short-lived, single-use, and bound to the client/redirect URI.

## Common Errors and Handling

| Error | Possible Causes | Handling |
|---|---|---|
| Missing `c_hash` in a Hybrid response containing code and ID Token | OP does not comply with flow/profile requirements or response was mishandled | Reject response when claim is mandatory; log protocol error and inspect OP configuration. |
| Missing `at_hash` when ID Token is returned with access token from Authorization Endpoint | Response violates applicable OIDC/profile rules | Reject response when claim is mandatory. |
| Hash mismatch | Code/access token swapped, responses mixed up, wrong algorithm used, or byte/encoding mishandling | Abort login and API calls; inspect correlation ID, flow, `alg`, and token source without logging secrets. |
| Using SHA-256 for every `alg` | Ignoring hash mapping by JWS algorithm | Select hash function per OIDC mapping using a vetted library. |
| Hashing the entire JWT or callback URL | Wrong input data selected | Hash the exact access token or authorization code string received in the response. |
| Standard Base64 or keeping padding | Wrong encoding format compared to claim | Use Base64url and omit `=` padding. |
| Partial comparison or ignoring mismatches | May accept a tampered response | Perform full comparison, using constant-time comparison where appropriate. |
| Trusting hash claims before the ID Token signature | Attackers can forge an arbitrary payload | Verify signature and issuer before trusting claims. |
| Rejecting every ID Token missing `at_hash` | Misapplying flow requirements | Determine which endpoint issued the ID Token and whether the profile requires the claim; still validate if present. |
| Skipping the claim because Authorization Code Flow does not mandate it | May violate a requiring profile or ignore a claim emitted by the OP | If the claim is present, validate against the token response; enforce specific profile rules. |

When a mismatch is detected, the client should reject the response, create no application session, discard related artifacts, and prompt for a fresh authorization transaction if appropriate. Logs should record only internal error codes, issuer/client references, and correlation IDs; never log raw access tokens, authorization codes, or ID Tokens.

## End-to-End Example

A web application uses OIDC Hybrid Flow in a legacy system. The OP returns an authorization code, access token, and ID Token from the Authorization Endpoint.

1. The RP generates `state`, `nonce`, and a PKCE verifier/challenge; stores the transaction before redirecting.
2. The OP authenticates the user and returns code `C1`, access token `AT1`, and ID Token `ID1`.
3. The RP looks up the transaction by `state`, verifies session and issuer, and then verifies the ID Token's signature along with standard claims such as `iss`, `aud`, `exp`, and `nonce`.
4. Because the ID Token was returned alongside the code and access token from the Authorization Endpoint, the RP requires both `c_hash` and `at_hash` per OIDC Core.
5. The RP computes `c_hash` from exact code C1 and `at_hash` from exact access token AT1, using the hash matching ID1's JWS `alg`. The RP takes the left half, Base64url-encodes without padding, and compares the full values.
6. If both match, the RP proceeds with handling the code per the flow and using the access token for its intended purpose. The resource server still independently validates the access token before serving the API.
7. If either value mismatches, the RP rejects the response, creates no session, and logs an error without recording tokens or codes.

In a newer system, the team can migrate to the Authorization Code Flow with PKCE to avoid returning access tokens over the front-channel. When doing so, apply `at_hash`/`c_hash` rules according to the ID Token's issuing endpoint and actual profile rather than mechanically copying Hybrid Flow rules into a code-only flow.

## Key Takeaways

- `at_hash` binds the ID Token to the access token; `c_hash` binds the ID Token to the authorization code.
- For an ID Token returned from the Authorization Endpoint with an access token, OIDC Core requires `at_hash`; with a code, it requires `c_hash`; with both, both claims are required.
- In a pure Authorization Code Flow, the ID Token is typically returned from the Token Endpoint; `at_hash` is not mandatory per OIDC Core, though it must be verified if present. `c_hash` is not a default requirement of the code-only flow.
- The hash is selected by JWS `alg`, computed over the ASCII bytes of the exact access token/code, truncated to the left half, and Base64url-encoded without padding.
- Verify the signature and issuer before trusting claims; if required by the flow/profile and missing or mismatched, reject the response.
- `at_hash`/`c_hash` do not replace signatures, `nonce`, `state`, PKCE, or access token validation at the API.
