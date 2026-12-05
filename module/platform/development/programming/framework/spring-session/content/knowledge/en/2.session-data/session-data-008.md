# User Identity, Principal, and Session Lookup Index

In a Spring Session application, a single user can create multiple sessions across multiple browsers or devices. When you need to view which sessions a user currently has, limit concurrent sessions, or log out from all devices, the application needs a way to link the **authenticated identity** to the stored sessions. Spring Session supports this via a principal-based index in repositories implementing FindByIndexNameSessionRepository.

To use this mechanism properly, understand three concepts: a user is the application's business object; a principal is the identity used by the security mechanism for an authentication; and a session index is the lookup structure linking a principal to session IDs. They are related, but they are not the same piece of data.

## 1. How do user and principal differ?

A **user** is a business object managed by the application. A user record typically has a primary key, username, email, account status, profile, and related data. For example, the users table has a user with id = 42, username = linh.nguyen, and status ACTIVE.

A **principal** represents the authenticated subject in the security context. In Spring Security, this information usually resides inside Authentication. Authentication.getPrincipal() returns the principal object; Authentication.getName() returns the principal's identifying name according to the authentication implementation.

A principal can be:

- A UserDetails object containing the username and information needed for authentication.
- A custom application object, such as AppPrincipal.
- A string or another principal type depending on the authentication mechanism.

Thus, a principal does not have to be the entire User entity loaded from the database. An application can put only a stable identifier and minimal security-required details into the principal. When the full profile is needed, a service uses that identifier to query business data again.

For example, an authentication event can produce the following information:

| Component | Example value | Role |
|---|---|---|
| User entity | id = 42, username = linh.nguyen | Account record in the business domain |
| Principal | userId = 42 | Identity of the authenticated subject |
| Authentication.getName() | 42 | Identifying string provided by the security mechanism |
| Authorities | ROLE_USER, ORDER_READ | Permissions granted for this authentication |
| Session ID | A1...X9 | Identifier of a specific session |

Authentication.getName() is the key value when indexing by principal. If an application uses username as the principal name, the index searches by username. If usernames can change, lookups must handle renames or use a more stable identifier. In multi-tenant systems, ensure principal names cannot collide across tenants, for example by combining tenant ID and user ID under a normalized rule.

Do not use the session ID as a user ID. One account can have many session IDs; each ID represents only one specific session. Also do not use IP addresses or device information as the principal because they can change and do not prove identity.

## 2. How does Spring Security put the principal into the session?

In a stateful login model, Spring Security authenticates credentials and creates an Authentication. Next, the SecurityContext containing authentication details is saved according to the configured context storage mechanism. In session-based Servlet applications, the context is usually stored in the HTTP session so subsequent requests can restore the principal and authorities.

Spring Session replaces the container's default HttpSession storage mechanism with the configured repository, such as Redis or JDBC. Consequently, when SecurityContext is stored in the session and instances share the repository, a subsequent request can be handled by another instance and still restore the principal.

General flow:

    User submits login credentials
              |
              v
    Spring Security authenticates
              |
              v
    Create Authentication and SecurityContext
              |
              v
    Save SecurityContext into HTTP session
              |
              v
    Spring Session stores session in Redis / JDBC
              |
              v
    Repository updates principal index (if supported)

On the next request, the browser sends the cookie containing the session ID. Spring Session loads the session from the repository; Spring Security restores the SecurityContext; the application can obtain the principal to check permissions or query user data.

This flow depends on configuration. Stateless Spring Security applications, such as those authenticating each request with a bearer token, may not save SecurityContext into an HTTP session. In that case, you cannot assume the repository will find a session by that request's principal. The session index serves sessions that are actually stored and indexed by the repository.

## 3. What is the principal-based session lookup index?

Normally, a repository can load a session when given a session ID. However, certain administrative features need to go in the reverse direction: given a principal, find all sessions currently associated with that principal.

Spring Session defines FindByIndexNameSessionRepository, extending SessionRepository with lookup by index name and index value. The standard index for looking up by principal is provided by the constant:

**FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME**

