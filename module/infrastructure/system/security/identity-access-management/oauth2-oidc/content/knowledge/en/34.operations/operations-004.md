# Timeouts, Retries, and Avoiding Unsafe Replays

OAuth 2.0 and OpenID Connect involve multiple requests traversing independent components: browsers, clients, authorization servers (AS), OpenID Providers (OP), resource servers, proxies, and session stores. A request can time out even after the server has completed processing; a response may be lost after tokens were issued or an action was committed. If a client blindly resends the request, it can mint duplicate tokens, trigger refresh token reuse detection, repeat business mutations, or cause cascading load.

**A timeout only indicates that the client did not receive a result within its wait window; it does not prove the server never executed the operation.** Before retrying, understand what the request does, how its outcome can be determined, and whether the endpoint safely supports replay. Retry policies must be grounded in protocol semantics and business impact, not solely HTTP methods or status codes.

## 1. Timeouts and Indeterminate Outcomes

A client-to-server request passes through several stages:

1. Client resolves DNS and establishes a connection.
2. Client completes the TCP/TLS handshake.
3. Client sends the request.
4. Server authenticates the client, checks tokens, and executes processing.
5. Server commits state changes or issues tokens.
6. Server sends the response.
7. Client receives and processes the response.

Timeouts can happen at any stage. If connectivity fails before sending the request, the server likely received nothing. If the response is lost after the server commits, the client does not know the operation succeeded. Both appear identically at the application layer as a missing response, yet require different handling.

For example, a client sends a refresh token to the token endpoint. The authorization server rotates the old refresh token, issues new tokens, and sends the response. The connection drops before the client receives it. The client still holds only the old refresh token; the server may have already deactivated it. Replaying the old token can be treated as reuse and trigger revocation of the token family.

Therefore, distinguish:

- **Definite failure before the request was sent:** safe to retry once connectivity recovers and sufficient deadline remains.
- **Failure while sending or awaiting response:** outcome may be indeterminate; evaluate endpoint semantics.
- **Explicit error response from server:** handle according to error code and protocol semantics; do not auto-retry every error.
- **Success response received:** persist the outcome and do not replay the operation simply because a subsequent client-side step fails.

## 2. Designing Stage-by-Stage Timeouts

Do not use infinite timeouts or one large uniform timeout for all endpoints. A request needs tailored bounds:

| Timeout Type | What It Limits | When Expired |
|---|---|---|
| DNS/connect timeout | Time to resolve addresses and establish connection | Request likely has not reached the server |
| TLS handshake timeout | Time to establish secure channel | Do not transmit credentials if handshake fails |
| Response/header timeout | Time waiting for server to begin responding | Server may still be processing |
| Read timeout | Time waiting for subsequent response data | Response may have been partially generated |
| Total request deadline | Total time for the whole operation, including retries if any | Stop retrying once the time budget is exhausted |

Timeouts must suit endpoint characteristics, network latency, provider SLAs, and expected processing time. Token endpoints typically need short, predictable deadlines; administrative operations may warrant different budgets from ordinary reads.

### 2.1. Timeouts Must Fit Within the Total Deadline

Suppose an application has a 5-second deadline for an operation. If each endpoint call waits 5 seconds and retries three more times, total elapsed time far exceeds what the caller tolerates.

Allocate the time budget across:

- Connection and TLS setup.
- Single-attempt execution.
- Backoff delay before the next attempt.
- Reserve margin to return results or errors to the caller.

Do not start a retry if remaining time cannot accommodate a reasonable attempt. Once the deadline expires, return a clear status error so upper layers can decide how to recover.

### 2.2. Avoid Overly Short Timeouts

Overly aggressive timeouts abort requests the server could complete normally. When many clients retry simultaneously, load spikes and deepens overload. Tune timeouts using p95/p99 latency metrics rather than averages alone.

For external providers, track latency per endpoint and network region. Never inflate timeouts indefinitely to mask prolonged outages; rely on circuit breakers, alerts, and incident procedures.

## 3. Making Retry Decisions Based on Operation Semantics

Before retrying, answer four questions:

1. Could the server have already received the request?
2. If the server executed it, would resending cause additional side effects?
3. Does the endpoint support an idempotency key or duplicate-request detection?
4. When the outcome is unknown, can we query status or prompt reauthentication instead of resending?

Operations can be classified as follows:

