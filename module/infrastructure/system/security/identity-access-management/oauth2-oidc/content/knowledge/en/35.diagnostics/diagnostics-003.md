# Invalid_grant due to code, PKCE, refresh, or timing

`invalid_grant` is a token endpoint error indicating that the provided authorization grant or credential used in the grant is no longer valid under the Authorization Server's (AS) state and policy. It commonly occurs when exchanging an authorization code or using a refresh token. Causes can include an expired or already-used code, a code belonging to another client, a redirect URI mismatch, an invalid PKCE verifier, a rotated or revoked refresh token, token family reuse detection, an expired grant idle or absolute lifetime, or an account/consent that is no longer permitted.

Do not diagnose `invalid_grant` by repeatedly retrying the same request. Authorization codes are typically single-use; refresh token rotation can also consume the old token even if the client never received the response. Blind retries can turn a network error into reuse detection and cause the entire token family to be revoked. Determine whether the request belongs to an authorization-code grant or a refresh-token grant, check the transaction/token lifecycle and timing on both the client and AS, and then choose the appropriate recovery path.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, this lesson guides investigating `invalid_grant` in OAuth 2.0/OIDC, focusing on authorization codes, PKCE, refresh tokens, and timing. The content applies generally to web, mobile, BFF, and services; it does not depend on Java, Spring, or Spring Security.

## 1. What does `invalid_grant` mean?

According to OAuth 2.0, `invalid_grant` indicates that the provided authorization grant or refresh token is invalid, expired, revoked, does not match the redirect URI, or was issued to another client. Providers may return this error across multiple scenarios to avoid leaking excessive detail about credential state.

Therefore, `invalid_grant` is a **composite symptom**, not a root-cause diagnosis. You cannot conclude a PKCE mismatch solely from the error code; nor can you conclude a refresh token was revoked without knowing the grant type and request context.

Common cause categories:

| Category | Examples | Where to investigate |
|---|---|---|
| Authorization code | Code expired, already exchanged, wrong client, or does not belong to the current transaction | Authorization transaction, token endpoint, and client callback |
| Redirect URI | Value sent during code exchange differs from the authorization request or registration | Client config, URL encoding, and AS registration |
| PKCE | Wrong verifier, truncated, misencoded, or taken from a different transaction | Verifier generation/storage, callback state, and token request |
| Refresh token | Token expired, revoked, rotated, or predecessor reused | Token family, refresh store, and concurrency |
| Grant/consent/account | User revoked consent, account disabled, grant revoked by admin | AS grant state, IdP/provisioning events |
| Timing | Code/refresh token lifetime expired, assertion or proof has invalid `iat`, clock skew | Client, AS, and cache clocks, and claim timestamps |
| Client context | Token/code issued to another client or wrong tenant/issuer | Client ID, issuer, environment, and token binding |

A provider may return `invalid_request`, `invalid_client`, `unauthorized_client`, or a provider-specific error in some of these cases. Rely on the protocol, actual response, and provider documentation rather than hard-coding a single mapping for every AS.

## 2. Start by identifying which grant is failing

Before inspecting codes or tokens, identify which type of request failed. The two common scenarios have very different lifecycles.

### Authorization Code Grant

The client sends `grant_type=authorization_code`, `code`, `redirect_uri` if required, the appropriate `client_id`/client authentication, and `code_verifier` if using PKCE. The code is issued for a single authorization transaction and is typically exchanged only once.

### Refresh Token Grant

The client sends `grant_type=refresh_token` and the current refresh token along with client authentication if applicable. If the AS uses rotation, the current token may be consumed and replaced with a successor. The old token is no longer a valid credential after successful rotation.

| Sign | Investigate first |
|---|---|
| Failure immediately after login callback | Code, state/transaction, redirect URI, PKCE, and client binding |
| Initial login succeeds, failure after minutes or hours | Refresh token, rotation, idle/absolute lifetime, and concurrency |
| Occurs only on one device or after a backup restore | Token storage, stale refresh token, clock, and multiple processes sharing a token |
| Occurs only after deploying a new version | PKCE encoding, redirect URI, client registration, token store migration |
| Occurs only after account disable or consent change | Grant state and revocation events |
| Failure appears after a network timeout | The first request may already have been processed; check whether the code/token was consumed |

