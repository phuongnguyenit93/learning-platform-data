# Token Validation Test

## 1. What Does Token Validation Testing Prove?

A **token validation test** verifies that a component accepts only tokens that satisfy its trust contract, while rejecting tokens that are malformed, from the wrong issuer, for the wrong recipient, expired, or unsuitable for the intended purpose.

An API must never establish a principal simply because it can decode a payload or see a `sub` claim. The test suite must prove the token was processed according to its credential type, trust configuration, and required conditions at that boundary.

For example, a validly signed token issued by the enterprise IdP for `report-api` must not be accepted automatically at `course-api`. Likewise, an ID token intended for client login is not by default a valid access token for an API. These cases matter because the token data appears valid and can pass tests that only check signatures.

The goal is not to generate lots of broken token strings and check that the API returns a non-200 code. You need to know **which condition is violated, whether the request traversed the real validator, and whether the system prevented identity creation or protected side effects**.

## 2. Defining Token Type and Contract Before Writing Expectations

### 2.1. There Is No Single Validator for Every Token

| Input Type | Typical Consumer | Details to Define When Testing |
| --- | --- | --- |
| Self-contained access token | Resource server/API | Profile, issuer, audience, cryptography, lifetime, and extra constraints |
| Opaque access token | API or state-checking component | Trusted lookup method, active state, and metadata needed by recipient |
| OIDC ID token | Client/Relying Party | Identity verification rules and transaction binding of the corresponding flow |
| Refresh token | Token endpoint per supported mechanism | Client/grant binding and lifecycle; never treat as a regular API credential |
| App-specific session token | App that established the session | Session contract, issuer, validity, and revocation |
| Sender-constrained token | Recipient supporting corresponding mechanism | Verify additional proof of possession, not just read the token |

JWT is a claim representation format, not a single access purpose. Required claims depend on the profile/protocol and application; not every JWT shares the same required field set. Separate formatting rules from the usage contract. [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519.html)

### 2.2. Documenting the Contract of the Boundary Under Test

An illustrative API contract might state:

```yaml
boundary: course-api-bearer
credential: signed_jwt_access_token
trustedIssuer: https://identity.example.org
acceptedAudience: course-api
allowedAlgorithms:
  - RS256
requiredClaims:
  - iss
  - sub
  - aud
  - exp
  - iat
clockSkewSeconds: 0
unknownKeyBehavior: bounded_refresh_then_reject_if_unresolved
```

This is an illustrative test description, not a standard product configuration. `RS256`, the claim set, and zero clock skew are example choices for clear expectations, not a universal recommendation for all deployments.

The contract must also specify key source, data types, subject semantics, allowed token types, revocation state, and failure behavior when dependencies fail. Requirements for authentication freshness, tenant, or sender constraints must be specified separately rather than inferred from a valid signature.

## 3. Choosing the Right Test Layer for What Needs Proving

### 3.1. Validator Unit Tests

Feed tokens and verification context into the real validator using a controlled clock, trust profile, and key source. Verify acceptance/rejection, output principal, and error classification per the internal contract.

If a mock validator returns an authenticated principal, that test does not test token validation. It may test a downstream controller or authorization, provided it is named and reported accurately within that scope.

### 3.2. API Boundary Integration Tests

Send credentials through the application's actual ingress path to test filters, header parsers, validator configuration, and security context creation. Prove the endpoint was not accidentally excluded from the security chain or accepting tokens via an unintended mechanism.

A negative API test should verify the protected handler does not execute business logic. Do not check only for an exception inside the validator while overlooking that a filter might catch the exception and continue the request.

### 3.3. Integration Tests with the Issuer

A set of cases using the test environment's IdP/authorization server can test real profiles, audiences, issuance, rotation, and revocation. This layer complements self-signed fixtures, without replacing deterministic fault injection at lower layers.

Never use real user tokens or production credentials as test data. Each environment needs dedicated namespaces, keys, and test accounts so tests can never cause test tokens to be accepted outside intended scope.

## 4. Creating a Baseline Valid Token as a Control

### 4.1. One Valid Fixture, One Fixed Timestamp

Pick a controllable clock at time `T0`. An illustrative payload for the example profile:

```json
{
  "iss": "https://identity.example.org",
  "sub": "subject-test-17",
  "aud": "course-api",
  "iat": 1700000000,
  "nbf": 1700000020,
  "exp": 1700000330
}
```

In this fixture, set `T0 = 1700000030`, so `iat = T0 - 30`, `nbf = T0 - 10`, `exp = T0 + 300`. These numbers are test data for a fixed clock, not tokens meant for real-time use.

