# Rollback When Multiple Changes Occur in the Same Workflow

In **Spring LDAP**, a business workflow often involves multiple related changes: creating an account, updating user attributes, adding the account to a group, writing audit history, or synchronizing data to another system. If one step fails, the application must determine **which changes were applied** and **how to bring the system back to a consistent state**.

This topic must be understood differently from a database transaction. An LDAP `Modify` command on one entry is atomic within that single request, whereas multiple `bind`, `modifyAttributes`, `rename`, or `unbind` commands do not automatically form an ACID transaction. Spring LDAP provides **compensating transactions** to attempt to undo a sequence of LDAP operations when an error occurs; whether the undo succeeds depends on server state and connectivity at rollback time.

This lesson covers each level of guarantee, how to configure `LdapTemplate` with `ContextSourceTransactionManager`, error handling, Java examples, and recovery strategies when a workflow spans both LDAP and a database.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Determine what state an error mid-way through a multi-step workflow leaves behind in LDAP.
2. Explain the atomicity of a single `Modify` request versus rollback across multiple requests.
3. Configure Spring LDAP so write commands are recorded and compensated within the same logical transaction.
4. Trigger rollback at the right time with `@Transactional`, while understanding the impact of exception types and catching errors.
5. Build retry, compensation, idempotency, and reconciliation strategies when rollback does not complete.
6. Test actual directory state after failures instead of checking only for exceptions.

## 2. Scenario: Creating an Account and Granting Group Permissions

An employee administration system needs to perform three steps:

1. Create entry `uid=mai,ou=people,dc=example,dc=org`.
2. Write the `telephoneNumber` and `displayName` attributes for Mai.
3. Add Mai's DN to the `member` attribute of the group `cn=editors,ou=groups,dc=example,dc=org`.

Suppose steps 1 and 2 succeed, but step 3 is rejected because the service account lacks group write permissions. Without a recovery mechanism, LDAP will contain user Mai with the new profile, yet Mai **does not belong to the editors group**. A poorly designed retry might try to create an entry that already exists and fail on the very first step.

```mermaid
flowchart TD
    A["Start account creation"] --> B["Add: create user Mai"]
    B -->|Success| C["Modify: update profile"]
    C -->|Success| D["Modify: add Mai to editors"]
    D -->|Success| E["Workflow complete"]
    D -->|Error| F{"Compensating rollback available?"}
    F -->|No| G["User/profile changed; group not updated"]
    F -->|Yes| H["Attempt to restore profile and delete new user"]
    H -->|Compensation succeeds| I["Return to pre-workflow state"]
    H -->|Compensation fails| J["Partial state; reconciliation needed"]
```

From here, three separate questions must be answered: **what scope is handled atomically**, **how to perform reverse operations**, and **what to do if the reverse operations also fail**.

## 3. Distinguishing Three Rollback Levels

| Scope | Mechanism | On Error |
|---|---|---|
| Multiple changes in **one** LDAP `Modify` request on **one entry** | LDAP server processes atomically per protocol | If the request is invalid, none of the changes in that request are applied |
| Multiple LDAP requests `Add`/`Modify`/`Delete`/`ModifyDN` | Spring LDAP can record operations and attempt **compensation** via a transaction-aware `ContextSource` | Already-succeeded commands may be visible on the server; rollback consists of reverse operations and can fail |
| A workflow writing **LDAP + SQL/JPA + external systems** | Each resource has its own commit mechanism | No automatic shared rollback; requires orchestration, compensation, retries, and reconciliation |

**Request-level atomicity example:** If both the phone number and display name of the same entry need updating, send two `ModificationItem`s in **one** `ldapTemplate.modifyAttributes(dn, changes)` call. If split into two calls, the first can succeed while the second fails.

```java
ModificationItem[] changes = {
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("telephoneNumber", "0900000000")),
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("displayName", "Mai Tran"))
};
ldapTemplate.modifyAttributes(userDn, changes);
```

This is **one LDAP ModifyRequest**, which is atomic at the entry level. If the application subsequently sends a command to modify a different group entry, that second command remains an independent operation. A `@Transactional` annotation does not automatically turn a sequence of LDAP requests into a server-side transaction.

