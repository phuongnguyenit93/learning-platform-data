# Verifying That Pool, Authentication, and Transaction Configurations Work Together

In the **Compensating Transactions** chapter of **SPRING_DATA_LDAP**, an application often needs to combine three mechanisms: **LDAP authentication**, **connection pooling**, and **compensating transactions**. Each mechanism solves a separate problem. Authentication establishes the acting identity; the pool reuses opened and bound LDAP connections; the transaction manager tracks changes to attempt restoring initial state when a business workflow fails.

Consider an employee account provisioning flow. The application creates an employee entry, adds the employee's DN to a group, and updates a status attribute. If the final operation fails, the application wants to undo the earlier LDAP changes. Meanwhile, operations must run under a service account with appropriate permissions, connections must be reused safely, and contexts must only return to the pool after the transaction finishes.

A misconfiguration can cause repositories to use a ContextSource not managed by the transaction manager; cause write operations to escape the transaction; cause contexts to close or return to the pool too early; or cause a connection bound as the service account to be reused under a different user's identity. This lesson verifies the entire path from configuration beans through operations, rollback, and returning contexts to the pool.

**Objectives:** understand the limits of Spring LDAP compensating transactions; wire `ContextSource`, `PooledContextSource`, `TransactionAwareContextSourceProxy`, `LdapTemplate`, and `ContextSourceTransactionManager` properly; keep the service Bind stable in the pool; separate user Bind from service connections; use `@Transactional` at the service boundary; verify permissions for both forward and compensating operations; and build integration tests proving commit, rollback, pool return, identity isolation, and error handling.

## 1. Three Mechanisms That Must Work Together

| Mechanism | Question It Answers | Spring LDAP Components |
| --- | --- | --- |
| **Authentication** | Under which identity is the connection operating? | `LdapContextSource`, Bind credentials, `ContextSource.getContext(principal, credentials)` |
| **Connection pooling** | Which contexts/connections can be reused? | `PooledContextSource` or `PoolingContextSource` |
| **Compensating transaction** | If a sequence of changes fails, which compensating operations can run? | `ContextSourceTransactionManager`, `TransactionAwareContextSourceProxy` |

In a typical application, repositories and `LdapTemplate` use a least-privilege service account. The service account is configured on the target ContextSource, and its read/write contexts are pooled. When a service method begins a transaction, the transaction manager binds a `DirContext` to the transaction. The proxy holds that context open across operations, records compensable changes, and only lets the context close and return to the pool once the transaction completes.

User Bind serves a different purpose. When an employee signs in, the application verifies the employee's credentials by binding with the DN and password they supplied. That Bind outcome does not alter the service identity used by repositories.

## 2. What Are the Limits of LDAP Transactions?

### 2.1. One LDAP Update Operation vs. a Multi-Operation Transaction

The core LDAP protocol processes operations such as Add, Delete, Modify, and ModifyDN one operation at a time. A single operation updating one entry has its own semantics; that does not turn a sequence of multiple operations across multiple entries into an ACID transaction automatically.

RFC 5805 describes an LDAP Transactions Extension with Start Transaction, Transaction Specification Control, and End Transaction. That RFC is published at **Experimental** status, not a mandatory feature of every LDAP server. A client can only use that extension when the target server genuinely implements and advertises support for it.

Spring LDAP's `ContextSourceTransactionManager` implements a different mechanism: **client-side compensating transactions**. The server does not receive a transaction ID to group multiple operations into one atomic commit. Spring records the necessary state before each change and executes compensating operations if the Spring transaction rolls back.

### 2.2. Spring LDAP Compensating Transactions Are Not Server-Side ACID Transactions

Spring LDAP can help group write operations inside a service method and restore many routine changes. However, this mechanism does not provide all guarantees of a database transaction:

- **No isolation:** other clients can still edit the same entry while the application's transaction is running.
- **No server-side atomic commit:** the LDAP server does not know the sequence of operations belongs to a single transaction.
- **Rollback requires an active connection:** if the network drops or the server becomes unreachable when compensating operations must run, Spring cannot guarantee recovery.
- **Compensating operations can also fail:** ACLs, schemas, naming contexts, temporary DNs, or data state can cause restoration operations to be rejected.
- **There is overhead:** the framework must read/write extra data to record state and execute compensation.

Therefore, call this a compensating transaction and test recoverability per operation type. Never market it as an ACID LDAP transaction.

### 2.3. When Should You Use It?

Useful when a use case involves multiple related LDAP writes, such as:

- Creating a user and adding the user to a group.
- Renaming a DN and updating references within the same directory.
- Updating multiple related attributes and entries.
- Deleting or replacing entries inside a provisioning workflow.

If a request only performs a single isolated `modifyAttributes`, the transaction manager usually brings little benefit. Weigh the recording and rollback overhead against the actual operation count.

## 3. How Does Spring LDAP Record and Compensate Each Operation?

The transaction-aware proxy intercepts supported modifying operations and records the required data before executing them.

| LDAP Operation | Prepare / Commit | Compensating Operation on Rollback |
| --- | --- | --- |
| `bind` | Record DN and create entry | `unbind` newly created entry |
| `rename` | Record old DN and new DN, then rename | Rename entry back to original DN |
| `unbind` | Record old DN, move entry to temporary DN; delete temporary entry only on commit | Rename entry from temporary DN back to old DN |
| `rebind` | Record DN and new attributes, move old entry to temporary DN; commit creates new entry and deletes temp copy | Return old entry from temporary DN back to original DN |
| `modifyAttributes` | Record DN and build inverse ModificationItems | Execute inverse modifications to restore attributes |

