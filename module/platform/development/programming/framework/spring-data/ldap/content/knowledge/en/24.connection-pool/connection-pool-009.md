# Coordinating Pooling with StartTLS and Compensating Transactions

A Spring Boot application connects to LDAP over StartTLS. Each request creates a `DirContext`, upgrades the connection to TLS, binds with a service account, and executes a few operations. This protects data in transit, yet incurs latency because every new connection must perform a TLS handshake. The development team enables built-in JNDI connection pooling to cut latency, only to discover that some requests receive contexts whose TLS state is unexpected.

Another business flow needs to create an employee entry and then add the employee's DN to a group. If the second operation fails, the application wants to undo the first operation. LDAP does not provide general ACID transactions across this sequence; Spring LDAP supports **compensating transactions** on the client side by recording state and executing compensating operations on rollback.

In the **Connection Pool** chapter of the **SPRING_DATA_LDAP** module, this lesson brings together three components: StartTLS to secure connections, Spring LDAP pooling to reuse already-secured contexts, and `ContextSourceTransactionManager` to manage compensating operations. You will understand a context's lifecycle, how to configure the pool, how to hold the same context across a transaction, rollback limitations, and how to test all three components together.

## 1. Learning objectives

After this lesson, you will be able to:

1. Describe the LDAP connection lifecycle when using StartTLS.
2. Explain why native JNDI connection pooling is unsuitable for contexts carrying StartTLS state.
3. Configure `LdapContextSource` with `DefaultTlsDirContextAuthenticationStrategy`.
4. Use Spring LDAP's `PooledContextSource` to reuse TLS-upgraded contexts.
5. Choose appropriate pool limits, validation, timeouts, and eviction settings.
6. Combine pooling with `TransactionAwareContextSourceProxy` and `ContextSourceTransactionManager`.
7. Write a service using `@Transactional` to group multiple LDAP operations and trigger compensation on error.
8. Explain scenarios where compensation cannot restore data.
9. Test TLS handshakes, pool reuse, pool exhaustion, rollbacks, and connection failures.

## 2. StartTLS mutates the state of an LDAP connection

StartTLS is an LDAP Extended Operation that upgrades an active LDAP connection to TLS without opening a separate LDAP-over-SSL socket. Unlike LDAPS, StartTLS starts with an `ldap://` URL and requires the client to complete a TLS handshake before sending credentials or sensitive data.

Typical lifecycle:

~~~mermaid
sequenceDiagram
    participant App as Spring application
    participant CS as ContextSource
    participant LDAP as LDAP server
    App->>CS: getReadWriteContext()
    CS->>LDAP: TCP connect + LDAP connection
    CS->>LDAP: StartTLS ExtendedRequest
    LDAP-->>CS: StartTLS ExtendedResponse
    CS->>LDAP: TLS handshake + certificate validation
    CS->>LDAP: SIMPLE Bind over TLS
    LDAP-->>CS: Bind success
    App->>LDAP: Search / Modify / Rename
    LDAP-->>App: LDAP result
    App->>CS: close DirContext
~~~

The crucial point is that **SIMPLE bind must happen after the TLS handshake succeeds**. If the TLS handshake fails, the application must abort the operation and close the context; never automatically fall back to binding over a plaintext LDAP connection.

### 2.1. StartTLS and LDAPS differ in when the upgrade occurs

| Characteristic | StartTLS | LDAPS |
| --- | --- | --- |
| URL | `ldap://host:389` | `ldaps://host:636` |
| Connection start | Plain LDAP connection, followed by StartTLS Extended Operation. | TLS handshake immediately upon opening the socket. |
| Bind timing | After StartTLS handshake succeeds. | After TLS handshake succeeds. |
| Connection state | The same LDAP association is upgraded. | LDAP runs inside TLS from the start. |
| Pooling | Must retain and reuse the upgraded context cleanly. | Also requires TLS-aware pooling; never use native JNDI pooling blindly without tracking TLS state. |

StartTLS is not a one-off certificate check that ends immediately. The TLS session continues protecting LDAP operations on that same connection until TLS is closed or the connection itself is closed.

### 2.2. Do not close the TLS layer while the context is still reused

JNDI `StartTlsResponse.close()` shuts down the TLS layer and reverts to the underlying LDAP connection. After that call, subsequent LDAP operations on the context may no longer be encrypted. Therefore, when Spring LDAP manages StartTLS and pooling, never grab `StartTlsResponse` manually and call `close()` at the end of each request.

Let Spring LDAP's `DirContextAuthenticationStrategy` manage StartTLS and the context lifecycle. When a context returns to the pool, the connection must remain TLS-protected so the next borrower does not accidentally use a plaintext connection.

## 3. Why is native JNDI pooling unsuitable for StartTLS?

The JNDI LDAP provider has built-in pooling, typically enabled via `com.sun.jndi.ldap.connect.pool`. This mechanism reuses connections without tracking every state change performed after the context was created.

Oracle JNDI warns against using native pooling on contexts where the application modifies connection state, such as:

- Invoking the StartTLS Extended Operation on the context.
- Changing `java.naming.security.principal`.
- Changing `java.naming.security.protocol`.

The provider does not manage those state transitions as part of its pool key or lifecycle. A connection upgraded to TLS or whose security properties changed may be reused in an unexpected state.

With Spring LDAP:

- Keep native pooling disabled (`setPooled(false)` in Java configuration).
- Use Spring LDAP-managed pooling, i.e., `PooledContextSource` or the corresponding pooling namespace configuration.
- Configure the StartTLS authentication strategy on the underlying `LdapContextSource`; the pool obtains contexts already processed by that strategy.

Spring LDAP recommends using the framework's own pool whenever a TLS authentication strategy is used. That pool knows which `ContextSource` created each context, supports validation, and manages when contexts return to the pool.

## 4. Role of each component

~~~text
LdapTemplate
    |
    v
TransactionAwareContextSourceProxy
    |
    v
PooledContextSource
    |
    v
LdapContextSource
    |
    +-- URL ldap://...
    +-- StartTLS authentication strategy
    +-- Bind service account after TLS handshake
~~~

| Component | Responsibility |
| --- | --- |
| `LdapContextSource` | Creates `DirContext`/`LdapContext`, opens the LDAP connection, and applies the authentication strategy. |
| `DefaultTlsDirContextAuthenticationStrategy` | Sends StartTLS, negotiates TLS, verifies certificate/hostname, and performs SIMPLE bind over the TLS channel. |
| `PooledContextSource` | Retains created `DirContext` instances, lends and reclaims contexts, validates idle/borrowed contexts, and evicts broken ones. |
| `TransactionAwareContextSourceProxy` | Holds the borrowed context across the transaction and records modifying operations for potential compensation. |
| `ContextSourceTransactionManager` | Coordinates client-side transactions, commits, or runs compensation on rollback. |
| `LdapTemplate` | Executes LDAP operations through the configured context source. |

The wrapping order matters:

1. Configure `LdapContextSource` with StartTLS.
2. Wrap that context source with `PooledContextSource`.
3. Pass the real pooled context source into `ContextSourceTransactionManager`.
4. Wrap the pool with `TransactionAwareContextSourceProxy`.
5. Configure `LdapTemplate` to use the transaction-aware proxy.

The transaction manager needs the real target context source to manage transactions. `LdapTemplate` needs the proxy so context acquisitions and closures are intercepted within the transaction.

## 5. Configuring StartTLS and Spring LDAP pooling

The following example uses Spring LDAP 4.1.x APIs with Commons Pool 2. The pool2 package name is `org.springframework.ldap.pool2`.

Ensure Commons Pool 2 is on the classpath. The Spring Boot LDAP starter/BOM can manage dependency versions; if using standalone Spring LDAP, inspect the dependency graph and declare the Commons Pool 2 version compatible with your Spring LDAP version.

### 5.1. Creating a context source with StartTLS

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.DefaultTlsDirContextAuthenticationStrategy;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConnectionConfiguration {

    @Bean
    DefaultTlsDirContextAuthenticationStrategy startTlsStrategy() {
        DefaultTlsDirContextAuthenticationStrategy strategy =
                new DefaultTlsDirContextAuthenticationStrategy();

        // Default is false. Change only when the LDAP server requires
        // graceful TLS shutdown and lifecycle has been tested with the pool.
        strategy.setShutdownTlsGracefully(false);

        return strategy;
    }

    @Bean
    LdapContextSource ldapTargetContextSource(
            DefaultTlsDirContextAuthenticationStrategy startTlsStrategy,
            DirectoryProperties properties) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(properties.url()); // ldap://ldap01.example.com:389
        source.setBase(properties.baseDn());
        source.setUserDn(properties.bindDn());
        source.setPassword(properties.bindPassword());

        // Do not use native JNDI pooling with StartTLS.
        source.setPooled(false);

        // StartTLS handshake occurs before SIMPLE bind.
        source.setAuthenticationStrategy(startTlsStrategy);

        return source;
    }
}
~~~

`DirectoryProperties` is an application-defined configuration type. Load the bind password from a secret manager or environment variables; never hardcode secrets in source code. Spring invokes `LdapContextSource` lifecycle initialization when managing the bean.

`DefaultTlsDirContextAuthenticationStrategy` uses SIMPLE authentication after TLS negotiation. If the server requires SASL EXTERNAL with a client certificate, look at `ExternalTlsDirContextAuthenticationStrategy` and configure the corresponding keystore/client certificate.

By default, the strategy uses JSSE's SSL socket factory and default hostname verification. Configure trusted CAs in the truststore of the exact JVM/container running the application; never use a `HostnameVerifier` that always returns `true` to bypass SAN mismatches.

### 5.2. Creating a pool with limits and validation

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool2.factory.PoolConfig;
import org.springframework.ldap.pool2.factory.PooledContextSource;
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;

@Configuration
public class LdapPoolConfiguration {

