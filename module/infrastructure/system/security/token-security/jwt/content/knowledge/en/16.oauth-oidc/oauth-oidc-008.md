# at_hash and c_hash When Required by Protocol Flows

## 1. Purpose of at_hash and c_hash

OpenID Connect (OIDC) uses an ID Token to convey information about the authentication event and subject to the client. In certain flows, the Authorization Server returns the ID Token alongside an Access Token or Authorization Code directly at the Authorization Endpoint. When these values travel together in the same response, the client needs a way to verify that they truly belong to the same authentication transaction.

OIDC defines two claims in the ID Token for that purpose:

- **at_hash (Access Token hash):** binds the ID Token to the Access Token value returned in the same response.
- **c_hash (Code hash):** binds the ID Token to the Authorization Code value returned in the same response.

These two claims help the client detect when an artifact has been substituted with an artifact taken from another transaction. For example, an attacker might try to pair user A's valid ID Token with user B's Access Token, or swap the Authorization Code in the response. If the hash claim does not match the actual received value, the client detects the inconsistency.

**at_hash and c_hash are not signatures of the Access Token or Authorization Code.** They are hash values embedded inside the signed ID Token, thereby binding the corresponding artifact to the ID Token. Nor do they replace ID Token signature verification, issuer/audience/nonce checks, PKCE, state, or proper Authorization Code handling.

This content belongs to the Security - JSON Web Token (JWT) module, OAuth and OIDC chapter. The rules apply at the protocol level, independent of Java, Spring Security, or any specific library.

## 2. Distinguishing the Two Claims

| Claim | Bound Artifact | Input Value Used to Compute Hash | Goal |
| --- | --- | --- | --- |
| **at_hash** | Access Token | ASCII value of the Access Token | Detect Access Token substitution relative to the ID Token |
| **c_hash** | Authorization Code | ASCII value of the Authorization Code | Detect Authorization Code substitution relative to the ID Token |

Both claims are placed inside the **ID Token**, not inside the Access Token. The OIDC client verifies them when processing the corresponding response.

Points to remember:

- at_hash binds the exact Access Token value returned in the same response as the ID Token being verified.
- c_hash binds the exact Authorization Code returned in the same response as the ID Token being verified.
- Do not use an Access Token or Code from another session, refresh, or response to verify.
- Do not hash a JWT payload, signature, JWT header, or JSON response string.
- Do not use these claims to identify the user or grant API permissions.

## 3. Formula for Computing at_hash and c_hash

OIDC Core defines a structurally identical computation for both claims. The difference lies in the input value:

~~~text
digest = HASH(ASCII(artifact_value))
left_half = leftmost_half(digest)
hash_claim = BASE64URL(left_half)
~~~

Where:

- For at_hash, artifact_value is the Access Token value.
- For c_hash, artifact_value is the Authorization Code value.
- HASH is the hash function corresponding to the JWS algorithm used to sign the ID Token, per JWA's algorithm mapping.
- Only the **leftmost half** of the digest, measured in bits, is taken.
- BASE64URL is URL-safe Base64 per JOSE, without equals-sign padding.

For example, if the ID Token is signed using RS256, the hash function is SHA-256. SHA-256 produces a 256-bit digest; the first 128 bits are taken and Base64URL-encoded to produce at_hash or c_hash.

### 3.1. Algorithm Mapping and Output Lengths

Common JWS algorithm groups:

| ID Token JWS alg | Hash Function | Digest Length | Leftmost Half Taken |
| --- | --- | ---: | ---: |
| HS256, RS256, ES256, PS256 | SHA-256 | 256 bits | 128 bits |
| HS384, RS384, ES384, PS384 | SHA-384 | 384 bits | 192 bits |
| HS512, RS512, ES512, PS512 | SHA-512 | 512 bits | 256 bits |

This table illustrates algorithms with corresponding hash mappings defined in JWA. Do not guess a hash function from an algorithm name by heuristic. For extended signing algorithms lacking a profile-defined compatible mapping, check support and interoperability rules before using at_hash/c_hash; do not substitute an internal hash function of the signing algorithm on your own.

### 3.2. Do Not Use the Access Token's or JWE's Algorithm

