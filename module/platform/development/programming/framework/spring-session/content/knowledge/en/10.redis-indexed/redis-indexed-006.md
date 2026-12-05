# Creating, Updating, and Deleting Indexes When Sessions or Identities Change

Redis can store Spring Session data along with indexes that let you locate sessions by a business value, most commonly the authenticated username. With an index-capable repository, an application can find all sessions for a principal to display signed-in devices, limit concurrent sessions, or revoke sessions when an account is locked.

An index must accurately reflect the current state of each session. When a session is created, changes its identity, or is deleted, membership in the index sets must be added, moved, or removed accordingly. Updating only the session data hash while neglecting the index can cause principal lookups to return stale results, miss sessions, or cause administrative actions to revoke the wrong session.

This lesson focuses on `RedisIndexedSessionRepository` in Spring Session. It is an extension of Redis-based session management with indexed session lookup capabilities. JDBC and other repositories may support querying in their own ways; do not assume they share Redis's internal index structure.

## 1. Why Are Session Indexes Needed?

If you only store sessions by session ID, the application can load a session when its ID is already known. However, several workflows start from an identity rather than a session ID:

- Displaying a user's active sessions.
- Signing out all devices when an account is locked or a password changes.
- Limiting an account to a fixed number of concurrent sessions.
- Looking up sessions by tenant, client type, or another attribute approved for indexing.
- Supporting administration and auditing of active sessions.

Without an index, the application would have to scan the entire session store and read every record to match a principal. That consumes excessive resources and scales poorly as session counts grow. An index maps a value such as a principal name to its associated session IDs, allowing queries to go straight to the target group of sessions.

In Spring Session, the `FindByIndexNameSessionRepository` interface provides lookups by index name and value. `RedisIndexedSessionRepository` is the Redis implementation supporting this query model.

## 2. Distinguishing Session Data from Index Data

Session data holds the attributes an application needs to restore across requests. An index is an auxiliary structure for locating sessions that share a specific characteristic.

For example, suppose a user has two sessions:

| Session ID | Principal | Client | Status |
|---|---|---|---|
| S-101 | alice | Web | Active |
| S-202 | alice | Mobile | Active |

Session data for `S-101` and `S-202` is stored individually. The principal index represents the relationship:

    principal:alice -> { S-101, S-202 }

When querying by principal `alice`, the repository returns both sessions. The index does not replace the session record and is not an authentication source; it is strictly a lookup structure.

Key concepts to keep separate:

| Component | Role |
|---|---|
| Session hash/document | Stores session attributes, creation time, last access time, and expiration |
| Principal index | Maps a principal name to session IDs |
| Custom index | Maps an additional attribute such as tenant or client type to session IDs |
| Session ID | Unique identifier of a single session |
| Principal | Authenticated identity, typically obtained from `Authentication` |

Key names and internal encoding in `RedisIndexedSessionRepository` can change between versions. Treat Redis's internal layout as an implementation detail of the repository; do not build application logic coupled directly to those key names or serialization formats.

## 3. RedisIndexedSessionRepository and the Principal Index

`RedisIndexedSessionRepository` implements indexed session lookup through `FindByIndexNameSessionRepository`. The most important default index is the principal name, identified by the constant `FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME`.

When Spring Security saves `SecurityContext` into the HTTP session, `PrincipalNameIndexResolver` can extract the principal name from the authentication state in the session. That value is used for indexing. In typical Spring Security setups, the principal name corresponds to `Authentication.getName()`, though an application may use a username, email, or another identifier depending on its `UserDetails` and `Authentication` implementations.

Key points to remember:

- The principal index is populated when the session contains enough data for the resolver to determine the principal.
- Anonymous or unauthenticated sessions may have no principal index entry.
- If the application uses a custom `SecurityContext` attribute name or stores identity in a non-standard way, the default resolver may fail to extract it.
- Finding a session by principal does not prove the session is still permitted to access a feature; Spring Security must still authenticate and authorize each request.
- The repository must actually be an indexed implementation. A Redis repository that only stores sessions by ID does not automatically provide principal queries.

With Spring Boot, inspect the Redis Session configuration for your exact version and select the indexed repository when that version requires explicit selection. In Java configurations, you can instantiate or customize `RedisIndexedSessionRepository` and configure an `IndexResolver`. Never add the Redis dependency and assume every repository comes with full indexing enabled.

## 4. Creating an Index When a Session Is Created and Authenticated

A session may be created before a user logs in. For example, a client visits a public page and the application creates a session to store a language preference. At that point, there is no principal yet, so the principal index has no entry.

When the user logs in successfully, Spring Security saves the `Authentication` or `SecurityContext` into the session. When the repository saves the session with its updated state, the resolver can determine the principal name and the repository updates the index accordingly.