Repositories that support principal index lookup can store associations between a principal name and its corresponding session IDs. When calling the lookup method with the standard index name and principal name, the repository returns a Map whose keys are session IDs and whose values are session objects.

Lookup example:

    Map<String, ? extends Session> sessions =
        sessionRepository.findByIndexNameAndIndexValue(
            FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
            principalName
        );

You must use a repository implementing FindByIndexNameSessionRepository, such as the supported Redis or JDBC repository in your Spring Session version. Simply having a generic SessionRepository bean is not enough to guarantee principal-based lookup exists. Check the repository type and index resolver configuration for your application version.

This index is an auxiliary lookup structure. It is not a users table, does not replace the session store, and is not a full-text search engine. Its primary purpose is finding sessions by a predefined identifier, typically the principal name.

## 4. How does Spring Session determine the principal name?

When the repository indexes a session, it needs to know which principal name value belongs to that session. Spring Session provides a resolver mechanism to extract this value. With Spring Security integration, the resolver can read SecurityContext stored in the session and retrieve the name from Authentication.

If the application uses a custom principal or custom authentication mechanism, verify that the resolver can read that principal. When not using Spring Security or when the default resolver cannot find the identity, the application can explicitly set the standard index attribute in the session after successful authentication:

    session.setAttribute(
        FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        principalName
    );

The principalName value must come from a trusted authentication result, never directly from a client-submitted parameter. Set this attribute only after the identity has been verified. If a session switches to another account or logs out while the session continues to be used, ensure the old principal information is updated or cleared according to the authentication lifecycle. If the entire session is invalidated on logout, the repository handles removing the session and its corresponding index entries according to its implementation.

A custom principal can expose a stable identifier:

    public record AppPrincipal(String userId, String username)
            implements AuthenticatedPrincipal {

        @Override
        public String getName() {
            return userId;
        }
    }

In this example, getName() returns an immutable user ID. If Authentication uses this principal object and the resolver extracts the name from Authentication.getName(), the index does not change merely because the user renames their username. The actual principal implementation must be compatible with the application's authentication mechanism and how Authentication is constructed.

Avoid stuffing an entire JPA entity into the principal or session unnecessarily. Entities can carry personal data, lazy associations, proxies, or stale state. A small, stable principal reduces serialized payload size, lowers compatibility risks when deploying new versions, and avoids retaining profile data in the session too long.

## 5. Looking up a user's sessions

A service can inject an index-capable repository and expose lookup operations. The following example illustrates API usage; the concrete session type depends on the repository configured in the application:

    @Service
    public class UserSessionService {

        private final FindByIndexNameSessionRepository<? extends Session>
                sessionRepository;

        public UserSessionService(
                FindByIndexNameSessionRepository<? extends Session>
                        sessionRepository) {
            this.sessionRepository = sessionRepository;
        }

        public Map<String, ? extends Session> findSessions(
                String principalName) {

            return sessionRepository.findByIndexNameAndIndexValue(
                FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
                principalName
            );
        }
    }

When invoking the service, the principal name should be obtained from the current Authentication for users viewing their own sessions:

    Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

    String principalName = authentication.getName();

For administrative features viewing someone else's sessions, the endpoint must verify administrative permissions and clearly enforce tenant boundaries. Do not allow a user to submit an arbitrary principal name to view session information of another account. Lookup results should also avoid returning raw session IDs to the browser without a clear business requirement, as a session ID is an authentication secret.

For example, account 42 is logged in on a laptop and a phone. The repository might return two entries:

| Key in result | Corresponding session | Illustrative device |
|---|---|---|
| SID-LAPTOP | First session | Laptop |
| SID-PHONE | Second session | Phone |

The application can use this list to display active sessions, enforce concurrent session limits, or let the user terminate another session. Information such as device name, browser, or login time is available only if the application explicitly stores it in the session or a separate data store; the principal index does not infer those details automatically.

## 6. Terminating sessions by principal

A common use case is logging out from all devices at the user's request or when an account is locked. After looking up sessions by principal, the application can delete each session by ID:

    Map<String, ? extends Session> sessions =
        sessionRepository.findByIndexNameAndIndexValue(
            FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
            principalName
        );

    for (String sessionId : sessions.keySet()) {
        sessionRepository.deleteById(sessionId);
    }

