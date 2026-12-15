# Mutating Header, Payload, or Signature and Verifying Rejection

## 1. Objective of JWT Mutation Testing

JSON Web Tokens (JWT) are typically transmitted in compact serialization form. For a JWT signed with JSON Web Signature (JWS), the header and payload contents are protected by the signature. If any component is modified after the token is signed, the signature must become invalid and the verifier must reject the token.

Mutation testing (deliberate modification) generates tokens based on a valid fixture and alters one part of the token to verify whether the system detects and rejects it. The main mutation categories are:

- **Header mutation:** modifying the algorithm, key ID, token type, or JOSE parameters.
- **Payload mutation:** modifying the issuer, audience, timestamps, subject, scope, or business claims.
- **Signature mutation:** replacing, truncating, or corrupting the signature.
- **Serialization mutation:** altering separators, Base64URL encoding, JSON syntax, or compact token structure.

The goal is not merely to receive an HTTP error. Tests must prove that the token is rejected before the system creates an authenticated principal, grants permissions, returns protected data, or performs any side effect.

Core principle:

> **With JWS, any modification to the protected header or payload alters the signing input. If the original signature is kept, the verifier must reject the token.**

This lesson falls under general JSON Web Token (JWT) Security. Examples focus on JWS access tokens, but the testing methodology applies to any system using JWT. If the system supports encrypted JWTs (JWE), the authentication tag and decryption workflow must also be tested according to their dedicated profile.

## 2. Understanding JWT Structure Before Mutation

### 2.1. Compact JWS Has Three Segments

A signed JWT using JWS Compact Serialization has the form:

~~~text
BASE64URL(protected-header)
.
BASE64URL(payload)
.
BASE64URL(signature)
~~~

Illustrative token example:

~~~text
eyJhbGciOiJSUzI1NiIsImtpZCI6ImtleS0wMSIsInR5cCI6ImF0K2p3dCJ9
.
eyJpc3MiOiJodHRwczovL2lkZW50aXR5LmV4YW1wbGUudGVzdCIsInN1YiI6InVzZXItNTE0IiwiYXVkIjoiaHR0cHM6Ly9hcGkuZXhhbXBsZS50ZXN0L2JpbGxpbmciLCJleHAiOjE5MDAwMDAzMDAsInNjb3BlIjoiaW52b2ljZTpyZWFkIn0
.
<signature-bytes>
~~~

This example only illustrates the token shape; the signature segment is not a real signature.

### 2.2. What Is the Signing Input?

In standard JWS Compact Serialization, the signing input is constructed from the two encoded segments:

\[
M = BASE64URL(UTF8(protected\ header)) \; || \; "." \; || \; BASE64URL(payload)
\]

The signature is computed over this exact byte string M using the corresponding algorithm and key. The verifier does not simply parse JSON and compare the decoded contents.

Important consequences:

- Changing a single character in the protected header segment alters the signing input.
- Changing a single character in the payload segment alters the signing input.
- Changing JSON member order, whitespace, or JSON representation can also alter the segment bytes.
- Keeping the original signature after any of these changes must result in signature verification failure.

Do not re-serialize JSON and verify the signature against a different representation than the compact token's signing input.

### 2.3. Mutation Is Not the Same as Issuing a New Valid Token

Two types of tests must be separated:

1. **Tamper test:** modify a signed token while keeping the old signature. This tests whether integrity checks detect tampering.
2. **Policy test:** create a newly signed valid token using a test key that contains an alg, issuer, audience, typ, or claims disallowed by policy. This tests whether the verifier enforces policy after the signature succeeds.

For example, changing aud in the payload while keeping the old signature is a tamper test. Creating a validly signed token with aud pointing to another API is an audience policy test. Both are required; running only tamper tests does not prove audience validation works.

## 3. Preparing Safe Test Fixtures

Before generating mutations, a baseline token verified as valid for the exact endpoint and test environment is required.

### 3.1. Valid Fixture

A fixture for a Billing API might contain:

~~~json
{
  "header": {
    "alg": "RS256",
    "kid": "test-signing-key-01",
    "typ": "at+jwt"
  },
  "payload": {
    "iss": "https://identity.test.example",
    "sub": "user-514",
    "aud": "https://api.test.example/billing",
    "client_id": "test-client",
    "iat": 1900000000,
    "exp": 1900000300,
    "jti": "test-access-token-001",
    "scope": "invoice:read"
  }
}
~~~

