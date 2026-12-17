# Simulating Tokens with Wrong Issuer, Audience, or Nonce in an Isolated Environment

An OAuth 2.0/OpenID Connect (OIDC) client must not accept a token merely because it has valid JWT syntax or an apparently valid signature. Clients and resource servers must verify tokens against the right issuer, audience, expiration, and intended purpose. In OIDC, the client must also check `nonce` in the ID Token if a nonce was sent in the authentication request. Getting any of these bindings wrong can cause the application to accept the wrong identity, accept a token meant for another app/API, or bind an ID Token to the wrong login attempt.

This practice simulates three primary scenarios: a token with the wrong `iss`, a token with the wrong `aud`, and an ID Token with the wrong `nonce`. All operations occur in an isolated test environment with simulated issuers, test-only signing keys, a test client, and a test API. Never use production tokens, keys, accounts, or endpoints. The objective is to observe the validator rejecting for the right reason and prove rejected requests neither create sessions nor access data.

Within the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, this exercise reinforces distinguishing OIDC ID Token verification from OAuth resource server access token verification. The scope applies generally to web, mobile, and service applications, independent of Java, Spring, or Spring Security.

## 1. Objectives and Expected Outcomes

After this practice, learners can:

1. Stand up two simulated issuers with separate metadata and JWKS.
2. Create an authentication transaction with its own `state`, `nonce`, and PKCE verifier.
3. Distinguish `iss` and `aud` checks on an ID Token from audience checks on an access token.
4. Simulate a validly signed token carrying an issuer different from the transaction.
5. Simulate an ID Token intended for another client.
6. Simulate an ID Token with a different nonce or missing a sent nonce.
7. Verify signatures using keys of the configured trusted issuer before trusting claims.
8. Confirm invalid tokens are rejected and neither create sessions nor call APIs.
9. Record test evidence without leaking tokens or private keys.

The expected deliverable is a test matrix covering both valid cases and negative cases. Each test must identify the token fixture, expected issuer, expected client/resource, corresponding transaction, validator outcome, and observed side effects.

## 2. Distinguishing the Three Claims to Simulate

`iss`, `aud`, and `nonce` have distinct roles:

| Claim | Meaning | Where Is It Checked? | Expected Value |
| --- | --- | --- | --- |
| `iss` | Issuer that issued the token. | ID Token at OIDC client; access token at resource server per token profile. | Must match exactly the trusted issuer bound to the transaction or API configuration. |
| `aud` | Audience, i.e., intended token recipient. | ID Token at OIDC client; access token at resource server. | ID Token must target `client_id`; access token must target the API/resource server. |
| `nonce` | Value binding the ID Token to the authentication request. | OIDC client when verifying the ID Token. | Must match the nonce stored in the exact transaction if the request sent a nonce. |

Do not share a single audience value across all token types. In OIDC, the ID Token is issued to the client so the client can verify the authentication outcome. The access token is issued for the resource server to enforce API access permissions. An ID Token with `aud` matching the client does not authorize calling an API; an access token with `aud` matching an API cannot substitute for an ID Token to create an OIDC login session.

`nonce` is a binding between an OIDC authentication request and an ID Token. Do not apply ID Token nonce validation to standard bearer access tokens. In the Authorization Code Flow, if the client sent a nonce, the client must verify `nonce` in the returned ID Token.

## 3. Designing the Isolated Environment

Create a lab disconnected from production IdPs or APIs. Dedicated test domains or internal lab-only hosts may be used:

| Component | Sample Identifier | Role |
| --- | --- | --- |
| Issuer A | `https://op-a.test` | Expected OP for the valid transaction. |
| Issuer B | `https://op-b.test` | Second OP to simulate an out-of-transaction issuer. |
| OIDC client | `oidc-client-test` | Client executing the Authorization Code Flow. |
| Redirect URI | `https://client.test/oidc/callback` | Registered callback for the test client. |
| Resource server A | `https://api-a.test` | API accepting access tokens with matching audience. |
| Resource server B | `https://api-b.test` | Another API to simulate wrong audience. |

The environment should have:

- Two simulated issuers with distinct issuer identifiers and separate JWKS.
- Test-only signing keys, freshly generated for the lab and never reused in other environments.
- One test OIDC client configured statically with Issuer A.
- One test resource server configured with its own issuer and audience.
- A controllable clock or fixtures with deterministic `iat`/`exp` for repeatable tests.
- Redacted logs capturing only test ID, correlation ID, and error category.
- A mechanism to reset data/sessions between runs.

Never point lab discovery URLs, JWKS URIs, or token endpoints at production systems. Never paste real access tokens, refresh tokens, ID Tokens, client secrets, or private keys into fixtures.

### Environment Diagram

```mermaid
flowchart LR
    C[OIDC Client Test] -->|Authorization request| A[Issuer A / Simulated OP]
    C -->|Used only when testing issuer B| B[Issuer B / Simulated OP]
    A -->|JWKS A| C
    B -->|JWKS B| C
    C -->|Access token| R[Resource Server Test]
    R --> D[(Test data)]
```

The test client is configured with Issuer A as its expected issuer. Issuer B is used solely to build negative fixtures. Never let the client automatically trust a new issuer simply because a callback or token names that issuer.

## 4. Preparing Trust Configuration

Before generating tokens, specify the expected configuration. This configuration comes from the test harness or lab administrator, never from an unverified token:

```yaml
oidc_client:
  client_id: oidc-client-test
  expected_issuer: https://op-a.test
  redirect_uri: https://client.test/oidc/callback
  allowed_id_token_algorithms:
    - RS256
  require_nonce_when_sent: true

resource_server:
  expected_issuer: https://op-a.test
  expected_audience: https://api-a.test
  allowed_access_token_algorithms:
    - RS256
```

This is an illustrative configuration. Real algorithms and token profiles must follow metadata, client registration, and deployment policy. Do not copy sample algorithm settings to production without evaluating compatibility and key management.

Principles:

- `expected_issuer` is configured from a trusted source and bound to the client/API.
- JWKS is fetched from verified metadata of the expected issuer.
- `kid` is used solely to select a candidate key from that trusted JWKS.
- Algorithms are restricted via an allowlist; reject `alg: none` or out-of-policy algorithms.
- Do not fetch `jku`, `x5u`, or arbitrary discovery URLs from an unverified JWT.
- Do not switch the expected issuer after a transaction has begun.

## 5. Creating the Authentication Transaction

When the client initiates the OIDC Authorization Code Flow, create distinct values for the login attempt:

- `state`: links the callback to the client transaction and mitigates login CSRF.
- `nonce`: binds the ID Token to the authentication request.
- `code_verifier`: PKCE secret held by the client.
- `code_challenge`: value derived from the verifier, preferably `S256`.
- `issuer`: selected Issuer A stored inside the transaction.
- `client_id` and `redirect_uri`: registered client configuration.

Example test transaction:

```yaml
transaction_id: tx-test-001
issuer: https://op-a.test
client_id: oidc-client-test
redirect_uri: https://client.test/oidc/callback
state: state-test-7f4a
nonce: nonce-test-91bc
code_verifier: <test-only-secret-kept-by-client>
status: pending
expires_in_seconds: 300
```

Values in this example are for the lab only. In real implementations, `state`, `nonce`, and the verifier must come from a cryptographic random generator; never use static strings or predictable values. Do not write verifiers or tokens to logs.

The client sends the authorization request to Issuer A with `response_type=code`, `client_id`, `redirect_uri`, `state`, `nonce`, `code_challenge`, and `code_challenge_method=S256`. When the callback returns, the client proceeds only if it locates the matching pending transaction.

## 6. Preparing Valid Token Fixtures

Create a test ID Token signed by Issuer A using A's test private key. Illustrative minimum claims:

```json
{
  "iss": "https://op-a.test",
  "sub": "user-test-001",
  "aud": "oidc-client-test",
  "iat": 1796382000,
  "exp": 1796382600,
  "nonce": "nonce-test-91bc"
}
```

Illustrative header:

```json
{
  "typ": "JWT",
  "alg": "RS256",
  "kid": "op-a-test-key-01"
}
```

A valid fixture must satisfy:

- Signature verifies with a public key in Issuer A's JWKS.
- `iss` equals `https://op-a.test` exactly.
- `aud` contains `oidc-client-test`.
- `exp` is still valid, `iat` is reasonable, and other time constraints hold.
- `nonce` equals the nonce of transaction `tx-test-001`.
- Token was issued for the right client and right OIDC flow.

Create a separate test access token for API A. The access token carries the resource server's audience, e.g., `https://api-a.test`; do not use the sample ID Token above as an access token.

## 7. Building the ID Token Verification Pipeline

The validator must use the transaction/client configuration and verified metadata of the trusted issuer. A conceptual sequence:

```text
validate_id_token(id_token, transaction, trusted_issuer_config):
    header = parse_untrusted_header(id_token)
    reject_if_algorithm_not_allowed(header.alg)

    jwks = load_jwks_for(trusted_issuer_config.expected_issuer)
    key = select_candidate_key(jwks, header.kid, header.alg)
    verify_signature(id_token, key)

    claims = parse_verified_claims(id_token)
    require_exact(claims.iss, transaction.issuer)
    require_audience(claims.aud, transaction.client_id)
    validate_azp_when_required(claims, transaction.client_id)
    validate_time_claims(claims.iat, claims.exp, claims.nbf)

    if transaction.nonce_was_sent:
        require_exact(claims.nonce, transaction.nonce)

    return authenticated_identity(claims.iss, claims.sub)
```

This pseudocode illustrates logic, not a full JWT verification library. Use a maintained OIDC/JWT library configured per OIDC Core. Do not roll your own signature verification algorithms.

The unverified JWT header is used solely to select a candidate key from the trusted JWKS and apply the allowlist. Never trust `iss`, `aud`, `sub`, or `nonce` claims until the signature is verified. After the signature passes, still verify each claim against the transaction.

## 8. Test 1 — Validly Signed Token with Wrong Issuer

The goal is to prove a valid signature is insufficient to accept a token if the issuer does not match the transaction.

### Creating the Fixture

Create an ID Token signed with Issuer A's test private key, but set the `iss` claim to `https://op-b.test`. Signing with key A isolates the issuer claim check: the signature verifies against JWKS A, yet `iss` does not match the transaction's Issuer A.

```json
{
  "iss": "https://op-b.test",
  "sub": "user-test-001",
  "aud": "oidc-client-test",
  "iat": 1796382000,
  "exp": 1796382600,
  "nonce": "nonce-test-91bc"
}
```

### Steps

1. Initiate a transaction with Issuer A and nonce `nonce-test-91bc`.
2. Pass the wrong-issuer ID Token fixture into the client's validator.
3. Signature verification against JWKS A succeeds.
4. Check `iss` after signature validation.
5. Confirm the validator rejects because the `iss` claim differs from the transaction issuer.
6. Confirm the client creates no authenticated session and calls no APIs with this token.

### Expected Outcome

<badge color="success">EXPECTED: REJECT</badge>

The internal error can be classified as `issuer_mismatch`. Do not return sensitive details to the end user; display a generic login-failed message and emit a redacted audit event.

### Additional Test: Token Actually Signed by Issuer B

Create a token with `iss=https://op-b.test` and a signature from key B, then feed it into the pending transaction for Issuer A. The client must use A's trust configuration; never fetch JWKS B dynamically based on an unverified claim. The outcome may be `unknown_kid` or `signature_invalid` depending on implementation, and the transaction must still be rejected. If the system supports multiple issuers, accept Issuer B only in a separate transaction initiated and explicitly bound to B.

## 9. Test 2 — ID Token with Wrong Audience

The goal is to prove an ID Token must be issued for the exact OIDC client. A valid token intended for another application must not be used to create a session for `oidc-client-test`.

### Creating the Fixture

Sign the token with key A, keeping `iss` and `nonce` valid, but set `aud` to a different client:

```json
{
  "iss": "https://op-a.test",
  "sub": "user-test-002",
  "aud": "another-client-test",
  "iat": 1796382000,
  "exp": 1796382600,
  "nonce": "nonce-test-91bc"
}
```

### Steps

