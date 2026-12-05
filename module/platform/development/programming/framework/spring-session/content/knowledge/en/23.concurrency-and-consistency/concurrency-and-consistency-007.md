# Session ID Rotation, Deletion, and Renewal Under Concurrent Requests

In a Spring Session application, multiple requests can use the same `HttpSession` simultaneously. One request may rotate the session ID after login, another may be updating the shopping cart, a third may perform a logout, and a cleanup job may be processing expired sessions. These operations can overlap when they run on different threads or instances.

Spring Session provides a unified API to create, load, save, and delete sessions, while integrating with Servlet `HttpSession`. However, using a shared repository does not automatically make every sequence of operations on the same session atomic. You must understand operation ordering, repository capabilities, and how the application handles in-flight requests when a session is rotated, revoked, or renewed.

This lesson focuses on three operations with direct consistency impact: rotating the session ID, deleting the session, and renewing session lifetime. The goal is to ensure old session IDs are no longer accepted after rotation, logout is not resurrected by stale requests, and active sessions are not mistakenly removed by cleanup.

## 1. Why Can Session Operations Run Concurrently?

Browsers frequently send multiple parallel requests. For example, when a page loads profile, cart, and notification data, those requests can all carry the same `SESSION` cookie. A load balancer may route them to the same instance or to multiple different instances.

Common scenarios:

- Two requests read the same session and then update two different attributes.
- A login request rotates the session ID while an older request is still processing.
- A user logs out while an in-flight request has not yet finished saving the session.
- An active request renews the timeout right as a cleanup job scans for expired sessions.
- Two requests concurrently renew the session or concurrently call invalidate.
- One instance loads a session, another deletes it, and the first instance saves its stale snapshot.

Example flow:

    Request A                 Request B
       |                         |
       | findById(S1)             | findById(S1)
       |                         |
       | rotate ID to S2          | update cart
       | save                     | save
       |                         |
       +-----------+-------------+
                   |
             Shared repository

The final outcome depends on how the repository implements saving changes, how it handles IDs, and when each operation hits the datastore. Atomicity cannot be inferred merely because both requests use the same `SessionRepository`.

## 2. Identifiers to Distinguish

When rotating or revoking a session, distinguish the session ID from other business identifiers:

| Identifier | Role | Changes on Session ID Rotation? |
|---|---|---|
| Session ID | Sent by client via cookie/header so server finds the session | Yes |
| Principal/user ID | Identifies the authenticated account | No |
| Internal session record ID | Repository's internal storage key, if implementation has one | Depends on schema/implementation |
| Device registration ID | Business identifier for an app installation or browser profile | Not necessarily |
| Request/correlation ID | Tracks a specific request | Can differ per request |

The session ID is a bearer credential. Anyone possessing a valid ID can use the corresponding session. Therefore, when rotating the ID after authentication or suspected credential exposure, ensure the old ID can no longer restore the session.

Never use a user ID as a session ID, never put session IDs in URLs, and never log full session IDs.

## 3. Rotating Session IDs in Servlet Applications

The Servlet API provides `HttpServletRequest.changeSessionId()` to change the current session's ID without creating a brand-new session. Spring Session integrates with the Servlet API via `SessionRepositoryFilter`, so the request wrapper can delegate the ID change to the session repository.

Example:

~~~java
@PostMapping("/account/rotate-session")
public ResponseEntity<Void> rotateSession(HttpServletRequest request) {
    HttpSession session = request.getSession(false);

    if (session == null) {
        return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
    }

    request.changeSessionId();

    return ResponseEntity.noContent().build();
}
~~~

This code illustrates the Servlet API; in real applications, post-login ID rotation should be handled by Spring Security session fixation protection or the corresponding authentication mechanism. Do not generate a random string and overwrite the cookie yourself.

After the ID changes:

- The client must receive the new session ID in the response.
- Subsequent requests must send the new ID.
- The old ID must no longer restore the rotated session.
- Preserved session attributes must remain attached to the new session per repository semantics.
- In-flight requests carrying the old ID must be handled according to the application's security policy.

