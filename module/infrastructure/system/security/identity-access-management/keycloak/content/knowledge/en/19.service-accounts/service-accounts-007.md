# Managing Short-Lived Tokens and Handling Expiration

In machine-to-machine integrations, a service account typically obtains an access token from Keycloak and uses it to call APIs. Short-lived tokens limit the window in which a leaked token can be used, yet require workloads to know when to request a new token and handle expiration or rejection properly.

A solid token management mechanism balances three goals: never using expired tokens, not requesting a token for every request, and avoiding thundering-herd spikes when many processes refresh together. It must also distinguish token errors from insufficient permissions and avoid retrying unintended write operations.

This lesson focuses on service accounts using Client Credentials in Keycloak, independent of the workload's language or framework.

## 1. What Problem Does Token Lifetime Solve?

An access token is proof accepted by an API under conditions such as issuer, audience, lifetime, and permissions. With standard Bearer tokens, whoever holds the token can use it while it remains accepted.

Short lifetimes shrink the window of exposure for a leaked token while allowing permission changes to be reflected in new tokens more frequently. They do not prevent an attacker who already holds the client credentials from continuing to request new tokens.

Distinguish:

| Data | Purpose | Lifecycle |
|---|---|---|
| Client secret or private key | Proves workload identity to Keycloak | Managed and rotated per credential policy |
| Access token | Calls APIs within granted scope | Short-lived per token configuration |
| Refresh token if configured and supported | Requests new tokens via refresh mechanism | Has its own policy and is also sensitive data |

In standard Client Credentials, the workload requests a new access token via client authentication. Do not design around the assumption that the token response always contains a refresh token. If an environment enables a specialized refresh capability, check its version, configuration, protection, and separate lifecycle.

## 2. Reading Validity Timestamps Properly

The token response typically includes `expires_in`, for example:

```json
{
  "access_token": "<access-token>",
  "expires_in": 300,
  "token_type": "Bearer"
}
```

`expires_in` represents the lifetime in seconds in the response. The number 300 is illustrative only, not a fixed value for every Keycloak client.

If the access token is a JWT, it may carry time claims:

| Claim | Meaning |
|---|---|
| `iat` | Issuance time |
| `exp` | Expiration time |
| `nbf` if present | Earliest time the token is accepted |

These claims use absolute timestamps per JWT conventions. The API must verify them along with the signature and other conditions per the configured trust mechanism.

### 2.1. Decoding a JWT Is Not Verifying a Token

The workload may read `exp` from a token it just received from a trusted endpoint to assist scheduling. Reading the payload does not turn that data into evidence for an authorization decision.

The resource server must still verify the token properly. Never accept an arbitrary external token string, read only `exp`, and treat it as an authorized token.

Nor should you assume every access token will always be a readable JWT. The caller's caching mechanism can rely on response metadata such as `expires_in`, paired with an appropriate contract and response validation.

### 2.2. Do Not Hardcode Actual Lifetimes

Lifetimes can be influenced by realm settings, client settings, and version capabilities. When settings change, already-issued tokens do not change their `exp`.

The workload should use the actual token response lifetime. If a response lacks required fields or returns an invalid lifetime, never default to caching the token indefinitely.

## 3. Distinguishing Renewal Time and Stop-Using Time

Waiting until the exact second of expiration to request a token creates an error-prone gap. Conversely, renewing too early adds unnecessary load.

Maintain two separate milestones:

```text
renew_at:
  Start attempting to request a new token.

safe_until:
  Stop using the old token after this safety cutoff.
```

The window between `renew_at` and `safe_until` absorbs brief token endpoint disruptions while still using the old token if it remains sufficiently valid and system policy allows it.

### 3.1. Use a Monotonic Clock for Local Scheduling

Wall-clock system time can jump during time synchronization. For computing durations inside a process, use a monotonic clock—one that measures elapsed time without calendar adjustments.

A conservative calculation records the timestamp immediately before sending the token request:

```text
t_send = monotonic time before the successful request
L = received expires_in
M = safety margin
R = lead time reserved for renewal
J = random jitter to spread renewals

safe_until = t_send + L - M
renew_at   = safe_until - R - J
```

Using the send timestamp avoids adding the entire response latency to the duration the token is considered usable. Re-check upon receiving the response: if the token lacks sufficient remaining safe time, do not cache it as a long-lived usable token.

This is a caller-side model, not Keycloak's internal formula. When comparing with `exp`, convert carefully between absolute time and monotonic time while accounting for clock skew.

### 3.2. Renewal Schedule Example

Suppose:

```text
L = 300 seconds
M = 15 seconds
R = 30 seconds
J = 10 seconds for this issuance
```

Then:

```text
safe_until = t_send + 285 seconds
renew_at   = t_send + 245 seconds
```