The hash function is selected based on the **alg of the JWS signing the ID Token**, not based on:

- The internal format or algorithm of the Access Token.
- The content encryption algorithm of JWE.
- The JWE key management algorithm.
- An arbitrary hash function configured independently by the application.

If the ID Token is signed and then encrypted (nested JWT), the JWS algorithm of the ID Token signing layer must be used. Do not take the alg or enc of the outer JWE layer to compute hash claims.

### 3.3. Hashing the Exact Artifact Value

You must hash the exact octets of the ASCII representation of the received Access Token or Authorization Code:

- Do not re-URL-encode the value.
- Do not add or strip whitespace.
- Do not change letter case.
- Do not parse the Access Token and hash its payload or claims.
- Do not hash parameter names, equals signs, delimiters, or the entire callback URL.
- Do not Base64URL-decode inside the token before hashing.

The client must extract the parameter value after properly decoding the OAuth response serialization layer, then keep the artifact value untouched to compute the hash. Hash claim values are case-sensitive strings.

## 4. Base64URL and Result Comparison

After taking the leftmost half of the digest, the client must encode it using Base64URL per JOSE rules:

- Use the URL-safe alphabet: hyphen and underscore instead of plus and slash.
- Omit trailing equals-sign padding.
- Do not convert the resulting string to lowercase or uppercase.
- Exactly compare the string received in the ID Token with the recomputed string.

Common lengths:

| Hash Function | Bytes Taken from Half Digest | Unpadded Base64URL Length |
| --- | ---: | ---: |
| SHA-256 | 16 bytes | 22 characters |
| SHA-384 | 24 bytes | 32 characters |
| SHA-512 | 32 bytes | 43 characters |

Do not compare by decoding the claim back to a digest and ignoring encoding rules, unless the library has normalized and validated the format strictly per profile. The simplest approach is to use an OIDC/JOSE library that implements the exact algorithm and compares strings case-sensitively.

## 5. When Are at_hash and c_hash Required?

This is the most critical implementation point. at_hash and c_hash **are not mandatory in every ID Token**. OIDC Core specifies requirements based on the flow, response_type, and endpoint returning the ID Token.

### 5.1. Implicit Flow

In the Implicit Flow, tokens are returned directly from the Authorization Endpoint.

| response_type | Returned Values | at_hash Rule |
| --- | --- | --- |
| id_token token | ID Token and Access Token | at_hash REQUIRED in ID Token |
| id_token | ID Token only | at_hash MAY NOT be used because no Access Token accompanies it |

Implicit Flow does not return an Authorization Code, so c_hash is not used to bind a code in this flow.

When response_type is id_token token, the client SHOULD recompute at_hash from the Access Token in the response and match it against the claim in the ID Token. If the values do not match, the response must be rejected.

### 5.2. Hybrid Flow: ID Token from the Authorization Endpoint

In the Hybrid Flow, the Authorization Endpoint always returns an Authorization Code; depending on response_type, it may also return an ID Token and an Access Token.

| response_type | Artifacts at Authorization Endpoint | at_hash | c_hash |
| --- | --- | --- | --- |
| code id_token | Code + ID Token | OPTIONAL | REQUIRED |
| code id_token token | Code + ID Token + Access Token | REQUIRED | REQUIRED |
| code token | Code + Access Token, no ID Token | Not applicable in this response | Not applicable in this response |

For response_type code id_token, the ID Token accompanies the Code so c_hash is required; there is no Access Token at the Authorization Endpoint so at_hash is not required.

For response_type code id_token token, both Code and Access Token accompany the ID Token, so both c_hash and at_hash are required.

For response_type code token, the Authorization Endpoint does not return an ID Token so there is no ID Token to carry these two claims. If the Token Endpoint later returns an ID Token, apply the Token Endpoint ID Token rules as described next.

### 5.3. Authorization Code Flow: ID Token from the Token Endpoint

In the Authorization Code Flow, the Authorization Endpoint returns an Authorization Code; the client exchanges the code at the Token Endpoint and receives the Access Token and ID Token over a TLS connection.

Per OIDC Core:

- at_hash in an ID Token from the Token Endpoint is **OPTIONAL**.
- If the ID Token contains at_hash, the client **MAY** use it to verify the Access Token returned from the Token Endpoint.
- This rule does not require c_hash in an Authorization Code Flow ID Token at the Token Endpoint.

Because the Token Endpoint response is transmitted directly over TLS, OIDC Core does not mandate using at_hash to bind the two values in all cases. If an implementation uses at_hash and the claim is present, recompute it using the exact Access Token from that same Token Response.

### 5.4. Hybrid Flow: ID Token from the Token Endpoint

The Hybrid Flow can return one ID Token at the Authorization Endpoint and another ID Token at the Token Endpoint. OIDC Core allows the ID Token from the Token Endpoint to **omit at_hash and c_hash**, even if both claims were present in the ID Token from the Authorization Endpoint.

The reason is that the ID Token and Access Token returned from the Token Endpoint are already bound together by the TLS connection to the Token Endpoint. This rule does not waive hash claim requirements on the ID Token from the Authorization Endpoint when response_type requires them.

If the client receives a hash claim in the Token Endpoint ID Token and the profile requires checking it, compare against the artifact belonging to that exact Token Response. Do not take at_hash/c_hash from the Authorization Endpoint ID Token and compare it against the Token Endpoint artifact.

### 5.5. Summary Table

| ID Token Origin | Flow/response_type | at_hash | c_hash |
| --- | --- | --- | --- |
| Authorization Endpoint | Implicit: id_token token | REQUIRED | Not used |
| Authorization Endpoint | Implicit: id_token | MAY NOT be used | Not used |
| Authorization Endpoint | Hybrid: code id_token | OPTIONAL | REQUIRED |
| Authorization Endpoint | Hybrid: code id_token token | REQUIRED | REQUIRED |
| Token Endpoint | Authorization Code Flow | OPTIONAL; client MAY use it to check Access Token | Not required by this rule |
| Token Endpoint | Hybrid Flow | MAY omit even if Authorization Endpoint ID Token had both claims | MAY omit even if Authorization Endpoint ID Token had both claims |

Do not apply the Hybrid Authorization Endpoint REQUIRED rule to every ID Token. Before checking claim presence, the client must know which endpoint the ID Token came from and the transaction's response_type.

## 6. How Does at_hash Prevent Access Token Substitution?

Suppose a client receives a response containing an ID Token and an Access Token. The ID Token is signed by the OpenID Provider and contains at_hash. If an attacker replaces the Access Token with another token while keeping the ID Token intact:

1. The ID Token signature may still be valid because the ID Token was not modified.
2. The client extracts the actual Access Token from the response.
3. The client recomputes the hash using the ID Token's algorithm.
4. The result differs from the signed at_hash inside the ID Token.
5. The client detects that the two artifacts do not belong to the same authentication response and rejects it.

at_hash thus provides cryptographic binding between the Access Token and ID Token. It does not prove the Access Token has permission to access any resource; the resource server must still validate the Access Token per the corresponding mechanism and profile.

## 7. How Does c_hash Prevent Authorization Code Substitution?

In the Hybrid Flow, the Authorization Endpoint may return a Code alongside an ID Token. The c_hash claim binds the two values:

1. The OpenID Provider generates the Authorization Code.
2. The OpenID Provider computes c_hash from that exact Code value.
3. c_hash is placed in the ID Token and protected by the ID Token's signature.
4. The client receives the Code and ID Token in the same response.
5. The client recomputes c_hash from the received Code.
6. If the result differs from the claim in the ID Token, the client rejects the response.

This detects swapping the Code with a Code from another transaction. After c_hash passes, the client must still send the Code to the right Token Endpoint using the right redirect_uri and PKCE verifier if the transaction uses PKCE. The Authorization Server must still verify the Code is valid, belongs to the client, is unused, and was issued for the right redirect URI.

## 8. Client-Side Verification Procedure

The client should integrate hash validation into the full OIDC verification procedure:

1. Store transaction context: response_type, state, nonce, expected issuer, client_id, and related parameters.
2. Receive the response at the Redirect URI and parse the proper serialization.
3. Determine whether the ID Token came from the Authorization Endpoint or Token Endpoint.
4. Verify the signature or decrypt the ID Token per registered configuration; validate issuer, audience, timing, and nonce per OIDC Core.
5. Determine whether at_hash/c_hash is mandatory for that exact response_type and endpoint.
6. If at_hash applies, recompute from the Access Token in the same response.
7. If c_hash applies, recompute from the Authorization Code in the same response.
8. Reject if a required claim is missing or a hash value does not match.
9. Only after the entire response is valid, use the login result and proceed with the Access Token/Code.

~~~mermaid
flowchart TD
    A["Receive OIDC response"] --> B["Determine flow, response_type, and endpoint"]
    B --> C["Verify ID Token: signature, iss, aud, exp, nonce"]
    C --> D{"ID Token valid?"}
    D -- "No" --> X["Reject response"]
    D -- "Yes" --> E["Determine if at_hash/c_hash is required"]
    E --> F{"at_hash applies?"}
    F -- "Yes" --> G["Hash Access Token from same response and match"]
    F -- "No" --> H["Skip at_hash check per profile"]
    G --> I{"at_hash matches?"}
    I -- "No" --> X
    I -- "Yes" --> J["Check c_hash if applicable"]
    H --> J
    J --> K{"c_hash applies?"}
    K -- "Yes" --> L["Hash Authorization Code from same response and match"]
    K -- "No" --> M["Complete artifact binding check"]
    L --> N{"c_hash matches?"}
    N -- "No" --> X
    N -- "Yes" --> M
    M --> O["Accept response if all other OIDC checks pass"]
~~~

The diagram shows the conceptual flow. A client can use an OIDC library to execute the steps in standard order, but must ensure the library knows the exact ID Token origin and response_type to apply REQUIRED/OPTIONAL conditions accurately.

## 9. Pseudocode for Computing and Verifying Hash Claims

~~~text
function calculateOidcArtifactHash(artifactValue, idTokenSigningAlg):
    require artifactValue is the exact ASCII protocol value
    hashFunction = jwaHashForSigningAlgorithm(idTokenSigningAlg)
    require hashFunction is defined by the supported profile

    digest = hashFunction(ASCII(artifactValue))
    halfLength = lengthInBits(digest) / 2
    leftHalf = firstBits(digest, halfLength)

    return BASE64URL_WITHOUT_PADDING(leftHalf)

function validateAtHash(idToken, accessToken, flowContext):
    if not atHashRequiredOrPresent(idToken, flowContext):
        return NOT_APPLICABLE

    require accessToken exists in the same protocol response
    expected = calculateOidcArtifactHash(
        accessToken,
        signingAlgorithmOf(idToken)
    )
    require constantTimeStringMatch(idToken.at_hash, expected)
    return VALID

function validateCHash(idToken, authorizationCode, flowContext):
    if not cHashRequiredOrPresent(idToken, flowContext):
        return NOT_APPLICABLE

    require authorizationCode exists in the same protocol response
    expected = calculateOidcArtifactHash(
        authorizationCode,
        signingAlgorithmOf(idToken)
    )
    require constantTimeStringMatch(idToken.c_hash, expected)
    return VALID
~~~

This is pseudocode describing logic, not a specific library API. `signingAlgorithmOf` must extract the `alg` of the JWS signing the ID Token. If the ID Token is outer-encrypted as a nested JWT, extract the signing algorithm of the inner JWS layer per the negotiated OIDC/JWE structure.

`atHashRequiredOrPresent` and `cHashRequiredOrPresent` must depend on `response_type`, ID Token origin, and OIDC Core rules. Do not merely check "whether the claim is present" while ignoring protocol context.

## 10. Examples by Flow

### 10.1. Implicit Flow Returning Access Token and ID Token

Request uses:

~~~text
response_type=id_token token
~~~

Authorization Endpoint returns:

~~~json
{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "id_token": "SIGNED_ID_TOKEN"
}
~~~

In this case:

- The ID Token must contain at_hash.
- The client verifies the ID Token signature before trusting claims.
- The client recomputes at_hash from ACCESS_TOKEN_VALUE.
- If the hash does not match, reject the response.
- The client must still validate state, nonce, and other OIDC rules.

### 10.2. Hybrid Flow Returning Code and ID Token

Request uses:

~~~text
response_type=code id_token
~~~

