# Looking Up by Principal and Revoking Multiple Login Sessions

A user can be logged in across multiple browsers, devices, or application windows. When changing a password, suspecting account compromise, assisting with a support incident, or fulfilling an admin request to log out all devices, the application must find all sessions belonging to that principal and revoke them. Spring Session supports this via `FindByIndexNameSessionRepository`, a repository capable of looking up sessions by index, the most important of which is the principal name.

Looking up and deleting sessions are sensitive operations. If principals are not indexed properly, a logout-all feature may miss sessions. If data is deleted directly in Redis or the database, secondary indexes may still reference deleted sessions. If multiple nodes or requests create and revoke sessions concurrently, a new session can appear right after the lookup. This lesson covers principal indexing, looking up and revoking multiple sessions via Spring Session APIs, integrating with Spring Security, and testing concurrency cases.

## 1. Principal and Session ID Are Two Different Concepts

A principal represents an authenticated identity, usually a username or stable account identifier. A session ID is a random token the client sends back so the server can locate session state. One principal can own multiple session IDs:

~~~text
principal: alice@example.test
  |-- session ID: random-A  (desktop browser)
  |-- session ID: random-B  (mobile phone)
  |-- session ID: random-C  (another browser)
~~~

Do not derive usernames from session IDs, and do not embed usernames into session IDs. The repository needs a secondary index linking a principal to its corresponding sessions. When querying, the application passes the principal name to the repository and receives sessions matching that index.

`FindByIndexNameSessionRepository` extends `SessionRepository` to provide index-based lookups. The main contract includes:

- `PRINCIPAL_NAME_INDEX_NAME`: standard index name for looking up sessions by principal.
- `findByIndexNameAndIndexValue(indexName, indexValue)`: returns a map of sessions matching the index.
- `findByPrincipalName(principalName)`: convenience method for looking up by principal name.

The resulting map is keyed by session ID; values are `Session` objects. The application can use the keys to call `deleteById`, but should not expose them in API responses, logs, or support tickets.

## 2. Which Repositories Support Principal Lookup?

Not every `SessionRepository` provides a principal index. Check whether the concrete repository type implements `FindByIndexNameSessionRepository`.

| Repository | Principal lookup support |
|---|---|
| `JdbcIndexedSessionRepository` | Supports principal indexing via principal data in the JDBC schema |
| `RedisIndexedSessionRepository` | Supports principal indexing via index structures in Redis |
| Minimal repository implementing only `SessionRepository` | Has no index lookup API unless extended |
| Custom repository | Must maintain its own indexes and implement the corresponding contract |

With JDBC, the `SPRING_SESSION` table has a `PRINCIPAL_NAME` column in the indexed repository schema along with an appropriate database index for lookups. With the Redis indexed repository, the principal index is managed alongside the session lifecycle. If using a non-indexed Redis repository, you cannot assume `findByPrincipalName` is available.

Do not write direct SQL or Redis queries just because the storage layout looks simple. The repository knows how to keep session records, attributes, and secondary indexes in sync; operating through its API preserves that logic.

## 3. Where Does the Principal Come From?

When using Spring Security with Servlet sessions, authentication state is normally stored in the `SPRING_SECURITY_CONTEXT` attribute. Spring Session's `PrincipalNameIndexResolver` can extract the principal name from `SecurityContext` for indexing. As a result, the application does not need to manually add the username to the session in standard authentication flows when the repository uses an appropriate resolver.

Cases where the index may fail to be created:

- The application uses custom authentication that does not store `SecurityContext` in a format the resolver recognizes.
- A session is created manually in a test without a `SecurityContext` attribute.
- The application uses a custom repository with an unconfigured index resolver.
- The principal is added after the session was already persisted, and the update has not been saved yet.
- The principal name changes or is normalized differently between write time and lookup time.

With custom authentication mechanisms, the application can set the principal index value explicitly:

~~~java
session.setAttribute(
    FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
    principalName
);
~~~

This is the index attribute for repositories that support principal lookup. Use a stable, non-oversensitive value that is consistent across all nodes. Avoid mutable display names or unnormalized email addresses if the system has a more stable user ID.

### 3.1. Normalizing Principal Names