| Operation Type | Examples | Handling on Indeterminate Outcome |
|---|---|---|
| State reads | Introspection, UserInfo reads | Bounded retries allowed; control load and caching |
| Credential issuance | Authorization code exchange, refresh, token exchange | Do not retry blindly; consider one-time use, rotation, and recovery options |
| Credential revocation | Revocation endpoint | Retry per RFC 7009 semantics with load controls |
| Session termination | Logout notification, session termination | Design to be idempotent and deduplicated |
| Business mutations | Order creation, payments, commands | Retry safely only with an idempotency key or reconciliation |
| Protocol polling | Device Authorization Grant | Respect `interval` and `slow_down`; never poll faster |

HTTP methods hint at semantics but are insufficient on their own. An introspection endpoint uses `POST` yet is a read operation; conversely, a `POST` creating a financial transaction cannot be replayed arbitrarily. Evaluate the endpoint contract and real-world side effects.

## 4. Bounded Retry Policies

Retries apply to transient errors and operations safe to repeat. Signals to consider include:

- Transient connection errors or connection resets.
- HTTP `408 Request Timeout`.
- HTTP `429 Too Many Requests`.
- HTTP `502`, `503`, or `504` when the endpoint can recover.
- Specific `500` errors documented as transient by the provider contract.

Do not automatically retry:

- HTTP `400` errors like `invalid_request`, `invalid_grant`, or `invalid_scope`.
- HTTP `401` caused by `invalid_client` or invalid credentials.
- HTTP `403` due to missing permissions or policy denial.
- Signature, issuer, audience, or TLS configuration errors.
- Validation failures that waiting will not resolve.

A `5xx` status code does not prove the request was never executed. The server may have committed state before failing while writing the response. Even on `503`, evaluate endpoint semantics before replaying token issuance or business transactions.

### 4.1. Exponential Backoff and Jitter

When an endpoint permits retries, use increasing wait intervals plus jitter so clients do not synchronize retries:

`delay = random(0, min(cap, base × 2^attempt))`

Illustrative configuration with a 500 ms base and an 8-second cap:

| Retry Attempt | Max Delay Before Jitter |
|---|---:|
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 onward | 8 seconds |

This is an example, not a mandatory retry schedule. Bound attempt counts, total elapsed time, and concurrent requests. If the server returns `Retry-After`, honor the indicated time while staying within the operation's deadline.

### 4.2. Preventing Retry Storms

When an authorization server degrades, thousands of clients retrying together amplify load. To contain load:

- Use circuit breakers to pause calls when error rates cross thresholds.
- Use bulkheads and concurrency limits so one failing endpoint does not exhaust shared resources.
- Coalesce refresh requests for the same session or credential.
- Serve valid cached read data when policy permits.
- Add jitter to retry delays and proactive token refresh times.
- Honor rate limits and `Retry-After`.
- Enforce overall retry budgets at a single layer rather than stacking retries across layers.

If an HTTP client, SDK, service mesh, and application all retry independently, one logical request multiplies into many physical requests. Standardize which layer owns retries and track end-to-end attempt counts.

## 5. Authorization Codes: Do Not Blindly Replay Codes

An authorization code is a short-lived credential bound to the client and redirect URI, typically further protected by PKCE. Codes are usually single-use at the token endpoint.

If a client submits a code and the token endpoint processes it before the response drops, the code is likely consumed. Resending the code typically returns `invalid_grant` or triggers rejection for code reuse. Clients must never send the code to another token endpoint to test it, as doing so leaks credentials and violates issuer boundaries.

Recommended handling:

1. Check safe logs and correlation IDs to see if the request reached the token endpoint, if reliable telemetry exists.
2. If the provider documents a recovery or idempotency mechanism, follow it strictly.
3. If the outcome cannot be determined and the code may have been consumed, initiate a new authorization flow with fresh `state`, PKCE verifier, and `nonce`.
4. Never reuse a previously used `state` or code.
5. Never automatically try a different issuer's endpoint.

If the callback received the code but the client never sent the token request, the transaction can proceed while `state` and transaction validity hold. Once the token request was sent and the outcome is unknown, treat the code as potentially consumed.

## 6. Refresh Tokens: Special Handling Under Rotation

Refresh tokens may rotate on use. When a client sends an old refresh token, the authorization server may invalidate it and issue a new one. If the response is lost, the client lacks the new token needed to continue.

Retrying with the old token may be flagged by the server as reuse. Under reuse-detection policies, the server may revoke the entire token family or require reauthentication. This is a protective behavior, not a bug to work around by disabling reuse detection.