If the application uses Spring Security, keep session fixation protection enabled and verify the strategy matches your Servlet container and Spring Security version.

## 4. Session Fixation Protection and Post-Authentication Rotation

Session fixation happens when an attacker tricks a victim into using a session ID known to the attacker in advance. If the application keeps that same ID after the victim logs in, the attacker can attempt to reuse the now-authenticated session.

Spring Security includes session fixation protection. On modern Servlet APIs, the strategy can change the current session ID; other strategies can create a new session and migrate valid attributes.

Explicit configuration example:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
        .sessionManagement(session -> session
            .sessionFixation(fixation -> fixation.changeSessionId())
        )
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated()
        )
        .formLogin(Customizer.withDefaults())
        .build();
}
~~~

There is no need to call `changeSessionId()` manually in a controller once Spring Security already performs session fixation protection. Unnecessary multiple rotations complicate client handling and increase the risk of parallel responses overwriting each other's cookies.

After login, test that the new cookie is actually returned and subsequent requests use the new ID. Also verify which session attributes should be kept (such as cart or locale) and which sensitive attributes should not cross the authentication boundary.

## 5. Parallel Requests Can Race During ID Rotation

Suppose the browser sends two requests with cookie `S1`:

1. Request A completes authentication and rotates `S1` to `S2`.
2. Request B already loaded the session under `S1` before A rotated the ID.
3. Request B continues updating attributes and saves its stale snapshot.
4. Responses A and B may reach the browser in a different order from processing order.

There are two categories of risk:

- **Repository-side risk:** the old request may write data after rotation. Exact behavior depends on the repository and how the implementation handles previously loaded `Session` objects.
- **Client-side risk:** an older response may carry an obsolete `Set-Cookie` or resolver header and arrive after the response that issued the new ID.

Do not assume every repository automatically resolves every race between old and new requests. Test with your actual implementation and avoid firing concurrent session-dependent requests during login/rotation if the client can coordinate them.

For authentication flows, you can block sensitive client actions until the login response completes. On the server, ensure old IDs are rejected after rotation and prevent stale requests from restoring altered authentication permissions.

## 6. Never Modify Session IDs Directly in the Datastore

Never manually rewrite cookies or alter Redis keys/JDBC columns to change a session ID. The repository may need to update metadata, indexes, expiration, related attributes, and other internal structures.

With JDBC, the schema may have an internal primary key while `SESSION_ID` is the client identifier. With Redis, the session ID typically participates in the key or namespace of session data. Exact storage layout is an implementation detail.

Use the Servlet API, Spring Security, or supported repository APIs. Never run SQL updating `SESSION_ID`, never rename Redis keys with ad-hoc commands, and never emit manual `Set-Cookie` headers. Manual tampering can leave secondary data inconsistent or keep the old ID alive.

## 7. Deleting Sessions via HttpSession and SessionRepository

In Servlet applications, the standard way to end the current session is calling `HttpSession.invalidate()` or using Spring Security's logout flow.

Example:

~~~java
@PostMapping("/logout")
public ResponseEntity<Void> logout(HttpServletRequest request) {
    HttpSession session = request.getSession(false);

    if (session != null) {
        session.invalidate();
    }

    return ResponseEntity.noContent().build();
}
~~~

The Spring Session filter translates `invalidate` into deleting the session from the repository. With Spring Security, use `LogoutFilter` and logout handlers to simultaneously clear `SecurityContext`, invalidate the session, clear cookies, and run extra logout steps.

When interacting directly with the repository, you can call `deleteById(sessionId)`. This fits administrative session services or verified revocation tasks. Never call `deleteById()` blindly from a controller accepting a client-supplied session ID.

`deleteById()` deletes by ID. If the session is already gone, many implementations treat it as a no-op; verify your specific repository's contract. Applications should make logout safe to call repeatedly while still logging outcomes and auditing as required.

## 8. Races Between Logout and In-Flight Requests

One of the most critical races is logout running concurrently with a request that has already loaded the session:

    Request A: GET /account
       |
       +--> load session S1
       |
       +--> process business logic
       |
       +--> prepare to save changes

    Request B: POST /logout
       |
       +--> invalidate S1
       |
       +--> repository deletes S1

