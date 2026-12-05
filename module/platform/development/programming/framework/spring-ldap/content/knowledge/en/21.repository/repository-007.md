# Transaction Boundaries in Spring LDAP Repository Operations

When using Spring Data LDAP Repositories, operations like `save`, `delete`, `saveAll`, and `findById` are invoked just like in Spring Data JPA. This API similarity easily leads to a dangerous assumption: putting `@Transactional` on a service will turn all LDAP writes into a database transaction with **atomic commit/rollback**. In reality, **core LDAPv3 does not provide multi-operation ACID transactions like a relational database**. Spring LDAP can only provide **compensating transactions**: recording pre-modification state to *attempt* compensating actions if the business flow fails.

In the **Repository** chapter, a *transaction boundary* is where the work an application wants to treat as a single business unit starts and ends. For example, "update two employees' details or restore if the second step fails" is a boundary spanning **two repository calls**; a single `repository.save(person)` call does not cover that entire workflow.

After this lesson, you will be able to:

- Define appropriate transaction boundaries at the **service** level instead of confusing each repository method with a system-wide transaction.
- Distinguish **an LDAP operation**, **Spring LDAP compensating transactions**, and **JDBC/JPA transactions**.
- Configure `ContextSourceTransactionManager` with `TransactionAwareContextSourceProxy` and invoke `@Transactional` with the right transaction manager.
- Explain **best-effort** rollback, isolation/replication/disconnect limitations, and how to test failure paths.

## 1. Three Levels of "Transaction" to Distinguish

| Scope | Example | Actual Guarantee |
| --- | --- | --- |
| **Single LDAP operation** | `modifyAttributes(dn, items)` on one entry | Server executes the operation under its LDAP rules; does not cover other operations |
| **Multiple repository operations in a service** | `save(A)` then `save(B)` | By default, no shared rollback mechanism the application can automatically rely on |
| **Spring LDAP compensating transaction** | `@Transactional` with configured `ContextSourceTransactionManager` and context proxy | Spring records operations to **attempt reversal** on rollback; no server-side ACID/isolation |

Imagine the following flow:

~~~text
Service: transition two employees to a new state

  repository.save(employeeA)    ---> LDAP modified entry A
  repository.save(employeeB)    ---> LDAP error

If there is NO compensating transaction:
  A may have changed while B did not.

If Spring LDAP compensating transaction IS configured properly:
  Spring attempts to restore A to its pre-write state.
  If connection drops or concurrent writes occur, restoration may fail.
~~~

This is a critical distinction between **all-or-nothing intent at the application layer** and **what the LDAP infrastructure actually guarantees**. For account provisioning, entitlement management, or HR sync systems, you must also design for partially updated states.

## 2. Repository Operations Do Not Automatically Establish Business Boundaries

Spring LDAP supports repositories via Spring Data LDAP. A typical repository:

~~~java
import org.springframework.data.ldap.repository.LdapRepository;

public interface EmployeeRepository extends LdapRepository<EmployeeEntry> {
}
~~~

`EmployeeEntry` is an ODM entity with `@Entry` and `@Id` of type `javax.naming.Name`. Spring Data LDAP uses `@EnableLdapRepositories` to discover repositories and, by default, looks up an `LdapTemplate` bean named `ldapTemplate`. Methods such as `save` or `deleteById` can translate into LDAP `bind`, `modifyAttributes`, or `unbind` through the ODM layer.

Common misconceptions to avoid:

1. `saveAll(List.of(a, b))` expresses saving multiple entities; it **does not automatically mean an atomic LDAP server transaction**.
2. `@Transactional` takes effect only when **Spring's transaction interceptor is active** and **the right transaction manager is selected**. Guarantees cannot be inferred from the annotation name alone.
3. A repository knows only its own operations; a workflow like "create account + update group + send notification" belongs to the **business service**, beyond a single repository's scope.
4. LDAP repositories do not support paging/sorting the way database repositories commonly do; never assume JPA's transactional or querying traits apply by default to LDAP.

