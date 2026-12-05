# Placing @Transactional at the Service Boundary in Spring Data LDAP

An administrative API must **transfer an employee from one LDAP group to another**. The business workflow requires two operations: removing the employee's DN from the `member` attribute of the old group, and then adding that DN to the new group. If the second operation fails, the system should attempt to return the old group to its initial state.

With relational databases, developers routinely place `@Transactional` around both statements and rely on ACID rollback. LDAP is different: **standard LDAP operations do not form a multi-request ACID transaction**. Spring LDAP provides a **compensating transactions** mechanism: recording data and preparing reverse operations to *attempt to undo* changes when part of the work fails. This is client-side support, **not a guarantee of absolute rollback from the LDAP server**.

This lesson belongs to the **Compensating Transactions** chapter of the `SPRING_DATA_LDAP` module. In an architecture using Spring Data LDAP repositories and `LdapTemplate` to read/write hierarchical entries, choosing the **right placement for `@Transactional` at the service boundary** matters just as much as configuring the transaction manager. This lesson explains annotation placement, assembling Spring LDAP components, limitations of the compensating mechanism, and testing.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why multiple LDAP commands cannot be treated by default as an ACID transaction like JPA.
- Describe how `ContextSourceTransactionManager` and `TransactionAwareContextSourceProxy` participate in recording and undoing LDAP operations.
- Identify the business boundary where `@Transactional` should be placed: a **public service method** coordinating multiple related operations.
- Distinguish placing `@Transactional` on a service from placing it separately on individual repository/DAO methods.
- Configure `LdapTemplate` with a transaction-aware context and specify the right LDAP transaction manager when an application has multiple managers.
- Understand default rollback behavior, `rollbackFor`, *self-invocation* pitfalls, and exception swallowing.
- Design handling for compensation failures, concurrent contention, network errors, and integration with other databases.
- Write integration tests proving both the happy path and the **recovery attempt** when an intermediate operation fails.

## 2. Scenario: One Business Operation, Multiple LDAP Modify Requests

Suppose the directory is organized as follows:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   ├── uid=minh
│   └── uid=hoa
└── ou=groups
    ├── cn=developers
    └── cn=reviewers
```

The `developers` group currently has Lan and Minh. The `reviewers` group currently has Hoa. The application receives a request to **transfer Lan from developers to reviewers**.

```mermaid
flowchart LR
    A["Admin API"] --> B["MembershipTransferService"]
    B --> C["Remove Lan from developers"]
    C --> D["Add Lan to reviewers"]
    D --> E["Confirm / respond"]
```

If both operations succeed:

| Group | Before transfer | After transfer |
|---|---|---|
| `developers` | Lan, Minh | Minh |
| `reviewers` | Hoa | Hoa, Lan |

If removing from `developers` succeeds but adding to `reviewers` fails, the directory can temporarily enter a state where **Lan belongs to neither group**. That is the risk of a workflow comprising multiple LDAP Modify requests.

The business requirement usually means:

> Execute both changes as a single **service-layer unit of work**; if part of the work fails, attempt to restore the prior state and report the error accurately.

This does not mean LDAP can guarantee atomicity like a database transaction.

### 2.1. One LDAP Modify vs. Multiple LDAP Modifies

Under the LDAP protocol, **a single Modify request on a single entry** is processed atomically within the scope of that request. However, transferring Lan between two groups involves **two entries** and typically requires two requests:

```text
1. MODIFY cn=developers  DELETE member=LanDN
2. MODIFY cn=reviewers   ADD    member=LanDN
```

Each request can be processed atomically on its own; **the pair of requests as a whole is not automatically all-or-nothing**. Without client-side support, the server can retain the effect of step 1 even when step 2 fails.

## 3. How Does Spring LDAP's Compensating Transaction Actually Work?

Spring LDAP includes `ContextSourceTransactionManager`, an implementation of `PlatformTransactionManager` used to **record LDAP operations** and organize rollback using **compensating operations**.

```mermaid
sequenceDiagram
    participant C as Caller
    participant P as Spring transaction proxy
    participant S as Service
    participant L as Transaction-aware LdapTemplate
    participant D as LDAP server
    C->>P: transferMember(...)
    P->>S: Start logical transaction
    S->>L: Modify source group
    L->>D: DELETE member
    D-->>L: success
    S->>L: Modify target group
    L->>D: ADD member
    D-->>L: error
    S-->>P: Exception
    P->>L: Request rollback
    L->>D: Compensating ADD to source group
    D-->>L: May succeed or fail
    P-->>C: Report error
