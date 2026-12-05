# Compensating Transactions When the Server Does Not Support Full Rollback

In an application using **Spring LDAP**, a "create employee and grant permissions" workflow can involve multiple LDAP requests: adding a user entry, updating attributes, and adding the user's DN to a group. When the last step fails, we want to undo the steps that succeeded. However, most standard LDAP usage **does not provide an ACID transaction spanning multiple requests** like a database's `BEGIN–COMMIT–ROLLBACK`.

A **compensating transaction** is the practical approach when the server cannot roll back an entire sequence of changes: the application records the executed operations and **sends reverse operations** when the workflow must be canceled. Spring LDAP includes a client-side compensating transaction mechanism; for workflows spanning multiple systems, applications typically also need a persistent state log, retries, and reconciliation.

This lesson belongs to the **Transaction** chapter of the **SPRING_LDAP** module. The examples use `LdapTemplate`, but the principles regarding LDAP semantics, DNs, schemas, access permissions, TLS, and error handling also apply when working via `LdapClient` or ODM.

## 1. Learning Objectives

After completing this lesson, you will be able to:

- Explain why LDAP can apply a single `Modify` command atomically yet does not atomically roll back a sequence of operations across multiple entries.
- Describe the lifecycle of a compensating transaction: **record pre-change state → execute → compensate → verify**.
- Analyze the strengths and limitations of `ContextSourceTransactionManager` and `TransactionAwareContextSourceProxy` in Spring LDAP.
- Design compensating operations corresponding to `bind`, `modifyAttributes`, `rename`, and `unbind`.
- Handle scenarios where reverse operations fail, an LDAP request times out with an unknown result, or another client modifies the same entry.
- Design integration tests and data recovery workflows when a system uses both LDAP and a database.

## 2. Why Is Compensation Needed?

Consider an employee account provisioning workflow:

1. **Add**: create entry `uid=lan,ou=people,dc=example,dc=org`.
2. **Modify**: set the `displayName` attribute for Lan.
3. **Modify**: add Lan's DN to the `member` attribute of `cn=editors,ou=groups,dc=example,dc=org`.
4. **SQL**: record the permission grant status in the business database.

If step 3 or 4 fails after the earlier steps succeed, LDAP and the database can end up in an inconsistent state. For example, the account was created without group permissions; or LDAP was fully updated while the final SQL step rolled back.

At the protocol level, `Add`, `Modify`, `Delete`, and `ModifyDN` commands are typically separate requests. **A single `Modify` request changing multiple attributes on the same entry is atomic under RFC 4511**; that does not mean multiple consecutive requests are also atomic. One LDAP connection, one Java method, or one HTTP request does not turn these commands into a server-side transaction.

Some LDAP servers support the **LDAP Transactions extension** (RFC 5805) or proprietary mechanisms, but this is an optional capability: you must verify support from both the server and client. Do not assume Spring LDAP enables that extension automatically.

### Example of Intermediate State

| Point in Time | User Entry | Name Attribute | Editors Group | SQL |
|---|---|---|---|---|
| Initial | Absent | — | No DN | Not written |
| After step 1 | Present | Initial value | No DN | Not written |
| After step 2 | Present | Updated | No DN | Not written |
| Step 3 error | Present | Updated | No DN | Not written |

Without compensation, an error at step 3 does not automatically delete the created entry or restore the attribute modified in step 2. If step 1 is blindly retried, LDAP may report that the entry already exists.

## 3. How Does a Compensating Transaction Work?

A compensating transaction does not make the server "turn back time." It executes **a new sequence of actions**, usually in reverse order of the earlier changes.

```mermaid
flowchart TD
    A["Record pre-change state"] --> B["Add: create user"]
    B --> C["Modify: update profile"]
    C --> D["Modify: add to group"]
    D -->|Success| E["Complete workflow"]
    D -->|Error| F["Start compensation"]
    F --> G["Attempt to undo profile Modify"]
    G --> H["Attempt to Delete newly created user"]
    H --> I{"Re-read LDAP"}
    I -->|Matches prior state| J["Recovered"]
    I -->|Still divergent| K["Mark for reconciliation"]
```

In the example above, because adding the member to the group **failed**, there is no confirmed group change to undo. If adding to the group succeeded and the subsequent **SQL** step failed, the LDAP compensation path needs to start by **removing the membership from the group**, then restoring the profile, and handling the user entry according to business policy.

