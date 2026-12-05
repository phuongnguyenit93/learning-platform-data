# LDAP Operations Participating in the Same Transaction

In a **Spring LDAP** application, a business flow sometimes involves multiple directory operations: creating an account, assigning it to a group, updating attributes, or moving an entry to another branch. Developers want calls made through `LdapTemplate`, `LdapClient`, or ODM to sit inside a single `@Transactional` boundary so they can handle failures in subsequent steps.

Spring LDAP supports a form of **client-side compensating transaction**. When configured properly, multiple LDAP operations can **participate in the same Spring-managed logical transaction**. However, this participation **is not equivalent to a database ACID transaction**: the LDAP server still processes each operation individually; on rollback, Spring attempts to send reverse operations to restore state.

This article focuses on **how to make LDAP operations truly participate in Spring's logical transaction**, along with configuration, scope of applicability, failure scenarios, and verification.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish Spring LDAP's logical transaction from server-supported LDAP transactions.
- Properly configure the trio: target `ContextSource`, `TransactionAwareContextSourceProxy`, and `ContextSourceTransactionManager`.
- Organize two consecutive LDAP operations inside a service method using `@Transactional(transactionManager = "...")`.
- Explain which operations are recorded for compensation, when rollback is triggered, and when compensation can fail.
- Identify the limitations when the same business flow writes to both LDAP and JDBC/JPA.
- Design tests that re-read LDAP state after both the success branch and the failure branch.

## 2. What Does "Participating in the Same Transaction" Mean?

Consider a workflow that creates a new employee:

1. Create entry `uid=linh,ou=people,dc=example,dc=org`.
2. Add the employee's DN to the `member` attribute of the group `cn=editors,ou=groups,dc=example,dc=org`.
3. If the second step encounters an error, the application wants to attempt to undo creating the entry from the first step.

When **transaction support is absent**, the two LDAP commands execute independently; the entry from step 1 can still remain after step 2 fails.

When **Spring LDAP's compensating transaction is enabled** and both commands go through the same `TransactionAwareContextSourceProxy`, the transaction manager records the necessary information before write commands. If the application requests a rollback, it attempts to execute reverse operations according to the compensating logic. In the success case, the transaction completes after all write steps finish.

```mermaid
flowchart TD
    A["Service called via Spring proxy"] --> B["@Transactional: ldapTransactionManager"]
    B --> C["LdapTemplate uses TransactionAwareContextSourceProxy"]
    C --> D["LDAP Add: create user entry"]
    D --> E["LDAP Modify: add member to group"]
    E -->|Success| F["End logical transaction"]
    E -->|Error| G["Spring attempts to compensate executed steps"]
    G --> H["Re-read LDAP to confirm result"]
```

Here, the operations **share a client-side management and compensation mechanism**. This does not lock the entire directory tree, does not prevent other clients from reading intermediate state, and does not guarantee that every reverse operation will succeed.

| Concept | Meaning in Spring LDAP |
|---|---|
| `@Transactional` | Marks the logical transaction scope via Spring AOP when the method is called through an appropriate proxy |
| `PlatformTransactionManager` | Spring component that controls starting, completing, or rolling back a transaction |
| `ContextSourceTransactionManager` | Transaction manager for LDAP using a compensating strategy |
| `TransactionAwareContextSourceProxy` | Wraps `ContextSource` so write operations through the context are tracked and bound to the active transaction |
| `LdapTemplate` / `LdapClient` | LDAP calling API; participates in this mechanism only when using the appropriate `ContextSource` path |
| LDAP Server | Still executes each LDAP operation individually; unaware of Spring's compensating transaction |

**Distinction:** The atomicity of **one** `Modify` request on a single entry (LDAP RFC 4511) is a separate protocol guarantee. It does not create a shared transaction across **multiple** `Add`/`Modify`/`Delete` **requests**. Furthermore, the LDAP Transactions extension in RFC 5805 is an optional server-side feature and is **different** from the compensating mechanism discussed here.

