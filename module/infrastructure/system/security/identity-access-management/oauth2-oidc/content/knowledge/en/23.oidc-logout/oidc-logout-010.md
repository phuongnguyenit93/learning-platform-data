# Handling Retries, Duplicate Events, and Already-Invalidated Sessions

OpenID Connect logout can span multiple components: the relying party (RP) application, the OpenID Provider (OP), the browser, APIs, and session stores. A logout request may be retried upon network timeouts, a logout notification may arrive multiple times, or a session may have already been deleted before the event arrives. If every receipt triggers a fresh mutation, the system can cause cascading failures, accidentally delete a different session, or report inconsistent logout states.

A secure design must treat logout as a repeatable operation. The same request must converge the system to the same final state: sessions within the logout scope become inactive, related tokens and caches are handled per policy, while new sessions or other users' sessions remain protected. Retries, deduplication, and session scoping must be designed together.

## 1. Logout Flows That Can Generate Retries

OIDC has several logout mechanisms. Each has its own transport path and failure characteristics, so a single retry rule cannot fit them all.

### 1.1. RP-Initiated Logout

RP-Initiated Logout allows an application to redirect the browser to the OP's logout endpoint, typically published in metadata under `end_session_endpoint`. The RP can send `id_token_hint`, a registered `post_logout_redirect_uri`, and `state` to correlate the response with the initial request.

Example flow:

1. User chooses to log out in the application.
2. RP ends or marks the local session as logging out.
3. RP redirects the browser to `end_session_endpoint` with appropriate parameters.
4. OP processes the user's login session.
5. OP may redirect the browser back to the registered `post_logout_redirect_uri`.
6. RP verifies `state` if returned and finalizes the logout UI.

This is a browser redirect flow. If the browser closes the tab, loses connectivity, or the user does not return to the RP, the RP may never receive a completion signal. Absence of a redirect should not be treated as proof that the OP did not process the logout. When retrying, the RP must create a new logout transaction with a fresh `state` and still validate the redirect URI against configuration. Resending an old URL does not guarantee the browser or OP will reprocess the same state.

### 1.2. Back-Channel Logout

Back-Channel Logout allows the OP to send a logout token directly to the RP's back-channel logout URI via HTTP POST. The browser is not on the path between the two servers, making this mechanism suitable for notifying the application of logout even when the user does not have an RP page open.

A logout token is a signed JWT. The RP must verify issuer, audience, signature, issued-at time, `jti` identifier, and a properly formatted `events` claim. The token must contain at least one of `sid` or `sub`, and must not contain `nonce`. If `sid` is present, the RP uses the OP session identifier to locate the corresponding session. If only `sub` is present, the event applies to the subject's sessions per Back-Channel Logout rules.

The `events` claim must contain event type `http://schemas.openid.net/event/backchannel-logout` with an empty JSON object value. Abbreviated payload example:

```json
{
  "iss": "https://identity.example",
  "aud": "web-client",
  "iat": 1796407500,
  "jti": "logout-event-789",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  },
  "sid": "op-session-123"
}
```

This is an illustrative payload; production tokens must be signed and may include additional claims permitted by the specification. The RP verifies the signature using the trusted issuer's key before using `sid` or `sub` to mutate session state.

The OP may not know whether the RP processed the event if the request times out after the RP committed its change. Retries can generate duplicate events. The protocol does not prescribe a universal retry schedule for all deployments; the OP and RP must establish clear operational policies where the RP handles duplicates safely.

### 1.3. Front-Channel Logout

Front-Channel Logout uses the browser to notify RPs of logout, typically via iframes. Browsers may block third-party cookies, fail to load iframes, close pages, or enforce privacy restrictions. Consequently, an RP may miss the notification even though the OP ended its session.

Front-channel notification is not a durable event queue. RPs should process notifications idempotently and never rely on a single iframe load to prove all sessions were deleted. For more reliable logout synchronization, consider Back-Channel Logout and server-side session status checks.

## 2. Determining Session Scope Before Processing

A system can involve multiple types of identifiers:

- `sub`: subject identifier at the issuer.
- `sid`: login session identifier at the OP, if provided.
- Internal session ID: session identifier created by the RP and stored in the session store.
- Client ID: identifier of the application registered with the OP.
- `jti`: unique identifier of the logout token, used to identify the event and prevent replay.

These identifiers must not be treated as interchangeable. `sub` generally persists across many sessions; `sid` binds to one OP session; the internal session ID is managed by the RP; and `jti` identifies a specific logout token.

When receiving a Back-Channel Logout Token:

- If the token contains `sid`, the RP locates and terminates local sessions bound to the issuer and `sid` pair within the respective client scope.
- If the token contains only `sub`, the RP applies its logout policy to that subject's sessions at the RP.
- If the token contains both `sid` and `sub`, the RP can use `sid` to identify the session and check subject consistency.
- If no matching session is found, the RP can still treat the event as a no-op; never create a new session or guess another session to delete.

Partition session keys by issuer and client. For example, a lookup key can be based on `(iss, client_id, sid)`. This prevents session collisions across multiple OPs or multiple clients sharing a data store.

If an event contains only `sub`, the scope is typically broader: existing sessions of that subject at the RP may need to terminate. If the product allows users to log back in immediately while a delayed old logout event is in transit, define clearly how to distinguish old sessions from new ones. Store session creation timestamps and logout event timestamps, or use session generations so an older event does not apply to a session created after that event. This mechanism must align with the logout semantics the RP committed to.

## 3. Idempotency: Processing the Same Event Multiple Times

Idempotency means executing the same operation once or many times leaves the system in the same final state. This is essential because HTTP requests can be retried and distributed systems cannot always tell whether a prior request failed or only lost its response.

With Back-Channel Logout, the RP can record processed `jti` values per issuer:

`dedup_key = (iss, jti)`

The processing sequence should be:

1. Verify the signature and all mandatory claims of the logout token.
2. Check `iss`, `aud`, `iat`, `jti`, `events`, and the presence of `sid` or `sub`.
3. Verify the token does not contain `nonce` and enforce time bounds per policy.
4. Create or inspect the event intake record by `(iss, jti)`.
5. Terminate sessions within the `sid` or `sub` scope.
6. Clear or invalidate session caches, refresh state, and related data per design.
7. Mark the event completed and return a success response.

Pseudocode example:

```text
handleBackChannelLogout(request):
    logoutToken = parseForm(request).logout_token
    claims = validateLogoutToken(logoutToken)

    key = (claims.iss, claims.jti)

    transaction:
        if inbox.contains(key) and inbox[key].status == "DONE":
            return SUCCESS_DUPLICATE

        inbox.insertOrLock(key, status="PROCESSING")

        if claims.sid exists:
            revokeSessionsByIssuerClientSid(
                claims.iss, configuredClientId, claims.sid
            )
        else:
            revokeSubjectSessions(
                claims.iss, configuredClientId, claims.sub
            )

        invalidateRelatedCaches(claims)
        inbox.markDone(key)

    return HTTP_200
```

This pseudocode illustrates the principle. In real systems, recording the inbox entry, mutating session state, and emitting invalidation commands must be designed so there is no "processed" state while the session remains active. If all data stores cannot be updated in a single transaction, use an inbox/outbox pattern, internal retries, and idempotent updates.

### 3.1. Do Not Rely Solely on `jti`

`jti` detects redelivery of the exact same logout token. However, the same business logout action might occasionally be represented by a new token with a different `jti`. Therefore, idempotency of session termination must also be guaranteed at the session layer.

For instance, two distinct logout tokens both request terminating one `sid`. The first deletes the session. The second finds no session. The second must still be treated as having achieved the goal, rather than returning an error that forces the OP to keep retrying indefinitely.

Two layers of protection can be used:

- Deduplicate by `(iss, jti)` to avoid reprocessing the exact same message.
- Perform idempotent session termination by `(iss, client_id, sid)` or subject scope to handle different messages leading to the same logout state.