Two points directly affect configuration:

1. Compensating operations must run under the **same service identity** used by the transaction.
2. Several operations require temporary entry renaming. ACLs must allow rename operations and the temporary DN must be valid in the schema/topology.

### 3.1. Temporary DNs and ACL Permissions

`DefaultTempEntryRenamingStrategy` typically appends a suffix to the current RDN. For example:

~~~text
Original DN:
    uid=lan,ou=people,dc=example,dc=org

Temporary DN:
    uid=lan_temp,ou=people,dc=example,dc=org
~~~

The application must ensure:

- Temporary DNs do not collide with other entries.
- Schema allows the temporary RDN value.
- The service account has permission to rename to the temporary DN and back.
- ACLs allow auxiliary read/write operations required by recorders and executors.

When deleting a multi-level entry tree, the default strategy may be unsuitable. A parent entry cannot be renamed while it still has children; for recursive deletion, consider `DifferentSubtreeTempEntryRenamingStrategy` and pre-create the temporary subtree per Spring LDAP documentation.

### 3.2. Permissions for the Forward Operation Alone Are Insufficient

For example, a service account might be allowed to delete an entry yet lack permission to rename that entry. An `unbind` operation inside a compensating transaction may need to rename to a temporary DN before commit. In that case, the forward operation desired by the application cannot complete through the compensating mechanism.

Test both directions:

- Is the business operation permitted?
- Is the corresponding compensating operation permitted?

Never validate ACLs solely with an isolated `delete` or `modify` call.

## 4. The Proper Path for ContextSource, Pool, and Transaction Proxy

A configuration can be illustrated as follows:

~~~mermaid
flowchart TD
    BASE["LdapContextSource\nTLS + service DN/password"]
    POOL["PooledContextSource\npool read/write contexts"]
    PROXY["TransactionAwareContextSourceProxy"]
    TEMPLATE["LdapTemplate"]
    REPOS["Spring Data LDAP repositories"]
    TX["ContextSourceTransactionManager"]
    SERVICE["Transactional service"]
    AUTH["User Bind verifier"]

    BASE --> POOL
    POOL --> PROXY
    PROXY --> TEMPLATE
    TEMPLATE --> REPOS
    SERVICE --> REPOS
    SERVICE --> TEMPLATE
    TX --> POOL
    AUTH --> BASE
~~~

This ordering is the most important part:

1. `LdapContextSource` creates contexts with TLS and stable service credentials.
2. `PooledContextSource` wraps the target ContextSource to manage read-only/read-write contexts.
3. `TransactionAwareContextSourceProxy` wraps **that exact pool instance**.
4. `LdapTemplate` uses the transaction-aware proxy.
5. Spring Data LDAP repositories use that `LdapTemplate`.
6. `ContextSourceTransactionManager` receives the **target pool**, not the transaction-aware proxy.

The transaction manager and proxy must reference the exact same target ContextSource. If they point to two different pools or two different ContextSources, the transaction manager will hold one context while repositories operate on another.

### 4.1. Why Must LdapTemplate Use TransactionAwareContextSourceProxy?

This proxy makes `DirContext` instances obtained from the ContextSource aware of the current transaction:

- Within a transaction, the context is not closed after each operation.
- Modifying operations are recorded so compensating operations can execute.
- Subsequent calls in the same transaction reuse the transaction-bound context.
- Only when the transaction finishes is the context closed or returned to the pool.

If `LdapTemplate` uses `LdapContextSource` or `PooledContextSource` directly, operations run outside the compensating transaction recording mechanism.

### 4.2. Why Does the Transaction Manager Receive the Target Pool?

`ContextSourceTransactionManager` must know the actual ContextSource the transaction is using. The Spring LDAP API requires the `ContextSource` passed to the manager to be the **target** of `TransactionAwareContextSourceProxy`. When pooling is enabled, that target is `PooledContextSource`.

Do not pass the proxy into the manager merely because the proxy is the ContextSource seen by LdapTemplate. Using the same target object as the synchronization key lets both manager and proxy locate the same transaction-bound context.

## 5. Configuring Spring LDAP 4.x in Java

The example below uses Spring LDAP pool2 (`PooledContextSource`) and a stable service account. Adjust URLs, base DN, secrets, package scans, and pool sizes for your actual environment.

### 5.1. Creating the Service ContextSource

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryTargetConfiguration {

    @Bean
    LdapContextSource serviceLdapContextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://directory.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn(
            "uid=app-service,ou=services,dc=example,dc=org"
        );
        source.setPassword(loadServicePassword());

        // Spring LDAP pool will manage contexts.
        // Do not enable native JNDI pooling on the target ContextSource.
        source.setPooled(false);
        return source;
    }

    private String loadServicePassword() {
        // Read from a secret manager or application configuration binding.
        return System.getenv("LDAP_SERVICE_BIND_PASSWORD");
    }
}
~~~

`loadServicePassword()` only illustrates the secret source. In production, use your platform's secret-management mechanism and avoid logging or storing passwords in repositories.

If using StartTLS instead of LDAPS, configure an appropriate `DirContextAuthenticationStrategy` on the target ContextSource. Use Spring LDAP's pool to manage contexts; never enable native JNDI pooling for contexts carrying StartTLS state.

