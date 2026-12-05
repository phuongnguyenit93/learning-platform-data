# Risks of Retaining Authentication Credentials in a Pool

In **Spring LDAP**, a pool helps reuse initialized contexts to reduce the number of TCP connections, TLS handshakes, and LDAP binds. However, an LDAP context can be tied to an **authenticated identity** and sensitive configuration data. If a context is kept in a pool longer than the lifetime of a single request, the application must ensure that the session is only reused for the exact original identity, permissions, and purpose. Otherwise, performance optimization can cause authentication bugs, retain expired sessions, or expose credentials.

This lesson belongs to the **Pooling** chapter of **SPRING_LDAP**. Learners will examine risks with `ContextSource`, `LdapTemplate`, `LdapClient`, and ODM; distinguish service-account queries from user binds; manage credentials during password changes; handle LDAPS/StartTLS connections; deal with errors; and test directory access safely. These principles relate directly to DNs, schemas, filters, LDAP ACLs, and context lifecycles.

## 1. What Resources Does the Pool Retain After a Request Ends?

`LdapContextSource` creates JNDI contexts (typically `DirContext` or `LdapContext`) based on the LDAP URL, base DN, authentication method, and credentials. The LDAP server may associate a bound identity with the underlying connection beneath the context. In a context pool, when a wrapper has `close()` called, the pool usually **reclaims the real context** for reuse instead of closing the network connection immediately.

```mermaid
flowchart LR
    A["LDAP Request"] --> B["Borrow context"]
    B --> C["Use bound session"]
    C --> D["search / modify"]
    D --> E["close wrapper"]
    E --> F{"Pool keeps it?"}
    F -->|Yes| G["Idle context may still hold bound session"]
    F -->|No| H["Destroy real context"]
    G --> B
```

Three layers of information must be distinguished:

| Layer | Example | Risk when long-lived |
|---|---|---|
| **Principal** | `cn=app-reader,ou=services,dc=example,dc=org` | Subsequent requests execute commands under an unintended DN/permission set |
| **Credential** | Bind password, JNDI property `Context.SECURITY_CREDENTIALS`, or authentication strategy data | Secret data could appear in memory dumps, logs, or exposed configs |
| **Authenticated session** | A connection previously bound successfully to the LDAP server | May remain alive after password change/account lock depending on server policy |

It cannot be assumed that every JNDI provider stores passwords in the same place or form. However, `ContextSource`, the JNDI environment, the context, and the pooling mechanism **may** hold references to credentials or keep authenticated sessions open. Calling `close()` on a wrapper is not an operation that wipes passwords from all of memory.

## 2. Distinguishing Service Accounts from Per-User Binds

An application may use a fixed service DN to search groups, look up DNs, read attributes, or update entries within granted permissions. Because the same identity accesses LDAP repeatedly, a **service-account pool** is generally a sensible choice.

Conversely, when a user logs in, the application needs to check **that user's DN and password for the current login attempt**. A previously bound connection cannot by itself prove that the password the user just entered is correct.

| Property | Service-account lookup | Per-user authentication |
|---|---|---|
| Principal | Stable service DN | Each user's individual DN |
| Password | Application-managed secret | Credentials for the login attempt |
| Objective | Search/modify within service ACL scope | Verify the user's identity |
| Pool | Reusable when bind config is fixed | Should not share bound contexts across multiple users |
| Primary risk | Long-lived secret, pool retaining old sessions on rotation | Identity mix-up, skipping new password check, wrong permissions |
| Design approach | Pool for recurring lookup flows | Separate `ContextSource` for per-attempt user binds |

### Identity-Mixing Scenario

Suppose a `PoolingContextSource` only partitions by `getReadOnlyContext()` and `getReadWriteContext()`, while the underlying context source reads principal/credentials dynamically from each request:

```text
Request A: username=alice, password A
  -> creates context, binds under Alice's DN
  -> closes wrapper, context becomes idle

Request B: username=bob, password B
  -> borrows idle context from the same read-only group
  -> underlying context may still be bound under Alice's DN
```

If the pooling mechanism does not partition appropriately by identity and authentication state, Request B can execute with A's privileges. Keeping a request-dependent `AuthenticationSource` inside a shared context pool is a high-risk anti-pattern. **Never reuse a context bound as user A for user B.**

Even a pool partitioned by credentials is not automatically right for authentication: the number of groups grows with user count, password and bind-session lifecycles become complex, and an old session still does not validate a new login attempt.

