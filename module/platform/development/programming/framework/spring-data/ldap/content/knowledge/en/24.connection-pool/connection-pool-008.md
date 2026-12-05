# Limits of a Shared Pool When Authentication Identities Change

In **SPRING_DATA_LDAP**, Java applications use Spring Data LDAP repositories, Spring LDAP ODM, and `LdapTemplate` to access a directory containing entries with DNs (*Distinguished Names*), `objectClass`, and schema. Once an LDAP connection completes a Bind, it is tied to a specific **authentication identity**. The LDAP server enforces ACLs (*Access Control Lists*) according to that identity for read, search, and modify operations.

A connection pool reuses `DirContext` instances to cut TCP, TLS, and Bind overhead. This works very effectively when every operation in the pool uses **the same service account**. However, if an application uses an `AuthenticationSource` that resolves a principal/password per current user and wraps that `ContextSource` in a shared pool, a severe security flaw arises: **the pool can hand a context already bound with the previous user's credentials to the next user's request**.

For example, suppose Lan may only read `ou=employees`, while Binh may only read `ou=partners`. Lan borrows a context, runs a query, and returns it to the pool. Binh's request then borrows that same context. If the context remains bound under Lan's identity, the LDAP server continues applying Lan's ACLs even though the current request belongs to Binh. Depending on the two accounts' permissions, Binh may either be denied legitimate data or inadvertently read data only Lan was permitted to see.

This lesson analyzes the limits of pooling when identities vary, how Spring LDAP retrieves credentials, the difference between `getReadOnlyContext()`/`getReadWriteContext()` and `getContext(principal, credentials)`, how to design pools for fixed service accounts, isolated per-user Bind authentication, and tests that prevent identity leakage.

After this lesson, you will be able to:

- Explain why an already-bound LDAP connection does not automatically switch principals per HTTP request.
- Understand that `AuthenticationSource` is queried when creating a context, not before every LDAP operation.
- Recognize that Spring LDAP's standard pool partitions contexts by read-only/read-write, **not by user DN/password**.
- Spot the risk of combining a dynamic `AuthenticationSource` with a shared `PoolingContextSource`/`PooledContextSource`.
- Choose a fixed service-account pool model or unpooled per-user Binds.
- Manage password rotation, sessions, pool lifecycle, TLS, and least privilege.
- Write integration tests proving two users never receive each other's contexts.

## 1. A DirContext belongs to the identity that bound it

In LDAP, a client typically opens a connection and performs a Bind. Once the Bind succeeds, subsequent operations on that context are executed by the server under the connection's **authentication identity**.

```text
Lan's HTTP request
       |
       v
LdapContextSource creates DirContext
       |
       | Bind: uid=lan,ou=people,...
       v
LDAP server authenticates Lan
       |
       v
DirContext A bound to Lan's identity
       |
       +-- Search ou=employees -> Lan's ACL
       |
       +-- close() -> if pooled wrapper, returns context to pool
```

Calling `close()` on a context wrapped by a Spring LDAP pool usually means **returning the context to the pool**. The underlying connection may remain open and retain Lan's Bind state. Another request picking up that wrapper does not automatically re-Bind under the new request's identity.

A context is not a stateless object that can be arbitrarily shared across users. It carries connection state, the authenticated identity, and potentially LDAP control/session state. **The Bind identity is part of the connection state.**

## 2. Two kinds of ContextSource methods with different purposes

Spring LDAP defines `ContextSource` with three key methods:

| Method | Purpose | Credentials |
|---|---|---|
| `getReadOnlyContext()` | Acquire a context for read operations | From ContextSource's default config or `AuthenticationSource` |
| `getReadWriteContext()` | Acquire a context for write operations | From ContextSource's default config or `AuthenticationSource` |
| `getContext(principal, credentials)` | Create a context bound with a specific principal/password | Passed directly by the caller |

The first two methods are typically used by `LdapTemplate`. When wrapped by a pool, they go through managed context groups for reuse.

The third method is a **specific-identity authentication flow**. Spring LDAP uses it to create a context authenticated with directly supplied principal/password credentials, such as verifying a user's password. This path is separate from borrowing read-only/write contexts from a pool. The `ContextSource` Javadoc notes that this method does not use native Java LDAP pooling so that changed passwords take effect immediately on new authentication attempts.