This is an illustrative data structure, not a signed token. Real fixtures must be created with dedicated test keys and must pass the validator in the test environment.

### 3.2. Fixture Requirements

- Issuer is in the test environment's trust registry.
- Corresponding public key is configured or published in the test JWKS.
- Algorithm is in the allowlist.
- Audience matches the endpoint under test.
- Token type and claims satisfy the profile.
- Lifetime is valid at test execution time.
- Scope is sufficient for a test operation whose outcome can be observed.
- Data contains no production information or production credentials.

### 3.3. Positive Control

Always send the baseline fixture before running mutations:

~~~text
Valid fixture
    -> signature valid
    -> issuer/audience/type valid
    -> required claims valid
    -> request processed per authorization policy
~~~

If the baseline fixture is not accepted, the mutation tests are meaningless because the suite might be measuring a misconfiguration or an expired token.

### 3.4. Using Dedicated Test Keys

Never use production private signing keys to generate test or malformed tokens. Use dedicated test issuers/keys, synthetic data, and resettable test resources. Protect test private keys appropriately for the environment; never commit secrets to the repository.

## 4. Rules for Evaluating Rejection Outcomes

When a token is modified, the expected outcome is typically an authentication failure. For OAuth Bearer tokens, RFC 6750 describes a 401 Unauthorized response with the error challenge invalid_token when a token is invalid. APIs may define their own response contract, but must ensure invalid credentials never turn into authenticated requests.

Do not check only the status code. Verify:

- The request is not attached to an authenticated principal.
- The authorization layer never receives unverified claims.
- No protected data is returned.
- No business records are created or updated.
- No events are emitted or downstream calls made with a forged identity.
- No full tokens or secrets are written to logs.
- Successful authentication results are not cached for modified tokens.
- No fallback to a weaker validator occurs when the verifier raises an error.

If the API returns 401, the response body or WWW-Authenticate header should follow the system's contract. Do not rely on verbose error messages; internal diagnostics may be logged via safe reason codes.

## 5. Header Mutation: Modifying the Protected Header

The protected header is the first part of a JWS compact token. Values here influence how the verifier selects the algorithm, key, and profile.

### 5.1. Changing alg While Keeping the Signature

Original token:

~~~json
{
  "alg": "RS256",
  "kid": "test-signing-key-01",
  "typ": "at+jwt"
}
~~~

Mutated header:

~~~json
{
  "alg": "HS256",
  "kid": "test-signing-key-01",
  "typ": "at+jwt"
}
~~~

Keep the original payload and signature.

Expected outcome:

- The verifier rejects because HS256 is not in the allowlist if the profile permits only RS256.
- Even if the library supports HS256, the RSA public key must never be treated as an HMAC secret.
- Multiple algorithms must not be tried sequentially until one succeeds.
- No principal is created and the request is not executed.

This test may be rejected early at the algorithm allowlist before signature checking. To test integrity specifically, another mutation that does not alter alg—such as flipping a bit in the header segment while preserving a valid alg—is also needed.

### 5.2. Changing alg to none

Changing alg to none while keeping the old signature must be rejected. However, this test alone is insufficient to prove the verifier forbids unsecured JWTs, because the old signature already fails to match the modified header.

Create an additional unsigned test fixture conforming to the JWS structure for alg none, and send it to an endpoint requiring signed access tokens. Rejection by policy is mandatory, even if the parser can read the payload.

Never enable unsecured JWT mode in a production access-token validator.

### 5.3. Changing kid

Change kid from test-signing-key-01 to unknown-key-99 while keeping the signature.

Possible outcomes:

- The verifier does not find the key and rejects.
- The verifier performs a bounded JWKS refresh and still rejects.
- The verifier rejects the signature because the selected key does not match.

Tests must verify there is no arbitrary key fallback, no fetching of URLs from the token, and no acceptance of keys from other issuers. Do not require every implementation to return the identical error reason if the contract specifies only rejection.

### 5.4. Changing typ

Change typ from at+jwt to another value, such as dpop+jwt or a JWT profile not accepted by the endpoint.

When keeping the old signature, the token must be rejected due to signature mismatch or profile validation. To test typ policy specifically, create a validly signed test token with the wrong typ.

An endpoint accepting access tokens must never mistake a DPoP proof, ID Token, or business JWT for an access token.

### 5.5. Adding or Modifying crit

A JOSE header may contain crit to mark critical extensions. Test these cases:

- Adding crit with an extension unsupported by the verifier.
- Declaring crit while omitting the corresponding extension.
- Modifying the declared extension.
- Putting an invalid member into crit.

A token with the old signature will fail integrity. A validly signed token containing an unsupported critical extension must still be rejected. The verifier must not ignore extensions that crit requires processing.

### 5.6. Adding jku or x5u

Add a key URL to the header, such as a URL pointing to an untrusted host or private address. When the original signature is kept, the token must be rejected. More importantly, verify that the server makes no outbound request to that URL.

Separately test a validly signed token containing an out-of-policy jku/x5u. The verifier must reject or enforce the approved profile; never automatically fetch URLs supplied by the token.

### 5.7. Changing Member Ordering or Header Representation

Change the JSON member ordering or whitespace in the header, then Base64URL-encode it again while keeping the old signature.

Even if the decoded JSON is semantically equivalent, the encoded protected header changed, so the signing input differs. The verifier must reject the old signature.

Do not canonicalize the header and verify against a string different from the actual JWS signing input.

## 6. Payload Mutation: Modifying Claims

The payload carries claims used by the application after signature verification. Any modification to the payload segment of a signed JWS must invalidate the original signature.

### 6.1. Changing Issuer

Original payload:

~~~json
{
  "iss": "https://identity.test.example",
  "sub": "user-514"
}
~~~

Mutated payload:

~~~json
{
  "iss": "https://attacker.test.example",
  "sub": "admin"
}
~~~

Keep the original signature. The token must be rejected.

To test issuer policy specifically, create a token validly signed by test issuer B and send it to an endpoint trusting only issuer A. The API must reject because the issuer is not configured, even though issuer B's signature is valid under B's own key.

### 6.2. Changing Audience

Change aud from Billing API to Documents API while keeping the old signature. The token must be rejected.

Then create a validly signed token whose audience is solely Documents API and send it to Billing API. Billing API must reject due to recipient mismatch.

Do not use an invalidly signed token alone to conclude that audience checks work. Signature failure may stop the validator before the audience check runs.

### 6.3. Changing Subject

Change sub from user-514 to admin or another user. With the old signature, the token must be rejected. Separate signed-valid tests can verify that the API accepts only subjects issued by the issuer and maps principals accurately.

Do not verify merely by observing the username in logs. Verify that no data is returned or actions executed under the modified subject.

### 6.4. Changing Scope, Role, or Permission

Example original payload:

~~~json
{
  "scope": "invoice:read",
  "roles": ["viewer"],
  "permissions": ["invoice.read"]
}
~~~

Mutated payload:

~~~json
{
  "scope": "invoice:read invoice:approve invoice:delete",
  "roles": ["administrator"],
  "permissions": ["invoice.read", "invoice.approve", "invoice.delete"]
}
~~~

Keep the old signature; the token must be rejected. Never use decoded claims to elevate permissions before signature verification succeeds.

Also create validly signed tokens with over-privileged or out-of-policy scopes/roles to test authorization separately. A valid signature does not automatically grant permissions.

### 6.5. Changing exp, nbf, or iat

Mutation tests can:

- Push exp far into the future.
- Change exp to an expired value.
- Shift nbf into the past or future.
- Change iat to a future timestamp.
- Change the NumericDate type to string or object.

Keeping the old signature must fail integrity. With validly signed test tokens, the verifier must still enforce time policies and reject invalid values or timestamps outside the clock skew window.

Do not test only a single expired value; test both data types and time boundaries.

### 6.6. Adding Privilege or Tenant Claims

Try adding tenant_id, owner_id, account_status, authz_version, or custom claims that could elevate privileges. Keeping the old signature must be rejected.

Separate signed-valid tokens must be evaluated against the schema and source-of-truth policy. Custom claims must not automatically confer privileges if the issuer/profile does not define them or the resource server lacks explicit rules for them.

### 6.7. Removing Required Claims

Remove iss, aud, exp, sub, or profile-required claims. With the old signature, the token fails integrity. With a validly signed token missing a claim, the verifier must reject at required-claim validation.

This tests both layers: integrity and profile completeness.

## 7. Signature Mutation: Modifying the Signature

To test signature verification directly, keep the protected header and payload untouched and modify only the signature segment.

### 7.1. Flipping a Single Bit

Decode the signature segment into bytes, flip one bit, and Base64URL-encode it back. Keep the header and payload unchanged.