    @Bean
    PooledContextSource pooledContextSource(
            LdapContextSource ldapTargetContextSource) {

        PoolConfig poolConfig = new PoolConfig();
        poolConfig.setMaxTotal(32);
        poolConfig.setMaxTotalPerKey(16);
        poolConfig.setMaxIdlePerKey(8);
        poolConfig.setMaxWaitMillis(2_000);
        poolConfig.setTestOnBorrow(true);
        poolConfig.setTestWhileIdle(true);
        poolConfig.setTimeBetweenEvictionRunsMillis(60_000);

        PooledContextSource pool =
                new PooledContextSource(ldapTargetContextSource, poolConfig);

        // Validator is required when testOnBorrow/testWhileIdle is enabled.
        pool.setDirContextValidator(new DefaultDirContextValidator());

        return pool;
    }
}
~~~

This is an illustrative starting configuration, not an optimal size for every system. Tune values according to the directory server's connection limits, concurrent requests, transaction durations, and application instance count.

`DefaultDirContextValidator` executes a lightweight search with filter `objectclass=*`, a limit of one result, and a short default timeout. If the server denies reading `objectClass` at the default base DN, configure a custom validator with a base/filter permitted for the bind account. Never disable validation just to make tests pass without diagnosing why contexts are rejected.

### 5.3. Meaning of pool parameters

| Parameter | Meaning | How to choose |
| --- | --- | --- |
| `maxTotal` | Maximum total contexts in the pool. | Caps total read and write connections combined. |
| `maxTotalPerKey` | Maximum contexts per key type. | Read-only and read-write have separate pool keys. |
| `maxIdlePerKey` | Maximum idle contexts per key. | Avoid holding too many unused connections. |
| `maxWaitMillis` | Wait time for a context when the pool is full. | Pick a finite timeout so requests do not hang indefinitely. |
| `testOnBorrow` | Validates the context before handing to caller. | Useful when the server drops idle connections. |
| `testWhileIdle` | Validates idle contexts. | Must be paired with an eviction run interval. |
| `timeBetweenEvictionRunsMillis` | Interval for checking idle contexts. | Tune to match server-side idle timeouts. |

In pool2, `maxTotalPerKey` limits objects per context type; `maxTotal` limits overall objects. For example, `maxTotal=32` and `maxTotalPerKey=16` allow up to 16 read-only and 16 read-write contexts if both types are active.

When the pool is exhausted, `maxWaitMillis` determines how long callers wait before receiving a borrow error. Align this timeout with request timeouts and transaction timeouts. Never set `maxWaitMillis` too high when HTTP requests have short deadlines.

### 5.4. Validation does not replace TLS certificate validation

`testOnBorrow` verifies that a context can run an LDAP search. It does not replace:

- Certificate chain validation.
- Hostname/SAN verification.
- TLS protocol/cipher policy.
- Verifying the StartTLS handshake completed prior to bind.

Certificates must be verified right inside the TLS handshake when the context is created. The validator only checks whether an already-created context is still usable.

## 6. Keeping TLS state safe inside the pool

StartTLS is connection state, not a configuration flag living only inside `LdapTemplate`. When `PooledContextSource` creates a new context, the StartTLS strategy executes. When the caller closes the context wrapper, the pool reclaims the context for reuse; the connection must remain in its negotiated TLS state.

### 6.1. Never invoke StartTLS twice on a pool-managed context

If `LdapContextSource` already uses `DefaultTlsDirContextAuthenticationStrategy`, the application must not also call:

~~~java
// Do not do this manually on a context issued by PooledContextSource:
StartTlsResponse response =
        (StartTlsResponse) ldapContext.extendedOperation(new StartTlsRequest());
response.negotiate();
~~~

Calling StartTLS a second time can cause protocol errors or produce state the pool does not know how to manage. Let Spring's strategy perform the handshake exactly once when creating the physical context.

### 6.2. Never close the TLS layer manually at the end of a request

`StartTlsResponse.close()` reverts to an unencrypted LDAP association. If the application calls it and then returns the context to the pool, the connection may be reused in an unprotected state.

For contexts managed by Spring LDAP:

- Call `DirContext.close()` strictly via Spring's lifecycle; with a pool, this returns the context to the pool.
- Never retain a `DirContext` past the end of a method.
- Never store `StartTlsResponse` in a field or cache.
- Never mutate security properties on an already-created context.
- Let the pool evict the connection when a context breaks or expires.

### 6.3. `shutdownTlsGracefully`

`AbstractTlsDirContextAuthenticationStrategy` has a `shutdownTlsGracefully` property, defaulting to `false`. Some directory servers require shutting down the TLS layer gracefully before closing the context; others do not support it or respond improperly when the client requests graceful shutdown.

When using pooling, returning a context to the pool and destroying the physical connection happen at different times. Choose the setting according to your server, and test both context return and pool destroy/eviction. Never enable graceful shutdown based on guesswork; verify that reused connections stay in TLS state and that the server handles destruction properly.

### 6.4. Never mix custom per-user credentials into a shared service-account pool