When you need a per-user Bind, treat it as creating a dedicated context and closing it right after use; never confuse it with borrowing read-only/write contexts from a pool.

### 2.1. When does AuthenticationSource supply credentials?

If `ContextSource` is configured with `userDn` and `password`, those static credentials are used whenever creating a context. If configured with an `AuthenticationSource`, Spring LDAP calls the source to fetch the principal and password **whenever a new context needs to be created**.

That does not mean `AuthenticationSource` is called for every query. When the pool already holds an idle context, it can return that context without opening a new connection. Consequently:

```text
Request A:
  AuthenticationSource -> principal A / password A
  Creates context A, Bind succeeds
  close() -> context A becomes idle

Request B:
  AuthenticationSource not necessarily called
  Pool returns idle context A
  B's operation still runs under Bind identity A
```

This is the root cause of bugs when the authentication identity varies per request.

## 3. Spring LDAP pools are not per-user pools

Spring LDAP Pool2 uses Apache Commons Pool 2. `PooledContextSource` borrows contexts from a keyed object pool. In the standard implementation, the context key is `DirContextType` — whose two values are **READ_ONLY** and **READ_WRITE**.

```text
Shared PooledContextSource
          |
          +-- Key: READ_ONLY
          |      [context 1] [context 2] [context 3]
          |
          +-- Key: READ_WRITE
                 [context 4] [context 5]
```

The pool key does not include:

- The currently logged-in user's DN.
- The user's password.
- Tenant/user identity in `SecurityContext`.
- The current principal in a `ThreadLocal`.
- The HTTP login session invoking `LdapTemplate`.

Therefore, `maxTotalPerKey` limits contexts per pool key type; it **does not** create independent quotas per user.

### 3.1. Issue documented by Spring LDAP itself

The **Custom Authentication** section of the Spring LDAP documentation warns that `PoolingContextSource` assumes all contexts acquired from `getReadOnlyContext()` share the same environment, and likewise for `getReadWriteContext()`. When wrapping an `LdapContextSource` using a dynamic `AuthenticationSource`, the pool may be populated using the first user's credentials. Unless a new connection must be created, subsequent requests may receive a context holding that earlier user's credentials instead of the current user's.

If the pool happens to expand while another user's request is running, the new context may be created under whatever principal is active at creation time. A single pool key can then even contain **multiple contexts holding different identities**. Whether the pool holds one identity or a mix of identities, it has no mechanism guaranteeing Lan's request only receives Lan's context and Binh's request only receives Binh's context.

Pool2 must be evaluated by the same principle: `PooledContextSource` borrows contexts by `DirContextType` and does not key the pool per principal. Switching from the legacy pool to Pool2 **does not automatically turn the pool into a multi-identity pool**.

Do not confuse Spring LDAP Pool2 with **native JNDI pooling**. Native pooling is the JDK LDAP provider's own mechanism; `AbstractContextSource` Javadoc notes it pools by user DN and carries more restrictions. `ContextSource.getContext(principal, credentials)` is designed to bypass native JNDI pooling so newly changed passwords take effect on the next Bind. That **does not** make `PooledContextSource` a per-user pool: the two mechanisms have different keys and lifecycles.

### 3.2. Example bug with a dynamic AuthenticationSource

Suppose a source returns principal/password for the current user:

```java
import org.springframework.ldap.core.support.AuthenticationSource;

public final class CurrentUserAuthenticationSource
        implements AuthenticationSource {

    @Override
    public String getPrincipal() {
        // Read logged-in user's DN from SecurityContext.
        return CurrentRequestIdentity.userDn();
    }

    @Override
    public String getCredentials() {
        // Illustrative example: credential stored in request context.
        return CurrentRequestIdentity.password();
    }
}
```

Here `CurrentRequestIdentity` is an illustrative application abstraction. Never create static mutable fields storing passwords or self-managed `ThreadLocal`s without proper async, executor, and cleanup handling.

If you attach that source to an `LdapContextSource` and wrap it in a pool:

```java
LdapContextSource target = new LdapContextSource();
target.setUrl("ldaps://ldap.example.org:636");
target.setBase("dc=example,dc=org");
target.setAuthenticationSource(currentUserAuthenticationSource);

// ANTI-PATTERN: contexts are pooled by READ_ONLY/READ_WRITE,
// not by current principal.
PoolConfig config = new PoolConfig();
PooledContextSource pool = new PooledContextSource(target, config);
```

