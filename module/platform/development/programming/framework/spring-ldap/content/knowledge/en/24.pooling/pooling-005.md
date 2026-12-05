# Pooling with Per-User Authentication

In **Spring LDAP**, reusing contexts typically reduces the cost of opening TCP connections, TLS handshakes, and binds when an application repeatedly looks up user attributes, groups, or entries. However, **per-user authentication** has different requirements from querying with a service account: a login attempt must verify **the exact identity and password of the person logging in**. If a pool returns a context previously bound as someone else, or returns an already-authenticated session without checking the new password, the correctness and security of the system can be compromised.

This lesson belongs to the **Pooling** chapter of the **SPRING_LDAP** module. We will distinguish the two types of binds, explore why a shared pool can be unsuitable for per-user authentication, design separated flows with `ContextSource`, `LdapTemplate`, and Spring Security, and check TLS, DNs, filters, schemas, exceptions, and LDAP server behavior. These principles are also useful for applications using `LdapClient` or ODM to perform entry operations after login.

## 1. Two Distinct Purposes of LDAP Access

**Service-account bind:** the application uses a fixed service DN, such as `cn=app-reader,ou=services,dc=example,dc=org`, to read account, group, or permission information. Many requests run similar queries under the **same LDAP identity**, so a pool can reuse contexts created with the service's credentials.

**User bind:** when a user logs in, the application asks the LDAP server to authenticate **the user's own DN** and the password they just supplied. Success only proves the identity–credential pair for that specific authentication attempt; the result must never be inferred from another context sitting in the pool.

| Aspect | Service-account queries | Per-user authentication |
|---|---|---|
| Identity used for bind | Fixed service DN | Each user's own DN |
| Credentials | Application secret, centrally managed | Password supplied by the user for the authentication attempt |
| Objective | Read/write entries within granted permissions | Verify credentials of a specific identity |
| Reusability | Sensible when the context source has stable configuration | Requires separate consideration; never share bound sessions across users |
| Primary risks | Pool exhaustion, rotated service credentials, stale contexts | Identity mix-up, skipping new password verification, privilege leakage |
| Commonly suitable implementation | `PoolingContextSource` or compatible pool | Fresh bind per authentication attempt via a context source **not pooled across users** |

In many systems, *both* flows coexist: the application uses a service account to look up the exact DN from `uid`, then performs a user bind to check the password. Once authentication succeeds, subsequent group lookups with the service account can continue using the pool.

## 2. Why Contexts Bound Per User Should Not Be Shared

### 2.1. Risk of Wrong Identity

Suppose a pool only classifies contexts as `read-only`/`read-write`, while the underlying context creator pulls a dynamic principal from the request:

```text
Request A: uid=alice + password A
        → pool creates context → LDAP bind as Alice's DN
        → finishes processing → returns context to read-only group

Request B: uid=bob + password B
        → borrows idle context from the same group
        → actual context may still be bound as Alice's DN
```

If the pool **does not partition by identity and authentication state**, Request B could run with Alice's privileges; this is a security vulnerability, not merely a performance bug. Never turn a request-dependent `AuthenticationSource` into the underlying source for a shared `PoolingContextSource` unless identity-and-credential partitioning has been strictly verified.

### 2.2. Reusing a Session Does Not Prove the New Password Is Correct

A previously successful LDAP bind does not mean the user's newly entered password is correct. If an application "authenticates" by grabbing a pre-bound context and treating it as proof of login, it can bypass checking the submitted credentials. Password changes or account lockouts may also fail to terminate all existing sessions immediately, depending on server policy. **Login authentication must produce proof from a credential check tied to that login attempt.**

### 2.3. Pooling Per User Can Be Expensive

A pooling system partitioned by principal and credentials is theoretically possible, but it looks very different from a shared service-account pool:

- The number of connection groups grows with the number of users and credential changes.
- A large number of rarely used sessions can hold sockets and server resources.
- Password changes, account locks, or revoked permissions complicate context lifecycle management.
- You must guarantee no cross-identity session mixing, no reusing old sessions as a fresh password check, and no unintended retention of sensitive credentials.

Therefore, even a pooling mechanism capable of partitioning by credentials is **not automatically** the right choice for login functionality. If you genuinely need per-user pooling for LDAP operations *after authentication*, design identity, permissions, session lifetime, and eviction mechanisms explicitly; do not apply it by default to password verification.

