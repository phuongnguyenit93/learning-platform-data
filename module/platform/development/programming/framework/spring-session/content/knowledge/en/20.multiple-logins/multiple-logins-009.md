# Querying, Displaying, and Revoking a Specific User Session

In a Spring Session application, a user can be logged in across multiple browsers or devices. Each login typically corresponds to its own session ID. When needing to display the list of active sessions and allow the user to revoke a specific session, the application must find the sessions belonging to the authenticated principal, display only necessary metadata, and delete the exact selected session.

Spring Session provides `FindByIndexNameSessionRepository` to find sessions by principal name. Once the user's session list is retrieved, the application can select a session ID and call `deleteById`. The critical security point is verifying that the target session genuinely belongs to the current user before deleting it. A session ID is a bearer credential; this raw value should never be exposed in the UI, URLs, or logs merely to power a "log out device" button.

## 1. Two distinct operations: lookup by user vs. lookup by session ID

The `SessionRepository` contract provides ID-based operations:

```java
S findById(String id);
void deleteById(String id);
```

`findById` is useful when the ID is already known and you want to restore a specific session. `deleteById` deletes a session by ID. However, merely knowing an ID does not prove the caller has permission to view or delete that session.

`FindByIndexNameSessionRepository` extends the basic repository with an API to find sessions by index:

```java
Map<String, S> findByIndexNameAndIndexValue(
        String indexName, String indexValue);
```

The most commonly used index is principal name:

```java
FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME
```

The repository also provides the `findByPrincipalName(principalName)` shortcut in corresponding API versions. The result is a map where the key is the session ID and the value is the session. This map can be used to list sessions belonging to a user and verify whether a session ID is in that set.

Common indexed implementations include `RedisIndexedSessionRepository` and `JdbcIndexedSessionRepository`. The basic Redis repository does not have a built-in principal index; if this feature is needed, an indexed implementation or a consistently managed custom index mechanism must be used.

## 2. Where does the principal index come from?

To look up sessions by principal, the repository needs to know the principal name attached to the session. With Spring Security integration, Spring Session can use `PrincipalNameIndexResolver` to extract the principal name from the `SecurityContext` stored in the session.

With custom authentication mechanisms, the application must supply the index value via the attribute named `PRINCIPAL_NAME_INDEX_NAME`:

```java
session.setAttribute(
        FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        principalName);
```

Only set this value after the identity has been authenticated server-side. Never take a client-supplied `username`, `email`, or `userId` as an authenticated principal. If the index is built from untrusted data, a session can be bound to another user or omitted from lookup results.

The principal name must be stable and consistent across instances. If the system has multiple tenants, consider using a unique tenant-namespaced identifier, such as `tenantId:subjectId`, instead of a username that can collide across tenants. Principal normalization must be identical across login, lookup, and revocation.

## 3. Querying the current user's sessions

In an endpoint for self-managing the logged-in user's sessions, obtain the principal from the `Authentication` provided by Spring Security:

```java
@RestController
@RequestMapping("/api/me/sessions")
class MySessionsController {

    private final UserSessionService sessions;

    MySessionsController(UserSessionService sessions) {
        this.sessions = sessions;
    }

    @GetMapping
    List<SessionSummary> list(Authentication authentication) {
        return this.sessions.listFor(authentication.getName());
    }
}
```

This example is for Servlet applications using Spring MVC. With WebFlux, obtain the principal via `Mono<Authentication>` or `ReactiveSecurityContextHolder` and return `Mono`/`Flux`; do not use a synchronous controller signature like above.

Service using the indexed repository:

```java
@Service
class UserSessionService {

    private final FindByIndexNameSessionRepository<? extends Session> repository;

    UserSessionService(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        this.repository = repository;
    }

    Map<String, ? extends Session> findSessions(String principalName) {
        return this.repository.findByPrincipalName(principalName);
    }
}
```

