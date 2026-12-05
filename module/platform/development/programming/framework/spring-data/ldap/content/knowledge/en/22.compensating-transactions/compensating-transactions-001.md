# What Is a Client-Side Compensating Transaction in Spring LDAP?

## Objectives

When writing a Java application that accesses a directory using **Spring Data LDAP**, we often use repositories to map LDAP entries to Java objects or use **LdapTemplate** to work directly with DNs, attributes, and filters. These operations may involve multiple entries: creating an account, adding a member to a group, and then updating an attribute on the account. If an intermediate step fails, the application needs to know which changes have already been made and how to restore the previous state.

After completing this lesson, you will be able to:

- Explain **client-side compensating transactions** in Spring LDAP and why they differ from database ACID transactions.
- Describe how Spring records information to undo **bind, unbind, rebind, rename, and modifyAttributes** operations.
- Configure **ContextSourceTransactionManager** and **TransactionAwareContextSourceProxy** for **LdapTemplate**.
- Use **@Transactional** with the right transaction manager, understand how Spring decides to roll back, and recognize common pitfalls.
- Identify the limitations regarding connection loss, application crashes, concurrent operations, and coordinating LDAP with SQL or external services.
- Design and test compensating workflows against an LDAP directory with DNs, objectClasses, schemas, ACLs, and secure connections.

## 1. The Problem: LDAP Does Not Have Transactions Like JDBC

Consider the workflow of creating an employee in the LDAP branch **ou=people,dc=example,dc=org**:

1. Create the entry **uid=linh,ou=people** with valid objectClasses.
2. Add Linh's DN to the **member** attribute of the group **cn=engineering,ou=groups**.
3. Update a profile attribute, such as **description**, and then return the result to the application.

Each LDAP call can succeed or fail independently. Suppose step 1 creates the entry successfully, but step 2 is rejected due to ACLs or because the group does not exist: the employee entry has already appeared even though the overall workflow is incomplete. A **@Transactional** annotation used for JDBC does not automatically turn multiple LDAP operations into a single transaction managed by the LDAP server.

A **client-side compensating transaction** is a mechanism provided by **Spring LDAP**: on the application side, it tracks LDAP changes within a transaction scope, records the information needed to reverse them, and on rollback **sends additional LDAP operations** to bring the directory back to its previous state.

For example:

~~~text
Before transaction
    uid=linh does not exist yet

Operation 1
    bind(uid=linh,...)              -> succeeded

Operation 2
    modifyAttributes(group,...)    -> failed

Spring LDAP attempts rollback
    unbind(uid=linh,...)            -> deletes the newly created entry

After rollback, if the compensating operation succeeds
    uid=linh no longer exists
~~~

The key word here is **attempts**. The LDAP server sees each read/write request independently; it has no concept of a transaction spanning these requests. In particular, if the connection drops mid-workflow, the server may still retain partial changes, and the client may be unable to undo them.

## 2. Distinguishing Three Easily Confused Concepts

| Concept | Mechanism | Guarantee Level |
| --- | --- | --- |
| **JDBC/ACID Transaction** | The database manages commit/rollback on data within the transaction | Atomic, isolated according to the configured level and database guarantees |
| **Spring LDAP client-side compensating transaction** | The client records operations and issues reverse operations during rollback | **Best effort**: depends on connectivity, directory state, ACLs, schema, and concurrent operations |
| **Business Compensation / Saga** | The application defines remedial actions for steps across multiple services, possibly with retries or long-running orchestration | Depends on state design, idempotency, and orchestration; not XA rollback |

A Spring LDAP compensating transaction **is not the same as a Saga**. Spring manages LDAP operations within the transaction scope of a single process; a Saga can span databases, LDAP, REST APIs, message queues, and steps lasting across multiple executions. You can use a Spring LDAP transaction inside a Saga step, but you should not treat it as a durable Saga orchestrator.

## 3. How Spring LDAP Works Internally

Spring LDAP provides **ContextSourceTransactionManager**, an implementation of **PlatformTransactionManager**. This mechanism binds a transaction to a **ContextSource** and uses **TransactionAwareContextSourceProxy** to intercept data-modifying LDAP operations through **DirContext**. Spring retains information before the change, executes the operation, and upon completion either commits or attempts to restore state using compensating operations.

