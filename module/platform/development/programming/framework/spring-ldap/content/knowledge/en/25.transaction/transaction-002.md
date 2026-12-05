# ContextSourceTransactionManager and Transaction Boundaries in Spring LDAP

In a Spring LDAP application, `ContextSourceTransactionManager` provides a way to manage **compensating transactions** for compatible LDAP operations. What you need to understand before using it is the **transaction boundary**: when Spring treats a sequence of operations as a single unit of work, which errors trigger a rollback, and what rollback actually does on the LDAP server.

Do not equate `ContextSourceTransactionManager` with a database transaction. LDAP write requests are typically applied **as soon as they are sent to the server**; when a rollback is needed, Spring LDAP attempts to execute the prepared reverse operations. That does not create isolation or multi-request atomicity like a database transaction.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Explain the responsibilities of `ContextSourceTransactionManager` and the difference between **compensating rollback** and ACID database rollback.
- Identify the transaction boundary when calling a Spring method annotated with `@Transactional`.
- Configure a dedicated transaction manager for LDAP and specify the manager when an application uses both LDAP and JDBC/JPA.
- Recognize situations where `@Transactional` does not trigger as expected: self-invocation within the same bean, catching and swallowing exceptions, or executing on another thread.
- Design integration tests to verify outcomes after failures and scenarios where compensation fails.

## 2. What Does a Transaction Boundary Represent?

A **transaction boundary** is the execution span controlled by a transaction manager: from the moment a transaction is started or joined until **commit** or **rollback** is requested.

In Spring, this span typically forms when another bean calls a `@Transactional` method **through a Spring-managed proxy**:

```mermaid
sequenceDiagram
    participant Caller as Calling Service
    participant Proxy as Spring Transaction Proxy
    participant TM as ContextSourceTransactionManager
    participant App as Business Method
    participant LDAP as LDAP Server

    Caller->>Proxy: Call createAndAssign(...)
    Proxy->>TM: Begin transaction
    TM-->>Proxy: Set up transaction context
    Proxy->>App: Execute method
    App->>LDAP: Add user (executes immediately)
    LDAP-->>App: Success
    App->>LDAP: Modify group
    LDAP-->>App: Success or error
    alt Normal completion
        App-->>Proxy: Return
        Proxy->>TM: Commit / end scope
    else Error requiring rollback
        App--xProxy: Throw exception
        Proxy->>TM: Rollback / perform compensation
        TM->>LDAP: Reverse operations when possible
    end
    Proxy-->>Caller: Result or exception
```

Key point: an `Add` or `Modify` command may have already altered the directory **before the method finishes**. Calling `commit` in the compensating model mainly closes the scope and is not "sending a shared LDAP commit command" for multiple standard requests. If an error occurs, rollback tries to repair the state using additional LDAP requests.

Three boundaries to distinguish:

| Boundary | Meaning | Guarantee |
|---|---|---|
| **Single LDAP request** | For example, one `Modify` containing multiple `ModificationItem`s for one entry | A single atomic Modify request under the LDAP protocol (RFC 4511) |
| **Spring transaction boundary** | Scope controlled by `ContextSourceTransactionManager` | Mechanism that records and attempts to **compensate** supported operations |
| **Database transaction boundary** | Scope managed by `DataSourceTransactionManager`/JPA transaction manager | Commit/rollback according to database and corresponding transaction manager guarantees |

Code running within the same HTTP request or over the same LDAP connection does not automatically form a transaction boundary.

## 3. What Does `ContextSourceTransactionManager` Do?

`ContextSourceTransactionManager` belongs to Spring LDAP's compensating transaction mechanism. It is an implementation of `PlatformTransactionManager`, allowing integration into Spring's transaction infrastructure.

Conceptually, the mechanism works as follows:

1. **Begin:** the transaction manager prepares a context bound to the current execution thread.
2. **Track operations:** LDAP write commands passing through a compatible transaction-aware integration path are recorded; prior state may need to be read to build reverse operations.
3. **Execute:** the LDAP command is sent to the server and may become visible to other clients.
4. **Commit:** when the method completes normally, the manager closes the compensating transaction.
5. **Rollback:** when Spring decides to roll back, the manager attempts to run the reverse operations to restore the previous state.

Intuitive examples:

| Operation Within Boundary | Possible Compensation Needed on Rollback |
|---|---|
| Add entry `uid=bob,...` | Delete the newly added entry |
| Delete entry | Recreate the entry from data saved before deletion |
| Modify an attribute | Restore the value prior to modification |
| Rename/move entry | Move the entry back to its old DN |