Never use `jti` alone as a global key because different issuers can generate identical values. Never use `sub` alone as an event key because a single user can have multiple independent logouts.

## 4. Retries on the Event Sender Side

The OP sends back-channel notifications over HTTP. Upon encountering timeouts, connection resets, or transient errors, the OP does not know whether the RP finished processing. The retry policy must balance delivery assurance against load on the RP.

An operational policy may include:

- Retry on connection errors or transient error responses such as 5xx.
- Honor `Retry-After` if the infrastructure or integration contract uses this header.
- Use exponential backoff with jitter so retries do not spike simultaneously.
- Enforce maximum retry counts and total retry duration.
- Preserve the same event identifier so the RP can recognize redeliveries.
- Route events exceeding limits to a dead-letter queue or manual handling workflow with alerting.
- Log delivery outcomes without logging raw logout tokens.

Illustrative retry schedule: 2 seconds, 5 seconds, 15 seconds, 45 seconds, then move to a dead-letter/pending queue. This is a reference configuration only, not a mandatory OIDC schedule. Actual timings should reflect timeouts, RP load, logout requirements, and operational policies.

If the OP mints a fresh logout token with a new `jti` on every retry, the RP may not recognize it as the same event. When possible, resend the same signed token within the RP's acceptance window. If the system must issue a new token, maintain a stable event identifier at the transport layer or rely on idempotent session operations to avoid side effects. Never extend token lifetimes solely for retries without clear verification policies.

## 5. Retries on the RP Side When Processing Events

The RP can also hit internal errors after receiving a request: temporarily unreachable session store, unresponsive cache, transaction deadlock, or internal event-bus failure.

The RP should classify errors:

| Scenario | Appropriate Handling |
|---|---|
| Logout token has invalid signature or invalid claims | Reject request; do not modify sessions |
| Untrusted issuer or audience | Reject request and record a security event safely |
| Valid event, session already invalidated | Treat as a successful no-op |
| Valid event, session store temporarily failing | Do not mark complete; return transient error so sender can retry |
| Cache error, but session store updated | Record pending invalidation job to retry; ensure session is no longer considered active |
| Event already processed and dedup record still valid | Do not repeat side effects; return success |
| Valid payload, but no session found | Do not create a session; record no-op metric and return success per policy |

Never return HTTP 200 before core security state changes are durably persisted. If the RP returns success and then starts an unpersisted background task, the event can be lost without the sender knowing to retry.

If the session store updated but cache invalidation failed, the RP may return success once a durable invalidation task is saved in an outbox. Caches must verify against session state or use short TTLs to avoid serving invalidated sessions. Design must ensure cache errors never revert a revoked session back to active.

## 6. Handling Sessions Already Invalidated Before Event Arrival

This is normal in distributed systems. A user may log out at the RP first, the OP may have already deleted the session, or another logout event may have ended the same session. Afterward, the Back-Channel Logout Token arrives at the RP.

Example:

1. User logs out of the application at 10:00.
2. RP deletes internal session and clears session cookie.
3. OP sends Back-Channel Logout Token at 10:02.
4. RP looks up by `sid` and finds no session.
5. RP records the event as processed or logs a no-op result and returns success.

Not finding a session does not mean the event is invalid. The session may have been deleted, expired, or ended by a prior logout. For a valid logout token, the RP can treat the desired state as already achieved: no active sessions remain within the event's scope.

Principles to uphold:

- Never recreate a session just because a logout event arrived.
- Never delete all sessions of the subject when the token specifies a `sid`.
- Never treat a nonexistent session as an infinite-retry error.
- Still record processed `jti` for the duration required for replay protection.
- Emit metrics for no-op cases to distinguish them from events that actually changed state.
- Do not disclose session lists or unnecessary user info to the sender.

If the event contains only `sub`, the logout scope is broader. The RP must apply the exact rules for the subject's and client's sessions. When using `iat` timestamps to handle delayed events, define how they compare against session creation times and clock differences across systems; never invent ad-hoc rules that might mistakenly delete valid sessions.

## 7. Preventing Race Conditions and Out-of-Order Events