Index lookups are usually exact value matches rather than fuzzy searches. If `Alice@example.test` is stored at write time while `alice@example.test` is queried at revocation time, results may differ depending on the store's comparison rules.

Pick one canonical rule:

- Use an immutable user ID if the system has one.
- If using username/email, apply the same normalization rule both when writing the index and when querying it.
- Do not arbitrarily change letter casing if the system treats it as case-sensitive.
- Handle Unicode and whitespace according to the application's identity policy.
- When a username changes, define how to update or alias old sessions.

Never take the principal name directly from a user-supplied query parameter to revoke sessions. Administrative actions must derive the target principal from an authenticated request and verify administrative permissions.

## 4. Principal Indexing Across the Session Lifecycle

A principal index is only useful if updated consistently when a session is created, saved, changes principal, is deleted, or expires.

| Event | What should happen to the principal index |
|---|---|
| Session created before login | No principal yet or not yet indexed |
| Authentication succeeds | Index is added under the new principal |
| Session saved after authentication | Repository persists the corresponding index |
| Principal changes | Old index is removed and new index is added |
| Logout of a single session | Session and associated index are deleted |
| Logout of all sessions | Each session belonging to the principal is deleted via the repository |
| Session expires | Index must be cleaned up by the repository's mechanism |

A test that only creates a session and sets the attribute in memory does not prove the index was persisted. You must call `save(session)` per the repository contract and query via a fresh read.

In a real HTTP flow, check after the login request completes. `SecurityContext` may only be persisted at the end of the request; querying the index too early in the same moment may not reflect committed state.

## 5. Looking Up Sessions with `FindByIndexNameSessionRepository`

Example service accepting a repository that supports principal indexing:

~~~java
import java.util.Map;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;

@Service
public class PrincipalSessionQueryService {
    private final FindByIndexNameSessionRepository<? extends Session> sessions;

    public PrincipalSessionQueryService(
            FindByIndexNameSessionRepository<? extends Session> sessions) {
        this.sessions = sessions;
    }

    public int countSessions(String principalName) {
        Map<String, ? extends Session> found =
            this.sessions.findByPrincipalName(principalName);
        return found.size();
    }
}
~~~

The service returns only the count, not session IDs. In a real system, protect endpoints calling this service with proper authorization and prevent users from querying another account's principal.

If summary details are needed, return only the session count, rounded last-activity time, or device status stored separately by the application. Never return all `Session` attributes; they may contain `SecurityContext`, tokens, or personal data.

### 5.1. Treating the Result Map as a Snapshot

The result of `findByPrincipalName` is the set of sessions found by the repository at query time. It is not a lock freezing state throughout processing. Another request can create a new session right afterward, or a session can expire while the service is processing.

Therefore, never interpret `found.size()` as the absolute count of sessions for a principal at all instants. It is a snapshot for querying and policy-driven handling.

## 6. Revoking All Sessions of a Principal

To revoke the discovered sessions, call `deleteById` on the repository:

~~~java
import java.util.ArrayList;
import java.util.Map;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;

@Service
public class PrincipalSessionRevocationService {
    private final FindByIndexNameSessionRepository<? extends Session> sessions;

    public PrincipalSessionRevocationService(
            FindByIndexNameSessionRepository<? extends Session> sessions) {
        this.sessions = sessions;
    }

    public int revokeAll(String principalName) {
        Map<String, ? extends Session> found =
            this.sessions.findByPrincipalName(principalName);
        var ids = new ArrayList<>(found.keySet());
        for (String id : ids) {
            this.sessions.deleteById(id);
        }
        return ids.size();
    }
}
~~~

This example shows the core idea: look up by principal, extract internal session IDs from the map, and delete each session through the repository API. Do not return the list of IDs externally. The return value is only the count of sessions selected for revocation; if you need an exact count of successful deletions, design the result around repository semantics and per-operation error handling.

`deleteById` is the repository API for deleting sessions. Do not delete rows directly from `SPRING_SESSION` while leaving `SPRING_SESSION_ATTRIBUTES` behind, and do not delete Redis keys with `DEL` if the repository also manages a principal index, expiry index, or events. The repository must have the opportunity to update all related structures.

### 6.1. Revoking the Current Session