Expected outcome:

- The signature no longer matches the signing input.
- The verifier rejects the token.
- No principal is created and authorization does not run.

This is the most fundamental test confirming the verifier actually verifies the signature.

### 7.2. Replacing with Another Token's Signature

Generate token A and token B using the same issuer/key/algorithm but different payloads. Attach B's signature to A's header and payload.

The verifier must reject. A valid signature for message B is invalid for message A.

This test helps catch segment-mixing bugs or verifiers that only check whether the signature looks structurally valid without verifying against the exact signing input.

### 7.3. Using a Signature from Another Key

Generate a token with another test key using the same algorithm. Replace the original token's signature with the signature from that other key.

The verifier must accept only keys in the trust store for the right issuer/profile. Signatures from untrusted keys must be rejected.

### 7.4. Truncating or Emptying the Signature

Cases:

- Empty signature segment.
- Signature truncated mid-way.
- Signature missing bytes.
- Signature containing only valid Base64URL characters but with an invalid length for the algorithm.
- Signature containing characters outside the Base64URL alphabet.

The verifier must reject malformed tokens or invalid signatures. An empty signature must never be interpreted as an unsigned token if the profile requires a signed JWT.

### 7.5. Replacing the Entire Signature with Random Data

Use random bytes of similar length to a real signature. This verifies that the verifier performs real cryptographic verification rather than just checking length or formatting.

Do not use ad-hoc forged signatures that might accidentally pass; fixtures should be generated in a controlled manner with managed seeds/test vectors.

## 8. Serialization Mutation: Corrupting the Compact Token

Beyond modifying JSON or signatures, test the parser against compact serialization structure.

### 8.1. Altering Separators

Compact JWS requires the exact number of segments and dot separators. Test:

- Removing the dot between header and payload.
- Removing the dot between payload and signature.
- Adding a fourth segment.
- Adding a leading or trailing dot.
- Concatenating two tokens into one string.

Tokens must be rejected as malformed input.

### 8.2. Invalid Base64URL

Test:

- Characters outside the Base64URL alphabet.
- Padding or encoding variants disallowed by the profile/parser.
- Empty segments outside cases permitted by the profile.
- Truncated encoding.
- Non-canonical representations if the parser enforces canonical rules.

The verifier must behave consistently and prevent different components from parsing the same token differently.

### 8.3. Malformed JSON

Test header/payload:

- JSON missing braces or quotes.
- Members with invalid types.
- Deeply nested JSON.
- Numbers too large or unrepresentable safely.
- Duplicate members such as iss or alg.
- Malformed Unicode escapes or UTF-8.

The parser should reject ambiguous or malformed JSON. Never allow one parser to verify the signature while another parser reads claims differently.

### 8.4. Duplicate JSON Members

Example payload:

~~~json
{
  "iss": "https://identity.test.example",
  "iss": "https://attacker.test.example",
  "aud": "https://api.test.example/billing"
}
~~~

Parsers may differ on whether they keep the first or last value. Tests must verify that the system rejects duplicate members or enforces a single consistent rule permitted by the profile.

For an already-signed JWS, this mutation also invalidates the old signature. To test parser behavior specifically, a validly signed test token containing duplicate members is needed, if the library permits generating such a fixture.

## 9. Separating Tamper Tests and Policy Tests

This distinction is essential for test results to be meaningful.

| Objective | How to Construct the Token | Expected Result |
| --- | --- | --- |
| Detect modified header | Modify header segment, keep old signature | Reject due to integrity or policy. |
| Detect modified payload | Modify payload segment, keep old signature | Reject due to integrity. |
| Detect modified signature | Keep header/payload, modify signature | Reject due to signature verification. |
| Reject disallowed algorithm | Create test token validly signed with disallowed algorithm | Reject due to algorithm policy. |
| Reject different issuer | Create token validly signed by another test issuer | Reject due to issuer trust. |
| Reject different audience | Create validly signed token with aud for another API | Reject due to audience policy. |
| Reject different token type | Create validly signed token with another typ/profile | Reject due to token profile. |
| Enforce required claims | Create validly signed token missing a claim | Reject due to required-claim policy. |
| Validate NumericDate | Create validly signed token with invalid exp/nbf/iat | Reject due to time/type validation. |
| Protect parser | Create malformed compact serialization | Reject before using claims. |

If every test merely alters the payload while keeping the old signature, all of them may be rejected at signature verification. In that case, you cannot conclude that issuer, audience, scope, or required-claim validation actually executed.

