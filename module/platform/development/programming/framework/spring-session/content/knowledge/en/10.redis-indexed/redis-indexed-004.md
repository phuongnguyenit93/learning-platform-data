# Principal Name Sources and Consistency Requirements with Authentication

Spring Session Redis can index sessions by principal so you can find all sessions currently belonging to a user. This capability is useful when an application needs to show which devices a user is signed in on, limit concurrent sessions, or terminate an account's sessions. For lookups to be accurate, the repository must obtain a stable principal name from an authentication state trusted by the application.

The principal name used for indexing must stay consistent with the identity produced by the application's authentication mechanism. If session writes use `Authentication.getName()` while lookups query by email, display name, or a differently formatted user ID, the repository may find no sessions. If an application has multiple login methods, multiple tenants, or supports username changes, you must define an identity normalization rule and apply it identically across every instance.

In `SPRING_SESSION`, Redis serves as a shared session store so independent Spring instances can read the same state. The Redis index helps locate sessions by an indexed attribute; it does not replace authentication, does not prove a user has permission to access a resource, and should not become the primary source of account truth.

## 1. Who Is the Principal?

The principal is the entity the application treats as the actor performing a request. For an authenticated request, the principal typically represents the signed-in user, service, or account. In Spring Security, `Authentication` holds the principal, and `getName()` provides that actor's identifier.

Do not confuse the following values:

| Value | Meaning | Suitable as Principal Index? |
|---|---|---|
| `Authentication.getName()` | Identifier provided by the authentication mechanism | Yes, if the application guarantees a stable and normalized value |
| Internal user ID | System-level user identifier | Usually best if immutable and unique within the required scope |
| Login username | Username used to sign in | Usable if immutable and governed by clear case-sensitivity rules |
| Email | User's email address | Only suitable if guaranteed unique and immutable; emails often change |
| Display name | Name displayed in the UI | Should not be used because it can collide and change frequently |
| Request-supplied value | Client self-reported data | Untrusted for identifying an authenticated actor |
| `anonymousUser` | Synthetic principal for unauthenticated requests in some Spring Security setups | Should not be used as a user account index |

A good principal for indexing needs to be unique within the application scope, stable over time, independent of UI presentation, and represented identically across all instances. If a user can sign in through multiple identity providers, using `sub` alone without considering the issuer can cause collisions; you can map to an internal identifier or use a composite key combining issuer and subject.

## 2. Redis Indexed Session Repository

The standard Redis repository focuses on saving and reading sessions by ID. When you need to look up sessions by principal, Spring Session provides an index-capable repository, typically configured via `@EnableRedisIndexedHttpSession` in Servlet applications.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisIndexedHttpSession;

@Configuration
@EnableRedisIndexedHttpSession
public class IndexedSessionConfiguration {
}
```

The application needs a valid `RedisConnectionFactory` and the corresponding Spring Session Data Redis dependency. The indexed repository configuration creates `RedisIndexedSessionRepository`, which maintains indexes to look up sessions using values provided by an `IndexResolver`.

The primary API for index queries is `FindByIndexNameSessionRepository`. The `PRINCIPAL_NAME_INDEX_NAME` constant identifies the standard principal index. When the repository supports this index, the application can look up sessions by principal name:

```java
import java.util.Map;

import org.springframework.session.FindByIndexNameSessionRepository;

public class UserSessionLookup {

    private final FindByIndexNameSessionRepository<?> sessions;

    public UserSessionLookup(
            FindByIndexNameSessionRepository<?> sessions) {
        this.sessions = sessions;
    }