The snippet above only illustrates a **dangerous configuration**. Never use it in applications with per-user permissions. If the pool is initialized when Lan is the first user needing a context, the created connection binds as Lan. When Binh later borrows that context, LDAP ACLs still see Lan.

## 4. Illustrating the identity leak bug

Suppose the directory has two branches and ACLs:

```text
dc=example,dc=org
├── ou=employees
│   └── uid=lan
└── ou=partners
    └── uid=binh

ACL:
  Lan  -> read-only ou=employees
  Binh -> read-only ou=partners
```

Faulty flow:

```text
1. Lan calls GET /employees
   -> pool creates context, Binds as Lan
   -> query succeeds
   -> close(), context returns to idle

2. Binh calls GET /partners
   -> pool returns Lan's idle context
   -> query executes under Lan's ACL
   -> Binh may receive an error or unexpected results
```

In a system with broader ACLs, the consequence can be **reading data outside the current user's scope**. Not every case surfaces an obvious error immediately. If Lan has broader privileges than Binh, Binh's request can accidentally exercise Lan's privileges.

### 4.1. Why testOnBorrow cannot fix this bug

Pool validation usually sends a lightweight LDAP search to confirm the context is alive. It checks **connectivity**, not whether the context is bound to the expected principal.

```text
Borrow context
     |
     v
testOnBorrow:
  Search objectClass=*
     |
     v
Search succeeds
     |
     v
Pool returns context bound to old identity
```

As long as the old account is permitted to execute the probe, validation passes. Therefore:

- `testOnBorrow` does not switch the principal.
- `testOnReturn` does not switch the principal.
- `testWhileIdle` does not switch the principal.
- `DefaultDirContextValidator` does not verify the context belongs to the current user.

**Validation is not an identity-isolation mechanism.** To control identity, you must design proper pool/context boundaries from the start.

## 5. Appropriate model: pooling with a fixed service account

For most web applications, the simplest and most controllable architecture is:

1. Spring Security authenticates users via LDAP Bind or an identity provider.
2. The application resolves the user's authorities.
3. Business directory operations use a **fixed service account** with least privilege.
4. `LdapTemplate` uses a pool bound as that service account.
5. The service layer enforces user authorization before calling LDAP operations.

```text
User Lan / Binh
       |
       v
Spring Security: authentication and authorization
       |
       v
Business Service: check PEOPLE_READ / PEOPLE_EDIT
       |
       v
LdapTemplate
       |
       v
PooledContextSource (one fixed service identity)
       |
       v
LDAP server: service account ACL
```

Advantages:

- Pooled contexts always share the exact same Bind identity.
- The pool safely reuses connections across business requests.
- No need to retain user passwords after authentication.
- The service account can be granted least-privilege read/write permissions per OU/attribute.
- Pool monitoring, concurrency caps, and credential rotation follow one centralized procedure.

Key nuance: the LDAP server sees the **service account** when the application operates. It does not automatically see Lan or Binh just because an HTTP request came from that user. If per-user auditing is required, the application must log the actor identity at the business layer; if the LDAP server itself must enforce per-user ACLs, you must choose a dedicated delegation/Bind model.

### 5.1. ContextSource configuration for a service account

Spring LDAP Pool2 example, Java 17+:

**`ServiceLdapConfiguration.java`**

```java
package com.example.ldap;

import java.util.Map;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool2.factory.PoolConfig;
import org.springframework.ldap.pool2.factory.PooledContextSource;
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;

@Configuration
public class ServiceLdapConfiguration {

    @Bean("serviceTargetContextSource")
    LdapContextSource serviceTargetContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.service-dn}") String serviceDn,
            @Value("${app.ldap.service-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(serviceDn);
        source.setPassword(password);

        // Spring Pool2 manages the pool; do not also enable native JNDI pooling.
        source.setPooled(false);
        source.setBaseEnvironmentProperties(Map.of(
                "com.sun.jndi.ldap.connect.timeout", "3000",
                "com.sun.jndi.ldap.read.timeout", "5000"));
        return source;
    }

    @Bean("servicePooledContextSource")
    PooledContextSource servicePooledContextSource(
            @Value("${app.ldap.pool.max-total}") int maxTotal,
            @Qualifier("serviceTargetContextSource")
            LdapContextSource serviceTargetContextSource) {

        PoolConfig config = new PoolConfig();
        config.setMaxTotal(maxTotal);
        config.setMaxTotalPerKey(16);
        config.setMaxIdlePerKey(8);
        config.setMinIdlePerKey(0);
        config.setBlockWhenExhausted(true);
        config.setMaxWaitMillis(800);
        config.setTestOnBorrow(true);
        config.setTestOnReturn(false);
        config.setTestWhileIdle(true);
        config.setTimeBetweenEvictionRunsMillis(60_000);
        config.setNumTestsPerEvictionRun(3);

        PooledContextSource pooled =
                new PooledContextSource(serviceTargetContextSource, config);
        pooled.setDirContextValidator(new DefaultDirContextValidator());
        return pooled;
    }

    @Bean("serviceLdapTemplate")
    LdapTemplate serviceLdapTemplate(
            PooledContextSource servicePooledContextSource) {
        return new LdapTemplate(servicePooledContextSource);
    }
}
```