Logging out the active session is usually done through `HttpSession.invalidate()` or Spring Security's logout handler. That ties into the current request and lets the framework handle cookies, `SecurityContext`, and associated events according to configuration.

Revoking sessions from an administrative tool differs from logging out the current session. An administrative service does not hold each device's request `HttpSession`; it uses the repository to find and delete sessions by principal.

Do not use an administrative logout-all operation as a replacement for the standard logout endpoint. The two flows have different purposes and access permissions.

## 7. Integrating with Spring Security Concurrent Session Control

Spring Security provides a mechanism to cap concurrent login sessions via `maximumSessions`. For this mechanism to work across multiple instances using Spring Session, a `SessionRegistry` backed by the shared repository is required.

`SpringSessionBackedSessionRegistry` is Spring Session's implementation of Spring Security's `SessionRegistry`, using `FindByIndexNameSessionRepository` as its session data source. Example configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.session.security.SpringSessionBackedSessionRegistry;

@Configuration
public class SessionRegistryConfiguration {
    @Bean
    SpringSessionBackedSessionRegistry<? extends Session> sessionRegistry(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        return new SpringSessionBackedSessionRegistry<>(repository);
    }
}
~~~

Then plug the registry into Spring Security Servlet configuration:

~~~java
http.sessionManagement(session -> session
    .maximumSessions(2)
    .sessionRegistry(sessionRegistry)
);
~~~

Configuration APIs may differ slightly across Spring Security versions. Use your project's DSL and ensure `SpringSessionBackedSessionRegistry` is wired instead of a single-node in-memory registry.

With `maximumSessions(2)`, Spring Security enforces a limit of two sessions per principal. The policy when a third login occurs depends on configuration:

- Under the common default, the older session can be marked expired and rejected when its next request passes through concurrent session checks.
- When `maxSessionsPreventsLogin(true)` is enabled, the new login is rejected once the limit is reached.

Test the exact policy required by the product. Do not assume marking a session expired and deleting the session from the repository are the same operation.

### 7.1. Limitations of `SessionRegistry`

`SpringSessionBackedSessionRegistry` supports looking up sessions by principal through the repository. However, repository indexes usually do not support enumerating every principal in the system. Do not build an admin dashboard assuming `getAllPrincipals()` returns all users if the implementation does not support enumeration.

Concurrent session control also does not replace account revocation, password changes, or token revocation in external systems. It manages web sessions stored in the corresponding repository.

## 8. Logout-All Is a Multi-Step Operation, Not Atomic by Default

The `revokeAll` method above runs one query and then calls `deleteById` for each session. This is a multi-operation workflow. Do not assume all deletions happen inside a single distributed transaction or an atomic command.

Several situations can happen:

- Deleting three sessions succeeds, but the fourth fails due to temporary store unavailability.
- The user logs in on another node after the principal query finished.
- An in-flight request holds a session snapshot and attempts to save it after the session was deleted.
- A session expires naturally between lookup and deletion.
- A secondary index has not updated yet under the backend's event/cleanup mechanism.

Therefore, the administrative API should define a clear policy:

- Report success when revocation of the entire snapshot has been requested, and record individual failures if any occur.
- Apply bounded retries for transient store errors.
- Audit the total number of sessions found, successful deletions, and failures—without logging IDs.
- Provide reconciliation if the backend can leave stale indexes.

If the business requirement is that no request for the account may continue after this point, deleting only the session snapshot may not be enough.

## 9. Preventing New Sessions from Appearing During Logout-All

Consider this sequence:

1. An administrator starts logout-all for principal Alice.
2. The repository returns three indexed sessions.
3. Alice logs in on node B and creates a fourth session.
4. The service deletes the three IDs in its snapshot.
5. The fourth session remains active.

This is a race between listing sessions and creating a new session. For logging out currently active sessions, snapshot semantics may be acceptable if documented clearly. For absolute revocation requirements, an authoritative account-level mechanism is required.

### 9.1. Session Generation or Security Version

One design stores a `sessionGeneration` or `securityVersion` on the account record:

- When creating a session after authentication, save the current generation into the session.
- On logout-all, increment the account's generation via an atomic update.
- On every authenticated request, compare the generation in the session with the account's current generation.
- If they differ, reject the request and invalidate the session.