High-level flow:

    Unauthenticated request
           |
           v
    Create HttpSession
           |
           v
    Save session to Redis
           |
           | No principal yet
           v
    No entry in principal index yet
           |
           v
    User logs in successfully
           |
           v
    Save SecurityContext to session
           |
           v
    Repository saves changes
           |
           v
    Resolver finds principal name
           |
           v
    Add session ID to principal index

Example querying sessions by principal:

~~~java
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;

import java.util.Map;

public class UserSessionService {

    private final FindByIndexNameSessionRepository<? extends Session> sessions;

    public UserSessionService(
            FindByIndexNameSessionRepository<? extends Session> sessions) {
        this.sessions = sessions;
    }

    public Map<String, ? extends Session> findSessions(String principalName) {
        return sessions.findByIndexNameAndIndexValue(
                FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
                principalName
        );
    }
}
~~~

This snippet shows querying through the Spring Session abstraction. In a real application, keep this operation in a service layer and restrict callers according to admin policies or the user's own identity.

Do not manually add a session ID to a Redis principal set via a separate command in a controller if the repository is already responsible for indexing. Doing so easily creates two inconsistent sources of truth when session IDs rotate, principals update, or sessions are deleted.

## 5. Updating the Index When Identity Changes

A session can change identity in special flows: upgrading from an anonymous session to a logged-in one, switching accounts within the same browser, controlled impersonation login, or changing principals after re-authentication.

Suppose session `S-101` initially belongs to principal `alice`, and then transitions to `bob`. The index must reflect the new state:

    Before:
      principal:alice -> { S-101, S-202 }
      principal:bob   -> { S-303 }

    After S-101 changes principal:
      principal:alice -> { S-202 }
      principal:bob   -> { S-303, S-101 }

This is a two-sided change: remove `S-101` from the old set and add `S-101` to the new set. Adding to `bob`'s index without removing from `alice`'s leaves `alice` queries returning a session that no longer belongs to `alice`. Removing from `alice` without adding to `bob` leaves `bob` queries missing the session.

With a properly configured `RedisIndexedSessionRepository` and resolver, the repository manages index updates based on the session data it persists. The application must ensure that `Authentication`/`SecurityContext` changes are actually saved to the session. If you mutate an object in memory without marking the session attribute as changed, depending on `SaveMode` and repository behavior, the change might not persist as expected. When needed, re-save the attribute via `session.setAttribute` or use Spring Security's standard `SecurityContext` persistence mechanism.

Conceptual example of updating `SecurityContext`:

~~~java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(newAuthentication);

SecurityContextHolder.setContext(context);
request.getSession().setAttribute(
        "SPRING_SECURITY_CONTEXT",
        context
);
~~~

In modern Spring Security applications, let `SecurityContextRepository` and the framework's authentication pipeline persist the context properly; the snippet above merely illustrates that the authentication attribute in the session must be updated so the resolver sees the new principal. Do not manually overwrite the context if the application already has a configured authentication flow.

Changing principals is also security-sensitive. When switching from `alice` to `bob`, explicitly decide whether the existing session may be reused or must be invalidated and replaced with a new session. Session fixation protection, clearing old authorities, and rotating the session ID per Spring Security's strategy must happen before subsequent requests use the new identity.

## 6. Deleting Indexes When a Session Is Deleted or Expires

When a session is invalidated or deleted through the repository, its session ID must be removed from all associated indexes. Otherwise, the index would hold dangling session IDs pointing to sessions that no longer exist.

With `RedisIndexedSessionRepository`, deleting through the repository is the primary path that coordinates deleting session data and updating indexes. For example:

~~~java
public void revokeSession(String sessionId) {
    sessions.deleteById(sessionId);
}
~~~

If you need to sign out all sessions for a principal, look them up by principal and delete each ID:

~~~java
public void revokeAllSessions(String principalName) {
    Map<String, ? extends Session> matches =
            sessions.findByIndexNameAndIndexValue(
                    FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
                    principalName
            );

    for (String sessionId : matches.keySet()) {
        sessions.deleteById(sessionId);
    }
}
~~~

This example shows the basic flow. Under concurrent requests, a user might create a new session while revocation is running. If the requirement is to sign out all devices as of a point in time, combine this with an account-level revocation state checked on every request according to policy.

Never delete Redis hashes or index sets directly with arbitrary `DEL`/`SREM` commands. Direct manipulation can bypass expiration metadata, events, namespaces, or auxiliary structures maintained by the repository. Always use the `SessionRepository`/`FindByIndexNameSessionRepository` API to delete sessions.

## 7. Indexes Can Lag or Contain Stale Entries

In a distributed system, updating sessions and indexes can span multiple Redis operations. Expiration events can also be processed with delay if they rely on Redis keyspace notifications. Therefore, distinguish between:

- A session no longer being valid according to the repository.
- An index having been updated.
- Auxiliary cleanup tasks or events having finished processing.

If an expiration event is delayed or dropped, stale entries may linger in index structures longer than expected depending on implementation and configuration. When querying an index, the repository may re-verify sessions or handle stale entries in its own way; do not assume every index entry always points to an active session.

Operational principles:

- Use the repository API to query and revoke sessions.
- Verify the session still exists and is valid before critical administrative operations.
- Never rely on an index as the sole source for access control decisions.
- Monitor the count of session IDs in indexes versus actual live sessions.
- Test delayed Redis notifications, listener disconnects, and instance restarts.
- If you maintain custom indexes, design a reconciliation job that can purge orphaned members.

An index is derived data built from sessions. Whenever there is a discrepancy, the session state in the repository and security policies govern whether a request is allowed to proceed.

## 8. Creating Custom Indexes for Tenant or Client Type

Beyond the principal name, an application may need to find sessions by tenant, device type, or another attribute. For example, a multi-tenant system may want to find sessions belonging to `tenant-42`, or an admin console may list mobile sessions.

Spring Session provides the `IndexResolver` abstraction to derive index name/value pairs from a `Session`. With `RedisIndexedSessionRepository`, you can configure a custom resolver to emit additional indexes alongside the principal index.

Conceptual example of a combined resolver:

~~~java
public class TenantAndPrincipalIndexResolver
        implements IndexResolver<Session> {

    private final IndexResolver<Session> principalResolver =
            new PrincipalNameIndexResolver();

    @Override
    public Map<String, String> resolveIndexesFor(Session session) {
        Map<String, String> indexes =
                new HashMap<>(principalResolver.resolveIndexesFor(session));

        String tenantId = session.getAttribute("tenantId");
        if (tenantId != null && !tenantId.isBlank()) {
            indexes.put("tenantId", tenantId);
        }

        String clientType = session.getAttribute("clientType");
        if (clientType != null && !clientType.isBlank()) {
            indexes.put("clientType", clientType);
        }

        return indexes;
    }
}
~~~

This snippet illustrates the idea; exact packages, generic types, and resolver registration APIs must match your Spring Session version. When replacing the default resolver, preserve principal resolution if the application still needs user-based lookups. A resolver returning only `tenantId` would accidentally drop the principal index.

Attributes used for indexing must be written to the session before the repository saves it. If `tenantId` or `clientType` changes, the repository must observe that change to update index membership. Never use a raw client-supplied value as tenant identity without verifying it against authentication or trusted server data.

When querying a custom index, pass the exact index name:

~~~java
Map<String, ? extends Session> tenantSessions =
        sessions.findByIndexNameAndIndexValue("tenantId", "tenant-42");
~~~

A tenant index can span many sessions across many users. Therefore, query results must still be checked against the caller's tenant scope and authorization.

## 9. Updating Indexes When the Session ID Changes

A session ID can rotate after authentication to prevent session fixation, or when the application explicitly changes the session identifier. Because indexes typically store session IDs as members, ID rotation must be coordinated by the repository with its index data.

Do not delete the old session manually and add the new session ID to a Redis set via separate commands. Use the Servlet, Spring Security, or repository ID rotation API in the supported manner. The repository must preserve the link between the session and its indexes when the identifier changes.

In tests, verify that:

1. Before ID rotation, principal queries return the old session.
2. After ID rotation and saving succeed, the session is found under the new ID.
3. The old ID can no longer be used to access the session.
4. Principal or custom indexes still return the session accurately.
5. ID rotation does not lose valid session attributes.

ID rotation and principal changes are two distinct mutations. A session can rotate its ID while keeping the same principal—membership must switch to the new session ID while the principal value stays constant. Conversely, a principal can change while the ID stays constant—membership must move from the old index to the new index. A security policy may require both simultaneously.

## 10. Handling Concurrent Updates

Two requests sharing the same session can load the same initial state and update it concurrently. For instance, request A changes the principal from `alice` to `bob` while request B updates tenant or client type. If updates are saved from stale snapshots, the final state may be unexpected or indexes may no longer reflect intended application state.

Ways to reduce risk:

- Avoid performing multiple independent identity mutations concurrently on the same session.
- Consolidate `Authentication` and related attribute updates inside a single controlled authentication flow.
- When switching accounts, consider invalidating the old session and creating a fresh session per policy.
- Use transactions or appropriate synchronization for business data outside the session.
- Clearly define how concurrent logout and in-flight session updates are handled.
- Test two concurrent requests sharing a session, including principal updates and session deletion.

Do not use session indexes as business synchronization locks. Indexes are optimized for lookup, not as lock primitives or application-wide transaction managers.

## 11. Monitoring and Reconciling Indexes