Do not try to exchange an authorization code using the refresh grant or send a refresh token to a resource server. Each credential must be used only at its proper endpoint and grant type.

## 3. General diagnostic workflow

Follow this sequence to avoid destroying additional evidence or triggering token family revocation through retries.

1. Record the timestamp, issuer/environment, client ID, grant type, endpoint, and correlation ID.
2. Determine whether the request was the first attempt or a retry after a timeout; check whether the AS may already have processed the request.
3. Classify the request as an authorization-code grant or a refresh-token grant.
4. Check client registration, redirect URI, issuer, token endpoint, and client authentication method.
5. For code grants, check the transaction, one-time code/expiry, and PKCE verifier.
6. For refresh grants, check the token family, rotation predecessor/successor, reuse detection, and concurrency.
7. Compare AS and client clocks and related claim/assertion timestamps; distinguish the client's clock from the clock used to verify tokens.
8. Check whether the account, consent, grant, or policy has changed.
9. Choose a recovery path: start a new authorization transaction, prompt the user to sign in again, or restore the token store via a supported procedure.
10. Record conclusions and redacted evidence; do not log raw codes, verifiers, refresh tokens, or access tokens.

```mermaid
flowchart TD
    A[Token endpoint returns invalid_grant] --> B{Grant type?}
    B -- authorization_code --> C[Check code transaction and expiry]
    C --> D[Check redirect URI and client binding]
    D --> E[Check PKCE verifier and callback state]
    E --> F{Could the code already have been exchanged?}
    F -- Yes --> G[Do not retry code; start a new authorization flow]
    F -- No --> H[Compare request/AS logs and clocks]
    B -- refresh_token --> I[Check token family and refresh status]
    I --> J[Check rotation/reuse/concurrency]
    J --> K[Check idle/absolute expiry, revocation, consent]
    K --> L{Is successor still stored?}
    L -- Yes --> M[Check token store and pending requests]
    L -- No --> N[Follow AS semantics: new authorization]
    H --> O[Confirm root cause and remediation]
    G --> O
    M --> O
    N --> O
```

## 4. Expired authorization code

An authorization code is a short-lived credential issued by the AS after the user completes authorization. Codes typically carry these bindings:

- Issued for a specific client.
- Bound to the authorization request's redirect URI.
- Bound to the PKCE challenge if the client uses PKCE.
- Short expiration window.
- Single-use exchange only.

`invalid_grant` can appear if the client waits too long before calling the token endpoint, the user revisits an old callback, the code was already processed by a prior request, or the code belongs to another transaction.

### Common causes

- The user opens an old callback from browser history or refreshes the callback page.
- The application handles the same deep link/callback twice.
- An SPA has multiple tabs open and the callback is delivered to multiple handlers.
- A mobile app is relaunched by the OS and reprocesses the same app link.
- A BFF receives the callback and exchanges the code successfully, but the response back to the browser fails; the user reloads the callback.
- The system retries the token request after a timeout even though the AS already consumed the code.
- The code is placed into a queue or job and processed after expiration.

### Remediation

- Treat the code as a one-time credential; do not retry an old code when its status is uncertain.
- Use transaction state to mark callbacks as in-progress/processed atomically.
- When a code is confirmed expired or used, start a new authorization flow.
- Clean up the callback URL after processing to reduce the chance of users accidentally reopening an old code.
- Do not log authorization codes for "easier debugging."

If a token request times out after sending the code, the client cannot assume the AS did not process it. Check status via telemetry/correlation IDs if the provider offers them; if there is no way to confirm, follow safe semantics and initiate a new flow instead of retrying the code repeatedly.

## 5. Already-used authorization code

The AS must ensure a code can be consumed only once. In distributed deployments, marking a code as used must be atomic: two concurrent token requests must not both succeed in exchanging the same code.

Common client-side implementation bugs:

- Callback handler registered twice.
- Frontend and backend both attempt to exchange the same code.
- Reverse proxy retries the POST token request.
- HTTP client automatically retries on connection reset.
- User opens the same callback in two tabs.
- Background task and foreground process both handle the same deep link.