## 3. When Credentials Change, Do Pooled Sessions Automatically Expire?

Do not assume so. The LDAP server may or may not proactively sever bound sessions when a password changes, an account is locked, or permissions are modified. Whether and when changes take effect depends on the server, operation type, and security policy.

```text
09:00  Create service context, bind with old password
09:10  Context returned to pool, stays idle
09:15  Administrator updates service DN password
09:16  Application loads new password config
09:17  Pool may still contain the context bound at 09:00
```

Thus, updating a secret in configuration **does not prove** all existing contexts have re-bound. For user logins, reusing an old session as an "authentication result" can even skip checking the credentials of the new login attempt.

A service credential rotation workflow should include:

1. Preparing the new secret and coordinating the change window with the LDAP server.
2. Initializing a new context source/pool with the new credentials, verifying bind and a least-privilege lookup.
3. Routing new requests to the new pool; stopping new allocations from the old pool and draining in-flight borrows per the shutdown strategy.
4. Destroying the old pool and verifying on the server that no stale connections from the application remain; with multiple replicas, confirm every instance has switched over.
5. Monitoring bind errors, timeouts, and session revocation policies after cutover.

Closing the pool on one client cannot guarantee terminating LDAP sessions still alive on other clients. If immediate revocation is required, it must be enforced on the **LDAP server** as well as in application session management.

## 4. Risks in Memory, Logs, and Operational Systems

Passwords can appear in many places outside the pool. Even with pooling disabled, `LdapContextSource` may still retain service credentials to establish new connections.

| Location | Risk | Mitigation |
|---|---|---|
| Repositories and config files | Passwords committed or copied into build artifacts | Use a secret manager, environment injection, and read access controls |
| `ContextSource` / JNDI environment | Credentials or bind state persist in the JVM | Restrict access to processes and debugging tools |
| Idle contexts in pool | Bind sessions live longer than requests; may retain secret references | Cap idle lifetime, close old pool on rotation |
| Heap dumps, memory diagnostics | Dumps may contain credentials | Protect dump creation/read permissions, retain and purge per policy |
| Logs/tracing | Exposure of `Context.SECURITY_CREDENTIALS`, passwords, request bodies | Redact sensitive fields; never dump context objects |
| Metrics | Using DN/user as labels leaks data and causes high cardinality | Label by error type, endpoint, and operation type |
| Exception responses | Exposing configuration details or root causes to clients | Log detailed errors internally; return safe public messages |

A `String` in Java is not guaranteed to be cleared immediately when a variable goes out of scope. Garbage collection and `close()` **are not reliable secret-wiping mechanisms**. When library APIs require `String`, minimize copies, never log them, never cache user passwords, and minimize retention duration whenever possible.

Log timestamps, correlation IDs, operation types, exception types, and pool wait times. Never log `Context.SECURITY_CREDENTIALS` values, bind passwords, session tokens, full JNDI environments, or sensitive entry data.

## 5. Architecture Isolating the Service Pool from User Authentication

A clean design uses **two context sources**:

1. `serviceContextPool` wraps an `LdapContextSource` configured with a **fixed service DN** to run searches/group lookups. Contexts are returned to the pool after each operation completes.
2. `authenticationContextSource` is a separate source for looking up DNs and performing user binds with the current credentials. Do not wrap it in a context pool shared across multiple users.

```mermaid
flowchart TD
    U["User submits username + password"] --> I["Validate input"]
    I --> Q["Find DN using safe filter"]
    Q --> P["Look up via fixed service DN"]
    P --> L["LDAP server"]
    Q --> V["Verify DN is valid and unique"]
    V --> B["Bind with user DN and current password"]
    B --> L
    B --> R{"LDAP authentication succeeded?"}
    R -->|No| F["Reject or report system error"]
    R -->|Yes| S["Create session per policy"]
    S --> G["Look up groups/permissions when needed"]
    G --> P
```

Note on service account permissions: grant only the permissions necessary for business reads/writes. The pool does not replace authorization checks at the application layer.

### Illustrative Java Config

The example uses `org.springframework.ldap.pool.factory.PoolingContextSource`. Pooling APIs vary across Spring LDAP versions; some systems use the `org.springframework.ldap.pool2.factory.PooledContextSource` family based on Commons Pool 2. Match dependencies and API signatures before deploying.

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool.factory.PoolingContextSource;

