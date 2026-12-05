# Returning No Expired Sessions on Read and Handling Missing Identifiers

A custom Spring Session repository must clearly distinguish valid session data, expired sessions, and nonexistent session identifiers. Under Spring Session's contract, finding a session by ID returns the session when a valid session is found; if the ID has no record or the session has expired, the result is no session (typically `null`). These two cases look the same to a request trying to restore a session, but they can differ for diagnostics and data cleanup.

A proper repository must not return an expired session object merely because its record still exists in Redis or the database. TTL/cleanup can run late, a key can linger briefly, or a deleted identifier can still be sent by a client. Therefore, expiration checks must be performed on the read path rather than relying solely on background cleanup tasks. At the same time, datastore connectivity errors must be distinguished from a not-found result; turning an infrastructure failure into `null` can make the application treat users as logged out and create new sessions without realizing the session store is failing.

## 1. SessionRepository Contract When Finding by ID

Spring Session defines the repository contract with these basic operations:

- Create a new session.
- Save a modified session.
- Find a session by ID.
- Delete a session by ID.

In the `SessionRepository` API, the lookup-by-ID method returns the session if the repository finds a valid session, and returns `null` if not found. Custom repositories must follow those semantics. Do not throw a business exception just because a client sends a session ID that no longer exists; that is normal during the HTTP lifecycle.

One way to summarize it:

| State in Store | findById Result |
| --- | --- |
| Valid ID, session not expired | Return the session |
| No record for ID | Return null |
| Record still exists, but session expired | Return null |
| Record corrupt or cannot be deserialized | Report data/infrastructure error per policy; do not fake a valid session |
| Redis/database unreachable | Throw or propagate repository error; do not treat as normal cache miss |

This distinction matters to `SessionRepositoryFilter`. The filter uses the repository to restore `HttpSession` from the request's session ID. If the repository returns `null`, the request proceeds as having no prior session; when the application calls `getSession()`, a new session can be created. If the repository returns an expired session, the filter could restore authentication state or attributes that ought to have been revoked.

## 2. Session ID Is an Opaque Identifier

Session IDs are normally sent in cookies and act as bearer credentials. Clients can send stale IDs, tampered IDs, revoked IDs, or invalid strings. The repository should never assume an ID comes from a trusted client.

Principles:

- Treat the ID as an opaque string; do not infer user IDs, roles, or business data from its contents.
- Validate format/maximum length if the backend requires input bounds.
- Use parameterized SQL when IDs are used in JDBC queries.
- Never concatenate IDs directly into file paths or datastore statements.
- Never log full session IDs; use correlation IDs or safe fingerprints if investigation is needed.
- Do not return detailed reasons to clients to avoid creating an oracle for probing sessions.

Malformed IDs and well-formed but nonexistent IDs should both be safely treated as no session at the HTTP layer. If you enforce rate limits or ID-probing detection, implement them in an appropriate security layer without turning ordinary misses into server errors.

## 3. Distinguishing Nonexistent from Expired

From the request's perspective, neither case can restore a session. However, the repository and observability systems may need to distinguish them:

- **Nonexistent:** never had a record, record was explicitly deleted, or invalid ID.
- **Expired:** record existed, but its idle timeout has elapsed.
- **Revoked:** record was deleted due to logout, admin action, or security event.
- **Indeterminate:** datastore failed, timed out, or payload was corrupt so the repository could not determine state.

Do not expose these reasons to the browser. Internal logs/metrics, however, can record counts per category to spot TTL, cleanup, or logout bugs. Avoid logging the session ID itself or sensitive attributes.

If a repository only uses automatic TTL and keeps no metadata indicating deletion cause, it may not be able to tell an expired ID apart from one that never existed. That does not violate the `findById` contract; what matters is that neither returns a session. Only add audit/tombstone tables if business or security investigations genuinely require them.

## 4. Determining Expiration Time

Session timeouts are typically idle timeouts. A session has a last accessed time and a maximum inactive interval. Expiration time can be computed using the formula:

~~~text
expiresAt = lastAccessedTime + maxInactiveInterval
expired   = now >= expiresAt
~~~

Spring Session's `Session` API provides access timestamps, inactive interval, and `isExpired()`. When a custom repository works with a compatible `Session` implementation, use `isExpired()` to match the implementation's semantics rather than inventing diverging rules across backends.

If the repository stores `expiresAt` separately, ensure it is calculated from the same time data and updated accurately when the session is accessed. Use `Instant`/UTC or a consistent time standard; avoid mixing local timezones between application nodes and the database. In multi-node systems, clock skew can make one node think a session is still valid while another considers it expired.

Boundary cases to test:

- At the exact expiration timestamp, the session must be treated as expired under the chosen rule.
- A timeout of 0 usually expires the session immediately; verify against the implementation/version in use.
- A negative timeout typically represents an unlimited idle timeout under `Session` API semantics; do not blindly pass it as a negative TTL to the datastore.
- When a session is validly touched, `lastAccessedTime` and `expiresAt` must be updated together.
- Changing a session's timeout must update the persisted expiration timestamp.

Do not rely solely on physical TTL if the datastore may delay purging keys/rows. Checking logical expiration at read time remains the final line of defense.

## 5. Logical Expiration vs. Physical Cleanup

Logical expiration and physical deletion are two distinct concerns:

- **Logical expiration:** once past expiration, the repository is no longer permitted to return the session to requests.
- **Physical cleanup:** expired data is deleted from Redis/database to reclaim memory and disk space.

Redis TTL can delete keys automatically upon expiry, yet the timing of memory eviction should not be used as the sole excuse to skip `isExpired()` checks. JDBC typically requires conditional queries or scheduled cleanup to delete stale rows; cleanup jobs run periodically, so expired rows still exist until the job runs.

A correct repository may return `null` for an expired session even while the record physically remains. Background cleanup is a storage optimization, not the sole guarantee preventing requests from reusing expired sessions.

## 6. Implementing findById Safely

A custom repository typically follows three steps when finding a session:

1. Validate input format and bounds.
2. Read the record from the store; if absent, return `null`.
3. Deserialize the session and check expiration; if expired, do not return it and optionally clean up the record safely.

Illustrative example, where `Store` and `StoredSession` are application-defined abstractions:

~~~java
@Override
public S findById(String id) {
    if (!isAcceptableSessionId(id)) {
        return null;
    }

    StoredSession stored = store.find(id);
    if (stored == null) {
        return null;
    }

    S session = deserialize(stored.payload());
    if (session.isExpired()) {
        store.deleteIfUnchanged(id, stored.version());
        return null;
    }

    return session;
}
~~~

This is an illustrative structure, not a class to copy verbatim into every project. `deleteIfUnchanged` is a compare-and-delete operation implemented by a custom store, not a standard `SessionRepository` method. If the backend lacks versioning, you can condition on `expiresAt`/`lastAccessedTime` or leave deletion to background cleanup; avoid blindly deleting a record that another request may have just refreshed.

The most important point is checking expiration before returning the session. Never return the session first and merely emit an expired event or wait for cleanup later.

## 7. Avoiding Races Between Reading an Expired Session and a Refresh Request

Suppose Request A reads a record that it sees is expired. Almost simultaneously, Request B may be refreshing a valid session from an operation accepted right before expiration, then saving the record. If A calls unconditional `delete(id)` after B writes the refreshed session, A can accidentally delete the freshly renewed session.

This is a race between expiration check and cleanup:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant D as Datastore
    A->>D: Read session record, version 7
    Note over A: A evaluates snapshot as expired
    B->>D: Save refreshed session, version 8
    B-->>D: Write succeeds
    A->>D: Unconditional delete by ID
    Note over D: May accidentally delete version 8
~~~

Ways to reduce this risk:

- Conditional delete matching the observed version/`updatedAt`/`expiresAt`.
- Use datastore transactions or compare-and-set.
- Use a conditional `DELETE` statement that only deletes rows still holding the observed expiry value.
- Do not delete synchronously inside `findById` if cleanup cannot be done safely; return `null` and let a cleanup job handle it.

