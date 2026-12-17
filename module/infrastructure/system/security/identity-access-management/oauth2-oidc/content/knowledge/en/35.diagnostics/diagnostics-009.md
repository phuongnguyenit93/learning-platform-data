# Concurrent refresh and invalidated token family

Refresh tokens allow a client to obtain a new access token without requiring the user to sign in again every time an access token expires. To reduce the risk of stolen tokens being used over a long period, an authorization server may apply refresh token rotation: on each successful refresh, the server issues a new refresh token and invalidates the old one.

Rotation creates a situation easily mistaken for a replay attack. If two tabs, two requests, or two instances use the same refresh token nearly simultaneously, one request may exchange the token successfully while the other sends the already-invalidated old token. The authorization server may treat that reuse as a sign of compromise and invalidate the active token in the same token family. The user is then logged out even though no attacker was involved.

This lesson explains the refresh token lifecycle, race conditions during concurrent refreshes, reuse detection, and how to design clients and servers to avoid self-triggering protective revocation. The content applies to SPAs, web backends, BFFs, mobile apps, and services using OAuth 2.0/OIDC.

## 1. Refresh tokens and rotation

Access tokens are typically short-lived and sent to resource servers to call APIs. Refresh tokens are sent to the authorization server's token endpoint to request new access tokens. Refresh tokens carry higher value because they can continue minting access tokens while the grant remains active.

A basic refresh request uses the `refresh_token` grant type:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=REFRESH_TOKEN_VALUE
```

Confidential clients must also authenticate using their registered method. Public clients cannot hold a shared client secret; the authorization server can bind refresh tokens to the client and require sender constraints such as DPoP or mTLS per policy.

With refresh token rotation, successive successful refreshes produce a chain:

```text
R0 --refresh succeeds--> R1 --refresh succeeds--> R2 --refresh succeeds--> R3
 |                        |                        |
 invalidated              invalidated              invalidated
```

The new token replaces the old token. The authorization server tracks relationships between tokens belonging to the same grant or session to detect when an old token is reused. This group of related tokens is commonly called a *token family*. This is a server-side implementation concept; clients should not assume there is a standard claim or endpoint for querying token families.

RFC 9700 recommends protecting public-client refresh tokens with sender-constrained refresh tokens or refresh token rotation with reuse detection. When rotation is used, the authorization server must retain the relationship between old and new tokens so it can detect resubmission of invalidated tokens.

## 2. Race conditions when multiple requests refresh simultaneously

A race condition occurs when multiple tasks read the same current refresh token before one of them saves the new token. Subsequent tasks then send the old token to the token endpoint.

Example of an SPA with two open tabs:

```text
Tab A                  Authorization Server                 Tab B
  |                              |                              |
  |---- refresh with R0 -------->|                              |
  |                              |<--------- refresh with R0 ---|
  |                              |                              |
  |<--- access A + R1 -----------|                              |
  |                              |--- R0 already invalidated ---|
  |                              |--- detect reuse -------------|
  |                              |--- may revoke family --------|
  |                              |                              |
