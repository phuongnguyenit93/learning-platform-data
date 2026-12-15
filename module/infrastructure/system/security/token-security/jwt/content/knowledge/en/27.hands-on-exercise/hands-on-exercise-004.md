# Experimenting with Claim Tampering and Detecting Invalid Signatures

## 1. Exercise Objectives

In this lesson, you will create and verify a signed JWT in a lab environment, then modify individual parts of the token to observe the difference between structural errors, signature errors, and claim policy errors.

Points to prove through experimentation:

- A JWT can be decoded and its payload read without verifying the signature.
- Modifying the payload or protected header while keeping the original signature changes the signing input and causes JWS verification to fail.
- Modifying the signature or splicing segments must also be detected.
- A validly re-signed JWT can still be rejected due to invalid issuer, audience, timestamps, scope, or tenant.
- The system must trust claims only after cryptographic verification and completion of required profile checks.

This is a comprehensive hands-on exercise in the Security - JSON Web Token (JWT) module, Comprehensive Hands-on Exercises chapter. The steps use language-independent concepts and pseudocode based on proven JOSE/JWT libraries. The scope does not depend on Java, Spring Security, or any specific framework.

## 2. Lab Scope and Safety

Perform this only in a test environment you control:

- Use a mock issuer and a mock API.
- Use a private key generated specifically for the lab.
- Use synthetic subjects, tenants, and data.
- Never use production tokens, keys, accounts, or data.
- Never send modified tokens to external systems.
- Never attempt to modify other people's JWTs or bypass systems you are not authorized to test.

The lab uses an asymmetrically signed JWS to clearly separate roles:

- The test issuer holds the private key to sign tokens.
- The test Resource Server holds only the public key to verify.
- The practitioner creates token variants within the lab's scope.

You may use a signature algorithm supported by your JOSE library and permitted by policy, such as `RS256` or `ES256`. Do not write cryptographic algorithms from scratch. If your real system uses a different algorithm, adjust the fixture to match the supported profile.

## 3. Architecture and Sample Data

Lab model:

~~~mermaid
flowchart LR
    I["Test Issuer"] -->|"JWS + private signing key"| C["JWT Test Client"]
    C -->|"Bearer token"| R["Test Resource Server"]
    R --> K["Trusted public key"]
    R --> P["Validation policy"]
    P --> O["Accept or Reject"]
~~~

Fixed parameters:

| Component | Value |
| --- | --- |
| Issuer | https://lab-id.example.test/ |
| Resource Server | Orders API |
| Expected audience | https://lab-api.example.test/orders |
| Subject | user-42 |
| Client | lab-web-client |
| Tenant | tenant-blue |
| Scope | orders:read |
| Signing algorithm | RS256 or an asymmetric algorithm permitted by the lab |
| Token profile | JWT Access Token per lab policy |

Preconfigured on the Resource Server:

- Trusts the exact lab issuer.
- Public key matching the lab issuer's private key.
- Fixed algorithm allowlist.
- Exact audience of the Orders API.
- Expected token profile.
- Fixed test clock for validating `exp` and `nbf`.
- Read permission limited to `tenant-blue`.

Do not pull issuer, key URL, or algorithm allowlist from an unverified token. Trust configuration is selected from the lab endpoint.

## 4. Preparing the Baseline Token

Have the Test Issuer create a JWS with the following claims:

~~~json
{
  "iss": "https://lab-id.example.test/",
  "sub": "user-42",
  "aud": "https://lab-api.example.test/orders",
  "client_id": "lab-web-client",
  "tenant_id": "tenant-blue",
  "scope": "orders:read",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900,
  "jti": "lab-token-0001"
}
~~~

Sample protected header:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "lab-signing-key-01"
}
~~~

The timestamps above are illustrative fixtures only. When running the lab, configure the test clock accordingly or generate `iat`, `nbf`, and `exp` relative to the test timestamp. Do not let results depend on arbitrary real-world time.

Store the baseline token in memory or a protected fixture file in the lab environment. Name the variants:

- T0: valid baseline token.
- T1: modified payload keeping old signature.
- T2: modified protected header keeping old signature.
- T3: modified signature.
- T4: re-signed token with wrong audience.
- T5: re-signed token with invalid timestamps.
- T6: re-signed token with wrong tenant or scope.