Mitigations:

- Designate a single component responsible for exchanging the code.
- Use transaction states such as `PENDING`, `EXCHANGING`, `COMPLETED`, or equivalent.
- Transition from `PENDING` to `EXCHANGING` using a compare-and-set/atomic update.
- Reject callbacks that have already been consumed.
- Disable automatic retries on token requests carrying one-time authorization codes unless the provider defines a specific idempotency mechanism.
- Test duplicate callbacks, two tabs, repeated app links, and timeouts after the AS has received the request.

## 6. Redirect URI mismatch

When exchanging the code, the client must use a redirect URI matching the authorization request and client registration. Even minor discrepancies can cause the AS to reject the grant.

Common discrepancies:

- `https` vs. `http`.
- Different host or subdomain.
- Different port, including explicit vs. implicit default ports depending on provider matching rules.
- Different path or trailing `/`.
- Case differences in parts of the URI where the provider performs case-sensitive matching.
- Different percent-encoding or character order/representation.
- Different custom URI scheme between debug and release builds.
- Staging callback URI sent to a production token endpoint.

Do not guess-normalize URIs. Compare the registered value and the actual transmitted value according to AS rules. Use the exact redirect URI from client configuration and the same value used in the authorization request when required by protocol.

### Safe checks

- Check client ID, issuer, and environment.
- Inspect redacted redirect URIs in both the authorization request and token request.
- Do not open broad wildcard redirect URIs as a "quick fix."
- Do not populate redirect URIs from user-supplied input.
- For native apps, verify claimed HTTPS links/custom schemes match registration.

## 7. Invalid or mismatched PKCE verifier

PKCE binds an authorization code to the client that initiated the transaction. The client generates `code_verifier`, derives `code_challenge`, and sends the challenge in the authorization request. When exchanging the code, the client sends the original verifier. The AS computes the challenge from the verifier and compares it against the stored value.

For `S256`:

```text
code_challenge = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))
```

The verifier must be randomly generated with high entropy and conform to RFC 7636 syntax (43–128 characters from the unreserved character set). `S256` is the recommended method; do not downgrade to `plain` to work around encoding bugs.

### Causes of PKCE mismatch

- A new verifier is generated on callback instead of retrieving the original transaction's verifier.
- The verifier is overwritten when the user initiates a second login attempt.
- Multiple tabs share a single storage key, causing transaction A to read transaction B's verifier.
- The verifier is truncated by field, cookie, database, or URL length limits.
- The verifier is double-encoded/decoded or altered by form encoding.
- The client computes SHA-256 over a Unicode string that differs from the standard ASCII byte sequence.
- Base64URL output includes padding or uses the standard Base64 alphabet.
- The client sends a `code_challenge_method` that does not match how the challenge was computed.
- The verifier belongs to a different client/build/environment.
- The code and verifier come from different transactions after app restore/resume.

### How to verify PKCE

1. Identify the internal transaction ID and corresponding state without relying on raw codes.
2. Verify the verifier was generated before the authorization redirect and stored in that transaction.
3. Verify verifier length/character set via metadata or a test harness; do not print verifiers to logs.
4. Verify the challenge method is `S256`.
5. Compute the challenge independently in a test environment using the exact same byte sequence input.
6. Compare the sent challenge with the challenge recorded by the AS if the AS provides safe telemetry.
7. Verify the token endpoint request sends the verifier from the right transaction.

Do not log verifiers or hashes that could help recover or correlate credentials outside controlled test environments. Prefer logging the transaction ID, a protected challenge fingerprint, and validation outcomes.

## 8. State and transaction mismatch

`state` is not a PKCE verifier. It binds the authorization response to the initiated request and helps prevent CSRF and login mix-up attacks. If the application receives a callback with a mismatched state or no active transaction, it must not proceed with code exchange.

Common causes:

- Transaction cookie/storage cleared before callback.
- User starts multiple flows and state is overwritten.
- Callback lands in another tab/process lacking the transaction context.
- Application uses a static state across all logins.
- Cross-domain redirects drop required storage/cookies.
- An old callback is reopened after the transaction already completed.