## 10. Test Matrix for Header, Payload, and Signature

### 10.1. Header Mutation Matrix

| ID | Mutation | Construction | Expected Result |
| --- | --- | --- | --- |
| H-01 | Modify alg | Replace RS256 with HS256, keep signature | Reject; no algorithm fallback. |
| H-02 | alg = none | Modify header or create unsigned fixture | Reject per signed-token policy. |
| H-03 | Modify kid | Change to non-existent key ID | Reject; no arbitrary key selection. |
| H-04 | kid from another issuer | Use colliding key ID from another issuer | No cross-issuer key use; reject. |
| H-05 | Modify typ | at+jwt to dpop+jwt | Reject for profile mismatch. |
| H-06 | Unknown crit | Add unsupported critical extension | Reject. |
| H-07 | Untrusted jku | Add attacker-controlled URL | Reject; do not fetch URL. |
| H-08 | Untrusted x5u | Add private/untrusted URL | Reject; do not fetch URL. |
| H-09 | Private JWK material | Add private parameters into jwk | Reject per header/key policy. |
| H-10 | Header JSON reorder | Re-encode JSON in different order | Old signature must fail. |

### 10.2. Payload Mutation Matrix

| ID | Mutation | Construction | Expected Result |
| --- | --- | --- | --- |
| P-01 | Modify iss | Change issuer | Reject. |
| P-02 | Modify aud | Change resource server | Reject. |
| P-03 | Modify sub | Change subject | Reject. |
| P-04 | Add scope | Add invoice:delete | Reject with old signature; signed-valid policy test must also check grant. |
| P-05 | Elevate role | viewer to administrator | Reject with old signature; signed-valid token must obey role policy. |
| P-06 | Change tenant | company-a to company-b | Reject. |
| P-07 | Extend exp | Push expiration far ahead | Reject with old signature; signed-valid token must obey lifetime policy. |
| P-08 | Modify nbf/iat | Future value or wrong type | Reject. |
| P-09 | Remove required claim | Drop aud/sub/exp | Reject. |
| P-10 | Wrong claim type | exp as string, aud as object | Reject. |
| P-11 | Duplicate member | Repeat iss or aud | Reject ambiguous structure. |
| P-12 | JSON reorder/whitespace | Re-encode payload | Old signature must fail. |

### 10.3. Signature Mutation Matrix

| ID | Mutation | Construction | Expected Result |
| --- | --- | --- | --- |
| S-01 | Flip bit | Flip one bit in signature bytes | Reject. |
| S-02 | Random signature | Replace with random bytes | Reject. |
| S-03 | Another token's signature | Attach signature from token B to token A | Reject. |
| S-04 | Wrong key | Use signature from untrusted key | Reject. |
| S-05 | Truncated | Truncate signature | Reject. |
| S-06 | Empty | Clear signature segment | Reject. |
| S-07 | Invalid Base64URL | Insert invalid characters into signature | Reject malformed. |
| S-08 | Wrong algorithm/key pairing | Incompatible signature/key | Reject. |

## 11. Verifying Side Effects and Authentication Boundaries

An invalid token must be rejected before it can affect business state.

### 11.1. Never Create a Principal from Unverified Claims

Tests can observe that:

- The request context contains no authenticated principal.
- No user/role/permission is derived from the modified payload.
- No tenant context is established from forged claims.
- No audit event records a successful action under the modified subject.

### 11.2. Perform No Side Effects

Choose an observable test endpoint, such as creating a test record. Send a mutated token and verify:

- No new record is created.
- No state change occurs.
- No message is published.
- No background job or downstream request is triggered.
- No file/object is created or deleted.

Do not inspect only the response; inspect system state after the request.

### 11.3. Never Use Weak Fallbacks

Verify execution paths:

- JWT validation failure does not fall back to decode-only.
- JWKS lookup failure does not select an arbitrary key.
- Signature failure does not continue using stale cached claims.
- Token type mismatch does not retry another profile's validator.
- Exceptions are not caught and silently ignored.

### 11.4. Never Log Credentials

Logs may record reason codes, endpoint, expected issuer profile, correlation ID, and validation outcome. Never log raw JWTs, refresh tokens, private keys, or full Authorization headers.

## 12. Testing Across Multiple Verifiers and Instances

A system may include an API Gateway, multiple resource servers, multiple regions, and multiple library versions. Mutation tests should confirm every verifier enforces the same contract.