`PoolConfig` and the `PooledContextSource(ContextSource, PoolConfig)` constructor belong to Spring LDAP Pool2. Limit values in the example are starting points for experimentation, not universal defaults for every server.

**`application.yml` — secret reference**

```yaml
app:
  ldap:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    service-dn: cn=directory-service,ou=service,dc=example,dc=org
    service-password: ${LDAP_SERVICE_PASSWORD}
    pool:
      max-total: 32
```

Secrets must be injected via runtime environment/secret manager. Never write service account passwords to Git, logs, exceptions, or JMX metadata.

### 5.2. Why is this pool safer?

Every context created from `serviceTargetContextSource` shares the same:

- LDAP endpoint and base DN.
- Service account Bind DN.
- Service account credentials.
- Authentication mechanism and TLS policy.

Lan's and Binh's requests may borrow different contexts or the same context at different times, yet the LDAP-layer Bind identity is always the **fixed service account**. Authorization checks distinguishing Lan and Binh must happen before invoking `LdapTemplate`.

Example service:

```java
public PersonCard getPerson(
        CurrentApplicationUser currentUser, String uid) {

    authorization.requireAuthority(currentUser, "PEOPLE_READ");

    // Query runs under serviceLdapTemplate's service account.
    return personDirectory.findByUid(uid);
}
```

`CurrentApplicationUser` and `authorization` are application-level abstractions. Authorization checks must also enforce tenant, ownership, or OU scoping if security rules require them. Do not merely check a coarse role and let the service account read any arbitrary DN guessed by a caller.

## 6. Authenticating each user with a dedicated Bind, never reusing contexts across users

The specific-credential Bind path uses `ContextSource.getContext(principal, credentials)`; this method creates a context authenticated with the directly passed principal and password.

`ContextSource.getContext(principal, credentials)` is the low-level API Spring LDAP uses for explicit Binds. If called directly, `principal` typically must be the **full DN**, regardless of `ContextSource.base`; the application must resolve the DN beforehand and always close the context.

An important caveat: some servers/authentication mechanisms only finalize authentication once an operation runs on the context. For application login flows, Spring LDAP recommends `LdapClient.authenticate()` rather than writing a low-level Bind helper manually.

### 6.1. Using LdapClient.authenticate()

`LdapClient.authenticate()` (introduced in Spring LDAP 3.1) locates the entry via an `LdapQuery`, then uses the discovered DN and user password to perform the Bind. This example uses the raw `serviceTargetContextSource` with a fixed service account to look up the user; that bean is not a pooled wrapper:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapClient;