State mismatches should normally be caught before making a token request. If the token endpoint is still called and returns `invalid_grant`, inspect the state/transaction lifecycle too—do not look only at the final error. Generate a fresh state per flow, store transactions with an expiration, and consume callbacks once.

## 9. Client ID, issuer, and environment mismatch

Authorization codes are issued to a specific client and AS. A code from staging cannot be exchanged at the production token endpoint; a code for client A cannot be exchanged by client B. These configuration errors often appear after changing client registrations, domains, or deployment environments.

Check:

- `issuer` in discovery metadata matches the intended environment.
- Authorization endpoint and token endpoint belong to the same issuer/environment.
- `client_id` is consistent across the authorization request and token request.
- Client authentication method matches registration.
- The code was generated by the same AS receiving the token request.
- Redirect URI belongs to the right client registration.
- Codes are not reused across tenants/realms.

If client authentication is wrong, the AS will typically return `invalid_client` instead of `invalid_grant`, though providers may vary. Record the actual error code and avoid bulk-rotating client credentials before identifying the cause.

## 10. Expired or revoked refresh token

A refresh token can become invalid because:

- Idle lifetime expired due to inactivity beyond the configured period.
- Absolute lifetime expired even though the token was refreshed regularly.
- The user or an admin revoked the grant/consent.
- The account was disabled, deprovisioned, or a risk policy terminated the session.
- The client registration or credential was revoked.
- The refresh token was replaced via rotation and the old token was resubmitted.
- The AS revoked the token family after detecting reuse or compromise.
- The token was used against a different issuer/client/environment.

Do not assume refresh tokens live forever or are issued to every client. Check policies by client type and provider. When a token is no longer valid, the client typically needs to initiate a new authorization flow to obtain a fresh grant; do not attempt to bypass expiry checks or exchange the token under a different client ID.

## 11. Refresh token rotation and reuse detection

With rotation, upon each successful refresh, the AS issues a successor and invalidates the predecessor. Reusing a predecessor can indicate token duplication.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    C->>AS: Refresh with RT-1
    AS->>AS: Consume RT-1, create RT-2
    AS-->>C: New access token + RT-2
    C->>C: Store RT-2 atomically
    Note over C,AS: RT-1 is now superseded
    C->>AS: Another request reuses RT-1
    AS->>AS: Detect reuse
    AS-->>C: invalid_grant / reject per policy
    AS->>AS: May revoke token family