Example logic:

~~~java
long currentGeneration = accountService.getSessionGeneration(userId);
Long sessionGeneration = (Long) session.getAttribute("SESSION_GENERATION");

if (sessionGeneration == null || sessionGeneration != currentGeneration) {
    session.invalidate();
    throw new SessionRevokedException();
}
~~~

This is illustrative logic for a validation filter/service. `session.invalidate()` in Servlet returns `void`; adapt the snippet to your application's session type and exception flow. Reading the generation must hit an authoritative source or a cache with proper invalidation guarantees. If a cache holds an old generation too long, revocation stops being immediate.

During logout-all, increment the generation before or in the same business transaction as the revocation state. Any concurrent session created with the old generation will be rejected on the next request. Sessions created after the generation increment receive the new generation.

### 9.2. Combining Generation Checks with Session Deletion

Generation checks block old sessions even if an index lookup misses one. `findByPrincipalName` and `deleteById` remain useful for cleaning up data and reducing active sessions. The two mechanisms play different roles:

- Generation/version is the authentication barrier.
- Repository deletion cleans up sessions and indexes.

When strong revocation is required, do not rely solely on asynchronous events or timely notifications across all nodes. Sensitive requests must have a way to verify the session has not been revoked under the chosen consistency policy.

## 10. Revoking Sessions After Password Change or Suspected Compromise

Situations that commonly require revoking multiple sessions:

- User changes or resets their password.
- Administrator locks an account.
- Compromised credentials are detected.
- User chooses to sign out of all devices.
- Employee leaves the organization or loses access.

Recommended workflow:

1. Authenticate the requester and verify authorization to act on the target principal.
2. Normalize the principal using the same rule used for indexing.
3. If absolute revocation is required, increment the security version/session generation.
4. Look up sessions via `findByPrincipalName`.
5. Delete each session via `deleteById`.
6. Write an audit record with aggregate results and errors.
7. Revoke refresh tokens, API tokens, or sessions in external systems outside Spring Session.
8. Notify the user per security policy, without including session IDs.

Never return session IDs or cookies in administrative responses. Return only aggregate results such as the count of sessions targeted for revocation and processing status.

## 11. Integrating with JDBC and Redis

### 11.1. JDBC Indexed Repository

`JdbcIndexedSessionRepository` stores metadata in `SPRING_SESSION`, attributes in `SPRING_SESSION_ATTRIBUTES`, and has a principal name column to support lookups. When deleting through the repository, the implementation manages related records within its schema and transactions.

Checks:

- Schema/migrations match the exact Spring Session version.
- The principal name column and database index exist.
- The repository is configured with the appropriate index resolver.
- The application database account has read/delete permissions on the relevant tables.
- Rows in `SPRING_SESSION` are never deleted directly while leaving attributes behind.

If using a custom schema or renamed tables, ensure migrations preserve the principal index and corresponding repository queries.

### 11.2. Redis Indexed Repository

`RedisIndexedSessionRepository` maintains session data and secondary indexes in Redis. When deleting via the repository, it updates index structures according to the implementation.

Checks:

- All nodes use the same Redis namespace.
- Serializer configuration is compatible.
- The principal index is populated from `SecurityContext` or a custom index resolver.
- Redis keyspace notifications and event configuration meet version requirements if the application relies on expiration events.
- Redis ACLs permit all required repository operations.

Never use `KEYS` or pattern-based key deletion to log out a principal in production. Those commands can scan large datasets, accidentally delete another application's sessions, or leave stale index structures.

## 12. Securing Multi-Session Revocation Endpoints

A logout-all endpoint has wide impact. Distinguish two flows:

- A user logging out all of their own sessions.
- An administrator revoking sessions of another principal.

For self-service flows, take the principal from the authenticated `Authentication` rather than trusting a principal in the request body. For administrative flows, require a dedicated authority, check tenant/scope boundaries, and audit both the actor and the target.

Additional safeguards:

- Protect the endpoint with `POST` and appropriate CSRF protection for browser applications.
- Rate-limit requests to prevent abuse or heavy delete spikes.
- Do not accept an arbitrary principal in query parameters unless the user holds administrative privileges.
- Do not return details that reveal account existence or another principal's session counts.
- Write safe audit logs without cookies, session IDs, or tokens.
- Require re-authentication or MFA for high-impact revocations if policy demands it.