### Choosing the boundary at the service layer

~~~mermaid
flowchart TD
    A["Controller calls public service method via Spring proxy"] --> B["Start logical transaction"]
    B --> C["repository.save(A)"]
    C --> D["repository.save(B)"]
    D --> E{"Error occurred?"}
    E -->|No| F["End transaction / commit compensation state if any"]
    E -->|Yes| G["Transaction manager attempts rollback via compensation"]
    G --> H["Verify outcome, detect unrestored state"]
~~~

Placing the annotation on the **public service method** that coordinates multiple repository operations aligns the boundary with business intent. In Spring's standard proxy model, **self-invocation** (one method on the same object directly calling another `@Transactional` method) bypasses the proxy and does not create the expected boundary. Also avoid instantiating services with `new` when transaction interception is required.

## 3. How Do Spring LDAP Compensating Transactions Work?

Spring LDAP provides `ContextSourceTransactionManager`, implementing `PlatformTransactionManager`, and `TransactionAwareContextSourceProxy` to wrap `ContextSource`. The proxy intercepts write operations passing through `DirContext` during a transaction and records information needed for compensation.

| LDAP Operation | Preparation / Recording | Compensation Step on Rollback (Conceptual) |
| --- | --- | --- |
| `bind` (create entry) | Records DN, performs bind | `unbind` the newly created entry |
| `rename` | Records old and new DNs, performs rename | Rename back to the old DN |
| `modifyAttributes` | Records values/changes to invert | Sends inverse modifications |
| `unbind` (delete entry) | May **rename to a temporary DN** to preserve entry until commit | Renames entry from temporary DN back to old DN |
| `rebind` | May use a temporary DN and replacement operation | Restores previous entry via appropriate compensating steps |

For `unbind` and `rebind`, temporary renaming can require a `TempEntryRenamingStrategy` compatible with trees containing child entries or naming/schema constraints. **Do not assume a delete is permanently finalized the instant the service calls `delete`** if a compensating transaction defers the actual removal until commit time.

**Core limitation:** this mechanism is **client-side**. The LDAP server does not maintain a transaction snapshot to roll back on demand. If the connection drops during restoration, if a third party edits the same entry, if permissions/schema change, or if the server fails, compensation can fail. There is no **transaction isolation** across LDAP clients from this configuration alone.

## 4. Configuring the Transaction Manager and Context Proxy

For repository operations to participate in the same transaction, **the LDAP connection path used by the repository** must go through an `LdapTemplate` backed by `TransactionAwareContextSourceProxy`, while `ContextSourceTransactionManager` manages the **underlying target `ContextSource`**.

Bean diagram:

~~~text
                        +-----------------------------+
LdapContextSource ------>| ContextSourceTransactionManager |
  (target)              +-----------------------------+
      |
      v
TransactionAwareContextSourceProxy
      |
      v
LdapTemplate (bean "ldapTemplate")
      |
      v
EmployeeRepository ---> EmployeeService
                            @Transactional("ldapTransactionManager")
~~~

### 4.1. JavaConfig example (Spring LDAP 4.1+)

The snippet below illustrates bean wiring while avoiding hardcoded bind passwords. In real environments, TLS/LDAPS, truststores, pooling, and credentials must follow organizational security practices.

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.transaction.compensating.manager.ContextSourceTransactionManager;
import org.springframework.ldap.transaction.compensating.manager.TransactionAwareContextSourceProxy;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@EnableLdapRepositories(
    basePackages = "com.example.directory.repository",
    ldapTemplateRef = "ldapTemplate"
)
public class LdapTxConfig {

    @Bean("ldapTargetContextSource")
    public LdapContextSource ldapTargetContextSource(Environment env) {
        LdapContextSource target = new LdapContextSource();
        target.setUrl(env.getRequiredProperty("directory.ldap-url"));
        target.setBase(env.getRequiredProperty("directory.base-dn"));
        target.setUserDn(env.getRequiredProperty("directory.bind-dn"));
        target.setPassword(env.getRequiredProperty("directory.bind-password"));
        return target;
    }