```

If `invalid_grant` occurs during refresh, investigate predecessor/successor state and reuse events before reissuing credentials. A failed refresh may be an indicator of compromise, not merely a transient glitch.

### Token family states to track

| State | Meaning |
|---|---|
| Current/active | Current token usable for refresh |
| Rotated/consumed | Token was used and has a successor |
| Reused | Consumed token was submitted again |
| Revoked | AS revoked the token or family per policy |
| Expired | Idle/absolute lifetime elapsed |

Clients do not necessarily observe all of these states directly. AS logs/management APIs are the authoritative source. Do not put raw tokens in tickets when requesting help with investigation.

## 12. Refresh race: multiple requests sharing one token

Applications can generate multiple concurrent requests when an access token is near expiration. If all of them refresh simultaneously using RT-1, the AS may process the first request and issue RT-2; the second request still sends RT-1 and is treated as reuse.

Causes:

- Multiple SPA tabs refreshing concurrently.
- Multiple BFF threads/processes reading from the session store concurrently.
- Mobile foreground and background workers running simultaneously.
- Background retry jobs and user requests sharing the same refresh token.
- Slow token store updates or multiple replicas reading stale state.

Mitigations:

- Use single-flight refresh per session/token family.
- Use distributed locks or atomic compare-and-swap when multiple instances share a token.
- Update the access token and successor refresh token atomically.
- Have other concurrent requests await the result of the active refresh.
- Never send a predecessor after a successor has been stored.
- Maintain telemetry distinguishing concurrency-driven duplicate refreshes from reuse by another device, if exposed by the AS.

Do not arbitrarily widen grace periods. If the provider supports a retry grace window, document its duration, semantics, and impact; the token family still must be protected.

## 13. Timeout during refresh: AS may already have consumed the token

A tricky case occurs when the client sends a refresh request, the AS processes it successfully and rotates RT-1 to RT-2, but the response is lost due to a network drop or client timeout. The client only holds RT-1. On retry, the AS may return `invalid_grant` because RT-1 has already been consumed.

This is why token endpoint refreshes cannot be assumed idempotent by default. You should:

- Disable automatic HTTP retries on refresh requests unless the provider confirms idempotency semantics.
- Use correlation IDs to inspect server-side logs.
- Use a recovery/idempotency mechanism if explicitly supported by the AS.
- If the successor cannot be recovered, require new authorization per policy.
- Delete or mark stale old tokens once status is determined; do not retry indefinitely.

Some providers offer a grace period or custom reuse handling. Do not guess behavior; verify documentation and test in an authorized environment.

## 14. Timing: distinguishing four categories of problems

"Timing errors" can refer to several distinct issues. Distinguish among:

1. **Credential expiry:** an authorization code or refresh token exceeded the lifetime managed by the AS.
2. **JWT claim time:** a resource server rejects a token because `exp`, `nbf`, or `iat` is invalid.
3. **Client assertion/DPoP proof time:** an AS/resource server rejects a JWT assertion or proof because `iat` is too old/too far in the future, or a nonce expired.
4. **Clock skew:** clocks on the client, AS, API, or cache nodes are out of sync, causing inconsistent time checks.

Not every timing error surfaces as `invalid_grant`. An expired JWT access token when calling an API usually yields a token/API error such as `invalid_token`; a DPoP proof can yield `invalid_dpop_proof` or a nonce challenge; a client assertion can cause a client authentication failure. Providers map these differently, so identify the endpoint and credential being checked.

## 15. Authorization codes and lifetimes

Authorization codes are managed by the AS. The client's clock usually does not determine whether a code is still valid; the AS checks issuance/expiration timestamps in its own store. However, the client can cause a code to expire by waiting too long to exchange it or retrying a callback late.

Investigate:

- When the AS issued the code and when the token endpoint received the request.
- Whether the code was sent to the right AS/issuer.
- Whether the code was consumed by a prior request.
- Whether the callback was queued, abandoned by the user, or restored by the browser.
- Whether a proxy/retry delayed the token request or sent it twice.
- Whether the AS is experiencing clock/time service anomalies.

Do not require clients to calculate code expiration from their local clock if the AS does not publish a code lifetime. Rely on AS responses/errors and telemetry; start a new flow when a code is stale or its state is unknown.

## 16. JWT `iat`, `nbf`, `exp`, and clock skew

A JWT may contain:

- `iat`: issued-at timestamp.
- `nbf`: timestamp before which the token/assertion/proof must not be accepted.
- `exp`: expiration timestamp.

Verifiers must validate time claims per profile. Small clock skew may be permitted to handle a few seconds of drift, but broad skew must not be used to mask broken clocks or extend credential lifetimes.

Investigation steps:

1. Collect UTC time from the AS, client, resource server, and proxy/cache nodes.
2. Compare offsets against the environment's authoritative time source.
3. Inspect `iat`, `nbf`, and `exp` in redacted tokens/assertions/proofs or test fixtures.
4. Check clock skew configuration on the verifier.
5. Check whether a token was issued by one node and verified on another node with clock drift.
6. Synchronize NTP/time services and monitor drift.
7. Use a monotonic clock for in-process timeouts and deadlines.

Do not modify `exp` or `iat` inside signed tokens. Do not disable time checks to "fix" errors; tokens with invalid lifetimes must be reissued through a valid flow.

## 17. Client assertions and DPoP proofs can hit timing errors

A confidential client may use `private_key_jwt` to authenticate at the token endpoint. The assertion typically includes `iss`, `sub`, `aud`, `iat`, `exp`, and `jti`. If `aud` is wrong, the assertion is too old, or `iat` is too far in the future, the AS may reject client authentication. The error may be `invalid_client` or provider-specific rather than `invalid_grant`.

A DPoP proof also carries `iat`, `jti`, `htm`, `htu`, and possibly `nonce`. If the client clock is skewed, the proof may be deemed too old or in the future. The server may return `use_dpop_nonce` requesting a fresh proof; the client must generate a new proof with a fresh `jti` and the current nonce.

Check:

- Client/workload clocks are synchronized.
- Assertions/proofs are generated immediately before each request, never reused.
- `aud` matches the target endpoint.
- `iat` and `exp` fall within the AS's accepted window.
- `jti` is unique and replay caches are consistent across nodes.
- Nonces are bound to the right AS/resource server.

## 18. Distinguishing protocol errors from network errors

Timeouts, DNS failures, TLS handshake failures, connection resets, and HTTP 5xx responses do not automatically mean a grant is invalid. Conversely, a timed-out request may already have been processed by the AS before the connection dropped.

| Observed outcome | Interpretation | Action |
|---|---|---|
| HTTP 400 + `invalid_grant` | AS rejected the grant/credential per provider semantics | Investigate code/refresh/PKCE/lifetime/revocation |
| HTTP 400 + `invalid_client` | Client authentication or registration issue | Check client auth method, credentials, and registration |
| HTTP 400 + `invalid_request` | Missing/invalid parameters or malformed request | Check form encoding, grant type, and required parameters |
| HTTP 401/403 from API | Invalid token/API authorization or insufficient permissions | Check access token, audience, scope, and API policy |
| Timeout/connection reset | Unknown whether the AS processed the request | Do not blindly retry one-time credentials; look up correlation ID |
| HTTP 429 | Rate limited | Back off per `Retry-After`; avoid concurrent bursts |
| HTTP 5xx | Transient service error or unknown state | Controlled retry per semantics; beware one-time grants |
| TLS/certificate error | Connection or trust store issue | Fix TLS trust/config; do not disable certificate validation |

Do not apply a blanket retry policy to all POST requests. Token requests carrying authorization codes or rotated refresh tokens require dedicated policies.

## 19. Inspecting data sent to the token endpoint

For an authorization code, the request typically includes:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=web-client&
code=REDACTED_CODE&
redirect_uri=https%3A%2F%2Fapp.example.org%2Fcallback&
code_verifier=REDACTED_VERIFIER
```