A compensating transaction must be able to answer:

- **What changed?** Store the DN, operation type, before/after values, and business operation ID.
- **Which reverse operation is valid?** Restore old values, delete the newly created entry, rename back to the old DN, or revoke membership.
- **Who owns the change?** Do not delete pre-existing entries or data legitimately updated by another actor.
- **When is success confirmed?** After verifying the actual state in LDAP, not merely when a Java method returns.
- **What if compensation also fails?** There must be reconcilable state, safe retries, and a manual resolution path.

## 4. Mapping LDAP Operations to Compensating Actions

| Forward Operation | Data to Record Before/After | Typical Compensation | Risks |
|---|---|---|---|
| `bind` / Add entry | DN, whether entry existed beforehand, business trace | `unbind` / Delete **the entry created by this workflow** | Entry may have been modified or gained children after Add |
| `modifyAttributes` | Attribute values prior to write | Modify again to restore old values | Another client may update the same attribute in the meantime |
| `rename` / ModifyDN | Old DN and new DN | Rename back to the original DN | Old DN may be taken, ACL changed, or child operations occurred |
| `unbind` / Delete | Old entry and safe recovery method | When possible, preserve entry via temporary rename then revert | Permanent deletion may fail to restore unreadable attributes |
| `rebind` | Old entry, new entry, and pre-write state | Restore old entry; remove replacement entry | Risk of data loss or naming conflicts |
| Add DN to group via `member` | Full DN, whether group initially contained the DN | Remove only the value just added | Could revoke permissions legitimately changed by another process |

**Never reverse an operation without verifying change ownership.** For example, if the user already existed beforehand, a "Delete user to roll back" action would delete data outside the workflow's scope. Similarly, if the membership already existed before running, do not remove that membership when another step fails.

### 4.1. Restoring `Modify` Is Not Just Sending `DELETE_ATTRIBUTE`

Suppose `telephoneNumber` was previously `0900000000` and was changed to `0911111111`. If compensation deletes `telephoneNumber` entirely, the entry still differs from its original state. The proper reverse operation must **restore the previous value**, or delete the attribute only when the attribute truly did not exist beforehand.

For multi-valued attributes like `member`, track **which value** was added or removed. Overwriting the whole list with an old snapshot could clobber concurrent group changes. Prefer per-value modifications and consider assertion controls when the server/client supports conditional updates.

### 4.2. Why Is `Delete` Harder to Compensate Than `Add`?

An LDAP entry may contain attributes unreadable by the application account, operational attributes, or data subject to schemas and ACLs. After a `Delete` succeeds, recreating the entry from previously read data may **not fully restore** everything.

Spring LDAP's compensating transaction mechanism for `unbind`/`rebind` can **rename the entry to a temporary DN** during preparation and delete/finalize when the logical transaction finishes. On rollback, it attempts to rename the entry back to its original DN. `TempEntryRenamingStrategy` and rename permissions are details you must test, especially if the entry has children or the temporary DN is invalid under current schemas/ACLs.

## 5. At What Layer Does Spring LDAP Support Compensation?

Spring LDAP provides a **client-side compensating transaction** mechanism, primarily through:

- `ContextSourceTransactionManager`: manages Spring's logical transaction boundary.
- `TransactionAwareContextSourceProxy`: wraps the LDAP connection source to track operations needing compensation.
- `LdapTemplate`: provides LDAP calls; to participate in compensation, the template must be built with the wrapped context.
- `@Transactional`: opens/closes the transaction management boundary when the method is properly invoked through a Spring AOP proxy.

This mechanism **differs** from native server-side ACID transactions:

| Characteristic | Spring LDAP Compensating Transaction | Database ACID Transaction |
|---|---|---|
| Where coordinated | Client / Spring application | Database engine |
| Undo method | Send **reverse operations** to LDAP | Roll back changes inside the transaction engine |
| Intermediate state | Visible to other clients | Depends on isolation level; typically isolated by the transaction engine |
| Risk on connection loss | Compensation may fail | Database manages transaction per engine semantics |
| Multiple systems | Does not auto-sync with JDBC/JPA | SQL transaction manages corresponding DB resources |
| Absolute recovery guarantee | **No** | Per ACID guarantees and DBMS configuration |