```

When a supported operation goes through the transaction-aware context, Spring LDAP can record the required information before modifying data. If rollback is needed, the framework invokes the corresponding reverse operations.

| LDAP Operation | Compensation Idea | Notable Limitations |
|---|---|---|
| `bind` (create entry) | Remember DN and `unbind` the newly created entry | Another writer might edit the entry before rollback. |
| `modifyAttributes` | Record needed information and build reverse `ModificationItem`s | Attributes/ACLs may change while the transaction is running. |
| `rename` | Remember source/target DNs and rename back | Rename can be rejected or hit a conflict. |
| `unbind` (delete entry) | Move entry to a temporary DN; delete only on commit, rename back on rollback | Depends on renaming strategy, schema, permissions, and subtree state. |
| `rebind` | Use a temporary DN to keep old data; commit/rollback performs the corresponding work | More complex; requires checking the renaming strategy. |

**The key word is "attempt".** The LDAP server does not know this is a cross-request transaction. If the application loses network connectivity, the process crashes, permissions change, or another writer updates the entry, the undo action may fail to execute. Spring LDAP **does not provide database transaction isolation** for these operations.

## 4. Why Place @Transactional at the Service Boundary?

A **service boundary** is the public entry point from which a complete business function is executed. For example:

```text
HTTP Controller
    |
    v
MembershipTransferService.transferMember(...)  <-- @Transactional
    |
    +-- LdapTemplate.modifyAttributes(group A)
    |
    +-- LdapTemplate.modifyAttributes(group B)
```

Placing `@Transactional` on the `transferMember` method expresses: *all LDAP changes belonging to the same member-transfer business operation sit within one logical transaction*.

### 4.1. Do Not Place Annotations Only on Individual DAO Operations

A misleading design example:

```java
class GroupDirectoryDao {
    @Transactional(transactionManager = "ldapTxManager")
    public void removeMember(...) { /* modify group A */ }

    @Transactional(transactionManager = "ldapTxManager")
    public void addMember(...) { /* modify group B */ }
}

class MembershipTransferService {
    public void transfer(...) {
        dao.removeMember(...); // Logical transaction 1 ends.
        dao.addMember(...);    // Logical transaction 2 starts.
    }
}
```

If each DAO call runs through its own proxy without an outer transaction, `removeMember`'s transaction has already ended before `addMember` executes. When step 2 fails, **the previous boundary is already closed**, so Spring cannot be expected to compensate the whole workflow.

**The better approach** is placing the annotation on the outermost service method, so the DAO/`LdapTemplate` calls **participate together** in one transaction started by the service. There is no need to attach a separate annotation to every helper method.

### 4.2. A Single Operation Does Not Necessarily Need a Compensating Transaction

If you only update one attribute on a single entry using one `modifyAttributes` call, the LDAP Modify request is already atomic within that request/entry scope. Enabling a compensating transaction still adds state recording, context management, and overhead, without necessarily providing business value.

Compensation support is more useful when a service performs **multiple interdependent LDAP operations** or needs organized mid-workflow error handling. Weigh the overhead, possible failure modes, and actual consistency requirements rather than putting `@Transactional` on every method.

## 5. Components Needed for @Transactional to Actually Manage LDAP

Having the annotation alone is **not enough**. For Spring LDAP to record changes, the application needs to wire three components:

1. **Target `LdapContextSource`**: creates physical contexts to communicate with the directory.
2. `TransactionAwareContextSourceProxy`: wraps the context source passed to `LdapTemplate` to record operations and retain the proper context across the logical transaction.
3. `ContextSourceTransactionManager`: manages the logical transaction, receives the **target context source** (not the proxy), and coordinates commit/rollback.

```mermaid
flowchart TD
    P["@Transactional on service"] --> M["ContextSourceTransactionManager"]
    S["Service / LdapTemplate"] --> T["TransactionAwareContextSourceProxy"]
    T --> C["Target LdapContextSource"]
    M --> C
    C --> D[("LDAP server")]
```

**Important detail:** the `ContextSourceTransactionManager` Javadoc requires the manager to attach to the **target `ContextSource`**, whereas `LdapTemplate` must use the `TransactionAwareContextSourceProxy` wrapping that target. If the template bypasses the proxy, operations may not be recorded for compensation even though the annotation runs.

### 5.1. Spring Boot Configuration

Example `application.yml` for a directory using LDAPS:

```yaml
app:
  ldap:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    bind-dn: uid=svc-directory,ou=service-accounts,dc=example,dc=org
    bind-password: ${LDAP_BIND_PASSWORD}