With Redis, you can use a Lua script or suitable compare-and-delete operation to compare version/expiry and delete in one atomic step. With JDBC, use a `DELETE` statement conditioned on session ID and timestamp/version, or transactions/locking as needed. Never assume separate `GET` then `DEL` commands are atomic.

## 8. Do Not Let save Resurrect an Expired Session

Another bug occurs when the repository deletes an expired session on read, yet an older request still calls `save()` with a previously loaded object. If `save()` writes the object back without checking state, data can reappear after logout or expiration.

A custom repository must define `save` semantics clearly:

- If a session has already expired per its stored state and no valid access refreshed it, never write it back as a live session.
- If a valid request updated `lastAccessedTime` per Spring Session's lifecycle, saving must reflect the new timestamp and corresponding timeout.
- If the record was revoked or the ID was rotated, never let a stale snapshot recreate a session under the old ID.
- If stale writes must be prevented, use versioning/compare-and-set or conditional update rules.

Illustrative example:

~~~java
@Override
public void save(S session) {
    if (session.isExpired()) {
        store.deleteIfCurrent(session.getId(), session.getLastAccessedTime());
        return;
    }

    StoredSession stored = serialize(session);
    store.save(stored);
}
~~~

`deleteIfCurrent` here is a custom store example, not a Spring Session API. A real repository needs to define how requests touch sessions and when saves occur under Spring Session integration. Do not add TTL-refresh logic inside every `findById` call, as admin queries or background tasks might unintentionally extend sessions.

## 9. Missing Identifiers Must Not Implicitly Create Sessions

`findById` is strictly a lookup operation. If the ID does not exist, the repository must return `null`. Do not create a new session inside `findById` and do not swap the submitted ID for a new session inside the repository.

Session creation belongs to `createSession` or to Servlet requests calling `getSession()` when needed. Separating these responsibilities prevents bugs:

- Requests that only intend to check current session presence accidentally create new sessions.
- Bad IDs generate junk sessions.
- A client submits a nonexistent ID and the repository accidentally binds it to a brand-new session.
- Unauthenticated requests bloat session counts and store capacity.

In the Servlet API:

- `getSession(false)` returns `null` if the request has no valid session.
- `getSession()` may create a new session if no valid session exists yet.

Therefore, controllers/filters must use the appropriate variant. Using `getSession()` in a status-check endpoint can create new sessions and skew metrics. With Spring Session, the request wrapper coordinates with the repository to restore or create sessions per these APIs.

## 10. Handling Nonexistent Identifiers and Stale Cookies

Browsers can send session ID cookies that have expired or been deleted server-side. This is normal behavior: the browser does not automatically know a session record was revoked. The application must treat that ID as having no session, and can instruct the resolver to expire the stale cookie in the response per the active integration.

Do not treat the presence of a cookie as proof that the user is logged in. Always restore the session from the repository and verify authentication state. If the session does not exist, protected requests must go through the proper authentication flow; never reconstruct a principal from cookies or other client data.

Several scenarios:

| Request | Expected Behavior |
| --- | --- |
| No session cookie | No session; create one only if the application requests it |
| Cookie with nonexistent ID | Do not restore session; optionally clear stale cookie |
| Cookie with expired ID | Do not restore session; treat as no session |
| Cookie with logged-out/invalidated ID | Do not restore revoked session |
| Valid cookie | Restore session from repository |
| Repository unreachable | Report infrastructure error; do not treat as nonexistent ID |

Do not reveal to clients whether a specific ID once existed or was revoked. Responses should maintain consistent semantics to avoid creating a session enumeration oracle.

## 11. Distinguishing Cache Misses from Datastore Errors

This is one of the most important rules for a custom repository. Returning `null` means the repository executed the query and confirmed no valid session exists. It does not mean Redis/database is failing and could not be checked.

Incorrect handling example:

~~~java
try {
    return store.find(id);
}
catch (RuntimeException ex) {
    return null;
}
~~~