Merely placing `@Transactional` on a service **is not enough**. If the template uses the target `ContextSource` directly instead of the transaction-aware proxy, the manager may exist without tracking write operations.

## 6. Configuring Compensating Transactions in Spring LDAP

The Java example below separates the **target ContextSource** and the **wrapped ContextSource**. Assume the application uses a Spring LDAP version that supports the `ContextSourceTransactionManager(ContextSource)` constructor (such as Spring LDAP 4.1+); for other versions, check the API and use the corresponding setter configuration.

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
public class LdapCompensationConfig {

    @Bean("ldapTargetContextSource")
    public LdapContextSource ldapTargetContextSource(Environment env) {
        LdapContextSource target = new LdapContextSource();
        target.setUrl(env.getRequiredProperty("ldap.url"));
        target.setBase("dc=example,dc=org");
        target.setUserDn(env.getRequiredProperty("ldap.bind-dn"));
        target.setPassword(env.getRequiredProperty("ldap.bind-password"));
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
        // Manager uses the target ContextSource, template uses the proxy.
        return new ContextSourceTransactionManager(target);
    }
}
```

Illustrative environment configuration:

```properties
ldap.url=ldaps://ldap.example.org:636
ldap.bind-dn=cn=directory-writer,ou=services,dc=example,dc=org
# ldap.bind-password must come from a secret manager or secure configuration
```

Notes:

1. **The manager receives the target context**, while **the template receives the proxy**. Using the same `ContextSource` bean in both places does not establish the desired compensation path.
2. If the project also has `JpaTransactionManager`/`DataSourceTransactionManager`, specify `transactionManager = "ldapTransactionManager"` on the service.
3. If using `LdapClient` or ODM, verify that the client actually uses the transaction-aware `ContextSource` and that the corresponding operations are supported by the compensating mechanism; do not infer this from API names.
4. `LdapContextSource` already has base `dc=example,dc=org`: DN arguments to `LdapTemplate` are **relative DNs**; however, a group's `member` attribute typically takes **full DNs**.
5. Use LDAPS or StartTLS properly configured with certificate verification; apply least privilege while also accounting for **undo** permissions such as delete/rename. Do not put bind passwords into source code or logs.
6. When Spring Boot auto-configuration is present, confirm that the `LdapTemplate` bean actually injected is the one backed by the transaction-aware proxy.

## 7. Example: Creating a User, Assigning to a Group, and Rolling Back on Error

The following example assumes:

- The `ou=people` and `ou=groups` branches already exist.
- There is a group `cn=editors,ou=groups,dc=example,dc=org` using the `member` attribute.
- The schema allows `inetOrgPerson` entries, and the service account has permissions to Add/Delete entries and Modify the group.
- The test user does not yet exist, and its DN is not yet in the group's `member` attribute.
- The client uses the `LdapTemplate` configured above.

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
public class DirectoryOnboardingService {

    private final LdapTemplate ldapTemplate;

    public DirectoryOnboardingService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Transactional(transactionManager = "ldapTransactionManager")
    public void createAndGrantEditors(
            String uid, String displayName, String surname,
            boolean failAfterBothWrites) {

        Name userDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        Name userAbsoluteDn =
                LdapNameBuilder.newInstance("dc=example,dc=org")
                        .add("ou", "people")
                        .add("uid", uid)
                        .build();

        Name groupDn = LdapNameBuilder.newInstance("ou=groups")
                .add("cn", "editors")
                .build();

        Attributes attrs = new BasicAttributes(true);
        BasicAttribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);
        attrs.put("uid", uid);
        attrs.put("cn", displayName);
        attrs.put("sn", surname);

        // LDAP operation 1: add the user entry.
        ldapTemplate.bind(userDn, null, attrs);

        // LDAP operation 2: add the full DN to the group.
        ModificationItem groupUpdate = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", userAbsoluteDn.toString()));
        ldapTemplate.modifyAttributes(
                groupDn, new ModificationItem[] { groupUpdate });

        // Used only to simulate a failure during integration testing.
        if (failAfterBothWrites) {
            throw new IllegalStateException(
                    "Simulated failure after LDAP updates");
        }
    }
}
```

### Success Flow

Call the service through the Spring-managed proxy:

```java
onboardingService.createAndGrantEditors(
    "lan-test", "Lan Test", "Test", false);
```

After the method finishes, re-read LDAP to verify both the user and membership.