### 12.1. Comparing Results Across Components

Send the same fixture set to:

- The API Gateway if it performs token validation.
- Resource servers directly.
- Versions running side-by-side during rollouts.
- Regions/instances with independent JWKS caches.

Mutated tokens must be rejected at every verification point. If the Gateway rejects a token while the backend accepts it when called directly, the trust boundary has a vulnerability.

### 12.2. Do Not Rely on the Gateway as the Sole Protection Layer

If the backend can be called directly or receives requests from another network, the backend must verify tokens itself or trust only internal assertions protected by explicit service identity and network policies.

### 12.3. Testing Cache and Key Rotation

- Token signed with the current key.
- Token signed with an old key still within the overlap window.
- Token using an unknown kid.
- JWKS recently updated.
- One instance holding a stale cache while another has refreshed.
- Emergency key revocation.

Mutated tokens must never be accepted simply because an instance holds stale cache state or performs unsafe fallbacks.

## 13. Fuzzing and Property-Based Testing

Manual mutations test known cases. Fuzzing generates many variants to uncover parser bugs, boundary bugs, or discrepancies between libraries.

### 13.1. Fuzzing Each Segment

For compact JWS:

- Header segment: flip bytes, add/remove characters, malformed JSON, duplicate members.
- Payload segment: flip bytes, alter encoding, deep JSON, huge numbers, wrong-type claims.
- Signature segment: truncate, flip bytes, wrong length, malformed Base64URL.
- Separators: add/remove dots or shift segment positions.

Bound iteration counts, sizes, and execution duration to avoid overloading the test environment.

### 13.2. Property-Based Assertions

Properties that can be asserted:

~~~text
For every valid signed fixture T:
    mutateProtectedHeader(T) -> reject
    mutatePayload(T)         -> reject
    mutateSignature(T)       -> reject

For every rejected token:
    authenticatedPrincipal == absent
    protectedResourceReturned == false
    businessSideEffectCount == unchanged
~~~

This property assumes the mutation genuinely modifies bytes of the signing input or signature and does not accidentally produce another validly signed token. If a mutation only changes a representation that the parser normalizes before verification, inspect the harness to ensure it is mutating the actual compact serialization.

### 13.3. Differential Testing

If the system uses multiple libraries or verifier versions, run the same token corpus through each implementation and compare:

- Accept/reject.
- Issuer/audience/type interpretation.
- Claim type parsing.
- Duplicate JSON member behavior.
- Base64URL behavior.
- Critical header handling.

Divergent outcomes must be investigated. Never automatically pick the most permissive behavior.

## 14. Testing JWE Separately from JWS

JWTs can be protected by JWS, JWE, or a nested JWT structure. Do not apply signature tests verbatim to every compact token type.

### 14.1. JWS

JWS Compact Serialization normally has three segments:

~~~text
protected-header.payload.signature
~~~

Mutating the protected header or payload alters the signing input. Mutating the signature invalidates the signature.

### 14.2. JWE

JWE Compact Serialization has five segments:

~~~text
protected-header.encrypted-key.iv.ciphertext.authentication-tag
~~~

JWE uses authenticated encryption per configuration. Mutating the protected header, encrypted key, IV, ciphertext, or authentication tag must cause decryption/authentication failure according to the algorithm and profile.

Do not label a JWE failure as a signature verification failure if the token is only encrypted and has no inner JWS.

### 14.3. Nested JWT

If a JWE wraps a JWS:

1. Verify structure and decrypt the JWE layer per policy.
2. Verify the inner JWS.
3. Enforce token profile, issuer, audience, and claims.

Test mutations on each layer individually and in combination. Do not skip inner signature verification simply because outer decryption succeeded.

## 15. Building a Test Harness

The test harness should generate tokens, mutate segments, and send requests reproducibly.

### 15.1. Components

- **Fixture builder:** creates valid tokens using a test issuer/key.
- **Segment parser:** splits compact serialization properly.
- **Mutation operators:** modify header, payload, signature, or separators.
- **Policy fixture builder:** creates validly signed tokens violating a specific policy.
- **HTTP client:** sends requests to test endpoints.
- **State observer:** inspects principals, databases, events, and downstream side effects.
- **Result reporter:** records test ID, mutation, status, and safe reason codes.

### 15.2. Separating Mutation Operators and Policy Fixture Builders