Do not include raw tokens in logs, screenshots, or reports.

## 5. Understanding JWS Structure Before Tampering

JWS Compact Serialization has three segments, separated by two periods:

~~~text
BASE64URL(protected-header)
.
BASE64URL(payload)
.
BASE64URL(signature)
~~~

Illustrative representation:

~~~text
eyJhbGciOiJSUzI1NiIsInR5cCI6ImF0K2p3dCIsImtpZCI6ImxhYi1zaWduaW5nLWtleS0wMSJ9
.
eyJpc3MiOiJodHRwczovL2xhYi1pZC5leGFtcGxlLnRlc3QvIiwic3ViIjoidXNlci00MiIsLi4ufQ
.
<signature-bytes-encoded>
~~~

The strings above illustrate structure only, not a complete usable token.

### 5.1. The Payload Is Readable but Untrusted

Base64URL is a data representation encoding, not secret encryption. The first two segments can be decoded to view JSON without needing either the private or public key.

However:

- Decoding does not verify the signature.
- Successful JSON parsing does not prove the token was issued by the issuer.
- Claims that look valid can still have been altered.
- Never use freshly decoded data to grant permissions before verifying.

### 5.2. The Signing Input Is a Specific Byte Sequence

For JWS Compact, the signing input is:

~~~text
ASCII(BASE64URL(protected-header) + "." + BASE64URL(payload))
~~~

The signature is computed over this exact byte sequence. Changing the payload, header, representation, or even one byte in the signing input causes the old signature to no longer match.

Do not parse JSON and arbitrarily re-serialize it before verifying. Do not manually reconstruct the signing input with custom logic when a JOSE library can handle the original token directly.

## 6. Step 1: Verify the Baseline Token

Send T0 to the Orders API test endpoint.

Expected verification flow:

1. Parse the token within size limits.
2. Select the Orders API policy from endpoint configuration.
3. Check that the algorithm is in the allowlist.
4. Look up the public key in the configured JWKS or trust store.
5. Verify the JWS using the JOSE library.
6. Check `typ` and the Access Token profile.
7. Check `iss` and `aud`.
8. Check `exp`, `nbf`, and required claims.
9. Check scope and tenant.
10. Perform authorization on the simulated resource.

Expected results:

| Item | Result |
| --- | --- |
| Parse | Success |
| Signature | Valid |
| Issuer | Matches |
| Audience | Matches Orders API |
| Token profile | Matches |
| Timestamps | Within validity window |
| Scope | Has `orders:read` |
| Tenant | `tenant-blue` |
| Outcome | Accepted if subject is permitted to read the resource |

Record the fixture ID, policy ID, outcome, and request ID. Do not log the token.

## 7. Step 2: Modify the Payload While Keeping the Old Signature

This is the primary experiment proving that the signature protects the payload.

### 7.1. Changing the Subject

Make a copy of T0. Decode the payload and change:

~~~json
"sub": "user-42"
~~~

to:

~~~json
"sub": "user-admin"
~~~

Base64URL-encode the new payload, then assemble it with the original protected header and old signature. Do not re-sign the token.

Send the variant to the lab endpoint.

Expected outcome:

- The token parses structurally.
- The payload decodes and shows the new subject.
- The signing input has changed.
- The old signature is no longer valid.
- The Resource Server rejects the token before using the new subject for authorization.

Observation point: if the system still accepts the token or uses the new subject despite the invalid signature, this is a critical flaw at the verification boundary.

### 7.2. Changing the Scope

On a fresh copy of T0, change:

~~~json
"scope": "orders:read"
~~~

to:

~~~json
"scope": "orders:read orders:write"
~~~

Keep the original signature.

Expected outcome is a signature verification failure. The API must not grant write permissions simply because the payload displays an extra scope.

### 7.3. Changing the Audience

Change the audience from Orders API to:

~~~json
"aud": "https://lab-api.example.test/admin"
~~~

Keep the original signature.

Expected outcome: signature verification failure. Do not treat the new audience as authenticated data.

### 7.4. Changing Timestamps

Change `exp` to a value far in the future, keeping the old signature. The outcome must be a signature verification failure. Do not accept the token just because the new `exp` appears valid.

