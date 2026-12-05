# `FindByIndexNameSessionRepository` and the Principal Index Name

In applications with many users and concurrent login sessions, you sometimes need to find all sessions belonging to a user. For example, when a user changes their password, operations may want to revoke old sessions; when enforcing device limits, the application needs to know how many sessions a user currently has; or an admin console may need to list active sessions. With `SessionRepository` alone, the application primarily looks up and deletes sessions by session ID. `FindByIndexNameSessionRepository` extends that capability by looking up sessions by an index.

With Spring Session Redis, `RedisIndexedSessionRepository` supports the principal index to look up sessions by username. The standard index name is `FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME`, whose string value is `principalName`. This lesson covers the repository contract, how the principal is extracted from Spring Security or set manually, how to query and revoke sessions, and limitations around consistency, index lifecycle, and security.

## 1. Why Look Up Sessions by Principal?

Each session has its own identifier, such as `session-id-...`. That identifier works well when a browser or client sends a cookie or header for the server to restore that specific session. However, a single user can have multiple sessions:

- Signing in on a laptop and a phone.
- Opening a regular browser window and a private browsing window.
- Signing in from multiple browsers or devices.
- Maintaining multiple sessions across different applications or clients.

If the application stores user-to-session relationships only in a separate business table, it must synchronize that table manually with the session lifecycle. Spring Session provides an abstraction so repositories can index sessions by lookup attributes. With the principal index, the application can find sessions associated with a username without knowing the session IDs in advance.

Common use cases:

| Use Case | How the Principal Index Is Used |
| --- | --- |
| Limiting concurrent sessions | Count the sessions currently found for the principal and apply the limit policy |
| Signing out from all devices | Find the principal's sessions and delete each session by ID |
| Revoking sessions after a password change | Find remaining user sessions and invalidate them per policy |
| Incident investigation | Look up sessions associated with an account to support authorized investigations |
| Session management page | Display selected metadata, such as access time and expiration, without exposing session IDs to end users |

The principal index is an index for locating sessions. It does not replace authentication, authorization, or a user database.

## 2. The `FindByIndexNameSessionRepository` Contract

`FindByIndexNameSessionRepository<S extends Session>` extends `SessionRepository<S>`. In addition to create, save, find-by-ID, and delete-by-ID operations, this interface adds a method to find sessions by index name and index value:

```java
Map<String, S> findByIndexNameAndIndexValue(
        String indexName,
        String indexValue);
```

The returned map has the structure:

- **Key:** session ID.
- **Value:** the corresponding session object.

The interface defines the standard constant:

```java
String PRINCIPAL_NAME_INDEX_NAME = "principalName";
```

It also provides a convenience method:

```java
default Map<String, S> findByPrincipalName(String principalName) {
    return findByIndexNameAndIndexValue(
            PRINCIPAL_NAME_INDEX_NAME, principalName);
}
```

Therefore, the following two calls have the exact same meaning for the principal index:

```java
repository.findByPrincipalName("alice");

repository.findByIndexNameAndIndexValue(
        FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        "alice");
```

Prefer `findByPrincipalName` when the goal is looking up by principal name. Use the general method when querying another index type supported by the implementation.

Not every `SessionRepository` implementation supports indexed lookups. When this capability is needed, you must use a bean implementing `FindByIndexNameSessionRepository`, such as `RedisIndexedSessionRepository`. If the application only injects `SessionRepository`, the compiler will not expose the index lookup methods.

## 3. What Does the Principal Index Name Mean?

`PRINCIPAL_NAME_INDEX_NAME` is the standard index name used by the repository to store the mapping between a principal name and its sessions. The constant's value is `principalName`; reference the constant instead of typing the raw string to avoid typos and keep code aligned with the API.

In a Spring Security application, the principal is typically the authenticated user. `Authentication#getName()` returns the principal name that the application uses in the `SecurityContext`. For example, if a user authenticates with username `alice`, the indexed value can be `alice`.

With the Redis indexed repository, `PrincipalNameIndexResolver` can derive the principal name from the Spring Security context stored in the session. The default resolver looks for authentication details in the `SPRING_SECURITY_CONTEXT` attribute and reads the name from `Authentication`. If the application does not use Spring Security or uses a custom principal model, you can set the principal index attribute directly in the session.