The exact generic type may need adjustment per the bean and Spring Session version in use. What matters is that the repository genuinely implements `FindByIndexNameSessionRepository`; casting a repository that does not support indexing will not create lookup capability.

## 4. Displaying only necessary metadata

Never return all session attributes to the UI. A session may contain `SecurityContext`, authentication details, CSRF state, business data, or other internal values. Session management endpoints should map sessions to a safe DTO, for example:

```java
public record SessionSummary(
        String reference,
        Instant createdAt,
        Instant lastAccessedAt,
        Duration maxInactiveInterval,
        String deviceLabel,
        boolean current) {
}
```

`Session` methods provide metadata such as `getCreationTime()`, `getLastAccessedTime()`, `getMaxInactiveInterval()`, and `getAttributeNames()`. Applications can additionally store device metadata recorded by the server at login time, such as a device label or client type.

Details like IP address and User-Agent do not automatically become trusted Spring Session metadata. If display is needed, proactively store a normalized snapshot at login time. User-Agent can be spoofed; IP can change due to mobile networks, VPNs, or proxies. Never use these two values as the sole factor in access control decisions.

Example creating DTOs from sessions:

```java
List<SessionSummary> listFor(String principalName, String currentSessionId) {
    Map<String, ? extends Session> found =
            repository.findByPrincipalName(principalName);

    return found.values().stream()
            .filter(session -> !session.isExpired())
            .map(session -> new SessionSummary(
                    referenceService.create(principalName, session.getId()),
                    session.getCreationTime(),
                    session.getLastAccessedTime(),
                    session.getMaxInactiveInterval(),
                    safeDeviceLabel(session),
                    session.getId().equals(currentSessionId)))
            .toList();
}
```

This snippet is illustrative and should be adapted for your Java and Spring Session versions. `referenceService` generates a separate management reference; it does not return the session ID directly. `safeDeviceLabel` reads only application-stored attributes and must handle missing or mistyped values. If your API version does not expose `isExpired()` on the injected interface, rely on repository results and check timeouts via the appropriate API.

## 5. Do not expose session IDs in the UI

A session ID is a bearer credential: anyone holding a valid ID can try using it to restore the session. If the session list endpoint returns raw session IDs to JavaScript, the application exposes a credential whose cookie may otherwise be protected by `HttpOnly`.

Use a separate `reference` for the session management UI. Two common approaches:

1. Generate an independent random code and store a `principal + reference -> sessionId` mapping on the server with an appropriate TTL.
2. Generate an irreversible reference using an HMAC of `principal + sessionId`, using a secret key managed outside source code. On revocation, look up the principal's sessions and compare recomputed references.

Management references still require permission checks and binding to the principal. Never use them in place of session IDs to authenticate regular requests. If references are signed or time-bounded, support key rotation and reject expired references.

Avoid placing session IDs in URL paths or query strings because URLs can appear in access logs, browser history, Referer headers, analytics, and tracing systems. Never log cookies, `Set-Cookie`, sensitive references, or raw session payloads.

## 6. Verifying ownership before revocation

Suppose a client submits a reference to revoke a session. The server must:

1. Obtain the current principal from the authenticated SecurityContext.
2. Look up the sessions indexed for that principal.
3. Locate the session ID matching the reference within the retrieved session set.
4. Delete the session only if found within the current principal's set.
5. If not found, return a response that does not reveal whether that session ID exists under another user.

Do not do the following:

```java
// Unsafe if sessionId is client-supplied without ownership verification
repository.deleteById(request.sessionId());
```

Calling `deleteById` directly using a client-supplied ID can let a user delete another user's session if they guess or obtain the ID. Even if IDs are sufficiently random, the endpoint must still enforce server-side authorization.

## 7. Revoking a specific session with deleteById

With an indexed repository, look up the principal's session set and then delete the exact verified ID:

```java
boolean revoke(String principalName, String sessionId) {
    Map<String, ? extends Session> owned =
            repository.findByPrincipalName(principalName);

    if (!owned.containsKey(sessionId)) {
        return false;
    }

    repository.deleteById(sessionId);
    return true;
}
```

