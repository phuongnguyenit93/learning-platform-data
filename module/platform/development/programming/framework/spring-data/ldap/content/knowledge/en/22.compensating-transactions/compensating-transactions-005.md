# Keeping the Same Context Within a Spring LDAP Transaction Scope

When a service updates multiple LDAP entries within a single business operation, we often use `@Transactional` to tell Spring LDAP to record the changes and **attempt to compensate if a step fails**. However, the annotation cannot work properly if each operation accidentally obtains an unrelated `DirContext` or goes directly to the target `ContextSource`, bypassing the transaction-aware mechanism.

Spring LDAP provides an important guarantee: **when compensating transactions are configured properly, the same underlying `DirContext` is used throughout the transaction; it is not actually closed before the transaction finishes**. This both manages resources and allows modifying operations to be recorded together for compensation. However, **sharing the same context does not mean the LDAP server provides ACID transactions, snapshot isolation, or locks across entries**.

This lesson belongs to the **Compensating Transactions** chapter of the `SPRING_DATA_LDAP` module: Java applications accessing directories via Spring Data LDAP repositories and `LdapTemplate`, mapping DNs, `objectClass`, schemas, searches, CRUD, safe filters, and TLS connections. The focus here is **context lifecycle within a transaction scope**, the conditions under which it is reused, how to verify it, and the boundaries that must not be over-inferred.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish `ContextSource` (the context provider), `DirContext` (the LDAP operations object), and the TCP/TLS connection to the directory.
- Explain keeping **the same transaction-bound `DirContext`** across multiple `LdapTemplate` or DAO calls inside one service method.
- Configure `ContextSourceTransactionManager` with the target `ContextSource` and `TransactionAwareContextSourceProxy` for `LdapTemplate`.
- Understand why `LdapTemplate` can still call `close()` after each operation while the real context is only released when the transaction completes.
- Identify causes that break continuity: using a raw context source, creating another source, self-invocation, wrong transaction manager, switching threads, or splitting propagation.
- Apply `@Transactional` at the service boundary so multiple LDAP steps participate in compensation together.
- Test both **state recovery capability** and **context wiring/lifecycle** without confusing proxy objects with physical sockets.
- Evaluate limits regarding security, concurrency, network failures, read-only contexts, and connection pooling.

## 2. Three Object Layers Often Collectively Called "Connection"

Consider an application with two consecutive operations: reading the `developers` group and adding employee Lan's DN to the `release-approvers` group.

```mermaid
flowchart TD
    S["MembershipService"] --> T["LdapTemplate"]
    T --> P["TransactionAwareContextSourceProxy"]
    P --> R["Target LdapContextSource"]
    R --> C["JNDI DirContext"]
    C --> N["LDAP TCP/TLS session"]
    N --> L[("LDAP server")]
```

Three concepts must be kept distinct:

| Component | Example | Responsibility |
|---|---|---|
| **`ContextSource`** | `LdapContextSource` | Configures host URL, base DN, bind DN, credentials, and how `DirContext` instances are issued. |
| **`DirContext`** | JNDI `javax.naming.directory.DirContext` | Java object executing `search`, `getAttributes`, `modifyAttributes`, `bind`, `unbind`, etc. |
| **Transport/session** | TCP/TLS connection to the LDAP server | Carries LDAP requests; its lifecycle can be affected by JNDI, pooling, timeouts, and the server. |

A `ContextSource` can issue many `DirContext` instances over time. A `DirContext` can also be wrapped in a Java proxy. A pool can reuse physical connections across multiple operations. Therefore, "keeping the same context" **does not equate** to asserting a single TCP connection count or using `==` across every returned proxy object.

In Spring LDAP transaction documentation, the core guarantee is that **the same `DirContext` is retained within a matching transaction scope**, not a blanket contract across every wrapper layer, socket, failover, or replica.

## 3. Illustrative Tree Model and Business Operation

Suppose the directory has the structure:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
└── ou=groups
    ├── cn=developers
    └── cn=release-approvers
```

The groups store member DNs in the multi-valued `member` attribute:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
member: uid=minh,ou=people,dc=example,dc=org

dn: cn=release-approvers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: release-approvers
member: uid=minh,ou=people,dc=example,dc=org
```

The business flow to **transfer Lan from developers to release-approvers** consists of:

1. Verifying that source and target are valid groups.
2. Removing the value `member=LanDN` from the source group.
3. Adding the value `member=LanDN` to the target group.
4. Recording the business outcome.

If step 3 fails, we want to **attempt to undo step 2**. The two changes touch **two different entries**, so you cannot assume they automatically become a single atomic LDAP Modify request.

Placing `@Transactional` at the service boundary is meaningful when the LDAP compensating transaction infrastructure is properly wired; otherwise, the second call can fail after the first change has already persisted on the server.

## 4. Outside a Transaction: Contexts Usually Have a Per-Operation Lifecycle

`LdapTemplate` manages acquiring, using, and releasing contexts instead of forcing application code to close resources manually. Outside a transaction-aware scope, the typical conceptual model is:

```mermaid
sequenceDiagram
    participant S as Service
    participant T as LdapTemplate
    participant C as ContextSource
    participant D as Directory
    S->>T: search(...)
    T->>C: getReadOnlyContext()
    C-->>T: DirContext A
    T->>D: LDAP Search
    D-->>T: Search result
    T->>C: Release/close context A
    T-->>S: Result
    S->>T: modifyAttributes(...)
    T->>C: getReadWriteContext()
    C-->>T: DirContext B
    T->>D: LDAP Modify
    D-->>T: Result
    T->>C: Release/close context B
```

This has several consequences:

- Each call does not necessarily use the same `DirContext` object.
- If pooling is enabled, two contexts might reuse one physical connection; **that does not put them in the same transaction**.
- `LdapTemplate` cleans up resources after each call, but it does not turn commands at two points in time into a compensating mechanism on its own.
- If one write operation succeeded on the server, a failure in a later command does not automatically reverse the earlier one.

Keeping a context in a transaction is not "manually holding a connection open for a long time"; it is managed coordination between the transaction infrastructure and `ContextSource`.

## 5. Inside a Transaction: One DirContext Is Bound to the Scope

Spring LDAP uses `ContextSourceTransactionManager` to manage logical transactions and `TransactionAwareContextSourceProxy` to make contexts acquired by `LdapTemplate` aware of the active transaction.

When a public service method is called through the Spring transaction proxy:

1. The Spring transaction interceptor asks `ldapTxManager` to start a transaction.
2. The manager interacts with the **configured target `ContextSource`**, creating/retaining the context resource for the transaction.
3. That resource is bound to the executing thread's transaction context (typically via Spring's `TransactionSynchronizationManager`).
4. `LdapTemplate` operations passing through **`TransactionAwareContextSourceProxy`** reuse the transaction-bound context instead of actually closing it after every call.
5. Modifying operations are intercepted/recorded to enable compensation.
6. When the method finishes and the transaction commits or rolls back, the manager completes any pending steps, cleans up resources, and releases the context at the final boundary.

```mermaid
sequenceDiagram
    participant API as Caller
    participant AOP as Transaction proxy
    participant S as MembershipService
    participant T as LdapTemplate
    participant P as TransactionAwareContextSourceProxy
    participant D as LDAP server
    API->>AOP: transferMember(...)
    Note over AOP,P: ldapTxManager starts transaction on target ContextSource
    Note over P: One DirContext bound to transaction
    AOP->>S: Call service method
    S->>T: lookup/group query
    T->>P: getReadOnlyContext()
    P->>D: LDAP Search (retained context)
    D-->>P: Result
    T->>P: close() on wrapper
    Note over P: Real context not yet closed
    S->>T: modifyAttributes(source)
    T->>P: getReadWriteContext()
    P->>D: DELETE member
    D-->>P: success
    S->>T: modifyAttributes(target)
    T->>P: getReadWriteContext()
    P->>D: ADD member
    D-->>P: success
    AOP->>P: commit + cleanup
    Note over P: Release DirContext after transaction
    AOP-->>API: Return result
```

This diagram shows the **conceptual flow**, not an exact trace of every internal call across all versions. The key point to remember is that **resource binding is managed by the transaction infrastructure**, not by a service storing `DirContext` in a field.

### 5.1. What Does DirContextHolder Hold?

In the `org.springframework.ldap.transaction.compensating.manager` package, `DirContextHolder` holds the context bound to the transaction. The API documentation describes it as holding:

- The `DirContext` to be **reused within the transaction**.
- The associated `CompensatingTransactionOperationManager`, responsible for tracking operations and data for commit/rollback.

Normal application code **never needs to create or modify `DirContextHolder`**. It is an implementation detail of Spring LDAP—important for understanding the mechanism, but not meant to become a business API. In the same package sits `TransactionAwareDirContextInvocationHandler`, a `DirContext` proxy handler that defers closing the context during a transaction and records compensable operations.

### 5.2. Why Can LdapTemplate Still Call close()?

`LdapTemplate` is designed to execute each operation and clean up resources. `TransactionAwareContextSourceProxy` wraps the context in a transaction-aware proxy that **prevents closing the underlying real context while the transaction remains active**. Thus, closing the wrapper after a search does not destroy the context that the transaction continues to use for a subsequent modify.

Do not infer that every `close()` on every `DirContext` is ignored: that behavior **only applies within the supported wrapper/transaction mechanism**. Calling `close()` directly on a raw `DirContext` obtained outside the proxy can terminate a resource not managed by the transaction.

## 6. Required Configuration: Target, Proxy, and Transaction Manager

A correct topology for compensating transactions:

```mermaid
flowchart TD
    S["@Transactional service"] --> TM["ContextSourceTransactionManager"]
    S --> LT["LdapTemplate"]
    LT --> PX["TransactionAwareContextSourceProxy"]
    TM --> RAW["Target LdapContextSource"]
    PX --> RAW
    RAW --> LDAP[("LDAP server")]
```

| Bean | What It Must Receive | Role |
|---|---|---|
| `rawLdapContextSource` | URL, base DN, bind DN, secret | Actual context source. |
| `transactionAwareContextSource` | **Same raw source** above | Supplies transaction-aware proxy DirContext instances. |
| `ldapTxManager` | **Raw source**, not the transaction-aware proxy | Starts, ends, and manages the compensating transaction. |
| `ldapTemplate` | **Transaction-aware proxy** | All searches/modifies participating in the transaction go through here. |
| `MembershipService` | The right `LdapTemplate` bean and transaction manager name | Business orchestration. |