## 3. Configuring Spring LDAP So Operations Are Tracked

For compensating transactions to work, two distinct references to the same underlying resource are needed:

- **The transaction manager receives the target `ContextSource`** to manage the transaction context.
- **The LDAP client receives a `TransactionAwareContextSourceProxy` wrapping the target `ContextSource`** to record operations and prepare compensating commands.

Do not point `LdapTemplate` directly at the target source while merely instantiating `ContextSourceTransactionManager`: operations will bypass the tracking proxy layer.

### Java Configuration Example

The example below uses the Spring LDAP **4.1+** API for the `ContextSourceTransactionManager` constructor. For older versions, check the corresponding API (typically a no-arg constructor followed by `setContextSource(target)`).

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.transaction.compensating.manager.ContextSourceTransactionManager;
import org.springframework.ldap.transaction.compensating.manager.TransactionAwareContextSourceProxy;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
public class DirectoryTransactionConfig {

    @Bean("ldapTargetContextSource")
    public LdapContextSource ldapTargetContextSource(Environment env) {
        LdapContextSource target = new LdapContextSource();
        target.setUrl(env.getRequiredProperty("directory.url"));
        target.setBase("dc=example,dc=org");
        target.setUserDn(env.getRequiredProperty("directory.bind-dn"));
        target.setPassword(env.getRequiredProperty("directory.password"));
        return target;
    }

    @Bean("ldapAwareContextSource")
    public ContextSource ldapAwareContextSource(
            @Qualifier("ldapTargetContextSource") ContextSource target) {
        return new TransactionAwareContextSourceProxy(target);
    }

    @Bean("ldapTemplate")
    public LdapTemplate ldapTemplate(
            @Qualifier("ldapAwareContextSource") ContextSource aware) {
        return new LdapTemplate(aware);
    }