Authorization Endpoint returns:

~~~json
{
  "code": "AUTHORIZATION_CODE_VALUE",
  "id_token": "SIGNED_ID_TOKEN"
}
~~~

In this case:

- The ID Token must contain c_hash.
- at_hash is not required because the Authorization Endpoint did not return an Access Token.
- The client recomputes c_hash from AUTHORIZATION_CODE_VALUE.
- The client rejects if the claim is missing or does not match.
- The client proceeds to exchange the Code at the Token Endpoint per OAuth/OIDC rules, including PKCE if used.

### 10.3. Hybrid Flow Returning Code, Access Token, and ID Token

Request uses:

~~~text
response_type=code id_token token
~~~

Authorization Endpoint returns:

~~~json
{
  "code": "AUTHORIZATION_CODE_VALUE",
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "id_token": "SIGNED_ID_TOKEN"
}
~~~

In this case:

- The ID Token must contain both at_hash and c_hash.
- at_hash must match ACCESS_TOKEN_VALUE in this response.
- c_hash must match AUTHORIZATION_CODE_VALUE in this response.
- Do not substitute an Access Token received from another call when computing at_hash.
- Do not substitute a Code saved from an earlier session.

## 11. Common Implementation Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Treating at_hash/c_hash as always mandatory | Falsely rejects valid Authorization Code Flow responses or ID Tokens lacking the corresponding artifact | Identify endpoint and response_type first |
| Skipping claim even when flow requires it | Fails to detect substituted artifacts | Reject if a REQUIRED claim is missing |
| Checking only claim presence | Substituted token/code can still slip through | Recompute and match values |
| Hashing the entire JWT or JSON response | Produces non-standard output | Hash the exact ASCII value of the artifact |
| Hashing URL-encoded string | Wrong input data | Use the parameter value after properly parsing the response |
| Hardcoding SHA-256 | Fails for ID Tokens signed with algorithms using other hashes | Choose hash based on ID Token's JWS alg |
| Using outer JWE alg/enc | Selects wrong hash function | Use alg of JWS signing the ID Token |
| Taking rightmost half of digest | Violates OIDC rule | Take leftmost half in bits |
| Using standard Base64 or keeping padding | Wrong representation | Unpadded Base64URL |
| Case-insensitive comparison | Accepts differing values | Exact, case-sensitive comparison |
| Using Access Token from another response | Loses binding to the right artifact pair | Use token from the same response as the ID Token |
| Treating c_hash as replacing PKCE | Fails to fully protect code exchange | Still verify PKCE verifier and Code per OAuth |
| Treating at_hash as validating Access Token | Skips Access Token validation | Resource server/flow must validate Access Token separately |
| Not distinguishing the two ID Tokens in Hybrid | Compares wrong artifact or misapplies REQUIRED conditions | Bind each ID Token to its exact response and endpoint |

## 12. at_hash/c_hash and Other Protection Mechanisms

The mechanisms below address different boundaries:

| Mechanism | Binding | Does Not Replace |
| --- | --- | --- |
| **state** | Authorization response to client request/session | at_hash, c_hash, PKCE |
| **nonce** | ID Token to Authentication Request | at_hash, c_hash |
| **PKCE** | Authorization Code to client holding code_verifier | c_hash |
| **at_hash** | Access Token to ID Token | Access Token signature/claims validation |
| **c_hash** | Authorization Code to ID Token | PKCE and Code verification at Token Endpoint |
| **TLS** | Protects transport channel and Token Endpoint responses | Checking front-channel artifacts when required by flow |

Do not omit PKCE just because the ID Token has c_hash. c_hash is a link inside the signed ID Token; PKCE proves the client exchanging the Code possesses the matching verifier. The two mechanisms have different goals and can be used together.

Similarly, at_hash does not prove the Access Token is still valid, unrevoked, or properly scoped. It only binds the Access Token value to the ID Token within the OIDC response.

## 13. Testing at_hash and c_hash

Test both the cryptographic formula and protocol context:

| Category | Test Case | Expected Result |
| --- | --- | --- |
| Formula | RS256/SHA-256, HS384/SHA-384, HS512/SHA-512 | Takes exact left half of digest and Base64URL |
| Artifact | Exact Access Token/Code value | Hash matches |
| Substitution | Alter one character of Access Token or Code | Hash mismatch, reject |
| Encoding | Standard Base64, padding, wrong case | Must not be accepted as equivalent |
| Implicit | id_token token missing at_hash | Reject |
| Implicit | id_token containing at_hash | Reject per profile because no Access Token exists |
| Hybrid | code id_token missing c_hash | Reject |
| Hybrid | code id_token token missing either claim | Reject |
| Hybrid | code id_token with at_hash but no Access Token | Does not require at_hash; handle per OPTIONAL rule |
| Code Flow | Token Endpoint ID Token without at_hash | Accept if other checks pass |
| Code Flow | at_hash present and matches Token Response Access Token | Can verify per OIDC Core |
| Hybrid Token Endpoint | ID Token omits at_hash/c_hash that were in Authorization Endpoint | Do not reject solely for omitting these two claims |
| Endpoint binding | Use Token Endpoint Access Token to check Authorization Endpoint ID Token | Detects mismatch if the two Access Tokens differ |
| Signature | at_hash/c_hash valid but ID Token signature invalid | Reject |
| Claims | Hash valid but issuer/audience/nonce invalid | Reject |
| PKCE | c_hash valid but code_verifier invalid | Token Endpoint must reject Code exchange |

Use OIDC test vectors and interoperability tests against real OpenID Providers. Do not test only happy paths; missing-claim, wrong-artifact, and wrong-endpoint cases prove the client enforces context properly.

## 14. Implementation Checklist

1. [ ] Accurately identify the flow, response_type, and endpoint issuing each ID Token.
2. [ ] Require at_hash/c_hash only in cases where OIDC Core specifies REQUIRED.
3. [ ] For Implicit id_token token, require at_hash; for id_token-only, do not accept at_hash.
4. [ ] For Hybrid code id_token, require c_hash; for code id_token token, require both c_hash and at_hash.
5. [ ] For Authorization Code Flow Token Endpoint, treat at_hash as OPTIONAL and verify only if the client chooses to use it.
6. [ ] Apply the Hybrid Token Endpoint exception: at_hash/c_hash may be omitted from this ID Token per OIDC Core.
7. [ ] Compute the hash from the exact ASCII value of the Access Token or Authorization Code in the same response.
8. [ ] Select the hash function from the JWS alg signing the ID Token, not from the Access Token or outer JWE header.
9. [ ] Take the leftmost half of the digest and Base64URL-encode without padding.
10. [ ] Perform case-sensitive string comparison; a mismatch must fail the response.
11. [ ] Verify ID Token signature, issuer, audience, timing, and nonce independently of hash claims.
12. [ ] Do not treat at_hash/c_hash as replacing state, nonce, PKCE, TLS, or Access Token validation.
13. [ ] In Hybrid Flow, pair each ID Token with the exact Code/Access Token from the right endpoint.
14. [ ] Include negative tests for missing claims, substituted artifacts, wrong encoding, and cross-endpoint tokens.

## 15. Related Standard Documents

- **OpenID Connect Core 1.0 incorporating errata set 2:** defines at_hash in Section 2; Access Token Validation and at_hash in Sections 3.2.2.9–3.2.2.10; Authorization Code Validation and c_hash in Sections 3.3.2.10–3.3.2.11; Token Endpoint rules in Sections 3.1.3.6–3.1.3.8 and 3.3.3.6–3.3.3.7.
- **RFC 7515 — JSON Web Signature (JWS):** JOSE Header, signing algorithms, and Base64URL.
- **RFC 7518 — JSON Web Algorithms (JWA):** mapping JWS algorithms to corresponding hash functions.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** Authorization Code, Access Token, and Token Endpoint.
- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE):** binding Authorization Code to code_verifier.

**Remembering principle:** at_hash binds the Access Token to the ID Token; c_hash binds the Authorization Code to the ID Token. Calculation always takes the leftmost half of the hash over the ASCII value and Base64URL-encodes it, while whether the claim is required depends on the flow, response_type, and endpoint returning the ID Token. Verify against the exact artifact in the same response and continue performing all remaining OIDC checks thoroughly.