    @Bean("transactionAwareContextSource")
    public ContextSource transactionAwareContextSource(
            @Qualifier("ldapTargetContextSource") LdapContextSource target) {
        return new TransactionAwareContextSourceProxy(target);
    }

    @Bean("ldapTemplate")
    public LdapTemplate ldapTemplate(
            @Qualifier("transactionAwareContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }

    @Bean("ldapTransactionManager")
    public PlatformTransactionManager ldapTransactionManager(
            @Qualifier("ldapTargetContextSource") ContextSource target) {
        return new ContextSourceTransactionManager(target);
    }
}
~~~

Properties must be declared securely, for example:

~~~properties
directory.ldap-url=ldaps://ldap.example.org:636
directory.base-dn=dc=example,dc=org
# directory.bind-dn and directory.bind-password are loaded from secret store/env.
~~~

**Why are two ContextSources needed?** `ContextSourceTransactionManager` needs the target to manage context resources, while `LdapTemplate` must receive the proxy to intercept and record operations for reversal. If a repository accidentally uses another `LdapTemplate` wired directly to the target, those writes **bypass** the compensation mechanism.

This example uses the `new ContextSourceTransactionManager(target)` constructor per Spring LDAP 4.1+ APIs. In older versions, transaction manager instantiation may differ; check the API docs for your running version. Never define multiple `PlatformTransactionManager` beans and leave Spring to pick ambiguously: always specify the `transactionManager` name in `@Transactional`.

### 4.2. What this configuration does NOT guarantee automatically

- Does not integrate LDAP and JDBC into an **XA / two-phase commit**. Spring LDAP documentation notes that the older JDBC–LDAP transaction manager integration was **removed in Spring LDAP 4.0**.
- Does not hold an LDAP snapshot; other clients can still write and observe data concurrently.
- Does not automatically resolve concurrent updates, retry loops, referrals, replication lag, or failover.
- Does not guarantee that every move/delete of an entire subtree is supported by the default temporary renaming strategy.

## 5. Service Example with Two Repository Operations

Suppose the ODM entity maps `uid`, `cn`, `sn`, and `description` as follows:

~~~java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class EmployeeEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String cn;

    @Attribute(name = "sn")
    private String sn;

    @Attribute(name = "description")
    private String description;

    public EmployeeEntry() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCn() { return cn; }
    public void setCn(String cn) { this.cn = cn; }

    public String getSn() { return sn; }
    public void setSn(String sn) { this.sn = sn; }

    public String getDescription() { return description; }
    public void setDescription(String description) {
        this.description = description;
    }
}
~~~

The repository continues to use the `LdapRepository` interface:

~~~java
package com.example.directory.repository;

import org.springframework.data.ldap.repository.LdapRepository;
import com.example.directory.model.EmployeeEntry;

public interface EmployeeRepository extends LdapRepository<EmployeeEntry> {
}
~~~

The service defines the boundary:

~~~java
import javax.naming.Name;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EmployeeDirectoryService {

    private final EmployeeRepository repository;

    public EmployeeDirectoryService(EmployeeRepository repository) {
        this.repository = repository;
    }

    @Transactional(transactionManager = "ldapTransactionManager")
    public void updateTwoDescriptions(
            Name firstDn, String firstDescription,
            Name secondDn, String secondDescription) {

        if (firstDn.equals(secondDn)) {
            throw new IllegalArgumentException("Two DNs must be different");
        }

        EmployeeEntry first = repository.findById(firstDn)
            .orElseThrow(() -> new IllegalArgumentException("First DN not found"));
        first.setDescription(firstDescription);
        repository.save(first);

        // If the second lookup/save fails, the transaction manager will attempt
        // to compensate the first save.
        EmployeeEntry second = repository.findById(secondDn)
            .orElseThrow(() -> new IllegalArgumentException("Second DN not found"));
        second.setDescription(secondDescription);
        repository.save(second);
    }
}
~~~

Here, **a single public service method call** is the logical transaction boundary encompassing two repository `save` calls. By default in Spring's transaction interceptor, `RuntimeException` and `Error` trigger rollback, whereas **checked exceptions** do not trigger rollback automatically unless `rollbackFor` or an equivalent rule is configured. Decide the rule matching your business error types.

If you omit the annotation or select a JDBC transaction manager by mistake, a successful save of A before B fails is **not protected** by proper LDAP compensating transactions. Even when configured properly, never promise in business specs that "both entries are guaranteed to succeed together or roll back together."

## 6. Scope of a Transaction Boundary

Depending on the goal, a boundary can cover:

| Workflow | Where Should the Boundary Be Placed? | Warning |
| --- | --- | --- |
| Updating a single attribute of one entry | A short service method or direct `modifyAttributes` call | Compensation may offer little value over a single operation |
| Saving two entities via two `save` calls | Service method coordinating both repository calls | Best-effort rollback, no isolation |
| Creating a user and adding DN to a group | Service method covering both creation and group update | If the second step fails, check whether user exists and group changed |
| Deleting a user and removing group references | Workflow with a compensation and verification plan | Depends on temporary renaming, ACLs, delete order, linked data |
| Writing to JDBC then calling LDAP | Application/integration boundary; may need saga/outbox | No LDAP + JDBC XA in Spring LDAP 4.x |
| Calling an HTTP API / sending email after LDAP edit | Workflow outside the LDAP transaction, with idempotency | Email/API calls cannot be rolled back by an LDAP transaction |

Making a boundary too wide increases context hold duration, the number of compensating steps, and collision risk. **Never hold a transaction open while waiting for user input or calling slow network systems.** For multiple steps that can fail independently, designing idempotent workflows, audit trails, and reconciliation steps is usually more reliable than relying purely on compensation.

### When a transaction manager manages only one ContextSource

One `ContextSourceTransactionManager` is bound to one `ContextSource`. If the application connects to multiple LDAP directories/servers, do not assume a single annotation automatically spans different contexts as one transaction. Coordinating multiple sources and datasets may require explicit application-defined compensating steps.

In environments with LDAP replicas, distinguish write endpoints from read endpoints. A rollback or post-write verification hitting another node may see un-replicated state; that differs from client-side transaction completion.

## 7. Isolation and Cases Where Rollback Can Fail

Because compensation relies on recorded state, it has serious limits when other clients also modify the directory:

~~~text
T0: LDAP has description(A) = "Old".
T1: Service 1 starts transaction, changes A to "New".
T2: Service 2 updates A to "Other".
T3: Service 1 fails on entry B and attempts to roll A back to "Old".
~~~

Without concurrency control, Service 1's rollback **can overwrite the "Other" value just written by Service 2**. Spring LDAP's transaction manager does not provide database-style isolation.

Situations that must be monitored:

- **Disconnect/TLS timeout during rollback:** the client cannot send the compensating operation or does not know how far the server got.
- **ACL/schema changes:** the inverse operation may be rejected even though the original operation succeeded.
- **Delete/move DN on entries with children:** temporary rename strategies may be unsupported on a specific server/backend.
- **Concurrent writes:** rollback may restore an old value that conflicts with another client's update.
- **Failure during commit/cleanup:** a service returning without a business exception does not guarantee every resource reached the intended state if a network fault occurred.

If business logic requires lost-update prevention, implement version/conditional write checks using server features—such as the LDAP assertion control if both server and client support it—or application-level coordination. `@Transactional` does not replace those techniques.

## 8. Why Should `@Transactional` Not Be Treated as Magic?

### 8.1. Proxies, methods, and rollback rules

Code that appears transactional yet never passes through the interceptor:

~~~java
@Service
public class WrongExample {