```

The bind account needs read permission on relevant entries and update permission on attributes allowed by business rules; compensation also needs permission to perform the reverse operations. Never hardcode passwords into source code. LDAPS/StartTLS requires an appropriate truststore and server certificate verification.

Example Java configuration for **Spring LDAP 4.1+**:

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
public class LdapCompensationConfiguration {

    @Bean("rawLdapContextSource")
    LdapContextSource rawContextSource(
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

    @Bean("transactionAwareLdapContextSource")
    ContextSource transactionAwareContextSource(
            @Qualifier("rawLdapContextSource") ContextSource target) {

        return new TransactionAwareContextSourceProxy(target);
    }

    @Bean("ldapTemplate")
    LdapTemplate ldapTemplate(
            @Qualifier("transactionAwareLdapContextSource")
            ContextSource txAwareSource) {

        return new LdapTemplate(txAwareSource);
    }

    @Bean("ldapTxManager")
    PlatformTransactionManager ldapTransactionManager(
            @Qualifier("rawLdapContextSource") ContextSource target) {

        return new ContextSourceTransactionManager(target);
    }
}
```

Meaning of this configuration:

- The `ldapTemplate` bean uses the **proxy**, not `rawLdapContextSource` directly.
- The `ldapTxManager` bean uses the **raw/target `ContextSource`**.
- `@EnableTransactionManagement` enables declarative transaction support in the Spring context containing the service.
- The manager name `ldapTxManager` will be selected explicitly in the annotation.
- The Spring-managed `LdapContextSource` bean gets proper initialization lifecycle handling. This example is a **manual configuration** approach and must be coordinated with Spring Boot auto-configuration to avoid conflicting beans.

**Version note:** the `new ContextSourceTransactionManager(target)` constructor is provided in Spring LDAP **4.1+**. In older versions, you can use the no-arg constructor and call `setContextSource(target)`; setting the context source via setter was marked deprecated in 4.1. Check your project's actual version before copying the configuration verbatim.

If your project uses Spring Boot's auto-configured `LdapTemplate` or `ContextSource`, verify that **repositories and templates actually use the transaction-aware source**. Do not assume that merely adding a `ContextSourceTransactionManager` bean to the context automatically switches all Spring Data LDAP repositories to the compensating mechanism.

## 6. Placing @Transactional on the Business Orchestration Method

A clear example is **transferring a member DN between two groups**. Assume the directory uses `groupOfNames`; the `member` attribute stores the **full DN** of members, while group DNs are passed **relative to `LdapContextSource`'s base**.

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class MembershipTransferService {

    private final LdapTemplate ldapTemplate;

    public MembershipTransferService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Transactional(transactionManager = "ldapTxManager")
    public void transferMember(
            Name sourceGroupRelativeDn,
            Name targetGroupRelativeDn,
            Name memberFullDn) {

        if (sourceGroupRelativeDn.equals(targetGroupRelativeDn)) {
            throw new IllegalArgumentException(
                "Source and target groups must differ"
            );
        }

        // Step 1: remove the exact DN from the source group.
        changeMember(
            sourceGroupRelativeDn,
            DirContext.REMOVE_ATTRIBUTE,
            memberFullDn
        );

        // Step 2: add that DN to the target group.
        changeMember(
            targetGroupRelativeDn,
            DirContext.ADD_ATTRIBUTE,
            memberFullDn
        );
    }

    private void changeMember(
            Name groupRelativeDn,
            int operation,
            Name memberFullDn) {

        ModificationItem item = new ModificationItem(
            operation,
            new BasicAttribute("member", memberFullDn.toString())
        );

        ldapTemplate.modifyAttributes(
            groupRelativeDn,
            new ModificationItem[] { item }
        );
    }
}
```

**Why does the annotation belong on `transferMember`?**

- It is a **public service method** called externally by a controller or another service through the Spring proxy.
- It defines a complete business request: transferring a member across two groups.
- If step 2 fails with a runtime exception, the transaction infrastructure has an opportunity to execute a **compensating ADD** on the source group to restore the member.
- Helper methods do not need to open their own transactions; they run inside the execution context of the outermost service method.

This covers only the **business write portion**. Before calling this method from a real API, the application must check that the caller is authorized to edit both groups, validate DNs, verify the groups exist, enforce membership constraints, account for concurrent updates, and follow audit policies. Placing `@Transactional` does not replace those security checks.

### 6.1. Using DNs in the Right Reference Frame

With `base = dc=example,dc=org`:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name source = LdapNameBuilder
    .newInstance("ou=groups")
    .add("cn", "developers")
    .build();

Name target = LdapNameBuilder
    .newInstance("ou=groups")
    .add("cn", "reviewers")
    .build();

Name member = LdapNameBuilder
    .newInstance("ou=people,dc=example,dc=org")
    .add("uid", "lan")
    .build();

transferService.transferMember(source, target, member);
```