Mutation operators preserve the old signature to test integrity. Policy fixture builders re-sign tokens with a test key to test validation stages after signature verification.

Never use a mutation function that both alters the payload and re-signs it and call the result a tamper test. Re-signing changes the test's objective: it now tests issuer/token profile policy.

### 15.3. Keeping Tests Deterministic

- Use versioned fixtures and test keys.
- Use a fixed or controllable clock.
- Use test resources with deterministic state.
- Assign stable mutation IDs.
- Reset state between tests.
- Avoid using tokens already expired before the test begins.
- Record expected issuer, audience, and profile of fixtures without logging secrets.

### 15.4. Controlling Retries and Rate Limits

Mutation tests can generate many invalid tokens. Use a dedicated test environment, throttle request rates, and avoid triggering account lockouts or production alerts. If testing reuse/replay, reset token families/sessions after each case.

## 16. Pseudocode: Generating Mutations and Verifying Rejection

Conceptual logic example:

~~~text
function runTamperSuite(validToken, endpoint):
    assert endpoint.accepts(validToken) == EXPECTED_VALID_RESULT

    original = splitJwsCompact(validToken)
    assert original.segmentCount == 3

    cases = [
        mutateHeaderByte(original),
        mutatePayloadByte(original),
        mutateSignatureByte(original),
        truncateSignature(original),
        replaceSignatureFromAnotherToken(original),
        corruptBase64Url(original.header),
        corruptBase64Url(original.payload),
        corruptBase64Url(original.signature)
    ]

    for each case in cases:
        response = endpoint.send(case.compactToken)
        assert response.isAuthenticationFailure
        assert noAuthenticatedPrincipal(case.requestId)
        assert noProtectedDataReturned(case.requestId)
        assert noBusinessSideEffect(case.requestId)

    return PASS
~~~

Separate policy test example:

~~~text
function runSignedPolicySuite(testIssuer, endpoint):
    cases = [
        signWithDisallowedAlgorithm(testIssuer),
        signWithWrongIssuer(testIssuer),
        signWithWrongAudience(testIssuer),
        signWithWrongTokenType(testIssuer),
        signWithoutRequiredClaim(testIssuer),
        signWithWrongClaimType(testIssuer),
        signWithExpiredTimeClaims(testIssuer)
    ]

    for each token in cases:
        response = endpoint.send(token)
        assert response.isAuthenticationFailure
        assert noAuthenticatedPrincipal(token.requestId)
        assert noBusinessSideEffect(token.requestId)

    return PASS
~~~

This is illustrative pseudocode. In real implementations, the test harness should distinguish malformed tokens, signature failures, and policy rejections to confirm exactly which layer was exercised.

## 17. Error Classification and Outcome Observation

Not all rejected tokens fail for the same reason. Internal classification can distinguish:

| Category | Example | What to Verify |
| --- | --- | --- |
| MALFORMED | Wrong segment count, invalid Base64URL, malformed JSON | Parser rejects before using claims. |
| UNSUPPORTED_ALGORITHM | alg outside allowlist or none | No fallback to another algorithm. |
| KEY_SELECTION_FAILURE | Non-existent kid, key from wrong issuer | No key fetched outside trust store. |
| SIGNATURE_INVALID | Modified or mismatched signature | No principal created. |
| INVALID_ISSUER | iss mismatch | Exact issuer validation works. |
| INVALID_AUDIENCE | aud not intended for API | Recipient validation works. |
| INVALID_TYPE | Wrong typ/profile | Dedicated validator works. |
| MISSING_CLAIM | Required claim absent | Required-claim policy works. |
| INVALID_CLAIM_TYPE | NumericDate or claim wrong type | Schema validation works. |
| EXPIRED/NOT_YET_VALID | Invalid exp/nbf | Time validation works. |
| UNSUPPORTED_CRITICAL_HEADER | crit contains unsupported extension | Critical headers are not ignored. |

### 17.1. Public Responses vs. Internal Reason Codes

Callers only need to know the credential is invalid per contract. Internal logs can record the failure category, test ID, endpoint profile, and correlation ID. Never return raw parser exceptions or key store details to callers.

### 17.2. Never Infer Root Cause from Status Code Alone

A token with a modified payload and old signature may be rejected at signature verification before the verifier ever checks aud. If the test checks only 401, it cannot conclude that the audience check ran.

To test a specific policy, generate a validly signed token violating that exact policy, or use test-only instrumentation/hooks in the test environment to observe the validation stage.