    public void outer() {
        inner(); // Self-invocation: bypasses the Spring AOP proxy.
    }

    @Transactional(transactionManager = "ldapTransactionManager")
    public void inner() {
        // repository.save(...);
    }
}
~~~

Invoke transactional methods **through another Spring-managed bean/proxy**. When multiple transaction managers exist, always specify `transactionManager = "ldapTransactionManager"`. If an exception is caught and not rethrown, the transaction interceptor may not realize a rollback is needed; if you must swallow an error, explicitly mark rollback state rather than relying on a bare `catch`.

### 8.2. Annotation does not mean server rollback

Comparison:

| Wrong Expectation | Accurate Understanding |
| --- | --- |
| "`saveAll` executes one atomic command on LDAP" | May issue multiple operations; inspect implementation and boundary |
| "With `@Transactional`, the LDAP server keeps a snapshot" | Spring runs client-side compensation; no server isolation exists |
| "Any error triggers rollback" | Spring follows rollback rules; checked exceptions require configuration |
| "A broken connection guarantees rollback" | Lost connections can make compensation impossible |
| "Committing JDBC commits LDAP synchronously" | No LDAP/JDBC XA exists in Spring LDAP 4.x |
| "Rollback means the app doesn't need to re-verify" | Readback/auditing and inconsistency-handling procedures are still required |

## 9. Testing Transaction Boundaries

Test against a lab LDAP server with schema and ACLs matching your target environment. Never use production to test rollback errors, temporary renames, or entry deletions.

### 9.1. Test matrix

| Test Case | Setup | Expected Observation |
| --- | --- | --- |
| Both saves succeed | Both DNs exist, account has permissions | Both new descriptions read back accurately |
| Runtime error **after** saving A | DN B intentionally absent or controlled error | Spring **attempts compensation** for A; verify A returns to prior value |
| Proxy/manager misconfigured | Dedicated test setup without compensation enabled | Save of A remains persisted even though step B failed |
| Checked exception failure | Service throws checked exception without `rollbackFor` | Compare against default rule; do not assume rollback occurs |
| Rollback rejected by ACL | Test account lacks permission for inverse operation | Record rollback failure and inspect actual directory state |
| Concurrent update | Another client modifies A between save and compensation | Observe overwrite / isolation-violation risk |
| Delete inside transaction | Delete test entry then trigger error | Check temporary rename/restore behavior, especially with child entries |
| LDAP + JDBC | Two data sources and two separate managers | Do not assume one annotation creates an XA transaction |

### 9.2. JUnit 5 integration test skeleton

Assuming the test fixture seeded entry A with description `Old` and ensured entry B **does not exist**. The test below is meaningful only when `LdapTxConfig` is properly enabled and the service bean is genuinely proxied:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.support.LdapNameBuilder;

@SpringBootTest
class EmployeeDirectoryServiceTransactionTest {