`source` and `target` are DNs **relative** to the connection base, while the value of `member` in the `groupOfNames` schema is represented as a **full DN**. Using `LdapNameBuilder` handles commas and special characters safely according to DN rules. Never let clients supply arbitrary DNs to modify: groups and identities must be verified and restricted by business permissions.

### 6.2. Schemas and Special Constraints

Under the `groupOfNames` schema, the `member` attribute is mandatory. Therefore, removing the **last** member from the source group may be rejected by the server, even though the caller intends to add that user to another group. The compensating mechanism cannot turn a schema-violating request into a valid one.

When empty groups are required, evaluate the group model and schema support on your target directory. If a member transfer requires strict atomicity across two entries or cross-group invariants, compensating transactions **do not provide matching ACID guarantees**.

## 7. Effectiveness of @Transactional: Proxies and Call Boundaries

The `@Transactional` annotation is enforced by Spring AOP via proxies in the default configuration. Therefore, there are several situations where the annotation is present in source code yet **does not open a transaction**.

### 7.1. Right: Calling from Another Spring Bean

```java
@RestController
class GroupController {

    private final MembershipTransferService transferService;

    GroupController(MembershipTransferService transferService) {
        this.transferService = transferService;
    }

    @PostMapping("/groups/transfer")
    void transfer(/* request validated and authorized */) {
        // Example: pass verified DNs to the service.
        transferService.transferMember(sourceDn, targetDn, memberDn);
    }
}
```

This snippet only illustrates the **call direction** and is not a complete compilable controller: `sourceDn`, `targetDn`, and `memberDn` represent validated values from the request. What matters is that the controller calls a **Spring-managed service bean**, rather than instantiating `new MembershipTransferService(...)`.

### 7.2. Wrong: Self-Invocation of an Annotated Method

```java
@Service
class MembershipService {

    public void handleRequest(...) {
        transferMember(...);   // self-invocation via this
    }

    @Transactional(transactionManager = "ldapTxManager")
    public void transferMember(...) {
        // LDAP operations ...
    }
}
```

If `handleRequest` calls `transferMember` **on the same object**, the call bypasses the default transaction proxy. In that case, `@Transactional` on `transferMember` can be skipped.

The easiest-to-control fix is placing the annotation on the **public entry point actually called from another bean**, or extracting the transactional method into a separate service. Relying on self-invocation through a proxy is discouraged when a cleaner architecture is possible.

### 7.3. Common Ways to Lose the Transaction Boundary

- Instantiating the object with `new` instead of injecting the Spring-managed bean.
- Annotating a `private` method and expecting it to be proxied.
- Calling a transactional method in `@PostConstruct` before proxies are fully active.
- Self-invoking a method in the same class instead of going through the proxy.
- Offloading writes to another job/thread without carrying a matching transaction context.
- Having multiple `PlatformTransactionManager` beans without specifying the right manager.
- `LdapTemplate` using a plain `ContextSource`, bypassing `TransactionAwareContextSourceProxy`.

**Do not treat `@Transactional` as proof of valid configuration just because the application starts cleanly.** You must test a failure case after the first LDAP operation succeeds.

## 8. Default Rollback Behavior and Exception Handling

Spring's transaction infrastructure typically follows these default rules:

- `RuntimeException` or `Error` escaping a transactional method -> marks rollback.
- Checked `Exception` -> **does not roll back by default**, unless a matching rollback rule is specified.
- `@Transactional(rollbackFor = SomeCheckedException.class)` -> enables rollback when that checked exception type is thrown.
- Defaults can be customized globally in newer Spring Framework versions, so always inspect the actual configuration.

Spring LDAP exceptions such as `org.springframework.ldap.NameNotFoundException`, `NoPermissionException`, and `CommunicationException` are typically runtime exceptions. When thrown out of a service method, the transaction interceptor evaluates rollback according to configured rules.

### 8.1. Checked Exceptions Require Explicit Rules

```java
@Transactional(
    transactionManager = "ldapTxManager",
    rollbackFor = DirectoryPolicyCheckedException.class
)
public void updateMembership(...) throws DirectoryPolicyCheckedException {
    // LDAP operations...
    // A business rule might throw a checked exception.
}
```

This example illustrates configuring a rollback rule. `DirectoryPolicyCheckedException` is an **application-defined exception type**, not part of the Spring LDAP API. In real code, you must declare the class along with appropriate variables and methods.

### 8.2. Swallowing Exceptions Can Cause a Commit

A common mistake:

```java
@Transactional(transactionManager = "ldapTxManager")
public void transferMember(...) {
    removeFromSource(...);

    try {
        addToTarget(...);
    } catch (RuntimeException ex) {
        log.warn("Could not add target member");
        // Neither rethrown nor marked for rollback.
    }
}
```