This is a service-layer example. Controllers should not accept raw session IDs from the UI; instead, decode or look up the management reference to determine the target ID, then invoke the service with the current principal. To avoid leaking information about other users' sessions, return the same response for both non-existent references and references not owned by the caller.

With Spring Session Servlet, `HttpSession.invalidate()` is the appropriate way to end the current session within the active request. `deleteById` is useful when revoking a remote session, i.e., a session other than the current one. For the current session, go through the Spring Security logout flow or invalidate the session managed by the request filter, avoiding deleting directly from the repository and then having the end-of-request filter overwrite/re-save a previously loaded session.

## 8. Revocation endpoint with a dedicated reference

A controller can expose a POST endpoint:

```java
@PostMapping("/{reference}/revoke")
ResponseEntity<Void> revoke(
        @PathVariable String reference,
        Authentication authentication) {

    boolean revoked = sessions.revokeByReference(
            authentication.getName(), reference);

    if (!revoked) {
        return ResponseEntity.notFound().build();
    }
    return ResponseEntity.noContent().build();
}
```

This example assumes the `revokeByReference` service checks the reference within the current principal's scope before deleting the session. You can return `404` for both non-existent references and non-owned references to reduce information probing, or return `204` for idempotent operations per your API contract. Never return messages distinguishing "ID belongs to someone else" from "ID does not exist".

With cookie-based authentication, the POST endpoint requires CSRF protection. Never use GET to delete sessions. Rate-limit session management operations if the endpoint could be abused to load the repository.

## 9. Distinguishing revoking the current session vs. a remote session

| Case | Appropriate handling |
|---|---|
| User logs out from current browser | Use Spring Security logout handler and invalidate the current `HttpSession` |
| User chooses to log out another device | Verify session belongs to principal, then call `SessionRepository.deleteById(sessionId)` |
| Administrator revokes another user's session | Check admin permissions, tenant, and audit before deleting |
| User logs out of all devices | Query principal index then revoke each session; handle partial outcomes |
| Session already expired or no longer exists | Do not restore session; return idempotent result per API contract |

When deleting a session remotely, that device's browser may still retain the cookie. The server cannot delete a cookie on a device that does not receive the response. However, when that device sends the old cookie again, the repository must not restore the revoked session. On a subsequent request, the client may receive a new cookie if the application creates a new session.

## 10. Device display data must be recorded by the application

Spring Session stores lifecycle metadata such as creation time, last access time, and timeout. It does not automatically establish a trusted device label. To display "Chrome on Windows", "iPhone", or "Tablet", the application must extract relevant details at login and save a small snapshot in the session.

Example:

```java
session.setAttribute("login.deviceLabel", normalizedDeviceLabel);
session.setAttribute("login.userAgentFamily", userAgentFamily);
session.setAttribute("login.ipPrefix", maskedIpPrefix);
```

These values are purely metadata for display and investigation. User-Agent can be spoofed; IP prefixes can change. Minimize storing personal identifying data, never store full request headers, and enforce appropriate retention periods. When the session is revoked, this metadata vanishes with the session unless a separate device management record exists.

If login history is needed after a session has been deleted, store separate audit records in the business database. The session repository is an active state store, not an audit history store.

## 11. Principal index and Spring Security SessionRegistry

Spring Security has `SessionRegistry` to track login sessions, especially for concurrent session count control. With Spring Session Servlet, `SpringSessionBackedSessionRegistry` is the adapter connecting `SessionRegistry` to `FindByIndexNameSessionRepository`.

The two API paths serve closely related but not identical needs:

- `FindByIndexNameSessionRepository` searches sessions directly by principal index and provides session IDs and `Session` data.
- `SessionRegistry` provides the `SessionInformation` model that Spring Security uses for concurrent session control, such as inspecting sessions and marking sessions expired.