    @Autowired
    EmployeeDirectoryService service;

    @Autowired
    EmployeeRepository repository;

    @Test
    void failureOnSecondOperationAttemptsToRestoreFirst() {
        Name first = dn("an");
        Name absentSecond = dn("missing-test-user");

        EmployeeEntry before = repository.findById(first).orElseThrow();
        String previous = before.getDescription();

        assertThrows(IllegalArgumentException.class, () ->
            service.updateTwoDescriptions(
                first, "Temporary change",
                absentSecond, "Must not be written"
            )
        );

        EmployeeEntry after = repository.findById(first).orElseThrow();
        assertEquals(previous, after.getDescription());
    }

    private static Name dn(String uid) {
        return LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", uid)
            .build();
    }
}
~~~

This is an **integration test skeleton**, not proof that every rollback will always succeed. You must configure `SpringBootTest`, a test LDAP endpoint, schema, seed data, and fixture cleanup. A passing test in normal conditions only proves compensation works under **those test conditions**; if your system needs high reliability, also test network faults, permission changes, rename/move, and concurrent updates.

To distinguish missing compensation from working compensation, inspect the test LDAP server's audit logs or permitted logging mechanisms while **reading back the state** of each entry. Never log passwords, tokens, full sensitive DNs, or protected attributes.

## 10. Designing Recovery When Rollback Is Impossible

For business workflows demanding high reliability, model explicit **workflow state** instead of relying solely on annotations:

1. Assign an **operation ID** to distinguish each business request, especially when retrying after timeouts.
2. Persist expected and applied state per step in an appropriate workflow management store; avoid misusing LDAP as an unsupported transaction journal.
3. Distinguish "server definitely rejected" from "uncertain whether server applied" caused by network faults.
4. After an incident, **read back every relevant DN/attribute** through a controlled read path and compare against the intended business state.
5. Make repair/compensation steps **idempotent** and authorization-checked; never blindly retry create/delete commands.
6. Alert or escalate to operators when automatic recovery fails, particularly for permission group or account changes.

For example, when adding a user in LDAP and saving a profile in a database, recognize that if the profile insert succeeds while the LDAP bind fails (or vice versa), there is no default Spring LDAP 4.x XA transaction restoring both. A saga/outbox pattern or state-based reconciliation job is usually far better suited than a promise of guaranteed rollback.

## 11. Practice Exercises

An application uses `EmployeeRepository` with two accounts `uid=an` and `uid=binh`:

1. Does putting `@Transactional` on `repository.save` automatically cover a subsequent group update in another repository? Where is the more appropriate boundary?
2. Why must `TransactionAwareContextSourceProxy` sit on the connection path of the `LdapTemplate` used by the repository?
3. `save(A)` succeeds, `save(B)` throws `IllegalArgumentException`. With compensating transactions configured properly, what does Spring LDAP attempt to do?
4. If the LDAP connection drops after the second failure, can you guarantee A returns to its original state?
5. Why can `delete` of an entry inside a transaction involve `TempEntryRenamingStrategy`?
6. If a service uses both JDBC and LDAP, does Spring LDAP 4.x automatically create an XA transaction with the old `ContextSourceAndDataSourceTransactionManager`?
7. When service A calls a `@Transactional` method on **the same object A** via `this.method()`, does Spring proxy's transaction interceptor necessarily run?

**Hints:** (1) No; place it on the coordinating service; (2) the proxy intercepts and records operations and data needed for compensation; (3) attempts to invert the write on A; (4) no, because client-side rollback requires connectivity and compatible server state; (5) the server may not allow restoring all attributes after deletion, so Spring uses temporary renaming; (6) no, the legacy combined integration was removed; (7) no, self-invocation typically bypasses the proxy.

## 12. Key Takeaways

- **Transaction boundaries** are business scopes decided by the service layer; the repository API does not make multiple LDAP operations atomic automatically.
- `ContextSourceTransactionManager` + `TransactionAwareContextSourceProxy` provide **client-side compensating transactions**, not LDAP server ACID transactions.
- Configure `@Transactional(transactionManager = "ldapTransactionManager")` on public service methods, ensuring invocations pass through the Spring proxy and repositories use the `LdapTemplate` wired to the context proxy.
- Rollback is **best-effort compensation**: dropped connections, ACL/schema changes, temporary renames, or concurrent writes can prevent LDAP state from reverting as expected.
- **JDBC/LDAP XA** is not provided by this mechanism; legacy combined manager support was removed in Spring LDAP 4.0.
- Always test failure paths, track per-entry state, design idempotent retries/compensations, and maintain post-incident reconciliation plans.

### References

- [Spring LDAP — Transaction Support, Compensating Transactions](https://docs.spring.io/spring-ldap/reference/transaction-support.html)
- [Spring LDAP — ContextSourceTransactionManager API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html)
- [Spring LDAP — TransactionAwareContextSourceProxy API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/TransactionAwareContextSourceProxy.html)
- [Spring LDAP — Spring LDAP Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html)
- [Spring Data LDAP — Configuration & EnableLdapRepositories](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring Data LDAP — SimpleLdapRepository API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/support/SimpleLdapRepository.html)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [RFC 4511 — LDAP Modify Operation](https://www.rfc-editor.org/rfc/rfc4511.html#section-4.6)