### Failure Flow After Both Operations Succeed

```java
onboardingService.createAndGrantEditors(
    "lan-rollback-test", "Lan Rollback", "Test", true);
```

A `RuntimeException` escapes the method, so by default Spring's transaction interceptor triggers rollback. The compensating transaction mechanism **attempts** to remove the newly added `member` value and delete the entry created by the workflow. Reverse operations run **after the initial write operations**, so there is no guarantee another LDAP client did not observe the intermediate state.

**What to verify:** After the exception, query LDAP again using an independent connection. If the user still exists or the membership remains, compensation did not complete; do not infer state solely from the Java exception.

### Limitations to Note in the Code Above

- This is an illustrative example of the mechanism. In production systems, a parameter like `failAfterBothWrites` should exist only in test code.
- The method must be called **through a Spring proxy**; internal calls like `this.createAndGrantEditors(...)` within the same bean typically prevent `@Transactional` from taking effect in proxy mode.
- `@Async`, executors, or new threads do not automatically inherit the transaction bound to the calling thread.
- Watch out for exceptions caught and swallowed inside the method: the interceptor may treat the method as completing successfully and skip rollback.
- `@Transactional(rollbackFor = Exception.class)` can be used when checked exceptions should also trigger rollback; by default `RuntimeException` and `Error` are the standard rollback cases.
- Compensation itself issues additional LDAP requests and can encounter permission, schema, connectivity, or concurrency errors.

## 8. When Should You Not Rely Only on Automatic Spring LDAP Compensation?

Compensating transactions in Spring LDAP fit **short, synchronous sequences using the same context**. For long-running workflows, multiple resources, or recovery after application crashes, add **business-level compensation**.

### Scenario 1: Server Accepts the Change, but Client Times Out

An LDAP operation may have been written successfully on the server while the response was lost in transit. If the client assumes the operation failed and resends `Add`, it may hit `entryAlreadyExists`. Likewise, resending `ADD_ATTRIBUTE` for an already-present `member` value can return a duplicate error.

**Solution:** use a correlation/operation ID, re-read the DN/attribute values to determine actual state before retrying, and then perform only the action needed to reach the desired state.

### Scenario 2: Compensation Fails Midway

Suppose adding the user and updating membership succeed, but an error occurs before the workflow finishes. During rollback, removing membership succeeds while deleting the user fails due to connection loss. As a result, **the user still exists without group membership**, even though Java code threw an exception.

**Solution:** persist a provisioning status such as `NEEDS_RECONCILIATION` in durable storage, re-read LDAP once connectivity returns, perform conditional compensation, and alert if retries exceed a threshold.

### Scenario 3: Another Client Modifies the Data Concurrently

While the application prepares to restore `displayName` to its old value, another actor may have written a valid new value. Blindly compensating with `REPLACE_ATTRIBUTE` would overwrite the newer edit.

**Solution:** use a version attribute/business identifier or LDAP assertion control if supported by both server and client. Before a reverse action, verify that the workflow still owns the change. If the state changed unexpectedly, switch to conflict resolution instead of blindly overwriting.

### Scenario 4: Workflow Has Operations Outside LDAP

For example, the same workflow writes to SQL, calls LDAP, and sends a notification email. An already-sent email cannot be "rolled back" like deleting an entry; an SQL rollback does not automatically restore LDAP either. Design compensation suited to each system's side effects: disable accounts, revoke permissions, send corrective notices, update reconciliation status, and emit a "completed" event only once mandatory steps are confirmed.

## 9. Designing a Compensating Workflow with Durable State

A **Saga / compensating workflow** design is helpful if a business flow spans multiple steps and must survive application restarts. This is an **application architecture pattern**, not a built-in LDAP transaction protocol.

### 9.1. Recording Each Step

A durably stored state table or journal might include these fields:

| Field | Role |
|---|---|
| `operation_id` | Unique identifier for one workflow execution |
| `employee_id` | Stable business key; avoids relying on a DN that might be renamed |
| `step` | `CREATE_USER`, `UPDATE_PROFILE`, `ADD_GROUP_MEMBER` |
| `target_dn` | Target entry of the operation |
| `before_state` | Minimal data needed to undo, stored per security policy |
| `desired_state` | Target state to achieve |
| `step_status` | `INTENDED`, `APPLIED`, `COMPENSATING`, `COMPENSATED`, `UNKNOWN`, `FAILED` |
| `retry_count` | Number of execution/undo attempts |
| `last_error` | Error code and description with secrets stripped |