    public Map<String, ?> findSessions(String principalName) {
        return sessions.findByPrincipalName(principalName);
    }
}
```

The result is a map with session IDs as keys and session objects as values. One principal can have multiple sessions, such as being signed in on both a desktop and a phone. An empty result means the index found no matching sessions at query time; do not infer from an empty result that the account does not exist or that the user has never logged in.

`@EnableRedisHttpSession` and `@EnableRedisIndexedHttpSession` serve different needs. If you need principal-based lookups, use the appropriate indexed repository configuration rather than assuming a non-indexed repository supports all index queries. Avoid declaring both repository configurations for the same application if they register competing session beans.

## 3. Where Does PrincipalNameIndexResolver Get the Name?

Spring Session provides `PrincipalNameIndexResolver` to determine a session's principal name. In a standard Spring Security integration, the resolver can read the `SecurityContext` stored in the session and extract the name from `Authentication`. This is convenient when the application's authentication setup persists `SecurityContext` into `HttpSession`.

An important distinction exists between `SecurityContextHolder` and data persisted in the session. `SecurityContextHolder` typically holds the context within request/thread scope. The Redis indexed repository needs data readable from the session when writing or updating indexes. If an application only places `Authentication` into a thread-local without saving `SecurityContext` into the session, the repository cannot rely on a thread-scoped value for indexing.

In session-backed Spring Security configurations, `SecurityContext` is typically persisted via a `SecurityContextRepository` integrated with `HttpSession`. When the request completes and the session is saved, `PrincipalNameIndexResolver` can read the principal from the `SecurityContext` in the session. Exact behavior depends on how the application configures `SecurityContextRepository`, session policy, and Spring Security/Spring Session versions.

```mermaid
flowchart TD
    A[Login succeeds] --> B[Verified Authentication]
    B --> C[SecurityContext]
    C --> D[SecurityContextRepository saves to HttpSession]
    D --> E[RedisIndexedSessionRepository]
    E --> F[PrincipalNameIndexResolver]
    F --> G[Principal name index in Redis]
    H[findByPrincipalName] --> G
    G --> I[List of sessions for the principal]
```

This flow only works when `SecurityContext` is saved in the session and the repository uses a compatible resolver. For stateless applications, custom authentication filters, or custom `SecurityContextRepository` implementations that do not save context to `HttpSession`, you must explicitly supply the principal name for indexing in a consistent way.

## 4. Providing the Principal Name Explicitly

If the application does not use Spring Security session persistence, or if the indexed principal must differ from the name provided by `SecurityContext`, you can store the principal name attribute in the session using the standard constant:

`FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME`

The following example reads the name from an authenticated `Authentication` and stores it in the session:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;

import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class SessionPrincipalController {

    @PostMapping("/session/register-principal")
    public void registerPrincipal(HttpServletRequest request) {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        if (authentication == null || !authentication.isAuthenticated()
                || "anonymousUser".equals(authentication.getName())) {
            throw new IllegalStateException("Request is not authenticated");
        }

        String principalName = authentication.getName();
        HttpSession session = request.getSession(true);
        session.setAttribute(
                FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
                principalName
        );
    }
}
```

This example illustrates how to save the index attribute; in a real application, integrate this step into an authentication success handler or wherever the session is established after authentication succeeds, rather than requiring the client to call a separate endpoint. The `isAuthenticated()` condition must be evaluated alongside the `Authentication` type: some anonymous configurations return authenticated as true while still representing an anonymous user. Therefore, anonymous checks should rely on your application's Spring Security mechanism, such as `AuthenticationTrustResolver`, rather than a hardcoded string check alone.

Never accept `principalName` from a request parameter, arbitrary header, or client-submitted JSON to write into the index. A client could claim a different username and cause its session to be associated with an account it does not own. The index value must come from a verified principal or a trusted internal mapping.

If the application already uses `PrincipalNameIndexResolver` to read `SecurityContext` automatically, avoid storing a separate value that differs from `Authentication.getName()`. Two conflicting sources can make index results depend on the resolver and save order. Choose one authoritative source rule, or configure a custom resolver so it always derives the same canonical value.

## 5. Using an Internal User ID or Authentication.getName()?

`Authentication.getName()` is the natural integration point with Spring Security. However, its value depends on the principal implementation:

- With `UserDetails`, the name typically corresponds to the username provided by `UserDetails`.
- With some OAuth2/OIDC principals, the name may come from the subject attribute or a provider-chosen name attribute.
- With custom authentication, `getName()` might return an email, employee code, or another string.

If the application supports multiple identity providers or allows changing usernames/emails, an immutable internal user ID is usually a better choice. You can map the external principal to the internal ID inside your authentication provider or user service, then use that ID as the canonical name for indexing. Ensure every instance performs the exact same mapping and normalization rules.

