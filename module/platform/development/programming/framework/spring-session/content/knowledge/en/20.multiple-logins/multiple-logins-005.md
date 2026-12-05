# The Indexed Principal Name Must Match the Identity Used for Lookup

Spring Session can index sessions by principal name so that an application can find all sessions associated with a user. The `FindByIndexNameSessionRepository.findByPrincipalName(...)` API looks up sessions by an exact string value. Therefore, the value written into the index when saving a session must match the value the application uses when querying.

In a Spring Security application, this name is typically taken from `Authentication.getName()`. However, `getName()` can represent a username, an identity provider subject, or an application-defined identifier. If `user-42` is written at login while the session management screen searches using `alice@example.com`, the result may be empty even though the user is still logged in. For reliable lookups, choose a canonical identifier, maintain the same normalization rule on both sides, and test across the entire authentication flow.

## 1. What is the principal name used for?

A single user can have multiple sessions: desktop browser, mobile browser, mobile app, or multiple concurrent login sessions. The session ID received from a cookie only identifies one specific session. To find all sessions belonging to a user, the repository needs an index linking the principal name to the session IDs.

Spring Session defines the constant `FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME` for the standard principal index and the convenience method `findByPrincipalName(principalName)` to query that index.

```mermaid
flowchart TD
    A[User authenticates successfully] --> B[Authentication.getName]
    B --> C[Principal name written to session/index]
    C --> D[(Repository: sessions and principal index)]
    Q[Session management page] --> E[Get current Authentication]
    E --> F[findByPrincipalName with same canonical value]
    F --> D
    D --> G[Principal's session list]
```

The index does not replace authentication. It helps find sessions associated with a principal name; the application must still verify who is authorized to view or revoke those sessions.

## 2. Principal lookup API

`FindByIndexNameSessionRepository<S extends Session>` extends `SessionRepository` with the ability to find sessions by index name and value. Commonly used APIs:

| Component | Meaning |
|---|---|
| `PRINCIPAL_NAME_INDEX_NAME` | Standard principal index name |
| `findByIndexNameAndIndexValue(indexName, value)` | Lookup by a specific index and value |
| `findByPrincipalName(principalName)` | Convenience method to look up by principal name |

The result of `findByPrincipalName` is a map whose key is the session ID and whose value is the corresponding session. A principal can have multiple sessions, so the result is not a single session.

Example service receiving the repository via constructor injection:

```java
import java.util.Map;

import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;

@Service
class PrincipalSessionService<S extends Session> {
    private final FindByIndexNameSessionRepository<S> repository;

    PrincipalSessionService(FindByIndexNameSessionRepository<S> repository) {
        this.repository = repository;
    }

    Map<String, S> findSessions(String principalName) {
        return repository.findByPrincipalName(principalName);
    }
}
```

The actual repository must support principal indexing. With Spring Session Redis, the commonly used implementation is `RedisIndexedSessionRepository`; with JDBC, a repository and schema supporting the principal column/index are required. Not every `SessionRepository` implementation supports this API.

## 3. Sources of principal name in Spring Security

In the Spring Security flow, `Authentication` represents the current authentication result. The `getName()` method provides the principal name that Spring Security uses for that authentication object.

```java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

if (authentication != null && authentication.isAuthenticated()) {
    String principalName = authentication.getName();
}
```

The returned value depends on the `Authentication` type and configured principal:

| Authentication mechanism | Typical principal name |
|---|---|
| Username/password with `UserDetails` | The username value of `UserDetails` |
| Principal implementing `java.security.Principal` | The `getName()` value of the principal |
| OAuth2 Login | Name taken from the identifier attribute used by `OAuth2User` |
| OpenID Connect Login | Typically the configured name attribute, often based on `sub` |
| Custom `Authentication` | The value returned by the implementation from `getName()` |

Do not assume `Authentication.getName()` is always an email or always the username entered into a login form. For example, an OIDC provider might return `sub=00u8...` while the email is `alice@example.com`. If the session is indexed by `sub` while the management page queries by email, the two values do not match.

Choose a stable system identifier, such as an immutable internal user ID or a consistently mapped subject. Emails and usernames can change, differ in casing, or collide across tenants.

## 4. How Spring Session puts the principal into the index

When integrated with Spring Security, Spring Session can retrieve the principal name from the `SecurityContext` saved in the session and use it for indexing. The Redis repository has an index resolver mechanism to recognize the principal; other implementations may have corresponding storage mechanisms.