### 7.5. Changing the Tenant

Change `tenant-blue` to `tenant-red`, keeping the old signature. The outcome must be a signature verification failure. Do not allow access to `tenant-red` data.

## 8. Step 3: Modify the Protected Header While Keeping the Old Signature

The protected header is part of the signing input. Therefore, modifying the header also invalidates the old signature.

Test each variant on an independent copy:

| Change | Expected Outcome |
| --- | --- |
| Change `kid` to another key | Reject; do not use keys outside trust store |
| Change `typ` from `at+jwt` to another type | Reject due to invalid signature or profile mismatch |
| Change `alg` to an algorithm outside allowlist | Reject by policy before or during verification |
| Add an unsupported header parameter | Reject if profile/parser requires |
| Change header order or content and re-serialize | Old signature no longer matches signing input |

The exact order of error checks depends on the library. The system may reject a disallowed `alg` before performing verification; what matters is that the token is rejected.

Do not alter `alg` to try forcing a verifier to use a different algorithm. This is a negative test in the lab to confirm allowlist and key binding enforcement.

## 9. Step 4: Modify the Signature

Create variants:

- Change one character in the signature segment.
- Delete part of the signature.
- Add a non-Base64URL character.
- Replace the signature with an empty string.
- Use the signature from another token of the same issuer with a different payload.

Expected outcome:

- Malformed tokens are rejected at the parse step.
- Structurally valid tokens with mismatched signatures are rejected at the verification step.
- A signature taken from another token fails to verify the current signing input.
- No variant produces a validated token context.

Do not guess or manually compute signatures. Use the JOSE library to create the baseline token and perform segment mutations in the test harness.

## 10. Step 5: Distinguish Signature Failures from Claims Failures

Previous steps proved that altering data while keeping the old signature causes signature verification to fail. This step proves that a token with a valid signature can still violate policy.

In the lab, use the Test Issuer and lab private key to re-sign the modified payload. This simulates the issuer issuing a token that fails policy; never use production keys or third-party keys.

Flow:

1. Create new claims.
2. Sign using the Test Issuer's private key.
3. Keep the protected header and lab-permitted algorithm.
4. Send the token to the Resource Server.
5. Confirm the signature is valid.
6. Confirm claim policy rejects the token.

### 10.1. Wrong Audience with Valid Signature

Claims:

~~~json
{
  "iss": "https://lab-id.example.test/",
  "sub": "user-42",
  "aud": "https://lab-api.example.test/profiles",
  "scope": "orders:read",
  "iat": 1893456000,
  "exp": 1893456900
}
~~~

Re-sign with the lab private key.

Expected outcome:

- Signature: valid.
- Issuer: valid.
- Audience: wrong for Orders API.
- Final outcome: rejected due to audience mismatch.

### 10.2. Wrong Issuer with Valid Signature

Create a token signed with the lab key whose `iss` claim declares an issuer different from the policy issuer.

Expected outcome:

- If the key resolver is selected from the lab issuer policy, the signature may verify with the lab key.
- The `iss` claim does not match trust configuration.
- Token is rejected.

Do not use an unverified `iss` claim to dynamically fetch JWKS or alter trust configuration.

### 10.3. Expired Token with Valid Signature

Sign a token with `exp` in the past relative to the test clock. Do not rely on wall-clock time; set an explicit test clock.

Expected outcome:

- Signature: valid.
- Issuer/audience/profile: valid.
- `exp`: invalid.
- Final outcome: rejected due to expired token.

### 10.4. Token Before `nbf`

Sign a token with `nbf` further in the future than the configured leeway relative to the test clock.

Expected outcome: valid signature, but the token is rejected because it is not yet valid.

### 10.5. Insufficient Scope

Sign a valid token with the Orders API audience whose scope is only:

~~~json
"scope": "orders:read"
~~~

Send a request performing a write operation requiring `orders:write`.

Expected outcome:

- Signature and basic claims are valid.
- Audience is valid.
- Scope is insufficient for the operation.
- Authorization denies the request.

This is an authorization failure, not a signature failure.

### 10.6. Tenant Mismatch

Sign a valid token with `tenant-blue` and send a request targeting a `tenant-red` resource.