### 5.2. Creating Pool2 and Validator

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool2.factory.PoolConfig;
import org.springframework.ldap.pool2.factory.PooledContextSource;
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;

@Configuration
public class DirectoryPoolConfiguration {

    @Bean
    PooledContextSource pooledContextSource(
            LdapContextSource serviceLdapContextSource) {

        PoolConfig config = new PoolConfig();
        config.setMaxTotal(24);
        config.setMaxTotalPerKey(12);
        config.setMaxIdlePerKey(8);
        config.setMinIdlePerKey(1);
        config.setMaxWaitMillis(2_000);
        config.setBlockWhenExhausted(true);
        config.setTestOnBorrow(true);
        config.setTestWhileIdle(true);
        config.setTimeBetweenEvictionRunsMillis(30_000);

        PooledContextSource pool = new PooledContextSource(config);
        pool.setContextSource(serviceLdapContextSource);
        pool.setDirContextValidator(new DefaultDirContextValidator());
        return pool;
    }
}
~~~

Pool values in the example are starting points for testing, not optimal values for every workload:

- `maxTotal` caps the total number of contexts in the pool.
- `maxTotalPerKey` caps contexts per pool key, usually separating read-only and read-write.
- `maxIdlePerKey` and `minIdlePerKey` control idle context counts.
- `maxWaitMillis` caps how long a request waits for a context when the pool is exhausted.
- `testOnBorrow` validates the context before handing it to a caller.
- `testWhileIdle` validates idle contexts during eviction runs.

`DefaultDirContextValidator` runs a small check Search, defaulting to an empty base, filter `objectclass=*`, a single-result limit, and a short timeout. If directory ACLs forbid Search at the default base, configure a validator/base/filter suited to your target server. Passing validation only proves the context responded to that check; it does not prove the service account has permissions for all business or compensating operations.

### 5.3. Creating the Transaction-Aware Proxy, LdapTemplate, and Transaction Manager

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.pool2.factory.PooledContextSource;
import org.springframework.ldap.transaction.compensating.manager.ContextSourceTransactionManager;
import org.springframework.ldap.transaction.compensating.manager.TransactionAwareContextSourceProxy;

@Configuration
public class DirectoryTransactionConfiguration {

    @Bean
    TransactionAwareContextSourceProxy transactionAwareContextSource(
            PooledContextSource pooledContextSource) {
        return new TransactionAwareContextSourceProxy(pooledContextSource);
    }

    @Bean
    LdapTemplate transactionalLdapTemplate(
            TransactionAwareContextSourceProxy transactionAwareContextSource) {
        return new LdapTemplate(transactionAwareContextSource);
    }

    @Bean
    ContextSourceTransactionManager ldapTransactionManager(
            PooledContextSource pooledContextSource) {
        return new ContextSourceTransactionManager(pooledContextSource);
    }
}
~~~

Verify that:

- `transactionAwareContextSource` wraps the `pooledContextSource` bean.
- `ldapTransactionManager` receives that exact same `pooledContextSource` bean.
- `transactionalLdapTemplate` uses the transaction-aware proxy.
- No separate `PooledContextSource` is created just for the transaction manager.
- No repository creates its own `LdapTemplate` with a different ContextSource.

The `ContextSourceTransactionManager` constructor taking `ContextSource` is the current API; the no-arg constructor and old setter were deprecated starting in Spring LDAP 4.1.

### 5.4. Pointing Spring Data Repositories at the Right LdapTemplate

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@EnableLdapRepositories(
    basePackages = "com.example.directory.repository",
    ldapTemplateRef = "transactionalLdapTemplate"
)
public class DirectoryRepositoryConfiguration {
}
~~~

Spring Data LDAP repositories look for a bean named `ldapTemplate` by default. When your template has a different name, specify `ldapTemplateRef` so repositories use the transaction-aware template. Never let repositories silently pick up another `LdapTemplate` pointing straight at the target ContextSource.

If the application only has one `LdapTemplate`, you can name the bean `ldapTemplate`; what still matters is that it is constructed with `TransactionAwareContextSourceProxy`.

## 6. Using Transactions at the Service Boundary

A transaction should wrap a business use case, typically at the service layer. Repositories still execute small operations; the service decides which multiple operations must be compensated together.

Example:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.ldap.core.LdapTemplate;
import javax.naming.directory.ModificationItem;

@Service
public class DirectoryProvisioningService {

    private final PersonRepository personRepository;
    private final LdapTemplate transactionalLdapTemplate;

    public DirectoryProvisioningService(
            PersonRepository personRepository,
            LdapTemplate transactionalLdapTemplate) {
        this.personRepository = personRepository;
        this.transactionalLdapTemplate = transactionalLdapTemplate;
    }

    @Transactional(transactionManager = "ldapTransactionManager")
    public void provision(PersonEntry person,
                          String groupDn,
                          ModificationItem[] membershipChanges) {

        personRepository.save(person);
        transactionalLdapTemplate.modifyAttributes(
            groupDn, membershipChanges
        );
    }
}
~~~

In this example, both the repository and the template must use the same `transactionalLdapTemplate`. When both operations sit inside one transaction, the proxy records changes and the transaction manager coordinates commit/rollback.

### 6.1. Spring AOP Must Actually Create the Transaction

`@Transactional` operates via Spring proxies. Conditions to verify:

- The service is a Spring-managed bean in the container.
- The transactional method is invoked from another bean through the Spring proxy.
- The method is not private/final in ways incompatible with the active proxy mode.
- The transactional method is not called via self-invocation inside the same object expecting AOP to open a transaction.
- The transaction manager is explicitly set via `transactionManager = "ldapTransactionManager"` when multiple managers exist.

By default, Spring rolls back on unchecked exceptions (`RuntimeException`) and `Error`. If a use case requires rollback on checked exceptions, declare an appropriate `rollbackFor`:

~~~java
@Transactional(
    transactionManager = "ldapTransactionManager",
    rollbackFor = Exception.class
)
public void provisionWithCheckedFailure(...) throws Exception {
    // Multiple LDAP writes in the same transaction.
}
~~~

Never catch and swallow an exception inside the method if business logic expects Spring to mark the transaction for rollback. When translating errors, throw an appropriate exception after recording the cause.

### 6.2. Check Which Operations Go Through the Proxy

Modifying operations supported by Spring LDAP compensating transactions include:

- `bind`
- `unbind`
- `rebind`
- `rename`
- `modifyAttributes`

If code calls JNDI directly using a `DirContext` obtained from another ContextSource, uses a non-transaction-aware `LdapTemplate`, or calls write APIs outside the proxy, the manager does not automatically record those operations.

Never assume every side effect inside an `@Transactional` method is undone. Only LDAP modifications flowing through the transaction-aware proxy's access path participate in compensation.

## 7. Authentication Must Preserve the Right Identity

### 7.1. Service Bind Used by Repositories and Pool

A service account typically has a stable identity:

~~~text
uid=app-service,ou=services,dc=example,dc=org
~~~

Contexts obtained via `getReadOnlyContext()` and `getReadWriteContext()` from the pool all use this service identity. The service account needs read/write permissions aligned with the use case and compensating operations.

Never alter the Bind identity of a context sitting in the pool. Connections returned to the pool can be borrowed by other requests; identity must never mutate outside the lifecycle managed by ContextSource/pool.

### 7.2. User Bind Uses User Credentials

When authenticating an employee, the application uses the employee's DN and password to open a dedicated authentication context:

~~~java
import javax.naming.directory.DirContext;
import org.springframework.ldap.AuthenticationException;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.support.LdapUtils;

public final class DirectoryUserAuthenticator {

    private final LdapContextSource authenticationContextSource;

    public DirectoryUserAuthenticator(
            LdapContextSource authenticationContextSource) {
        this.authenticationContextSource = authenticationContextSource;
    }

    public boolean verify(String userDn, String suppliedPassword) {
        DirContext userContext = null;
        try {
            userContext = authenticationContextSource.getContext(
                userDn, suppliedPassword
            );
            return true;
        } catch (AuthenticationException ex) {
            return false;
        } finally {
            LdapUtils.closeContext(userContext);
        }
    }
}
~~~

This example only illustrates Bind verification. In production code, distinguish authentication rejections from TLS errors, timeouts, server unavailability, and configuration bugs; never collapse every exception into "wrong password."

User Bind does not need to read `userPassword` or compare hashes in Java. The directory verifies credentials during Bind. The authentication context must be closed after use and never shared across requests.

### 7.3. User Bind Must Never Borrow from the Service Pool

`PooledContextSource` pools contexts obtained via `getReadOnlyContext()` and `getReadWriteContext()` assuming a stable environment/identity per pool key. Spring LDAP warns that using a thread/user-varying `AuthenticationSource` with such a pool does not behave as many expect: the pool can be created using the first user's credentials and reused for subsequent requests.

Therefore:

- Pool a service account with a stable identity.
- Perform user authentication via `getContext(userDn, password)` on a separate path.
- Close the user context immediately after Bind verification completes.
- Never store user passwords in pools or caches.
- Never rebind a service pool context to a user identity.

`getContext(principal, credentials)` acquires a context for specific credentials, distinct from the read-only/read-write pool paths. Verify behavior in your Spring LDAP version; never assume user contexts are pooled like service contexts.

### 7.4. Authentication Should Not Sit Inside a Provisioning Transaction

Credential verification is a separate step. Never open a compensating transaction for provisioning operations and then change the Bind identity on the transaction-held context. Provisioning transactions need a single stable service identity from start until commit/rollback.

A typical flow:

1. Resolve the user's DN using a safe filter.
2. Perform User Bind to verify credentials.
3. Construct the authenticated principal.
4. Check authorization and policy.
5. If provisioning is needed, invoke a separate service method carrying the LDAP transaction under the service account.

### 7.5. Anonymous Read-Only Has Limits with Compensating Transactions

Spring LDAP does not support `anonymous-read-only="true"` together with compensating transaction support. This configuration is rejected because transactions need consistent contexts to record and execute compensating operations. If your application needs anonymous reads for a public use case, design a separate ContextSource/read path outside the compensating transaction flow.

## 8. Pool and Transaction Jointly Manage Context Lifecycle

### 8.1. Inside a Transaction, the Context Is Held Until Completion

For non-transactional requests, a typical operation borrows a context, runs Search/Modify, and closes the context. If the ContextSource is pooled, `close()` returns the context to the pool.

Inside a compensating transaction:

1. The transaction manager acquires a context from the target ContextSource.
2. The context is bound to the active transaction.
3. `LdapTemplate` obtains the context via the transaction-aware proxy.
4. Operations within the same transaction reuse that bound context.
5. `close()` called by the template does not return the context to the pool mid-transaction.
6. Only when the transaction commits/rolls back and cleanup finishes is the context closed.
7. The pooled context returns to the pool or is discarded if the connection is no longer valid.