**Subtle point:** writing to a database journal and executing an LDAP operation do not share an atomic commit. If `APPLIED` is written before server confirmation, the journal can be wrong. If the server accepted the change but the response was lost, the journal alone cannot conclude failure. Therefore, record **intent** before sending, then update the outcome upon response; for ambiguous outcomes, transition to `UNKNOWN` and **re-read LDAP** to decide.

### 9.2. Business-Level Compensation Sequence

```mermaid
flowchart TD
    A["Save operation_id and step INTENDED"] --> B["Send LDAP request"]
    B --> C{"Clear confirmation?"}
    C -->|Success| D["Record APPLIED, move to next step"]
    C -->|Confirmed failure| E["Start compensation"]
    C -->|Timeout / lost response| F["Record UNKNOWN, check state on LDAP"]
    F -->|Already applied| D
    F -->|Not applied| E
    F -->|Indeterminate| G["Retry read / NEEDS_REVIEW"]
    D --> H{"All mandatory steps done?"}
    H -->|Yes| I["Record COMPLETED"]
    H -->|No| B
    E --> J["Run reverse steps in appropriate order"]
    J --> K{"Verify state?"}
    K -->|Verified| L["Record COMPENSATED"]
    K -->|Not verified| G
```

**Do not reverse order mechanically** if data has dependencies or was modified externally. When provisioning a user and membership, you typically revoke the membership value **added by the workflow** before deciding whether to delete the user. If the account has already been legitimately used by another application, disabling/locking the account and handling it manually can be safer than deleting it.

### 9.3. Idempotency and Safety Conditions

An idempotent step can be repeated without producing unintended extra effects. For example:

- For single-valued attributes, `REPLACE_ATTRIBUTE` with the target value is usually easier to control than accumulating values.
- For groups, check whether the DN is already in `member` before adding; when undoing, remove only the value added by the current operation.
- For new entries, distinguish "already existed before the workflow" from "created by this operation." Do not treat an `entryAlreadyExists` error as proof that you may delete that entry during rollback.
- On timeout, always consider the possibility that the server already applied the operation; run a verification step before re-executing.

**Read-then-write does not create isolation.** Another client can alter data between the two commands. If the workflow faces concurrent contention, use application-level coordination/locking, LDAP assertion controls, or a conflict-detection policy that can resolve discrepancies.

### 9.4. Recovery Orchestration Pseudocode

```text
provision(operationId, employee):
    journal.createIfAbsent(operationId, INTENDED)
    createUserIfOwnedOrAbsent(employee, operationId)
    journal.markApplied(operationId, CREATE_USER)

    try:
        ensureProfileMatches(employee)
        journal.markApplied(operationId, UPDATE_PROFILE)

        ensureMembership(employee.dn, "editors", operationId)
        journal.markApplied(operationId, ADD_GROUP_MEMBER)

        journal.markCompleted(operationId)
    catch failure:
        journal.markCompensating(operationId)
        reconcileActualLdapState(operationId)

        if membershipWasAddedByOperationAndIsSafeToRemove:
            compensateMembership()

        if userWasCreatedByOperationAndIsSafeToDelete:
            compensateUser()

        if verificationPassed:
            journal.markCompensated(operationId)
        else:
            journal.markNeedsReview(operationId, failure)
        raise failure
```

This is **design pseudocode**, not a built-in API of `LdapTemplate`. The `ensure...` and `compensate...` functions must be implemented according to your schema, ACLs, concurrency conditions, and actual state. If the process crashes at any point, a recovery worker can read the journal, inspect LDAP, and resume from the recorded state.

## 10. Combining Compensating Transactions with SQL/JPA

Example:

```java
@Transactional(transactionManager = "databaseTransactionManager")
public void registerEmployee(Employee employee) {
    employeeRepository.save(employee);             // SQL
    ldapTemplate.bind(employeeDn, null, ldapAttrs); // LDAP
}
```

The transaction manager in this example only manages **SQL**. If LDAP already added the entry but the final SQL commit fails, there is **no guarantee** LDAP will automatically roll back with SQL. Conversely, using `ldapTransactionManager` does not automatically create a JDBC transaction for the repository.