    @Bean("ldapTransactionManager")
    public ContextSourceTransactionManager ldapTransactionManager(
            @Qualifier("ldapTargetContextSource") ContextSource target) {
        // Spring LDAP 4.1+: pass the target ContextSource to the manager.
        return new ContextSourceTransactionManager(target);
    }
}
```

Example environment configuration:

```properties
directory.url=ldaps://ldap.example.org:636
directory.bind-dn=cn=app-writer,ou=service-accounts,dc=example,dc=org
# directory.password: provided from secret manager / environment variable
```

**Reading the configuration accurately:**

- `target` is the real `LdapContextSource`, carrying the URL, base DN, principal, and credentials.
- `aware` is `TransactionAwareContextSourceProxy(target)`. Clients perform `bind`, `modifyAttributes`, `unbind`, and `rename` through this proxy.
- `ldapTransactionManager` receives `target` itself, **not the proxy**.
- The name `ldapTransactionManager` is referenced explicitly in `@Transactional`, avoiding accidental use of a database transaction manager if the application has multiple managers.
- Because `base` is set to `dc=example,dc=org`, DNs passed to `LdapTemplate` methods are DNs **relative to base** (such as `uid=linh,ou=people`). Values of DN-syntax attributes such as `member` typically must be **full DNs**, matching the schema.

Do not hardcode real passwords in source code, logs, or documentation. Use a least-privilege service account, LDAPS or StartTLS with certificate verification, and an appropriate connection policy. The compensating mechanism requires permissions to perform reverse operations, such as `Delete` after `Add`.

**Versions and auto-configuration:** If you use Spring Boot or declare additional `ContextSource`/`LdapTemplate` beans yourself, check which bean is actually injected. A client created by auto-configuration on top of another `ContextSource` could bypass the proxy you intended to use. The configuration snippet above illustrates the principle; property names, bean names, and constructor APIs must match your project version.

## 4. Putting Multiple LDAP Commands into the Same `@Transactional` Method

Assume the `ou=people` branch and `cn=editors,ou=groups` group already exist, the schema allows the object classes/attributes in the example, and the service account has permission to add user entries and modify group attributes.

```java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DirectoryProvisioningService {

    private final LdapTemplate ldapTemplate;

    public DirectoryProvisioningService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Transactional(transactionManager = "ldapTransactionManager")
    public void createUserAndJoinEditors(
            String uid, String commonName, String surname) {

        // LdapTemplate is operating under base dc=example,dc=org.
        Name userRelativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        Name userFullDn = LdapNameBuilder.newInstance("dc=example,dc=org")
                .add("ou", "people")
                .add("uid", uid)
                .build();

        Name editorsRelativeDn = LdapNameBuilder.newInstance("ou=groups")
                .add("cn", "editors")
                .build();

        Attributes attributes = new BasicAttributes(true);
        BasicAttribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attributes.put(classes);
        attributes.put("uid", uid);
        attributes.put("cn", commonName);
        attributes.put("sn", surname);

        // Step 1: write the user entry.
        ldapTemplate.bind(userRelativeDn, null, attributes);

        // Step 2: modify another group entry.
        ModificationItem addMember = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", userFullDn.toString()));

        ldapTemplate.modifyAttributes(
                editorsRelativeDn, new ModificationItem[] { addMember });
    }
}
```

This method contains **two LDAP write requests**, each an independent operation on the server. What ties them into the same Spring logical transaction is:

1. The call comes **from another Spring bean** through the transactional proxy of `DirectoryProvisioningService`.
2. `@Transactional` explicitly selects `ldapTransactionManager`.
3. `ldapTemplate` uses the configured `ldapAwareContextSource`.
4. Both operations execute within the method boundary, on the transaction context that Spring binds to the current thread.

If step 2 raises an LDAP error and the exception propagates according to rollback rules, Spring LDAP can attempt to remove the entry created in step 1. If both steps succeed, the flow ends the logical transaction normally.

**Note regarding `member`:** The example uses `groupOfNames` as a common pattern. Some servers use `uniqueMember` or a different schema/ACL, so you must adapt the operation to your actual directory service. If the DN already exists in the group, `ADD_ATTRIBUTE` may be rejected as a duplicate value.

### Why Self-Calling a `@Transactional` Method May Have No Effect

```java
@Service
public class UserOrchestrator {
    public void provision() {
        createInLdap(); // Internal call on the same object: may bypass the Spring proxy.
    }