Some servers may implement the **LDAP Transactions extension** per RFC 5805. This feature is **optional** and requires explicit server and client support; it differs from Spring LDAP's compensating mechanism.

## 4. How Does Spring LDAP Roll Back via Compensation?

Spring LDAP provides components such as `ContextSourceTransactionManager` and `TransactionAwareContextSourceProxy`. When properly configured, LDAP write commands routed through the transaction-aware context are tracked:

- Before the write operation: gather the DN/state or data needed to build the reverse operation.
- During execution: send the modification command to the LDAP server.
- On normal completion: finalize the logical transaction and any specific commit steps.
- On rollback: attempt to execute compensating operations to restore the initial state.

| Initial Command | Compensation Idea | Limitations |
|---|---|---|
| `bind` / Add entry | `unbind` the newly added entry | Requires connectivity and Delete permission |
| `modifyAttributes` | Restore old values via another Modify | Concurrent modifications may be overwritten |
| `rename` | Rename the DN back to its previous name/location | Old DN may have been claimed; requires Rename permission |
| `unbind` / Delete entry | Typically temporarily renames the entry; commit deletes the temporary entry, rollback renames it back | Requires a valid temporary DN and move/rename permissions |
| `rebind` | Keeps the old entry at a temporary location so there is a recovery path | Introduces intermediate state and extra operations |

The `unbind` case is noteworthy: merely reading attributes and recreating an entry after deletion may **fail to fully restore** data the client could not read. Therefore, Spring LDAP may use a temporary DN renaming strategy via `TempEntryRenamingStrategy`. The default strategy appends a suffix to the RDN to form a temporary name, which can cause DN collisions and make searches see the temporary entry while the transaction is active.

This is **not ACID rollback**. The LDAP server does not hold a shared transaction snapshot to revert to. When the network drops, ACLs change, or another client edits the entry, compensating operations can fail or even leave unexpected state. Spring LDAP also does not automatically provide isolation between clients.

## 5. Configuring Spring LDAP to Enable Rollback Across Multiple Operations

For changes via `LdapTemplate` or APIs sharing the same context to be tracked, three components must be wired properly:

1. The target `LdapContextSource` holding the server address, base DN, and bind credentials.
2. `TransactionAwareContextSourceProxy` wrapping the target context, passed into the LDAP client.
3. `ContextSourceTransactionManager` receiving the **target context**, specified as the transaction manager for the service.

Example using Spring LDAP **4.1+** constructor initialization `ContextSourceTransactionManager(ContextSource)`:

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
public class LdapTransactionConfig {

    @Bean("ldapTargetContextSource")
    public LdapContextSource ldapTargetContextSource(Environment env) {
        LdapContextSource target = new LdapContextSource();
        target.setUrl(env.getRequiredProperty("directory.url"));
        target.setBase("dc=example,dc=org");
        target.setUserDn(env.getRequiredProperty("directory.bind-dn"));
        target.setPassword(env.getRequiredProperty("directory.password"));
        return target;
    }

    @Bean("ldapTransactionAwareContextSource")
    public ContextSource ldapTransactionAwareContextSource(
            @Qualifier("ldapTargetContextSource") ContextSource target) {
        return new TransactionAwareContextSourceProxy(target);
    }

    @Bean
    public LdapTemplate ldapTemplate(
            @Qualifier("ldapTransactionAwareContextSource") ContextSource aware) {
        return new LdapTemplate(aware);
    }