What must remain consistent is that the indexed value matches the value used when querying. If you store `Alice@example.com` but query `alice@example.com`, the result may be empty because index matching is typically exact. If a login name can change, consider using a stable principal identifier rather than an editable display name.

## 4. Letting Spring Security Provide the Principal Name

In an application using Spring Security, after authentication succeeds, the `SecurityContext` is typically stored in the session under the `SPRING_SECURITY_CONTEXT` attribute. Spring Session Redis's default principal index resolver can read `Authentication` from this attribute and index by `Authentication#getName()`.

High-level flow:

```mermaid
flowchart TD
    A[User authenticates] --> B[Spring Security creates Authentication]
    B --> C[SecurityContext is saved in HttpSession]
    C --> D[Spring Session saves session]
    D --> E[PrincipalNameIndexResolver reads Authentication]
    E --> F[Index principalName in Redis]
    G[findByPrincipalName] --> F
    F --> H[Map session ID -> Session]
```

Example Spring Boot configuration with Redis sessions:

```yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
  session:
    redis:
      namespace: account-app:session
    timeout: 30m
```

When a project uses compatible dependencies and configuration for the Redis indexed repository, Spring Session can auto-configure the repository and default principal index resolver. The actual repository class name depends on how Redis sessions are enabled and the Spring Session version; verify the runtime bean during deployment. You do not need to write the principal attribute manually if the resolver already reads `SecurityContext` properly.

For indexing to work, `SecurityContext` must actually be persisted in the session and readable by the repository when saving or updating the session. If the application uses stateless authentication, never creates an `HttpSession`, or configures Spring Security not to save `SecurityContext` into the session, there will be no session principal to index. In that case, `findByPrincipalName` cannot find sessions from a request-only `Authentication`.

## 5. Setting the Principal Name Manually in the Session

If the application does not use Spring Security or needs to specify the principal name explicitly, store the attribute under the standard index name in `HttpSession`:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class SessionPrincipalController {

    @PostMapping("/session/associate-principal")
    public void associatePrincipal(HttpServletRequest request) {
        HttpSession session = request.getSession();
        String stablePrincipalName = "user-204";

        session.setAttribute(
                FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
                stablePrincipalName);
    }
}
```

In a real application, `stablePrincipalName` must come from a server-verified identity. Never accept an arbitrary principal name from a request body or query parameter and attach it to the session, as a caller could bind their session to another account. The example endpoint only illustrates setting the attribute; a real endpoint must be protected by authentication and authorization.

Once the attribute is set, Spring Session persists the change during the request lifecycle. With the Redis indexed repository, the index resolver reads the `principalName` attribute and creates the corresponding index entry. If the principal changes, the repository must update the index association to match the new session state; be sure to test both principal updates and session deletion.

Do not store an entire `User` object, custom `Authentication`, or unnecessary personal data just for indexing. A stable string identifier is enough. Avoid using email addresses or phone numbers if they can change or are subject to personal data minimization requirements.

## 6. Querying Sessions by Principal

You can inject the `FindByIndexNameSessionRepository` abstraction so services can query without depending directly on a Redis-specific class:

```java
import java.util.Map;

import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;

@Service
public class UserSessionLookupService {

    private final FindByIndexNameSessionRepository<? extends Session> sessions;

    public UserSessionLookupService(
            FindByIndexNameSessionRepository<? extends Session> sessions) {
        this.sessions = sessions;
    }

    public Map<String, ? extends Session> findSessions(String principalName) {
        return sessions.findByPrincipalName(principalName);
    }
}
```

The service returns a map of session ID → session. Because the map keys are session IDs, never return this map directly over a REST API or write it to logs. Instead, map it to a DTO containing only necessary fields and no secrets, such as creation time, last accessed time, or maximum inactive interval.

Usage example:

```java
Map<String, ? extends Session> userSessions =
        sessions.findByPrincipalName(authentication.getName());