1. Initiate a transaction for `client_id=oidc-client-test`.
2. Pass the Issuer A–signed fixture into the ID Token validator.
3. Signature, issuer, and expiration validation succeed.
4. Check audience.
5. Confirm `aud` does not contain the current client ID and the validator rejects.
6. Confirm no session is created and the subject is not attached to any logged-in account.

### Expected Outcome

<badge color="success">EXPECTED: REJECT</badge>

The internal error can be classified as `audience_mismatch`. Never accept a token merely because `sub` exists or the signature is valid.

### Multi-Valued Audience and `azp` Test

OIDC allows `aud` to be a string or an array of audiences. When multiple audiences exist, the client must check `azp` per OIDC Core; if `azp` is present, its value must match the current client ID. Create a fixture with `aud=["oidc-client-test", "another-client-test"]` and `azp="another-client-test"`; the test client must reject due to authorized party mismatch. Also test the case of multiple audiences without `azp` per OIDC Core validation rules.

## 10. Test 3 — ID Token with Mismatched Nonce

The goal is to prove an ID Token must bind to the exact authentication transaction that sent the nonce.

### Creating the Fixture

Keep issuer, audience, signature, and expiration valid, but set `nonce` to a value different from the transaction:

```json
{
  "iss": "https://op-a.test",
  "sub": "user-test-003",
  "aud": "oidc-client-test",
  "iat": 1796382000,
  "exp": 1796382600,
  "nonce": "nonce-from-another-transaction"
}
```

### Steps

1. Initiate transaction `tx-test-001` with nonce `nonce-test-91bc`.
2. Pass the mismatched-nonce fixture into the ID Token validator.
3. Signature, issuer, audience, and expiration all pass.
4. Match the `nonce` claim against the value stored in the transaction.
5. Confirm the validator rejects due to nonce mismatch.
6. Confirm the client creates no session and marks the transaction unsuccessful.

### Expected Outcome

<badge color="success">EXPECTED: REJECT</badge>

The internal error can be classified as `nonce_mismatch`. Never replace the expected nonce with the value received from the ID Token to make a test pass; the expected nonce must originate from the initial transaction.

### Missing Nonce Test

Create an ID Token omitting the `nonce` claim while the transaction sent a nonce. The client must reject. If a transaction did not send a nonce, do not enforce an artificial "nonce always required" rule outside flow/profile requirements; the validator must enforce the configured semantics. In this lab, because the transaction included a nonce, a missing claim is a negative case.

## 11. Distinguishing Wrong Issuer/Audience Between ID Tokens and Access Tokens

ID Tokens and access tokens have different audiences because their recipients and purposes differ.

| Token Type | Expected Issuer | Expected Audience | Nonce |
| --- | --- | --- | --- |
| ID Token | OP/issuer that initiated the OIDC transaction. | OIDC client ID. | Checked if the authentication request sent a nonce. |
| Access token | Authorization server trusted by the resource server. | Receiving API/resource server. | Do not use OIDC ID Token nonce to validate standard bearer access tokens. |

Example access token intended for API A:

```json
{
  "iss": "https://op-a.test",
  "sub": "user-test-001",
  "aud": "https://api-a.test",
  "scope": "profile.read",
  "iat": 1796382000,
  "exp": 1796382300
}
```

If a token with `aud=https://api-b.test` is sent to API A, API A must reject it even if signature and issuer are valid. If a token has `aud=oidc-client-test`, it may be an ID Token or a token for a client under another profile; it must not be accepted as an access token for API A.

For opaque access tokens, the resource server can use introspection instead of reading JWT claims. Whether opaque or JWT, the resource server must still verify issuer/trust, audience/resource, status, expiration, and permissions per the agreed mechanism.

## 12. Verifying the Signature Before Trusting Claims

A JWT consists of three dot-separated parts, yet decoding header/payload reveals only declared data—not trustworthy data. A token creator can craft a payload containing arbitrary `iss`, `aud`, `sub`, or `nonce`.

In the lab, test these scenarios:

- Validly signed token from Issuer A with valid claims.
- Token with wrong `iss` claim yet valid signature under key A.
- Token signed by Issuer B while the validator trusts only JWKS A.
- Token with payload modified after signing.
- Token with a `kid` absent from JWKS A.
- Token using an algorithm outside the allowlist or `alg: none`.

Outcomes must distinguish signature/key failures from claim failures. Do not bypass signature verification to test issuer/audience/nonce. If the signature is invalid, the validator must stop before trusting claims. If the signature is valid but claims are wrong, the validator must reject at the corresponding claim-validation step.

## 13. Full Test Matrix

| ID | Fixture | Signature | Invalid Claim/Condition | Expected Result |
| --- | --- | --- | --- | --- |
| T00 | Valid ID Token from A | Valid per JWKS A | None | Accept in lab; create test session. |
| T01 | Signed by A, `iss=B` | Valid per key A | Issuer mismatch | Reject. |
| T02 | Signed by B, `iss=B`, transaction expects A | Invalid per trust config A / no matching key | Out-of-transaction issuer/key source | Reject. |
| T03 | ID Token signed by A, `aud=another-client-test` | Valid | Audience mismatch | Reject. |
| T04 | ID Token with multiple `aud`, `azp` is another client | Valid | Authorized party mismatch | Reject. |
| T05 | ID Token signed by A, nonce differs from transaction | Valid | Nonce mismatch | Reject. |
| T06 | ID Token missing nonce when request sent nonce | Valid | Missing nonce | Reject. |
| T07 | ID Token with matching nonce but expired | Valid | `exp` in the past | Reject. |
| T08 | Payload altered after signing | Invalid | Signature invalid | Reject before trusting claims. |
| T09 | Token uses nonexistent `kid` | Unverifiable | Unknown key | Reject or perform bounded trusted JWKS refresh then reject. |
| T10 | Token uses disallowed algorithm | Verification disallowed | Algorithm policy violation | Reject. |
| T11 | Access token with `aud=api-b` sent to API A | Valid per key A | Resource audience mismatch | API A rejects. |
| T12 | ID Token sent to API A | Signature may be valid | Wrong token purpose/audience/profile | API A rejects. |
| T13 | Callback lacks valid transaction/state | No further token verification needed | Transaction binding failure | Client rejects; do not call token endpoint. |

T00 is the positive control. If T00 fails, fix the lab configuration before interpreting negative tests. Never make negative tests pass by relaxing the validator.

## 14. Verifying Side Effects After Token Rejection

A validator returning an error is insufficient if the application still creates a session or sends requests to APIs. For each negative case, verify:

- No authenticated session is created.
- The active subject or logged-in account does not change.
- Invalid tokens are not saved to session/cache.
- Resource servers are not called with rejected tokens.
- No refresh token or new grant is issued.
- The transaction is marked failed/consumed per design and cannot be replayed.
- Users see a generic message without internal key/issuer details.
- Audit events record test ID, error category, and correlation ID, without raw tokens.

If a wrong-nonce token is rejected while the client still holds a session from an earlier transaction, tests should distinguish the valid prior session from no new session being created. Do not wipe valid user sessions outside test scope unless specifically required.

## 15. Practice Results Log Sheet

Record results for each test. Never copy full JWTs or private keys into reports.

| Field | Content |
| --- | --- |
| Test ID | T00–T13 per matrix. |
| Environment | Lab name, client/validator version, and simulated issuers. |
| Expected issuer | Issuer stored in transaction or API configuration. |
| Actual issuer category | Match, mismatch, or untrusted issuer; no need to log token. |
| Expected audience | Client ID or resource identifier. |
| Actual audience category | Match/mismatch; record only non-sensitive fixture identifiers. |
| Nonce status | Match, mismatch, missing, or not applicable. |
| Signature result | Valid, invalid, unknown key, or unsupported algorithm. |
| Validation result | Accept/Reject and internal error code. |
| Side effects | Whether session/API call/grant was created. |
| Evidence | Correlation ID, timestamp, and redacted logs. |
| Verdict | PASS/FAIL and notes. |

Example recorded result:

```text
Test ID: T05
Expected issuer: https://op-a.test
Expected client: oidc-client-test
Signature: valid with OP-A test key
Issuer: match
Audience: match
Nonce: mismatch
Validator: rejected (nonce_mismatch)
Session created: no
Resource API called: no
Evidence: test-run-2026-12-04-005 (redacted)
Verdict: PASS
```

## 16. Simulation Mistakes to Avoid

| Mistake | Why It Is Wrong | Correct Practice |
| --- | --- | --- |
| Only decoding JWT and concluding issuer/audience match | Claims are unverified. | Verify signature with trusted issuer's key before trusting claims. |
| Taking JWKS URL from an unverified token | Attackers can control the key source. | Use metadata/JWKS bound to the expected issuer. |
| Editing JWT payload without re-signing and calling it an issuer claim test | Validator may stop at signature failure; fails to isolate issuer validation. | Use test key to sign a fixture carrying the wrong issuer claim. |
| Using production keys to build fixtures | Creates risk of exposing or misusing real credentials. | Use fresh, lab-only test keys. |
| Using the same audience for client and API | Blurs the distinction between ID Token and access token. | Use distinct client ID and resource identifier. |
| Checking nonce in standard access tokens | Confuses OIDC ID Token semantics with OAuth access tokens. | Check nonce in ID Tokens when the request sent a nonce. |
| Taking expected nonce from the received ID Token itself | Attackers can pick their own nonce and always pass. | Take expected nonce from the transaction stored before the authorization request. |
| Accepting tokens from a new issuer when `kid` is missing | Can turn key lookup into unsafe trust-on-first-use. | Refresh JWKS only from the trusted issuer; do not switch issuers automatically. |
| Checking only error response without checking session/API | Side effects can still occur after validation failure. | Confirm no session created, no API called, and no grant issued. |

## 17. Lab Cleanup and Evidence Protection

Upon completion:

1. Delete test sessions, authorization transactions, and token fixtures from temporary storage.
2. Destroy or delete test private keys per lab procedure.
3. Clear test secrets from environment variables, terminal history, and temporary files.
4. Retain test IDs, outcomes, non-sensitive configurations, and redacted logs.
5. Confirm no callback, discovery, or JWKS URLs point to production.
6. Reset simulated data before re-running.

Do not store full JWTs in tickets or result documents. If correlating tokens across logs is needed, use a fingerprint generated safely and only in test environments; never use raw tokens as correlation IDs.

## 18. Practice Completion Criteria

- [ ] Lab has simulated Issuer A and Issuer B, each with its own test keys/JWKS.
- [ ] Test client is statically configured with Issuer A.
- [ ] Transactions store `state`, `nonce`, PKCE verifier, issuer, client ID, and expiration.
- [ ] T00 proves valid ID Tokens are accepted.
- [ ] T01/T02 prove tokens with wrong issuer or out-of-transaction issuer are rejected.
- [ ] T03/T04 prove wrong audience or `azp` is rejected.
- [ ] T05/T06 prove nonce mismatch/missing is rejected when the request sent a nonce.
- [ ] T08–T10 prove signature, key, and algorithm policies remain enforced.
- [ ] T11/T12 prove access tokens with wrong resource audience or ID Tokens misused for APIs are rejected.
- [ ] Every negative case creates no session, calls no APIs, and issues no grants.
- [ ] Logs/evidence contain no tokens, verifiers, secrets, or private keys.
- [ ] Lab is cleaned up and uses no production credentials/endpoints.

## 19. Self-Check Questions

1. Why can a JWT with a valid signature still be rejected for having the wrong issuer?
2. How does an ID Token's `aud` differ from an access token's `aud`?
3. If an OIDC request sent a nonce but the ID Token lacks the `nonce` claim, how must the client handle it?
4. Why must expected nonce never be taken from the received token?
5. Why must JWKS never be fetched from an arbitrary URL inside an unverified JWT?
6. Why should an issuer mismatch test include a fixture that is validly signed yet has a wrong `iss` claim?
7. If the validator rejects a token yet the application still creates a session, does the test pass?
8. When a client supports multiple issuers, what information must the transaction store to prevent mix-up?

## References

- [OpenID Connect Core 1.0 – ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation)
- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 8414 – OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 9207 – OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [RFC 7636 – Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