    @Bean("ldapTransactionManager")
    public ContextSourceTransactionManager ldapTransactionManager(
            @Qualifier("ldapTargetContextSource") ContextSource target) {
        return new ContextSourceTransactionManager(target);
    }
}
```

Suggested configuration properties:

```properties
directory.url=ldaps://ldap.example.org:636
directory.bind-dn=cn=app-writer,ou=service-accounts,dc=example,dc=org
# directory.password is supplied from a secret manager or appropriate secret source
```

**Points not to confuse:**

- `LdapTemplate` must use the **transaction-aware proxy**, whereas `ContextSourceTransactionManager` receives the **target ContextSource**.
- When an application also has `DataSourceTransactionManager` or `JpaTransactionManager`, you must specify `transactionManager = "ldapTransactionManager"` to avoid selecting the wrong one.
- If using `LdapClient`, ODM, or repositories, verify whether their underlying operations actually go through the wrapped context; being in the same service does not prove transaction participation.
- For Spring LDAP prior to 4.1, check your project version's API; the constructor accepting `ContextSource` may not exist yet, and setter-based configuration is used in older versions.
- When `base = "dc=example,dc=org"` is configured, DNs passed into `LdapTemplate` are **relative DNs** to the base; `member` values typically store **full DNs** according to the server's schema.

## 6. Complete Example: Creating a User, Modifying a Group, and Intentionally Triggering an Error

The example below illustrates **two LDAP write commands on two different entries**. To observe rollback, the example includes a `failAfterWrites` parameter for **testing purposes**, not as a production API design rule. Assume the `ou=people` and `ou=groups` branches and the `cn=editors` group already exist, and the group schema uses the `member` attribute.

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
public class AccountProvisioningService {

    private final LdapTemplate ldapTemplate;

    public AccountProvisioningService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Transactional(transactionManager = "ldapTransactionManager")
    public void createAccountAndGrantGroup(
            String uid, String fullName, String surname,
            boolean failAfterWrites) {

        Name userDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        // member is a full DN value, not relative to base.
        Name absoluteUserDn =
                LdapNameBuilder.newInstance("dc=example,dc=org")
                        .add("ou", "people")
                        .add("uid", uid)
                        .build();

        Name groupDn = LdapNameBuilder.newInstance("ou=groups")
                .add("cn", "editors")
                .build();

        Attributes attrs = new BasicAttributes(true);
        BasicAttribute objectClasses = new BasicAttribute("objectClass");
        objectClasses.add("top");
        objectClasses.add("person");
        objectClasses.add("organizationalPerson");
        objectClasses.add("inetOrgPerson");
        attrs.put(objectClasses);
        attrs.put("uid", uid);
        attrs.put("cn", fullName);
        attrs.put("sn", surname);

        // Step 1: add the new user.
        ldapTemplate.bind(userDn, null, attrs);

        // Step 2: add the user to the editors group.
        ModificationItem memberChange = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", absoluteUserDn.toString()));
        ldapTemplate.modifyAttributes(
                groupDn, new ModificationItem[] { memberChange });

        // Step 3: used only in error tests after the two writes.
        if (failAfterWrites) {
            throw new IllegalStateException(
                    "Forced failure after LDAP writes");
        }
    }
}
```

### Running Both Branches

**Success branch:**

```java
service.createAccountAndGrantGroup(
    "mai", "Mai Tran", "Tran", false);
```

When the method returns normally, re-read LDAP to confirm Mai's entry exists and the `editors` group contains Mai's DN.

**Failure branch after both write commands succeed:**

```java
service.createAccountAndGrantGroup(
    "mai-test", "Mai Test", "Test", true);
```

Because `IllegalStateException` is a `RuntimeException`, the `@Transactional` interceptor triggers rollback by default. If the compensating mechanism succeeds, Spring LDAP will attempt to **remove the newly added DN from the group** and then **delete entry `mai-test`**. However, that is a **conditional expected outcome**, not an absolute recovery guarantee: you must re-read LDAP to verify.

Prerequisites for observing accurate behavior:

- The service method is called **through the Spring transactional proxy** (typically from another Spring bean), not internally via `this.createAccountAndGrantGroup(...)`.
- The correct `LdapTemplate` backed by `TransactionAwareContextSourceProxy` is injected.
- The service account has permissions to add, modify, and undo; entries are not modified by another actor while running.
- The DN `mai-test` does not yet exist, and the group's `member` attribute does not already contain that DN.
- Object class, DN, and ACL rules match the server; the example will not fit every schema verbatim.

### State Sequence on Successful Rollback

| Point in Time | User `mai-test` | Editors Group |
|---|---|---|
| Before running | Does not exist | Does not contain `mai-test`'s DN |
| After Add succeeds | Exists | Does not contain DN |
| After group Modify | Exists | Contains DN |
| Exception triggers rollback | Compensation in progress | Compensation in progress |
| After compensation finishes | User no longer exists | DN removed |

The table describes **a successful test scenario**. During network failures or concurrent conflicts, the final state may differ.

## 7. Controlling `@Transactional` Rollback

### 7.1. Which Exceptions Trigger Rollback?