If the method returns normally, the transaction interceptor can **commit**, even though step 2 failed. The `catch` block inadvertently breaks the business contract. When rollback is needed, you should:

1. Let the exception propagate out of the service method, or
2. Translate it into an appropriate domain exception and rethrow, or
3. In special scenarios, use Spring's transaction API to mark the transaction rollback-only.

**Never return a "success" result merely because a warning was logged.** A compensating rollback can itself fail, so logs and metrics must accurately reflect the outcome and reconciliation status.

## 9. @Transactional with Multiple Transaction Managers

An application may use both Spring Data JPA/JDBC **and** Spring Data LDAP. In that case, multiple `PlatformTransactionManager` beans usually exist:

```text
jpaTransactionManager   -> DataSource / RDBMS
ldapTxManager           -> ContextSource / LDAP compensating transaction
```

If you write:

```java
@Transactional
public void transferMember(...) { ... }
```

Spring may pick a manager based on defaults, `@Primary`, or bean names, which should never be left to guesswork. If the chosen manager only manages JDBC, **LDAP operations do not automatically participate in rollback**.

In our example, declare it explicitly:

```java
@Transactional(transactionManager = "ldapTxManager")
public void transferMember(...) {
    // LDAP operations.
}
```

When a service boundary spans both RDBMS and LDAP updates, **a single annotation does not automatically create an atomic transaction across both systems**.

### 9.1. Scenario Writing to Both a Database and LDAP

Suppose the business flow is:

```text
1. Save the access-grant request to a SQL database.
2. Add the user's DN to an LDAP group.
3. Send a notification to another system.
```

Do not promise that `@Transactional` will roll back SQL, LDAP, and notifications like an XA transaction. Spring LDAP historically had JDBC coordination support, but **Spring LDAP's JDBC transaction integration was removed in version 4.0**; even legacy mechanisms were never equivalent to a standard two-phase commit protocol with an LDAP server.

Better design directions include:

- Persist the request/intent to the database first inside a real SQL transaction.
- Use an **outbox** or queue to apply the LDAP change via a retryable workflow.
- Track per-step state (pending, applied, failed, compensated).
- Build idempotent operations anchored to the **target state**, avoiding errors from duplicate adds/deletes.
- Run a **reconciliation job** to compare directory reality against desired state.
- When compensation is required, apply a **saga**-style workflow with clear boundaries; never assume LDAP rollback can always recover.

Depending on business strictness, you can opt for eventual consistency and reconciliation instead of trying to emulate multi-resource ACID transactions.

## 10. Unavoidable Limitations of Compensating Transactions

### 10.1. No Isolation Between Writers

Two applications can edit the same entry while a compensating transaction is in progress:

```mermaid
sequenceDiagram
    participant A as Service A
    participant D as LDAP server
    participant B as Service B
    A->>D: Read and change mail=A
    B->>D: Change mail=B
    A->>D: Rollback, write back old mail
    Note over D: B's valid change may be overwritten
```

Compensation does not lock the entry on the server across the entire logical transaction. If writer B modifies an attribute between A's action and A's compensation, the final state may fail to reflect B's intent. Reading earlier in a transaction does not guarantee snapshot isolation.

To reduce lost updates, you can:

- Use `ModificationItem` to modify the **exact value/attribute** rather than rewriting the whole entry.
- Use LDAP Assertion Control (RFC 4528) for server-side preconditions when supported by the directory.
- Serialize writers by group DN or route writes through a single controlled channel.
- Design conflict policies and reconciliation for critical changes.

### 10.2. Network Loss Can Make Rollback Impossible

If the network fails after one or more requests were accepted by the server, the client may not know which requests executed. Meanwhile, compensating rollback also needs an **active connection** to send reverse requests, so its execution cannot be guaranteed.

```text
Client                     LDAP server
  |---- MODIFY entry A ----->|
  |<--- success --------------|
  |---- MODIFY entry B ----->|
  X       connection lost    X
  |       unknown outcome
  |---- rollback? ----------> X (cannot send)
```

In this situation, never log "transaction rolled back" merely because an exception was caught. Mark the **outcome as unknown** and implement a procedure to inspect actual state once connectivity recovers.

### 10.3. No Multi-Entry ACID Transactions

| Property | Single LDAP Modify on One Entry | Spring LDAP Compensating Transaction |
|---|---|---|
| Scope | One request, one entry | Multiple operations coordinated by one client |
| Atomicity | Server processes the request atomically | **Attempts recovery**, does not guarantee atomicity across requests |
| Isolation | Depends on server request execution | **Does not provide isolation across the logical transaction** |
| Durability | Guaranteed by server and directory config after success | No extra "transaction durability" beyond server operations |
| Network loss before response | Outcome may be unknown to the client | Outcome and undo capability may also be unknown |
| Impact of other writers | Per individual request | Rollback can collide with and overwrite another writer's change |