Example identifier conventions:

| Identity Type | Suggested Index Value | Notes |
|---|---|---|
| Internal user | `user:8f21...` | Use an immutable ID, not a display name |
| OIDC user | `oidc:issuer-key:subject` or mapped internal ID | Subject is only unique within an issuer |
| Tenant-scoped account | `tenant:acme:user:8f21...` | Prevents user ID collisions across tenants |
| Service account | `service:billing-worker` | Separates machine identities from human identities |

You do not need to copy these exact prefixes; what matters is that the format is unambiguous and applied consistently. If `Authentication.getName()` currently returns a username and the application decides to migrate to an internal user ID, update both the resolver and `findByPrincipalName` callers together. During transition, old indexes may remain until legacy sessions expire or are updated.

## 6. Normalizing Principal Names Across All Instances

A Redis index only works when the written value and the queried value match. Seemingly minor differences can cause lookups to miss:

- `Alice` and `alice` differ if index string matching is case-sensitive.
- Emails may carry leading/trailing whitespace or inconsistent casing.
- One instance uses username while another uses email.
- One instance adds a tenant prefix while another omits it.
- One provider uses `sub` while another uses `preferred_username`.
- A newer application release changes how `Authentication.getName()` formats its return value.

Build a single normalization helper at the authentication boundary, for example:

```java
public String toPrincipalIndexName(
        String tenantId,
        String immutableUserId) {
    if (tenantId == null || tenantId.isBlank()
            || immutableUserId == null || immutableUserId.isBlank()) {
        throw new IllegalArgumentException("Missing principal identifier");
    }

    return "tenant:" + tenantId.trim().toLowerCase(Locale.ROOT)
            + ":user:" + immutableUserId.trim();
}
```

This is only an example string convention; lowercase only components that follow case-insensitive rules. Do not blindly lowercase every principal if IDs are case-sensitive. For opaque system-issued IDs, preserve their exact canonical representation.

All instances must use the same normalization algorithm, the same mapping data source, and the same convention version. If you change the rule, roll it out like an index schema change: plan for existing sessions, update query callers, and verify behavior during rolling deployment.

## 7. Querying Sessions by Principal

Once the index is populated, the application can look up a principal's sessions:

```java
Map<String, ?> sessions =
        sessionRepository.findByPrincipalName(principalIndexName);

for (String sessionId : sessions.keySet()) {
    // Display safely filtered session information,
    // or pass to a policy-driven session termination flow.
}
```

Common use cases:

- Displaying a user's own list of devices or active logins.
- Enforcing concurrent session counts for an account.
- Terminating other sessions when a user selects "sign out from all devices".
- Assisting administrators in investigating account sessions after checking admin permissions.
- Finding sessions to execute revocation workflows after an account lock or security incident.

If you need to terminate a specific session, use the appropriate repository or session API to delete it by ID. If you need to terminate all sessions for a principal, fetch the sessions from the index and delete them through a controlled workflow. Do not manipulate internal Redis key or index structures directly, because their layout and cleanup mechanisms are implementation details that can change across versions.

`findByPrincipalName` is an index query, not authentication of the caller invoking the endpoint. For example, user A must not be able to submit user B's principal name to retrieve B's session list. The application must extract the caller's principal from a trusted `SecurityContext` and enforce authorization before querying or revoking someone else's sessions.

## 8. When Authentication State Changes, the Index Must Follow

A session may start in an unauthenticated state and later be upgraded upon login. The principal index must reflect the authenticated identity, not stale pre-login data.

Situations to watch closely:

1. **Initial login:** after authentication succeeds, `SecurityContext` or the principal index attribute must be saved in the session so the repository indexes it.
2. **Session fixation protection:** Spring Security may rotate the session ID upon authentication. Use the standard integration so the new session retains the required state and the repository updates the index accordingly.
3. **Switching accounts in the same browser:** when a session transitions from user A to user B, clear user A's principal state and set user B's according to the authentication flow. Never leave the old index associating the new session with the previous account.
4. **Logout:** invalidate the session and let the repository remove the corresponding index. Client-side cookie removal should also be handled.
5. **Locking or deleting an account:** revoke sessions found under the canonical principal, while also checking account status and permissions on subsequent requests.
6. **Username or email changes:** if the index uses a mutable attribute, update live sessions or accept that they remain indexed under the old value until expiration. Immutable internal IDs minimize this problem.