The workload starts renewing 40 seconds before the stop-using cutoff in this cycle. If requesting a new token fails temporarily, it can continue using the old token only within the remaining safe window and per chosen policy.

Choose numbers based on token endpoint latency, clock skew, request deadlines, and system SLAs. Do not apply a fixed percentage across all lifetimes, especially when tokens are very short.

### 3.3. Do Not Treat API Clock Skew as Extra Usage Time

An API may allow a clock-skew leeway during token verification. Callers should not try to keep using tokens past `exp` by relying on that leeway.

Time synchronization across Keycloak, workloads, and APIs remains essential. Significant clock drift can trigger errors across `exp`, `nbf`, and time-bounded client assertion authentication.

## 4. Caching Access Tokens in the Right Context

If every API request fetches a new token, the workload increases load and creates direct dependency on the token endpoint even when the previous token is still valid. An in-memory token cache is usually sufficient for many machine-to-machine applications.

The cache key must distinguish contexts affecting the token, for example:

```text
Issuer / realm
+ Client ID
+ Requested scope set
+ Target resource or audience per integration mechanism
+ Tenant context if it affects token issuance
+ Token-binding key identity if that mechanism is used
```

Do not take a token obtained for `billing-api` and reuse it for `inventory-api` merely because they share a client or realm. Do not substitute a higher-privilege token for a lower-privilege token as an off-policy cache optimization.

### 4.1. Normalizing Scope Sets to Avoid Redundant Cache Entries

If the contract treats scopes as a set of values, requests:

```text
scope=billing-read billing-export
scope=billing-export billing-read
```

can share one normalized cache key by deduplicating and sorting. Do not alter scope names themselves or merge contexts with different permission semantics.

### 4.2. Protecting Tokens in Cache

A token cache holds credentials usable for API access. Restrict memory read permissions, avoid writing tokens to logs, and never dump them to disk merely for troubleshooting convenience.

If a distributed cache is needed, also evaluate access controls, encryption, lifecycle, synchronization failures, and boundaries between workloads. Sharing tokens across components without a shared trust boundary can defeat machine identity separation.

A centralized cluster-wide token cache is not always required. Each process can hold its own token if load and security models allow, combined with jitter to stagger renewal times.

## 5. Single-Flight: One Refresh for Many Concurrent Requests

When many requests simultaneously see that a token needs renewal, having each request call Keycloak can cause a sharp request spike. Single-flight lets concurrent requests for the same context share one in-progress token fetch.

```mermaid
flowchart TD
    A[Multiple requests need the same token type] --> B{Is token still sufficiently valid?}
    B -->|Yes and before renew_at| C[Use current token]
    B -->|Needs new token| D{Is a refresh already running?}
    D -->|Yes| E[Wait for result up to deadline]
    D -->|No| F[One caller performs token request]
    F --> G[Atomically update cache]
    G --> H[Callers use new token]
```

A general algorithm could be:

```text
get_token(context, minimum_remaining_time):
  read current token

  if token has enough safe time and not past renew_at:
    return token

  join or start single-flight for context

  leader:
    request new token with bounded deadline and retry
    validate response and remaining usable time
    if valid:
      atomically replace cache with new token
    if transient error:
      use old token only if still within safe time
      and policy permits
    if no suitable token remains:
      return controlled error

  waiters:
    receive result or hit individual deadline
```

This is pseudocode to explain responsibilities, not a drop-in library.

### 5.1. Never Let One Slow Request Block Everything Indefinitely

The token request must have a timeout, and waiters must have deadlines. Locks or single-flight state must be released on errors, cancellations, or invalid responses.

A single waiter timing out should not necessarily cancel an in-flight token fetch serving other requests. Design this behavior explicitly around the application's concurrency model.

### 5.2. Distributing Load Across Instances

In-process single-flight does not stop 100 instances from refreshing together. Jitter staggers timing; staggered startup and bounded retries also dampen load waves.

Do not globally inflate token lifetimes just to mask a renewal coordination bug. First measure actual token issuance rates and investigate why renewals happen too often.

## 6. Handling Errors at the Token Endpoint

Not every error should be retried.

| Error Type | Handling Guidance |
|---|---|
| Timeout or transient network error | Bounded retry within time budget and policy |
| Transient HTTP 5xx | Backoff with jitter; avoid tight retry loops |
| HTTP 429 | Honor rate-limit signals and `Retry-After` when applicable |
| `invalid_client` | Check credentials, client authentication method, and client status |
| Disallowed grant or scope | Fix configuration or request; do not retry endlessly with identical data |
| Response missing or invalid required fields | Do not cache as success; alert and fail cleanly |
| Invalid TLS or hostname | Reject; fix trust configuration, never disable verification to proceed |