int activeSessionCount = userSessions.size();
```

In real controllers or services, obtain the principal from an `Authentication` verified by Spring Security rather than accepting an arbitrary username from the client for session management operations. If an administrator looks up another user's sessions, the endpoint must check administrative permissions first.

## 7. Revoking All Sessions for a Principal

A common use case is signing out from all devices at the user's request or after a security incident. You can look up sessions by principal and call `deleteById` for each session:

```java
import java.util.Map;

import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;

@Service
public class SessionRevocationService {

    private final FindByIndexNameSessionRepository<? extends Session> sessions;

    public SessionRevocationService(
            FindByIndexNameSessionRepository<? extends Session> sessions) {
        this.sessions = sessions;
    }

    public int revokeAll(String principalName) {
        Map<String, ? extends Session> found =
                sessions.findByPrincipalName(principalName);

        int count = found.size();
        for (String sessionId : found.keySet()) {
            sessions.deleteById(sessionId);
        }
        return count;
    }
}
```

This is an example of a service-layer operation; callers must authenticate the user and enforce authorization. Never expose session IDs or allow users to pass arbitrary session IDs for deletion. For full sign-out requests, the principal must come from the authenticated identity or an authorized administrative action.

If the application needs to keep the current session alive while deleting all others, read the current session ID from the server-side request, skip that ID in the loop, and delete only the remaining ones. Do not return the current ID in the response. Also consider race conditions: a new login request could create a session after the list was queried. For strict post-incident revocation requirements, you may need an additional per-user revocation state or token version at the authentication layer so new and old sessions cannot continue operating contrary to policy.

## 8. Limiting Concurrent Sessions

The principal index supports implementing session limit policies, such as at most three devices per account. A basic workflow is:

1. Obtain the principal name from `Authentication`.
2. Look up sessions by principal.
3. Apply the policy when creating a new session: reject, delete the oldest session, or prompt the user to choose which session to terminate.
4. Save the new session and verify the outcome.

However, simply calling `findByPrincipalName().size()` and comparing it against the limit does not guarantee accuracy under concurrent login requests. Two requests can both read the current count as two and both create a third and fourth session. The principal index does not by itself provide transactions or distributed locks across the count-check-create sequence.

If the limit is a mandatory requirement, combine it with an appropriate synchronization mechanism—such as a per-principal distributed lock, an atomic counter/transaction in a datastore, or Spring Security's concurrent session control integrated with `SpringSessionBackedSessionRegistry`. Design lock hold times, error handling, and recovery if a process crashes while holding control. Do not use a single-JVM `synchronized` block to enforce a policy across multiple instances.

## 9. How Indexes Are Updated and Cleaned Up

When a session is saved, the repository uses an `IndexResolver` to determine index name/value pairs. For the principal index, a typical pair is:

```text
index name  = principalName
index value = user-204
```

The Redis indexed repository maintains session data and index structures so lookups by principal are possible. When a session changes its principal or is deleted, the index association must be updated or removed. When a session expires, index cleanup depends on the repository's expiration event and cleanup mechanism.

Do not depend on internal Redis key names or modify index keys manually with Redis commands. Storage layouts can change across versions; direct manipulation can leave sessions existing without index entries or index entries pointing to invalid sessions. Use the `FindByIndexNameSessionRepository` API and let the repository manage its own structures.

Cleaning up expired sessions and indexes may not happen at the exact instant TTL reaches zero. Redis expiration events can be delayed; keyspace notification configuration and Redis service capabilities affect event delivery. Therefore, query results should be treated as the sessions found by the repository at query time, not a transactional guarantee of simultaneous state across all nodes.

## 10. Security and Privacy in Principal Lookups

Because the principal index allows locating multiple sessions for an account, endpoints using it can become an account takeover or tracking vector if authorization is missing.

- Only allow users to view or revoke their own sessions, unless the caller has explicit administrative privileges.
- Obtain the principal from an authenticated `Authentication`; never trust a client-supplied principal name.
- Never log session IDs; the keys of the returned map are session IDs and must be treated as secrets.
- Never return session IDs, cookies, or full session attributes from administrative APIs.
- Display only necessary metadata, and consider masking IP addresses, user agents, or device details if present.
- Never use the principal index as proof that a current request is authenticated; requests must go through normal authentication.
- Use a stable principal identifier without unnecessary sensitive information.

If the principal is an email, username, or employee ID, consider identifier changes and tenant isolation requirements. Two tenants could share the same username. In multi-tenant systems, use a unique principal name that includes tenant identity or design a dedicated index with unique namespacing or values. Never use an ambiguous username to revoke sessions system-wide.

## 11. Testing the Principal Index

Tests should cover index creation, querying, principal updates, and cleanup:

1. Create a session and set `principalName` to a stable test value.
2. Save the session via the repository.
3. Call `findByPrincipalName` with the exact value and confirm the session appears.
4. Call with different casing or a different principal and verify results match the implementation's matching rules.
5. Update the principal attribute, save again, and confirm the old association is no longer returned while the new one is found.
6. Delete the session and confirm queries no longer return the deleted session.
7. Let a session expire and verify index cleanup behavior in a Redis test environment.
8. Create multiple sessions for the same principal and verify the map returns all sessions still recognized by the repository.
9. Send concurrent session creation requests to verify session limit policies do not rely on false atomicity assumptions.

For integration tests, use a dedicated Redis instance via Testcontainers or an isolated test environment. `MapSessionRepository` does not validate Redis index behavior because it does not implement the same index structures. When testing Spring Security, sign in through the real authentication flow to verify `SPRING_SECURITY_CONTEXT` is saved and the resolver extracts `Authentication#getName()`.