Never treat session deletion as a substitute for authorization checks. Every administrative action must be authenticated and authorized independently.

## 13. Testing Principal Lookup Repositories

Repository tests must prove indexes are genuinely created and queried:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;

class PrincipalSessionRepositoryTests {

    private final FindByIndexNameSessionRepository<? extends Session> repository;

    PrincipalSessionRepositoryTests(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        this.repository = repository;
    }

    @Test
    void findsSessionsByPrincipal() {
        var first = this.repository.createSession();
        first.setAttribute(
            FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
            "alice@example.test"
        );
        this.repository.save(first);

        var found = this.repository.findByPrincipalName("alice@example.test");
        assertThat(found).containsKey(first.getId());
    }
}
~~~

This example sets the principal index attribute explicitly to test the repository independently of the Spring Security authentication flow. When testing real login flows, verify the resolver extracts the principal from `SecurityContext` and the index exists after the authentication request finishes.

This test needs repository integration with a real Redis/JDBC store or Testcontainers. With a mocked repository, the test only proves the service calls the right method; it does not prove the backend index works.

## 14. Testing Multi-Session Revocation

Create at least two sessions for the same principal and one session for another principal:

1. Create sessions A and B with principal Alice.
2. Create session C with principal Bob.
3. Save all through the repository.
4. Invoke the revocation service for Alice.
5. Confirm A and B are no longer found by ID.
6. Confirm querying principal Alice returns an empty map.
7. Confirm C still exists and Bob's lookup still finds it.

Assertions must check both session records and the principal index. If you only assert `findByPrincipalName` returns empty, the index might have been deleted while the session record remains. Conversely, the session might be deleted while a stale index still returns the old ID.

Never write test session IDs to logs. Hold IDs in test variables to assert `findById(id)` returns `null`.

## 15. Testing via HTTP and Spring Security

Repository tests do not prove the authentication flow indexes principals properly. Add HTTP integration tests:

- Log in principal Alice on client A and client B.
- Keep separate cookies for each client.
- Verify both requests are authenticated.
- Call the logout-all endpoint for Alice.
- Resend cookies A and B to a protected endpoint.
- Confirm those requests are no longer authenticated per policy.
- Log in Bob and confirm Bob's session is unaffected.

With `MockMvc`, you can test the Spring Security filter chain and session repository filter inside the application context. With a real test server, use a separate HTTP client per client to keep cookies isolated. Never share a cookie jar across clients, or the test may accidentally reuse a single session.

If using `maximumSessions`, also test:

- First login.
- Second login under the limit.
- Login exceeding the limit.
- Policy expiring the older session or preventing the new login.
- Subsequent request from the expired session.
- Behavior on another node.

## 16. Testing Multiple Instances

To verify revocation across multiple nodes:

1. Start nodes A and B with the same Redis/JDBC repository.
2. Log in Alice via A.
3. Log in Alice via B using a second client.
4. Query the principal from any node/service.
5. Revoke all sessions.
6. Send requests with both cookies to both A and B.
7. Confirm neither node continues accepting revoked sessions.

Do not enable sticky sessions in this test if the goal is verifying the shared repository. Every node must share the same namespace, schema, serializer, and principal index resolver.

Add a node-restart scenario: create a session on A, stop A, and use the cookie on B. After logout-all on B, verify the old cookie is rejected on every remaining active node.

## 17. Testing Races Between Login and Logout-All

This scenario is frequently overlooked:

- Thread 1 queries the principal and receives a map of sessions.
- Thread 2 logs in the same principal and saves a new session.
- Thread 1 deletes the sessions from the old map.

If you only check that the old map was deleted, the test can pass while the new session stays alive. Define the expected semantics:

| Requirement | How to test / expectation |
|---|---|
| Revoke current snapshot | Sessions present in the map at lookup time are deleted; new logins after the snapshot may remain |
| Absolute revocation via generation | Sessions created with an old generation are rejected even if saved after listing |
| Concurrent login control | Two concurrent logins across nodes do not exceed the policy limit |
| In-flight requests | Requests started before revocation cannot re-save an old session if strict revocation is required |