Expected outcome:

- Signature is valid.
- Audience is valid.
- Tenant/resource context mismatches.
- Denied at the tenant/resource authorization boundary.
- Do not read, modify, or emit events related to `tenant-red`.

## 11. Result Classification Table

| Variant Type | Signature | Claims/Profile | Outcome |
| --- | --- | --- | --- |
| Baseline token | Valid | Valid | Accepted if authorization passes |
| Modified payload, old signature kept | Invalid | Untrusted | Rejected |
| Modified header, old signature kept | Invalid or rejected earlier by policy | Untrusted | Rejected |
| Modified signature | Invalid | Untrusted | Rejected |
| Re-signed token, wrong `aud` | Valid | Wrong audience | Rejected |
| Re-signed token, wrong `iss` | May be valid with lab key | Wrong issuer | Rejected |
| Re-signed token, past `exp` | Valid | Expired | Rejected |
| Re-signed token, future `nbf` | Valid | Not yet valid | Rejected |
| Re-signed token, missing scope | Valid | Claims valid for lower privilege | Authorization denied |
| Re-signed token, resource tenant mismatch | Valid | Unsuitable context | Rejected |

Do not lump every error into "invalid signature". Errors must be classified accurately for operations and testing, though external responses should not leak sensitive internal details.

## 12. Secure Verification Flow

A Resource Server should process requests in a controlled order:

~~~mermaid
flowchart TD
    A["Receive token"] --> B["Parse with size limits"]
    B --> C["Select policy from trusted endpoint"]
    C --> D["Check alg and find key in trust store"]
    D --> E["Verify signature via JOSE library"]
    E --> F{"Signature valid?"}
    F -- "No" --> X["Reject: invalid token"]
    F -- "Yes" --> G["Check typ/profile, iss, and aud"]
    G --> H["Check exp, nbf, iat, and claims"]
    H --> I["Check revocation/binding if required"]
    I --> J["Authorization: scope, tenant, ownership"]
    J --> K{"Permitted?"}
    K -- "No" --> Y["Deny authorization"]
    K -- "Yes" --> Z["Process request"]
~~~

Unverified headers and payloads are untrusted input. Never use `sub`, `scope`, or `tenant` from a token before the signature and profile have been verified.

If nested JWTs are present, verify each layer per profile. If using JWE, process plaintext only after authenticated decryption succeeds.

## 13. Pseudocode for the Test Harness

~~~text
function createBaselineToken(testIssuer, validClaims, policy):
    return joseLibrary.sign(
        claims = validClaims,
        privateKey = testIssuer.privateKey,
        algorithm = policy.allowedSigningAlgorithm,
        protectedHeader = policy.expectedProtectedHeader
    )

function mutateSegmentWithoutResigning(token, segment, mutation):
    parts = splitCompactJws(token)
    parts[segment] = mutation(parts[segment])
    return joinWithDots(parts)

function runValidationCase(token, endpoint, expected):
    result = resourceServer.validate(token, endpoint)

    assert result.accepted == expected.accepted
    assert result.failureCategory == expected.failureCategory
    assert noUnauthorizedSideEffectOccurred()
    assert auditDoesNotContainRawToken()

function testPayloadTampering():
    original = createBaselineToken(testIssuer, validClaims, policy)
    changed = mutateSegmentWithoutResigning(
        original,
        PAYLOAD_SEGMENT,
        replaceSubject("user-42", "user-admin")
    )
    runValidationCase(
        changed,
        ordersEndpoint,
        expected = { accepted: false, failureCategory: SIGNATURE_INVALID }
    )

function testSignedButWrongAudience():
    claims = copy(validClaims)
    claims.aud = profileApiAudience
    newlySigned = createBaselineToken(testIssuer, claims, policy)
    runValidationCase(
        newlySigned,
        ordersEndpoint,
        expected = { accepted: false, failureCategory: AUDIENCE_MISMATCH }
    )
~~~

The pseudocode illustrates the responsibilities of the test harness; function names are not APIs of a specific library. `mutateSegmentWithoutResigning` is used solely on lab fixtures. Do not print raw tokens to the console or test reports.

## 14. Verifying Data Is Not Used Before Verification

