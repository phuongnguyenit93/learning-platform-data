# Callback Missing or Invalid State, Nonce, and Issuer

## Lesson Objectives

After this lesson, learners can design and run tests for OAuth 2.0/OIDC callbacks; distinguish `state`, OIDC `nonce`, and `iss`; detect missing, invalid, expired, or replayed callbacks; verify callback binding to the browser session and initial sign-in transaction; detect authorization server misidentification in multi-issuer environments; and prove that invalid callbacks neither create a login session nor leak authorization codes or tokens.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps distinguish OAuth 2.0 used for authorization from OpenID Connect used for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. Testing content is at the general protocol and architecture level; content specific only to Java, Spring, or Spring Security is omitted.

## The Callback Is a Security Boundary

In the Authorization Code Flow, the client redirects the browser to the authorization endpoint. After the user completes or denies the request, the authorization server redirects the browser back to the registered `redirect_uri`. The callback may carry an authorization code or an OAuth error response along with related parameters.

The callback is data arriving from the user-agent across a network boundary. The client must prove that the response belongs to the exact transaction the client itself initiated, comes from the expected authorization server, and is processed in the proper OIDC context when user authentication is involved.

Three commonly confused values serve distinct roles:

| Value | Where Created | Where Checked | Protection Goal |
|---|---|---|---|
| OAuth `state` | OAuth client | Authorization response/callback | Binds the response to the client-initiated transaction, mitigating CSRF and callback injection. |
| OIDC `nonce` | OIDC client | `nonce` claim in the ID token | Binds the ID token to the authentication request, mitigating ID token replay or injection. |
| Issuer `iss` | Authorization server/OP | Authorization response if using RFC 9207; `iss` claim in the ID token | Confirms the expected authorization server handled the transaction and the expected issuer issued the ID token. |

`state` does not replace PKCE; PKCE does not replace `state`. OIDC `nonce` does not replace `state`. Issuer validation does not replace ID token signature or audience validation. A secure implementation may need all of these checks because they protect different boundaries.

## Transaction Model to Test

Before redirecting the browser to the authorization server, the client creates a dedicated transaction for the login attempt. Depending on the flow and client type, the transaction typically stores:

- Random, practically unguessable `state` used for a single transaction only.
- Random `nonce` if the client performs OIDC authentication.
- PKCE `code_verifier` and `code_challenge` for Authorization Code Flow with PKCE.
- Expected issuer/authorization server and corresponding token endpoint.
- `client_id`, `redirect_uri`, response mode, and flow type.
- Required browser session or transaction binding.
- Creation time, expiration, and `pending/processing/consumed` status.
- Validated internal navigation destination, if the application stores the page the user wants to return to.

Server-side transaction example:

```json
{
  "state": "random-opaque-state-value",
  "nonce": "random-oidc-nonce-value",
  "code_verifier_ref": "secure-transaction-bound-reference",
  "issuer": "https://identity.example.com/tenant-a",
  "authorization_endpoint": "https://identity.example.com/tenant-a/authorize",
  "token_endpoint": "https://identity.example.com/tenant-a/token",
  "client_id": "employee-web",
  "redirect_uri": "https://portal.example.com/oidc/callback",
  "created_at": "2026-12-04T10:15:00Z",
  "status": "pending"
}
```

This is illustrative data, not a standard structure. Do not place raw access tokens, refresh tokens, or client secrets in transaction logs. For web applications with a backend, the transaction and PKCE verifier are typically stored server-side or in a suitable secure store linked to the browser session. Public/native clients must store transactions in platform-appropriate storage and use an external user-agent per native app guidance.

## Testing OAuth `state`

### Expected Behavior

The client generates `state` with sufficient entropy to be practically unguessable, binds it to the pending transaction, and verifies that the callback value matches that transaction exactly. `state` must have a lifetime and be accepted only once. When a callback lacks `state`, has a wrong `state`, cannot locate a transaction, or the transaction is expired/already used, the client must reject processing.