`@Transactional` does not make LDAP behave like a JPA `EntityManager` with a database transaction. Do not carry over expectations of `isolation = SERIALIZABLE`, locks, savepoints, or multi-table rollback to LDAP.

### 10.4. Delete or Rebind May Use Temporary DNs

Under Spring LDAP's mechanism, `unbind` and `rebind` may **rename the entry to a temporary location** first so rollback can restore it. Actual deletion or finalizing the new write only runs at commit time.

This introduces specific requirements:

- The account must have rename/delete/create permissions as required by the strategy.
- Temporary DN naming collisions and server support for cross-subtree moves must be considered.
- Other clients may observe the temporary state depending on permissions and entry location.
- The default `DefaultTempEntryRenamingStrategy` is unsuitable for certain whole-subtree deletions; `DifferentSubtreeTempEntryRenamingStrategy` may need to be configured with a pre-existing temporary branch.
- When handling entries with children, referrals, or directory partitions, test specifically on the target server.

Spring LDAP documentation describes both renaming strategies and their limitations. Do not apply compensating transactions to **deleting an entire LDAP branch** without a corresponding integration test.

### 10.5. Distinction from Read-Only Transactions or Anonymous Context

`@Transactional(readOnly = true)` is Spring transaction metadata, **not** an LDAP ACL. It does not by itself prevent a bind account from updating the directory. Write protection must be enforced on the LDAP server and in the application's authorization layer.

Spring LDAP also notes that `anonymous-read-only=true` is **incompatible** with compensating transaction support in the documented setup. Do not enable anonymous search while expecting the same context source to perform compensation; use an authenticated read account and compatible configuration.

## 11. Testing @Transactional at the Service Boundary

### 11.1. A Real Directory Is Needed, Not Just Mockito

A Mockito unit test can verify that the service method calls `modifyAttributes` twice and propagates the expected exception. However, it **does not prove** that `@Transactional` is proxied, that the template uses the transaction-aware context, or that the directory actually executes modifications and compensation.

An integration test should include:

1. An isolated test directory with sufficient schema and ACLs to edit the groups.
2. `ContextSourceTransactionManager` configured for your Spring LDAP version.
3. `LdapTemplate` using `TransactionAwareContextSourceProxy`.
4. The service bean invoked **externally through the Spring proxy**.
5. A deterministic fixture with at least two members in the source group.
6. A success case and a failure case **after the first operation**.
7. Re-reading directory state over an appropriate connection after the service method finishes.

### 11.2. LDIF Fixture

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

dn: uid=hoa,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: hoa
cn: Hoa Nguyen
sn: Nguyen

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
member: uid=minh,ou=people,dc=example,dc=org

dn: cn=reviewers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: reviewers
member: uid=hoa,ou=people,dc=example,dc=org
```

If the server creates the root entry automatically, avoid loading a duplicate `dc=example,dc=org`. When running multiple tests in parallel, create groups with distinct `cn` values per test or reset the directory between cases so one test does not corrupt another's expected data.

### 11.3. A Compensating Integration Test

JUnit 5/Spring Boot example using the service and template wired as in Sections 5–6:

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
class MembershipTransferIntegrationTest {

    @Autowired
    private MembershipTransferService transferService;

    @Autowired
    private LdapTemplate ldapTemplate;

    private Name group(String cn) {
        return LdapNameBuilder.newInstance("ou=groups")
            .add("cn", cn)
            .build();
    }

    private Name member(String uid) {
        return LdapNameBuilder
            .newInstance("ou=people,dc=example,dc=org")
            .add("uid", uid)
            .build();
    }

    private Set<String> members(Name groupDn) {
        return ldapTemplate.lookup(
            groupDn,
            new String[] {"member"},
            (AttributesMapper<Set<String>>) attrs -> {
                Set<String> result = new HashSet<>();
                Attribute attribute = attrs.get("member");

                if (attribute != null) {
                    NamingEnumeration<?> values = attribute.getAll();
                    while (values.hasMore()) {
                        result.add(values.next().toString());
                    }
                }
                return result;
            }
        );
    }

    @Test
    void compensatesSourceRemovalWhenTargetDoesNotExist() {
        Name source = group("developers");
        Name missingTarget = group("missing-reviewers");
        Name lan = member("lan");

        assertThat(members(source)).contains(lan.toString());

        assertThatThrownBy(() ->
            transferService.transferMember(
                source, missingTarget, lan
            )
        ).isInstanceOf(RuntimeException.class);

        // If compensation works under stable test conditions,
        // member Lan is restored in the source group.
        assertThat(members(source)).contains(lan.toString());
    }
}
```