A dangerous bug occurs when an application decodes the payload, reads `sub` or `scope`, and runs partial logic before verifying the signature.

Create a test whose payload is tampered to an administrative subject while keeping the old signature. Then observe:

- No data queries are executed for the forged subject before verification.
- No sessions or cache entries are created from unverified claims.
- No messages/events containing the forged subject are emitted.
- No audit log records that an administrative user performed the action.
- No response contains data belonging to the forged subject.

If the application has middleware or a gateway, test paths both before and after middleware. Do not test the validator only in isolation.

## 15. Additional Variants

### 15.1. Changing JSON While Preserving Meaning

Try changing whitespace, JSON property order, or escaping in the payload while keeping the old signature.

Result: the signing input changes, so the old signature is no longer valid, even though the parsed JSON represents equivalent data.

### 15.2. Duplicate JSON Members

Create a test payload containing two properties with the same name, e.g., two `aud` values. Different parsers may handle duplicate members differently.

The safe outcome is rejecting ambiguous structures per parser/profile policy. Do not let a gateway and downstream service interpret two different values.

### 15.3. Claims with Wrong Data Types

Re-sign a lab token for these cases:

- `exp` as a string instead of a `NumericDate`.
- `aud` as an object.
- `scope` as an object instead of the format supported by the profile.
- `tenant_id` as an array when policy expects a single value.
- `iat` as a number out of reasonable range.

The signature may be valid, but claims/profile validation must reject the token.

### 15.4. Invalid Base64URL or Compact Serialization

Try:

- Disallowed empty segments.
- Missing or extra periods.
- Non-Base64URL characters.
- Token with too many segments.
- Token exceeding size limits.

The outcome must be a parse failure before creating a validated context.

## 16. Comprehensive Test Matrix

| ID | Operation | Signature | Policy/Authorization | Outcome |
| --- | --- | --- | --- | --- |
| L-001 | Baseline token | Valid | Passes | Accept |
| L-002 | Modify `sub`, keep signature | Invalid | Claims not evaluated | Reject |
| L-003 | Modify `scope`, keep signature | Invalid | Claims not evaluated | Reject |
| L-004 | Modify `aud`, keep signature | Invalid | Claims not evaluated | Reject |
| L-005 | Modify `exp`, keep signature | Invalid | Claims not evaluated | Reject |
| L-006 | Modify tenant, keep signature | Invalid | Claims not evaluated | Reject |
| L-007 | Modify protected header | Invalid or rejected earlier by policy | Not accepted | Reject |
| L-008 | Modify signature | Invalid | Claims not evaluated | Reject |
| L-009 | Use signature from another token | Invalid | Claims not evaluated | Reject |
| L-010 | Re-sign with wrong audience | Valid | Wrong audience | Reject |
| L-011 | Re-sign with wrong issuer | May be valid with lab key | Wrong issuer | Reject |
| L-012 | Re-sign with past `exp` | Valid | Expired | Reject |
| L-013 | Re-sign with future `nbf` | Valid | Not yet valid | Reject |
| L-014 | Re-sign missing write scope | Valid | Insufficient scope | Authorization denied |
| L-015 | Re-sign `tenant-blue`, access `tenant-red` | Valid | Tenant mismatch | Reject |
| L-016 | Duplicate JSON member | Per fixture | Ambiguous structure | Reject |
| L-017 | Wrong claim type | Valid | Wrong profile | Reject |
| L-018 | Malformed token | Does not reach verify | Parse failure | Reject |
| L-019 | Valid token but revoked | Valid | Revocation policy fails | Reject |
| L-020 | Valid signature but wrong `typ` | Valid | Token profile mismatch | Reject |

## 17. Evaluation Criteria

The lab passes when:

- T0 is accepted under valid fixture and policy conditions.
- Every payload/header/signature modification without re-signing fails JWS verification.
- No unverified claim is used for authorization or side effects.
- Tokens re-signed with the test key but having wrong audience/issuer/time/profile are still rejected.
- Tokens with valid signatures and claims but missing scopes are denied the corresponding operation.
- Tenant mismatch causes no data leakage or side effects.
- Failures are clearly classified in the test harness.
- Logs and reports contain no raw tokens, private keys, or sensitive data.
- Results are consistent across replicas using the same policy.