Check `state` both when the authorization server returns success and when it returns an OAuth error such as `access_denied`. If the client sent `state`, the error callback must also bind to the proper transaction. Never skip validation just because the response carries an error.

### Test Case Suite

| ID | Scenario | Expected Result |
|---|---|---|
| ST-01 | Valid callback with `state` matching pending transaction | Continue processing per flow. |
| ST-02 | Callback missing `state` in a flow that sent state | Reject; do not exchange code for tokens, do not create session. |
| ST-03 | Empty or whitespace-only `state` | Reject as invalid state. |
| ST-04 | `state` altered by one character | Reject; do not try similar transactions. |
| ST-05 | Random nonexistent `state` | Reject and record safe reason code. |
| ST-06 | `state` belonging to a different browser session | Reject; do not match transaction by state alone if session binding is required by design. |
| ST-07 | Transaction TTL expired | Reject; require starting a new login. |
| ST-08 | Replayed callback after transaction was consumed | Reject; do not create a second session. |
| ST-09 | Two concurrent callbacks using the same state | At most one request can transition the transaction to processing/consumed. |
| ST-10 | Two login tabs with two different states | Each callback completes only its corresponding tab's transaction. |
| ST-11 | OAuth error response missing or wrong state | Do not display transaction outcome as belonging to the current user. |
| ST-12 | Callback with duplicate or conflicting `state` parameters | Reject per strict parser rules; do not arbitrarily pick one value. |
| ST-13 | `state` encoded/decoded differently from original value | Accept only if standard URL/form decoding yields the exact stored opaque value; do not normalize arbitrarily. |
| ST-14 | Callback arrives after the user canceled the transaction | Reject and keep canceled status. |

`state` is an opaque value. Do not parse state contents to decide user, role, issuer, or redirect target. If a return path must be saved, store it separately in the server-side transaction and allow only validated internal destinations.

## Binding `state` to Browser Session and Multiple Tabs

A `state` with a valid value sent from a different browser context can still indicate callback injection. For web applications using backend sessions, the transaction should bind to the session/browser context that initiated the flow. Do not merely look up state globally and complete sign-in without verifying the context that created the transaction.

Test these cases:

- User opens two tabs and starts two parallel sign-in transactions.
- Session cookie is not sent on callback due to `SameSite`, `Secure`, domain, or response mode configuration.
- `form_post` callback vs. query callback cookie behavior on target browsers.
- Application runs multiple instances while the transaction store is not consistently shared.
- Session ID changes between authorization start and callback.
- User logs out or session expires while authorization is in progress.
- Callback is sent to a different browser profile or another device.

The design should not use a single global `state` variable across all tabs. Each transaction must be independent. If the cookie is missing on callback, never disable CSRF/state validation to "fix login"; fix the cookie/response mode configuration or use appropriate transaction storage.

## Testing OIDC `nonce`

### Expected Behavior

When sending an OIDC authentication request with `nonce`, the client must store the nonce with the transaction and verify that the `nonce` claim in the received ID token matches the sent value. If the nonce is missing, wrong, or belongs to another transaction, the client must reject the ID token and not create a user session.

Nonce is a claim inside the ID token, not a callback parameter replacing state. The client must verify the signature and other ID token conditions per OIDC before using claims to complete sign-in. Checking nonce cannot compensate for an invalid signature, wrong issuer, wrong audience, or expired token.

### Test Case Suite

| ID | Scenario | Expected Result |
|---|---|---|
| NO-01 | ID token has nonce matching transaction | Proceed after all other ID token checks pass. |
| NO-02 | ID token missing `nonce` claim even though request sent nonce | Reject ID token. |
| NO-03 | Nonce in ID token differs from transaction | Reject; do not create session. |
| NO-04 | Nonce from a previous login is reused | Reject due to mismatch with current transaction. |
| NO-05 | ID token from a different issuer with matching nonce | Reject because issuer/signature context is invalid. |
| NO-06 | ID token has matching nonce but invalid signature | Reject; matching nonce does not make the token valid. |
| NO-07 | ID token has matching nonce but `aud` does not contain client ID | Reject. |
| NO-08 | ID token expired or `nbf` not yet reached | Reject per time checks. |
| NO-09 | Two concurrent OIDC transactions receive crossed ID tokens | Each token matches only its own transaction's nonce; crossed token is rejected. |
| NO-10 | OIDC error callback without ID token | Check response state/issuer; do not require nonce claim when no ID token is present. |