Misconfiguration usually does not fail at startup: the application may still search and modify fine, yet when step 2 fails, step 1 **is not compensated**.

### 6.1. Properties for the Example Environment

```yaml
app:
  ldap:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    bind-dn: uid=svc-directory,ou=service-accounts,dc=example,dc=org
    bind-password: ${LDAP_BIND_PASSWORD}
```

The example uses LDAPS to protect simple bind and directory data. Truststore and server certificate verification must be properly configured on the JVM/LDAP client; simply using `ldaps://` while disabling hostname validation fails security goals. The bind password comes from a secret-management environment and must never be committed to Git.

### 6.2. Illustrative Java Configuration with Spring LDAP 4.1+

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.transaction.compensating.manager.ContextSourceTransactionManager;
import org.springframework.ldap.transaction.compensating.manager.TransactionAwareContextSourceProxy;

import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
public class LdapTransactionConfiguration {

    @Bean("rawLdapContextSource")
    LdapContextSource rawLdapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source;
    }

    @Bean("transactionAwareContextSource")
    ContextSource transactionAwareContextSource(
            @Qualifier("rawLdapContextSource") ContextSource target) {

        return new TransactionAwareContextSourceProxy(target);
    }

    @Bean("ldapTemplate")
    LdapTemplate ldapTemplate(
            @Qualifier("transactionAwareContextSource")
            ContextSource transactionAware) {

        return new LdapTemplate(transactionAware);
    }

    @Bean("ldapTxManager")
    PlatformTransactionManager ldapTxManager(
            @Qualifier("rawLdapContextSource") ContextSource target) {

        // Spring LDAP 4.1+: constructor accepts the target ContextSource.
        return new ContextSourceTransactionManager(target);
    }
}
```

Key point: **both paths—through the manager and through the template—converge on the same raw `ContextSource`**. If `ldapTemplate` receives the raw source directly or the manager receives a different source, operations will not participate in the same mechanism.

**Version note:** the `ContextSourceTransactionManager(ContextSource)` constructor was introduced in Spring LDAP 4.1. In older versions, the API uses the no-arg constructor and `setContextSource(target)`; that setter is marked deprecated in newer releases. With Spring Boot, also inspect auto-configuration and the number of `ContextSource` and `LdapTemplate` beans to avoid unintentionally creating parallel configurations.

## 7. Same Transaction Across Multiple Service/DAO Methods

An important reason **not to store `DirContext` in a service field** is that a transaction-aware context can be shared across **different components**, as long as they execute within the **same transaction** and use the **same properly wrapped source**.

Suppose we split group lookup and group updates:

```text
MembershipTransferService.transfer(...)
    -> MembershipReadDao.groupExists(...)
    -> MembershipWriteDao.removeMember(...)
    -> MembershipWriteDao.addMember(...)
```

Both DAOs can inject **the exact same `LdapTemplate` bean**:

```java
import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Repository;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Repository
class GroupReadDao {

    private final LdapTemplate ldap;