Within a transaction, the same **DirContext** is reused throughout the relevant scope and is only closed when the transaction ends; this is client-side resource management, **not a lock or isolation provided by the server**.

~~~mermaid
flowchart TD
    A["Service calls @Transactional method"] --> B["ContextSourceTransactionManager starts transaction"]
    B --> C["LdapTemplate uses TransactionAwareContextSourceProxy"]
    C --> D["Record state and reverse operation"]
    D --> E["Send LDAP operation to directory"]
    E --> F{"Did the entire workflow succeed?"}
    F -->|Yes| G["Commit: finalize any pending steps"]
    F -->|No| H["Rollback: attempt to run compensating operations"]
    H --> I{"Did restoration succeed?"}
    I -->|Yes| J["State closely matches pre-transaction state"]
    I -->|No| K["Partial changes may remain: reconciliation needed"]
~~~

To support operations that are hard to restore, such as deleting an entry, Spring LDAP splits a change into parts:

1. **Recording:** capture the necessary information before making the change, such as the DN or previous attribute values.
2. **Preparation:** perform the initial change or prepare the change using a temporary entry.
3. **Commit:** finalize steps that should only proceed when the transaction succeeds.
4. **Rollback:** use the recorded information to send compensating operations when the transaction fails.

Not every command requires specific actions in all four parts. For instance, **bind** can complete directly during preparation and needs no extra work at commit time.

### 3.1. How Does Spring Compensate Each LDAP Operation?

| Initial Operation | Recording and Execution Method | Rollback Action |
| --- | --- | --- |
| **bind(dn, ...)** | Records the DN and creates the new entry | **unbind(dn)** to delete the new entry |
| **rename(oldDn, newDn)** | Records both the old and new DNs and renames/moves the entry | Renames from **newDn** back to **oldDn** |
| **modifyAttributes(dn, changes)** | Records attribute values to restore, computes compensating **ModificationItem**s, and applies the update | Sends the reverse **modifyAttributes** |
| **unbind(dn)** | Renames the entry to a **temporary DN** without permanently deleting it yet | Renames the entry from the temporary DN back to the original DN |
| **rebind(dn, ...)** | Keeps the old entry under a temporary DN before replacing it with the new data | Moves the old entry back from the temporary DN |

Two details are especially important:

**Deleting with unbind:** simply reading Attributes beforehand and re-creating the entry later may not restore all data, because some attributes are hidden, read-only, or server-managed. Therefore, Spring can **rename the entry to a temporary DN**, and then permanently delete the temporary entry at commit time; on rollback, it renames the temporary entry back. While awaiting commit, the original name may not be accessible as before.

**Replacing with rebind:** Spring also uses a temporary entry to preserve the old entry while waiting for the outcome. Consequently, **rename** permissions, RDN rules, schema, and the location of the temporary branch directly affect compensating capability.

These operations are simply standard LDAP actions; each action can fail and can be observed by other clients.

## 4. Configuring Spring LDAP for Compensating Transactions

Suppose a Spring Boot project already has a **ContextSource** connecting to LDAP and uses Spring Data LDAP repositories/LdapTemplate. If you want LdapTemplate to participate in the compensating mechanism, you need to wire three components properly:

1. The **actual ContextSource** to create connections and supply them to the transaction manager.
2. **TransactionAwareContextSourceProxy** wrapping the actual ContextSource for **LdapTemplate**.
3. **ContextSourceTransactionManager** using the actual ContextSource, along with the Spring transaction interceptor for **@Transactional**.

Example Java configuration suitable for the API with the **ContextSourceTransactionManager(ContextSource)** constructor:

~~~java
package org.example.directory;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.transaction.compensating.manager.ContextSourceTransactionManager;
import org.springframework.ldap.transaction.compensating.manager.TransactionAwareContextSourceProxy;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration(proxyBeanMethods = false)
@EnableTransactionManagement
public class LdapCompensationConfiguration {

    // ContextSource provided by Spring Boot or another configuration.
    @Bean("ldapTxManager")
    ContextSourceTransactionManager ldapTxManager(ContextSource contextSource) {
        return new ContextSourceTransactionManager(contextSource);
    }