Backoff must have an overall time cap. If a job has a tight deadline remaining, do not keep retrying past its deadline and pile up queued work.

### 6.1. Can the Old Token Still Be Used When Renewal Fails?

Yes, if the token remains sufficiently valid, the API still accepts it, and system policy allows it. Token endpoint downtime does not automatically expire existing tokens immediately.

However, do not extend `safe_until` merely because obtaining a new token failed. Once past the safety cutoff, the workload must wait cleanly, defer tasks, or fail as designed.

For errors indicating credential revocation or a security incident, policy may require halting rather than continuing with the old token. Distinguish that scenario from a brief network timeout.

### 6.2. Do Not Fail Over to a Broader-Privilege Credential to Fix Errors

If `report-reader` fails to obtain a token, automatically failing over to another administrative client can turn an availability issue into a privilege boundary breach. Any fallback identity, if truly needed, must have its own designed purpose, permissions, and workflow.

## 7. Handling 401 or 403 Responses from the API

Callers need to understand the API's error contract rather than relying on one status code for all cases.

| Response | Possibility | Should It Automatically Request a New Token? |
|---|---|---|
| 401 with invalid or expired token signal | Stale, revoked, or rejected token | May attempt one refresh if appropriate |
| 401 due to wrong issuer or audience | Request used wrong token context | Fix configuration; re-requesting the same token rarely helps |
| 403 or `insufficient_scope` per contract | Identity lacks sufficient permission | Do not loop refreshing to hunt for permissions |
| 429 | API rate limiting | Apply API backoff policy; do not treat as expiration |
| 5xx or timeout | Service or network error | Retry per operation semantics; do not assume token is the cause |

APIs should return sufficiently consistent metadata, such as an appropriate `WWW-Authenticate` header when applying Bearer authentication. Even so, callers must cap retry counts to prevent infinite loops under misconfiguration.

### 7.1. Bounded 401 Handling Pattern

One approach:

1. Record which token was used for the failed request via a safe internal reference.
2. Invalidate the cache only if the current entry is still that exact token.
3. Join single-flight to obtain a new token if the error warrants it.
4. Resend the request only if the operation can be safely retried.
5. If it still fails, stop and classify the error instead of looping indefinitely.

Step 2 prevents a race condition: request A receives a late 401 from the old token while request B has already updated the cache with a new token. If A clears the cache unconditionally, it evicts the fresh token and triggers redundant token requests.

### 7.2. Do Not Invalidate Cache by Logging and Comparing Raw Tokens

Use an entry object reference, cache version number, or an internal correlation identifier. If using a token-derived value for observability, evaluate sensitivity and leakage risk; never log full tokens.

## 8. Retrying API Requests Must Account for Idempotency

Obtaining a new token and resending an API request are two separate actions. A write request might already have succeeded while the response was lost, or an error might originate downstream in ways the caller cannot predict.

Therefore, never automatically resend every request simply because a fresh token was acquired.

| Operation | What Must Be Decided |
|---|---|
| Reading data | Can be retried per contract and deadline |
| Creating invoices, payments, or orders | Requires duplicate-prevention mechanisms such as an API-supported idempotency key |
| Multipart upload | Must know which parts were acknowledged and how to resume |
| Conditional update | Requires appropriate version or concurrency preconditions |

When using an idempotency key, keep the same key for the same business action on retry. A new access token does not mean creating a new business action.

### 8.1. Do Not Mechanically Require Tokens to Outlive Entire Jobs

A job may run for hours yet only use tokens when sending individual API requests. It can obtain fresh tokens between requests without needing a multi-hour token.

For long requests or streams, understand whether the API checks the token only on request arrival or re-evaluates it during processing. Choose `minimum_remaining_time` based on that contract, pre-send queue delay, and related deadlines; do not assume every API aborts processing on the exact second a token expires.

## 9. Choosing Token Lifetimes by Risk and Operability

Tokens that are too long widen exposure when leaked or when permissions change. Tokens that are too short increase issuance frequency and make systems more sensitive to authorization server hiccups.

Consider:

- Sensitivity of the API and permissions inside the token.
- Desired response time when permissions must be revoked.
- Number of workloads and API call rates.
- Client token caching and renewal capabilities.
- Stability and capacity of the token endpoint.
- Runtime status or permission checks at the resource server.

There is no single optimal lifetime for every service account. After choosing one, measure token issuances per second, error rates, and the window in which old permissions can remain usable.

### 9.1. Expiration and Revocation Are Two Different Things

Expiration is a time limit built into the token or related check mechanism. Revocation requires that a token or session stop being accepted prior to that time per system capabilities.

Changing a secret, disabling a client, or removing roles typically affects new token issuance and corresponding checks. An API verifying JWTs locally may keep accepting an old unexpired access token unless supplemental mechanisms exist.