`PooledContextSource` assumes read-only contexts share one authentication environment, and read-write contexts share one authentication environment. If every request changes DN/password per user via an `AuthenticationSource`, the pool may return a context created with another user's credentials.

For applications using a fixed service account, pooling by context type is appropriate. When per-user binds are needed, design separate pools/keys per principal or avoid sharing pools across differing credentials. Never allow a context bound as user A to be handed to user B's request.

## 7. Combining pooling with compensating transactions

LDAP does not offer general ACID transactions across the operation sequence Spring LDAP manages. `ContextSourceTransactionManager` performs client-side compensation:

1. Records necessary state prior to modifying operations.
2. Executes LDAP operations.
3. On commit, finalizes auxiliary cleanup steps.
4. On rollback, runs compensating operations to attempt restoring prior state.

Spring LDAP also holds **the same `DirContext` throughout the transaction**. The context is not returned to the pool after each `LdapTemplate` method; it is released only when the transaction completes.

### 7.1. Configuring the proxy and transaction manager

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.pool2.factory.PooledContextSource;
import org.springframework.ldap.transaction.compensating.manager.ContextSourceTransactionManager;
import org.springframework.ldap.transaction.compensating.manager.TransactionAwareContextSourceProxy;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
public class LdapTransactionConfiguration {

    @Bean
    TransactionAwareContextSourceProxy transactionAwareContextSource(
            PooledContextSource pooledContextSource) {

        return new TransactionAwareContextSourceProxy(pooledContextSource);
    }

    @Bean
    LdapTemplate ldapTemplate(
            TransactionAwareContextSourceProxy transactionAwareContextSource) {

        return new LdapTemplate(transactionAwareContextSource);
    }

    @Bean
    ContextSourceTransactionManager ldapTransactionManager(
            PooledContextSource pooledContextSource) {

        // Pass the real ContextSource, not the proxy.
        return new ContextSourceTransactionManager(pooledContextSource);
    }
}
~~~

Both context paths must be wired correctly:

- `ContextSourceTransactionManager` receives the real `PooledContextSource`.
- `LdapTemplate` receives the `TransactionAwareContextSourceProxy` wrapping the pool.

The proxy prevents `LdapTemplate` from closing the context currently in use by the transaction. The transaction manager uses the real pool to manage contexts and record operations needing compensation.

### 7.2. Attaching transactions at the service layer

Place transactions on service methods encompassing a business workflow, rather than on individual repository calls:

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EmployeeProvisioningService {

    private final LdapTemplate ldapTemplate;

    public EmployeeProvisioningService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Transactional(transactionManager = "ldapTransactionManager")
    public void createEmployeeAndAddToGroup(
            String uid,
            String commonName,
            String surname) {

        BasicAttributes employee = new BasicAttributes(true);
        BasicAttribute objectClass = new BasicAttribute("objectClass");
        objectClass.add("top");
        objectClass.add("person");
        objectClass.add("organizationalPerson");
        objectClass.add("inetOrgPerson");

        employee.put(objectClass);
        employee.put("uid", uid);
        employee.put("cn", commonName);
        employee.put("sn", surname);

        String employeeDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", uid)
                .build()
                .toString();
        String groupDn = "cn=employees,ou=groups";
        String employeeFullDn = LdapNameBuilder.newInstance("dc=example,dc=com")
                .add("ou", "people")
                .add("uid", uid)
                .build()
                .toString();

        // Operation 1: create employee entry.
        ldapTemplate.bind(employeeDn, null, employee);

        // Operation 2: add employee DN to the group's member attribute.
        ModificationItem addMember = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", employeeFullDn));

        ldapTemplate.modifyAttributes(
                groupDn,
                new ModificationItem[] { addMember });
    }
}
~~~

The example assumes `ContextSource` has base DN `dc=example,dc=com`, the `ou=people` and `ou=groups` OUs already exist, and the schema allows those object classes and attributes. DNs passed to `LdapTemplate` are relative to the configured base; the `member` value is the full DN of the referenced entry.

`LdapNameBuilder` constructs RDNs with proper DN escaping. Never concatenate DNs from user input with `+`, since `uid` could contain commas, plus signs, or characters requiring escaping. In production, validate `uid` against your system's identifier rules before creating the entry.

If adding the member fails, the exception escaping the method triggers transaction rollback. Spring LDAP can compensate the prior bind by unbinding the newly created entry.

For `@Transactional` to take effect, the method must be invoked through a Spring proxy (e.g., from another bean/service); self-invocation via `this.method()` bypasses the transaction interceptor under default proxy mode. Operations must flow through the `LdapTemplate` configured with the transaction-aware context source.

The example throws `DataAccessException` (a runtime exception) when an LDAP operation fails, triggering Spring's default rollback behavior. If your service throws checked exceptions and needs rollback, configure `rollbackFor` appropriately on `@Transactional`.

## 8. How does Spring LDAP compensate operations?

Spring LDAP records state before executing supported modifying operations: `bind`, `unbind`, `rebind`, `modifyAttributes`, and `rename`.