    // LdapTemplate must go through the transaction-aware proxy.
    @Bean
    LdapTemplate ldapTemplate(ContextSource contextSource) {
        return new LdapTemplate(
                new TransactionAwareContextSourceProxy(contextSource));
    }
}
~~~

For older Spring LDAP versions, the transaction manager configuration API may use **setContextSource(...)** instead of a constructor; check the Javadoc for the library version you are using. Required dependencies include Spring LDAP, Spring transaction, and the supporting dependencies of the respective version; **Spring Data LDAP repositories do not automatically turn calls into compensating transactions**.

Example connection configuration when running against a dedicated LDAP server:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-ldap,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

The **base DN** is the directory tree prefix from which the LDAP template computes relative DNs; **username** here is the full DN of the service account used to bind. Use TLS with certificate verification, keep passwords in a secret manager or environment variables, and configure ACLs following the principle of least privilege.

If the application has multiple **PlatformTransactionManager** beans (for example, one JDBC manager and one LDAP manager), you must explicitly specify **transactionManager = "ldapTxManager"** wherever LDAP compensation is desired. An incorrect transaction manager name or an LdapTemplate wired to the unwrapped ContextSource can make business logic appear transactional while LDAP operations are never recorded for rollback.

### 4.1. Example Service Modifying Two Attributes and Simulating a Failure

Assume an **inetOrgPerson** entry already exists at **uid=linh,ou=people,dc=example,dc=org**, the schema allows the **description** and **telephoneNumber** attributes, and the connection account has modification permissions.

~~~java
package org.example.directory;