## 3. Recommended Architecture: Separating Lookup and Authentication

A simple, controllable design in Spring LDAP:

```mermaid
flowchart TD
    U["User submits username + password"] --> V["Validate input / login policy"]
    V --> A["Dedicated authentication flow"]
    A --> S["Non-pooled ContextSource for user bind"]
    S --> L["Find DN using a safe filter query"]
    L --> B["Bind with user DN and submitted password"]
    B --> R{"LDAP server authentication succeeded?"}
    R -->|No| F["Login failed / handle error appropriately"]
    R -->|Yes| OK["Create application login session"]
    OK --> G["Look up groups/permissions if needed"]
    G --> P["LdapTemplate with service-account pool"]
    P --> LDAP["LDAP server"]
    L --> LDAP
    B --> LDAP
```

The two context sources have distinct contracts:

1. **`servicePooledContextSource`:** uses the application's fixed credentials; serves frequent searches and attribute reads. The pool reclaims contexts after each operation.
2. **`authenticationContextSource`:** used in the login flow, performing per-user binds through the authentication API; never reuses a context bound for user A on behalf of user B. A separate source may use the service account to *find the DN*, but must establish a fresh context for the *user bind* step.

The benefit of separating flows is clear observability into actual login volume, bind failure rate, service query latency, and credential lifecycles. When pooling policies change, password verification is never silently altered.

**Remember:** a user logging in with a personal DN does not mean every subsequent LDAP query must use their personal bind. The application can authorize at the business layer and use a least-privilege service account to read group data. However, you must enforce the corresponding authorization checks; a pool does not automatically enforce application-level authorization.

## 4. Looking Up the DN Properly Before Binding

Users typically enter a `uid` or email, **not a full DN**. The application must locate a unique DN matching the account to authenticate, for example:

```text
Entered username:  alice
Base DN:           dc=example,dc=org
Search base:       ou=people
Filter:            (uid=alice)
Found DN:          uid=alice,ou=people,dc=example,dc=org
```

Do not concatenate unvalidated strings:

```java
// Avoid this approach: username may contain special LDAP filter characters.
String filter = "(uid=" + username + ")";
```

Use Spring LDAP's query builder API to escape values:

```java
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery loginQuery = query()
        .base("ou=people")
        .where("uid").is(username);
```

Essential rules to enforce:

- **Filter escaping differs from DN escaping.** When searching by `uid`, use the query builder for filter values; if constructing a DN, use DN-handling APIs rather than arbitrary string concatenation.
- Only accept DNs within the expected search scope; avoid letting users specify the base DN or LDAP endpoint.
- Where `uid` might collide, define clear handling for **0, 1, or multiple** matching entries. Never arbitrarily pick the first entry if the application requires unique identification.
- Identify the login attribute according to the server's schema. An LDAP server may use `uid`, `sAMAccountName`, or `userPrincipalName`, and you should not assume they are interchangeable.
- If the directory allows disabled accounts or enforces custom policies, handle account status according to the corresponding LDAP/server mechanism.

LDAP identities can have DNs containing commas, plus signs, spaces, and special characters. Using the exact DN returned by the directory avoids the naive assumption that every user always has a DN shaped like `uid=<username>,ou=people,...`.

## 5. Spring LDAP Example: Two `ContextSource` Beans for Two Roles

The following example illustrates Java Config for an application with two flows. The query source uses a **fixed** service account wrapped by `PoolingContextSource`. The authentication source is a separate `LdapContextSource` with `setPooled(false)` so **JNDI native connection pooling** is disabled. Verify dependencies and APIs against your **Spring LDAP version**: the example uses `org.springframework.ldap.pool.factory.PoolingContextSource` from the Commons Pool 1 family; the `org.springframework.ldap.pool2.factory.PooledContextSource` family configures differently.

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool.factory.PoolingContextSource;

@Configuration
public class LdapAuthenticationConfiguration {