If the client uses an OIDC flow where the ID token is returned elsewhere, it must still bind the token to the authentication request per the applicable profile. Do not assume every OAuth callback must have a nonce: nonce is an OIDC parameter, while state belongs to the OAuth client transaction.

## Testing Issuer and Preventing Authorization Server Mix-Up

### Two Places `iss` Can Appear

In OAuth/OIDC integrations, at least two issuer contexts must be distinguished:

1. **Authorization response issuer parameter:** the authorization server may return an `iss` parameter directly in the authorization response per RFC 9207. The client compares this value against the issuer bound to the transaction before sending the authorization code to the token endpoint.
2. **ID token issuer claim:** the OIDC OP issues an ID token containing an `iss` claim. The OIDC client must verify this claim matches the transaction's trusted issuer exactly.

The two values are related but reside in different artifacts. The `iss` parameter in the authorization response helps the client identify which authorization server produced the response; the `iss` claim in the ID token identifies the issuer of the ID token. Checking one does not replace checking the other when both are used.

### Why Multi-Issuer Needs Dedicated Testing

A client may integrate with multiple authorization servers, such as multiple tenants or multiple identity providers. If the client does not bind the transaction to the initial issuer, an attacker can exploit authorization server mix-up: a response/code from one server is processed as if it came from another, leading to sending the code to the wrong token endpoint or accepting the wrong identity.

The client should store the expected issuer, authorization endpoint, token endpoint, and client registration in the initial transaction. Never select a token endpoint by reading an arbitrary URL from the callback or an unverified token.

### Issuer Test Case Suite

| ID | Scenario | Expected Result |
|---|---|---|
| IS-01 | Authorization response `iss` matches transaction issuer | Proceed if other checks pass. |
| IS-02 | Authorization response `iss` differs from expected issuer | Reject before sending code to token endpoint. |
| IS-03 | Response missing `iss` in an integration requiring RFC 9207 issuer identification | Reject per policy; do not guess issuer. |
| IS-04 | ID token `iss` differs from transaction issuer | Reject ID token, do not create session. |
| IS-05 | ID token `iss` differs only by path/tenant or trailing slash | Reject if it does not exactly match the configured issuer. |
| IS-06 | Response comes from AS-B while transaction was initiated for AS-A | Reject; do not send code to either AS-A or AS-B token endpoint arbitrarily. |
| IS-07 | Two issuers share the same `kid` but have different public keys | Select keys only from the transaction issuer's JWKS; do not cache keys globally by `kid`. |
| IS-08 | Callback contains an unknown `iss` URL or one not in the registry | Reject; do not auto-discover that URL. |
| IS-09 | Issuer matches but ID token has invalid signature | Reject. |
| IS-10 | Issuer matches but audience/`azp` is unsuitable | Reject per OIDC validation rules. |

If an authorization server does not support RFC 9207, a multi-issuer architecture needs appropriate mix-up mitigation, such as per-issuer redirect URIs and explicit transaction binding. Do not omit issuer binding just because the response lacks an `iss` parameter; apply a designed and tested mitigation for that provider.

## Safe Callback Processing Flow

A general flow for a web client:

```text
function handleCallback(response, browserSession):
    params = parseStrictly(response)
    requireExactlyOne(params.state)

    tx = transactionStore.find(params.state)
    if tx is missing or tx.expired or tx.status != "pending":
        rejectCallback()

    if not browserSession.matches(tx.browserBinding):
        rejectCallback()

    if responseIssuerIsRequired(tx):
        if params.iss != tx.expectedIssuer:
            rejectCallback()

    atomicallyMarkProcessing(tx)

    if params.error exists:
        recordSafeFailure(params.error)
        consumeTransaction(tx)
        showSafeError()
        return

    requireExactlyOne(params.code)
    tokenResponse = exchangeCode(
        endpoint = tx.tokenEndpoint,
        code = params.code,
        redirectUri = tx.redirectUri,
        codeVerifier = tx.codeVerifier
    )

    validateTokenResponse(tokenResponse, tx)
    if tx.isOidc:
        validateIdTokenSignatureIssuerAudienceTimeAndNonce(tokenResponse.idToken, tx)

    rotateApplicationSessionId()
    createAuthenticatedSession()
    consumeTransaction(tx)
```

This pseudocode illustrates the order of controls, not an implementation library. The system must update transaction state atomically so concurrent callbacks cannot create two sessions. When token exchange times out and the outcome is unknown, do not automatically replay the authorization code indefinitely; codes are typically single-use. Retry handling must follow transaction state and provider semantics.

The authorization response issuer parameter must be checked before sending the code to the token endpoint in a multi-issuer model. The ID token must only be used to create a session after verifying signature, issuer, audience, timestamps, nonce, and other OIDC rules.

## Testing Parsers and Response Modes

Callbacks may use query response mode or `form_post` depending on configuration. The parser must check:

- Accept only the HTTP method and content type matching the registered response mode.
- Reject missing required parameters or parameters appearing multiple times with conflicting values.
- Perform URL/form decoding exactly once; do not double-decode state or code.
- Limit request size and parameter length to prevent resource abuse.
- Do not let unexpected parameters override `issuer`, `redirect_uri`, `client_id`, or transaction state.
- Do not write raw callback URLs containing code/state to access logs, analytics, or referrers.
- Allow callbacks only at the configured path/host; do not turn the callback into an open redirect.

Test specifically when browsers omit session cookies in `form_post`, when a reverse proxy alters host/path, and when the application runs multiple instances. If cookie policy is incompatible, fix the session/response mode design; do not disable state or browser binding checks.

## Testing Callback-Related PKCE and Authorization Code Handling

Even valid state and nonce are insufficient if the code exchange is not bound to the client transaction. For Authorization Code Flow with PKCE, test:

- `code_verifier` is stored with the transaction, not taken from the callback request.
- The token request uses the exact token endpoint of the verified issuer.
- `redirect_uri` in the token request matches the URI used in the authorization request per applicable rules.
- Wrong, missing, or cross-transaction `code_verifier` causes the token endpoint to reject the code exchange.
- Authorization codes cannot be exchanged twice.
- Callbacks with wrong state/issuer must not trigger a token request.
- Code, verifier, and tokens do not appear in logs or error pages.

Do not treat PKCE as a reason to drop `state`. PKCE protects the code exchange against certain forms of interception; state binds the authorization response to the browser transaction and provides CSRF protection in the client flow.

## Testing Post-Callback Sessions

Only after a valid callback should the application create a login session. Test:

- Session ID is rotated after successful authentication to mitigate session fixation.
- Invalid callbacks do not create or elevate a session to authenticated.
- The new session is bound to the verified subject and issuer.
- Multi-issuer account mapping uses an issuer-namespaced identifier pair, typically `(iss, sub)`, and never auto-merges accounts by email alone.
- Session cookies carry appropriate protective attributes such as `Secure`, `HttpOnly`, and `SameSite` per architecture.
- Post-login return URLs redirect only to allowlisted internal destinations.
- Pending transactions are consumed or canceled based on the outcome; state cannot be reused.
- Logout or session expiry during login does not allow an old callback to create an unintended session.

## Comprehensive Test Matrix