Thus, revocation SLAs shorter than token lifetimes must be met through proper enforcement-point design, not merely by editing client configuration and waiting for workloads to renew.

## 10. Rotating Credentials While Token Caches Are Active

When credentials change, cached tokens and new-token credentials have separate lifecycles. A workload may keep calling APIs using an old token while still unable to fetch new tokens with the new credential.

Rotation testing must confirm:

1. All instances receive the new credential.
2. Client authentication with the new credential works.
3. The renewal mechanism does not keep using improperly cached stale credential data.
4. Old credentials are rejected after the planned transition period.
5. Token caches are handled in line with the change objective, especially if triggered by secret exposure.

If authentication or token binding depends on a specific key, the token cache must distinguish key contexts and proof of possession properly. Never reuse a token bound to a key the workload can no longer prove possession of.

## 11. Observing the Token Management System

Useful metrics include:

| Group | What to Track |
|---|---|
| Token issuance | Request rate, latency, and errors by category |
| Cache | Token reuse rate, refresh count, and single-flight wait duration |
| Timing | Remaining safe time at API send, clock skew if measurable |
| API | 401s, 403s, and requests retried after refresh |
| Stability | Retry count, token endpoint rate limiting, and deferred tasks |
| Credentials | Post-rotation errors, `invalid_client`, and un-updated instances |

Limit metric label cardinality to avoid metric explosion. Never put raw tokens, secrets, or per-token unique values in labels.

High token request rates may stem from inconsistent cache keys, missing single-flight, mistaken eviction on 401, or creating a new token-manager client on every API request. Do not just scale up Keycloak capacity before understanding the cause.

## 12. Timing and Concurrency Test Matrix

| Scenario | What Must Be Proven |
|---|---|
| Newly received token | Cached under right context and used before safety cutoff |
| Approaching `renew_at` | One refresh serves concurrent requests in the same context |
| Slow token endpoint | Timeout enforced; waiters do not hang indefinitely |
| Refresh fails while old token is still safe | Behavior matches chosen policy |
| Past `safe_until` with no new token | Stops using old token |
| Many instances start simultaneously | Does not create a token request surge beyond designed capacity |
| Two tokens for two different scope sets | Tokens are never mixed across permissions |
| Late 401 from old token | Does not evict a newly updated token |
| 403 due to insufficient permission | Does not trigger token-request or retry loops |
| Response missing `expires_in` when contract requires it | Does not cache indefinitely |
| Wall clock adjusted | Local schedule unaffected thanks to monotonic clock |
| Credentials just rotated | New token fetched with the right credentials |
| Write request retried | Does not produce duplicate business side effects outside contract |

Timing tests can use controllable clocks in test environments to exercise near-expiry boundaries without waiting long durations. Never alter system clocks on shared hosts or production environments just to expire tokens faster.

Run a real integration test against Keycloak and the API as well to verify that libraries, responses, clock skew, and deployment configuration behave like the model.

## 13. Practical Scenario

A system had 80 data-processing instances, each requesting a new token for every API call. As traffic grew, the token endpoint became a bottleneck. The team added caching, yet all instances refreshed at the same moment, causing periodic load spikes.

They switched to caching by issuer, client, and scope set, using monotonic timestamps with a safety margin. Each process applied single-flight; renewal times were spread out using jitter.

In testing, a request received a late 401 from an old token after the cache already held a new token. The team updated eviction logic to remove entries only when matching the failed token, preventing accidental eviction of the fresh token.

They also separated 403 handling from expiration errors. For writes, requests were retried only when the API provided verified duplicate prevention. During brief Keycloak outages, still-safe tokens continued serving per policy; once safe time expired, jobs backed off cleanly rather than sending expired tokens.

As a result, tokens remained short-lived while usage stabilized, issuance load dropped, and failure modes became strictly bounded.

## 14. Completion Criteria

A production-ready short-lived token management mechanism needs:

- Validity durations handled properly per token response and contract.
- Separation between renewal start time and old-token stop-using time.
- Cache keys accurately reflecting issuer, client, scopes, and relevant resource context.
- Single-flight, jitter, timeouts, and bounded retries.
- Distinct handling of 401 versus insufficient permissions or service failures.
- Safe cache invalidation under concurrent updates.
- Write retries honoring the API's idempotency mechanism.
- Clear policy when the token endpoint is unavailable and old tokens pass safe lifetime.
- Tested credential rotation, clock skew, and permission revocation windows.
- Observability without leaking credentials or tokens.

Good lifetime management allows workloads to use the right permissions at the right time without turning every API call into a direct dependency on Keycloak. Security comes from both short lifetimes and how tokens are issued, stored, renewed, and retired.