import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EmployeeDirectoryService {
    private final LdapTemplate ldapTemplate;

    public EmployeeDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Transactional(transactionManager = "ldapTxManager")
    public void updateContact(
            String uid, String description, String phone,
            boolean simulateFailure) {
        if (uid == null || !uid.matches("[a-zA-Z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        // DN relative to base dc=example,dc=org.
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        ldapTemplate.modifyAttributes(
                dn,
                new ModificationItem[] {
                    new ModificationItem(
                        DirContext.REPLACE_ATTRIBUTE,
                        new BasicAttribute("description", description))
                });

        ldapTemplate.modifyAttributes(
                dn,
                new ModificationItem[] {
                    new ModificationItem(
                        DirContext.REPLACE_ATTRIBUTE,
                        new BasicAttribute("telephoneNumber", phone))
                });

        if (simulateFailure) {
            // Only used to observe rollback in a test environment.
            throw new IllegalStateException("Simulated business error");
        }
    }
}
~~~

In the call:

~~~java
employeeDirectoryService.updateContact(
        "linh", "Onboarding", "+84-28-1234-5678", true);
~~~

Both **modifyAttributes** requests may have already been executed by the server before the exception occurs. If the transaction manager and proxy are wired properly, Spring attempts to restore **description** and **telephoneNumber** to their pre-call values. When **simulateFailure = false**, the changes are retained provided no other error occurs.

The example must run through a **Spring-managed bean** so that the **@Transactional** interceptor takes effect. Calling the method via **this.updateContact(...)** within the same instance usually bypasses the transaction proxy. By default, Spring rolls back on **RuntimeException** or **Error**; for checked exceptions, consider **rollbackFor** according to business requirements. Catching and swallowing an exception inside the method can cause the transaction to still commit.

This is an example of the mechanism for a **single LDAP resource**; it does not assume that **@Transactional** is also coordinating a SQL database.

## 5. Important Limitation: Rollback Is Not Guaranteed

| Risk | Why Compensation May Fail | Practical Mitigation |
| --- | --- | --- |
| **Network loss / server unavailable** | The client cannot send the undo command, or does not know for sure whether the previous command was applied | Record an indeterminate outcome and recheck state once connectivity recovers |
| **Application killed / process crashes** | Compensation info tied to an in-process transaction is not a durable transaction log on the LDAP server | Use an out-of-transaction business/reconciliation record when post-restart recovery is required |
| **Two clients modify the same entry concurrently** | Spring's LDAP transaction provides no isolation; another value may have been written during rollback | Design concurrency control, reduce contention, and consider version policies or assertion controls if supported by the server |
| **Insufficient ACLs** | The account can perform partial edits but lacks permission to rename, delete, or re-modify | Verify permissions for both forward operations and compensating operations |
| **Schema, RDN, entries with children** | A temporary DN or rename command may be rejected by the server; objectClass/attribute constraints may apply | Test against the real schema, design temporary branches and subtree-handling procedures |
| **Data outside LDAP scope** | DB changes, messages, or HTTP calls are not covered by LDAP's undo mechanism | Use a cross-resource workflow with state tracking, retries, and business compensation |

You must not infer that because a method threw an exception, the directory has returned to its old state. If **rollback** also fails, the application must retain enough information for investigation and reconciliation. Similarly, Spring's **transaction committed** status only describes the client-side coordination lifecycle; it does not add server-side atomicity to LDAP.

### 5.1. Temporary DNs and Renaming Strategies

When **unbind** or **rebind** participates in a transaction, Spring needs to preserve the old entry under a temporary DN. **DefaultTempEntryRenamingStrategy** typically appends a suffix to the RDN component—for example, renaming **uid=linh,ou=people** to a temporary DN within the same branch. Some workflows, such as recursive/subtree deletion, require a strategy that moves entries to another branch, such as **DifferentSubtreeTempEntryRenamingStrategy**, and that temporary branch must already exist.

Choosing a strategy depends on the rename/move capabilities supported by the server, ACL policies, RDN rules, inter-entry references, and support for entries with children. Do not assume subtree renaming is always feasible on every directory. You need to test actual rollback scenarios, not just the happy path.

## 6. Should You Combine LDAP Transactions with JDBC or Other Services?

A common business requirement is both inserting into **employees** in a SQL database and creating an LDAP account. Using **@Transactional** with a **DataSourceTransactionManager** only protects JDBC changes; using it with **ContextSourceTransactionManager** only activates the LDAP compensating mechanism. **Two separate transaction managers do not form a distributed transaction**.

Some versions of Spring LDAP include **ContextSourceAndDataSourceTransactionManager** to coordinate logic across both sides. However, this class has been marked **@Deprecated** in the Javadoc of Spring LDAP 3.3.x versions; that combined approach itself does not use **XA/two-phase commit**, so split-commit states can still happen. You should not choose it as a solution to guarantee atomicity between SQL and LDAP.

For multi-system workflows, the business model can look like this:

~~~mermaid
flowchart TD
    A["DB saves employee creation request: PENDING"] --> B["Worker picks up request"]
    B --> C["Create/update LDAP entry"]
    C --> D{"LDAP succeeded?"}
    D -->|Yes| E["Reconcile DN and mark ACTIVE"]
    D -->|No or unknown| F["Mark RETRY / NEEDS_REVIEW"]
    F --> G["Retry after checking current state"]
    G --> C
~~~

This is an **illustrative design**, not an automatic feature of Spring LDAP. Depending on business needs, you can use a **transactional outbox** in the DB, retry jobs with backoff, idempotency keys, operation ID records, **PENDING/ACTIVE/FAILED** statuses, and periodic reconciliation jobs between the DB and LDAP.

For example, if an account creation request times out, do not immediately create another DN. First check whether the target DN exists and whether its attributes and objectClasses are correct, and only then decide to finalize, fix discrepancies, or flag for manual intervention. For steps that cannot be automatically undone (such as an email already sent or a third-party API already invoked), you must define separate business compensating actions.

## 7. Practicing Testing on an LDAP Directory

You need an independent test directory, such as OpenLDAP or an embedded LDAP server with an appropriate schema; before testing, you must have the root **dc=example,dc=org**, the **ou=people** branch, a test account with **uid=linh**, and valid read/write permissions. Differences in ACLs, schema, and server rename support can directly affect results.

### 7.1. Checking Before and After Rollback

1. Use **LdapTemplate.lookup** or an LDAP client to pre-read the **description** and **telephoneNumber** values of **uid=linh**; record the values and observation timestamp.
2. Call **updateContact("linh", ..., true)** **through the service bean**; expect an **IllegalStateException**.
3. Re-read the entry using an independent LDAP call outside any transaction. If rollback succeeded, both attributes match the previous state.
4. Call it again with **simulateFailure=false**; verify the new values exist after the method completes.
5. Deliberately disable the proxy or transaction manager configuration in a test, then compare: an exception after writing may leave the new values in the directory.

**Do not use plain Java `assert` as the primary testing mechanism**, because assertions can be disabled at runtime. Use JUnit and independent assertions instead; ensure proper setup/cleanup so each test case uses its own DN and does not touch real accounts.

### 7.2. Failure Testing Matrix

| Case | Trigger | Expected Result / What to Verify |
| --- | --- | --- |
| Normal commit | Both modifications succeed | Both attributes receive the new values |
| In-app rollback | Throw RuntimeException after both modifications | Spring attempts to undo back to the previous values; re-read to confirm |
| Create entry then fail | **bind** succeeds, next step fails | The newly created entry is **unbind**ed if rollback executes successfully |
| Delete then fail | **unbind** in transaction, then throw error | The temporarily moved entry is restored to its original DN if rollback succeeds |
| Wrong ACL | Account lacks rename or modify permission | Capture the real error from the directory; check whether any temporary entry was left behind |
| Connection failure | Interrupt connection mid-processing | Do not assume rollback succeeded; check actual state and reconciliation mechanism |
| Two clients writing simultaneously | Concurrent update on the same entry | Do not expect isolation; analyze conflicts and final value |
| Coordinating SQL and LDAP | DB commit succeeds, LDAP times out | State divergence is possible; confirm retry/reconciliation handles it |

You should include tests for **DNs with special characters**, although the example uses **LdapNameBuilder** to assemble RDNs safely; any search criteria from user input must use **LdapQueryBuilder/Filter** to escape values. Rollback does not fix LDAP injection vulnerabilities or application authorization bugs. The LDAP account must have the minimum necessary permissions, and **LDAPS/StartTLS** connections must verify server certificates.

## 8. Common Misconceptions

**"Just adding @Transactional makes LDAP roll back"**: insufficient. You must select the right **ContextSourceTransactionManager**, use **TransactionAwareContextSourceProxy** with **LdapTemplate**, and invoke through the transaction proxy. LDAP commands outside this path may not be tracked.

**"Rollback always restores the exact state"**: false. The client must execute additional LDAP commands; connection loss, concurrent updates, ACLs, and server policies can cause undo operations to fail.

**"Deleting an entry and rolling back just needs re-binding"**: unreliable; some LDAP attributes are unreadable or server-managed. Spring uses temporary DNs for operations like **unbind/rebind** to protect the original entry.

**"A single @Transactional covers SQL, LDAP, and REST"**: false. Selecting a transaction manager only defines the scope controlled by that manager. When business logic requires consistency across multiple resources, separate orchestration and reconciliation mechanisms are needed.

**"Repositories and LdapTemplate behave like JDBC transactions"**: Spring Data LDAP repositories help with entry mapping and querying; transaction support still depends on Spring LDAP configuration and operations going through the proper proxy layer.

## 9. Summary and Self-Study Questions

Client-side compensating transactions in Spring LDAP are a **best-effort recovery mechanism executed by the application**. The framework records information before LDAP operations and sends compensating operations if a rollback is requested. **ContextSourceTransactionManager** provides integration with Spring transactions; **TransactionAwareContextSourceProxy** ensures LDAP-modifying operations are recorded. This mechanism is useful when a service performs multiple consecutive LDAP changes, but it does not replace ACID transactions, cannot protect against all network or concurrency failures, and does not automatically resolve consistency with SQL or other services.

Try answering these yourself:

1. If **bind** succeeds and then **modifyAttributes** fails, what LDAP operation can Spring use to compensate? What conditions would cause that operation to fail as well?
2. Why does Spring not simply read all attributes and then **re-bind** after deleting an entry?
3. Does **@Transactional(transactionManager="ldapTxManager")** automatically roll back a JDBC transaction? Why or why not?
4. If the client loses network connectivity after the server has processed one step, what must the system do to determine the final state?
5. When deleting an entire subtree, which temporary DN strategy and directory constraints must be checked?

### References

- [Spring LDAP Reference — Transaction Support](https://docs.spring.io/spring-ldap/docs/3.1.4/reference/) (chapter **12**, covering configuration, JDBC integration, and explanations of compensating operations).
- [ContextSourceTransactionManager — Spring LDAP Javadoc](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html).
- [TransactionAwareContextSourceProxy — Spring LDAP Javadoc](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/TransactionAwareContextSourceProxy.html).