### 8.2. Why Can Long Transactions Exhaust the Pool?

A transaction holds a context for its entire duration. If a service method performs LDAP writes and also calls HTTP APIs, waits on a message broker, or processes large files, the context remains pinned and cannot serve other requests.

Guidelines:

- Keep transactions short and include only LDAP operations that must be coordinated.
- Never call external services or await user input inside a transaction.
- Set a finite `maxWaitMillis` so requests do not hang forever when the pool empties.
- Size the pool for concurrent transactions plus non-transactional traffic.
- Monitor active, idle, and waiting counts.

### 8.3. Estimating Pool Capacity

~~~text
Pool capacity
    >= concurrent LDAP transactions
     + concurrent non-transaction LDAP operations
     + operational headroom
~~~

This is a resource-estimation heuristic, not an exact formula for every pool. Pool2 can separate read-only and read-write contexts by key; check `maxTotal`, `maxTotalPerKey`, the context type borrowed by the transaction manager, and total application instances.

For example, if each instance handles up to 10 concurrent transactions plus 6 non-transactional reads, do not size the pool for only 10 contexts. Account for non-transactional requests, background jobs, validation, and headroom for load spikes.

## 9. Misconfigurations That Break Layer Coordination

| Configuration / Error | Consequence | Fix |
| --- | --- | --- |
| Transaction manager receives `TransactionAwareContextSourceProxy` instead of target | Manager and proxy fail to synchronize on the same ContextSource | Pass the target pool to the manager |
| LdapTemplate uses raw ContextSource | Modifying operations are not recorded by proxy | Build template from the transaction-aware proxy |
| Repository uses a different template | Repository writes escape the transaction | Set `ldapTemplateRef` explicitly |
| Two separate PooledContextSources created | Manager and repository use different pools/contexts | Share one pool bean |
| Pool uses thread-varying credentials | One user's context could be handed to another user | Pool one stable service identity; keep user Bind separate |
| Sharing `DirContext` across threads | Context is not thread-safe and holds Bind state | Let ContextSource/template manage borrow/return |
| Native JNDI pooling enabled alongside Spring pool | Hard to control validation/lifecycle; stacked pools | Disable native pooling; use one Spring pool |
| Catching and swallowing exceptions inside `@Transactional` | Spring may commit despite business failure | Rethrow or mark rollback explicitly |
| Calling transactional method via self-invocation | AOP proxy does not open transaction as expected | Call through the Spring bean proxy |
| Service account lacks temporary rename permissions | `unbind`/`rebind` rollback can fail | Grant required ACLs and test compensating operations |
| Pool does not validate stale connections | Requests borrow connections closed by server/network | Enable validator and reasonable eviction |
| Infinite pool wait | Requests hang when pool exhausts | Set max wait and application deadlines |
| `anonymous-read-only` with compensating tx | Unsupported configuration | Separate anonymous read path |
| Overly long transactions | Pins contexts and exhausts pool | Limit transaction scope and duration |

## 10. Verifying with Integration Tests

Unit tests mocking `LdapTemplate` do not prove that pool, proxy, transaction manager, and a real LDAP server work together. You need integration tests creating a Spring context with real beans against a test LDAP server with matching schemas. For ACLs, password policies, subtree renames, or directory-specific behaviors, also test against the exact directory server product you deploy.

### 10.1. Test Dataset and Identities

Create dedicated entries:

~~~text
Service account:
    uid=app-service,ou=services,dc=example,dc=org
    Read/write permissions on people and group branches per use case.

User account Lan:
    uid=lan,ou=people,dc=example,dc=org
    Valid test password.

Group:
    cn=engineering,ou=groups,dc=example,dc=org
    Attribute member containing user DN.

Temporary subtree:
    ou=tempEntries,dc=example,dc=org
    Only needed if using DifferentSubtreeTempEntryRenamingStrategy.
~~~

Never use production credentials in integration tests. The test service account needs sufficient permissions for both business operations and compensating operations.

### 10.2. Test Matrix