By default, Spring's transaction interceptor rolls back when a `RuntimeException` or `Error` escapes the method. For checked exceptions, verify configuration: by default they typically do **not** trigger rollback unless an additional rule is specified.

```java
@Transactional(
    transactionManager = "ldapTransactionManager",
    rollbackFor = Exception.class
)
public void changeDirectoryData() throws Exception {
    // Multiple LDAP operations via transaction-aware ContextSource.
}
```

You must distinguish errors occurring **before a write step**, **after a write step**, and **during rollback itself**. The same service-layer exception is not enough to conclude the final state.

### 7.2. Swallowing Exceptions Can Cause the Transaction to Complete Normally

```java
@Transactional(transactionManager = "ldapTransactionManager")
public void riskyUpdate() {
    ldapTemplate.modifyAttributes(firstDn, firstChanges);

    try {
        ldapTemplate.modifyAttributes(secondDn, secondChanges);
    } catch (RuntimeException ex) {
        logger.warn("Failed to modify second entry", ex);
        // Not rethrown: the interceptor may treat the method as successful.
    }
}
```

When a service catches the error and returns normally, `@Transactional` may follow the commit branch. To trigger rollback when needed, rethrow the exception or explicitly mark the current transaction rollback-only if you understand how the transaction manager in use works.

### 7.3. Self-Invocation and Thread Changes

In standard AOP proxy mode, `this.methodWithTransactional()` bypasses the proxy so the annotation may not be applied. Operations running on another thread (such as `@Async` or an executor) do not automatically inherit the transaction bound to the calling thread.

Therefore, place the transaction boundary on a Spring service called through a proxy. When programmatic control is required, you can use `TransactionTemplate` with the appropriate `ldapTransactionManager` and explicitly design thread boundaries.

### 7.4. Normal Completion Does Not Prove Everyone Is Synchronized

In the compensating model, changes may already have been sent to LDAP **before the method returns**. Other clients could already have observed intermediate state. In addition, replication between LDAP servers can lag. Do not equate "the transaction committed" with assuming all replicas immediately reflect the new state.

## 8. When Rollback Fails, What Should the System Do?

Suppose after adding a user, the service loses network connectivity before or during rollback. The Add operation may have been accepted by the server while the compensating Delete command never reached it. If the application restarts, in-memory compensation state from before is no longer available to finish.

**Therefore, rollback must be paired with business-level recovery.** A practical design typically includes:

1. **Explicit business states:** `PENDING`, `APPLIED`, `COMPENSATING`, `FAILED`, or `NEEDS_REVIEW` stored in a suitably durable store.
2. **Idempotency:** each retry recognizes existing users/operations and checks state rather than blindly running Add; use a stable business key, such as `employeeId`.
3. **Read-after-write:** on timeout or ambiguous errors, query LDAP to verify whether the previous command actually took effect.
4. **Bounded retries:** use backoff and distinguish transient errors from non-recoverable ones. Schema/ACL errors require fixing configuration or permissions; retrying endlessly will not help.
5. **Conditional compensation:** execute reverse operations only after verifying the entry still belongs to the workflow; avoid accidentally deleting data created by another actor.
6. **Reconciliation and alerting:** detect users missing expected groups, orphaned memberships, temporary DNs, or state drift between LDAP and the source system.
7. **Audit trail:** record correlation ID, DN, operation type, error code, and undo status; never store passwords or secret data.

### Post-Failure Decision Table

| Situation | Risk | Action |
|---|---|---|
| Second LDAP command rejected, step-1 rollback succeeds | Workflow incomplete, but state was restored | Return a meaningful error, fix root cause, and rerun |
| Second LDAP command fails, step-1 compensation also fails | Leftover entry or membership | Mark `NEEDS_REVIEW`; re-read and resolve based on actual state |
| Server applied write, client timed out before response | Unclear whether command succeeded | Query to verify before retrying to avoid duplicates or overwrites |
| Another client modified entry before compensation | Reverse operation could overwrite newer data | Compare version/state; use assertion controls if supported by server/client |
| Connection lost, service restarted | In-memory compensation details unreliable | Rely on durable business state and reconciliation jobs |
| Delete/rename using temporary DN lacks permission | Incomplete rollback | Verify ACLs for both forward and reverse steps, handle temporary DNs |