If Request A saves the session after Request B deletes it, the outcome depends on repository semantics. One implementation might recreate or update the record depending on how it writes; another might detect the state is no longer valid. There is no universal guarantee that delete always beats an in-flight save.

Therefore, treat logout as revoking a credential and access rights, not merely deleting an object. For sensitive operations, check revocation status on the server rather than relying solely on a previously loaded session snapshot.

Design approaches:

- Use supported APIs for session ID rotation/revocation.
- For strict requirements, store revocation state or a credential version in an authoritative datastore.
- Check account/session status right before executing sensitive side effects.
- Use optimistic versioning or dedicated synchronization if the repository requires ordering guarantees.
- Bound request execution time and handle requests that began before logout.
- Test delete/save races against the exact repository and deployment version.

Never promise users that logout retroactively cancels an operation the server already accepted and executed before revocation completed. Workflows like money transfers require their own transactions and authorization checks.

## 9. What Is Session Renewal?

Sessions typically expire after a period of inactivity. Each session has a last accessed time and a max inactive interval. Logical expiration is usually derived from those two values.

In the Servlet API, you can set the timeout:

~~~java
HttpSession session = request.getSession();
session.setMaxInactiveInterval(30 * 60);
~~~

The value is in seconds; 30 minutes equals 1800 seconds. With Spring Boot, timeouts can be configured via Spring Session properties or repository-specific annotations.

Renewal can follow two models:

- **Sliding expiration:** valid requests update `lastAccessedTime`; the expiration window slides forward with recent activity.
- **Absolute lifetime:** the session has a maximum lifespan measured from `creationTime` and cannot be extended indefinitely simply because requests keep arriving.

Spring Session supports `maxInactiveInterval`. If business rules require an absolute lifetime, the application must enforce a policy based on `creationTime` or a separately stored absolute expiration timestamp.

## 10. Cookie Max-Age Is Not Server-Side Session TTL

The session ID cookie and server session data have two independent lifetimes:

| Component | What It Controls |
|---|---|
| Cookie `Max-Age`/`Expires` | How long the browser retains the session identifier |
| `HttpSession` `maxInactiveInterval` | How long of inactivity before the server considers the session expired |
| Redis key TTL / JDBC expiry metadata | Repository storage and cleanup mechanism |
| Absolute session lifetime | Optional additional application policy |

A surviving cookie does not mean the server session is still valid. A session still present in the store does not help a client recover if the browser already dropped the ID cookie.

When renewing sessions, align both server timeouts and cookie policies. Never set an infinite cookie lifetime in place of proper session renewal. Never treat physical key/row deletion timing as the sole source of truth for validity; the repository must evaluate expiration logic.

## 11. Races Between Renewal and Cleanup

Suppose session `S1` is about to expire:

1. Request A loads `S1` while it is still valid.
2. A cleanup job or TTL monitor determines `S1` expired and deletes the data.
3. Request A updates `lastAccessedTime` or `maxInactiveInterval`.
4. Request A saves the session again.

If cleanup and save are not coordinated atomically, the session might be deleted despite valid recent activity, or session data might be written back after expiring. Exact details depend on the repository, expiration calculations, and cleanup mechanism.

A safe rule is never to renew an already expired session simply because an old request still holds a `Session` object in memory. Before accepting a renewal, ensure the session remains valid with respect to time and current revocation status.

For datastores with automatic TTL like Redis, renewal usually requires updating the key TTL alongside session data. For JDBC, the repository stores expiry metadata and a cleanup job deletes expired rows. Because these mechanisms differ, test them separately.

## 12. Renewal During Long-Running Requests

A request might start while the session is valid yet run longer than the timeout. For example, a user triggers a report export that takes 40 minutes while the session timeout is 30 minutes.

Do not assume an active long-running request will always keep the session alive. That depends on when Spring Session updates `lastAccessedTime`, the repository, and the filter lifecycle. For long-running work, consider:

- Offloading long jobs to a background task with a workflow ID.
- Avoiding `HttpSession` as long-lived job state storage.
- Using appropriate service/worker credentials and authorization.
- Requiring re-authentication when the client checks back if the session has expired.
- If a heartbeat is needed, rate-limiting the endpoint and checking permissions.