If the application already uses Spring Security `maximumSessions(...)`, consider `SpringSessionBackedSessionRegistry` so SessionRegistry works with Spring Session instead of local memory. If building a custom session management page, the indexed repository typically provides metadata more directly. Avoid maintaining two independent, unsynchronized registries that could display revoked sessions or miss sessions created on other nodes.

## 12. Behavior when multiple instances manage sessions together

In a multi-node deployment, a session can be created on instance A, displayed on B, and revoked on C. For consistent results:

- All instances must use the same Redis/database and namespace/table.
- The principal index must be updated in the same datastore.
- Serializers and principal classes must be compatible across running versions.
- Instances must not keep local session caches without invalidation.
- Revoke endpoints must delete the session from the shared store and re-verify via another node.

With the Redis indexed repository, the principal index is stored in Redis. With the JDBC indexed repository, the `PRINCIPAL_NAME` column and database index serve queries. Physical structures differ while the principal lookup API remains similar.

Do not rely on sticky sessions to guarantee cluster-wide revocation. Sticky sessions only affect routing; requests can switch nodes after restarts or failover. Tests should actively revoke on node A and verify the old ID on node B.

## 13. Race conditions between revocation and in-flight requests

An in-flight request may have already loaded the session and SecurityContext before another request revokes the session. In that case, the running request can still hold the context copy in memory until it finishes. Deleting the session from the repository prevents new requests from restoring the old ID, but does not automatically abort every already-started request.

Another scenario is that an in-flight request might save the session at the end of the request after a revoke operation has deleted it. Exact behavior depends on the repository, flush mode, and save timing. Therefore, test this race condition with the exact implementation in use.

For sensitive operations, you can add:

- Checking revocation status/version right before committing business changes.
- Using a user-level version or generation to reject requests holding stale contexts.
- Synchronizing revocation and business writes with appropriate transactions/locking.
- Avoiding long-running background tasks with a copied SecurityContext without re-checking permissions.

Do not promise that deleting a session immediately cancels all in-progress work. Define the policy clearly: whether revocation blocks new requests, closes long-lived connections, or also blocks previously authenticated operations.

## 14. Lifecycle events and cleaning up secondary resources

Spring Session can emit events such as `SessionDeletedEvent` and `SessionExpiredEvent` when the repository supports events. Applications can use them to close WebSockets, clean up secondary data, or record metrics. However, event delivery depends on implementation and configuration; Redis Pub/Sub/keyspace notifications are not durable queues, and listeners can miss events on disconnects.

Therefore, the source of truth for whether a session remains valid must be the repository, not listener state. After revocation, new requests must be rejected even if a node has not finished handling a WebSocket-closing event. For long-lived connections, bind connections to the session ID and broadcast to the node owning the connection; one node cannot directly close socket objects existing only in another node's memory.

Listeners should be idempotent so duplicate events do not cause errors. For critical tasks requiring delivery guarantees, use an outbox or message broker with proper acknowledgments and retries.

## 15. Protecting session management endpoints

Session lookup and revocation endpoints are high-security endpoints because they can reveal login state or force users to log out. Requirements:

- Only allow users to view the current principal's sessions, except on dedicated authorized admin endpoints.
- Obtain the principal from the authenticated `Authentication`; never trust client-supplied principals.
- Verify the session/reference belongs to the principal before revoking.
- Use POST/DELETE with CSRF protection when credentials are automatically sent via cookies.
- Never return session IDs, SecurityContext, credentials, or raw attributes.
- Never place session IDs in URLs, logs, analytics, or Referer headers.
- Mask IP/User-Agent data and store only strictly necessary metadata.
- Audit who revoked which session, when, and from which flow, without logging raw credentials.
- Rate-limit and monitor abnormal lookup/deletion attempts.

For administrators authorized to revoke others' sessions, verify tenant boundaries, support roles, and operation reasons. Record separate audit events for later investigation.

## 16. Testing querying, displaying, and revoking a specific session