```

The actual sequence depends on request arrival times and how the authorization server processes transactions. If Tab A is processed first, R0 is replaced by R1. When Tab B arrives afterward, R0 is stale. If the server enforces strict reuse detection, the second use of R0 can cause R1 and other active refresh tokens in the family to be revoked.

A similar race can happen in these scenarios:

- Two API requests receive `401` simultaneously and both invoke the refresh function.
- Multiple tabs share a refresh token in browser storage.
- Two backend instances concurrently handle requests for the same user session.
- Multiple workers run scheduled refreshes for the same credential.
- A mobile app has two processes or a background callback performing refreshes concurrently.
- An automatic refresh request runs concurrently with a user-triggered refresh action.

Therefore, refresh token rotation must be treated as a serialized operation per token family or session—not an operation that can run arbitrarily in parallel.

## 3. Why does the server invalidate the entire token family?

When an authorization server receives an old, superseded refresh token, the server cannot always distinguish who sent it:

- A legitimate client with a delayed or retried older request.
- An attacker who copied the old refresh token and is trying to reuse it.

If the server merely rejects the old token while keeping the new token active, an attacker might already have obtained the new token from an earlier refresh or continue exploiting an active branch. RFC 9700 describes how reuse detection works: when an invalidated refresh token is detected being reused, the authorization server can revoke the currently valid refresh token under the same grant because it cannot determine which party is legitimate.

Exact behavior and the scope of family revocation depend on the authorization server implementation, yet clients must be prepared for this outcome. An old refresh attempt can terminate future refresh capability and force the user to reauthenticate.

Not every `invalid_grant` proves token theft. A token may have expired, been revoked on logout, had its grant disabled, mismatched the client, or triggered server-side reuse detection. Use sanitized operational telemetry to classify the cause; never log refresh tokens for investigation.

## 4. Sample race condition: two requests using R0

Suppose a backend stores refresh token R0 for session `session-42`. Two concurrent API requests detect that the access token has expired:

| Time | Request A | Request B | Server-side state |
|---|---|---|---|
| T0 | Reads R0 | Reads R0 | R0 is active |
| T1 | Sends refresh R0 | Sends refresh R0 | Both requests in flight to token endpoint |
| T2 | Processed first | Waiting | R0 consumed, R1 issued |
| T3 | Receives R1 | Sent/processed with old R0 | R0 is invalidated |
| T4 | Saves R1 | Receives `invalid_grant` or equivalent error | Server may detect reuse and revoke family |
| T5 | Next request uses R1 | Session may already be invalidated | Requires re-login or handling per server policy |

The failure here is not caused by the access token signature or scope. Both requests started from a valid client state. The issue is that the client submitted the same refresh token multiple times while the server enforces sequential rotation.

## 5. Clients must serialize refreshes

Clients must ensure only one refresh operation is in flight for a given session/token family. Other requests should await that operation's outcome and then use the new access token.

### Single-flight within one process

Within a single runtime, keep a shared promise/future for the active refresh. When multiple requests need a refresh simultaneously, they await the same result instead of making separate token endpoint calls.

Pseudocode:

```text
function getValidAccessToken(session):
    if accessTokenIsUsable(session.accessToken):
        return session.accessToken

    if session.refreshInFlight exists:
        return await session.refreshInFlight

    session.refreshInFlight = refreshOnce(session.refreshToken)
    try:
        result = await session.refreshInFlight
        atomicallyStore(result.accessToken, result.refreshToken)
        return result.accessToken
    finally:
        session.refreshInFlight = null