The token is signed with a **test-only** private key; the validator trusts the corresponding public key via the configured test key source. The header specifies an allowed algorithm and valid key reference. The JSON payload above is not yet a signed token and cannot be used directly as a credential.

Before negative cases, confirm the baseline fixture is accepted by the validator and the principal has the right issuer/subject. For API tests, ensure the endpoint actually succeeds when given both a valid token and required permissions; otherwise, subsequent cases might all fail for reasons unrelated to the token.

### 4.2. Varying One Condition Under Test

To test a wrong audience, generate a validly signed token whose audience is not intended for the API. Merely editing the payload in the token string without re-signing can cause the validator to reject due to an invalid signature, leaving audience checking unproven.

The same rule applies to `exp`, `nbf`, issuer, subject, and required claims. Only integrity-tampering cases should intentionally alter the message without creating a valid new signature.

Some constraints cannot be fully isolated due to how a validator selects trust profiles. Do not force a specific internal error ordering unless the contract requires it, but design fixtures so the target condition is genuinely challenged and collect extra evidence when needed.

## 5. Format and Credential-Extraction Test Group

| Case | Verification Purpose |
| --- | --- |
| Missing credential | Protected endpoint creates no default principal |
| Unsupported scheme | Arbitrary string is not treated as a bearer token |
| Header missing token part or conflicting multiple credentials | Parser follows explicit contract, never picking the higher-privileged identity |
| Wrong segment count or invalid encoding | Does not proceed with an improperly parsed payload |
| Wrong payload/header data types | Does not coerce arbitrary types into a valid identity |
| Token exceeds designed size limit | Controlled rejection without exhausting resources |
| JSON with duplicate security fields in disallowed profiles | Prevent parser and validator from interpreting two different values |
| Token type unsupported at endpoint | Does not fall back to a looser verification path |

For duplicate fields or unusual encoding, build fixtures preserving the exact raw input string. If a helper parses JSON and re-serializes it, dropping duplicate fields, the test case no longer tests the intended condition.

Do not assume every header variation must be rejected; parsers must adhere to protocol and endpoint contracts. Test suites should cover valid supported forms as well as forbidden forms, avoiding inventing an incompatible custom rule.

## 6. Cryptography, Algorithm, and Key Source Test Group