The constant `PRINCIPAL_NAME_INDEX_NAME` represents the standard index attribute. With custom authentication mechanisms that the default resolver cannot recognize, the application can explicitly attach the principal name to the session:

```java
import jakarta.servlet.http.HttpSession;
import org.springframework.session.FindByIndexNameSessionRepository;

void associatePrincipal(HttpSession session, String canonicalPrincipalName) {
    session.setAttribute(
            FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
            canonicalPrincipalName);
}
```

The `canonicalPrincipalName` value must be derived from the server-side authenticated identity. Never take an arbitrary username from query parameters or a request body and write it to the principal index. If clients could choose this value themselves, they could bind their session to someone else's identity or corrupt lookup results.

When using automatic principal extraction from `SecurityContext`, there is no need to set the attribute manually if the resolver already identifies it properly. Only add the explicit attribute when there is a clear reason, such as custom authentication or needing to map an external principal to an internal user ID. Avoid having two conflicting identity sources.

### When the index is written

The principal index is maintained alongside the session lifecycle by the repository. The session must be saved with the appropriate principal information for queries to find it. If authentication code sets the principal after the session has already been saved and there is no subsequent save, the index may not reflect the new value until the session is updated.

In Servlet applications, changes to `SecurityContext` or session attributes must pass through Spring Security/Spring Session's session-saving mechanism. In WebFlux applications, use the appropriate `WebSession` and reactive repository; do not directly apply the `HttpSession` example above.

## 5. The identifier used to write and query must match

Suppose at login the application writes the principal name as:

```text
alice@example.com
```

If the session management endpoint queries with:

```text
Alice@example.com
```

then the results may differ depending on how the repository and database compare strings. Redis indexes typically match by the exact stored string value; JDBC is affected by column types and database collation. Do not rely on a specific database happening to perform case-insensitive comparisons.

The safe rule is to produce a canonical principal name at the authentication boundary and use that exact same value for:

1. Writing the principal into the session/index.
2. Querying with `findByPrincipalName`.
3. Comparing ownership when displaying or revoking sessions.
4. Logging/auditing in an appropriately protected identifier form.

Do not arbitrarily lowercase all usernames. One identity system may be case-sensitive, while another normalizes emails by its own rules. Canonicalization must follow the identity provider's or user service's contract, not an ad-hoc transformation placed in individual controllers.

## 6. Intentional principal name normalization

If the system treats usernames as case-insensitive, normalize in a single shared place before issuing `Authentication` or map to an internal user ID. For example, an identity service might provide:

```java
String canonicalUserKey(UserAccount account) {
    return account.getId().toString();
}
```

In this example, the internal user ID is the primary identifier, independent of how the user types their email or username. When querying, retrieve that same ID from the authenticated `Authentication`/principal, rather than searching by email in one place and by ID in another.

If string normalization is required, clearly define:

- Is it case-sensitive or case-insensitive?
- Is leading/trailing whitespace trimmed, or is whitespace part of a valid identifier?
- Is Unicode normalized to a canonical form such as NFC?
- Are emails canonicalized according to the identity system's policy?
- Can the identifier change over the account's lifetime?

Apply the exact same normalization function at index time and query time. Do not re-normalize with different rules across services or instances.

### Do not use display values as keys when a stable identifier exists

Display names, emails, or phone numbers can often change. If used as the principal index, after a user changes their email, old sessions may still be indexed under the previous value. An immutable identifier from the user database or identity provider is usually more suitable.

With OIDC, `sub` is typically stable within the scope of an issuer. If multiple issuers coexist, using `sub` alone can cause collisions; combine it with the issuer or map to a unique internal user ID.

## 7. Separating tenants to prevent principal collisions

In multi-tenant systems, the same username can exist across multiple tenants. For example, `sam` in tenant `north` is not necessarily the same person as `sam` in tenant `south`.

If the index only uses `sam`, queries can mix sessions from two accounts. You can build a tenant-scoped principal key:

```java
String principalKey(String tenantId, String immutableUserId) {
    return tenantId + ":" + immutableUserId;
}
```

Example:

```text
north:user-104
south:user-104
```

When building composite keys, use an unambiguous delimiter or encoding. If components can contain the delimiter, use a length-prefixed format, escaping, or an allocated internal ID. Never put arbitrary client-supplied tenant data into the key without verifying membership.

At lookup time, the tenant must come from the security context or verified tenancy information. Never allow a client to pick an arbitrary tenant and use a principal name to query sessions outside their authorized scope.