Meaning:

- Removing Lan from `developers` can succeed.
- Adding Lan to `missing-reviewers` fails because the target group does not exist.
- The runtime exception escapes the **public service method through the proxy**.
- The transaction manager **attempts to compensate** the executed operation, so Lan reappears in the source group.
- The test verifies against a **real directory**; without proper proxy/wiring, Lan would remain missing from the source group.

This is an *integration test skeleton*: it requires an `ldap-test` profile configuring the directory, proper Spring beans, group management permissions, and fixture lifecycle. Failed tests can leave mutated state if the compensating mechanism breaks; you must have an independent fixture reset/cleanup step instead of relying on test transactions to clean up.

### 11.4. What Additional Cases Should Be Tested?

| Case | Expectation / Learning Goal |
|---|---|
| Both groups exist | Member is transferred properly without rewriting the entire `member` list. |
| Target group does not exist | Throws exception and attempts to restore the source group. |
| Writer only has permission on source group | Step 2 is rejected by ACLs; compensation must be observed. |
| Source lacks the member | First operation fails; subsequent step does not run. |
| Source has only one member in `groupOfNames` | Server may reject deletion due to schema rules. |
| Annotation placed on private/self-invoked method | Test must catch that no transaction boundary is created as expected. |
| Template uses raw context source | No compensation recorded even if the annotation appears to run. |
| Connection error after first operation | Does not promise guaranteed recovery; requires reconciliation. |
| Another writer modifies same group concurrently | Conflicts or lost updates can happen during compensation. |

**Do not place `@Transactional` on the entire test and assume the test proves the service's transaction.** A separate test transaction can alter commit/rollback timing and mask service configuration bugs. It is better to call the service from a non-transactional test and read directory state after the call completes.

## 12. Failure Handling and Reconciliation Capability

The compensating transaction mechanism is very helpful for localized business errors while connectivity remains stable, but operations need a plan when rollback cannot restore state:

```mermaid
flowchart TD
    A["Execute LDAP business workflow"] --> B{"Did all steps succeed?"}
    B -->|Yes| C["Record completed"]
    B -->|No| D["Request compensating rollback"]
    D --> E{"Did restoration succeed?"}
    E -->|Yes| F["Report failed with state restored"]
    E -->|No or unknown| G["Mark outcome unknown"]
    G --> H["Re-read LDAP from appropriate node"]
    H --> I["Reconcile, compensate manually, or via workflow"]
```

A production design should include:

- **Correlation ID** for the business operation and per-step logs without leaking bind secrets.
- **Idempotency key** or duplicate-request detection to limit the impact of HTTP retries.
- **Desired state** of the business entity (e.g., which groups a user should belong to).
- **Re-reading the directory from an authoritative node** after a network outage clears; avoid drawing conclusions from a lagging replica.
- **Actionable alerts** when actual and desired states diverge.
- **Audit** of who requested the change, when, why, and the verified outcome.
- **Bounded retries**; do not keep resending the same write operation when it is unknown whether the server received it.

For permission-granting tasks, compensation and user privileges affect security; coordinate with cache/session policies of systems consuming LDAP, because an LDAP group change may not take immediate effect across every application.

## 13. Comparison Table of Easily Confused Scenarios

| Statement | True or False? | Explanation |
|---|---|---|
| "Putting `@Transactional` on a service is enough for LDAP to roll back." | **False if configuration is missing.** | Requires the right manager, proxy context source, Spring AOP, and proper wiring. |
| "`@Transactional` turns multiple LDAP Modifies into a single server transaction." | **False.** | Spring LDAP uses client-side compensation. |
| "Putting transactions on two separate DAO methods always covers the group transfer." | **False.** | Without an outer transaction, each method can finish independently. |
| "One Modify request on one entry is atomic." | **True within the request scope.** | Do not infer atomicity across multiple requests/entries. |
| "A checked exception always triggers rollback." | **False under standard defaults.** | Requires `rollbackFor` or a matching rollback policy. |
| "Catching an error and returning normally still guarantees rollback." | **False.** | The interceptor can commit if the exception does not escape or mark rollback-only. |
| "Self-invocation via `this` triggers the transaction proxy." | **False in default proxy mode.** | Only external calls through the proxy are intercepted. |
| "LDAP compensation guarantees isolation between two services." | **False.** | Another writer can still edit the entry while the logical transaction runs. |
| "A JDBC transaction manager automatically manages LDAP." | **False.** | Must select the LDAP manager; multi-resource flows need a dedicated workflow. |
| "Rollback still definitely succeeds if the network drops." | **False.** | The client may be unable to send compensating requests and may not know the outcome. |