## 12. Common Mistakes

- **Injecting `SessionRepository` and calling `findByPrincipalName`:** the base interface lacks this method; use `FindByIndexNameSessionRepository`.
- **Using the wrong index name:** manually typing a string other than `principalName`; use `PRINCIPAL_NAME_INDEX_NAME`.
- **Assuming every session has a principal:** unauthenticated sessions, stateless requests, or unsaved `SecurityContext` instances may lack a principal index.
- **Believing Redis indexes automatically know users:** the resolver can only index information present in the session or configured mechanisms; it does not query your user database.
- **Using an unstable username:** username changes or casing differences can cause queries to miss expected sessions.
- **Logging the returned map:** map keys are session IDs and must be protected like credentials.
- **Treating an index query as a transaction:** indexing does not make counting and creating sessions atomic across multiple instances.
- **Modifying Redis index keys manually:** can desynchronize session data and indexes; use the repository API.
- **Skipping endpoint authorization:** looking up another user's principal can leak session metadata or allow unauthorized session revocation.

## 13. Deployment Checklist

Before using the principal index in production, confirm:

- [ ] The runtime bean actually implements `FindByIndexNameSessionRepository`.
- [ ] Index lookups use `FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME`.
- [ ] Principal names come from an authenticated `SecurityContext` or are set manually from a trusted source.
- [ ] Index values are stable, consistent, and tenant-scoped if required.
- [ ] Sessions are saved to the repository after the principal attribute or `SecurityContext` is set.
- [ ] `findByPrincipalName` queries return the expected session set in Redis integration tests.
- [ ] Session deletion and expiration are verified together with index cleanup.
- [ ] Session IDs and sensitive session attributes are neither logged nor returned.
- [ ] Session lookup and revocation endpoints enforce proper authorization.
- [ ] Session limit policies handle concurrent logins and cross-instance race conditions.

## 14. Knowledge Check

You have mastered this material if you can answer:

- What capability does `FindByIndexNameSessionRepository` add compared to `SessionRepository`?
- What is the value of `PRINCIPAL_NAME_INDEX_NAME`, and why should you use the constant?
- What type does `findByPrincipalName` return, and what do the map keys represent?
- How does Spring Session extract the principal name from a Spring Security context?
- When do you need to set the `principalName` attribute manually in a session?
- Why doesn't the principal index by itself provide transactional guarantees for concurrent session limits?
- What information must be protected when displaying or revoking a user's sessions?

`FindByIndexNameSessionRepository` enables applications to locate sessions by an indexed attribute. With the Redis indexed repository, the standard principal index lets you query sessions by username and support session management use cases. To use it properly, ensure principals are stored in sessions in a form the resolver understands, query with the exact index name and value, and treat results as sensitive data across all operational paths.