Some Spring LDAP versions include `ContextSourceAndDataSourceTransactionManager` to coordinate at the application level, but pairing two managers does not deliver atomic XA/two-phase commit; this coordination API has also been marked deprecated in documented Spring LDAP versions. Do not treat it as evidence of an ACID transaction spanning LDAP and SQL.

If the database is the **authoritative source of truth**, a common pattern is the **transactional outbox**:

1. Within **one SQL transaction**, save the employee and an event requesting LDAP sync into an outbox table.
2. After the SQL commit, a worker processes the event and sends LDAP requests.
3. The worker records step statuses; on transient LDAP errors, it performs controlled retries.
4. On indeterminate state or failed compensation, the worker re-reads LDAP and reconciles.
5. Mark `provisioned` only after mandatory LDAP conditions are verified.

This technique accepts **eventual consistency**: LDAP may update later than the database. For access permissions, design **fail-closed** rules when grants are unconfirmed, avoiding displaying "permissions granted" while membership status remains uncertain.

If LDAP is the authoritative source of truth, redesign the update and recovery flow around LDAP as primary. Do not apply an SQL outbox mechanically.

## 11. Error Handling and Security During Compensation

| Error Type | How to Detect | Resolution |
|---|---|---|
| `NoPermissionException` or missing write/rename permission | LDAP access permission result code | Do not retry indefinitely; fix ACLs and reconcile |
| Schema violation | LDAP rejects Add/Modify | Fix data or schema; check whether earlier operations remain |
| Entry/attribute already exists | Duplicate DN/value result code | Read state, verify ownership, then skip/update/reconcile |
| Timeout or dropped connection | No definitive result | Mark `UNKNOWN`; re-read LDAP before retrying |
| DN changed or entry edited concurrently | Snapshot differs from actual state | Stop blind compensation, flag conflict |
| Lost Delete permission after Add | Compensation cannot delete entry | Alert and escalate with appropriate permissions |
| Restart mid-steps | Journal has incomplete `INTENDED`/`APPLIED` steps | Recovery worker checks state, then resumes/compensates |

**Security principles:**

- Connect over TLS with server certificate verification; never send bind passwords over unprotected channels.
- Grant the service account only necessary permissions, while accounting for both **forward and reverse** operations. In particular, temporary renames may require permissions different from Add/Modify.
- Log the correlation ID, processed DN, operation type, result code, and retry count; never log passwords, credentials, or unnecessary personal data.
- For sensitive attributes like passwords, do not assume you can read old values to restore them; some attributes are unreadable or one-way hashed. Redesign flows so you do not need to "undo a password."
- Do not delete entries, remove group members, or alter access permissions outside the operation scope whose ownership you can verify.
- If compensation conflicts with ongoing activity, prioritize a safe state and controlled manual resolution.

## 12. Real-World Testing Against an LDAP Server

Compensating transactions involve server-side state. Therefore, mocking `LdapTemplate` is not enough to prove rollback actually happens; include **integration tests** against a dedicated test LDAP server (such as ApacheDS or a schema-aligned in-memory LDAP server).

### 12.1. Minimum Scenario Matrix

| Scenario | Setup | What to Verify |
|---|---|---|
| No error | Add user then add group succeeds | User exists, group contains user's DN |
| Error after Add | Throw `RuntimeException` after creating entry | If compensation succeeds: entry was deleted |
| Error after Modify | Update profile then trigger error | Attribute values are restored properly |
| Error after both commands | Create user, add group, then throw error | Both user and membership return to initial state after successful compensation |
| Template bypassing proxy | Dedicated test config using target context directly | LDAP changes may persist despite the thrown exception |
| Catch error and return | Catch exception in method without rethrowing | Do not assume rollback |
| Ambiguous timeout | Cut response after server may have written | Workflow re-reads LDAP before retrying |
| Compensation also fails | Connection loss / missing permission during undo | Record leftover state and flag for reconciliation |
| Concurrent client updates | External client edits attributes/group during rollback | Does not overwrite data outside operation scope |

### 12.2. Execution Steps