This snippet turns every failure into a session miss. If Redis disconnects, every request can be treated as unauthenticated; the next request may create a new session, losing state and hiding the outage. For endpoints requiring authentication, this behavior can even result in fail-open bugs if mishandled by the application.

Intended behavior:

- No record: return `null`.
- Expired record: return `null`.
- Malformed ID: return `null` or a miss result per contract and policy.
- Serialization/data corruption: report the error clearly, record metrics, and handle per error policy.
- Timeout/connection failure: throw an appropriate repository exception or let the integration layer return a 5xx error.
- Do not retry indefinitely on the request thread.

Fail closed means a request must not proceed as authenticated when the session cannot be verified. Yet you should also not silently treat all users as logged out; observe and return an appropriate service error when the datastore is unavailable.

## 12. Deleting a Session by ID Must Be Idempotent

`deleteById` is typically called on logout, session fixation rotation, or cleanup. If an ID does not exist or has already been deleted, deleting again must be safe and must not break the request just because no record is present.

Idempotent delete means:

- Deleting an existing ID: session is deleted.
- Deleting the same ID a second time: nothing left to delete, operation still succeeds safely.
- Deleting an ID that never existed: creates no record and throws no business error.
- Deleting an expired ID: can no-op or purge any remaining physical record.

With JDBC, `DELETE` by primary key usually returns the affected row count; 0 rows affected is a valid outcome. With Redis, `DEL` returns 0 if the key does not exist; do not treat that as an error. If secondary indexes or expiration metadata must be deleted, cleanup must be consistent and retryable.

## 13. Designing Expiry Storage in Redis

A custom Redis repository can store session data in a key with a TTL. When creating/saving a session, the repository calculates TTL from `maxInactiveInterval` and `lastAccessedTime`, or uses an explicitly stored `expiresAt`. When a session is validly accessed, its lifetime must be updated along the session lifecycle.

Considerations:

- TTL must be attached to the proper session key or corresponding record.
- If a session has multiple auxiliary keys, define cleanup rules for indexes/metadata.
- TTL does not replace checking `isExpired()` on read.
- Zero/negative TTLs must follow session semantics, not be blindly passed to `EXPIRE`.
- If multiple commands write payload and TTL, avoid leaving a payload alive without a TTL if the second command fails.
- Use transactions/Lua or an atomic write approach when updating payload and expiration together.

Conceptual example:

~~~text
session key: app:sessions:{id}
payload: serialized Session
ttl: remaining inactivity interval
~~~

Do not treat the example key name as a fixed Spring Session contract. Actual key formats belong to the implementation. Never manipulate internal keys directly from business code.

## 14. Designing Expiry in JDBC

With JDBC, session records typically include creation time, last access time, and max inactive interval. A custom repository can compute expiry in the query:

~~~sql
SELECT SESSION_ID, CREATION_TIME, LAST_ACCESS_TIME,
       MAX_INACTIVE_INTERVAL, SESSION_ATTRIBUTES
FROM APP_SESSION
WHERE SESSION_ID = ?
  AND (
      MAX_INACTIVE_INTERVAL < 0
      OR LAST_ACCESS_TIME + MAX_INACTIVE_INTERVAL > CURRENT_TIMESTAMP
  );
~~~

The SQL above is illustrative because interval addition and column types vary across PostgreSQL, MySQL, SQL Server, and other databases. Alternatively, store an `EXPIRES_AT` column updated alongside last access time:

~~~sql
SELECT SESSION_ID, PAYLOAD, EXPIRES_AT, VERSION
FROM APP_SESSION
WHERE SESSION_ID = ?
  AND (EXPIRES_AT IS NULL OR EXPIRES_AT > CURRENT_TIMESTAMP);
~~~

If the query returns no rows, the repository returns `null`. Scheduled cleanup can purge expired rows in batches:

~~~sql
DELETE FROM APP_SESSION
WHERE EXPIRES_AT IS NOT NULL
  AND EXPIRES_AT <= CURRENT_TIMESTAMP;
~~~