## 14. Hands-On Exercises

### Exercise 1 – Choose the Right Boundary

A "move employee from group A to group B" workflow consists of two `modifyAttributes` commands. There are two designs:

- Design 1: two DAO methods, each annotated with `@Transactional`.
- Design 2: one public service method `transferMember` annotated with `@Transactional`, calling both DAO methods.

Analyze which boundary covers the entire business operation and what happens if the second step fails.

### Exercise 2 – Fix the Transaction Configuration

`LdapTemplate` currently injects `rawLdapContextSource` directly, while `ContextSourceTransactionManager` is already declared. Identify the missing configuration, write the `TransactionAwareContextSourceProxy` bean, and explain which source the manager must receive.

### Exercise 3 – Spot the Self-Invocation Bug

Given the class:

```java
@Service
class GroupService {
    public void run() {
        transfer();
    }

    @Transactional(transactionManager = "ldapTxManager")
    public void transfer() {
        // Two LDAP operations.
    }
}
```

Why does the call `run() -> transfer()` fail to start a transaction in default proxy mode? Propose how to reorganize the service.

### Exercise 4 – Checked Exceptions

The service throws a `BusinessRuleCheckedException extends Exception` after the first LDAP Modify. Under default Spring configuration, is rollback guaranteed? Add the appropriate `rollbackFor` and describe how to test it.

### Exercise 5 – Compensation Failure

Suppose step 1 removes Lan from group A successfully. Step 2 adds Lan to group B but receives no response due to a connection drop. Why can the application assert neither that rollback succeeded nor that step 2 definitely failed? Propose a state-inspection and reconciliation flow once the network recovers.

### Exercise 6 – SQL-Involved Business Flow

A service updates an authorization approval record in SQL and adds a member to an LDAP group. Explain why a single `@Transactional(transactionManager="ldapTxManager")` cannot protect SQL as well. Design a workflow using an outbox or desired/actual state tracking to handle per-step failures.

## 15. Implementation and Testing Checklist

Before putting an `@Transactional` LDAP-writing service into operation, check:

1. **Boundary:** `@Transactional` sits on the public service method executing the complete business operation.
2. **Proxy:** External callers go through the Spring bean proxy, not self-invocation.
3. **Transaction manager:** Explicitly specify `ldapTxManager`, especially when a JDBC/JPA manager exists.
4. **Wiring:** Manager uses the target `ContextSource`; template uses `TransactionAwareContextSourceProxy`.
5. **Version:** Configuration matches the deployed Spring LDAP version, especially the 4.1+ manager API.
6. **Scope:** Group only LDAP operations that genuinely need compensation, avoiding unnecessary overhead.
7. **Rollback rules:** Runtime/checked exceptions are handled per policy without swallowing errors.
8. **ACL/schema:** Bind account has permission for both forward and compensating operations; verify DNs and `objectClass`.
9. **TLS:** Secure connection, certificate verification, passwords stored via a secret manager.
10. **Concurrency:** Recognize lost updates, lack of isolation, replica lag, and other writers' effects.
11. **Failure recovery:** Logging/metrics, reconciliation states, and a runbook for when rollback cannot execute.
12. **Integration tests:** Test rollback after step 1 succeeds and step 2 fails against a real LDAP server, not only mocks.

## 16. Conclusion and References

**Placing `@Transactional` at the service boundary** expresses a **business unit of work** comprising multiple LDAP operations, rather than fragmenting transactions across individual repository/DAO calls. For Spring LDAP's compensating mechanism to take effect, you need `ContextSourceTransactionManager`, `TransactionAwareContextSourceProxy`, properly wired `LdapTemplate` or repository layers, and calls routed through the Spring transaction proxy.

Even when properly configured, Spring LDAP can only **attempt to undo via reverse LDAP operations**; it does not provide isolation or guarantee absolute rollback when networks fail or other writers intervene. Use compensating transactions where appropriate, combined with selective updates, permission verification, integration testing, and reconciliation workflows for critical business processes.

Official references to verify by version:

- [Spring LDAP – Transaction Support (compensating mechanism, renaming strategies, and limitations)](https://docs.spring.io/spring-ldap/reference/transaction-support.html)
- [Spring LDAP – ContextSourceTransactionManager API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html)
- [Spring LDAP – TransactionAwareContextSourceProxy API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/TransactionAwareContextSourceProxy.html)
- [Spring LDAP – Configuration and anonymous-read-only](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring Framework – Using `@Transactional`](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [Spring Framework – Rolling Back a Declarative Transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html)
- [RFC 4511 – LDAP Modify Operations](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4528 – LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528)