For a refresh token:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
client_id=web-client&
refresh_token=REDACTED_REFRESH_TOKEN
```

These are simplified examples; confidential clients require client authentication per registration. When investigating, check parameter names and encoding, using redacted data only. Never copy real codes, verifiers, or refresh tokens into tickets, chat, or logs.

### Common form-encoding mistakes

- Body sent as JSON when the endpoint requires `application/x-www-form-urlencoded`.
- `+` interpreted as a space due to form encoding.
- Percent-encoding applied twice.
- `code_verifier` trimmed or normalized.
- `redirect_uri` improperly encoded or differing from the registered value.
- `grant_type` misspelled or overwritten.
- Token store sends another user's or client's refresh token.

Inspect raw requests in a test environment using dummy values. Production telemetry should log only parameter names, validated lengths/formats, and correlation IDs—never credentials.

## 20. Data to collect during investigation

A useful diagnostic ticket should include:

| Field | Example / notes |
|---|---|
| Timestamp | UTC timestamp and source timezone |
| Environment | dev/staging/production and region |
| Issuer | Configured issuer URL |
| Client ID | Client identifier, not secret |
| Grant type | `authorization_code` or `refresh_token` |
| Endpoint | Target token endpoint |
| Correlation/request ID | IDs from client and AS if available |
| Attempt | First try, retry, callback replay, or concurrent refresh |
| Transaction ID | Internal ID, not the authorization code |
| Redirect URI fingerprint | Redacted/fingerprinted value for comparison |
| PKCE method | `S256`; do not log verifier |
| Token lifecycle | Protected token family state/successor ID if provided by AS |
| Clock offset | Offset between client, AS, and API |
| Response | HTTP status, OAuth error code, filtered error description |
| Recent changes | Client config, SDK, proxy, AS policy, or deployment |

Do not collect raw authorization codes, access tokens, refresh tokens, ID tokens, client secrets, private keys, PKCE verifiers, or session cookies. If a token needs to be correlated across logs, use a one-way fingerprint or an AS-provided internal ID.

## 21. Causes and fixes by symptom

| Symptom | Possible cause | Remediation path |
|---|---|---|
| `invalid_grant` immediately after login | Code already used, expired, wrong redirect URI, or wrong verifier | Check transaction, one-time handling, redirect, and PKCE |
| Fails only on callback reload | Code exchanged on first load; callback replayed | Mark callback consumed; start a new flow |
| Fails only with multiple tabs | State/verifier overwritten or code exchanged twice | Store transactions keyed per state/tab with a single handler |
| Fails only after app resume | Stale transaction, lost verifier, or duplicate callback | Store transactions securely with expiry; reject stale callbacks |
| Refresh fails after deployment | Token store migration, client ID/issuer change | Check mapping, environment, and token family |
| Refresh fails intermittently under load | Concurrent refreshes or multiple replicas | Single-flight/distributed lock and atomic updates |
| Refresh fails after timeout | AS rotated token, but response was lost | Check AS logs; do not blindly retry predecessor; reauthorize if needed |
| Refresh fails after days of inactivity | Idle expiry | Prompt for new login/authorization |
| Refresh fails after a fixed duration | Absolute lifetime | Reauthenticate per policy |
| Refresh fails after revocation/logout/admin action | Grant/token family revoked | Verify event and request a new grant when appropriate |
| Fails after email change | Incorrect mapping/account linking or account policy change | Use issuer + subject, never email, as key |
| Fails after IdP migration | Issuer/subject/client registration changed | Perform verified identity migration |
| Client assertion/DPoP failure | Invalid `iat`, `exp`, `aud`, nonce, or clock | Investigate assertion/proof separately; do not blame every failure on refresh |

## 22. Safe recovery

Once a credential is confirmed invalid, recovery normally means obtaining a new credential via standard protocol flows rather than trying to "repair" the old credential.

### For authorization codes

- Cancel the old transaction.
- Clear temporary verifier/state/nonce data for the expired or consumed transaction.
- Start a new Authorization Code Flow with fresh state, nonce, and PKCE verifier.
- For OIDC, verify the new ID token before establishing a session.

### For refresh tokens

- If the AS confirms the token is expired, revoked, or reused, stop using that token.
- Remove the stale token from storage per policy.
- If the token family was revoked, require user reauthentication/re-consent per policy.
- For workloads, perform client authentication/credential issuance per workload procedure; do not simulate user logins.
- Notify the user when needed and record an audit event.

### When state is uncertain after a timeout

- Do not launch parallel retries.
- Check correlation IDs and server-side audit logs if available.
- If it is impossible to tell whether the predecessor was consumed, follow the provider's safe semantics.
- Do not automatically restore an older token from backup if rotation may have occurred after the backup timestamp.

## 23. Unsafe "quick fixes" to avoid

- Do not disable PKCE or downgrade from `S256` to `plain` just to get login working again.
- Do not arbitrarily extend authorization code or refresh token lifetimes.
- Do not disable redirect URI checks or use broad wildcards.
- Do not allow authorization codes to be exchanged multiple times.
- Do not disable reuse detection due to concurrent client refreshes; fix client coordination instead.
- Do not disable `exp`, `nbf`, issuer, or audience checks to work around clock issues.
- Do not send refresh tokens in query strings or to resource servers.
- Do not log tokens/verifiers for manual comparison.
- Do not accept an ID token as an access token.
- Do not embed a client secret in an SPA/mobile app to bypass public-client configuration errors.

These changes weaken OAuth/OIDC protections and can mask root causes. If an exception is ever needed, it must have a risk assessment, bounded scope, owner, and expiration date; never make a workaround the default configuration.

## 24. `invalid_grant` investigation checklist

### Request identification

- Confirmed whether the grant type is `authorization_code` or `refresh_token`?
- Confirmed issuer, environment, client ID, and token endpoint?
- Checked whether the request is a retry after timeout or a callback replay?
- Have a correlation ID to check AS logs?

### Authorization code

- Is the code still within its transaction and unconsumed?
- Is the callback handled only once?
- Does the redirect URI match the authorization request and registration exactly?
- Are client ID, issuer, and environment consistent?
- Does the token request have the right `grant_type` and form encoding?
- If using PKCE, does the verifier belong to the right transaction and is the challenge method `S256`?
- Is any proxy/HTTP client automatically retrying token POST requests?

### Refresh token

- Is the token still active, within idle/absolute lifetimes, and unrevoked?
- Is rotation enabled; is the submitted token the current successor or a predecessor?
- Was there a reuse detection event or token family revocation?
- Are multiple tabs/threads/processes/devices refreshing concurrently?
- Does the token store update successors atomically?
- Did a timeout drop the successor response?
- Does the token belong to the right client, issuer, tenant, and sender key?

### Timing and state

- Are client, AS, and API clocks synchronized?
- Is clock skew configured too loosely or too strictly?
- Are `iat`, `nbf`, and `exp` valid on JWTs/assertions/proofs?
- Were account, consent, grant, or client registration recently modified?
- Did any logout, deprovisioning, or device revocation event occur?

### Evidence protection

- Are logs scrubbed of codes, verifiers, refresh tokens, and access tokens?
- Do tickets contain only correlation IDs, transaction IDs, and safe fingerprints?
- Have blind retries and stale token restores been avoided?
- Does recovery start a fresh authorization transaction when old credentials are invalid?

## 25. Preventive testing matrix

| Test scenario | Expected outcome |
|---|---|
| Valid authorization code, first use | Token endpoint issues tokens per policy |
| Reuse of authorization code | AS rejects; does not issue tokens a second time |
| Expired code | AS rejects; client initiates a new flow |
| Code belonging to another client | AS rejects |
| Redirect URI differs from registered value | AS rejects |
| Valid PKCE verifier | AS accepts if all other checks pass |
| Invalid or missing PKCE verifier | AS rejects token request |
| Verifier from another transaction | Client/AS rejects; no session created |
| Wrong callback state or consumed transaction | Client rejects before exchanging code |
| Current refresh token | AS issues new tokens per rotation policy |
| Rotated predecessor refresh token | AS rejects and applies reuse policy |
| Two concurrent refresh requests | Client coordination prevents duplicate predecessor submission |
| Lost refresh response | Client does not blindly retry; handles per provider semantics |
| Refresh token past idle/absolute lifetime | AS rejects |
| Revoked refresh token / withdrawn consent | AS rejects |
| Client assertion `iat` too far off or wrong `aud` | AS rejects client authentication |
| Expired DPoP proof / wrong nonce | Server rejects or requests new nonce per profile |
| Node clock drift | Monitoring detects drift; verifier enforces skew policy |
| HTTP client auto-retry on token POST | Test confirms retries are disabled or a supported idempotency mechanism is used |

## 26. Reference specifications

- **OAuth 2.0 – RFC 6749:** defines `invalid_grant`, authorization code grant, and refresh token grant.
- **Proof Key for Code Exchange (PKCE) – RFC 7636:** verifier/challenge generation and code binding verification.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** refresh token rotation, replay detection, and public client protection.
- **OpenID Connect Core 1.0:** `state`, `nonce`, ID token, and authentication response verification.
- **OAuth 2.0 Token Revocation – RFC 7009:** revoking refresh/access tokens.
- **OAuth 2.0 Token Introspection – RFC 7662:** checking token status.
- **OAuth 2.0 Demonstrating Proof of Possession (DPoP) – RFC 9449:** proof, nonce, `iat`, `jti`, and sender constraints.
- **JWT – RFC 7519:** timing claims `iat`, `nbf`, `exp`, and `jti`.

`invalid_grant` must be investigated according to the specific grant type and credential lifecycle. For authorization codes, focus on one-time use, expiration, client/redirect binding, transaction state, and PKCE. For refresh tokens, focus on rotation, reuse detection, concurrency, idle/absolute lifetimes, and revocation. For timing issues, distinguish AS-managed expiry from JWT/assertion/proof claims and clock skew. When a credential's state is uncertain, initiate a fresh valid flow per policy; never blindly retry, disable validation, or expose tokens to find the cause.