@Bean("userAuthenticationLdapClient")
LdapClient userAuthenticationLdapClient(
        @Qualifier("serviceTargetContextSource")
        ContextSource serviceTargetContextSource) {
    return LdapClient.create(serviceTargetContextSource);
}
```

Authentication service:

```java
import org.springframework.ldap.core.LdapClient;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class DirectoryLoginService {
    private final LdapClient ldapClient;

    public DirectoryLoginService(LdapClient ldapClient) {
        this.ldapClient = ldapClient;
    }

    public void verifyPassword(String uid, String password) {
        ldapClient.authenticate()
                .query(query()
                        .base("ou=people")
                        .where("objectClass").is("inetOrgPerson")
                        .and("uid").is(uid))
                .password(password)
                .execute();
    }
}
```

`execute()` finishes cleanly on valid authentication; if the password is wrong, the user does not exist, or the query fails to match exactly one entry, the API throws an exception. `uid` must be unique within the search base. Filters are built with `LdapQueryBuilder`, never by concatenating input strings.

This flow cleanly separates two identities: the service account is used to **locate the DN**, while the Bind verifies the **end user's** password. The per-user Bind context exists only during authentication and is never placed into the business pool. If the application needs to run LDAP operations under end-user privileges after login, that requires an explicit delegation/per-user context design, not an automatic side effect of authentication.

`LdapClient.authenticate()` manages the context lifecycle during authentication; never keep a user context in an HTTP session or cache for reuse across future requests.

### 6.2. Spring Security LDAP Bind Authentication

For Spring Security applications, prefer `LdapBindAuthenticationManagerFactory` or standard LDAP authentication configuration instead of rolling custom password comparison logic. Binding lets the LDAP server verify the password directly. Contexts used to Bind individual users are **credential-specific authentication flows**; never turn the service-account pool into a pool storing contexts for every user.

After login succeeds, applications generally do not need to retain the user's LDAP password. Spring Security may erase credentials from `Authentication` after authentication completes. Therefore, never assume you can pull the password back out of `SecurityContextHolder` for subsequent LDAP operations.

## 7. AuthenticationSource and SpringSecurityAuthenticationSource

Spring LDAP provides `AuthenticationSource` to supply dynamic principals/passwords. Spring Security also provides `SpringSecurityAuthenticationSource` to read identity from the current authentication.

These sources are useful when **each newly created context** must use the current user's credentials. However, there are two limitations:

1. A pool may return a previously created context without consulting the source again.
2. Credentials inside Spring Security's `Authentication` may have been erased after login; never retain plaintext passwords long-term just to create contexts later.

### 7.1. When can AuthenticationSource be used?

It can be considered when:

- Pooling is **disabled** for contexts bound to user identities.
- Every operation creates a fresh context from current credentials and closes it immediately after the operation.
- Credentials are protected explicitly and never retained longer than necessary.
- Synchronous/async execution has controlled context propagation.
- Documentation and tests prove every new context is created under the right identity.

Never cite a dynamic source as proof that a shared pool automatically isolates contexts per user. If an application must query LDAP with end-user privileges, design an explicit per-user context lifecycle or use delegation/authorization features supported by the LDAP server.

### 7.2. ThreadLocal does not create a pool key

An `AuthenticationSource` implementation might read the principal from `SecurityContextHolder` or a `ThreadLocal`. This does not change the pool key:

```text
Thread 1: SecurityContext = Lan
Thread 2: SecurityContext = Binh

Pool:
  READ_ONLY -> context A (Bind as Lan)

Thread 1 borrow -> A
Thread 1 return -> A idle
Thread 2 borrow -> A

Thread 2's ThreadLocal = Binh
Yet DirContext A is still bound as Lan.
```

In async tasks, scheduled jobs, or executors, `SecurityContext` may not even propagate automatically. Therefore, never use thread-local credentials as a security isolation mechanism for a long-lived context pool.

## 8. Can you create a separate pool per identity?

Architecturally, you can create a separate pool for **each fixed identity or a bounded number of tenants**, provided credential lifecycles and scale are manageable. For example:

```text
Service account pool:
  service-read  -> pool A
  service-write -> pool B

Tenant pools (finite tenant count):
  tenant-1 -> pool T1 (fixed credential)
  tenant-2 -> pool T2 (fixed credential)
  tenant-3 -> pool T3 (fixed credential)