Never create unbounded automatic heartbeats solely to avoid timeouts. Doing so defeats idle timeouts and keeps stolen sessions alive longer.

## 13. Two Requests Updating the Same Session Attribute

Another race happens when two requests load the session and update the same attribute:

    Initial: cartCount = 1

    Request A reads cartCount = 1
    Request B reads cartCount = 1

    Request A writes cartCount = 2
    Request B writes cartCount = 2

    Final result: cartCount = 2
    Expected if both added one product: cartCount = 3

This is a lost update. Even though the repository provides shared storage, read-modify-write does not become atomic automatically.

Do not use session attributes as distributed counters or business data sources requiring high accuracy. If quantities, balances, or workflow states must update concurrently, use database transactions, atomic operations, or dedicated services.

Sessions are better suited for small UI state, temporary preferences, and data where last-write-wins is explicitly acceptable by design.

## 14. SessionRepository Does Not Provide a Universal CAS Contract

The standard `SessionRepository` API provides `create`, `find`, `save`, and `delete`. It does not define a general compare-and-set method such as "save only if the current version still equals the version read".

Therefore, do not assume:

- Every repository has optimistic locking.
- `save` always checks an older version.
- `delete` always beats a concurrent `save`.
- Changes to two different attributes always merge cleanly.
- TTL renewal is always atomic with expiry checks.
- Every expiration event fires exactly once.

A specific implementation may offer atomic updates, optimistic locking, or dedicated transactions. Read the documentation and inspect the source code of your exact version before relying on such capabilities.

If CAS or fencing tokens are needed, you may have to build a business coordination layer or a custom repository. Never add version columns or Redis scripts onto default schemas without migrations, tests, and a compatibility plan.

## 15. Strategies for Controlling Concurrent Updates

Choose a strategy based on data requirements:

| Strategy | How It Works | When Appropriate |
|---|---|---|
| Last write wins | The last write determines the value | Simple, low-risk UI attributes |
| Optimistic locking | Stores a version and updates only if version hasn't changed | Data where lost updates must be detected |
| Pessimistic/distributed lock | One request holds update rights briefly | Sequences of operations that must be serialized |
| Atomic store operation | Single atomic command in Redis/database | Counters or simple mutations |
| Domain transaction | Updates business data inside a transaction | Money, orders, inventory, critical state |
| Idempotent command | Repeating the same command creates no second side effect | Retries and message redeliveries |

Do not put a distributed lock on every session write. Locks require timeouts, leases, dead-owner handling, fencing tokens, and deadlock avoidance. If you only need to update one business value, a specialized atomic operation or transaction is usually simpler and more reliable.

## 16. Differences to Note Between Redis and JDBC

Redis and JDBC store sessions differently:

| Aspect | Spring Session Redis | Spring Session JDBC |
|---|---|---|
| Storage | Redis keys/hashes or structures per implementation | Rows in session and attributes tables |
| Expiration | Redis TTL and expiration metadata | Expiry metadata plus cleanup job |
| Updates | Can write deltas/fields per flush/save policy | SQL statements updating metadata and attributes |
| Deletion | Deletes keys and secondary structures per implementation | Deletes parent row and attribute rows per schema |
| Contention | Depends on Redis commands, flush mode, and repository | Depends on transactions, SQL, locks, and isolation |
| Observability | TTL, keyspace, and Redis metrics | Queries, indexes, locks, transactions, and cleanup metrics |

Do not conclude Redis is always more atomic than JDBC or JDBC is always safer than Redis. Atomicity of a single command does not make a load-modify-save sequence atomic. With JDBC, transactions only guard operations participating in the same transaction manager and connection scope; they do not automatically span requests on other nodes.

With Redis, a Lua script can combine version checks and updates atomically, yet the default repository does not necessarily implement custom business rules your application requires. If customizing, ensure compatibility with Spring Session's data format.

## 17. Prevent Stale Requests from Resurrecting a Revoked Session