Required practices:

- Allow only one concurrent refresh operation per session or token family.
- Persist new tokens atomically before allowing other requests to use them.
- Never allow multiple threads to consume the same refresh token simultaneously.
- If the response is lost, do not automatically replay the old token unless the provider documents a supported retry/recovery contract.
- Without safe recovery, require reauthorization or re-login.
- Record the indeterminate refresh state to avoid retry loops.

### 6.1. Coalescing Refresh Requests

When multiple requests simultaneously detect an expiring access token, they must not each send the same refresh token. The client can coordinate a single shared refresh operation:

1. The first request acquires the refresh lock for the session.
2. Other requests wait on that operation's result.
3. The client executes one refresh call.
4. New tokens are stored atomically.
5. Waiting requests proceed using the new token.
6. The lock is released.

If the refresh fails with a deterministic error like `invalid_grant`, exit the refresh state and run policy-defined recovery. Do not let each waiting request replay the old token on its own.

### 6.2. Never Use Retries to Mask Token Sync Bugs

Token storage must update the access token and refresh token as a consistent unit. If a new access token is saved while the new refresh token fails to persist, the next refresh will send the invalidated old token. If two stores hold these values separately, use transactions or recoverable write workflows.

On mobile, protect token storage from unintended backups or sync. In backends, coordinate across multiple instances refreshing the same session. A distributed lock with a lease and fencing token helps, though you must still handle lease expiration while an older request remains in flight.

## 7. OAuth/OIDC Endpoints and Retry Behavior

### 7.1. Introspection

Introspection queries token status. It should not mutate token state, so requests may be retried with bounds on network or transient errors. However, every retry still consumes authorization server capacity.

Requirements:

- Short timeouts and concurrency limits.
- Cache results with a TTL matching revocation targets.
- Never cache `active` longer than token expiration.
- Coalesce concurrent introspection calls for the same token.
- Honor rate limits and `Retry-After`.
- When status cannot be verified, apply the defined fail-open/fail-closed policy; never treat timeouts as `active`.

### 7.2. Revocation

RFC 7009 specifies that the authorization server returns HTTP `200` when a token is revoked or is already invalid. Consequently, repeating the same revocation request generally reaches the same end state without granting new privileges.

When a response is lost:

- Bounded retries to the exact revocation endpoint are permissible.
- Retain the token and configured client authentication for the retry window, protecting them from unsafe logs and queues.
- On `503` or transient errors, assume the token may still be active.
- Do not report revocation as confirmed merely because the client sent the request.
- Upon receiving HTTP `200`, mark the operation complete per endpoint semantics.

Revoking a token at the authorization server does not guarantee every API immediately rejects JWTs. Resource servers may still rely on introspection, denylists, or other state propagation mechanisms.

### 7.3. Token Exchange and Client Credentials

Token exchange and client credentials grants may mint new credentials on every call. If a response is lost, retrying can issue extra tokens or audit events. Do not assume these requests carry idempotency semantics.

Use caching and coalescing to avoid duplicate calls. If the provider documents an idempotency key or request correlation feature with deduplication semantics, follow the documentation strictly. Otherwise, base retry choices on tolerance for duplicate tokens, load, and ability to revoke unused tokens.

### 7.4. UserInfo and Resource APIs

UserInfo is typically a read request eligible for bounded retries on transient errors. Send the access token to the proper audience and avoid logging tokens. On `401` with `invalid_token`, a client may attempt one policy-compliant refresh and retry the read. On `403` or `insufficient_scope`, refreshing usually will not add missing permissions; handle authorization or request appropriate scopes.

For resource APIs, consider business side effects. A read `GET` is usually retryable; a `POST` creating a transaction can produce duplicate records if the server committed before the response dropped. OAuth only authenticates and authorizes requests; it does not make API operations idempotent.

## 8. Device Authorization Grant: Protocol-Paced Polling

In the Device Authorization Grant, a device obtains `device_code` and `user_code` and polls the token endpoint to check if the user finished authorizing. This is protocol-paced polling, not an arbitrary retry loop.

Key responses:

- `authorization_pending`: user has not finished yet; continue polling at the specified `interval`.
- `slow_down`: client is polling too fast; increase the polling interval per protocol rules.
- `access_denied`: user declined; stop polling.
- `expired_token`: device code expired; stop and start a new flow if desired.
- Transient network errors: bounded retries while still honoring `interval` and deadline.