In large systems, cleanup should run in bounded batches with an appropriate index on `EXPIRES_AT`. Do not run full-table deletes on every request. Ensure timezone/clock handling and `expiresAt` updates are consistent across application nodes.

## 15. Using Consistent Time and Avoiding Clock Skew

If application nodes A and B have skewed clocks, the same session might be treated as expired on one node yet valid on another. There are two approaches:

- Use NTP-synchronized clocks and monitor drift across nodes.
- Let the datastore/database serve as the time source for `expiresAt`/expiry queries when the design allows.

Do not mix JVM `Instant` values with local database timestamps without explicit timezones. Prefer UTC and data types with unambiguous semantics. If filtering by database current timestamp, all nodes rely on the same database clock; if using application clocks, ensure node synchronization and test for clock skew.

In unit tests, make the clock controllable or construct sessions with explicit timestamps. Avoid waiting minutes in real time to test timeouts; use a test clock or short bounded timeouts and verify boundary timestamps.

## 16. Races Between Expiration and Refresh

A request may begin just before a session expires. If accepted, Spring Session integration may update `lastAccessedTime` as part of the request lifecycle. A concurrent cleanup task might see the old value and delete the record before the update is saved.

To reduce races:

- Define the linearization point of touch/save operations.
- Update `lastAccessedTime` and `expiresAt` in the same transaction or atomic operation whenever possible.
- Cleanup must only delete rows/keys still expired at the moment of deletion, not based on a stale snapshot.
- Use versioning or compare-and-set when requests can update concurrently.
- Test requests arriving right near expiry concurrently with cleanup runs.

Do not extend sessions merely because a background process reads records for reporting. Only activity defined by policy should refresh the idle timeout.

## 17. Handling Corrupt Payloads or Incompatible Data Versions

If a record exists but deserialization fails, do not return an empty session and proceed as if the user were unauthenticated without recording the error. A corrupt payload may indicate incompatible serializers, mismatched deployment versions, truncated data, or a security issue.

Policy should define:

- Record metrics/logs for deserialization failures without logging the payload or session ID.
- Never return a partial session object or default authentication.
- Optionally delete corrupt records if confirmed unrecoverable, while considering audit/diagnostics before deletion.
- Return an appropriate error or require re-authentication per error policy.
- Keep serializers and DTO contracts compatible across rolling deployments.

For session data critical to user experience, store business state in a dedicated database so it remains recoverable if a session is deleted or fails to deserialize.

## 18. Contract Testing a Custom Repository

Write an independent contract test suite for any custom implementation. The same test suite can run against a Redis store, JDBC store, or in-memory store to confirm uniform semantics.

| Scenario | Expected Result |
| --- | --- |
| findById with valid ID | Returns the expected session and attributes |
| findById with ID that never existed | Returns null |
| findById with malformed ID | Does not restore session; causes no unexpected failure |
| findById with expired session | Returns null even if record physically exists |
| findById after deleteById | Returns null |
| deleteById twice | Safe, idempotent |
| save unexpired session | Persists and can be restored |
| save expired session | Does not resurrect expired session |
| TTL expired but cleanup not yet run | findById still returns null |
| Store timeout/connection failure | Infrastructure error propagated/observed, not turned into null |
| Payload deserialization error | Data error handled per policy, no fake session returned |
| Refresh concurrent with cleanup | Does not accidentally delete freshly refreshed session |
| Two nodes sharing store | Lookup and expiry results consistent with configuration |

Example test structure:

~~~java
@Test
void findByIdReturnsNullWhenSessionIsExpired() {
    Session session = repository.createSession();
    session.setMaxInactiveInterval(Duration.ofSeconds(1));
    session.setLastAccessedTime(Instant.now().minusSeconds(5));
    repository.save(session);

    Session found = repository.findById(session.getId());

    assertThat(found).isNull();
}
~~~

This is an illustrative test; concrete session types and timestamp setup must match your implementation. Some repositories normalize timeouts or save timestamps. To avoid flaky tests, use a controllable `Clock` if supported by your custom implementation, or set explicit timestamps instead of sleeping.

## 19. Testing Through SessionRepositoryFilter and HTTP