Indexes should be monitored like any other data structure. Useful metrics include:

- Number of sessions currently indexed per principal.
- Count of query results with no corresponding live session.
- Failed principal or custom index updates.
- Lag from when a session changes identity until index queries reflect the change.
- Orphaned members detected and purged.
- Session revocations by principal and their outcomes.

If custom indexes live in a separate application-managed store, keep metadata to enable reconciliation. A reconciliation job can compare the index registry against the session repository in batches, detect missing session IDs, and purge stale memberships. Design the job with batch limits and safe concurrent execution.

Do not routinely scan the entire Redis keyspace in production to inspect indexes. Use repository APIs, metrics, and scoped reconciliation jobs. When inspecting internal Redis structures during investigations, follow controlled operational procedures aligned with the running version.

## 12. Testing Index Creation, Updates, and Deletion

An integration test suite should use a real Redis instance or compatible test environment to verify `RedisIndexedSessionRepository` behavior. Mocked repositories can test service logic but do not prove Redis indexes are updated properly.

Scenarios to test:

1. Create an unauthenticated session and verify principal lookup does not return it.
2. Save `SecurityContext` for `alice` and verify `alice`'s index contains the session ID.
3. Switch `Authentication` to `bob`, save the session, and verify `alice`'s index no longer contains it while `bob`'s index does.
4. Create two sessions for `alice` and verify lookup returns both.
5. Delete one session and verify only that session's membership is removed.
6. Delete all sessions for a principal and verify the repository can no longer restore them.
7. Rotate the session ID and verify the index reflects the new ID.
8. Let a session expire and verify index behavior according to expiration notification settings.
9. Disable or delay the expiration listener to test reconciliation behavior.
10. Update custom indexes such as `tenantId` and `clientType`, verifying old values are removed and new values added.
11. Send concurrent requests modifying principal and other attributes to catch race conditions.
12. Verify requests carrying a revoked session cannot continue accessing resources even if auxiliary data or index cleanup is still pending.

Test both the `FindByIndexNameSessionRepository` API and end-to-end HTTP flows through `SessionRepositoryFilter`. That confirms session attributes are persisted, resolvers read principals properly, and repositories update indexes after requests complete.

## 13. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Updating only the session hash and skipping the index | Principal queries return missing or stale results | Let the repository manage indexes via official APIs |
| Replacing the resolver and forgetting the principal resolver | Loses ability to look up sessions by user | Combine the principal index with custom indexes |
| Deleting sessions via direct Redis commands | May leave behind dangling indexes or expiration metadata | Call `deleteById` through the repository |
| Using user ID to wipe all indexes when signing out one device | Other devices' sessions are affected | Revoke by specific session ID |
| Trusting the index as an authentication source | Expired or revoked sessions may be mistaken for valid | Verify session and permissions on every request |
| Failing to handle principal changes | Sessions remain listed under the old identity | Save the updated `SecurityContext` and verify index updates |
| Failing to test ID rotation | Index may point to old ID or clients keep sending old ID | Test ID rotation via framework and repository APIs |
| Allowing concurrent identity mutations | Index state can become inconsistent | Serialize identity transitions and test concurrency |

## 14. Recommended Operational Workflow

When designing session indexes, decide upfront which values truly require querying. Principal name is typically a useful default index. Tenant or client type should only be added when there is a clear query need and values come from a trusted source.

Recommended workflow:

1. Choose `RedisIndexedSessionRepository` when indexed lookups are needed.
2. Configure the default principal resolver or an intentional composite resolver.
3. Persist identifying attributes into the session through Spring Security/Servlet mechanisms.
4. Let the repository create and update memberships whenever sessions are saved.
5. Use repository APIs to look up and delete sessions.
6. Test principal transitions, session ID rotation, logout, and expiration.
7. Monitor indexes and add reconciliation if the application manages custom external indexes.
8. Keep authentication and authorization independent of index query results.

When tasked with revoking all sessions for an account, define the revocation cutoff clearly and handle concurrently created sessions. Depending on requirements, combine principal-based session lookups with an account-level revocation state or security version checked on every request. Simply deleting IDs found in a single pass may be insufficient if the user can still create new sessions while revocation is in progress.

## Conclusion

`RedisIndexedSessionRepository` uses indexes to map principals or resolver-extracted attributes to session IDs. Whenever sessions are created, authenticated, reassigned to a new principal, rotated in ID, or deleted, the repository maintains the corresponding memberships. Applications should query through `FindByIndexNameSessionRepository` and delete through `SessionRepository`, avoiding direct manipulation of internal Redis structures. For custom indexes, preserve the principal resolver, persist session updates completely, handle concurrency, monitor orphaned entries, and test expiration thoroughly. Indexes accelerate session lookup; repository state and Spring Security remain the authority deciding whether a session is valid and authorized.