Multiple messages may arrive concurrently. For example, the user logs out at the RP while the OP sends a back-channel notification; two workers simultaneously locate and delete one session. Or an old event arrives after the user already logged back in.

To prevent races:

- Use one-way state transitions: `ACTIVE -> REVOKED`, never a toggle operation.
- Use transactions, compare-and-set, or locking by session key when mutating state.
- Bind sessions to `sid` and issuer so old events affect only the matching session.
- Record timestamps or state versions to handle delayed events per policy.
- Ensure caches and session stores cannot overwrite `REVOKED` state with a stale `ACTIVE` copy.
- When creating a new session, generate a new session ID and session generation; never reuse invalidated session identifiers.

A simple state model:

```text
ACTIVE
  |
  | local logout / back-channel logout
  v
REVOKED
  |
  | cleanup retention policy
  v
EXPIRED_RECORD
```

A session transitioned to `REVOKED` must never revert to `ACTIVE` due to duplicate events or stale sync jobs. If the user logs back in, the RP creates a new session with a new identifier. The new session's state is independent of the revoked session record.

For `sub`-based logout, if the business requirement is to invalidate all sessions existing at the time of the event, a subject-level generation or logout watermark can be used. Upon receiving the event, the RP increments the generation or records the watermark timestamp; sessions older than that mark are rejected. When creating a session, the RP records the current generation. This approach must be designed carefully so it does not accidentally block a brand-new login session issued by the OP after the logout event.

## 8. Retaining Anti-Replay Records and Retention Windows

The dedup store must retain `(iss, jti)` long enough to detect valid redeliveries. Retention time must account for token lifetime, OP retry window, queue delay, and clock skew. If dedup records are purged too early, an old logout token could be reprocessed after the record disappears.

Do not retain records indefinitely. Set a TTL on dedup records longer than the logout token acceptance window and maximum retry window, then purge via background jobs. If the logout token has `exp`, reject it after expiration plus configured leeway. If `exp` is absent, the RP must bound staleness using `iat` per published policy while accounting for clock skew.

Dedup records need only minimal data:

- Issuer.
- `jti`.
- Client or endpoint receiving the event.
- Receipt timestamp and processing status.
- Correlation ID or general outcome.

There is no need to keep raw logout tokens after verification. If operational evidence is required, store controlled hashes or metadata in compliance with data protection policies.

## 9. Inbox/Outbox Design to Avoid Losing Events

A common bug is marking an event processed before session changes commit. If the process crashes between those two steps, subsequent retries see the dedup record and skip the event while the session remains active.

This can be solved with the inbox pattern:

1. Verify the logout token.
2. Within a transaction, write an inbox record for `(iss, jti)` with status `RECEIVED`.
3. Worker picks up incomplete events.
4. Worker updates sessions to `REVOKED` idempotently.
5. Worker writes outbox events for caches or auxiliary services to process.
6. After core state commits, mark inbox `DONE`.
7. Outbox dispatcher retries any pending invalidations.

If the session store and inbox share a database, session mutations and `DONE` status can commit in the same transaction. If they reside in separate systems, intermediate states, retries, and reconciliation are needed. Never assume distributed transactions automatically span all data stores.

For the back-channel endpoint, there are two common options:

- Synchronous handling: return HTTP 200 only after sessions are marked revoked and required tasks are durably saved.
- Durable intake then background processing: return HTTP 200 once the inbox/outbox commit succeeds; workers execute and retry internally.

Both require idempotency. The second option reduces response latency, though it requires durable queues, backlog monitoring, and dead-letter handling.

## 10. Security During Retries and Logging

A logout token is a signed JWT, yet it can still contain subject and session identifiers. It is not data that should be logged verbatim. During retries, avoid storing tokens in unencrypted queues, URLs, traces, or error messages.

Required safeguards:

- Verify signatures using trusted keys and check `iss`, `aud`, `iat`, `jti`, `events`, and `sid`/`sub` per spec.
- Reject logout tokens containing `nonce`.
- Use an algorithm allowlist and check JWT type per profile.
- Deduplicate by issuer and `jti`, while also enforcing idempotency at the session layer.
- Limit request size, event intake rate, and retry counts.
- Use TLS for the back-channel endpoint and protect the endpoint from unauthorized access per deployment design.
- Never return details revealing whether a subject or session exists.
- Log correlation ID, configured issuer, client, outcome, and latency; never log tokens.
- Protect inbox/outbox and dedup stores from unauthorized modification.

Never allow a valid logout token from issuer A to delete sessions of issuer B. Always bind session keys to issuer, client, and session identifier. If one OP serves multiple RPs or tenants, partition data cleanly per configuration.

## 11. Example of Duplicate Event Handling

Suppose the OP sends a logout token with `iss=issuer-A`, `aud=client-web`, `jti=evt-789`, and `sid=sid-123`. On first receipt, the RP verifies the token, locates the session, and transitions its status to `REVOKED`. The RP stores `(issuer-A, evt-789)` in the dedup store and returns HTTP 200.

Because the response is dropped on the network, the OP resends the same token. The RP verifies the token, finds the `DONE` dedup record, and returns HTTP 200 without repeating side effects. If the dedup record did not yet exist because the session was already cleared by local logout, the session revocation operation returns "already terminated"; the RP still records the event and returns success.

If the RP encounters a database error before committing on the first attempt, it does not write `DONE` and returns a transient error. The OP can retry. Next time, the RP executes the full operation again. If a failure occurs after the session is `REVOKED` but before cache invalidation finishes, the outbox retains the pending work and workers retry; the session store remains the authoritative source of truth so the invalidated session is not accepted.

## 12. Testing and Observability

Test both normal event ordering and failure scenarios:

- Send the exact same logout token multiple times; verify the session transitions state once and all duplicates are handled safely.
- Send two logout tokens with different `jti` values but the same `sid`; verify session termination remains idempotent.
- Destroy the local session before the back-channel event arrives; verify a valid event becomes a successful no-op.
- Send an event with only `sub`; verify proper scoping to that subject's and client's sessions.
- Send a token containing a `sid` from another issuer; verify sessions of the wrong issuer are untouched.
- Drop the response after RP commit; verify retries do not repeat side effects.
- Simulate session store failure before commit; verify RP does not return success and sender can retry.
- Simulate cache failure after session is revoked; verify outbox retries and cache does not resurrect the session.
- Send an old event after the user logs back in; verify the new session is handled per chosen `sid`/generation rules.
- Send two concurrent events for the same session; verify transactions or compare-and-set handle them cleanly.
- Send logout tokens with invalid signature, issuer, audience, events, missing `sid`/`sub`, or containing `nonce`; verify rejection.
- Stop and restart the consumer; verify inbox/outbox resumes processing without losing events.

Track received logout notifications, duplicate events, session-not-found events, token verification errors, retry counts, backlog age, latency from OP send to session termination, and outbox completion rates. Alert when backlogs grow, retries exceed thresholds, or valid events fail to apply within target SLOs.

## 13. Key Principles to Remember

- Browser-based logout and Back-Channel Logout have different failure characteristics; define retry policies per flow.
- Back-Channel Logout Tokens must be fully verified before mutating sessions.
- Use `(iss, jti)` to deduplicate messages and `sid` or `sub` to determine session scope.
- The same logout event can arrive multiple times; session termination must be idempotent.
- An already-invalidated session is a successful no-op when receiving a valid event; never recreate sessions or retry infinitely.
- Never return success before core changes are durably persisted or safely recorded in inbox/outbox.
- Use one-way states, transactions, or compare-and-set to handle race conditions and out-of-order events.
- Retain dedup records long enough for replay protection within the acceptance window, then purge per policy.
- Retry with backoff, jitter, limits, and monitoring; never log logout tokens or credentials.
- Measure the time from event dispatch until each RP actually stops accepting the session.

A reliable logout system must maintain the same security state even when messages are redelivered, responses are dropped, workers restart, or sessions were already terminated before the event arrived.