Compensating capability **depends on the operation, recorded data, LDAP access path, and support in the Spring LDAP version**. You must not assume all operations on `DirContext`, `LdapTemplate`, `LdapClient`, or ODM are tracked identically. You must check the API documentation for **the exact version in use** and verify against a real server.

### Why Compensating Rollback May Be Imperfect

Suppose a transaction successfully adds Bob. Before Spring can compensate, another service modifies Bob or adds references to Bob. When the compensating delete runs, it might be rejected, or it might delete changes introduced externally.

Compensating rollback also requires network connectivity, access permissions, and a healthy server state. Therefore:

- There is no shared isolation across multiple LDAP requests: other clients may read intermediate states.
- Errors can occur during the compensating operation itself.
- Restored data may not reflect concurrent modifications.
- You must inspect **the final state in LDAP**, rather than relying solely on whether the method threw an exception.

## 4. Configuring a Transaction Manager for LDAP

The following example illustrates **declaring the transaction manager** using Java Configuration. Assume the application already has a `ContextSource` bean configured with the URL, base DN, bind account, and appropriate TLS.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.annotation.EnableTransactionManagement;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.transaction.compensating.manager.ContextSourceTransactionManager;

@Configuration
@EnableTransactionManagement
public class LdapTransactionConfiguration {

    @Bean("ldapTransactionManager")
    public ContextSourceTransactionManager ldapTransactionManager(
            ContextSource contextSource) {
        ContextSourceTransactionManager manager =
                new ContextSourceTransactionManager();
        manager.setContextSource(contextSource);
        return manager;
    }
}
```

**This is only the manager declaration, not a complete transactional LDAP configuration ready to copy verbatim into every project.** Creating and using `LdapTemplate`/client must go through a `ContextSource` that supports transaction awareness as required by your library version, typically involving a transaction-aware path/proxy and the same `ContextSource` resource managed by the transaction manager. If misconfigured, the code may still connect and write to LDAP, yet **not be compensated**.

When implementing:

1. Verify that your Spring LDAP dependency module contains these transaction classes and that your version still supports them.
2. Configure `ContextSource` and the `LdapTemplate` path according to the transaction documentation for your exact version.
3. Choose an explicit manager name, such as `ldapTransactionManager`, especially when the project also has a database manager.
4. Enable transaction management with `@EnableTransactionManagement` or the corresponding Spring Boot configuration.
5. Use an integration test that triggers a failure on the second step to confirm the first operation is actually compensated.

Connection options such as TLS, credentials, referral handling, and context pooling must align with the transaction model; do not assume a `ContextSource` that can connect to LDAP already works properly with compensation. Do not log passwords or authentication credentials during testing.

## 5. Defining a Transaction Boundary with `@Transactional`

Consider a two-step business flow: creating a user and adding the user to a group. Each step is an independent LDAP request.

```java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DirectoryEnrollmentService {

    private final LdapTemplate ldapTemplate;

    public DirectoryEnrollmentService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Transactional(
            transactionManager = "ldapTransactionManager",
            rollbackFor = Exception.class)
    public void createAndAssign(Name userDn, Attributes userAttributes,
                                Name groupDn) throws Exception {
        ldapTemplate.bind(userDn, null, userAttributes);

        ModificationItem addMember = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", userDn.toString()));

        ldapTemplate.modifyAttributes(
                groupDn, new ModificationItem[] { addMember });
    }
}
```

This example assumes the DN and `Attributes` have been safely constructed/validated, the LDAP object matches the schema, the group uses the `member` attribute, and the connection has sufficient permissions. When calling `createAndAssign(...)` through Spring's proxy:

- If both operations succeed, the boundary completes normally.
- If adding the user succeeds but adding to the group fails and the exception causes Spring to roll back, the compensating mechanism **may attempt to delete the newly added user**.
- If the compensating delete is rejected or cannot execute, the user may still exist; reconciliation or further handling is required.

Setting `rollbackFor = Exception.class` makes the behavior explicit even for checked exceptions. By default, Spring's `@Transactional` typically rolls back on `RuntimeException` and `Error`; checked exceptions do not automatically trigger rollback unless an appropriate rule is configured. Spring LDAP exceptions are generally runtime exceptions, but you should not rely on assumptions when business logic wraps or converts exceptions.

**Better approach when possible:** if you are only modifying multiple attributes of **the same entry**, combine the changes into **one** `ldapTemplate.modifyAttributes(dn, ModificationItem[])`. The atomicity of a single `Modify` is an LDAP-level guarantee, simpler and clearer than needing compensation across multiple requests.

## 6. When the Annotation Exists but Transactions Do Not Behave as Expected

### 6.1. Calling a Method Within the Same Bean (Self-Invocation)

```java
@Service
public class UserWorkflow {