## 8. Example querying from the current identity

A regular user endpoint should get the principal name from `Authentication` instead of accepting an arbitrary username from the request:

```java
import java.util.Map;

import org.springframework.security.core.Authentication;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class MySessionController<S extends Session> {
    private final FindByIndexNameSessionRepository<S> repository;

    MySessionController(FindByIndexNameSessionRepository<S> repository) {
        this.repository = repository;
    }

    @GetMapping("/api/me/session-count")
    int countMySessions(Authentication authentication) {
        String principalName = authentication.getName();
        Map<String, S> sessions = repository.findByPrincipalName(principalName);
        return sessions.size();
    }
}
```

The example uses `Authentication.getName()` directly because it assumes the exact same value was used at index time. If the application maps the principal to a user ID or tenant-scoped key, call the same canonicalization service in both places instead of using `getName()` directly.

For administrative features viewing another user's sessions, require dedicated admin permissions, tenant checks, and audit logging. Never turn `/api/me/...` into an endpoint that accepts `principalName` from the client and returns arbitrary principal data.

## 9. Username, email, subject, and user ID: which value to choose?

| Identifier | Pros | Risks when used as an index |
|---|---|---|
| Username | Human-readable, usually available in form login | Can change, may be case-sensitive, or collide across tenants |
| Email | Easy to associate with an account | Can change, different aliases/normalizations, not always unique |
| OIDC `sub` | Assigned by issuer, usually stable within an issuer | Can collide across different issuers; needs issuer prefix or internal mapping |
| Immutable internal user ID | Stable across the system and easy to guarantee uniqueness | Must ensure every authentication flow maps to the same ID |
| Tenant + user ID | Isolates identities in multi-tenant environments | Requires consistent normalization and encoding |

In systems with a user database, an immutable internal user ID is usually a good choice. In systems integrating multiple identity providers, mapping every external subject to the same internal user ID avoids one person having multiple distinct principal names.

## 10. Changing username or linking identities

When a user changes their username/email or links an additional identity provider, existing sessions may still carry the old principal name. Updating a user profile does not automatically re-index all sessions under the new name.

Several strategies exist:

- Use an immutable internal user ID as the index so email changes have no impact.
- When identity changes, update the principal index of active sessions via repository-supported mechanisms.
- Force the user to log in again to create a new session with the new canonical principal key.
- Maintain a mapping from the old identifier to the internal ID during transition, if security policy allows.

Do not query multiple arbitrary aliases simultaneously and merge results without clear ownership rules. Define a single canonical identity, using aliases solely to map to that identifier.

## 11. Anonymous accounts and unauthenticated principals

An unauthenticated request may have a session to store a CSRF token, request cache, or temporary state. That session does not necessarily have a principal name. Therefore, `findByPrincipalName` will not necessarily return anonymous sessions.

Do not use a shared string like `anonymousUser` to bind all unauthenticated sessions to the same principal index. Doing so groups unrelated sessions together and causes ownership confusion. If anonymous sessions must be managed, use separate IDs or metadata distinct from authenticated user principals.

When logging in from an anonymous session, test session fixation protection, session ID rotation, and when the principal index is updated. Do not assume the old anonymous session and the new authenticated session share the same ID or the same index.

## 12. Differences between Redis and JDBC when comparing principal names

At the API level, `findByPrincipalName` carries the same meaning across repositories that support indexing. However, storage and comparison behavior can differ:

| Aspect | Redis indexed repository | JDBC repository |
|---|---|---|
| Where principal is stored | Index structure in Redis alongside session data | `PRINCIPAL_NAME` column in the session table |
| Comparison | By the key/index value stored by the implementation | By column type, collation, and database query |
| Case sensitivity | Typically exact string value matching | May depend on database collation |
| Length limits | Depends on Redis structure and configuration | Depends on column length in schema |
| Index operations | Check cleanup/expiration and notifications per config | Needs appropriate SQL index and query plan monitoring |

Do not rely on a case-insensitive collation in one JDBC environment if production may use a different database. Normalize at the application layer and use the exact same value across all environments.

With JDBC, an overly long principal name can exceed the column limit in the schema. With composite tenant/user keys, keep values compact and verify column types/lengths in the schema script for your exact Spring Session version. Do not arbitrarily enlarge/alter columns without migrations and compatibility testing.

## 13. Testing indexing and querying

A good test must confirm that the value written and the value queried are truly identical. Both real authentication flows and custom principal cases should be tested.