deleteById instructs the repository to delete the session with the corresponding ID. When a session is deleted, session data and index entries are managed by the repository according to its implementation. Verify the actual behavior of your repository, especially when multiple instances write or delete sessions concurrently.

This operation acts on the sessions found at query time. A device might log in again immediately afterward, or a new session might be created concurrently with deletion. Therefore, if business rules require revoking all sessions with strict guarantees under concurrency, combine the index with an account-level policy, such as lock status, authentication version, or a revocation check evaluated on every request. Deleting a list of sessions once does not prevent new sessions from being created.

Also define the exact scope of the action:

- **Log out current session:** invalidate the session attached to the current request.
- **Log out another device:** look up sessions for the principal and delete only the chosen session ID.
- **Log out all devices:** look up all sessions by principal and delete each one.
- **Lock account:** update account status and ensure subsequent requests can no longer stay authenticated solely via an old session.

These actions have distinct goals. Deleting sessions does not delete the user entity, delete the account, or change passwords or database permissions on its own.

## 7. Operational considerations

**Principals must be stable and normalized.** If using usernames, standardize casing, whitespace, and rename rules. If usernames can change, plan to update or revoke old sessions. In multi-tenant apps, include the tenant in the identifier scope so two users with the same username do not share an index bucket.

**The repository must support indexing.** Not every SessionRepository implementation provides principal-based queries. Choose an implementation supporting FindByIndexNameSessionRepository and configure the appropriate resolver. If writing a custom repository, implement creating, updating, and deleting index entries as well.

**The index depends on the session lifecycle.** Session expiration, deletion, or principal changes must update index links. With distributed repositories, TTL mechanisms, expiration events, and cleanup may run asynchronously. Query results are point-in-time snapshots; a session may expire or be deleted right after being returned. Administrative actions must handle sessions disappearing between listing and deletion.

**Do not treat the index as an authentication source.** Finding a session in the index does not mean the account is currently permitted access. The account may have been locked, permissions may have changed, or the session may have been revoked. Every request must still pass proper authentication and authorization; if immediate revocation is required, enforce an account-status or authentication-version check policy.

**Protect sensitive data.** A principal name may be a username or user ID, so avoid logging the full index in public logs. Session IDs are secrets—do not place them in URLs, standard logs, or API responses. Restrict session lookup and deletion to appropriately authorized callers.

**Monitor session store health.** When session counts surge or principal queries return incomplete results, inspect Redis/JDBC connectivity, TTLs, serialization errors, expiration events, and resolver configuration. If instances use different configurations or namespaces, they may not see the same session and index data.

## 8. Testing the principal index

You can verify configuration with an integration test scenario:

1. Log in to the same account from two independent clients to create two sessions.
2. Retrieve Authentication.getName() from each request and verify both clients have the same principal name.
3. Call findByIndexNameAndIndexValue with PRINCIPAL_NAME_INDEX_NAME and that principal name.
4. Verify the result contains two distinct session IDs.
5. Log out one client and verify the corresponding session is no longer returned.
6. Delete remaining sessions by principal, then query again to confirm an empty result.
7. Wait for a session to exceed its TTL and verify the expired session is not treated as active.
8. Query a non-existent principal and confirm the repository returns an empty result.

When writing tests, do not depend on randomly generated session IDs or Map entry ordering. Assert counts, ID sets, or stored attributes. For multi-instance tests, use the same real repository or an equivalent integration environment to prove that a session created by instance A can be found by instance B via the same principal index.

## Conclusion

A user is a business account; a principal is the identity used by the authentication mechanism; the principal index links principal names to session IDs so the repository can look up a user's sessions. Spring Session provides the FindByIndexNameSessionRepository API and the standard PRINCIPAL_NAME_INDEX_NAME index for supported implementations. This mechanism is valuable for managing multiple devices, limiting concurrent sessions, and remote logout. To operate reliably, use a stable principal, configure the resolver properly, protect lookup permissions, and handle session changes in multi-instance environments.