    public void outer() {
        inner(); // Direct call within the same object, typically bypasses the proxy.
    }

    @Transactional(transactionManager = "ldapTransactionManager")
    public void inner() {
        // LDAP operations...
    }
}
```

In the default transaction proxy mode, `outer()` calls `inner()` directly, **bypassing** Spring's proxy. Therefore, the annotation on `inner()` may not activate a new transaction.

The usual solution is to place the transaction boundary on a method called by another bean through a Spring proxy—for example, extracting `inner()` into an injected service. Moving the annotation to a private method or staying within the same bean does not resolve self-invocation.

### 6.2. Catching an Exception and Returning Normally

```java
@Transactional(transactionManager = "ldapTransactionManager")
public void unsafeFlow(Name dn, ModificationItem[] changes) {
    try {
        ldapTemplate.modifyAttributes(dn, changes);
    } catch (RuntimeException ex) {
        // Intentional example of swallowing the error: the method returns normally.
        // The transaction interceptor may treat this as success.
    }
}
```

When a method does not let the exception propagate and has not marked the transaction rollback-only, the transaction interceptor may treat it as successful. The right approach depends on business needs: let the error propagate to the layer responsible for handling it, or explicitly mark rollback-only via Spring's transaction API if the exception must be absorbed.

### 6.3. Selecting the Wrong Transaction Manager

If an application has both:

- `ldapTransactionManager`: manages the LDAP compensating mechanism.
- `dbTransactionManager`: manages SQL transactions.

then the annotation should explicitly name the corresponding manager:

```java
@Transactional(transactionManager = "ldapTransactionManager")
public void changeDirectoryMembership() {
    // LDAP operations
}