```

Each pool has its own `ContextSource`/`PooledContextSource` and immutable credentials for the pool's lifetime. This can fit certain multi-tenant systems with a controlled tenant count.

**Never create an unbounded pool per end user.** With 20,000 users each having a dedicated pool, socket counts, evictor threads, JMX overhead, memory, idle connections, and secret management will overwhelm both the directory and the application.

### 8.1. Never put raw passwords into a pool key

A tempting idea is a custom pool key:

```text
key = principal + ":" + password
```

Do not do this:

- The password becomes key data, risking exposure via debug logs, heap dumps, or diagnostics.
- Every user password change creates a new key; the old pool still holds contexts bound with the old password.
- There is no clean lifecycle to destroy all contexts for an old key when credentials are revoked.
- Many per-credential keys explode cardinality and exhaust resources.
- Two different passwords for the same principal do not justify maintaining two long-lived pools; a fresh Bind is simpler.

If a system genuinely requires per-identity pooling, key it by a **secret-free identity/version**, paired with invalidation on credential rotation, per-identity quotas, TTLs, and drain/destroy procedures. That is a custom pooling architecture, not an automatic feature of `PooledContextSource`.

### 8.2. Splitting pools by role is not the same as splitting by user

A pool can separate read-only and read-write contexts. Yet that is a **context type**, not a Spring Security user role:

| Concept | Meaning |
|---|---|
| Pool key `READ_ONLY` | Context used for read operations |
| Pool key `READ_WRITE` | Context used for write operations |
| LDAP Bind identity | Account authenticated by the LDAP server |
| Application authority | User permissions in Spring Security |
| LDAP ACL | Actions the server permits the Bind identity to perform |

Do not assume `READ_WRITE` equals admin rights, or `READ_ONLY` means an end user only has read access. Directory ACLs determine what the bound identity can actually do.

## 9. Password rotation and existing contexts

When an account's password changes, previously bound contexts may still exist. The pool does not automatically update passwords inside live connections.

Service account example:

```text
T0: pool creates 10 contexts using service password V1
T1: secret manager rotates password to V2
T2: source/configuration is updated
T3: 10 old contexts are still retained or active
T4: newly created contexts may use V2; old contexts remain old connections
```

Required actions depend on the server and Bind mechanism, though a safe procedure typically includes:

1. Issue the new password and update runtime secrets.
2. Instantiate a new `ContextSource`/pool or update via a supported rotation mechanism.
3. Stop new requests from borrowing from the old pool.
4. Wait/drain active contexts within a bounded timeout.
5. Destroy old idle contexts and call `destroy()` on the old pool.
6. Verify new connections Bind successfully with the new credentials.
7. Revoke the old password per directory policy.

Do not just overwrite an environment variable and assume idle contexts now use the new password. Likewise, locking a user or changing their password does not guarantee every already-bound connection is immediately terminated across all LDAP servers.

### 9.1. End-user password changes

With a dedicated Bind per authentication, the next `getContext(userDn, newPassword)` call binds with the new password and does not reuse any previous context. That is one reason Spring LDAP documents the `getContext(principal, credentials)` overload as bypassing native Java LDAP pooling.

Never keep end-user contexts in a pool just to save one Bind. That performance gain is dwarfed by risks of stale credentials, revoked permissions, and cross-identity misuse.

## 10. Validators do not replace identity isolation

`DefaultDirContextValidator` typically executes a small LDAP search to confirm the context still responds. It is not designed to verify which user currently owns the context.

| Check | Can it answer this? |
|---|---|
| Is the socket/LDAP context still alive? | Yes, via validation query |
| Is the LDAP server responding? | Yes |
| Can the context search an entry the Bind identity is allowed to read? | Yes |
| Is the context bound as Lan rather than Binh? | **Not by default** |
| Does the current user have permission to read the target entry? | Must check ACL/authorization for the target operation |
| Is the current user's password still valid? | No, if reusing an earlier bound context |

Even if a custom validator tries to check identity with a special query, it still needs to know **the expected principal of the current borrow**, and the pool key must guarantee contexts are borrowed per principal. Simply adding a query to a validator cannot fix a flawed pool key.

## 11. Testing against identity mix-ups

A unit test checking only active/idle counts is insufficient. Set up a test directory with two users and distinct ACLs:

```text
uid=lan,ou=people,dc=example,dc=org
uid=binh,ou=people,dc=example,dc=org

Lan:
  can read ou=employees
  cannot read ou=partners

Binh:
  can read ou=partners
  cannot read ou=employees