| LDAP operation | Preparation step | Compensation on rollback |
| --- | --- | --- |
| `bind` | Records DN, then creates entry. | Unbinds the newly created entry. |
| `rename` | Records old DN and new DN, then renames. | Renames back to the original DN. |
| `unbind` | Records original DN and computes temporary DN; renames entry to temp location. | Renames entry from temp location back to original DN. |
| `rebind` | Records original DN and new attributes; moves old entry to temp DN, then binds new entry. | Restores old entry from temp location. |
| `modifyAttributes` | Records DN and builds inverse modifications. | Applies inverse modifications to restore prior values. |

Some operations need a temporary DN because LDAP does not always allow reading back every attribute of an entry. For example, on `unbind`, Spring LDAP can rename the entry to a temporary location first, deleting the temporary entry only on commit. On rollback, the entry is renamed back to its original DN.

### 8.1. Temporary DNs and subtrees

`DefaultTempEntryRenamingStrategy` appends a suffix to the trailing RDN to build a temporary DN. This works well for many simple operations.

However, a parent entry cannot be renamed while it still has child entries. If you need to recursively delete a subtree within a transaction, the default strategy may fail. Spring LDAP provides `DifferentSubtreeTempEntryRenamingStrategy` to move temporary entries into another subtree. That temporary subtree must exist before the transaction runs.

Example structure:

~~~text
dc=example,dc=com
├── ou=people
├── ou=groups
└── ou=tempEntries
~~~

If business logic manipulates subtrees, configure a renaming strategy matching your topology and test both rollback and commit. Never lazily create `ou=tempEntries` inside the same transaction that needs it for compensation.

### 8.2. Compensation is not an atomic rollback

Spring LDAP's transaction manager is a **client-side** mechanism, not a server-side transaction:

- The LDAP server knows nothing about Spring transaction IDs or commit/rollback boundaries.
- There is no transaction isolation; other clients can read or modify entries between steps.
- If the network connection drops, the client may be unable to execute compensation.
- Compensation can fail due to ACLs, schema constraints, uniqueness rules, concurrent edits by another client, or server unavailability.
- A rollback failure can leave the directory in a state requiring manual inspection and recovery.

Therefore, never describe LDAP `@Transactional` as an ACID database transaction. It is a best-effort attempt to restore prior state using inverse operations, subject to protocol and directory state constraints.

## 9. How does the pool behave inside a transaction?

Suppose the read-write pool has `maxTotalPerKey=16`. A transaction begins and calls `ldapTemplate.bind(...)`; a read-write context is borrowed from the pool. The transaction continues with `modifyAttributes(...)`, and possibly `rename(...)`. Spring's transaction-aware proxy keeps the same context for the entire transaction.

~~~mermaid
sequenceDiagram
    participant Service
    participant Tx as ContextSourceTransactionManager
    participant Proxy as TransactionAwareContextSourceProxy
    participant Pool as PooledContextSource
    participant LDAP as LDAP server
    Service->>Tx: Begin transaction
    Service->>Proxy: bind(...)
    Proxy->>Pool: Borrow read-write context
    Pool->>LDAP: Reuse StartTLS context (or create + handshake)
    LDAP-->>Pool: Bind/context ready
    Pool-->>Proxy: DirContext
    Proxy->>LDAP: bind employee
    Service->>Proxy: modifyAttributes(...)
    Proxy->>LDAP: add member DN
    Service->>Tx: Commit
    Tx->>Proxy: Complete transaction
    Proxy->>Pool: Return context
~~~

During the transaction, the borrowed context occupies a pool slot. It is not returned after each individual operation. Only when the transaction finishes does the proxy allow closing the context; with a pooled context, this close returns the context to the pool for other requests.

### 9.1. Impact on pool sizing

The pool must be large enough for concurrent transactions, not just individual queries. For example:

- 12 concurrent write transactions can hold 12 read-write contexts until completion.
- A transaction lasting 10 seconds holds a slot much longer than one running in 100 ms.
- If the pool only allows 8 read-write contexts, subsequent transactions must wait or fail when `maxWaitMillis` expires.

Keep transactions short. Never perform HTTP calls, send emails, wait for user input, process large files, or run lengthy computations while holding an LDAP context inside a transaction.

### 9.2. Avoiding deadlock from pool exhaustion

A thread might hold a context in a transaction and call another service that borrows a second context from the same pool. If every slot is held by transactions waiting for a second slot, the application can stall until `maxWaitMillis` expires.

Reduce risk by:

- Avoiding nested transactions when unnecessary.
- Avoiding calling services that borrow a second context while already inside a context-holding transaction.
- Maintaining a consistent resource acquisition order.
- Setting finite timeouts on both the pool and LDAP operations.
- Monitoring active context counts and waiting threads.

## 10. Combining LDAP with databases or message brokers

Spring LDAP 4.0 removed legacy JDBC transaction integration. `ContextSourceTransactionManager` manages compensation for LDAP only; it does not create an XA transaction across databases or message brokers.

Suppose a workflow needs to:

1. Create an LDAP entry.
2. Insert a user ID into a SQL table.
3. Publish an `EmployeeCreated` event.

Never assume a single `@Transactional` annotation commits or rolls back all three resources atomically. A common design pattern is Saga/outbox:

- Persist business state and an outbox event inside the SQL transaction.
- Execute LDAP provisioning as an independent step with an idempotency key.
- Mark the outbox/job completed once the LDAP operation is confirmed.
- If LDAP fails, perform bounded retries or run business compensation.
- Run a reconciliation job to detect SQL/LDAP drift.

If LDAP operations run under a dedicated `ContextSourceTransactionManager`, specify that transaction manager explicitly in `@Transactional`. Never leave an ambiguous default transaction manager name expecting Spring to guess the resource.

## 11. Handling errors and uncertain states

| Error | Common cause | Resolution |
| --- | --- | --- |
| TLS handshake failure | Untrusted CA, expired certificate, hostname mismatch, or server rejects TLS config. | Check truststore, SANs, protocols/ciphers, and server logs; never fall back to plaintext. |
| Bind failure after StartTLS | Wrong DN/password or rejected by server policy. | Verify bind identity and permissions; confirm server logs show TLS handshake succeeded before bind. |
| `CommunicationException` | Connection dropped, server restarted, or network failure. | Evict broken context from pool; verify non-transient exception handling and retry policy. |
| Pool exhausted / `DataAccessResourceFailureException` (may wrap `NoSuchElementException`) | All slots borrowed or `maxWaitMillis` expired. | Inspect transaction duration, concurrency, pool sizing, and context leaks. |
| Validation failure | Idle context closed by server or validator search lacks permission. | Check validator ACL/base/filter and idle timeouts; never blindly disable validation. |
| Compensation failure | Network drop, changed ACL/constraints, or concurrent edit by another client. | Log rollback failure, queue operation for reconciliation, and inspect the directory. |
| `NameAlreadyBoundException` during compensation | Another client created an entry at the DN being restored. | Inspect current state before modifying; never overwrite automatically. |
| `NoPermissionException` on rollback | Bind identity lacks permission for the inverse operation. | Grant least-privilege permission needed or design compensation with a dedicated service identity. |

### 11.1. Never retry blindly when transaction outcome is unknown

If the connection drops while sending an operation or during rollback, the client cannot tell whether the server applied the operation. Never replay the entire transaction without verifying state:

1. Record the operation ID/correlation ID and `UNKNOWN` status.
2. Re-read relevant DNs/attributes over a fresh StartTLS-protected connection.
3. Compare actual state with expected state.
4. Execute only missing steps if the operation is idempotent or pre-checked.
5. If indeterminable, route to reconciliation/manual review.

An operation like `bind` is not idempotent if the DN already exists; an `ADD_ATTRIBUTE` operation can fail if the value was already added. Service logic must check state or use values/identifiers that reveal whether the step already ran.

## 12. Observing the pool and transactions

Monitor at least:

| Metric | Meaning |
| --- | --- |
| `ldap.pool.active.read` | Read-only contexts currently borrowed. |
| `ldap.pool.active.write` | Read-write contexts currently borrowed. |
| `ldap.pool.idle` | Idle contexts in the pool. |
| `ldap.pool.waiters` | Threads waiting to borrow a context. |
| `ldap.pool.borrow.duration` | Context borrow duration, including wait and validation. |
| `ldap.pool.validation.failure` | Contexts failing validation. |
| `ldap.starttls.handshake.failure` | StartTLS handshake failures during context creation. |
| `ldap.transaction.duration` | LDAP transaction duration. |
| `ldap.transaction.rollback` | Transactions requiring compensation. |
| `ldap.transaction.compensation.failure` | Failed compensating operations. |

`PooledContextSource` exposes metrics like active/idle/waiters via its API; you can register them as Micrometer gauges. Never use DNs, usernames, passwords, or filters as metric labels due to high cardinality and sensitive data.

Logs should include correlation ID, operation type, directory alias, result category, and transaction outcome. Never log bind passwords, raw TLS sessions, full LDAP attributes, or sensitive payloads.

## 13. Integration testing

Mocking `LdapTemplate` verifies that a service calls the right methods, yet cannot prove StartTLS, pool reuse, or compensation actually work. You need a test LDAP server supporting StartTLS and the pool configuration.

### 13.1. Test matrix