Do not let anonymous sessions carry an `anonymousUser` index, as huge numbers of guest sessions would collapse under one index value and produce massive, indistinguishable query results. Only index authenticated principals per application policy.

## 9. Custom IndexResolver When the Principal Source Is Non-Standard

`IndexResolver<S>` is the abstraction that lets a repository derive indexes from a session. `PrincipalNameIndexResolver` works well when the principal source follows built-in conventions. If your application uses custom authentication or needs to index by internal user ID/tenant, you can implement a custom resolver.

Illustrative resolver reading an application-set principal index from the session:

```java
import java.util.Collections;
import java.util.Map;

import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.IndexResolver;
import org.springframework.session.Session;

public class ApplicationPrincipalIndexResolver
        implements IndexResolver<Session> {

    private static final String APP_PRINCIPAL = "app.principal-index-name";

    @Override
    public Map<String, String> resolveIndexesFor(Session session) {
        String principalName = session.getAttribute(APP_PRINCIPAL);
        if (principalName == null || principalName.isBlank()) {
            return Collections.emptyMap();
        }

        return Map.of(
                FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
                principalName
        );
    }
}
```

This snippet demonstrates the resolver contract: take a session and return a map from index name to index value. Register the resolver with the indexed repository using the configuration API of your Spring Session version. Ensure every session save/update sees the `app.principal-index-name` attribute populated from a trusted identity.

When using a custom resolver, do not maintain two competing principal rules simultaneously without defining which source is authoritative. If the resolver reads `app.principal-index-name` while other code reads `SecurityContext`, the two values can drift apart. Test index creation, updates, and deletion when the principal changes.

## 10. Consistency When Multiple Instances Share Redis

In a multi-instance system, the index is only reliable if every node interprets a principal identically. Configurations that must stay synchronized include:

- The same Redis deployment, database/prefix, and indexed repository.
- The same or compatible versions of Spring Session and serializers.
- The same rule for producing `Authentication.getName()` or the same mapping to an internal ID.
- The same normalization rules for tenant, issuer, user ID, and casing.
- The same policy for saving `SecurityContext` in sessions or the same custom `IndexResolver`.
- The same handling of anonymous users, logout, account switching, and session fixation.

For example, instance A indexes by email `alice@example.com`, while instance B queries by user ID `u-1042`. Both talk to the same Redis, yet queries return empty because the index values do not follow the same convention. Redis cannot infer on its own that both strings represent the same person.

During a rolling update to a new release, sessions created by old and new versions may coexist. If you change the principal naming scheme, you need to:

1. Identify both the old and new formats.
2. Provide a transition window where code can read or query both formats if zero-downtime continuity is required.
3. Update old sessions or wait for them to expire according to your chosen policy.
4. Retire support for the old format only after no active sessions depend on it.
5. Test queries across both old and new instances during the rolling deployment window.

Do not change principal name generation on one node before other nodes can read the same index. If compatibility cannot be preserved, plan for forced re-login or controlled session migration.

## 11. The Principal Index Is Not an Authorization Source

The principal index is a lookup structure for finding sessions. It does not prove that the current caller owns the account, does not replace authorization, and must not be used to infer resource access permissions.

For instance, `findByPrincipalName("user:42")` can help locate sessions belonging to user 42. Before displaying or deleting those sessions, however, the application must verify that the caller is authorized to perform that action. For self-service operations, obtain the principal from the caller's `Authentication` rather than accepting an ID from the client. For administrative operations, check admin roles/permissions and emit appropriate audit logs.

The index may lag behind a change if a session has not yet been saved, a datastore error occurred, or cleanup has not completed. For critical security decisions like blocking an account, check account status in the primary data store on each request and revoke sessions as a complementary measure. Never conclude from an empty index result alone that no active sessions remain.