| ID | Scenario | Result to Verify |
| --- | --- | --- |
| CFG01 | Target ContextSource uses valid service DN/secret | Service Bind succeeds |
| CFG02 | Pool wraps exact target ContextSource | Read/write contexts borrowed from pool |
| CFG03 | Transaction manager receives same pool bean | Transaction starts on the right ContextSource |
| CFG04 | Transaction-aware proxy wraps same pool | Context inside transaction is retained |
| CFG05 | Repository uses transactional LdapTemplate | Repository writes are recorded |
| CFG06 | Raw LdapTemplate used by mistake | Test proves operation skips transaction; fix wiring |
| AUTH01 | User Bind with valid password | Bind succeeds |
| AUTH02 | User Bind with wrong password | Authentication rejected |
| AUTH03 | Service Bind valid, user Bind wrong | No authenticated principal created |
| AUTH04 | User Bind valid, service account lacks Search permission | Authentication and service authorization stay separated |
| AUTH05 | User Bind then close context | Does not alter service identity in pool |
| AUTH06 | AuthenticationSource returns per-thread credentials | Never share service pool for dynamic user credentials |
| AUTH07 | Anonymous read-only with compensating tx | Configuration rejected or test confirms combination disabled |
| POOL01 | Borrow and close context outside transaction | Context returns to pool |
| POOL02 | Multiple LDAP ops in one transaction | Transaction-bound context reused across sequence |
| POOL03 | Commit transaction | LDAP changes saved and context returns to pool |
| POOL04 | Rollback after bind | Newly created entry is unbound |
| POOL05 | Rollback after rename | Entry renamed back to old DN |
| POOL06 | Rollback after modifyAttributes | Attributes restored |
| POOL07 | Rollback after unbind | Entry renamed from temporary DN back to original DN |
| POOL08 | Rollback after rebind | Old entry restored per recorder |
| POOL09 | Service method throws RuntimeException | Spring executes rollback |
| POOL10 | Service method throws checked exception | Rolls back per configured rollbackFor |
| POOL11 | Exception caught and swallowed | Test proves commit can happen; fix error handling |
| POOL12 | Calling transactional method via self-invocation | Test confirms transaction proxy is bypassed vs. external bean call |
| POOL13 | Context closed mid-transaction | Context not returned to pool before transaction completion |
| POOL14 | After transaction commit/rollback finishes | Active count returns to expected baseline |
| POOL15 | Pool max active reached | Requests wait up to maxWait then handle exhaustion error |
| POOL16 | Server closes idle connection | Validation evicts stale connection |
| POOL17 | Validator lacks Search permission on base | Validation failure classified; validator/ACL config fixed |
| TX01 | Two transactions edit same entry concurrently | Confirms lack of isolation; conflict handled per business rules |
| TX02 | Network drops after write operation | Do not assume rollback definitely succeeded |
| TX03 | Compensating operation rejected by ACL | Record rollback failure and trigger reconciliation |
| TX04 | Rebind in subtree with children | Select appropriate renaming strategy |
| TX05 | Recursive delete | Temporary subtree and rename permissions verified |
| TX06 | Repository and LdapTemplate in same service method | Both route through same transaction-aware template |
| TX07 | Two application instances running tests concurrently | Do not assume pool is cluster-wide; each instance has its own pool |
| TX08 | Application shutdown | Pool destroys and connections are released |

### 10.3. Testing Commit

A commit test should:

1. Call the service method through the Spring bean proxy.
2. Execute `repository.save(person)`.
3. Execute `modifyAttributes` on the group using the same `LdapTemplate`.
4. Let the method complete normally.
5. Re-search LDAP using a fresh non-transactional context.
6. Confirm both entry and membership exist.
7. Verify the context returned to the pool.

Do not merely assert the return value from the repository inside the same transaction; re-read from an out-of-transaction operation to prove commit completed.

### 10.4. Testing Intentional Rollback

A rollback test should:

1. Seed initial state.
2. Invoke the transaction-aware service method.
3. Execute at least two modifying operations.
4. Throw `RuntimeException` after the second operation to trigger rollback.
5. Catch the exception at the test boundary.
6. Use a Search outside any transaction to re-read state.
7. Confirm all changes were compensated in the test case.
8. Confirm the context returned to the pool after cleanup.

Pseudocode example:

~~~text
service.provisionAndFail(person, groupDn)

    transaction begins
    repository.save(person)
    ldapTemplate.modifyAttributes(groupDn, addMember)
    throw IllegalStateException

transaction manager performs compensation
transaction cleanup closes transaction-bound context
pool receives the context or discards it if invalid

assert person entry does not exist
assert group membership is unchanged
assert pool active count returned to baseline
~~~

This test only proves rollback works under test conditions. It does not prove rollback always succeeds when the network or LDAP server fails.

### 10.5. Inspecting Pool Active/Idle Counts and Context Leaks

Pool2 `PooledContextSource` exposes metrics such as:

- `getNumActive()`
- `getNumActiveRead()`
- `getNumActiveWrite()`
- `getNumIdle()`
- `getNumIdleRead()`
- `getNumIdleWrite()`
- `getNumWaiters()`

In a sequential integration test:

1. Record baseline active/idle counts.
2. Start a transaction and run an LDAP operation.
3. Observe active count increasing while the transaction holds the context.
4. End the transaction.
5. Wait for synchronous cleanup to finish.
6. Verify active count returns to baseline and idle count aligns.

Never assert absolute numbers when tests run in parallel with other tests. Isolate the test or assert deltas against baseline.

## 11. Error Handling and Reconciliation

### 11.1. Distinguishing Operation Errors from Compensation Errors

A transaction can fail in two stages:

- **Original operation failure:** business operation rejected, timed out, or failed schema/ACL checks.
- **Compensation failure:** compensating operation cannot restore initial state.

If compensation fails, do not just log the original exception and return a generic error. Preserve both the initial cause and the rollback error, correlation ID, operation type, and known entry state.

### 11.2. Connection Loss During Rollback

Example:

1. Server applied `modifyAttributes`.
2. Client lost connectivity before receiving the response.
3. Spring does not know for sure whether the operation was applied.
4. Context is no longer usable to send reverse modifications.

In this situation, the transaction manager cannot guarantee recovery. Move the use case into a reconciliation-needed state, re-read state from the directory once connectivity recovers, and run controlled reconciliation.

### 11.3. Lack of Isolation

Suppose transaction A reads `departmentNumber=D01`, transaction B changes it to `D02`, and then A rolls back using a reverse modification based on its prior value. Without isolation, the compensating operation can overwrite B's valid change.

Mitigate risk by:

- Keeping transactions short.
- Avoiding multiple transactions modifying the same entry concurrently.
- Using assertion controls / version attributes when supported by server and client.
- Inspecting state before running compensation.
- Maintaining audits and reconciliation for conflicts.

Compensating transactions do not replace business-level locking or versioning.

### 11.4. Pool Exhaustion Is Not an Authentication Failure

When the pool is exhausted, requests wait up to `maxWaitMillis` and then throw a resource acquisition/exhaustion error. Never translate this into "wrong password" or "user not found."

Classify separately:

| Error Category | Examples | Handling |
| --- | --- | --- |
| Authentication | User Bind rejected | Return sign-in failure per policy |
| Service Bind | Service secret invalid/expired | Alert on dependency/configuration |
| Pool exhaustion | No context free before max wait | Backpressure, sizing, hunt for long transactions/leaks |
| Validation | Stale connection or validation Search failed | Evict connection, inspect ACLs/validator |
| LDAP operation | Schema, ACL, duplicate DN | Handle per operation and directory state |
| Compensation | Reverse rename/modify rejected | Report rollback failure and reconcile |
| Transport | TLS/timeout/network | Handle dependency failure; never assume rollback succeeded |

## 12. Combining LDAP with SQL or Other Services

A service method may modify both LDAP and SQL. However, Spring LDAP 4.0 removed legacy JDBC transaction integration. Never take `ContextSourceAndDataSourceTransactionManager` examples from old documentation and apply them to Spring LDAP 4.x.

LDAP compensating transactions are not XA/2PC either. If a use case updates both LDAP and a database:

- Design business states and compensating steps for each resource.
- Use an outbox/saga or resumable workflow after errors.
- Make operations idempotent so retries/reconciliation are safe.
- Record correlation IDs and per-step state.
- Never claim two resources commit atomically without a true distributed transaction protocol.

RFC 5805 LDAP Transactions Extension does not turn Spring LDAP compensating transactions into XA either. It is a separate Experimental LDAP extension requiring explicit server/client support.

## 13. Observability for Pool, Authentication, and Transactions

Track three distinct metric groups:

| Metric / Log | Question to Answer |
| --- | --- |
| Pool active read/write | How many contexts are currently borrowed? |
| Pool idle read/write | How many contexts are ready for reuse? |
| Pool waiters and borrow latency | Are requests waiting on the pool? |
| Pool validation failures | How many stale/invalid connections were evicted? |
| Service Bind failures | Are service credentials broken? |
| User Bind failures | Are authentication rejections spiking unusually? |
| Transaction duration | Which transactions hold contexts too long? |
| Commit/rollback count | How many transactions succeeded or rolled back? |
| Compensation failures | Did any compensating operation fail? |
| Reconciliation backlog | How many use cases require manual/automated reconciliation? |

Never attach passwords, raw Bind credentials, or full DNs with sensitive data as metric labels. Use low-cardinality operation types, directory aliases, pool keys, and error categories.

### 13.1. Auditing Transactions

An audit event can record:

~~~text
transactionId
correlationId
serviceIdentityAlias
operationTypes
startedAt
completedAt
outcome = COMMITTED | ROLLED_BACK | COMPENSATION_FAILED
compensationCount
failureCategory
reconciliationRequired
~~~

This is an illustrative application-defined schema. Never store passwords or credentials in audits.

## 14. Anti-Patterns to Avoid

| Anti-Pattern | Why Is It Dangerous? | Correct Design |
| --- | --- | --- |
| Using one pool for transaction manager and another for repository | Both sides fail to share transaction-bound contexts | Share one target pool bean |
| LdapTemplate without transaction-aware proxy | Modifications are not tracked by recorder | Build template from proxy |
| Repository using another default template | Repository writes escape transaction | Declare `ldapTemplateRef` |
| Using dynamic user credentials in service pool | Risk of borrowing a context with the wrong identity | Pool one stable service identity |
| Changing Bind identity mid-transaction | Transaction loses consistent security context | Keep service Bind fixed |
| Using user Bind context in service pool | Leaks identity/ACLs across users | Separate user Bind and close context |
| Assuming rollback is server-side atomic | Network loss can eliminate compensation capability | Design reconciliation |
| Assuming rollback provides isolation | Other clients still edit the same entry | Versioning/assertions/conflict handling |
| Omitting temporary rename permissions | Unbind/rebind compensation can fail | Test ACLs for compensating operations |
| Using default rename strategy for recursive delete | Non-leaf parents cannot be renamed that way | Use appropriate subtree strategy |
| Wrapping slow HTTP calls inside transaction | Pins context and exhausts pool | Keep transactions short |
| Infinite pool wait | Requests hang when pool is exhausted | Set max wait and deadlines |
| Swallowing exceptions inside transaction | Spring may still commit | Rethrow or mark rollback |
| Calling transactional method via self-invocation | Transaction proxy is bypassed | Invoke through Spring bean |
| Treating pool exhaustion as wrong password | Misclassification that hides load incidents | Classify pool/resource failures separately |
| Using legacy JDBC transaction APIs on Spring LDAP 4.x | Integration was removed | Use saga/outbox for cross-resource workflows |

## 15. Deployment Checklist