Repository contract tests alone do not prove real requests handle cookies correctly. Run integration tests through the Servlet filter:

1. Send a request without cookies to an endpoint checking session presence via `getSession(false)`; verify no new session is created.
2. Send a request creating a session; capture the cookie from the response.
3. Delete the session directly via repository test API or wait for controlled expiry.
4. Resend the old cookie; verify the request does not restore the old session.
5. Call `getSession(false)`; verify it returns `null` if the application creates no new session.
6. Call an endpoint requiring a new session; verify a new ID is issued without reusing the old ID.
7. Simulate datastore unavailability; verify the application does not treat the error as a normal miss.

Do not print full cookies or session IDs into test reports. Inspect an in-memory cookie jar and assert only that IDs changed/were cleared without logging their values.

## 20. Production Observability

Useful metrics:

- Counts of lookups broken down by hit, miss, expired, and invalid-format.
- Ratio of expired sessions caught on read vs. background cleanup.
- Counts of deserialization errors and datastore errors.
- Latencies of `findById`, `save`, and `deleteById`.
- Counts of cleanup conditional deletes skipped due to version changes.
- Counts of requests creating new sessions after stale/invalid cookies.
- Drift between logically valid sessions and physical records in the store.

Do not put session IDs or sensitive principals in metric labels due to high cardinality and information leakage. Record node ID, repository type, exception class, and protected correlation IDs.

When seeing abnormal spikes in session misses, distinguish users sending stale cookies from repository unavailability, misconfigured namespaces, or serializer errors. Tracking only `null` counts without tracking datastore errors can cause a Redis/JDBC outage to be misdiagnosed as mass user logouts.

## 21. Custom Repository Implementation Workflow

1. Define the `findById` contract for returning a session, `null`, or an error in each scenario.
2. Use the `Session` API's `isExpired()` or a compatible, uniform expiry rule.
3. Design storage for `lastAccessedTime`, `maxInactiveInterval`, and `expiresAt`/TTL.
4. Check expiration on the read path; do not depend entirely on background cleanup.
5. Return `null` for nonexistent IDs or expired sessions.
6. Distinguish misses from datastore timeouts, serialization failures, and schema errors.
7. Make `deleteById` idempotent.
8. Prevent `save` of stale snapshots from resurrecting expired/revoked sessions.
9. Use compare-and-delete or transactions so cleanup does not accidentally delete freshly refreshed sessions.
10. Write contract tests, HTTP integration tests, and race tests against the real backend.
11. Monitor hit/miss/expired/error metrics and protect session IDs in logs.

## 22. Checklist

- [ ] `findById` returns `null` for nonexistent IDs.
- [ ] `findById` returns `null` for expired sessions even when records physically remain.
- [ ] The repository does not create new sessions during lookup operations.
- [ ] Expiration is based on `lastAccessTime` and `maxInactiveInterval` with consistent semantics.
- [ ] TTL/cleanup handles only physical cleanup; the read path still checks logical expiry.
- [ ] Clocks/timezones are consistent across application nodes and the datastore.
- [ ] `deleteById` is safe when IDs do not exist and can be called repeatedly.
- [ ] `save` does not resurrect old expired or revoked sessions.
- [ ] Cleanup does not accidentally delete sessions freshly renewed by another request.
- [ ] Datastore unavailability is not turned into a session miss.
- [ ] Corrupt payloads/serializer mismatches are detected and handled in a controlled manner.
- [ ] HTTP tests resend stale cookies and verify sessions are not restored.
- [ ] Logs/metrics never expose session IDs, cookies, or session attributes.

A custom Spring Session repository must treat expired sessions and nonexistent identifiers as two unrecoverable cases, so `findById` returns `null` for both. Yet the repository must still distinguish them from datastore failures or corrupt data. Check expiry on read, protect cleanup against races with refreshes, never create sessions during lookups, and prevent stale saves from resurrecting revoked sessions. When this contract is tested at both the repository layer and the HTTP filter layer, the application will handle stale cookies and expired sessions consistently across every instance.