Conceptual repository test example:

```java
String principalName = "user-104";

Session first = repository.createSession();
first.setAttribute(
        FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        principalName);
repository.save(first);

Session second = repository.createSession();
second.setAttribute(
        FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        principalName);
repository.save(second);

Map<String, ? extends Session> sessions =
        repository.findByPrincipalName(principalName);

assertThat(sessions).hasSize(2);
```

This example assumes the repository implementation uses the standard principal index and the resolver picks up this attribute. When using Spring Security, add real login integration tests to verify the resolver extracts the right name from `SecurityContext`; do not only set the attribute manually in tests.

Cases to test:

1. Log in with a username and verify the name is indexed.
2. Log in via OAuth2/OIDC and verify `Authentication.getName()` or the mapped user ID is used consistently.
3. Query with the exact principal name and verify all sessions are returned.
4. Query with a different casing variant to confirm the normalization policy rather than relying on database coincidence.
5. Two tenants with the same username must have distinct principal keys.
6. Custom authentication sets `PRINCIPAL_NAME_INDEX_NAME` and queries succeed.
7. Change username/email or link a provider and verify the index transition strategy.
8. Delete/expire a session and verify the index stops returning the invalid session per repository behavior.
9. Query from another instance sharing the same Redis/database and configuration.
10. User endpoints only look up their own principal; admin endpoints enforce authorization checks.

When testing JDBC, run against the same database type/collation as production. When testing Redis, use dedicated test namespaces and databases. Do not log session IDs or sensitive attributes when diagnosing index errors.

## 14. Investigating when queries return empty

If a user is logged in yet `findByPrincipalName` returns an empty map, check in order:

1. Retrieve `Authentication.getName()` on the current request and record it in masked or safely hashed form.
2. Determine the actual principal value stored in the session at login time.
3. Check whether the resolver recognizes `SecurityContext` or whether custom authentication needs to set the index attribute explicitly.
4. Check whether the session was saved after the principal attribute was attached.
5. Compare exact casing, whitespace, Unicode, issuer, tenant, and identifier type.
6. Confirm the repository implementation supports principal indexing and every instance uses the same namespace/database.
7. For JDBC, inspect `PRINCIPAL_NAME`, collation, column length, and SQL indexes.
8. For Redis, inspect the principal index and cleanup per implementation; do not manually alter internal keys.
9. Check whether the session expired or was deleted before the query.

Do not work around the issue by arbitrarily changing the query to email, username, or subject until something returns. First establish the application's canonical identity and ensure the exact same value is used end-to-end.

## 15. Security when looking up sessions

The principal index helps locate sessions, while access permissions must be verified separately:

- "My sessions" endpoints take the principal from the authenticated `Authentication`.
- Never trust a principal name sent by the client.
- For administrators, verify permissions, tenant, and organizational scope before querying.
- Do not return real session IDs or all session attributes to the browser.
- Do not log cookies, tokens, or session IDs.
- Use controlled audit logs when administrators view or revoke another user's sessions.
- When revoking a session, re-check that the session still exists at execution time because query results may be stale.

A canonicalization bug can collapse two people into the same principal key. Therefore, identifier uniqueness is a security requirement, not merely a query convenience.

## 16. Design principles

- Choose a canonical principal name that is stable and unique across the system.
- Use the exact same value when writing `PRINCIPAL_NAME_INDEX_NAME` and calling `findByPrincipalName`.
- Understand precisely what `Authentication.getName()` returns for each authentication mechanism.
- Prefer an immutable internal user ID; if using OIDC subject, account for the issuer as well.
- For multi-tenant systems, include tenant scope in the principal key using an unambiguous format.
- Normalize casing, whitespace, and Unicode strictly per the identity provider's rules; avoid ad-hoc transformations across layers.
- For custom authentication, set the principal index attribute from the authenticated identity if the default resolver does not recognize it.
- Verify JDBC collation/column length or Redis index behavior per implementation.
- Test login, multiple sessions, identity changes, tenants, expiration, and queries from multiple instances.
- Separate lookup from authorization; always verify the caller is allowed to view the returned sessions.

`findByPrincipalName` only finds sessions indexed under the exact principal name passed by the application. `Authentication.getName()` is a common source, but it is not an email or display username by default. Choosing a stable canonical identifier, writing and querying with the same value, and handling tenancy and normalization consistently ensure that multiple-session management returns accurate results without mixing user identities.