### Simple Idempotency Rules

When updating an attribute to a desired state, `REPLACE_ATTRIBUTE` with a **deterministic target value** is usually preferable to blindly running `ADD_ATTRIBUTE`. For membership, read the data first to check whether the DN is already in the group; if it is, adding it again may produce a duplicate-value error.

However, **read-then-write does not prevent race conditions on its own**: two clients can read the same state before writing. If concurrent overwrites must be prevented, consider assertion/conditional update mechanisms actually supported by your LDAP server and client.

## 9. A Workflow Writing Both LDAP and a Database

A single Java method can update two resources:

```java
@Transactional(transactionManager = "databaseTransactionManager")
public void onboardEmployee(Employee employee) {
    employeeRepository.save(employee);              // SQL
    ldapTemplate.bind(employeeDn, null, attributes); // LDAP
}
```

The annotation here controls the transaction of **databaseTransactionManager**; it does not make LDAP join the SQL commit/rollback. If the LDAP command succeeds but the final SQL commit fails, LDAP can still retain the user. Selecting `ldapTransactionManager` does not automatically enroll JDBC into an LDAP transaction either.

Some Spring LDAP versions previously offered ways to coordinate JDBC and LDAP in a logical transaction, but **they do not provide XA/atomic commit** across the two systems and include deprecated APIs. You must not interpret "sharing one `@Transactional`" as providing guaranteed distributed rollback.

### Transactional Outbox Pattern

When the database is the **primary source of truth** and LDAP serves synchronized account information:

```mermaid
flowchart LR
    A["Application"] --> B["SQL transaction"]
    B --> C["Save employee + outbox event"]
    C --> D["Commit SQL"]
    D --> E["Worker reads outbox"]
    E --> F["Write to LDAP"]
    F -->|Success| G["Mark event processed"]
    F -->|Transient error| H["Retry / backoff"]
    H --> E
    F -->|Persistent error| I["Alert and reconcile"]
```

The advantage is that primary data changes and the sync event are written **within the same SQL transaction**. A worker retries the event on transient LDAP errors and can track status until synchronization completes.

Consequence: LDAP and the database may differ for a period (**eventual consistency**). For permission-granting workflows, define safe behavior: do not report permissions granted until LDAP membership is confirmed; do not enable access before required steps finish.

If LDAP is the primary source of truth, reverse the orchestration direction and handle it accordingly, rather than applying an SQL outbox out of habit.

## 10. Testing Rollback Against Real LDAP or an Integration Environment

Testing with a mocked `LdapTemplate` only proves Java method call counts. To prove the system actually restores state, use a test LDAP server (such as ApacheDS or UnboundID In-Memory Directory Server) with the proper schema and permissions, then re-read entries after failures.

### Minimum Test Suite

| Case | Setup / Trigger | Post-Call Verification |
|---|---|---|
| 1. Success | User does not exist; group allows adding `member` | User exists, group contains user's DN |
| 2. Error after Add | Create user then intentionally throw `RuntimeException` | After successful compensation, user does not exist |
| 3. Error after group Modify | Both Add and Modify succeed, then throw exception | After successful compensation, user does not exist and member is gone |
| 4. Without transaction-aware proxy | Test in a dedicated config with client using target source directly | Observe changes persisting despite the exception |
| 5. Swallowed exception | Catch error and return normally | Do not assume rollback; re-read state |
| 6. Checked exception | Throw checked exception, test with/without `rollbackFor` | Compare differences in rollback rules |
| 7. Connection loss during undo | Simulate LDAP unavailability during rollback | Identify leftover state and reconciliation job |
| 8. Concurrent conflict | Another client modifies membership while workflow runs | Check whether data is overwritten or inconsistent |

General steps for each case:

1. Create uniquely named test data and verify initial state.
2. Call the service from **another Spring bean** so `@Transactional` applies through the proxy.
3. Inject an error at a predetermined point after confirming prior steps finished.
4. Re-read the user and group via an independent LDAP context to observe server-stored data.
5. Record the original exception and, if any, exceptions raised during rollback.
6. Compare actual state with expected state; clean up test data only after recording results.

**Evaluation criteria:** A passing rollback test under normal conditions is necessary, but **does not prove** the application will recover under network failures, server outages, missing ACLs, or concurrent modifications.