Clients must observe the server-specified minimum polling interval. Do not accelerate polling because a user is waiting or an earlier response arrived late. Upon receiving `slow_down`, reduce polling frequency per RFC 8628. Excessive polling can trigger rate limits or client suspension.

## 9. Logouts and Notifications That May Be Redelivered

RP-Initiated Logout normally redirects the browser to the `end_session_endpoint`. If the browser never returns, the RP cannot assume the OP did not process it. Do not automatically reopen an old logout URL in the background; if initiating a new logout transaction, generate fresh `state` and use registered redirect URIs.

Back-Channel Logout is an HTTP `POST` from OP to RP. The OP may redeliver notifications if it does not receive an appropriate response. The RP must validate the logout token and handle it idempotently:

- Deduplicate by issuer and `jti` pair.
- Terminate sessions matching the verified `sid` or `sub`.
- If the session is already gone, treat the operation as a successful no-op.
- Return success only after core security state changes are durably persisted or enqueued via an inbox/outbox pattern.
- Retry internal handling if session stores or caches fail transiently.
- Never log raw logout tokens.

Front-Channel Logout relies on browsers and iframes, which cookie policies or privacy controls can block. Do not treat a single iframe load as proof that every RP completed logout.

## 10. Retrying Business Operations Protected by OAuth

An API may require a valid access token yet still execute unsafe-to-retry business actions. For instance, a client `POST`s a payment. The server processes it, then the response drops. Retrying the `POST` could create a second payment.

The standard solution is a business-layer idempotency key, where supported by the API:

1. Client generates a unique key for one logical operation.
2. Client sends the same key across retries of that exact operation.
3. Server stores the key, processing state, and outcome durably.
4. On receiving the same key with the same payload, the server returns the stored outcome or in-progress status.
5. If the same key arrives with a different payload, the server rejects it.
6. A new logical operation must use a new key.

An idempotency key is not a standard OAuth parameter; it is a resource API contract. Do not add an arbitrary header and assume the server deduplicates requests unless the API explicitly supports it.

For operations lacking idempotency keys, clients may need to query status by transaction ID or business reference before deciding whether to resend. If outcomes cannot be determined, route to reconciliation or prompt user confirmation; never repeat an operation that could trigger duplicate side effects.

## 11. Handling Error Codes and `WWW-Authenticate`

OAuth token endpoints return protocol error codes in the response body, such as `invalid_request`, `invalid_client`, `invalid_grant`, `unauthorized_client`, `unsupported_grant_type`, `invalid_scope`, `server_error`, or `temporarily_unavailable`.

| Error | Typical Meaning | Handling |
|---|---|---|
| `invalid_request` | Missing or malformed parameters | Fix request; do not retry unchanged |
| `invalid_client` | Client authentication failed | Inspect config/credentials; do not retry continuously |
| `invalid_grant` | Invalid code, refresh token, or grant | Recover according to grant type; do not replay blindly |
| `unauthorized_client` | Client not permitted to use grant | Fix registration or policy |
| `unsupported_grant_type` | Server does not support grant | Use a supported flow |
| `invalid_scope` | Invalid or unauthorized scope | Adjust request to match policy |
| `temporarily_unavailable` | Server temporarily unable to handle request | Bounded retry if operation is safe |
| `server_error` | Server encountered processing error | Assess endpoint and commit semantics before retrying |

Resource servers commonly use `WWW-Authenticate` to signal bearer token errors such as `invalid_token` or `insufficient_scope`. A client can refresh once when an access token expires or becomes invalid, but must not refresh infinitely. `insufficient_scope` is an authorization issue; minting a new token with the same grant and scopes generally will not resolve missing permissions unless the authorization server grants them.

Do not rely solely on HTTP `401`/`403` to decide action. Inspect profile error codes to distinguish authentication failures, authorization denials, configuration bugs, and transient errors.

## 12. Example: Handling a Refresh Timeout

A backend uses refresh token rotation for user sessions. The access token nears expiration and two concurrent requests notice a refresh is needed.

Safe flow:

1. The first request acquires the session refresh lock.
2. The second request waits on the same operation instead of sending a separate refresh request.
3. The backend sends a single refresh request to the token endpoint.
4. On success, the backend atomically saves the new access and refresh tokens, then wakes waiting requests.
5. On `invalid_grant`, the backend marks the session as requiring reauthentication and stops sending the old token.
6. On timeout after the request may have reached the server, the backend marks the refresh outcome as unknown.
7. The backend uses a recovery mechanism only if documented and tested by the provider; otherwise it requires the user to log in again per policy.