| Group | Positive Test | Negative Test | Observable Evidence |
|---|---|---|---|
| State | Valid state, pending, valid browser binding | Missing, wrong, expired, replayed, different session, duplicate | Callback result, transaction status, no new session on failure. |
| Nonce | ID token nonce matches request | Missing, wrong, replayed, cross-transaction | ID token validation result, session creation blocked. |
| Issuer | Response/ID token matches configured issuer | Wrong issuer, missing issuer when required, mix-up | Token endpoint not called wrongly; ID token not accepted. |
| PKCE | Transaction's matching verifier | Wrong/missing verifier, cross-transaction code exchange | Token endpoint error; no new tokens. |
| Parser | Correct query/form response mode | Duplicate params, malformed encoding, wrong method/content type | Safe reason code, request rejected at parser. |
| Session | New session created after full verification | Session fixation, callback replay, wrong `(iss, sub)` | Session ID rotation, accurate identity mapping. |
| Logging | Correlation ID and reason code | Raw code/state/nonce/token/cookie logged | Redaction verification and log sink inspection. |

## Data-Driven Test Case Examples

An integration test suite can define mock transactions and responses as follows:

```json
{
  "transaction": {
    "state": "state-A",
    "nonce": "nonce-A",
    "expected_issuer": "https://identity.example.com/tenant-a",
    "browser_binding": "session-reference-A",
    "status": "pending"
  },
  "callback": {
    "code": "test-code-123",
    "state": "state-B",
    "iss": "https://identity.example.com/tenant-a"
  },
  "expect": {
    "accepted": false,
    "token_endpoint_called": false,
    "authenticated_session_created": false
  }
}
```

In this example, state mismatches so the callback is rejected before exchanging the code for tokens. The test must confirm no token request is sent, no tokens are stored, and no authenticated session is created.

An issuer mismatch test:

```json
{
  "transaction": {
    "state": "state-A",
    "expected_issuer": "https://identity.example.com/tenant-a",
    "status": "pending"
  },
  "callback": {
    "code": "test-code-456",
    "state": "state-A",
    "iss": "https://attacker.example.net"
  },
  "expect": {
    "accepted": false,
    "token_endpoint_called": false,
    "authenticated_session_created": false
  }
}
```

A nonce mismatch test should use a valid ID token signature in the test environment with valid issuer/audience, changing only the nonce claim so it mismatches. The test then proves specifically that nonce validation rejects the token, rather than failing early due to an invalid signature.

## Organizing Multi-Layer Testing

### Unit Tests

Test parsers, transaction lookups, TTL, state comparisons, nonce comparisons, issuer allowlists, and state machine transitions. Use a mocked clock to test expiration and clock skew deterministically.

### Integration Tests with a Mock Authorization Server

Use a test OP/AS to return successful callbacks, errors, missing state, wrong issuer, wrong ID token nonce, and multi-issuer scenarios. Record requests hitting the token endpoint to prove invalid callbacks do not leak codes.

### Staging Tests with a Real Provider

Verify discovery, issuer, redirect URI, response mode, cookies, PKCE, and ID token validation on production-like configuration. Use dedicated test tenants, clients, and accounts; do not use production tokens in fixtures.

### Browser/Device Tests

Test multiple tabs, multiple windows, browser privacy modes, cookie policies, mobile deep links, external user-agents, and callbacks returning to the proper app. Do not assume all browsers handle cookies identically.

### Security Regression Tests

Maintain state/nonce/issuer mismatch tests as a regression suite. Re-run them on every change to the callback handler, proxy, issuer registry, session store, or provider configuration.

## Safe Telemetry During Testing and Operations

Logs should suffice for diagnostics without containing credentials or replayable values. You may record:

- Correlation/request ID.
- Client ID and configured issuer reference.
- Callback route and response mode.
- Reason codes such as `state_missing`, `state_mismatch`, `transaction_expired`, `issuer_mismatch`, `nonce_mismatch`.
- Transaction reference without raw state/nonce.
- Whether the token endpoint was called and the overall outcome.
- Whether session creation occurred.

Do not record raw authorization codes, `state`, OIDC `nonce`, PKCE verifiers, access tokens, refresh tokens, ID tokens, session cookies, or full callback URLs. State/nonce values can be used in replay/correlation and do not need to appear in logs to show whether the comparison passed or failed.

Test redaction by sending recognizable fake markers into the test environment, then checking all log sinks, traces, analytics, reverse proxies, and error reports. Never use real credentials to test redaction.