| Scenario | How to test | Expected result |
| --- | --- | --- |
| StartTLS handshake succeeds | Use a test server with a trusted certificate. | Context created; bind occurs only after handshake. |
| Untrusted CA | Use a truststore missing the server's CA. | Context creation fails; no plaintext bind. |
| Hostname mismatch | URL hostname does not match SAN. | TLS negotiation fails. |
| Native pooling disabled | Verify `setPooled(false)`/`native-pooling=false`. | StartTLS contexts bypass native JNDI pooling. |
| Spring pool reuses contexts | Borrow, search, close, borrow again; inspect server-side connection IDs. | TLS-upgraded context/connection is reused by the pool. |
| Idle context closed by server | Leave context idle past idle timeout with validation enabled. | Broken context is evicted and pool creates a new one. |
| Pool exhausted | Hold all concurrent slots, then borrow one more. | Caller waits up to `maxWaitMillis`, then fails gracefully. |
| Transaction holds one context | Call multiple `LdapTemplate` ops in one transaction and observe pool. | One context is held until the transaction finishes. |
| Rollback after `bind` | Bind an entry, then deliberately throw a runtime exception. | Compensation unbinds the newly created entry. |
| Rollback after `modify` | Modify an attribute, then trigger failure. | Compensation restores the prior value if directory constraints allow. |
| Concurrent updates | Two clients modify the same entry while a transaction is running. | Test demonstrates lack of transaction isolation; do not assume serializable outcomes. |
| Network drop during rollback | Cut connection after operation and before compensation. | Rollback failure recorded; reconciliation handles recovery. |
| Temporary DN for subtree | Recursively delete a fixture with child entries. | Uses matching renaming strategy and pre-existing temporary subtree. |
| TLS shutdown behavior | Test `shutdownTlsGracefully` per server type. | Both returned contexts and destroyed contexts maintain proper security lifecycle. |

### 13.2. Verifying no bind occurs before TLS

This is a critical security test:

1. Configure the test LDAP server to log StartTLS requests and Bind requests.
2. Create a new context via `LdapContextSource` with `DefaultTlsDirContextAuthenticationStrategy`.
3. Verify logs show StartTLS handshake completing before Bind.
4. Repeat with an invalid certificate.
5. Verify the handshake fails and the server never receives a SIMPLE bind on a plaintext connection.
6. Never enable packet/debug traces containing passwords in shared environments.

### 13.3. Verifying pool reuse preserves TLS

1. Borrow a context from `PooledContextSource`.
2. Execute a successful LDAP search over TLS.
3. Close the context to return it to the pool.
4. Borrow the next context of the same type.
5. Run an operation and verify the server still records a TLS connection.
6. Repeat after idle periods and after the server closes a connection.

If a subsequent borrow falls back to plaintext LDAP, stop testing and inspect StartTLS lifecycle, native pooling, any `StartTlsResponse.close()` calls, and how contexts return to the pool.

### 13.4. Testing compensation

Prepare a dedicated test OU and two observable operations:

1. Service binds an employee entry.
2. Service adds the employee DN to a group's `member` attribute.
3. Test makes the second operation fail or throws an exception after the first operation.
4. Transaction manager triggers rollback.
5. Re-search the directory to verify the employee entry was removed and the group no longer contains the added member.

Run an additional test dropping the network during rollback. Expect the system to report compensation failure/`UNKNOWN` and emit a reconciliation signal rather than assuming state was restored.

## 14. Pre-release checklist

- [ ] `LdapContextSource` uses `DefaultTlsDirContextAuthenticationStrategy` or an appropriate TLS strategy.
- [ ] Certificate chain and hostname/SAN are verified.
- [ ] Bind happens only after the StartTLS handshake succeeds.
- [ ] Native JNDI pooling is disabled.
- [ ] Spring LDAP's `PooledContextSource` is used for StartTLS contexts.
- [ ] Pool has finite `maxTotal`, `maxTotalPerKey`, and `maxWaitMillis` sized for load.
- [ ] Validator has search permission on the configured base/filter.
- [ ] `testOnBorrow`/`testWhileIdle` match the directory's idle timeout.
- [ ] Pool never mixes contexts with differing user credentials.
- [ ] `ContextSourceTransactionManager` receives the real pooled context source.
- [ ] `LdapTemplate` receives `TransactionAwareContextSourceProxy`.
- [ ] Transactions are placed at the service layer and invoked through Spring proxies.
- [ ] Subtree delete/rebind uses an appropriate temporary DN strategy.
- [ ] Rollback failures and network uncertainty have a reconciliation procedure.
- [ ] No assumptions that LDAP compensation provides ACID/XA or isolation.
- [ ] Integration tests verify TLS, pool reuse, pool exhaustion, and compensation.

## 15. Case study exercise

An HR application connects to OpenLDAP over StartTLS. Each request creates a new context and performs two operations: creating an employee entry, then adding the employee DN to the `cn=employees` group. The team wants to improve performance with connection pooling and automatically undo changes if the group update step fails.

A developer sets `com.sun.jndi.ldap.connect.pool=true`, invokes StartTLS manually on the context, and calls `StartTlsResponse.close()` at the end of the request. The developer also adds `@Transactional`, yet `LdapTemplate` still uses `LdapContextSource` directly without a transaction-aware proxy.

**Questions:**