```

### 11.1. Sequential reuse test

Required scenario:

1. Lan's request borrows a context and reads an entry under `ou=employees`.
2. Close the context so the pool reclaims it.
3. Binh's request borrows a context next.
4. Verify Binh's operation reflects Binh's ACLs, not Lan's ACLs.
5. Repeat in reverse order: Binh first, then Lan.

If a shared pool uses dynamic identities improperly, the test catches it when:

- Binh reads an entry only Lan is allowed to read.
- Binh is denied access to an entry Binh owns because the context still carries Lan's identity.
- LDAP server audit logs show operations executing under the wrong principal.

### 11.2. Concurrent reuse test

Under concurrent execution, test:

- Many interleaved requests from Lan and Binh.
- One request holding a context long while another borrows a different context.
- Contexts returned to the pool after exceptions.
- One user logging out while another request is still running.
- An async task lacking the original HTTP request's `SecurityContext`.

Concurrency tests must repeat enough times and enforce real ACLs; never rely on a single passing run to claim isolation.

### 11.3. Test matrix

| Scenario | Expected outcome |
|---|---|
| Shared pool, one fixed service identity | Multiple requests reuse contexts; LDAP audit always shows the service DN |
| Dynamic `AuthenticationSource` + shared pool | Forbidden by design; integration tests detect cross-principal reuse |
| Lan binds separately, closes context, Binh binds separately | Binh is authenticated with Binh's credentials |
| Wrong password for Binh | Bind fails; never borrows Lan's context |
| Binh's password just changed | New Bind with old password fails; new password succeeds |
| Service password rotation | New pool uses new secret; old pool is drained/destroyed |
| `testOnBorrow` enabled | Only proves the context passes validation; does not replace identity tests |
| `ThreadLocal` changes between requests | Does not alter the principal of an already-pooled context |
| Read-only and read-write pools | Each pool type still enforces explicitly designed identities |
| Pool exhausted under high load | Waits/fails per max wait; never borrows another user's context |
| User locked after context was bound | Test server behavior and close/revoke policy; never assume connections auto-invalidate |
| Users A and B share a `uid` across two tenants | Identity must tie to the right directory/tenant, not compare `uid` alone |

## 12. Observing the pool and identities

With Spring LDAP Pool2, monitor:

- `getNumActive()`, `getNumIdle()`, and `getNumWaiters()`.
- Active/idle split by read-only and read-write.
- Borrow wait times, connection creation times, TLS handshakes, and Binds.
- Bind failure rates, connection invalidations, and ACL-denied LDAP operations.
- Pool drain/destroy events during service credential rotation.

Never put full user DNs, passwords, tokens, or session IDs in metric tags. High-cardinality tags and sensitive data turn monitoring into a leak vector.

A safe log event might look like:

```text
event=ldap_context_borrow
pool=service-directory
context_type=READ_ONLY
outcome=success
principal_class=SERVICE_ACCOUNT
request_id=...
```

Here `principal_class` is an application-defined label, not a real DN. For per-user binds, log a controlled identifier or pseudonymous subject ID if audit policy permits.

**Two-tier auditing:** the LDAP server typically sees the service account in a shared pool model; the application must record the acting user and corresponding authorization decision. If audit regulations require the LDAP server itself to see end-user identities, a service-account pool alone will not suffice; you need server-supported delegation or per-user Binds designed specifically for that requirement.

## 13. Anti-patterns to avoid

| Anti-pattern | Risk | Resolution |
|---|---|---|
| One shared pool with an `AuthenticationSource` reading the current user | Previous user's context handed to next user | Pool only a fixed service identity |
| Storing user passwords in `ThreadLocal` long-term | Credential leaks, async/cleanup bugs | Bind only per request when needed and close immediately |
| Enabling `testOnBorrow` to fix identity mismatches | Validator only checks connectivity | Fix pool/context lifecycle and identity boundaries |
| Using `READ_WRITE` pool for admins and `READ_ONLY` for regular users | Confusing context type with user roles | Enforce ACLs + app authorization; keep pool identities explicit |
| Putting passwords inside pool keys | Secret exposure, high cardinality, hard rotation | Never use raw passwords as keys |
| One pool for all tenants when each tenant has different credentials | Contexts reused across wrong tenants | Dedicated `ContextSource`/pools for finite tenants, or separate Binds |
| Storing user contexts in HTTP sessions | Long-lived sockets, logout doesn't close context | Short-lived contexts, closed in `finally` |
| Using an admin service account to bypass ACL errors | Huge blast radius if app is compromised | Grant least privilege per OU/attribute |
| Rotating credentials at runtime without draining the pool | Old bound contexts stay alive | Rotate via controlled pool lifecycle |
| Sharing a `DirContext` across multiple threads | JNDI contexts are not designed for arbitrary concurrent sharing | One context per unit of work; close properly |

## 14. Production design checklist

Before enabling pooling in a multi-user application:

1. **Define pool identity:** will all pooled contexts bind as one fixed service DN, or are principals dynamic?
2. **Check the pool key:** does the pool partition by principal? Standard Spring LDAP Pool2 partitions by read-only/read-write, not per user.
3. **Separate authentication from business access:** use dedicated Binds for user login; use a service-account pool plus app authorization for business queries.
4. **Enforce least-privilege ACLs:** grant the service account read/write access only to necessary OUs and attributes.
5. **Do not retain end-user passwords:** keep credentials out of sessions, logs, pool keys, and long-lived thread-locals.
6. **Enforce TLS:** proper LDAPS/StartTLS, complete trust chain and hostname verification.
7. **Configure pool limits:** max total, max per key, max idle, max wait, and validation tuned to real load.
8. **Test identity isolation:** two users with different ACLs, tested sequentially and concurrently.
9. **Test rotation:** rotate service/user passwords, drain old contexts, and verify new Binds.
10. **Close contexts properly:** always close in `finally`/appropriate wrapper; never hold contexts beyond the active request.
11. **Maintain audit trails:** distinguish the application actor from the LDAP Bind identity.
12. **Have a rollback path:** if identity-pooling issues arise, fall back to fresh unpooled contexts while investigating.

## 15. Self-evaluation questions

1. After an LDAP Bind succeeds, how does the identity of a `DirContext` change?
2. Why does `AuthenticationSource` being called on context creation not mean it is called before every request?
3. Which context categories does a standard Spring LDAP pool distinguish? Does the pool key include user DN/password?
4. What is the risk of wrapping an `LdapContextSource` using dynamic credentials inside `PoolingContextSource`?
5. Why does `testOnBorrow` fail to catch a context bound as the previous user?
6. How do `getReadOnlyContext()` and `getContext(principal, credentials)` differ?
7. Why does a fixed service-account model usually pair well with a shared pool?
8. If the LDAP server must audit exact end-user identities, does a service-account pool satisfy that requirement?
9. Why shouldn't raw passwords be placed into a pool key?
10. How must password rotation handle active and idle contexts?
11. How do you test that two users never receive each other's contexts?
12. Why does a `READ_ONLY`/`READ_WRITE` pool not replace ACLs and application authorization?

**Takeaways:** a bound LDAP context carries the **authenticated user's identity**. Spring LDAP's `AuthenticationSource` supplies credentials when creating a context, while standard pools reuse contexts by `READ_ONLY`/`READ_WRITE` key rather than user DN/password. Therefore, use a **pool with a fixed service account** for shared business operations, and use **separate Binds/contexts closed immediately** for per-user authentication. Never rely on validation to fix identity mismatches, never keep user passwords in pools or thread-locals, and always verify permissions using two identities with distinct ACLs.

### References

- Spring LDAP Reference — [Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): pool mechanics, read-only/read-write contexts, and Known Issues on Custom Authentication.
- Spring LDAP Reference — [Configuration: Custom Principal and Credentials Management](https://docs.spring.io/spring-ldap/reference/configuration.html): `AuthenticationSource`, static and dynamic principals/passwords.
- Spring LDAP API — [`ContextSource`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/ContextSource.html): `getReadOnlyContext`, `getReadWriteContext`, `getContext(principal, credentials)`.
- Spring LDAP API — [`PooledContextSource`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/factory/PooledContextSource.html): context-type keyed pool, validator configuration, and active/idle/waiter metrics.
- Spring LDAP API — [`PoolConfig`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/PoolConfig.html): pool limits, max wait, and validation settings.
- Spring LDAP API — [`AuthenticationSource`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AuthenticationSource.html): contract for supplying principals/credentials on context creation.
- Spring LDAP Reference — [User Authentication using Spring LDAP](https://docs.spring.io/spring-ldap/reference/user-authentication.html): `ContextSource.getContext`, finding DN before Bind, additional operation caveats, and `LdapClient.authenticate()`.
- Spring LDAP API — [`LdapClient.AuthenticateSpec`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapClient.AuthenticateSpec.html): querying users, supplying passwords, and executing authentication.
- Spring LDAP API — [`AbstractContextSource`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextSource.html): `AuthenticationSource`, native JNDI pooling, and context creation.
- Spring Security — [LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html): LDAP Bind authentication and Authentication management.
- IETF [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): Bind, authentication identity, and credential protection.