## Common Design Mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Accepting a callback when state is missing | CSRF or callback injection. | Require state whenever the transaction sent state; fail closed. |
| Checking state only on success responses | Error callbacks can be mistakenly attributed to another transaction. | Check state for both success and OAuth error responses. |
| Using a global state across all tabs | Crossed transactions or state overwrites. | Give each authorization request its own transaction. |
| Not binding state to the browser context | A callback from another browser can complete the transaction. | Use proper browser/session binding. |
| Using OIDC nonce instead of state | Fails to properly protect the callback transaction/CSRF. | Use separate state and nonce for their respective goals. |
| Skipping nonce verification in the ID token | ID token replay/injection may be accepted. | Match nonce against the transaction after verifying the token. |
| Checking only nonce while skipping signature/issuer/audience | Forged tokens or tokens from another client may be accepted. | Perform full OIDC ID token validation. |
| Using issuer from callback to pick token endpoint dynamically | Authorization server mix-up or SSRF. | Bind endpoints to the issuer stored in the transaction. |
| Skipping authorization response `iss` check when policy requires it | Hard to detect mix-up in multi-AS clients. | Use RFC 9207 or equivalent mix-up mitigation. |
| Caching JWKS only by `kid` | Two issuers may share the same kid with different keys. | Namespace key caches by issuer. |
| Creating a session before verifying the ID token | Session can be created from an invalid response. | Create an authenticated session only after all validation passes. |
| Logging full callback URLs | Exposes codes, state, or transaction details. | Redact query/body and log reason codes. |
| Disabling state validation to work around SameSite issues | Weakens callback protection. | Fix cookie/response mode/session binding. |

## Pre-Release Callback Handler Checklist

- Does every authorization request have a unique, random state with a TTL?
- Is the transaction bound to the issuer, client, redirect URI, PKCE verifier, and browser context?
- Are callbacks with missing, wrong, expired, or replayed state rejected?
- Is state also verified on error responses?
- Are duplicate/conflicting parameters explicitly rejected?
- Is OIDC nonce uniquely generated per transaction and verified in the ID token?
- Is the ID token verified for signature, issuer, audience, timestamps, and related rules before creating a session?
- Is the authorization response `iss` checked per RFC 9207 when used?
- Do multi-issuer transactions bind the token endpoint to the initial issuer?
- If RFC 9207 is absent, is an equivalent mix-up mitigation in place and tested?
- Do invalid callbacks avoid calling the token endpoint and avoid creating an authenticated session?
- Are transactions consumed atomically to prevent concurrent callbacks/replay?
- Is the PKCE verifier bound to the exact transaction and absent from logs?
- Is the session ID rotated after successful authentication?
- Have cookies, response modes, proxies, and multiple tabs been tested on target browsers?
- Are logs/traces/analytics free of raw codes, state, nonce, tokens, and cookies?
- Are regression tests in place for state, nonce, issuer mismatch, and mix-up?

## Self-Check

1. Which boundaries do `state`, OIDC `nonce`, and `iss` protect?
2. Why must a callback missing state be rejected even if the authorization code appears valid?
3. Why must state be verified in both success responses and error responses?
4. How should an application with multiple tabs manage transactions?
5. When does a client check OIDC nonce, and why is a matching nonce insufficient to accept an ID token?
6. How does the authorization response issuer parameter per RFC 9207 differ from the `iss` claim in an ID token?
7. How can authorization server mix-up occur if a client selects the token endpoint from callback data?
8. If a provider does not support RFC 9207, what mitigations does a multi-issuer client need?
9. What side effects should a callback with wrong state or issuer produce? What side effects must never occur?
10. How can reason codes be logged without storing raw state, nonce, codes, or tokens?

A callback must only be completed when the response matches a pending transaction, the right browser context, and the right authorization server. For OIDC, the ID token must also pass signature, issuer, audience, timestamp, and nonce validation before creating a session. Test valid cases as well as missing/invalid/replay, multi-tab, and multi-issuer cases; and prove that invalid callbacks neither exchange codes for tokens nor create authenticated sessions.