1. **Stable service identity:** repositories and transactions share the same service account.
2. **Proper TLS:** LDAPS or StartTLS configured on the target ContextSource; no plaintext fallback.
3. **Single pool:** only one `PooledContextSource` target for the transactional path.
4. **Native pooling disabled:** never stack JNDI native pooling beneath the Spring pool.
5. **Pool validation:** enable a validator aligned with server ACLs.
6. **Proper proxy:** `TransactionAwareContextSourceProxy` wraps the target pool.
7. **Manager uses right target:** `ContextSourceTransactionManager` receives the target pool, not the proxy.
8. **Proper template:** `LdapTemplate` uses the transaction-aware proxy.
9. **Proper repositories:** `@EnableLdapRepositories` references the transactional template.
10. **Transactions at service:** place `@Transactional` around multi-operation use cases.
11. **AOP active:** invoke methods through the Spring proxy; do not rely on self-invocation.
12. **Rollback policy:** check RuntimeException/checked exceptions and `rollbackFor`.
13. **ACLs cover compensation:** verify rename, temporary DN, inverse modify, and delete.
14. **Separate authentication:** user Bind uses user DN/password; never mix into the service pool.
15. **Pool sizing:** account for concurrent transactions plus non-transactional traffic.
16. **Short transactions:** never await HTTP, message brokers, or user input while holding a context.
17. **Test commit:** re-read via an out-of-transaction context.
18. **Test rollback:** inspect directory state after an exception.
19. **Test pool return:** active count returns to baseline after commit/rollback.
20. **Test compensation failure:** verify audit and reconciliation paths exist.
21. **Test concurrency:** understand and handle the absence of isolation.
22. **Cross-resource workflows:** never assume XA/2PC; use saga/outbox when needed.

## 16. Self-Check Questions

1. **What is a Spring LDAP compensating transaction?** A client-side mechanism that records pre-edit state and executes compensating operations on rollback.
2. **Is it an LDAP server-side ACID transaction?** No; the server has no knowledge of Spring's transaction and provides no isolation.
3. **Which ContextSource must ContextSourceTransactionManager receive?** The actual target ContextSource—that is, the target wrapped by TransactionAwareContextSourceProxy.
4. **Which ContextSource must LdapTemplate use?** The TransactionAwareContextSourceProxy wrapping the exact target used by the transaction manager.
5. **Why must the manager and proxy share the same pool instance?** To identify and share the same transaction-bound context.
6. **Which modifying operations does Spring LDAP intercept?** `bind`, `unbind`, `rebind`, `rename`, and `modifyAttributes`.
7. **Why do unbind/rebind need temporary DNs?** To keep the original entry recoverable on rollback, even when not all attributes can be read to recreate it.
8. **Why does the service account need rename permissions?** Some compensating operations must move entries to a temporary DN and move them back.
9. **While a transaction is running, is the context returned to the pool after each operation?** No; the transaction-aware proxy retains the context until the transaction ends.
10. **What happens if a transaction runs too long?** Contexts stay pinned and the pool can become exhausted.
11. **Does a repository automatically join the transaction if it uses a different LdapTemplate?** No; the repository must use the transactional template.
12. **Does User Bind use the service identity from the pool?** No; User Bind verifies separate credentials and its context must be closed afterward.
13. **Should a per-thread dynamic AuthenticationSource be used with the service pool?** No; the pool assumes a stable environment per read-only/read-write key.
14. **What does pool validation prove?** That the context answered the validation check; it does not prove all ACLs or compensating operations will succeed.
15. **Does rollback always succeed if the network drops?** No; connection failures can eliminate the ability to execute compensation.
16. **Does Spring's compensating transaction provide isolation?** No; other clients can edit the same entry while the transaction runs.
17. **Why might recursive delete require DifferentSubtreeTempEntryRenamingStrategy?** Non-leaf parent entries cannot be renamed by appending a suffix inside the same subtree.
18. **What happens if an exception is caught and swallowed inside a transactional method?** Spring may not roll back by default; you must rethrow or mark rollback explicitly.
19. **Can legacy JDBC transaction integration be used in Spring LDAP 4.x?** No; that support was removed in Spring LDAP 4.0.
20. **When is reconciliation required?** When compensation fails or outcomes are unknown, such as connection loss after the server may have already applied a write.

## References

- [Spring LDAP 4.2 — Transaction Support](https://docs.spring.io/spring-ldap/reference/transaction-support.html)
- [Spring LDAP — ContextSourceTransactionManager API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html)
- [Spring LDAP — TransactionAwareContextSourceProxy API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/TransactionAwareContextSourceProxy.html)
- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html)
- [Spring LDAP — PooledContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/PooledContextSource.html)
- [Spring LDAP — PoolConfig API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/PoolConfig.html)
- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [RFC 4511 — Lightweight Directory Access Protocol: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 5805 — Lightweight Directory Access Protocol Transactions (Experimental)](https://www.rfc-editor.org/rfc/rfc5805.html)

**Takeaway:** to make pooling, authentication, and compensating transactions work together properly, keep the service Bind stable, pool a single target ContextSource, wrap that pool with TransactionAwareContextSourceProxy, wire both LdapTemplate and Spring Data repositories to that proxy, and pass the target pool itself into ContextSourceTransactionManager. User Bind must take a separate authentication path whose context closes after credential verification. Transactions retain one context until commit/rollback before returning it to the pool; therefore size pools, enable validation, set timeouts, and bound transaction duration appropriately. Spring LDAP rolls back via client-side compensating operations, provides no isolation, and cannot guarantee recovery on connection loss or rejected compensations. Test commit, rollback, temporary DN ACLs, identity isolation, pool return, and reconciliation against your actual target directory server.