### Integration Test Skeleton Example

```java
// Illustrative code: requires Spring test, LDAP server, and seed data setup.
@Test
void restoresBothEntriesWhenPostCheckFails() {
    String uid = "rollback-test-001";

    assertThrows(
            IllegalStateException.class,
            () -> provisioningService.createAccountAndGrantGroup(
                    uid, "Rollback Test", "Test", true));

    // Re-read using an independent LDAP client after the throwing call.
    // assertFalse(directoryProbe.userExists(uid));
    // assertFalse(directoryProbe.groupHasMember("editors", fullDn(uid)));
}
```

The two verification calls are commented out because lookup mechanics depend on DN structure, schema, and test utilities. When implementing, **you must turn them into real assertions**, not just check `assertThrows`.

## 11. Common Design Mistakes

**"With `@Transactional`, all LDAP steps can roll back."** False. You must select the right transaction manager, route through `TransactionAwareContextSourceProxy`, and accept compensation limits.

**"If rollback reports no error, every replica and integrated system is synchronized."** False. You must re-read state on the appropriate endpoint and understand replication behavior.

**"You can retry from the beginning as many times as needed."** Dangerous if retries create duplicate entries, repeat membership additions, or delete existing data by mistake. Idempotency and state checks are required.

**"Spring can undo emails, external API calls, and SQL data together."** False. Each system has its own protocol and commit boundary; external side effects require compensation flows or eventual consistency.

**"LDAP rollback has database-like isolation."** False. Other clients can still read or write entries while a compensating transaction is running.

## 12. Pre-Deployment Design Checklist

- [ ] Listed all LDAP, SQL, and external system write steps in the workflow.
- [ ] Grouped same-entry changes into a single `ModifyRequest` where appropriate.
- [ ] Routed `LdapTemplate`/`LdapClient`/ODM through a transaction-aware context if relying on Spring LDAP compensation.
- [ ] `@Transactional` selects the right manager, is invoked through a Spring proxy, and defines appropriate rollback rules.
- [ ] Service account has least privilege yet sufficient permissions for both forward and compensating actions; connection uses server-verified TLS.
- [ ] Defined retry, idempotency, reconciliation, and `NEEDS_REVIEW` state handling policies.
- [ ] Considered concurrency, temporary renames, and schema/ACL limitations.
- [ ] If SQL/JPA is used, defined the authoritative source of truth and synchronization approach instead of assuming cross-system atomic commits.
- [ ] Integration tests re-read both entries and memberships after failures, including cases where rollback fails to complete.

## 13. Hands-On Exercise

Build an **employee onboarding and editors group access provisioning** feature on a test LDAP server:

1. Write a service using `LdapTemplate` and `@Transactional(transactionManager = "ldapTransactionManager")`.
2. Create a user, update several profile attributes with **one** `Modify` command, and then update `member` in the group.
3. Trigger failures sequentially at three points: right after Add, after profile Modify, and after group Modify.
4. Inspect the user entry, profile attributes, and membership after each case; explain which compensating operations are required.
5. Try removing `TransactionAwareContextSourceProxy` in a test configuration and compare the results.
6. Design a reconciliation mechanism when a user already exists without membership or when the compensating step loses connectivity.

**Analysis question:** If granting access to the `editors` group is mandatory before a user is allowed to sign in, how would you represent an account's "not ready" state to enforce safe access control even when LDAP or the database fails midway?

## References

- [Spring LDAP Reference — Transaction Support](https://docs.spring.io/spring-ldap/docs/3.1.4/reference/#transaction-support): mechanism, configuration, and phases of compensating operations.
- [ContextSourceTransactionManager API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html): client-side transactions, target `ContextSource` and proxy requirements.
- [TransactionAwareContextSourceProxy API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/transaction/compensating/manager/TransactionAwareContextSourceProxy.html): tracking changes and corresponding rollback operations.
- [DefaultTempEntryRenamingStrategy API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/transaction/compensating/support/DefaultTempEntryRenamingStrategy.html): rules for generating temporary DNs.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511) and [RFC 5805 — LDAP Transactions](https://www.rfc-editor.org/rfc/rfc5805): LDAP operations and optional transaction extension.