1. Why is native JNDI pooling unsuitable for contexts using StartTLS?
2. How does StartTLS differ from LDAPS in TLS handshake timing?
3. Why must `StartTlsResponse.close()` not be called before returning the context to the pool?
4. Which Spring LDAP pool class should be used to reuse StartTLS contexts?
5. What step does `DefaultTlsDirContextAuthenticationStrategy` execute before SIMPLE bind?
6. Why must `native-pooling=false` be kept when using a TLS strategy?
7. What problems do `testOnBorrow` and `testWhileIdle` help address?
8. How does `maxTotalPerKey` differ from `maxTotal`?
9. Why do long-running transactions quickly exhaust the pool?
10. What roles do `ContextSourceTransactionManager` and `TransactionAwareContextSourceProxy` play?
11. If creating the entry succeeds but adding the group member fails, how can Spring LDAP compensate?
12. Why can't compensation guarantee recovery if the network drops during rollback?
13. Why must the transaction manager receive the real pooled context source while `LdapTemplate` uses the proxy?
14. If you need to delete a subtree containing child entries, why might `DefaultTempEntryRenamingStrategy` be unsuitable?
15. Propose a test proving a connection returned to the pool remains in TLS state.

**Answer hints:**

- Native JNDI pooling does not track connection state transitions after context creation, including StartTLS.
- StartTLS opens a plain LDAP connection and upgrades via an Extended Operation; LDAPS uses TLS from socket creation.
- `StartTlsResponse.close()` closes the TLS layer and reverts to plaintext LDAP.
- Use `PooledContextSource`/Spring LDAP pooling, not native JNDI pooling.
- The TLS strategy sends StartTLS, negotiates TLS, and only then applies SIMPLE authentication.
- The pool keeps the TLS-upgraded connection; native pooling does not manage that state.
- Validation helps evict contexts closed by the server or no longer functional.
- `maxTotal` caps the whole pool; `maxTotalPerKey` caps each context type such as read-only/read-write.
- A transaction holds the same context until completion, so the slot is not released early.
- The transaction manager coordinates compensation; the proxy lets `LdapTemplate` retain the context and record operations inside the transaction.
- `bind` can be compensated with `unbind`; `modifyAttributes` can be compensated with inverse modifications.
- Network loss prevents the client from sending compensating operations to the directory; state requires reconciliation.
- The manager needs the real context source to coordinate; the template needs the proxy so operations are intercepted.
- A parent entry cannot be renamed while child entries exist; a strategy moving to a temporary subtree may fit better.
- Borrow, operate, return context, borrow again, and verify the server still records a TLS connection; repeat with an invalid certificate and verify no plaintext bind occurs.

## 16. Takeaways

**StartTLS mutates connection state, so never use native JNDI pooling for StartTLS contexts.** Spring LDAP provides `DefaultTlsDirContextAuthenticationStrategy` to upgrade the connection and bind after the TLS handshake; Spring LDAP's `PooledContextSource` safely reuses secured contexts while supporting validation and eviction.

To use compensation, `ContextSourceTransactionManager` must manage the real pooled context source, while `LdapTemplate` uses `TransactionAwareContextSourceProxy`. Transactions hold the same `DirContext` until completion; therefore transaction duration directly affects occupied pool slots. Spring LDAP only provides client-side compensating transactions without isolation and cannot guarantee rollback if the network drops. Test the TLS lifecycle, pool reuse, pool exhaustion, rollback, and reconciliation against your exact directory server and version before releasing.

### References

- [Spring LDAP 4.1 — Pooling Support](https://docs.spring.io/spring-ldap/reference/4.1/pooling.html)
- [Spring LDAP 4.1 — Configuration and TLS Authentication](https://docs.spring.io/spring-ldap/reference/4.1/configuration.html)
- [Spring LDAP 4.1 — Transaction Support](https://docs.spring.io/spring-ldap/reference/4.1/transaction-support.html)
- [Spring LDAP API — PooledContextSource](https://docs.spring.io/spring-ldap/reference/4.1/api/java/org/springframework/ldap/pool2/factory/PooledContextSource.html)
- [Spring LDAP API — PoolConfig](https://docs.spring.io/spring-ldap/reference/4.1/api/java/org/springframework/ldap/pool2/factory/PoolConfig.html)
- [Spring LDAP API — DefaultTlsDirContextAuthenticationStrategy](https://docs.spring.io/spring-ldap/reference/4.1/api/java/org/springframework/ldap/core/support/DefaultTlsDirContextAuthenticationStrategy.html)
- [Spring LDAP API — ContextSourceTransactionManager](https://docs.spring.io/spring-ldap/reference/4.1/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html)
- [Spring LDAP API — TransactionAwareContextSourceProxy](https://docs.spring.io/spring-ldap/reference/4.1/api/java/org/springframework/ldap/transaction/compensating/manager/TransactionAwareContextSourceProxy.html)
- [Spring LDAP API — LdapNameBuilder](https://docs.spring.io/spring-ldap/reference/4.1/api/java/org/springframework/ldap/support/LdapNameBuilder.html)
- [Oracle JNDI Tutorial — Pooling](https://docs.oracle.com/javase/jndi/tutorial/ldap/pool.html)
- [Oracle JNDI Tutorial — The Start TLS Extension](https://docs.oracle.com/javase/jndi/tutorial/ldap/ext/starttls.html)
- [Java SE — StartTlsResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/ldap/StartTlsResponse.html)