An essential security requirement is that a logged-out or revoked session must not come back to life just because an old request still holds a `Session` object.

Measures depending on security requirements:

- Verify the session still exists and has not expired before sensitive operations.
- Store a credential version or session generation in an authoritative datastore.
- On global logout across all devices, increment the account/session version so stale requests are rejected.
- Use a tombstone/revocation record with a TTL longer than session lifetime to recognize revoked IDs.
- Use optimistic versioning or atomic conditional updates in custom repositories.
- Limit parallel requests during sensitive login/logout flows.
- Verify current account status and permissions at the service layer.

Tombstones are not a built-in feature of every Spring Session repository; they are an additional design pattern when stronger revocation guarantees are required. Define tombstone retention, cleanup, and how old IDs are prevented from reuse.

For typical applications, invalidating the session and relying on repository semantics may suffice. For high-risk systems, explicitly test delete/save races and consider dedicated revocation tracking.

## 18. Renewing While Still Enforcing an Absolute Lifetime

Sliding expiration can keep a session alive indefinitely if a user or client keeps sending requests. Many applications need an absolute lifetime limit to require re-login after a maximum period.

You can store creation time or absolute expiry in a session attribute or a separate security record. When a request arrives, check all of:

- Idle timeout: time since last valid activity.
- Absolute timeout: time since session creation or last authentication.
- Reauthentication age: time since last strong authentication.

Policy example:

- Idle timeout: 30 minutes.
- Absolute lifetime: 12 hours.
- Sensitive transactions: require re-authentication if the last strong authentication was over 10 minutes ago.

These numbers are illustrative only. Choose limits based on risk, compliance, and product experience. Never rely solely on Redis TTL or cleanup jobs to enforce absolute lifetime; validate the policy whenever a request uses the session.

## 19. Client Handling When a Session ID Rotates or Is Deleted

Clients must react properly to responses after rotation or logout:

- When the server issues a new cookie, the browser must store the new ID under the exact domain/path.
- Subsequent requests must send the new ID.
- When the server invalidates the session, the client must clear the corresponding cookie or credential.
- If a request receives 401/unauthorized due to expiration, the client can transition to the login flow.
- Never retry indefinitely with an old session ID.
- Never store session IDs in `localStorage` when `HttpOnly` cookies can be used.

With parallel requests, responses can arrive out of order. If two responses both set cookies, the late response may overwrite the cookie updated by the earlier response. Avoid sending session-dependent requests while login/logout/rotation is completing; coordinate on the client or refresh state after security transitions.

Do not use sticky sessions to work around cookie response ordering issues. Sticky routing does not replace ID lifecycle management and does not prevent out-of-order responses.

## 20. Safe Operational Workflows

When rotating IDs, deleting, or renewing sessions, define state and ordering clearly:

**ID Rotation**

1. Authentication succeeds or rotation trigger is confirmed.
2. Invoke the supported Servlet/Spring Security API.
3. Ensure the repository persists the new ID.
4. Return the new cookie/header to the client.
5. Verify the old ID can no longer restore the session.
6. Test in-flight requests and out-of-order responses.

**Session Deletion**

1. Verify the principal and revocation authority.
2. Invalidate the session or call the appropriate repository API.
3. Clear `SecurityContext` and client credentials.
4. Revoke remember-me/device tokens if policy requires.
5. Handle in-flight requests and block stale sessions from sensitive operations.
6. Emit an audit event without raw session IDs.

**Session Renewal**

1. Verify the session is still valid and not revoked.
2. Update timeout/last access via supported API and policy.
3. Ensure the repository applies the new TTL/expiry.
4. Do not exceed absolute lifetime.
5. Do not renew merely because of unrelated background tasks.
6. Test races against cleanup and other requests.

## 21. Deliberate Concurrency Testing

Sequential tests miss many races. Launch concurrent requests with explicit synchronization points—such as latches/barriers in tests—to control the order of load, update, delete, and save.

Cases to cover:

1. Two requests read the session and modify the same attribute.
2. Two requests modify two different attributes.
3. One request calls `changeSessionId` while another saves the old session.
4. Two rotation/logout responses reach the client in reverse order.
5. Logout happens after another request loaded the session but before it saves.
6. Cleanup deletes the session right as a request updates `lastAccessedTime`.
7. Timeout renewal races against expiration.
8. Two requests call `invalidate` concurrently.
9. Two instances load and update the same session concurrently.
10. Old session ID is sent after rotation.
11. Deleted session ID is reused in a subsequent request.
12. Absolute timeout is enforced despite continuous activity.
13. Retry after network error when the save may already have succeeded at the store.
14. Expiration/deletion events fire and are processed the expected number of times per repository semantics.

Use a real Redis/JDBC repository or production-compatible integration environment. Mock repositories are useful for forcing thread ordering, but they do not prove datastore transactions, TTLs, and atomicity.

## 22. Diagnosing Common Failures

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Session reappears after logout | Old request saves snapshot after delete | Reproduce delete/save race; check revocation/versioning |
| Client still sends old ID after rotation | New response dropped or old response overwrote cookie | Check `Set-Cookie` and response order |
| Session expires while user is active | Last access not updated or request bypassed filter | Check filter chain and repository updates |
| Session outlives policy | Background saves/heartbeats keep extending idle timeout | Check callers triggering saves and absolute lifetime checks |
| One of two updates to same attribute is lost | Lost update from load-modify-save | Use transactions, atomic updates, or optimistic locking |
| Redis key expired TTL but old request writes it back | Old request saved after expiration | Check repository semantics and guard stale writes |
| JDBC cleanup deletes recently active session | Cleanup and expiry update not coordinated as expected | Inspect SQL, transactions, and cleanup timing |
| One node sees session, another does not | Mismatched namespace/store config or consistency lag | Inspect configuration and topology |
| Old ID still works after rotation | Repository/client path incomplete or old ID persisted | Inspect `changeSessionId` and stale lookups |
| Cookie extended yet server demands login | Cookie `Max-Age` exceeds server session TTL | Inspect both independent lifetimes |

When investigating, collect timestamps, node IDs, operation types, and correlation IDs. Never log full session IDs. If correlation is required, use a controlled hash or masked trace.

## 23. Multi-Instance Pre-Deployment Checklist

- [ ] All instances share the same `SessionRepository` and namespace.
- [ ] Session fixation protection is enabled with a clear rotation strategy.
- [ ] Old session IDs cannot restore sessions after rotation.
- [ ] Logout invalidates on the server rather than merely deleting cookies.
- [ ] In-flight requests racing with logout are handled per defined policy.
- [ ] Idle timeout renewal never exceeds absolute lifetime.
- [ ] Cookie `Max-Age` is not confused with server-side TTL.
- [ ] Repository semantics for concurrent save/delete have been verified.
- [ ] Sessions are not used as the authoritative source for critical business updates.
- [ ] Optimistic locking/atomic operations are used where lost updates must be prevented.
- [ ] Cleanup and TTL are tested under concurrent renewal requests.
- [ ] Clients handle rotation and out-of-order responses properly.
- [ ] Integration tests run against real Redis/JDBC.
- [ ] Logs and traces exclude session IDs and cookies.
- [ ] Metrics exist for session lookup misses, expirations, revocations, save failures, and concurrent conflicts.

## Conclusion

Session ID rotation, deletion, and renewal can all contend when multiple requests or instances share a session. Use `changeSessionId` or session fixation protection to rotate IDs, `invalidate`/logout to revoke sessions, and explicit idle timeouts alongside absolute lifetimes. `SessionRepository` provides a shared storage contract, but it does not define a universal compare-and-set or atomic transaction across every load-modify-save sequence. Therefore, test races among rotation, delete, save, cleanup, and TTL against a real repository; add atomic operations, optimistic locking, or revocation state when business requirements demand it; and never let stale requests resurrect revoked credentials.

## References

- Spring Session Reference: https://docs.spring.io/spring-session/reference/
- SessionRepository API: https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/SessionRepository.html
- Spring Session HttpSession Integration: https://docs.spring.io/spring-session/reference/http-session.html
- Spring Security Session Management: https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html
- Servlet HttpServletRequest API: https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/http/httpservletrequest