```

This pseudocode covers a single runtime. It does not by itself coordinate multiple tabs, multiple processes, or multiple instances. If two processes have separate memory spaces, each process can still initiate a refresh request.

### Multiple browser tabs

Same-origin tabs can coordinate via the Web Locks API, a SharedWorker, or an equivalent coordination mechanism. `BroadcastChannel` can emit signals such as "refresh in progress" or "session generation changed," but refresh tokens should not be broadcast over message channels. Credentials belong in controlled storage; tabs only need to know when to wait or reload session state.

If an application stores tokens in shared browser storage, reading the token, refreshing, and writing the new token require synchronization. A per-tab promise variable alone is insufficient.

### Multi-instance backends

For backends running multiple instances, use a shared synchronization mechanism, such as a distributed lock keyed by session/token family or atomic version/compare-and-swap updates in the session store. Locks must be narrowly scoped to the specific session, use an appropriate timeout/lease, and handle a process crashing mid-transaction.

General workflow:

1. Read the session record along with its current version.
2. Acquire a lock or atomic update right for that session.
3. Re-read the latest refresh token after acquiring the lock; never use a copy read before waiting for the lock.
4. Call the token endpoint exactly once.
5. Persist the new access token, new refresh token, and new version in a single atomic update.
6. Release the lock; waiting requests re-read the session and proceed with the new token.

Do not use a single global lock across all users, as that bottlenecks the system. Do not let a lock expire while the token endpoint request is still in flight, or another instance may acquire the lock and submit the same old token. Use an adequately sized lease, safe renewal, or fencing/version checks to prevent a stale lock holder from overwriting newer state.

## 6. Storing new tokens must be atomic

After the token endpoint succeeds, the client typically receives a new access token and a new refresh token. Saving the two values in separate operations risks leaving inconsistent state upon a crash:

- New access token saved while the refresh token remains the invalidated R0.
- New refresh token saved while session metadata/access token remains un-updated.
- An older request overwrites R1 with R0 after a newer request has already saved it.

Persist the entire refresh result together with a version inside a single transaction or atomic operation. A monotonically increasing `session_version` per refresh can enforce that writes succeed only if the version still matches the value read before sending the request. If the version has changed, discard the stale result and reload session state.

Example stored state:

```json
{
  "session_id": "session-42",
  "version": 18,
  "access_token_ref": "secret-store:access/current",
  "refresh_token_ref": "secret-store:refresh/current",
  "updated_at": "2026-12-04T12:00:00Z"
}
```

This example illustrates metadata only; do not log real tokens or store plaintext tokens in an unprotected store. The session store must ensure confidentiality, integrity, and access control.

When saving refresh results, ensure a logout or session revocation cannot be resurrected by a late-arriving response. Use a `revoked` session status or generation/tombstone; the write transaction for new tokens must verify the session is still active and its version was not altered by logout.

## 7. Waiting requests must use the new token

Once one request finishes refreshing successfully, waiting requests must proceed with the new access token. Never resend requests with the expired token or trigger another refresh using the old refresh token.

An API interceptor can follow this flow:

1. Send the request with the current access token.
2. On receiving an expired-token error per the API contract, join or start a single-flight refresh.
3. Wait for the refresh to complete.
4. Retrieve the latest access token from the session store.
5. Retry the original request within policy limits, avoiding infinite loops.

Do not refresh on every HTTP 401. An API may return 401 for wrong audience, invalid signature, or revoked session; refreshing in those cases may not resolve the error. Rely on defined error codes or challenges rather than status codes alone.

Business operations with side effects also require idempotency or separate safeguards before retrying. A payment creation request may already have been processed even if the client hits a network error; blind retries can create duplicate transactions.

## 8. When the refresh response is lost after server rotation

A harder scenario occurs when the authorization server consumes R0 and issues R1, yet the response is lost due to a timeout or dropped connection before the client receives R1.

The client holds only R0. If the client resends R0, the server may treat it as reuse because R0 was already invalidated. When reuse detection is enabled, the server may revoke the token family. The client cannot synthesize R1 or guess the new token value.

This is why refresh retries require careful design:

- Never automatically retry the same refresh token indefinitely when the outcome is unknown.
- Distinguish errors occurring before the request was sent, connection errors with unknown server processing state, and explicit OAuth error responses.
- If the server offers an explicit recovery mechanism or grace period, use it strictly per official provider documentation and configuration.
- Without a safe recovery mechanism, transition the session to require reauthentication rather than continuing with the old token.
- The current access token may still be kept until expiration if still valid and allowed by policy, but do not treat that as continued refresh capability.

OAuth does not define a universal idempotency key for refresh requests to retrieve the same response after a timeout. Some providers support a grace window or custom retry mechanism; that is implementation-specific behavior that must be documented in the contract and tested.

## 9. Reuse detection and token family behavior

Reuse detection is the mechanism that detects when a superseded or revoked refresh token is still sent to the authorization server. The server uses parent-child relationships between old and new tokens to recognize reuse.

Upon detecting reuse, the server may:

- reject the refresh request with `invalid_grant` or an equivalent error;
- record a server-side security event;
- revoke active refresh tokens in the same token family;
- require the user to reauthenticate to establish a new grant/session;
- emit alerts or audit events for operations investigation.

Clients should not depend on response bodies containing detailed token family information. Those details can be sensitive and normally belong in internal authorization server logs. Clients must handle unusable refresh tokens safely: stop retrying, clear local credentials per policy, end the application session, and prompt for re-login.

Do not implement a client-side "grace window" by continuing to send an old token after receiving a new one. Even when the authorization server allows a transition window, clients should still serialize refreshes to avoid generating extra reuse events. Overly broad grace periods weaken token theft detection.

## 10. Distinguishing refresh errors from `invalid_client`

When a refresh fails, classify the error before deciding how to act:

| Error | Common meaning | Resolution |
|---|---|---|
| `invalid_grant` | Refresh token expired, revoked, invalid, mismatched with client/grant, or reused | Stop retrying old token; check session state and require re-login as needed |
| `invalid_client` | Client authentication failed | Check client registration and auth method; do not conclude refresh token reuse |
| `invalid_request` | Request is missing or has invalid parameters | Check `grant_type`, `refresh_token`, `Content-Type`, and encoding |
| `invalid_scope` | Requested scope is invalid or exceeds initial grant | Check scopes; do not expand permissions unilaterally |
| HTTP 429/5xx or network error | Possibly transient error; uncertain whether server processed request | Apply bounded retry policy and separate indeterminate outcomes |

RFC 6749 specifies that invalid refresh tokens are generally returned as `invalid_grant`. However, the client cannot tell from the error code alone whether the cause is expiration, revocation, or reuse. Correlation IDs and redacted server-side logs are needed to classify it.

## 11. Logout, revocation, and in-flight refreshes

Logout can happen while a refresh is in flight. Without coordination, a late-arriving refresh response could write a new token into the store after the user has logged out.

Clients and backends must treat logout as a priority state transition:

1. Mark the session as `logging_out` or `revoked` and increment the session version.
2. Prevent new requests from initiating refreshes for that session.
3. Cancel pending requests if possible; if an in-flight token endpoint request cannot be canceled, still prevent its late response from overwriting logout state.
4. Call the revocation endpoint with the appropriate token per policy and authenticate the client if required.
5. Clear local/server-side tokens and session cookies; ensure subsequent requests cannot use the old session.
6. When a refresh response arrives, check session version/status before saving. If the session is already revoked, discard the new token and do not resurrect the session.

Revoking a refresh token does not necessarily invalidate all already-issued JWT access tokens immediately on resource servers doing local verification. The impact depends on how APIs check state, access token TTLs, introspection, denylists, or session validation mechanisms. Contracts must specify acceptable revocation latency.

## 12. Reducing risk with sender-constrained refresh tokens

Rotation and reuse detection help catch some cases of refresh token duplication. Sender constraints add proof that the party presenting the token controls the bound key or certificate.

- **DPoP:** refresh tokens can be bound to a public key; the client sends a signed DPoP proof when calling the token endpoint per supported profile.
- **mTLS:** refresh tokens or client authentication can be bound to a client certificate per RFC 8705 configuration.

Sender constraints reduce the value of a standalone stolen token, yet they do not replace serialization. Two legitimate tabs can still share the private key or credential and cause a race. If an attacker controls the process or device permitted to use the key, sender constraints do not guarantee absolute protection either.

## 13. Design by client type

| Client type | Concurrency risk | Appropriate coordination |
|---|---|---|
| Multi-tab SPA | Multiple tabs read refresh token from shared storage | Web Locks/SharedWorker or BFF; use message channels only for status signals, never broadcast tokens |
| Native mobile | Foreground and background requests refresh concurrently | Single shared token manager; serialize per account/device session and save new tokens atomically in secure storage |
| Single-instance web backend | Concurrent requests for the same session | In-process single-flight per session and atomic session store updates |
| Multi-instance web backend | Requests for the same session hit multiple nodes | Distributed lock or compare-and-swap/versioning in shared store |
| BFF | Concurrent browser requests need tokens | Lock per browser session/token family on the backend; session cookie holds no refresh token |
| Service/workload | Multiple workers refresh the same credential | Centralized credential manager or lock per workload identity; consider Client Credentials if refresh tokens are unneeded |

When using Client Credentials, workloads can usually request a new access token via client authentication instead of maintaining refresh tokens; avoid using refresh tokens for services out of convenience when grants and policies do not require them.

## 14. Safe logging and observability

To investigate refresh races, the system needs to know how many refreshes were started, which session version was used, and the outcome—without logging refresh tokens.

Information that may be logged:

- client alias, issuer alias, and client type;
- correlation ID and pseudonymized session reference;
- session version/generation before and after refresh;
- number of pending refreshes or requests coalesced into one refresh;
- normalized outcomes such as `success`, `invalid_grant`, `timeout`, `reuse_suspected`;
- processing duration, retry count, and handling instance.

Do not log access tokens, refresh tokens, complete token responses, session cookies, client secrets, or DPoP proofs containing correlatable data. Do not put high-cardinality session IDs or subjects into metric labels. Use random correlation IDs to link access-controlled logs/traces.

Useful metrics include:

- refresh success and failure rates by client class;
- number of concurrent refreshes coalesced into a single request;
- `invalid_grant` count after rotation;
- reuse detection events reported by the authorization server;
- sessions forced to reauthenticate after refresh failure;
- token endpoint latency and timeout counts;
- refresh responses arriving after session logout.

If `invalid_grant` spikes suddenly after a deployment, check token manager changes, multi-tab behavior, retry policies, clocks, and multi-instance rollout before assuming an attack. Keep incident response procedures ready if server-side logs show genuine reuse.

## 15. Testing race conditions and token families

Testing must simulate concurrency and mid-transaction failure points, not just sequential happy-path refreshes.

### Concurrent refresh tests

- Two requests in the same session read R0 and trigger refresh simultaneously.
- Multiple same-origin tabs detect access token expiration simultaneously.
- Two backend instances receive requests for the same session.
- A background worker refreshes concurrently with a user request.
- Verify only one token endpoint request is issued per generation.
- Confirm all waiting requests receive the new access token and never resubmit R0.

### Mid-step failure tests

- Token endpoint rotated the token, but the response was lost.
- Client receives the response but crashes before saving R1.
- New access token is saved while the new refresh token fails to save.
- Lock lease expires while the token endpoint request is still running.
- An older response arrives after a newer response and tries to overwrite the session store.
- Logout occurs while a refresh is in flight.
- Two refresh responses arrive out of order.

### Reuse detection tests

- Resubmit an old refresh token after receiving a new token.
- Reuse an old token from a different test client/device.
- Verify the authorization server enforces family revocation policy correctly.
- Verify the client stops retrying, clears stale credential state, and prompts reauthentication when needed.
- Verify existing access tokens are handled per defined TTL/revocation policy.

Run reuse tests strictly with test clients, test users, and test environments. Never replay production refresh tokens or use real accounts to verify mechanisms.

## 16. Concurrent refresh troubleshooting checklist

- [ ] Confirmed whether the authorization server enables refresh token rotation and reuse detection.
- [ ] Identified whether token families/grants are scoped per client, session, device, or another boundary in the deployment.
- [ ] Client allows at most one active refresh operation per session/token generation.
- [ ] Multiple tabs/processes/instances use an appropriate shared coordination mechanism.
- [ ] After acquiring a lock, the client re-reads the latest refresh token rather than using a stale copy.
- [ ] New access token and refresh token are persisted together via atomic/version-checked updates.
- [ ] Waiting requests use the new access token and do not re-trigger refreshes with the old token.
- [ ] Retries distinguish pre-send errors, transient failures, and unknown outcomes after timeouts.
- [ ] Never blindly retry the same refresh token after `invalid_grant` or reuse detection.
- [ ] Lost responses after rotation are handled properly; grace/recovery windows are used only when officially supported by the provider.
- [ ] Logout/revocation prevents late refresh responses from resurrecting ended sessions.
- [ ] Sender constraints, TTLs, secure storage, and client authentication are configured per client type.
- [ ] Logs/metrics use correlation IDs and normalized outcomes with no tokens or cookies.
- [ ] Tests cover two concurrent requests, multiple instances, lost responses, crashes, and logout races.

Refresh token rotation improves detection of duplicated tokens, while requiring clients to manage state sequentially and persist the latest token consistently. When multiple requests submit an older token concurrently, the server may treat it as replay and invalidate the token family. Single-flight execution, distributed coordination, atomic updates, and explicit timeout handling prevent the application itself from generating false reuse signals.