Rules on algorithms, keys, audience, and token types must rely on the configured trust profile rather than letting the token decide. RFC 8725 stresses verifying algorithms and separating rules for different JWT types. [RFC 8725](https://www.rfc-editor.org/rfc/rfc8725.html)

For an illustrative profile accepting only `RS256`-signed JWTs, required cases include:

| Case | Setup | Expected at Boundary |
| --- | --- | --- |
| Valid key and algorithm | Baseline fixture | Accepted if remaining conditions pass |
| Tampered payload | Modify one payload byte without valid re-signing | Rejected |
| Tampered signature | Modify signature portion of fixture | Rejected |
| Untrusted key | Signed with another unapproved test key | Rejected |
| Disallowed algorithm | Cryptographically valid token under another algorithm | Rejected per profile |
| Unprotected token | Format failing profile's signed requirement | Rejected |
| Unresolvable key reference | No matching trusted key after allowed resolution mechanism | Rejected without falling back to any arbitrary key |
| Input-supplied key source | Token proposes a source outside configured trust | Does not expand trust or fetch arbitrarily |

A key ID is only a reference to select a key within a trusted context; it does not prove the key is authoritative. Test suites can use a mocked key source and inspect calls to confirm the validator does not reach unauthorized addresses or trigger infinite refreshes.

Algorithm error tests must genuinely reach the algorithm decision. A fixture with broken base64 encoding only proves the parser rejects malformed input, not that an algorithm allowlist is enforced. Likewise, do not let a test helper block unknown algorithms first and treat that as proof the production validator is safe.

## 7. Issuer, Audience, Subject, and Token Type Test Group

### 7.1. A Valid Signature Is Not Enough

An issuer may mint tokens for multiple clients and APIs. A token accepted by one recipient must not automatically work elsewhere. For the illustrative profile, verify:

- The right issuer is accepted; different or missing issuers are rejected.
- Audiences containing an authorized recipient are processed per profile; audiences not for the API or missing required audiences are rejected.
- `aud` uses valid supported formats, including arrays if allowed by profile; other types are handled properly.
- Valid subjects map to the right principal; missing/empty subjects are rejected if disallowed.
- An identical subject string from another source does not merge into an account of a trusted issuer.

Do not normalize issuers in a way that conflates two distinct namespaces just to make tests pass. Comparison rules must come from the active protocol/profile, not from an impression that two URLs "look similar."

### 7.2. Preventing Token Type Confusion

Create fixtures with similar formats but different purposes: ID tokens, access tokens for other APIs, email confirmation tokens, or custom session tokens. Verify they are not accepted outside contract, even from the same issuing organization or for the same subject.

If the profile relies on token type, audience, claim namespace, or separate keys to distinguish them, tests must cover those constraints. Do not merely rename a helper variable from `idToken` to `accessToken` and assume the fixture differs semantically.

A refresh token must not become a resource-API credential simply because the backend recognizes the string. For sender-constrained tokens, include cases with a valid token but missing/invalid proof; validating the token string alone does not prove binding is enforced.

## 8. Testing Time with a Controllable Clock

### 8.1. Expiration and Not-Before

Under JWT semantics, `exp` bounds acceptance before expiration; `nbf` indicates the time before which the token must not be accepted. Clock leeway, if any, must be explicitly configured and tested. [RFC 7519, Time Claims](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.4)

With zero skew configured in the example:

| Condition at `now` | Expected Time-Condition Result |
| --- | --- |
| `now = exp - 1` second | Not yet expired |
| `now = exp` | Expired, rejected |
| `now = exp + 1` second | Expired, rejected |
| `now = nbf - 1` second | Not yet valid, rejected |
| `now = nbf` | `nbf` condition satisfied |
| `now = nbf + 1` second | `nbf` condition satisfied |

Rows describe only the constraint under test; tokens must still pass all other conditions. Fixtures need a long enough validity span so `nbf` checks do not simultaneously fail due to `exp`.

If the deployment permits skew, test just inside, at, and outside leeway boundaries per the library/config contract. Do not configure huge skew in tests just to keep fixtures permanently valid. Nor should tests sleep in real time waiting for expiration if the test layer can control the clock.

### 8.2. Required Claims and Data Types

In the example profile, `exp` and `iat` are required while `nbf` may be absent. Thus missing `exp` must be rejected, whereas missing `nbf` does not invalidate a token when all other conditions pass.

Test wrong timestamp types, wrong contract units, or values unrepresentable by the library. Do not assume all time fields are date strings or automatically divide milliseconds to "fix" invalid input.

`iat` does not automatically replace `auth_time` or proof of recent user authentication. If the profile enforces maximum token age or disallows future issuance timestamps beyond leeway, add cases for those exact rules. Never invent an arbitrary rule for all JWTs and call it a universal format requirement.

## 9. For OIDC, Also Test Transaction Context

ID tokens are processed at the client/RP per the corresponding OIDC flow. OpenID Connect Core defines specific validation rules including issuer, audience, and nonce/authorized party conditions where applicable. Test suites must match the exact profile and flow the app supports. [OpenID Connect Core — ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation)

Scenarios to include in test design:

- Valid transaction and matching ID token create the right session/account.
- Request specified a nonce, but the token lacks the matching nonce per contract.
- Results from a different transaction cannot attach to the current context.
- Tokens for another client or with audience/authorized-party structures failing flow rules are rejected.
- When fresh authentication is required, authentication timestamp data is checked properly rather than substituting token issuance time.

Callback cases must also verify login-flow transaction binding; validating an ID token in a unit test does not prove the real callback handled it properly. `state`, `nonce`, and PKCE serve distinct purposes and must not be treated as redundant checks to omit casually.

For replay testing, explicitly identify what is single-use. Do not assume every bearer access token can be used for only one request: many access tokens are designed for reuse while valid. Replay cases for login transactions, authorization codes, or dedicated proofs need expectations matching those exact mechanisms.

## 10. Opaque Tokens and Introspection

Do not attempt to parse every token as a JWT. When an API uses introspection, tests must check the trusted channel and provider, the `active` state, and metadata needed by the resource server.

RFC 7662 defines `active` as a boolean in the introspection response. HTTP 200 does not automatically mean the token is active; an `active=false` response is a state that must be handled. [RFC 7662 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2)

| Response / Scenario | What to Check |
| --- | --- |
| `active=true` with matching metadata | Proceed to permission checks per contract |
| `active=false` | Do not create an accepted context for the resource |
| Missing `active` or wrong type | Do not coerce to true or treat missing as valid |
| Metadata does not match recipient | Do not treat active state as access to every API |
| Endpoint timeout/error | Do not turn dependency failure into a valid token |
| Response not from trusted source | Do not accept simply because JSON matches schema |

If `active=true` yet scopes are insufficient for the action, the token may pass validation and be denied at authorization. Test suites must distinguish both outcomes rather than labeling every failed business operation as a token error.

If introspection responses are cached by design, test freshness, token expiration where present, and revocation impact. A cached response is not fresh confirmation from the authorization server at the current moment.

## 11. Testing Key Caches, Rotation, and Revocation

### 11.1. Key Sets Have a Lifecycle

An illustrative state sequence:

```text
Initial: validator trusts K1
  → introduce K2 into key source per schedule
  → valid tokens signed by K2 verify after allowed refresh
  → K1 remains trusted only within designed scope and transition window
  → once K1 trust ends, tokens relying on K1 follow the updated state
```

Expectations must align with the rotation plan and real cache contract. Do not add a transition grace window for compromised keys, nor demand validators know every change instantly if the architecture lacks a mechanism guaranteeing it. Instead, verify committed bounds and update workflows.

Add cases for temporary key-source failures, unknown key IDs, concurrent requests triggering refresh, and stale source data reverting to an older version. Confirm no infinite refresh loops, load amplification, or unintended restoration of revoked trust occur.

### 11.2. Token Revocation Is More Than Signature Checking

A JWT with a valid signature and unexpired lifetime may not reflect the latest account/grant state. If the system checks revocation, account status, or session version, tests must traverse that exact path.

If the API validates purely offline without another revocation mechanism, do not assert that an existing token loses validity immediately simply because an account row was locked. Specify the true validity window and compensating controls the real architecture uses.

Sessions, refresh tokens, and access tokens can follow different revocation mechanisms. A test calling a logout endpoint successfully does not prove every credential type across every recipient is invalidated.

## 12. API Assertions: Where Must a Rejected Token Stop?

For rejected tokens, verify per the API contract:

- No trusted principal is created from unverified claims.
- No protected business logic is invoked or unauthorized changes made.
- No sensitive resource data is returned in body or headers.
- Error responses are appropriate without leaking raw tokens, secrets, or unnecessary internal details.
- Observability events distinguish invalid credentials from key-source/introspection errors when required by contract.

Avoid coupling every case to an exact exception string that may change across library versions. Test stable observable behavior and error classifications published by the app; assert exact error messages only when that wording is truly a maintained contract.

For valid tokens, verify the principal carries the right issuer and subject, then verify an allowed operation. Add a case with a valid token lacking permission to prove the system does not conflate "validation passed" with "all actions permitted."

## 13. Illustrative Test Case and Avoiding False Expectations

```yaml
id: TOKEN_AUD_02
boundary: course-api-bearer
fixture:
  base: valid_access_token_at_fixed_clock
  change:
    aud: report-api
  signWith: trusted_test_key_K1
expected:
  credentialAccepted: false
  trustedPrincipalCreated: false
  protectedBusinessCall: none
  resourceState: unchanged
```

This schema illustrates test data only. `signWith` represents fixture generation inside the test environment; never put private keys into test case files or logs. Because the signature remains valid under a trusted key, this case challenges recipient scoping rather than corrupting token bytes.

Conceptual sequence:

```text
given: fixed clock, trust profile, and test key source
given: baseline fixture accepted in the same environment
given: variant with one defined violation
when:  submit variant to the exact boundary
then:  verify validation outcome and principal
then:  verify handler/resources experienced no unauthorized effects
```

An audience case can pass falsely if the baseline token would also fail due to system clock expiration, an unreachable test key source, or another unmet endpoint precondition. Positive controls and controlled test data separate security bugs from setup bugs.

## 14. Maintaining the Suite and Evidence

Group cases with identifiers by constraint: format, cryptography, trust, issuer, audience, token type, timing, transaction, state, and enforcement effects. Tie them to specific boundaries/profiles rather than dumping everything into one "bad token" test.

When updating libraries or trust configs, re-run affected cases and verify expectations against the contract. Do not change expectations merely because a new version accepts an unapproved form. Conversely, do not assume a change in error text is a security regression if protective behavior remains intact.

Test evidence must record case ID, profile, clock, app/config version, and observed outcome. Never log raw credentials or build fixtures from captured real user tokens. Even mutated fixtures can contain sensitive data if derived from real records.

Effective token validation tests prove the right issuer, right recipient, right type, right validity, and right credential constraints at a specific boundary. Combining valid fixtures, targeted variants, and downstream effect checks enables the suite to catch misaccepted tokens rather than merely proving the parser can return an error.