    private LdapContextSource configuredSource(Environment env) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(env.getRequiredProperty("app.ldap.url"));
        source.setBase(env.getRequiredProperty("app.ldap.base"));
        source.setUserDn(env.getRequiredProperty("app.ldap.service-dn"));
        source.setPassword(env.getRequiredProperty("app.ldap.service-password"));
        source.setPooled(false);
        return source;
    }

    // Same fixed service DN, intended for high-frequency queries.
    @Bean("serviceRawContextSource")
    LdapContextSource serviceRawContextSource(Environment env) {
        return configuredSource(env);
    }

    @Bean("servicePooledContextSource")
    PoolingContextSource servicePooledContextSource(
            @Qualifier("serviceRawContextSource") LdapContextSource source) {
        PoolingContextSource pool = new PoolingContextSource(source);
        pool.setMaxActive(8);
        pool.setMaxIdle(4);
        pool.setMaxWait(2_000L);
        return pool;
    }

    @Bean("directoryTemplate")
    LdapTemplate directoryTemplate(
            @Qualifier("servicePooledContextSource")
            PoolingContextSource source) {
        return new LdapTemplate(source);
    }

    // Separate source for DN lookup and user bind in the login flow.
    @Bean("authenticationContextSource")
    LdapContextSource authenticationContextSource(Environment env) {
        return configuredSource(env);
    }

    @Bean("authenticationTemplate")
    LdapTemplate authenticationTemplate(
            @Qualifier("authenticationContextSource")
            LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
```

In the example above, the authentication source also starts with a **service DN** so it can search for the user's DN if the directory forbids anonymous search. That **does not mean** the user bind step uses service credentials: the authentication API uses the discovered DN and the user-supplied password to ask the LDAP server to verify them. Ensure the service account has only the lookup permissions required.

Example configuration, where the password is supplied via the application's secrets source:

```properties
app.ldap.url=ldaps://ldap.example.org:636
app.ldap.base=dc=example,dc=org
app.ldap.service-dn=cn=app-reader,ou=services,dc=example,dc=org
# app.ldap.service-password must be provided via a secret manager / environment variable.
```

`PoolingContextSource` in the example is an option for **query services**. Do not pass the `servicePooledContextSource` bean as the per-user authentication source merely because it saves connections. Prevent Spring from picking the wrong `LdapTemplate` bean: when injecting into services, use `@Qualifier("directoryTemplate")` or `@Qualifier("authenticationTemplate")` according to purpose.

### Example Calling `LdapTemplate.authenticate`

`LdapTemplate` provides authentication methods by query or DN. In this flow, `authenticate(query, password)` looks up the user by query and then performs a bind with the supplied credentials:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectoryLoginService {
    private final LdapTemplate authenticationTemplate;

    public DirectoryLoginService(
            @Qualifier("authenticationTemplate")
            LdapTemplate authenticationTemplate) {
        this.authenticationTemplate = authenticationTemplate;
    }

    public boolean checkCredentials(String username, String password) {
        // Do not pass an empty password to LDAP: some servers may
        // treat the bind as an anonymous or unauthenticated bind request.
        if (username == null || username.isBlank()
                || password == null || password.isEmpty()) {
            return false;
        }

        LdapQuery q = query()
                .base("ou=people")
                .where("uid").is(username);

        return authenticationTemplate.authenticate(q, password);
    }
}
```

This example only illustrates **credential checking**. A real login feature must also implement rate limiting, account policy checks, non-unique DN handling, session/token management, and post-authentication authorization. Exceptions caused by LDAP server unavailability or TLS failures must be handled differently from "wrong password"; never turn every operational failure into a diagnostic message claiming the account does not exist.

## 6. Never Reuse an Authentication Context as a Login Session

Even when `getContext(principal, credentials)` produces a successfully bound context, do not return that context into a shared pool tied to a service identity. If you must create a context manually:

```java
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

public final class DirectUserBinder {
    private final ContextSource authenticationContextSource;

    public DirectUserBinder(ContextSource authenticationContextSource) {
        this.authenticationContextSource = authenticationContextSource;
    }

    public void verifyUserDn(String userDn, String password) {
        if (userDn == null || userDn.isBlank()
                || password == null || password.isEmpty()) {
            throw new IllegalArgumentException("Invalid authentication credentials");
        }

        DirContext context = null;
        try {
            // Must use the full DN verified from the directory.
            context = authenticationContextSource.getContext(userDn, password);
            // If no authentication exception is thrown, the bind succeeded.
        } finally {
            LdapUtils.closeContext(context);
        }
    }
}
```

The illustrative method throws an exception when binding fails so outer layers can classify it properly. Do not assemble `userDn` from an arbitrary username or take a context borrowed from a pool and attempt to re-bind it. In production flows, use `LdapTemplate.authenticate` or Spring Security's authentication components to reduce the risk of mishandling exceptions and lifecycles.

**Important:** with `LdapContextSource` and JNDI, `setPooled(false)` controls **JNDI's built-in connection pool**, whereas `PoolingContextSource` is **a separate pooling wrapper**. Disabling native pooling on the authentication source has no effect if you subsequently wrap that same source in a shared pool. The login code path must genuinely use the designed `authenticationContextSource`/`authenticationTemplate` bean.

## 7. Spring Security LDAP and Choosing an Authentication Method

If using **Spring Security LDAP**, you can configure a bind-based authenticator using the user's DN instead of building every step manually. Distinguish among:

| Method | Idea | Pooling notes |
|---|---|---|
| **Bind authentication** | Find or construct DN, bind with user credentials, then release context | Every login attempt must be verified properly; do not take an old user-bound context from a shared pool |
| **Password comparison** | Read/compare the password attribute using an appropriate server mechanism | Not equivalent to bind; may be restricted by ACLs, hashing, and server policy; requires separate security evaluation |
| **Service-account search** | Use a service account to look up DNs, attributes, or groups | Can be pooled when credentials, permissions, and connection environment are stable |

Some directories, especially Active Directory, handle authentication and schemas differently from OpenLDAP. Do not assume `userPassword` is readable or contains cleartext passwords. With bind authentication, the LDAP server itself is responsible for matching credentials and enforcing associated policies.

Spring Security can combine an authentication provider with a user-details/authorities mapper to translate LDAP results into the application's login principal. Even then, verify that the authenticator uses the context source meant for user binds, while group/authority lookups can use a separate service pool.

## 8. TLS, Passwords, and Protecting Credentials

**LDAP authentication must use a protected transport.** LDAPS (`ldaps://`) or StartTLS requires verifying the server certificate and trust chain. Only enable pooling once you understand how TLS contexts are created, maintained, and closed. Never replace LDAPS with cleartext LDAP to optimize bind speed.

Practical requirements:

- **Disallow empty passwords.** Some LDAP servers accept unauthenticated/anonymous binds when given an empty password; never interpret that as successful user authentication.
- **Never log passwords** or include credentials in metrics, exception text, URLs, or error messages. Usernames/DNs can also contain personal data and should be logged intentionally.
- **Never commit service passwords to repositories.** Fetch them from a secret manager or secure configuration mechanism, and restrict bind account permissions.
- **Do not leak account details via the UI.** Avoid overly detailed differences in responses between nonexistent usernames, wrong passwords, and unauthorized accounts, while preserving internal error classification for operations.
- **Limit login attempts.** Rate limiting, anomalous login detection, and account lockout policies mitigate password spraying; never blindly retry when LDAP returns an authentication failure.
- **Monitor account state.** Changing a password or locking an account does not automatically invalidate all active application sessions; session/revocation policy must be managed separately.

### Cases Requiring Special Handling

| Scenario | Handling approach |
|---|---|
| Username does not exist | Reject authentication without exposing sensitive details |
| Query returns multiple DNs for the same username | Reject or handle per identity policy; do not pick arbitrarily |
| Empty password | Reject before attempting bind |
| Wrong password / LDAP rejects bind | Reject and record appropriate metrics; avoid automatic retries |
| DNS, TLS, network, or server unavailable errors | Classify as service error, preserve observability, avoid treating as "wrong password" |
| User locked or password expired | Follow server error codes/policies; do not bypass by reusing an old session |
| Active user changes password | Enforce reauthentication/session and data-access policies per system requirements |
| Service account password rotation | Recreate the service context/pool per procedure; do not silently retain old sessions indefinitely |

## 9. Measuring Pooling Separately for Lookups and Authentication

Evaluating pooling solely via login endpoint p95 makes it easy to miss differences between **DN lookup**, **user bind**, and **group lookup**. A single login request may execute three distinct LDAP operations, each with its own cost and connection behavior.

```text
Total login latency ≈
    input validation time
  + DN lookup time
  + user bind time
  + group/permission fetch time
  + application session creation time
```

With separated context sources, the service pool can reduce the cost of DN lookups and group queries. **User bind** must still verify credentials for the current login attempt; never treat reusing an already-authenticated context as a valid optimization for this step.

| Metric | What it explains |
|---|---|
| p50/p95/p99 of DN lookup | Whether DN search is slow due to filters, scope, indexes, or pool waiting |
| p50/p95/p99 of user bind | Actual authentication cost over TLS/network/server |
| p50/p95/p99 of group lookup | How well the service pool and LDAP query are performing |
| Active/idle and wait time of service pool | Whether the pool is starved for contexts or leaking |
| Service binds vs. user binds count | Which flow opens more connections, and whether user binds are accidentally reused |
| Authentication failure rate by cause | Separates wrong credentials, account policy, and system errors |
| Open connections on the LDAP server | Whether an oversized pool is putting pressure on or exceeding server limits |

When load increases, calculate the connection budget across **all replicas**. Never increase pool size just to reduce total login latency when the real root cause is an unindexed search filter, slow LDAP bind, DNS error, or TLS overhead. Do not measure latency by logging credentials or full entry payloads.

## 10. Testing Authentication and Pool Boundaries

Practice on a test LDAP server with at least two accounts A/B, a read-only service account, some groups, and a nonexistent-account case. All passwords used in testing must be test credentials.

| Scenario | Expected outcome |
|---|---|
| A logs in with correct password | User bind succeeds; A's context is not left in the shared pool |
| B logs in after A with wrong password | B is rejected; A's bound session is never used to let B through |
| B logs in with correct password | Authenticated accurately as B's identity |
| A changes password then retries old password | Enforces LDAP server policy; does not rely on a previously authenticated session |
| Username contains `*`, `(`, `)`, or special characters | No LDAP filter injection; searched via query builder |
| Nonexistent username or multiple matching DNs | Rejected or handled per defined identity rules |
| Empty password | Rejected before sending user bind |
| LDAP server unavailable | Reports service error, does not treat as wrong password; no unbounded retries |
| Concurrent group lookups for A and B | Service pool reuses the correct bind DN without mixing user permissions |
| Service credential rotation | Service pool replaces old contexts as planned; user bind flow remains accurate |

Suggested test sequence:

1. Create a query `LdapTemplate` using `PoolingContextSource` and a separate authentication template, as shown in the Java Config example.
2. Test A succeeding, B failing, and B succeeding; cross-check **bind result** logs on the LDAP server without storing passwords.
3. Repeat 100–1,000 group lookup queries using the service account; measure new connections, active/idle contexts, and latency.
4. Change A's test password and attempt login with the old and new passwords; ensure authentication verifies the credentials of the **current login attempt**.
5. Simulate TLS errors, LDAP server restarts, and missing DNs; confirm results are classified accurately and resources are closed.

**Self-check questions:**

1. Why is a pool with a fixed service account different from a pool containing per-user bound contexts?
2. If B's request borrows a context still bound as A's DN, what security flaws can happen?
3. Why is returning "login successful" from an already-bound context insufficient to verify the password a user just entered?
4. Why must empty passwords be rejected before calling LDAP bind?
5. Why should `LdapQueryBuilder` be used when finding a DN by username, and why verify that only one DN matches?
6. A login request performs DN lookup, user bind, and group lookup: which parts can benefit from a service-account pool?
7. When the LDAP server is down, should the application treat every login attempt as a wrong password?

**Conclusion:** for per-user authentication, the non-negotiable requirement is **verifying the exact credentials of the right identity on the current login attempt**. Pooling fits best for repetitive LDAP operations under a fixed service account; user binds need an isolated authentication path with clear context lifecycle management. In Spring LDAP, two purpose-built `ContextSource` beans, combined with safe filters, accurate DNs, TLS, access control, and cross-identity testing, provide a clear and maintainable implementation.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring LDAP Javadoc — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html)
- [Spring Security Reference — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html)
- [LDAP Bind Operation — RFC 4511, Section 4.2](https://www.rfc-editor.org/rfc/rfc4511#section-4.2)