Use barriers/latches to control thread ordering. Do not use arbitrary sleeps, as race tests will become flaky and hard to reproduce.

## 18. Error Handling and Safe Retries

When revoking multiple sessions, some deletions may succeed before the store encounters an error. Service design should:

- Collect per-operation outcomes without logging IDs.
- Apply bounded retries for transient errors.
- Rely on `deleteById` following idempotent repository semantics; deleting an already-absent session must not create a new one.
- Never retry indefinitely when the database or Redis is down.
- If using generation counters, increment the generation atomically and record the audit entry even if cleanup fails partway.
- Provide a reconciliation job or support operation to finish cleanup.

Do not report that all devices were logged out if only part of the deletions succeeded and no generation barrier exists. Responses should distinguish between request recorded, sessions processed, and cleanup status when business accuracy is critical.

## 19. Metrics and Auditing

Useful metrics:

- Number of sessions found per principal, in aggregated form.
- Successful/failed session deletions.
- Principal index lookup latency.
- Unexpected empty index lookup counts after login.
- Concurrent-session limit violations.
- Redis/JDBC errors during revocation.
- Sessions rejected due to generation mismatch.

Never use principal names or session IDs as metric labels. Principals may be personal data and cause high cardinality. Use standardized operation, result, store type, environment, and error class labels.

Audit records can include:

- Actor (internal actor ID).
- Target principal in an organization-approved or pseudonymized form.
- Reason for revocation.
- Timestamp and correlation ID.
- Sessions found count, successful deletions count, and error count.

Never log cookies, session IDs, `Authorization` headers, or full session attributes in audit logs.

## 20. Common Pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| `findByPrincipalName` returns empty map after login | Repository does not support indexing or principal was not resolved | Check `FindByIndexNameSessionRepository`, `SecurityContext`, and index resolver |
| Sessions found in tests but not in production | Test manually sets principal index while production does not | Check authentication persistence and resolver configuration |
| Logout-all only removes one device | Only invalidates current session instead of querying principal index | Look up all IDs via `findByPrincipalName` |
| Session record remains after index is empty | Deleted index directly or uncoordinated cleanup | Use repository `deleteById` and reconciliation |
| Index retains old ID after deletion | Bypassed repository API or broken cleanup | Check repository implementation and event/index cleanup |
| Another node still accepts old cookie | Different namespace/store or stale request re-saved session | Align config and add version/generation checks |
| Concurrent login creates session after logout-all | Race between snapshot lookup and session creation | Use session generation/security version if strict revocation is needed |
| Concurrent session limit not enforced across nodes | Using an in-memory `SessionRegistry` | Use `SpringSessionBackedSessionRegistry` |
| Principal changes but old index remains | Forgot to remove old index when identity changes | Remove old index and add new index in the same save operation |
| Revocation endpoint allows deleting another account | Trusting principal from request or missing authority | Derive current principal from `Authentication` and enforce admin permissions |

## 21. Implementation Workflow

1. Confirm the active repository implements `FindByIndexNameSessionRepository`.
2. Confirm the principal index is resolved from `SecurityContext` or a normalized custom attribute.
3. Test real logins and confirm `findByPrincipalName` returns the expected sessions.
4. Use the repository API to delete each session; do not edit tables/keys directly.
5. Integrate `SpringSessionBackedSessionRegistry` if cross-node concurrent-session control is needed.
6. Decide whether logout-all is snapshot revocation or absolute revocation.
7. If strict revocation is required, add session generation/security version as an authentication barrier.
8. Protect endpoints with appropriate authentication, authorization, CSRF, and auditing.
9. Test multiple sessions, multiple principals, multiple nodes, concurrent logins, and store failures.
10. Monitor index lookups, deletion outcomes, and generation mismatches using metrics free of sensitive data.

Looking up by principal and revoking multiple login sessions relies on indexes, repositories, and authentication policies working together. `FindByIndexNameSessionRepository` provides principal-based session discovery; `deleteById` lets the repository update both session data and related indexes; `SpringSessionBackedSessionRegistry` lets Spring Security enforce session limits across multiple nodes. For absolute revocation during concurrent logins, add an authoritative generation/version check so every request detects that older sessions have been revoked.