    GroupReadDao(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    boolean exists(Name groupRelativeDn) {
        return !ldap.search(
            query().base(groupRelativeDn)
                   .searchScope(SearchScope.OBJECT)
                   .where("objectClass").is("groupOfNames"),
            (AttributesMapper<Boolean>) attributes -> Boolean.TRUE
        ).isEmpty();
    }
}
```

Here the mapper simply returns a Boolean to check whether the group entry exists; in production code, you can use `lookup` or select specific attributes to avoid unnecessary data retrieval. With `OBJECT` scope, at most one entry matches the filter at the chosen DN.

The write DAO modifies a **single member value**:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Repository;

@Repository
class GroupWriteDao {

    private final LdapTemplate ldap;

    GroupWriteDao(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    void addMember(Name groupRelativeDn, Name memberFullDn) {
        changeMember(
            groupRelativeDn, memberFullDn, DirContext.ADD_ATTRIBUTE
        );
    }

    void removeMember(Name groupRelativeDn, Name memberFullDn) {
        changeMember(
            groupRelativeDn, memberFullDn, DirContext.REMOVE_ATTRIBUTE
        );
    }

    private void changeMember(
            Name groupRelativeDn, Name memberFullDn, int operation) {

        ModificationItem item = new ModificationItem(
            operation,
            new BasicAttribute("member", memberFullDn.toString())
        );

        ldap.modifyAttributes(
            groupRelativeDn, new ModificationItem[] { item }
        );
    }
}
```

The service coordinates the business workflow:

```java
import javax.naming.Name;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class MembershipTransferService {

    private final GroupReadDao reader;
    private final GroupWriteDao writer;

    public MembershipTransferService(
            GroupReadDao reader, GroupWriteDao writer) {
        this.reader = reader;
        this.writer = writer;
    }

    @Transactional(transactionManager = "ldapTxManager")
    public void transfer(
            Name fromGroup, Name toGroup, Name memberFullDn) {

        if (fromGroup.equals(toGroup)) {
            throw new IllegalArgumentException(
                "Source and target groups must be different"
            );
        }

        if (!reader.exists(fromGroup) ||
                !reader.exists(toGroup)) {
            throw new IllegalArgumentException(
                "One of the groups is missing"
            );
        }

        writer.removeMember(fromGroup, memberFullDn);
        writer.addMember(toGroup, memberFullDn);
    }
}
```

A call from **another Spring bean** into `transfer(...)` passes through the transaction interceptor:

- Search, source modify, and target modify execute within one transaction scope.
- `LdapTemplate` obtains contexts via the transaction-aware proxy.
- The same underlying `DirContext` is retained across qualifying operations; the template does not actually close it between step 1 and step 2.
- If step 2 throws a runtime exception out of the service, the manager attempts to run the compensating action for step 1.

**Keeping the same context does not automatically fix logic errors:** if a `groupOfNames` group has only one `member`, removing the last member is usually rejected by the schema. If two writers modify the group simultaneously, conflicts still occur. Never use transactions as an excuse to skip validation, LDAP permissions, and concurrency tests.

If the member DN is no longer in the `member` attribute, the LDAP server may return `noSuchAttribute` and Spring LDAP translates it to `NoSuchAttributeException`. Do not mask this error as success merely because the commands ran on the same context; clearly define whether your API requests a state transition or guarantees a target state.

### 7.1. Does Reading and Writing on the Same Context Guarantee Absolute "Read-Your-Writes"?

No. Sharing a `DirContext` ensures that commands from the same client reuse resources with a consistent lifecycle and do not prematurely close the context. However, read-after-write visibility still depends on the **directory server**, topology, referrals, replicas, caches, and principal permissions.

- If connected to the same LDAP node that applied the Modify, a subsequent search on that node can usually see the new state.
- If the client follows a referral or hits a lagging replica, or if infrastructure caches results, you cannot assert "visible everywhere."
- Having the same context does not provide snapshot isolation or locks against concurrent writers.

**Do not confuse context reuse with transaction isolation.**

## 8. What Breaks Sharing the Same Context

| Practice | Risk | Fix |
|---|---|---|
| `LdapTemplate` injects `rawLdapContextSource` directly | Operations bypass proxy and are not tracked for compensation | Inject `TransactionAwareContextSourceProxy` into the template. |
| Manager uses source A, template uses proxy of source B | Transaction binds to a different resource | Ensure the target is the **exact same configured `ContextSource` object**. |
| Calling `new LdapContextSource()` inside a DAO | Creates a separate factory with no transaction binding | Use the injected Spring-managed bean. |
| Using JNDI `InitialDirContext` directly in a service | Bypasses the transaction-aware proxy | Go through `LdapTemplate` or supported Spring LDAP mechanisms. |
| Running step 2 with `@Async` or `new Thread(...)` | Thread-bound transaction context does not propagate to new threads | Keep steps synchronous, or split into a workflow with explicit state/compensation. |
| `@Transactional` on a method called via `this.method()` | Proxy does not intercept internal calls | Place the annotation on the entry point invoked via the Spring proxy. |
| `@Transactional` selects `JpaTransactionManager` by mistake | SQL transaction does not manage LDAP `DirContext` | Specify `transactionManager = "ldapTxManager"`. |
| Each DAO opens its own separate transaction | Step 1 can commit before step 2 runs | Place the transaction at the service boundary and let operations join it. |
| Using `REQUIRES_NEW` propagation on step 2 | Step 2 gets a separate transaction and leaves the scope | Use default `REQUIRED` when a single unit of work is intended. |
| Offloading calls to another process via queue/HTTP | In-process context cannot be shared | Design a saga/outbox and reconciliation. |

Having multiple `LdapTemplate` beans in an application context is not inherently wrong; what matters is that **templates use the proper proxy wrapping the same target `ContextSource`**, and operations run within the right transaction scope. If separate reader/writer accounts exist, do not assume a single transaction manager and context can merge two distinct identities into one undo unit.

### 8.1. @Async, Thread-Bound Context, and Propagation

Spring transaction synchronization in typical synchronous Java apps is bound to the executing thread. If `transfer(...)` dispatches background work:

```java
@Transactional(transactionManager = "ldapTxManager")
public void transfer(...) {
    writer.removeMember(...);

    backgroundExecutor.execute(() -> {
        writer.addMember(...); // different thread
    });
}
```

The operation inside `backgroundExecutor` **does not automatically join** the original thread's transaction. It might even run after the outer transaction has finished. Consequently, you cannot assume both commands use the same context or roll back together.

When asynchronous processing is needed, build an **explicit multi-step workflow**: persist intent, execute idempotent steps, and implement dedicated compensation/reconciliation logic. Never pass raw `DirContext` instances across threads.

### 8.2. REQUIRED vs. REQUIRES_NEW

`Propagation.REQUIRED` (the default) lets a proxy-invoked method **join the existing transaction** if the corresponding manager already has one active. `REQUIRES_NEW` requests a new transaction (and may suspend the previous one) per Spring semantics.

However, exact suspend/nested behavior and resource retention in `ContextSourceTransactionManager` must be verified against your specific version. **Do not rely on `REQUIRES_NEW` to still share the same `DirContext`**. When the goal is a single logical transaction for all LDAP steps, the cleanest design is one annotated public service method while DAOs simply execute operations.

## 9. Why Not Store DirContext in a Singleton Field?

An anti-pattern:

```java
@Service
class BadLdapService {

    private final DirContext sharedContext;

    BadLdapService(ContextSource source) {
        this.sharedContext = source.getReadWriteContext();
    }

    void change(...) {
        // Every request/thread shares sharedContext.
    }
}
```

Consequences:

- `DirContext` is created **outside any transaction** and is not bound to any proper scope.
- Risk of sharing a context across concurrent requests/threads; JNDI contexts must not be assumed thread-safe unless an implementation explicitly guarantees it.
- The context can expire, be closed by the server, or carry stale bind state.
- No clear lifecycle, leading to resource leaks or premature closure.
- No guarantee that changes are recorded for compensation.

The right approach: inject the appropriate `LdapTemplate` or `ContextSource` bean and call through supported APIs. Let the transaction infrastructure manage acquiring, retaining, and releasing contexts. **Never cache `DirContext` in an instance or static field** as a "connection optimization."

## 10. Close, Pooling, and Context Lifecycle

Spring LDAP and JNDI can use connection pooling. However, **pooling** and **transaction-bound reuse** solve two different problems:

| Capability | Transaction-Aware Context | Connection Pool |
|---|---|---|
| Primary scope | One logical transaction | Many calls over time |
| Purpose | Retain context and record compensating operations | Reduce cost of opening new connections |
| When `close()` is called | Wrapper prevents closing underlying context mid-transaction | Typically returns connection to pool depending on implementation |
| Provides rollback? | Has compensating mechanism when configured properly | **No** |
| Provides ACID isolation? | **No** | **No** |
| Guarantees same bind identity? | Within matching source/strategy scope | Depends on pool partitioning key and config |
| Replaces ACLs/TLS? | **No** | **No** |

At the end of the transaction, the actual context is closed or returned to its pool/manager. Do not assume `close()` always closes the physical socket in every configuration; a pool can reuse the socket for another transaction.

**Never intentionally hold transactions open long to "save connections."** Keeping a transaction active while waiting on remote HTTP APIs, heavy CPU work, or user input ties up resources, widens race windows, and reduces stability.

### 10.1. Interaction with Read-Only Contexts

`ContextSource` usually provides `getReadOnlyContext()` and `getReadWriteContext()`. These methods express acquiring contexts for read vs. write operations, **not two self-enforced ACL roles**.

In `AbstractContextSource`, without special configuration, read and write contexts may use the same configured account. Spring LDAP's transaction-aware infrastructure ensures context reuse within an appropriate scope; however, do not assume it can **arbitrarily merge two different LDAP identities**.

Spring LDAP documentation notes that `anonymousReadOnly=true` is incompatible with compensating transaction support in the documented setup, because anonymous read contexts and authenticated write contexts do not align. When applying compensation, typically use **a single authenticated bind identity** with sufficient permissions to read state for recording and to execute both modifications and compensations.

If business rules strictly require separate reader/writer principals, evaluate an appropriate solution instead of mixing anonymous reads inside the same transaction and assuming all contexts are identical.

## 11. Do Repository Reads Automatically Join the Transaction?

Spring Data LDAP repositories are built on Spring LDAP and ODM. When a repository is configured to use the proper `LdapTemplate`/`ContextSource`, its operations can leverage the same transaction-aware infrastructure. However, in a Spring Boot app with multiple beans, **never infer solely from the repository interface name that it uses the right context source**.

Things to check:

1. Which configuration creates the repository, and which `LdapTemplate` and `ContextSource` does it actually use?
2. Is there a `@Primary` or auto-configured bean causing Spring to pick the raw source by mistake?
3. Is any code calling `new LdapTemplate(rawSource)` inside a service?
4. Is there self-invocation, async execution, or switching to another transaction manager?
5. If code queries via a repository and modifies via a template, are both paths wired to the **same transaction-aware source**?

In an exercise demonstrating the mechanism, using the **same `LdapTemplate` bean** across two DAOs makes verification straightforward. When moving to a repository + template model, add integration tests for real bean wiring to avoid a false sense of security from merely seeing `@Transactional` on the service.

## 12. Distinguishing Same Context, Same Connection, and Same Transaction

The following statements mean different things:

| Statement | Accurate Conclusion |
|---|---|
| "Two DAOs inject the same `LdapTemplate`." | Same template bean; **does not prove** they are inside a transaction. |
| "Both use the target `LdapContextSource`." | Same source configuration; **does not prove** the same `DirContext`. |
| "Two operations go through `TransactionAwareContextSourceProxy` in the same LDAP transaction." | This is the foundational condition for Spring LDAP to **keep the same context** and record compensation. |
| "Two operations use the same TCP socket." | Insufficient to conclude there is a compensating transaction; pooling reuses sockets too. |
| "Two operations have `@Transactional`." | Insufficient; requires the right manager, proxy, thread/scope, and wiring. |
| "Two Modifies run sequentially on the same context." | Does not create server-side atomicity across two requests. |
| "Rollback was called." | Does not guarantee server restoration if compensation fails. |
| "Search after modify returns new data." | Does not guarantee the whole system sees it: caches/replicas may lag. |

**`DirContext` continuity is a helpful implementation condition, not a definition of system-wide consistency.**

## 13. Integration Testing: Proving Same-Transaction Flow and Compensation

### 13.1. Why Mocks Are Not Enough

A unit test can mock `GroupWriteDao` and assert that `transfer(...)` invokes two operations. However, it cannot prove:

- The service method actually went through the Spring transaction proxy.
- `ContextSourceTransactionManager` uses the same target as `TransactionAwareContextSourceProxy`.
- `LdapTemplate` did not bypass the proxy.
- Which requests the LDAP server actually processed.
- That the context was retained until transaction end and rollback genuinely restored state.

To verify, use a **test LDAP directory** (embedded/containerized), enable the real configuration, and trigger a controlled error after the first step succeeds.

### 13.2. Minimal LDAP Fixture

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Minh Tran
sn: Tran

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
member: uid=minh,ou=people,dc=example,dc=org

dn: cn=release-approvers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: release-approvers
member: uid=minh,ou=people,dc=example,dc=org
```

The test bind account needs permission to read and modify `member` on both groups. Use test-specific CAs and credentials if connecting over LDAPS. Do not reload the base entry if the test server already created it.

### 13.3. Testing Compensation Outcome After the First Step

To trigger an error after the remove operation, you could call the service with a **missing target group**. However, the sample service in Section 7 pre-validates both groups, so it will stop **before removing**. To truly test compensation, you need a test-only failure point **after the first operation** or a test variant of the workflow without target pre-validation.

Additional service example for testing:

```java
import javax.naming.Name;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class MembershipFailureProbe {

    private final GroupWriteDao writer;

    MembershipFailureProbe(GroupWriteDao writer) {
        this.writer = writer;
    }

    @Transactional(transactionManager = "ldapTxManager")
    public void removeThenFail(
            Name sourceGroup, Name memberFullDn) {

        writer.removeMember(sourceGroup, memberFullDn);

        // Intentional error AFTER LDAP MODIFY succeeded.
        throw new IllegalStateException(
            "Intentional failure for compensation test"
        );
    }
}
```

This code is strictly for **testing**; never expose an endpoint allowing arbitrary triggers in production.

With JUnit 5/Spring Boot:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.HashSet;
import java.util.Set;
import javax.naming.Name;
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("ldap-test")
class LdapSameContextIT {

    @Autowired
    private MembershipFailureProbe probe;

    @Autowired
    private LdapTemplate ldapTemplate;

    private Name groupDn(String cn) {
        return LdapNameBuilder.newInstance("ou=groups")
            .add("cn", cn)
            .build();
    }

    private Name memberDn(String uid) {
        return LdapNameBuilder
            .newInstance("ou=people,dc=example,dc=org")
            .add("uid", uid)
            .build();
    }

    private Set<String> members(Name group) {
        return ldapTemplate.lookup(
            group,
            new String[] {"member"},
            (AttributesMapper<Set<String>>) attributes -> {
                Set<String> values = new HashSet<>();
                Attribute memberAttr = attributes.get("member");

                if (memberAttr != null) {
                    NamingEnumeration<?> all = memberAttr.getAll();
                    while (all.hasMore()) {
                        values.add(all.next().toString());
                    }
                }
                return values;
            }
        );
    }

    @Test
    void restoresMembershipOnRollback() {
        Name source = groupDn("developers");
        Name lan = memberDn("lan");

        assertThat(members(source)).contains(lan.toString());

        assertThatThrownBy(() ->
            probe.removeThenFail(source, lan)
        ).isInstanceOf(IllegalStateException.class);

        // Transaction finished: directory should show Lan
        // restored if compensation works properly.
        assertThat(members(source)).contains(lan.toString());
    }
}
```

**What this test proves:** given a stable test directory and connection, the change executed by a transaction-aware template was recorded, and compensating rollback took effect after the outer method exited.

**What this test does not prove:** that every returned wrapper object is `==` identical or that only one TCP socket exists in the system. If you need to verify reuse specifically at the `DirContext` layer, add instrumentation on the **target context source** or corresponding internal interaction tests rather than relying solely on the rollback test.

### 13.4. Observing Context Lifecycle with Instrumentation

For deeper testing, you can wrap the target `ContextSource` with a test-profile-only decorator to **count real `DirContext` creations/acquisitions** and log `close` timestamps. Both `ContextSourceTransactionManager` and `TransactionAwareContextSourceProxy` must use **that exact same decorator object**.

Scenario to observe:

1. Before the method, check how many contexts are currently held in the test.
2. Call an `@Transactional` service method performing multiple sequential `search`/`modifyAttributes` calls.
3. Inspect how many times the raw factory issues a context during the transaction, and when it is actually released.
4. Confirm that the wrapper may be closed per operation while the raw context is not closed prematurely.
5. After the transaction completes, verify the resource is released or returned to the pool.

Because versions, read/write strategies, and pools differ, **never hardcode TCP connection counts**. If a unit/integration test measures internal `DirContext` behavior, keep conclusions scoped to the tested version and configuration.

You can additionally inspect transaction state from a Spring-managed helper via `TransactionSynchronizationManager.isActualTransactionActive()`, though `true` **only shows a transaction is marked active**; it does not by itself prove `LdapTemplate` used the right proxy or the same context.

### 13.5. Configuration Error Test Matrix

| Test | Setup | Expectation |
|---|---|---|
| Proper transaction-aware setup | Manager = raw, template = proxy(raw), service via Spring AOP | Operations succeed; compensating rollback restores state on mid-way failure. |
| Template bypasses proxy | Template = raw | Can search/modify, but you **cannot conclude** LDAP rollback works. |
| Wrong transaction manager | `@Transactional` points to JDBC/JPA manager | No desired LDAP transaction. |
| Service self-invocation | Annotated method called via `this` | Default transaction interceptor does not run for that method. |
| Two DAOs share transaction-aware template | Synchronous commands in one service method | Same context retention and modification recording mechanism. |
| Different thread for step 2 | `@Async`/executor | Does not automatically join original thread's context. |
| Two different sources/identities | Reader and writer use different source beans | Do not assume the transaction manager merges both. |
| LDAP error after step 1 | ACL/schema violation or intentional test error | Inspect rollback and real root cause. |
| Network drops during rollback | Simulate communication failure | Cannot guarantee restoration; mark outcome unknown. |

**Do not put `@Transactional` on the test method itself** when the goal is verifying the service's transaction boundary; an outer test transaction can alter commit/rollback/cleanup timing. Never test network-disruption or invalid-credential failures against a production directory.

## 14. Compensation Does Not Turn LDAP into an ACID System

A client-side transaction can record:

```text
Before:
  developers.member = { Lan, Minh }
  release-approvers.member = { Minh }

Steps:
  DELETE member=Lan from developers
  ADD member=Lan to release-approvers

If second step fails:
  COMPENSATE by ADD member=Lan to developers
```

However, both requests occur live on the LDAP server, not inside an uncommitted database buffer. Another writer can observe the state between the two steps.

| Property | Spring LDAP Compensating Transaction |
|---|---|
| One context for operations in the same scope | **Yes**, when transaction-aware wiring is correct. |
| Records operations needing compensation | **Yes**, for supported operations passing through the proxy. |
| Multi-request/entry atomicity on the server | **No**. |
| Isolation against other writers | **No**. |
| Consistent data snapshot across multiple searches | **Not** guaranteed. |
| Guaranteed rollback on network loss | **No**. |
| Automatic shared transaction with JDBC/JPA | **No**; requires a dedicated coordination architecture. |
| Automatic write permission granted to account | **No**; LDAP ACLs still govern access. |

**One context does not mean one server-side transaction.** Business consistency still requires addressing cross-entry invariants, idempotency, network failures, concurrent writers, and replication lag.

### 14.1. When Rollback Might Not Succeed

There are two kinds of "unknown outcome":

1. **Forward request without response:** the client does not know whether the LDAP server executed the Modify.
2. **Compensation without response:** the client does not know whether the undo request succeeded or was rejected.

If the network drops, never blindly report "rolled back" merely because the transaction interceptor threw an exception. Log with a request ID, record reconciliation state, define rules to re-read the directory from an authoritative node, and alert operators. Never infinitely retry a write operation when you do not know whether the server already accepted the previous request.

### 14.2. Concurrent Contention and Selective Changes

If multiple writers can add/remove memberships, using `DirContext.ADD_ATTRIBUTE` or `REMOVE_ATTRIBUTE` for **a single `member` value** generally carries less lost-update risk than replacing the entire set with `REPLACE_ATTRIBUTE`.

When business rules require strict preconditions (for example, adding only while a group remains active), evaluate **LDAP Assertion Control** (RFC 4528) if supported by the directory. That checks a server-side condition for a single operation—it does not replace context retention and does not turn two entries into an ACID transaction.

## 15. Security and Operational Limits

A `DirContext` retained during a transaction is also tied to a specific security/connection context; keep in mind:

- **Bind identity:** manager and template must work with the right account, having enough permissions for both forward operations and rollback. Write permissions may differ from read permissions needed to record prior state.
- **TLS:** use LDAPS or StartTLS properly configured with certificate verification; never disable hostname verification.
- **DN:** group DNs may be relative to the `ContextSource` base; `member` values in `groupOfNames` are full DNs. Use `LdapNameBuilder` instead of concatenating RDN strings from user input.
- **Schema:** `groupOfNames` typically requires at least one `member`; removing the last member can fail.
- **Filters:** use `LdapQueryBuilder`/parameter escaping when querying dynamic data; never construct filters from unescaped input strings.
- **Application ACLs:** API callers must be authorized to administer the group; having write access on the LDAP service account alone is insufficient.
- **Transaction duration:** never hold a context open while waiting on external HTTP APIs, user actions, long jobs, or other threads.
- **Logging:** never log passwords, access tokens, private certificates, full sensitive entries, or unnecessary identifying data.
- **Pooling:** pool settings must align with authentication/TLS and transaction lifecycles; never mix connections across different identities.
- **Deployment risks:** Spring Boot can auto-create `LdapTemplate`/repository sources; always test actual bean wiring rather than trusting bean names.

A group management application typically has strict authorization needs. Even when the context is shared properly, a `modifyAttributes` call can still be rejected by the LDAP server with `insufficientAccessRights (50)`, and that error must be classified accurately rather than turned into "person not found."

## 16. Hands-On Exercises

### Exercise 1 – Distinguish Resource Layers

Explain the differences between `ContextSource`, `DirContext`, and a TCP/TLS session. Why is two DAOs injecting the same `LdapTemplate` insufficient to prove they are in the same transaction? Why can a connection pool reuse sockets while still providing no rollback?

### Exercise 2 – Choose the Right Wiring

Consider two configurations:

- A: `ContextSourceTransactionManager(raw)` and `LdapTemplate(new TransactionAwareContextSourceProxy(raw))`.
- B: `ContextSourceTransactionManager(rawA)` and `LdapTemplate(new TransactionAwareContextSourceProxy(rawB))`.

Which configuration preserves the same transaction-bound context by design? Why does having the same URL and password on two sources not prove they are the same target resource?

### Exercise 3 – Spot the Lifecycle Bug

A service constructor calls `getReadWriteContext()` to grab a `DirContext` and stores it in a field used across all requests. List the risks regarding threads, connection expiration, transactions, resource leaks, and permissions. Refactor the design to inject `LdapTemplate`.

### Exercise 4 – Self-Invocation and Threads

Method `transfer()` has `@Transactional`, but is called from `run()` in the same class via `this.transfer()`. After fixing it to go through the proxy, the development team moves the add-member step to `@Async`. Identify two independent reasons the transaction-bound context is lost and propose how to structure the business flow properly.

### Exercise 5 – Verify Compensation

In a test directory, create a group containing Lan and Minh. Invoke a Spring-managed service method that runs `REMOVE_ATTRIBUTE(member=LanDN)` and then intentionally throws `IllegalStateException`. After the call ends, verify Lan is still in the group. Explain why this test proves compensation effectiveness but does not prove every socket and proxy object is identical.

### Exercise 6 – Distinguish ACID and Real Guarantees

Suppose both Modify requests are sent over one `DirContext`. While the transaction runs, a second client deletes the same membership, and then the first client rolls back. What states can occur? Why does keeping the same context not create isolation, and why is an additional conflict-resolution policy needed?

### Exercise 7 – Design an Instrumentation Test

Describe how to create a test-only `ContextSource` decorator that counts raw `DirContext` acquisitions and closes. Which two beans must share this decorator? What must you measure to confirm the context is not closed between operations, and why should you not assert a constant TCP socket count?

## 17. Pre-Production Checklist

| Question | Condition to Verify |
|---|---|
| Where is the transaction opened? | Public service boundary, invoked through the Spring proxy. |
| Which manager is used? | `@Transactional(transactionManager="ldapTxManager")` points to the LDAP manager. |
| Which source does the manager receive? | The target raw `ContextSource`. |
| Which source does the template receive? | `TransactionAwareContextSourceProxy` wrapping the **exact** same source as the manager. |
| Do multiple DAOs share the scope? | Use the transaction-aware template/source and execute synchronously within the same call. |
| Is there any raw JNDI bypass? | No code manually opening `InitialDirContext` for steps needing compensation. |
| Is there self-invocation or async? | None across steps that must share the transaction. |
| Is `close()` called in the wrong place? | Template/proxy manages lifecycle; code does not hold raw contexts directly. |
| Are permissions and TLS correct? | Account has read/write/compensation permissions; server certificate is verified. |
| Was real rollback tested? | Tested mid-way errors and verified directory state. |
| Were network/race failures tested? | Reconciliation runbook exists for when compensation cannot be confirmed. |
| Are SQL and LDAP transactions confused? | No; managers and multi-system workflows are cleanly designed. |

## 18. Conclusion and References

For Spring LDAP, **keeping the same `DirContext` within a compensating transaction scope** is a mechanism directly supported by the framework. To use it properly, place `@Transactional` at the service boundary, point `ContextSourceTransactionManager` at the **raw `ContextSource`**, configure `LdapTemplate` with **`TransactionAwareContextSourceProxy`** wrapping that exact source, and let Spring manage the lifecycle. DAOs sharing this transaction-aware infrastructure can run multiple searches/modifies inside one logical transaction without the real context closing between steps.

Never confuse **context reuse** with LDAP permissions, connection pooling, transaction isolation, or ACID rollback. When network failures, other writers, multiple systems, or multiple threads are involved, testing, conflict handling, and data reconciliation remain essential.

References to cross-check by library version:

- [Spring LDAP – Transaction Support](https://docs.spring.io/spring-ldap/reference/transaction-support.html)
- [Spring LDAP – ContextSourceTransactionManager API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html)
- [Spring LDAP – TransactionAwareContextSourceProxy API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/TransactionAwareContextSourceProxy.html)
- [Spring LDAP – DirContextHolder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/DirContextHolder.html)
- [Spring LDAP – LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring Framework – @Transactional and transaction proxies](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [RFC 4511 – LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4528 – LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528)