@Transactional(transactionManager = "dbTransactionManager")
public void updateEmployeeRecord() {
    // SQL operations
}
```

An unqualified `@Transactional` may pick an unintended default manager or cause ambiguity when multiple managers exist. More importantly, using `dbTransactionManager` **does not make LDAP participate in an SQL transaction**.

### 6.4. Processing Steps Running on Another Thread

Spring's transaction context is typically bound to **the current execution thread**. Tasks launched via `@Async`, thread pools, or callbacks executed after the method returns do not automatically share the same transaction boundary. If a child task needs a transaction, it must have its own boundary triggered properly in a way Spring supports.

### 6.5. Propagation and Savepoint Expectations

The `propagation` attribute controls how transactions are joined or started in Spring's infrastructure, but actual support depends on the transaction manager. In particular, do not assume `NESTED`, savepoints, or `REQUIRES_NEW` for LDAP carry the same semantics as JDBC. Check the behavior and exceptions thrown by the manager in use; avoid complex propagation modes without proper tests.

`@Transactional(readOnly = true)` also does not replace LDAP server ACLs and should not be treated as a mechanism that blocks all write operations.

## 7. LDAP and Database Transactions in the Same Workflow

Consider an employee profile update flow:

```text
1. UPDATE employee (SQL)
2. MODIFY uid=alice,... (LDAP)
3. INSERT audit_log (SQL)
```

If all three are wrapped with `@Transactional(transactionManager = "dbTransactionManager")`, the successful LDAP operation in step 2 **does not automatically roll back** when step 3 fails and SQL rolls back.

If wrapped with `@Transactional(transactionManager = "ldapTransactionManager")`, the SQL statements do not automatically join a true database transaction simply because they share the annotation.

Some Spring LDAP versions support coordinating LDAP and JDBC resources, such as the `ContextSourceAndDataSourceTransactionManager` class. This is a **coordinated compensating** mechanism; it must not be mistaken for XA/2-phase commit with absolute atomic commit. When one resource has already committed or when compensation fails, divergence between the two systems can still occur.

For critical workflows, design around a primary source of truth and an explicit recovery mechanism:

| Scenario | Typically Appropriate Design |
|---|---|
| Modifying multiple attributes of one user only | Combine into a single LDAP Modify request |
| Two consecutive LDAP operations, conditional compensation acceptable | Use compensating transactions if verified; add retries and reconciliation |
| Update SQL then sync LDAP attributes | SQL transactional outbox, worker sending LDAP updates, idempotent retries, and reconciliation |
| Multiple group/permission changes requiring strict consistency | Design pending/activated states, grant permissions only after LDAP confirms; re-evaluate data boundaries |
| Requiring multi-operation LDAP transactions from the server | Verify that the server and client truly support the LDAP Transactions extension (RFC 5805) |

Spring-side compensating transactions and the **LDAP Transactions extension** (RFC 5805) are **two different mechanisms**. You must not infer that declaring `ContextSourceTransactionManager` enables the server's transaction extension.

## 8. Testing Transaction Boundaries with Controlled Failure Scenarios

Test against a dedicated LDAP server, with synthetic data and appropriate permissions. Do not use directory administrator accounts or real user entries to test rollback.

### Case A — Valid Boundary and Compensating Rollback

1. Call a service annotated with `@Transactional(transactionManager = "ldapTransactionManager")` from **another Spring bean**.
2. Step one creates a test entry successfully.
3. Step two intentionally triggers a predetermined LDAP error, such as a modification rejected by schema/ACL.
4. Let the exception propagate out of the method, triggering rollback.
5. Re-read LDAP through an independent context to see whether the created entry was compensated.

**Expectation:** if configured properly and the reverse operation is supported, the newly created entry is deleted upon rollback. The actual outcome must be verified; an exception **is not proof** that data was restored.

### Case B — Bypassing the Spring Proxy

1. Create a method annotated with `@Transactional` that is called directly by another method in **the same bean**.
2. Trigger an error after LDAP Add succeeds.
3. Re-read the entry and compare with Case A.

**Purpose:** confirm whether the transaction interceptor actually runs at the intended boundary.

### Case C — Checking Rollback Rules

1. Inside a transactional method, perform an LDAP modification.
2. Intentionally throw a checked exception from business logic.
3. Run two configurations: default and with `rollbackFor = Exception.class`.
4. Read the LDAP state after each case.

**Purpose:** recognize the difference between "an exception occurred" and "Spring decided to roll back."

### Case D — When Compensation Cannot Execute

Design an isolated test environment to inject controlled failures when the reverse operation runs, such as mocking/stubbing at the LDAP layer or dropping the connection at a specific point. Then verify whether the application:

- Logs rollback failures in enough detail for investigation without exposing sensitive data.
- Alerts or enqueues the request for reconciliation.
- Uses a correlation ID to link operations in the same workflow.
- Recovers through a repeatable, verifiable operational procedure.

In security testing, protect passwords, tokens, bind credential strings, and personal information in logs; prefer sanitized DNs, LDAP result codes, and request IDs.

## 9. Pre-Production Checklist

- **Scope:** determine the number of LDAP requests, number of entries, and whether a database is involved.
- **Transaction path:** ensure `LdapTemplate` or the LDAP API in use goes through transaction-aware infrastructure appropriate for the exact Spring LDAP version.
- **Proxy and manager:** invoke methods through a Spring proxy, explicitly specify `ldapTransactionManager`, and verify rollback rules.
- **Compensation:** verify that reverse operations are actually feasible under current schemas/ACLs.
- **Connectivity:** configure TLS, timeouts, and pooling properly; do not assume a network error means the server did not execute the operation.
- **Observability:** after a failure, re-read the server to distinguish between a failed transaction, successful compensation, or data that still needs repair.
- **Recovery:** put retries, idempotency, reconciliation, and alerts in place for prolonged failure states.

## 10. Self-Check Questions

1. Why can two calls to `ldapTemplate.modifyAttributes(...)` inside a `@Transactional` method still expose an intermediate state?
2. What happens if the first LDAP step succeeds, the second step throws an error, but the exception is caught and the method returns normally?
3. Why might a `@Transactional` method called from within the same bean fail to establish a transaction boundary?
4. In an application with both `dbTransactionManager` and `ldapTransactionManager`, what must be done to avoid using the wrong manager?
5. After Spring reports a rollback, why must tests still re-read the LDAP entry?
6. What must be verified before expecting both SQL and LDAP to change or undo together?

## 11. Conclusion

`ContextSourceTransactionManager` helps Spring organize **a compensating scope** for supported LDAP operations. The transaction boundary determines when Spring opens/closes that scope and when it attempts a rollback, but **it does not turn multiple LDAP requests into a server-side ACID transaction**. Manager configuration, transaction-aware connection paths, invocation through Spring proxies, and exception rules all affect the outcome. A reliable design must combine real failure testing, final-state observation, and a reconciliation plan when compensation does not succeed.

### References

- [Spring Framework Reference — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): proxies, `@Transactional`, propagation, and rollback rules.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `ContextSource` configuration, `LdapTemplate` operations, and transaction mechanisms for your corresponding version.
- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): semantics of LDAP requests such as `Modify`.
- [RFC 5805 — LDAP Transactions](https://www.rfc-editor.org/rfc/rfc5805): optional server-side LDAP transaction extension.