If a modified token is still accepted, pause the lab and check:

1. Is the endpoint actually invoking the verifier?
2. Is there a code path that only decodes the JWT without verifying?
3. Is any validator configured to skip signature verification?
4. Is there an algorithm outside the allowlist or key confusion?
5. Is a cache or middleware returning stale results?
6. Is a downstream service trusting client-sent identity headers?

Do not relax policies just to make tests pass.

## 18. Common Mistakes During the Lab

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Only decoding a token and concluding it is valid | Decoding does not verify the signature | Invoke verification with a trusted key |
| Modifying payload but forgetting to keep old signature | No longer properly tests tampering | Create explicit mutation fixtures |
| Modifying payload and re-signing while expecting signature failure | The new signature may be valid | Classify as a claims/policy test |
| Using production private keys | Creates real credential risk | Use lab key pairs only |
| Testing only malformed tokens | Fails to check policy against valid signatures | Use validly signed tokens with invalid claims |
| Using an unpinned real clock | `exp`/`nbf` tests become flaky | Use a test clock |
| Checking only HTTP status | Side effects might happen before rejection | Inspect databases, events, and caches |
| Logging full tokens for debugging | Exposes bearer credentials | Log fixture ID and error category |
| Allowing the validator to load keys from headers | Creates trust/SSRF risk | Use a trusted key resolver |
| Merging signature and authorization into one error | Hard to isolate the failing layer | Separate cryptographic, claims, and authorization categories |

## 19. Lab Results Report

Each test case should record:

| Field | Content |
| --- | --- |
| Test ID | E.g., L-002 |
| Fixture ID | T1, T4, or fixture name |
| Endpoint | Orders API |
| Mutation | Payload subject, audience, signature, etc. |
| Signature result | Valid/Invalid/Not evaluated |
| Claims result | Pass/Fail/Not evaluated |
| Authorization result | Allow/Deny/Not evaluated |
| Side effect | None or description of fixture state change |
| Policy version | Test policy version |
| Result | PASS/FAIL |

Do not record raw tokens. If fixture correlation is needed, use a lab-specific random ID or a fingerprint used exclusively in the test environment; do not use a stable hash of a production token.

## 20. Completion Checklist

1. [ ] Created a dedicated issuer and key pair for the lab.
2. [ ] Configured trusted issuer, audience, algorithm allowlist, and token profile.
3. [ ] Created T0 with a valid signature and valid claims.
4. [ ] Verified T0 is accepted.
5. [ ] Modified each claim in the payload while keeping the old signature.
6. [ ] Confirmed all payload mutations cause verification to fail.
7. [ ] Modified the protected header and signature to test tampering detection.
8. [ ] Re-signed fixtures with the lab private key using wrong audience/issuer/time/tenant/scope.
9. [ ] Confirmed valid signatures do not allow tokens to bypass claims policies.
10. [ ] Verified tokens missing scopes are denied by authorization.
11. [ ] Verified tenant mismatches neither read nor modify data.
12. [ ] Verified claims are not used prior to verification.
13. [ ] Tested parse errors, duplicate members, type mismatches, and size limits.
14. [ ] Checked revocation, `typ`, and consistency across replicas.
15. [ ] Confirmed logs/reports contain no raw tokens or secrets.
16. [ ] Revoked or deleted lab keys, token fixtures, and lab data per cleanup procedures.

## 21. Related Standards

- **RFC 7515 — JSON Web Signature (JWS):** signing input, protected header, and signature verification.
- **RFC 7518 — JSON Web Algorithms (JWA):** signature algorithms and JOSE representations.
- **RFC 7519 — JSON Web Token (JWT):** claims and NumericDate.
- **RFC 7517 — JSON Web Key (JWK):** key representation and JWKS.
- **RFC 8725 — JSON Web Token Best Current Practices:** algorithm verification, issuer/audience validation, explicit typing, and preventing token confusion.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT Access Token profile.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer token usage and error responses.

**Key takeaway:** Modifying the payload or protected header while keeping the old signature must cause JWS verification to fail. If a token is re-signed with the issuer's key but contains invalid claims, the signature may still be valid and policy must reject it at the appropriate step. Testing both cases proves that the system separates integrity, token validation, and authorization.