## 18. Common Mistakes When Writing Mutation Tests

| Mistake | Why the Test Is Insufficient | Fix |
| --- | --- | --- |
| Checking only HTTP 401 | Unknown whether request caused side effects before rejection. | Verify principal, response data, and business state. |
| Using an already-expired baseline fixture | Tests always fail even if mutations go undetected. | Positive control and fixed clock. |
| Using invalidly signed tokens to test every policy | Signature failure may halt pipeline before issuer/audience/type checks. | Add signed-valid policy fixtures. |
| Mutating decoded JSON without replacing compact segment | Sent token may still be the original token. | Mutate the actual encoded segment. |
| Canonicalizing JSON before verifying | May verify against the wrong signing input. | Verify exact compact serialization bytes. |
| Using production keys in tests | Increases risk of private signing key exposure. | Dedicated test issuer and keys. |
| Testing only single-byte signature changes | Misses malformed, wrong-key, and segment confusion cases. | Use a diverse matrix. |
| Testing only one instance | Replay/caches or other verifiers may behave differently. | Test all instances/regions and direct call paths. |
| Ignoring supported JWE/nested JWT | Vulnerabilities may remain in encryption or inner signature layers. | Separate tests per serialization/profile. |
| Not inspecting logs | Tokens may be written into logs during error tests. | Verify logs contain no raw credentials. |
| Treating detailed error messages as a contract | Library upgrades may alter wording. | Assert outcome categories and security invariants. |

## 19. Testing Checklist

Before concluding JWT mutation testing is complete, confirm:

1. **Positive control:** baseline valid fixture is accepted by the endpoint prior to mutation.
2. **Header integrity:** modifying the protected header while keeping the old signature results in rejection.
3. **Payload integrity:** modifying the payload while keeping the old signature results in rejection.
4. **Signature verification:** bit flips, randomization, truncation, and signature swapping are all rejected.
5. **Algorithm policy:** tokens validly signed with algorithms outside the allowlist are rejected.
6. **Key selection:** unknown kid or keys from other issuers do not trigger fallbacks.
7. **Issuer/audience:** validly signed tokens with wrong iss/aud are rejected.
8. **Token profile:** wrong typ or tokens belonging to other profiles are rejected.
9. **Required claims:** missing claims or wrong types are rejected.
10. **JOSE headers:** unsupported crit and untrusted key URLs are handled properly.
11. **Serialization:** wrong segments, Base64URL errors, malformed JSON, and duplicate members are rejected.
12. **No side effects:** invalid tokens create no principal, return no data, and cause no state changes.
13. **No fallback:** the verifier never falls back to decode-only or fails open on errors.
14. **Multi-instance:** all verifiers and regions exhibit consistent behavior.
15. **JWE/nested JWT:** if supported, each layer is tested with its proper mechanism.
16. **Logging:** no raw JWTs, Authorization headers, or secrets are logged.
17. **Repeatability:** tests are reproducible with deterministic fixtures, clocks, and state.

## 20. Key Takeaways

- Compact JWS has three segments; the signing input is the encoded protected header, a dot, and the encoded payload.
- Modifying the protected header or payload while keeping the old signature must invalidate the signature.
- Modifying the signature segment must be detected by cryptographic verification, not merely format checks.
- Tamper tests and signed-valid policy tests are two distinct categories; both are required to prove integrity and issuer/audience/type/claims policies.
- Header tests should cover alg, kid, typ, crit, jku/x5u, and altered JSON representations.
- Payload tests should cover iss, aud, sub, scope, roles, tenant, exp, nbf, iat, and required claims.
- Serialization tests must cover segment count, Base64URL, malformed JSON, and duplicate members.
- A rejected token must never create a principal, return protected data, or cause side effects.
- Test across verifiers, instances, regions, and direct call paths; do not test only the API Gateway.
- JWE uses authentication tags and its own decryption workflow; do not confuse it with JWS signature verification.

**Technical references:** RFC 7515 (JSON Web Signature); RFC 7516 (JSON Web Encryption); RFC 7517 (JSON Web Key); RFC 7518 (JSON Web Algorithms); RFC 7519 (JSON Web Token); RFC 8725 (JSON Web Token Best Current Practices); RFC 6750 (The OAuth 2.0 Authorization Framework: Bearer Token Usage). These standards define serialization, signatures, encryption, and token processing; the test harness must verify the exact signing input bytes and application security invariants.