## 12. Testing Principal Sources and Indexing

Tests should verify the full chain from authentication to session persistence to the Redis index. Important scenarios include:

| Scenario | How to Test | Expected Result |
|---|---|---|
| Spring Security session login | Authenticate, save `SecurityContext`, query by `Authentication.getName()` | Session appears under the expected principal name |
| Custom authentication | Write principal index attribute from verified identity | Repository indexes under the canonical value |
| Anonymous request | Send an unauthenticated request | No shared user index is created for `anonymousUser` |
| Username case differences | Create and query with differing cases | Normalization rules produce consistent results |
| Multiple tenants | Two tenants share the same local user ID | Index distinguishes tenants when identities are only tenant-unique |
| OAuth2/OIDC | Sign in from two issuers or providers | Subject is disambiguated by issuer or mapped to an internal ID |
| Account switch in same session | Log in as user A, then switch to user B | Session is no longer mistakenly indexed under A |
| Logout | Invalidate session and re-query | Session is removed from index results per repository behavior |
| Multiple sessions per principal | Sign in from multiple clients | Results include all valid sessions for that principal |
| Rolling deployment | Create session with old version, query with new version | Index rules are compatible or migration handles them cleanly |
| Transient Redis failure | Inject a connection error in integration tests | Application distinguishes repository errors from empty results |

Unit tests for a resolver should verify return values for sessions with a principal, sessions without a principal, and sessions with invalid data. Integration tests should use a real Redis instance or equivalent Redis test environment to confirm index creation, updates, and deletion. Also test two application instances with identical configuration to catch configuration or serializer mismatches.

## 13. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
|---|---|---|
| `findByPrincipalName` returns an empty map | `SecurityContext` is not saved in the session or resolver cannot find the principal | Check `SecurityContextRepository`, session attributes, and `IndexResolver` |
| Indexed by email but queried by username | Inconsistent principal sources | Use one canonical principal name in both places |
| Many users' sessions grouped under `anonymousUser` | Anonymous authentication is being indexed | Skip anonymous principals and index only authenticated users |
| Session found on one instance but not another | Nodes differ in normalization or use different Redis/prefixes | Synchronize configuration and identity rules |
| Username change breaks lookup of older sessions | Index still holds the previous principal value | Use an immutable internal ID or plan updates for existing sessions |
| Session remains under user A after switching to user B | Old principal attribute or `SecurityContext` was not replaced | Clear stale state, save new context, and test account switching |
| Custom resolver creates no index | Resolver is not wired to the repository or attribute is missing at save time | Check wiring and attribute timing |
| Revoking another user's session via self-service endpoint | Trusting client-supplied `principalName` | Read principal from caller's `Authentication` and enforce authorization |
| Stale entries remain in index after session expiration | Cleanup/expiration handling incomplete or Redis notifications failing | Check expiration mechanism, event listeners, and repository version |

## 14. Principal Index Design Workflow

When enabling Redis indexed sessions, follow this order:

1. Identify the use cases requiring principal-based lookup, such as concurrent session limits or sign-out everywhere.
2. Choose a canonical identifier: prefer an immutable internal user ID, or `Authentication.getName()` if already stable.
3. Define uniqueness scope: do you need to include tenant, issuer, or principal type?
4. Choose the index source: `SecurityContext` persisted in session, explicit principal-name attribute, or custom `IndexResolver`.
5. Ensure the value comes strictly from verified authentication; never accept arbitrary client input.
6. Apply the exact same normalization rules across all instances and all query paths.
7. Handle login state transitions, session fixation, account switching, logout, and username changes.
8. Test index creation/update/deletion, multiple sessions per principal, and rolling deployments against real Redis.
9. Use the index for session lookup; perform authorization and account checks against the primary data store.

The principal index is only trustworthy when identity sources, representation, and authentication mechanisms align. When an application chooses a canonical principal name and stores it in sessions through proper Spring Security integration or a custom resolver, every instance can look up the same user's sessions through Redis consistently. This supports concurrent session management and revocation while keeping a clear boundary between session lookup and authorization decisions.