An integration test suite should cover both ownership checks and repository behavior:

1. Create two sessions for principal `alice` and one session for `bob`.
2. Confirm `findByPrincipalName("alice")` returns only Alice's two sessions.
3. Build display DTOs and confirm no raw session IDs, SecurityContext, or credentials are present.
4. Select the reference of one Alice session and revoke it; confirm the service calls `deleteById` with the verified ID.
5. Re-query Alice's index and confirm the target session is gone while the remaining session still exists.
6. Attempt to use Bob's reference in a request authenticated as Alice; confirm Bob's session is not deleted and the response does not leak its existence.
7. Send a request with the old cookie to a protected endpoint; confirm the revoked session cannot be restored.
8. Test revoking the current session via logout/invalidation so the filter does not re-save the deleted session.
9. Run revocation on instance A and verify the old session ID on instance B.
10. Create a race between an in-flight request and revocation; verify behavior aligns with business policy.
11. Test event listeners and WebSocket/SSE cleanup if the application uses long-lived connections.
12. Verify audits/logs contain no plaintext cookies, session IDs, or tokens.

Use Redis or the same database type as production in integration tests. Mocked repositories only test service logic; they do not prove that indexing, TTL, serialization, and multi-node state sharing work properly.

## 17. Diagnosing common errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Session list is empty despite user being logged in | Repository lacks index support or principal index not created | Check indexed implementation and `PRINCIPAL_NAME_INDEX_NAME` |
| Session not found on another node | Different namespace, DataSource, or Redis/database | Compare repository configuration across instances |
| User can revoke another user's session | Endpoint trusts client-sent ID without verifying ownership | Query principal index before deleting |
| Cookie remains in other browser after revoke | Server cannot clear cookie on device not receiving response | Verify old ID is rejected on next request |
| Session reappears after revocation | In-flight request saves previously loaded session | Test races, use invalidate for current session, and revocation/version checks if needed |
| DTO contains sensitive data | Endpoint returns all attributes or uses session object directly | Use a metadata allowlist DTO |
| Wrong device displayed | User-Agent/IP treated as authentication data | Normalize metadata and use for reference only |
| Socket-closing event fails to reach other nodes | Application event is local-only or Pub/Sub was lost | Use appropriate broadcast, idempotency, and reconciliation |
| SessionRegistry out of sync | Using local in-memory registry with distributed Spring Session | Use `SpringSessionBackedSessionRegistry` when integrating concurrency control |

## 18. Implementation workflow

1. Choose a repository supporting `FindByIndexNameSessionRepository`.
2. Ensure principal names are stored/indexed from the authenticated SecurityContext.
3. Create a service that queries only for the current principal or an authorized principal.
4. Map sessions into minimal metadata DTOs.
5. Generate separate management references so the UI never receives raw session IDs.
6. On revocation, re-query the principal's sessions, verify the reference/ID belongs to that set, and then call `deleteById`.
7. Use `HttpSession.invalidate()` or Spring Security logout for the current session.
8. Check remember-me and long-lived connections if used by the application.
9. Test ownership checks, multiple nodes, concurrent requests, and repository failures.
10. Audit operations and monitor session counts per principal, lookup/revocation errors, and unexpected session recreations.

## 19. Technical conclusion

To manage a specific session, use the principal index to locate the set of sessions belonging to a user, select the target session ID within that set, and revoke it via the repository. `FindByIndexNameSessionRepository` supports lookups by principal; `findById` and `deleteById` serve ID-based operations. For the current session, use the logout flow or `HttpSession.invalidate()` to coordinate properly with the filter lifecycle.

The UI should only receive metadata and a dedicated management reference, never bearer session IDs. The server always obtains the principal from SecurityContext, verifies ownership before deleting, and confirms subsequent requests on another instance can no longer restore the old session. Combining a shared repository, authorization controls, race handling, and integration tests keeps session lookup and revocation safe in multi-instance Spring Session systems.