    @Transactional(transactionManager = "ldapTransactionManager")
    public void createInLdap() {
        // ... call LdapTemplate ...
    }
}
```

In standard Spring AOP proxy mode, an internal call from `provision()` to `createInLdap()` does not go through the proxy. Have another bean call a Spring-managed public service, or reorganize transaction boundaries / use `TransactionTemplate` when programmatic control is needed.

You should also avoid expecting operations inside an `@Async` task, a new thread, or a callback running outside the transaction scope to automatically join the calling thread's transaction.

## 5. What Does Spring LDAP Compensate on Rollback?

Spring LDAP records prior state or required details ahead of time to construct reverse operations. This mechanism can go through **recording**, **preparation**, **commit**, and **rollback** phases, depending on the operation type.

| LDAP Write Command | Typical Compensation Strategy | Notes |
|---|---|---|
| `bind` (Add) | `unbind` the newly created entry | Delete can fail due to permissions, tree structure, or connectivity |
| `modifyAttributes` | Send another Modify request to restore old values | Risks overwriting concurrent modifications |
| `rename` | Rename from new DN back to old DN | May conflict if the old DN was claimed |
| `unbind` | Rename entry to a temporary location during preparation; rollback renames it back | Requires rename permission and a valid temporary DN location |
| `rebind` | Keep original data at a temporary DN so it can be undone | Adds extra operations and intermediate states |

In particular, `unbind` and `rebind` in the compensating transaction mechanism **do not necessarily delete/replace immediately in the usual way**: Spring LDAP may temporarily rename the entry to preserve data needed for recovery. `TempEntryRenamingStrategy` determines the temporary DN. The default strategy has limitations with certain entry subtrees that have children; when working with subtrees, consider a strategy that stores temporary DNs under another branch and verify ACLs/schema.

The following conditions can make compensation incomplete:

- Losing connection to the LDAP server right when the reverse command needs to be sent.
- The service account has create/modify permissions but lacks delete or rename permissions.
- The entry was modified, moved, or deleted by another client.
- Server schema rules, references, or constraints changed.
- The transaction loses context because an operation went through a different `ContextSource`, another thread, or code calling JNDI directly without the proxy.

Therefore, do not write business requirements assuming "whenever a rollback occurs, LDAP is guaranteed to return to its initial state."

## 6. `@Transactional` Rollback Trigger Rules

By default in Spring transaction AOP, errors of type `RuntimeException` and `Error` typically trigger rollback; checked exceptions may **not** trigger rollback without additional configuration.

Example requiring rollback even when the method throws a checked exception:

```java
@Transactional(
    transactionManager = "ldapTransactionManager",
    rollbackFor = Exception.class
)
public void updateDirectory() throws Exception {
    // LDAP calls through the transaction-aware proxy.
}
```

If the service catches the exception and returns a normal result, the interceptor may finish by committing. When rollback is needed, either let an exception covered by rollback rules propagate, or mark rollback-only explicitly within the appropriate transaction flow.

**Common mistake example:**

```java
@Transactional(transactionManager = "ldapTransactionManager")
public void unsafeFlow() {
    ldapTemplate.modifyAttributes(dnA, changesA);
    try {
        ldapTemplate.modifyAttributes(dnB, changesB);
    } catch (RuntimeException e) {
        logger.warn("Error modifying second LDAP entry", e);
        // If the error is swallowed and the method returns, the transaction may be treated as successful.
    }
}
```

Do not treat `@Transactional` as a standalone mechanism that resolves every exception. Rollback rules, exception propagation, and routing through the proxy are all essential conditions.

## 7. Can LDAP and a Database Share One `@Transactional`?

You can write a method containing both `JpaRepository`/JDBC and `LdapTemplate`, but **a single annotation does not make LDAP and the database share an ACID transaction**.

```java
@Transactional(transactionManager = "databaseTransactionManager")
public void changeRole(String uid) {
    employeeRepository.updateRole(uid, "EDITOR");  // SQL transaction
    ldapTemplate.modifyAttributes(groupDn, changes); // LDAP request
}
```

This example explicitly selects the **database transaction manager**. The LDAP result is not guaranteed to roll back alongside SQL. If `ldapTransactionManager` were selected instead, the SQL calls would not automatically join a true database transaction either.

Spring LDAP previously provided `ContextSourceAndDataSourceTransactionManager` to coordinate LDAP and JDBC in **one logical transaction**. However, this class **has been marked deprecated** in documented Spring LDAP versions (for example, 3.3). The reason is that wrapping two transaction managers without XA does not provide an atomic commit. Even if closing LDAP and JDBC is ordered sequentially, a failure between commits can still leave divergent state.

For real-world workflows that must write to both systems, determine:

- Which system is the authoritative **source of truth**.
- Update ordering, retry conditions, and criteria to verify that an update took effect.
- How to compensate, reconcile, and alert when the two systems diverge.
- Whether to use a transactional outbox/event to sync LDAP from a committed database, accepting latency and failure recovery.

**Do not configure the deprecated combined manager as the default solution for new systems** without thoroughly evaluating version support, commit limitations, and recovery plans.

## 8. Testing LDAP Transactions with Realistic Failure Scenarios

You can use ApacheDS, UnboundID In-Memory Directory Server, or a dedicated LDAP server for integration tests. Prefer testing with the exact `ContextSource`, transaction manager, schema, and ACL configuration intended for use; mocks only verify Java interactions and struggle to prove the real state of the directory.

| Scenario | How to Execute | Outcome to Observe |
|---|---|---|
| Both commands succeed | Create user, add membership | User exists and group contains user's DN |
| Second step fails | Create user, attempt to modify a non-existent group or lack permissions | Exception appears; re-read entry to see whether compensation deleted the user |
| Bypassing transaction-aware proxy | Intentionally wire `LdapTemplate` with the target source in a test environment | The first command may remain applied after the later command fails |
| Swallowed exception bug | Catch the error and return normally | Do not assume rollback occurred; inspect actual state |
| Network error during compensation | Simulate connection loss after a change was accepted by the server | Document limitation: recovery may not succeed |
| Concurrent execution | Another client modifies the entry between steps | Exposes lack of isolation and conflicts |

Procedure for testing a failed compensating transaction:

1. Prepare a non-existent test user and a test group in a known state.
2. Call the service **through the Spring bean proxy** with `ldapTransactionManager`.
3. Force the second write step to throw an error after the first step succeeds.
4. Re-read LDAP using an independent connection and verify **both the entry and membership**; do not infer the result from the exception.
5. Inspect logs for error codes, DNs, step ordering, and errors raised during rollback; do not log credentials or sensitive data.
6. Clean up test data through a controlled procedure and repeat under ACL/TLS settings equivalent to the target environment.

Remember to distinguish testing **compensation under normal conditions** from testing **interrupted compensation**. The first test proves a recovery flow can work properly; the second clarifies cases where logical transactions cannot guarantee recovery.

## 9. Checklist Before Considering Operations "Transaction-Participating"

- [ ] The service is Spring-managed and called through an actual transactional proxy.
- [ ] `@Transactional` explicitly specifies `transactionManager = "ldapTransactionManager"` when multiple managers exist.
- [ ] `ContextSourceTransactionManager` references the **target** `ContextSource`.
- [ ] `LdapTemplate`/`LdapClient`/ODM uses the corresponding `TransactionAwareContextSourceProxy`.
- [ ] Write operations stay within the same service call boundary and do not escape to another thread.
- [ ] Rollback rules cover the business flow's exception types.
- [ ] The LDAP account has the required permissions to undo changes; schemas and temporary DNs are valid for `unbind`/`rebind`.
- [ ] Integration tests verify post-failure data, along with a reconciliation mechanism when compensation fails.
- [ ] If JDBC/JPA is involved, cross-system consistency is explicitly designed without assuming XA.

## 10. Conclusion and Applied Exercise

An LDAP operation truly **participates in Spring LDAP's logical transaction** when the LDAP call path is wrapped by `TransactionAwareContextSourceProxy` and the method executes within the scope of `ContextSourceTransactionManager`. This is an **application-side mechanism to organize and attempt compensation across multiple LDAP requests**, distinct from a database transaction with server-managed atomic commit/rollback.

**Exercise:** Extend `DirectoryProvisioningService` with a third step to modify the `description` attribute of the newly created user. Run two branches: all three steps succeeding, and a failure at step three. Re-read the user and membership after each branch; next, create a failure case caused by missing undo permissions and propose a mechanism to detect and reconcile divergent state. Clearly state which parts Spring LDAP handles automatically and which parts the application must recover on its own.

### References

- [Spring LDAP — Transaction Support](https://docs.spring.io/spring-ldap/docs/3.1.4/reference/#transaction-support): configuration, JDBC integration, and compensating operations.
- [ContextSourceTransactionManager API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html): compensating transaction manager and proxy requirements.
- [TransactionAwareContextSourceProxy API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/transaction/compensating/manager/TransactionAwareContextSourceProxy.html): transaction-aware context.
- [ContextSourceAndDataSourceTransactionManager API (deprecated)](https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/transaction/compensating/manager/ContextSourceAndDataSourceTransactionManager.html): limitations when coordinating LDAP/JDBC.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511) and [RFC 5805 — LDAP Transactions](https://www.rfc-editor.org/rfc/rfc5805): distinguishing standard LDAP operations from the optional transaction extension.