@Configuration
public class SecureLdapConfiguration {
    private LdapContextSource rawSource(Environment env) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(env.getRequiredProperty("app.ldap.url"));
        source.setBase(env.getRequiredProperty("app.ldap.base"));
        source.setUserDn(env.getRequiredProperty("app.ldap.service-dn"));
        source.setPassword(env.getRequiredProperty("app.ldap.service-password"));
        source.setPooled(false); // Do not layer JNDI native pooling on top.
        return source;
    }

    @Bean("serviceRawContextSource")
    LdapContextSource serviceRawContextSource(Environment env) {
        return rawSource(env);
    }

    @Bean("serviceContextPool")
    PoolingContextSource serviceContextPool(
            @Qualifier("serviceRawContextSource") LdapContextSource raw) {
        PoolingContextSource pool = new PoolingContextSource(raw);
        pool.setMaxActive(8);
        pool.setMaxIdle(4);
        pool.setMaxWait(2_000L);
        return pool;
    }

    @Bean("directoryTemplate")
    LdapTemplate directoryTemplate(
            @Qualifier("serviceContextPool") PoolingContextSource source) {
        return new LdapTemplate(source);
    }

    // Source for DN lookup and user bind: do not use a shared context pool.
    @Bean("authenticationContextSource")
    LdapContextSource authenticationContextSource(Environment env) {
        return rawSource(env);
    }

    @Bean("authenticationTemplate")
    LdapTemplate authenticationTemplate(
            @Qualifier("authenticationContextSource") LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
```

In the example, the authentication source also uses a service DN to **look up the user's DN** if the server forbids anonymous searches. When calling `authenticate`, the credential check must bind with the **user's DN** and the password they entered. Having a service DN on the context source does not mean the user bind uses the service password.

Example application configuration:

```properties
app.ldap.url=ldaps://directory.example.org:636
app.ldap.base=dc=example,dc=org
app.ldap.service-dn=cn=app-reader,ou=services,dc=example,dc=org
# app.ldap.service-password is provided via a secret manager.
```

`setPooled(false)` only disables **JNDI native connection pooling** on `LdapContextSource`. It does not prevent another layer from wrapping that source with `PoolingContextSource`. Verify the exact bean wired into the login path.

## 6. Per-User Binds Must Verify Credentials for the Current Login Attempt

`LdapTemplate.authenticate(query, password)` is one way to look up a DN by query and then authenticate with the provided password. Example using the dedicated authentication source:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class UserLoginService {
    private final LdapTemplate authenticationTemplate;

    public UserLoginService(
            @Qualifier("authenticationTemplate") LdapTemplate template) {
        this.authenticationTemplate = template;
    }

    public boolean authenticate(String username, String password) {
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

**Block empty passwords before binding.** Under the LDAP simple bind specification, some servers may treat a non-empty name with a zero-length password as an unauthenticated bind, or apply anonymous behavior per policy. Such an outcome **does not prove** the user entered the right password.

Do not concatenate raw filters like `"(uid=" + username + ")"`; use `LdapQueryBuilder` to escape filter values. Filter escaping differs from DN escaping: retrieve the DN from the directory and apply policies for 0, 1, or multiple entries. Avoid building DNs manually from uncontrolled usernames.

This covers only credential verification. A production login system also needs rate limiting, account lock/expiration handling, sessions/tokens, authorization checks, and consistent error messages. Dropped server connections, TLS failures, or LDAP timeouts must be classified separately from **wrong password**.

## 7. LDAPS, StartTLS, and Context Security State

LDAP simple bind can expose passwords over an unencrypted connection. Use **LDAPS or StartTLS with certificate, hostname, and trust chain verification**; pooling does not replace TLS.

| Mechanism | What to watch out for with pooling |
|---|---|
| LDAP simple bind over non-TLS channel | Unsuitable for sending real passwords; pooling does not make data safer |
| LDAPS | Secured connections can live long; control stale sessions after credential or certificate changes |
| StartTLS | Security-upgraded connections have a special lifecycle; do not assume every pool/provider reuses them correctly |
| TLS/certificate error | Fail securely; never fall back to a cleartext connection |

Never switch TLS to plain LDAP or disable hostname verification just to force pooling to work. When rotating certificates, evaluate open connections and how the pool is replaced per system requirements.

## 8. Stale Contexts, LDAP Errors, and Validity Checks

An idle context can lose its connection when a firewall, load balancer, or LDAP server closes the socket. A validator can check contexts before borrow, on return, or while idle:

| Mechanism | What issue does it detect? | What it cannot solve |
|---|---|---|
| `testOnBorrow` | Connection may already be broken before handing to a request | Does not prove the current user's password is valid |
| `testWhileIdle` and eviction | Idle context is broken or needs removal | Does not guarantee the connection won't break right after validation |
| `testOnReturn` | Error response when returning a context | Does not replace bound-session revocation policies |
| Severe exception classification | Can discard contexts with communication failures | Does not turn DN/filter/permission errors into socket errors |

Do not treat every `NamingException` as a broken connection: `NameNotFoundException` from a missing DN differs from `CommunicationException` from a dropped connection. At the same time, a context that responds to a validator search can still carry **stale bind state**. Validation checks connectivity, not user re-authentication.

If using `DirContext` directly, close the context in `finally`, even when the LDAP command fails. Any `NamingEnumeration` returned from a search must also be closed per the JNDI contract. With `LdapTemplate`, the framework generally manages releasing contexts for operations. Borrowing a context and forgetting `close()` increases the active count, exhausts the pool, and prolongs session lifetimes.

For `modifyAttributes` or write commands that time out, do not retry indefinitely: the LDAP server may have processed the command even though the response was lost. Having the pool create a new context does not resolve the ambiguity of the write outcome.

## 9. Monitoring and Testing Security Boundaries

When measuring pooling, separate metrics for the **service-account query flow** from the **user authentication flow**. Never conclude that faster login means safe login without proving every login verifies the right identity.

| Observation | Meaning |
|---|---|
| Actual user bind count | Confirms each login verifies the corresponding credentials |
| p95 DN lookup, p95 user bind, p95 group lookup | Separates service query cost from authentication cost |
| Active/idle contexts, pool wait time | Detects leaks, saturation, or pools holding too many sessions |
| Contexts created/destroyed after secret rotation | Confirms old service sessions were replaced |
| Bind error rate by cause | Separates wrong credentials, account policy, and operational failures |
| LDAP connections on the server and per replica | Controls the cluster-wide connection budget |
| Redaction audit results | Ensures logs/tracing/metrics do not leak passwords |

**Lab exercise:** create two users A/B, a read-only service account, and a few entries under `ou=people`. Use dummy passwords solely for the test environment.

1. Log in as A with the right password, then test B wrong, B right, A wrong. Verify B cannot get through using a context bound as A.
2. Change A's password in the directory. Try both old and new passwords and observe the result of the **current bind attempt**.
3. Rotate the service account secret, replace the old pool with a new pool, and check all replicas and server logs.
4. Enable test logging/tracing and inspect outputs to confirm neither passwords nor `Context.SECURITY_CREDENTIALS` appear.
5. Simulate dropping idle connections and observe the pool evicting broken contexts; verify network errors are not surfaced as wrong-password login failures.
6. Test usernames containing `*`, `(`, `)`, and empty passwords; verify the query builder escapes filters safely and the app rejects empty passwords.

Do not run fault injection or record real credentials against production LDAP.

## 10. Self-Check Questions

1. Why does `close()` on a context pool wrapper not mean all copies of credentials have been erased from memory?
2. What happens if a pool hands a context bound as Alice to Bob's request?
3. Why does changing a service account password require checking both the old pool and all replicas?
4. What is the role of `setPooled(false)` on `LdapContextSource`? Why must you still check whether an outer pool wrapper exists?
5. Why can `testOnBorrow` never replace verifying the password on a new login attempt?
6. Which details must be excluded from logs, tracing, and metrics during LDAP integration?
7. When the LDAP server is unavailable, why should the application not return a "wrong password" conclusion?
8. Why must TLS certificate validation never be disabled just to reuse connections?

**Conclusion:** pooling is only safe when a borrowed context remains valid with respect to **principal, permissions, credentials, and session state**. In Spring LDAP, use a pool for queries with a fixed service account, isolate user binds per login attempt, protect secrets across config/memory/logs, and swap pools cleanly during credential rotation. Testing identity security and session state is just as critical as testing performance.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html)
- [Spring Security Reference — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html)
- [RFC 4511 — LDAP Bind Operation](https://www.rfc-editor.org/rfc/rfc4511#section-4.2)
- [RFC 4513 — LDAP Authentication and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513)