Illustrative pseudocode:

    refreshSession(session):
        acquireSingleFlightLock(session.id)

        if session.accessTokenIsStillUsable():
            releaseLock()
            return session.accessToken

        result = callTokenEndpointOnce(
            grant_type = refresh_token,
            refresh_token = session.currentRefreshToken
        )

        if result.success:
            atomicStore(
                accessToken = result.access_token,
                refreshToken = result.refresh_token
            )
            releaseLock()
            return result.access_token

        if result.error == invalid_grant:
            markSessionReauthenticationRequired()
            releaseLock()
            return AUTHENTICATION_REQUIRED

        if result.outcomeIsUnknown:
            markRefreshOutcomeUnknown()
            releaseLock()
            return RECOVERY_REQUIRED

        releaseLock()
        return classifyFailure(result)

This is pseudocode. Ensure locks are always released on exceptions, process termination, or lease expiration. In multi-instance systems, locks need fencing or compare-and-set mechanisms so a stalled worker cannot overwrite newer tokens.

## 13. Observability, Logging, and Alerting

Retries can mask incidents if dashboards show only final request success. Measure both initial attempts and retries.

Useful metrics:

- Timeout rate by endpoint and provider.
- Connect, TLS, response, and total latency p50/p95/p99.
- Average retry attempts and retry budget exhaustion rate.
- Counts of HTTP `429`, `5xx`, and `Retry-After` responses.
- Circuit breaker open/half-open transitions.
- Refresh successes, `invalid_grant`, reuse detections, and unknown outcomes.
- Authorization code exchanges failing after timeout.
- Pending revocations and revocation propagation times.
- Back-channel logout duplicates, failures, and backlogs.
- Retried business API requests and idempotency conflicts.

Logs must contain correlation ID, client ID, configured issuer, endpoint, attempt number, error class, and processing duration. Do not log authorization codes, access tokens, refresh tokens, ID tokens, client secrets, DPoP private keys, or complete proofs containing sensitive data.

During an incident, identify which requests reached the server, which operations may have committed, which tokens remain valid, and whether revocations are needed. Avoid purging logs or bulk-retrying before understanding impact scope.

## 14. Operational Checklist

Before enabling retries on an endpoint, verify:

- Does the endpoint perform a read, credential issuance, revocation, or business mutation?
- Can the outcome become indeterminate after a timeout?
- Does the endpoint guarantee idempotency or support idempotency keys?
- Does the credential have single-use or rotation semantics?
- Does the provider document a recovery or grace-period contract?
- Which error codes are transient versus configuration errors?
- Is there a mandatory `Retry-After` or polling interval?
- Are retries bounded by attempt count, backoff, jitter, and deadline?
- Are coalescing, circuit breakers, and concurrency limits in place?
- Do logs avoid exposing tokens and secrets?
- Does telemetry detect retry storms and duplicate operations?
- Is there a reconciliation path when business outcomes are unknown?

A policy can classify endpoints as `retry-safe`, `retry-with-idempotency`, `retry-only-with-provider-recovery`, or `no-blind-retry`. Document classifications in integration specs and retest whenever providers change.

## 15. Principles to Remember

- A timeout does not prove the server never processed the request; state may be indeterminate.
- Retries apply only to transient errors and operations with safe replay semantics.
- Enforce per-stage timeouts, overall deadlines, backoff, jitter, `Retry-After`, and retry budgets.
- Authorization codes are typically single-use; when exchange outcomes are unknown, never replay codes to different endpoints.
- Refresh token rotation means retrying old tokens risks reuse detection; use single-flight coordination and provider-supported recovery.
- Introspection allows bounded retries; revocation per RFC 7009 has safe repeat semantics while still requiring credential protection.
- Device Authorization Grants must obey `interval` and `slow_down`.
- Back-channel logout requires deduplication and idempotent session termination.
- OAuth does not make business operations idempotent; mutating APIs need dedicated idempotency contracts or reconciliation.
- Observe all attempts, never log tokens, and prevent multi-layer retries from causing retry storms.

A well-operated system knows when it is safe to resend, when to pause for reconciliation, and when to require reauthentication instead of risking duplicate execution of an indeterminate operation.