1. Seed OUs, groups, test accounts, and appropriate ACLs; use a unique UID per run.
2. Read user/group state before changes and record expected baseline.
3. Call the transactional method **from another Spring bean** to ensure it passes through the AOP proxy.
4. Trigger an error at a predetermined step after prior steps are confirmed by the server.
5. After the method exits with an exception, re-read LDAP through **an independent context**.
6. Check whether the user exists, whether old attributes were restored, whether membership remains, and whether any temporary DN was left behind.
7. When simulating connection loss or restart, verify that the journal and reconciliation mechanism recover/flag accurately.
8. Clean up test data via a dedicated procedure, avoiding deletion of data not created by the test.

### 12.3. Integration Test Skeleton

```java
// Illustrative skeleton: requires Spring test config, server, and probe.
@Test
void compensationRestoresDirectoryAfterFailure() {
    String uid = "compensate-test-001";

    assertThrows(
            IllegalStateException.class,
            () -> onboardingService.createAndGrantEditors(
                    uid, "Compensate Test", "Test", true));

    // Must replace with real assertions via an independent LDAP client:
    // assertFalse(directoryProbe.userExists(uid));
    // assertFalse(directoryProbe.editorsContains(fullDn(uid)));
}
```

A test containing only `assertThrows` **is not sufficient**: it does not verify the LDAP outcome. Assertions re-reading both the user and membership are mandatory criteria when implementing the exercise.

## 13. Common Misconceptions

**"Compensation is the same as database rollback."** No. Compensation sends new requests to LDAP; it can fail and lacks ACID transaction isolation.

**"A single `Modify` request also needs compensation to avoid partial changes."** For a single `ModifyRequest` on one entry, changes within that request are already processed atomically by LDAP. Compensation is only needed if that request **succeeded** while another step in the workflow failed.

**"With `@Transactional`, LDAP commands are managed automatically."** No. You must configure the proper manager, route the template through `TransactionAwareContextSourceProxy`, invoke through a Spring proxy, and set proper rollback rules.

**"A timeout means nothing was written."** False. You must verify LDAP state before retrying or compensating.

**"Reverse operations can delete everything they see."** False. Only compensate changes created by the workflow itself; avoid deleting or overwriting another actor's changes.

**"Once LDAP commits, SQL commits along with it."** False. LDAP and the database are independent resources unless a clearly supported and verified distributed solution exists; Spring LDAP compensation does not provide atomic commits across both systems.

## 14. Applied Exercise

Build a workflow that **creates an LDAP account and assigns it to the `editors` group** in two versions:

1. **Version A:** use `ContextSourceTransactionManager` and `TransactionAwareContextSourceProxy` so the two LDAP commands sit inside Spring's logical transaction. Trigger an error after adding membership; observe the compensating actions and re-read LDAP.
2. **Version B:** write a business-level compensating workflow with an `operation_id` and a durable state journal. Simulate a connection drop right after the server receives `Add` but before the client receives the response. Recover by re-reading state instead of blindly retrying Add.
3. In both versions, introduce a second client modifying membership concurrently. State the conditions under which compensation is allowed and the conditions requiring a transition to `NEEDS_REVIEW`.
4. If you add an SQL write step, explain why a single `@Transactional` annotation does not guarantee simultaneous LDAP and SQL rollback, and choose an appropriate reconciliation strategy.

**Completion criteria:** accurately describe the final state of the entry and membership in each branch; distinguish "rollback was requested" from "directory recovery was verified"; include a way to detect and handle failed compensation.

## 15. Key Takeaways

When the LDAP server does not support full rollback across multiple requests, treat **compensating transactions as a recovery workflow that can fail**: record state, select appropriate reverse operations, execute conditionally, re-read the server, and reconcile discrepancies. Spring LDAP provides helpful utilities for client-side compensating transactions, but recovering from timeouts, crashes, concurrent conflicts, and cross-system operations remains the application's design responsibility.

### Reference Documentation

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511), especially the atomic semantics of `Modify Operation`.
- [RFC 5805 — LDAP Transactions](https://www.rfc-editor.org/rfc/rfc5805), optional server-side transaction extension.
- [Spring LDAP Reference — Transaction Support](https://docs.spring.io/spring-ldap/docs/3.1.4/reference/#transaction-support): compensating transactions, configuration, and operation types.
- [Spring LDAP API — ContextSourceTransactionManager](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html): managing compensating transactions.
- [Spring LDAP API — TransactionAwareContextSourceProxy](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/transaction/compensating/manager/TransactionAwareContextSourceProxy.html): tracking operations on the LDAP context.
