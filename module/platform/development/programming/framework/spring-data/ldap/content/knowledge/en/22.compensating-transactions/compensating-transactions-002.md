# Distinguishing Compensating Transactions from ACID Transactions in Relational Databases

## 1. The Problem: Multiple LDAP Operations Serving One Business Workflow

In **Spring Data LDAP**, a repository or `LdapTemplate` can read, create, update, and delete entries in a directory—such as employees, groups, and access permissions. Data is identified by a **DN** (*distinguished name*), organized into a tree, and must conform to the schema, `objectClass`, and access permissions of the LDAP server.

Suppose the system needs to grant access to a new employee:

1. Create the entry `uid=linh,ou=people,dc=example,dc=org`.
2. Add that DN to the multi-valued `member` attribute of the group `cn=developers,ou=groups,dc=example,dc=org`.
3. Record that the employee has been granted access in a business table in a relational database.

If steps 1 and 2 succeed but step 3 fails, the LDAP directory may retain an unwanted user and group membership. In SQL, we are used to `BEGIN -> statements -> COMMIT/ROLLBACK`. With LDAP, **you must not assume multiple add/modify/delete entry requests form a single unified ACID transaction**.

This is where the **compensating transaction** pattern comes in: when work has been partially executed, the system runs **new operations designed to reverse the business effect** of the completed steps. Compensation is a conditional recovery mechanism, not a time machine or a guarantee of atomic rollback.

After this lesson, you will be able to distinguish:

- The **Atomicity, Consistency, Isolation, Durability (ACID)** guarantees of relational database transactions.
- The atomicity of a **single LDAP operation** versus the limitations when combining **multiple LDAP operations**.
- Compensation at the Spring LDAP, Spring Data LDAP, and application workflow layers.
- The true role of `@Transactional`, transaction managers, retries, and failure testing.
- The limitations of undoing entries, DNs, `objectClass`, memberships, and concurrent data changes.

## 2. Reviewing ACID in Relational Databases

A SQL transaction groups multiple statements into a single unit of work. For example:

```sql
BEGIN;

INSERT INTO employees(employee_id, full_name)
VALUES (101, 'Linh Nguyen');

INSERT INTO group_members(group_id, employee_id)
VALUES (7, 101);

COMMIT;
-- If an error occurs before COMMIT, the application can ROLLBACK.
```

The ACID guarantees are understood as follows:

| Property | Meaning in a Relational DBMS | What Should Not Be Inferred |
| --- | --- | --- |
| **Atomicity** | The transaction commits all of its changes or none of them when rollback succeeds. | It does not mean external effects outside the DB—such as emails, LDAP, or HTTP—are also rolled back. |
| **Consistency** | A transaction moves the DB from a state satisfying enforced constraints to the next valid state. | The DB does not automatically understand business rules unless they are designed and enforced there. |
| **Isolation** | Concurrent transactions are separated according to the chosen isolation level. | Not every isolation level gives results equivalent to `SERIALIZABLE`. |
| **Durability** | Committed changes are persisted according to the DB system's storage and recovery guarantees. | It does not guarantee that an external service executed a related command. |

On a single database with an appropriate transaction manager, if the second statement fails before commit, a rollback can revert both uncommitted changes back to the pre-transaction state. The database manages the logs, concurrency control, and recovery for this; developers usually do not have to write a counter-`DELETE` statement for every `INSERT`.

**Important condition:** those guarantees only apply to resources actually participating in the same transaction. Simply annotating a Java method with `@Transactional` does not mean an LDAP server, a SQL database, and an HTTP API will roll back together.

## 3. What Levels of Atomicity Does LDAP Have?

LDAP is a protocol for accessing directory services. It has requests such as `Add`, `Modify`, `Delete`, `Modify DN`, and `Search`. Do not equate a single LDAP request with a sequence of multiple requests.

### 3.1. A Single LDAP Modify Can Be an Atomic Operation

According to LDAPv3 (RFC 4511), **the list of modifications in a single `ModifyRequest` is performed as an atomic operation and in order**. For example, updating `mail` and `telephoneNumber` of **the same entry** in one `ModifyRequest`:

```java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

void updateContact(LdapTemplate ldapTemplate) {
    ModificationItem[] changes = {
        new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", "linh@example.org")
        ),
        new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("telephoneNumber", "+84-28-5555-0101")
        )
    };

    ldapTemplate.modifyAttributes(
        "uid=linh,ou=people",
        changes
    );
}
```

Assuming `ContextSource` has a base DN of `dc=example,dc=org`, both changes target the entry `uid=linh,ou=people,dc=example,dc=org`. If the server conforms to LDAPv3 and returns an error because one modification violates the schema, the entire `Modify` list must be handled according to the request's atomicity.

**The scope of this guarantee is only this single request.** Calling `ldapTemplate.modifyAttributes(...)` once does not create a transaction spanning other LDAP requests or SQL statements before or after it.

### 3.2. Multiple LDAP Requests Are Not Naturally an ACID Transaction

Consider the sequence:

```text
T1  LDAP Add       uid=linh,ou=people              -> success
T2  LDAP Modify    cn=developers,ou=groups         -> success
T3  SQL Insert     employee_permission_audit      -> failure

Immediate result:
  LDAP: the user exists, and the group already has the member
  SQL:  the audit record was not written
```

The LDAP server processes each request according to its own semantics. When request `T3` to SQL fails, a typical LDAP server has no idea it needs to automatically reverse `T1` and `T2`. Nor can the SQL transaction manager automatically issue an `LDAP Delete` or `LDAP Modify` on your behalf.

LDAP has a specification for **LDAP Transactions** (RFC 5805) as an optional extension, but support depends on the specific directory server, client, and configuration. You must not assume every LDAP server or every Spring LDAP configuration implements this standard. This lesson focuses on **compensating transactions**, a strategy distinct from server-provided atomic transactions.

## 4. How Do Compensating Transactions Work?

Compensation breaks a larger business operation into observable steps:

- **Forward action:** an advancing operation that changes state, such as adding an entry, updating an attribute, or adding a membership.
- **Compensating action:** the corresponding business-level undo operation, such as deleting the newly created entry or restoring old attribute values.
- **Recovery:** upon error, executing the compensating actions in an appropriate order, typically the reverse order of steps confirmed to have succeeded.
- **Reconciliation:** checking actual state and fixing discrepancies if compensation fails or if it is unclear whether a previous request completed.

Illustration:

```text
                        HAPPY PATH
  [A] Create user ----> [B] Add member ----> [C] Write DB ----> Done
       LDAP                  LDAP                 SQL

                        FAILURE PATH
  [A] Create user ----> [B] Add member ----> [C] DB write fails
        |                     |
        v                     v
  [A'] Delete user <---- [B'] Remove member

  If B' or A' fails: persist recovery state, retry in a controlled manner,
  inspect directory state, and escalate to manual handling when needed.
```

An important distinction: `A'` does not erase `A` from history. For instance, another system might have already read the entry before compensation, the server might have written an audit log, or a notification might have been sent. Compensation only tries to bring the **current state** back to a state compliant with business rules.

### 4.1. Mapping Table of LDAP Operations and Compensation

| Forward action | Possible compensation | Limitations to analyze |
| --- | --- | --- |
| `Add` a new entry | `Delete` the newly created entry. | Must be certain it is the exact entry created by the transaction; references from elsewhere may have already appeared. |
| `Modify` one or more attributes | Restore a **snapshot** of old values or apply an inverse modification. | Concurrent updates can cause the restore to overwrite someone else's newer data. |
| Add a DN to a group's `member` | Remove the exact `member` value that was added. | The group may have been renamed or deleted, or a consumer may have already observed the membership. |
| `Delete` an entry | Restore the entry from a snapshot or temporarily rename it before finalizing deletion. | Not all operational attributes and external state outside the entry can be restored. |
| `Modify DN` (rename/move) | Rename/move the DN back to its previous value. | The old DN might now be occupied, or child entries/referential relationships may have changed. |
| SQL write alongside LDAP edit | Compensate in whichever system completed, or resume the missing work. | Requires cross-system coordination planning and crash handling. |

In LDAP, a DN is a structured identifier and `objectClass` constrains valid entries. Therefore, "restoring from a snapshot" is not as simple as copying a Java object: the schema might change, read-only attributes cannot be rewritten, the RDN or parent DN might disappear, and ACLs might reject the operation.

### 4.2. Compensation Must Be Considered Before Running Forward Steps

Before each step, you need to know:

1. Which state counts as **succeeded** and can be verified again?
2. To undo it, which old values or DNs must be saved?
3. If a request was sent to the server successfully but the response was lost, how do you determine the outcome?
4. If another request modifies the entry concurrently, when is compensation still safe?
5. If compensation fails, where does the system persist progress so it can recover after a process restart?

These questions are often more important than a simple `try/catch` block.

## 5. Comparing ACID and Compensation Across Core Properties

| Criterion | ACID Transaction in a Relational DB | Compensating Transaction for LDAP/Workflow |
| --- | --- | --- |
| Unit of control | A transaction managed by the DB engine over participating resources. | A sequence of independent steps coordinated by client/framework/workflow. |
| Atomicity | All changes in the transaction commit or roll back together per DB guarantees. | No overall atomicity: intermediate states may exist before compensation. |
| Consistency | DB constraints and business logic are enforced within the transaction. | Invariants, undo conditions, and reconciliation must be designed at the application level. |
| Isolation | The DB provides isolation levels and concurrency control. | Other LDAP operations can observe or update intermediate states. |
| Durability | After commit, changes are durable per DB guarantees. | Each succeeded step can persist durably; compensation is a new operation that can itself fail. |
| Rollback mechanism | The database restores pre-transaction state using transaction logs/MVCC. | The client executes reverse operations or corrective actions; recovery may be partial. |
| When the application process crashes | The DB handles incomplete transactions via its own recovery mechanisms. | Workflow logs/checkpoints are needed to recover unprocessed steps. |
| Scope | Tables/resources within the transaction managed by the DB. | Can coordinate LDAP, DB, and other services, but does not guarantee a single atomic commit across all. |
| Concurrency conflicts | The DB provides locks/MVCC/isolation as configured. | Must implement conflict control, state verification, and avoid overwriting newer changes during rollback. |
| Intermediate state exposure window | Depends on isolation; uncommitted transactions are typically not visible as committed data. | Successful LDAP steps can become immediately visible prior to compensation. |
| How completion is confirmed | `COMMIT` succeeds per the DB contract. | All steps are confirmed; recovery state must be tracked separately if errors occur. |

The key takeaway is that **compensating transactions usually aim for eventual consistency** of a workflow; simply naming something a "transaction" does not recreate ACID.

## 6. Concrete Scenario: Creating a User and Granting Membership

Suppose we have:

```text
Base DN  : dc=example,dc=org
User DN  : uid=linh,ou=people,dc=example,dc=org
Group DN : cn=developers,ou=groups,dc=example,dc=org

User: objectClass=inetOrgPerson, uid=linh, cn=Linh Nguyen, sn=Nguyen
Group: objectClass=groupOfNames, member=<user DN>
```

With `groupOfNames`, the `member` attribute holds a full DN, not a nickname or just `uid`. Actual schemas/ACLs and group definitions vary by LDAP product; this setup assumes appropriate OUs, groups, and permissions are already configured.

### 6.1. Transaction Outline If Both Tables Were SQL

If the same relational database stored `employees` and `memberships`:

```java
@Transactional(transactionManager = "jdbcTransactionManager")
public void createEmployeeInDatabase(Employee employee) {
    employeeRepository.insert(employee);
    membershipRepository.add(employee.id(), "developers");
    // If the second call throws an exception before commit,
    // the transaction manager can roll back both SQL operations.
}
```

The snippet above is **illustrative code**, assuming both repositories share the SQL transaction resource and the exception type is configured to trigger rollback. `@Transactional` is Spring's declarative transaction boundary mechanism; the annotation itself does not force every external system to participate.

### 6.2. Minimal Manual Compensation Example in Spring LDAP

Below is an example **illustrating the mechanism**, using `LdapTemplate` and compensating only the user creation step if adding to the group fails:

```java
package com.example.identity;

import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryEnrollmentService {

    private final LdapTemplate ldap;

    public DirectoryEnrollmentService(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public void enroll(String uid, String commonName, String surname) {
        Name relativeUserDn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();
        Name groupDn = LdapNameBuilder.newInstance("ou=groups")
            .add("cn", "developers")
            .build();
        String fullUserDn = LdapNameBuilder
            .newInstance("dc=example,dc=org")
            .add("ou", "people")
            .add("uid", uid)
            .build()
            .toString();

        Attributes attributes = new BasicAttributes(true);
        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attributes.put(classes);
        attributes.put("uid", uid);
        attributes.put("cn", commonName);
        attributes.put("sn", surname);

        boolean createAcknowledged = false;
        try {
            // Step A: create the user.
            ldap.bind(relativeUserDn, null, attributes);
            createAcknowledged = true;

            // Step B: add the full DN to the group's member attribute.
            ModificationItem addMember = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", fullUserDn)
            );
            ldap.modifyAttributes(groupDn, new ModificationItem[] {addMember});

        } catch (RuntimeException originalError) {
            if (createAcknowledged) {
                try {
                    // Compensate A if B reports an error.
                    ldap.unbind(relativeUserDn);
                } catch (RuntimeException compensationError) {
                    originalError.addSuppressed(compensationError);
                }
            }
            throw originalError;
        }
    }
}
```

This example is only meant to **explain the principle and its limits**. It deliberately keeps the code concise and is **not production-ready**:

- `createAcknowledged` is only set after the client receives a successful response. If the server created the entry but the connection dropped before the response arrived, the flag stays `false`; the system must inspect the actual state before deciding how to compensate.
- `ldap.modifyAttributes` may have **already succeeded on the server** while the client only sees an exception due to a lost response. In that case, deleting the user could leave a `member` value pointing to a deleted DN. To recover properly, you must check the membership and compensate it if it was applied.
- If multiple requests use the same `uid`, you must not accidentally delete an entry created by someone else in a concurrent race. Proper identification/correlation and uniqueness policies are required.
- If `ldap.unbind` fails, the exception is attached as `suppressed` for investigation; a real system must persist **pending compensation work** in durable storage and have a retry/reconciliation process.
- You should not turn all errors into `Optional.empty()` or silently return success. You need to distinguish DN conflicts, schema errors, authentication errors, ACL issues, and connectivity failures.

This code assumes the `ContextSource` base DN is `dc=example,dc=org`; therefore the DNs passed to `bind`/`modifyAttributes`/`unbind` are **relative DNs**, while `member` holds the **full DN value** as required by the group schema.

### 6.3. Extending When There Is a SQL Step

If a third step writes to SQL, user creation and membership addition have already completed beforehand. When SQL fails, compensation must **remove the membership and then delete the user**; deleting the user alone is not enough to guarantee the full desired state.

A suitable orchestration can be described with a state table:

| Step | Forward action | Compensating action | State to persist |
| --- | --- | --- | --- |
| A | Create LDAP user. | Delete the exact user created by the workflow. | `USER_CREATED`. |
| B | Add member to group. | Remove that exact DN from the group. | `GROUP_UPDATED`. |
| C | Write SQL audit/record. | Delete or mark business reversal per SQL policy. | `DB_WRITTEN`. |

The workflow must persist which steps are **confirmed**, which have **unknown outcome**, and which have been **compensated**. If the application crashes between A and B, an in-memory boolean flag will not help with recovery.

## 7. Role of Spring @Transactional and the LDAP Transaction Manager

### 7.1. @Transactional Does Not Automatically Turn LDAP into ACID

Spring supports declarative transactions on methods using `@Transactional`, but execution depends on the **selected `PlatformTransactionManager`**, the resources it manages, and whether data-access operations pass through supported abstractions.

If the application only configures a JDBC/JPA transaction manager:

```java
@Transactional(transactionManager = "jdbcTransactionManager")
public void register(Registration registration) {
    jdbcRepository.insert(registration);
    ldapRepository.save(registration.toDirectoryPerson());
}
```

A JDBC rollback can reverse SQL operations in the transaction, **but does not automatically reverse `ldapRepository.save(...)`**. This holds true even when both calls sit inside the same Java method.

### 7.2. Spring LDAP Supports Client-Side Compensating Transactions

Spring LDAP has a **client-side compensating transaction** mechanism, exposed through components like `ContextSourceTransactionManager` in supported versions. This mechanism can track certain LDAP operations via the associated `ContextSource` infrastructure and prepare compensating actions upon rollback.

When using it, check the documentation for the exact **Spring LDAP version of your application** to verify:

- Which transaction manager is declared, and by what bean name `@Transactional` selects it?
- Do `ContextSource`/`LdapTemplate` and repositories go through the exact infrastructure managed by the transaction manager?
- Which types of LDAP operations support compensation (e.g., bind/unbind, modify, rename), and what are their limitations?
- How is entry deletion compensation implemented—does it use a temporary name or snapshot, and can it restore every attribute?
- When JDBC/JPA is also present, in what order are steps coordinated and how are errors during commit/rollback reported?

Implementations and API packages vary across versions. Do not copy a transaction manager configuration from old documentation and assume it supports all current Spring Data LDAP versions. Even with Spring LDAP's compensating mechanism enabled, **it still does not provide the same ACID guarantees as a relational database transaction engine**.

### 7.3. @Transactional: Exceptions and Rollback Rules

With standard Spring transactions, exceptions of type `RuntimeException` and `Error` trigger rollback by default; checked exceptions do not automatically trigger rollback unless `rollbackFor` is configured. However, **rollback trigger rules say nothing about the quality of compensation**.

```java
@Transactional(
    transactionManager = "ldapTransactionManager",
    rollbackFor = Exception.class
)
public void updateDirectory() throws Exception {
    // Only works as expected if an appropriate LDAP transaction manager
    // has been configured and LDAP operations are managed by it.
}
```

Here `ldapTransactionManager` is a **hypothetical bean name**, not a bean Spring Boot always provides automatically. Do not slap `@Transactional` onto an LDAP service and assume the system already rolls back every entry on failure.

## 8. When Can Compensation Fail or Cause Side Effects?

### 8.1. No Isolation Like SQL Transactions

Suppose two workflows edit an entry's `mail` simultaneously:

```text
Initial       mail=old@example.org

Workflow A    reads old; writes mail=a@example.org
Workflow B    reads a;   writes mail=b@example.org
Workflow A    fails at another step; compensates with mail=old@example.org

Result: B's change is lost even though B had no errors.
```

If A restores its old snapshot without checking B's newer change, compensation causes a **lost update**. Mitigations include serializing workflows on the same DN, using version/conditional checks if supported by the LDAP server, or checking current state before restoring. Do not assume LDAP automatically provides isolation comparable to a DB transaction.

### 8.2. A Lost Response Does Not Mean the Request Failed

Two situations can produce the exact same exception on the client:

1. Network drops **before** the server receives `Add`: the entry was not created.
2. Network drops **after** the server executes `Add` but **before** the client receives the acknowledgment: the entry already exists.

If you blindly retry `Add` based solely on the exception, case 2 can hit a duplicate DN error. If you assume rollback already cleaned up, the system can leave data behind. Therefore, you need a post-error state check with appropriate read permissions, along with storing a workflow ID and criteria to identify data created by the workflow.

### 8.3. Undoing a Delete May Not Recreate the Old Entry

Restoring a deleted entry can run into several issues:

- Some **operational** attributes are server-managed and cannot be written back with their old values.
- The parent DN has been deleted or the old RDN has been reused.
- Schema or ACLs changed between deletion and restoration.
- The entry is linked to groups or other systems, or an audit log already recorded the deletion event.
- If there are child entries, deleting and restoring the entire branch requires a dedicated plan.

Therefore, in some workflows it is preferable to **mark a disabled status**, **move the entry to a staging area**, or require a confirmation workflow before final deletion, when schema and security requirements allow. Those approaches have trade-offs too; no single strategy applies to every server.

### 8.4. Compensation Cannot Recall Every Effect Already Observed

An account created in the directory may have already been read by another service, used to log in, synchronized, or used to send notifications. After deleting the account, those events and caches do not disappear on their own. The system must clearly define **business invariants** (for example, "a user whose enrollment failed no longer has access") and verify downstream data-consuming systems as well.

## 9. Designing Safe and Operable Recovery

A reliable compensating workflow needs more than `try/catch`:

1. **Unique workflow identifier:** store `workflowId`, actor, target DN, and operation type. Avoid storing unnecessary sensitive attributes.
2. **Durable state persistence:** distinguish `PENDING`, `APPLIED`, `COMPENSATING`, `COMPENSATED`, `UNKNOWN`, `NEEDS_REVIEW`; every state transition needs a timestamp.
3. **Store enough data for compensation:** selective snapshots, before/after DNs, and attribute values to be modified; never store bind passwords.
4. **Design idempotent-safe operations:** before creating/deleting/modifying, check actual state. On timeout or connection loss, never assume the operation was not executed.
5. **Bounded retries:** backoff and timeouts are only for potentially transient errors such as network or service unavailability; do not retry indefinitely on schema/ACL/credential errors.
6. **Periodic reconciliation:** compare workflow state against LDAP/SQL; fix discrepancies or route to operators when automatic resolution is impossible.
7. **Observability and alerting:** count failed compensations, workflows in `UNKNOWN` state, and recovery latency; log safely keyed by `workflowId`.

Conceptual record example:

```json
{
  "workflowId": "enroll-1042",
  "userDn": "uid=linh,ou=people,dc=example,dc=org",
  "step": "ADD_GROUP_MEMBER",
  "status": "UNKNOWN",
  "nextAction": "VERIFY_LDAP_MEMBERSHIP"
}
```

When the server reports a connection error after the add-member step, the `UNKNOWN` status is more honest than `FAILED` if it is not yet known whether the server completed the operation. The recovery component can read the group, determine whether the DN already appears in `member`, and then proceed to the next step or compensate according to business rules.

For workflows spanning LDAP and SQL, you can implement **saga orchestration** to coordinate steps and compensations. When events need to be published from the DB, a **transactional outbox** can help emit events reliably after SQL commit; the outbox by itself does not make LDAP operations part of the SQL transaction, so reconciliation is still required.

## 10. Choosing an Approach for Real-World Requirements

| Requirement | Suitable Approach | Why |
| --- | --- | --- |
| Updating multiple attributes on the **same entry** | A single LDAP `ModifyRequest` with multiple `ModificationItem`s. | Leverages the atomicity of a single Modify under LDAPv3, reducing compensation steps. |
| Reading/writing a single entry with no other systems involved | `LdapTemplate` or Spring Data LDAP repository using normal operations. | Does not necessarily require a multi-step compensating workflow. |
| Creating an entry and adding group membership | Design forward/compensation actions, verify actual state after errors. | Two LDAP requests are not inherently committed together. |
| Handling LDAP and SQL in one business operation | Compensating orchestration, durably persisted workflow, or designs that reduce simultaneous coupling. | A JDBC transaction manager does not automatically control LDAP rollback. |
| Wanting to use Spring LDAP's compensating mechanism | Verify transaction manager, version, operation support, and test real failures. | Automated compensation only works within what the framework supports. |
| Requiring strict atomicity across multiple entries | Evaluate server-specific transaction support, or redesign/repartition resource boundaries. | Compensation cannot provide isolation and atomic commit on its own. |
| High-concurrency update environment | Conflict detection/serialization mechanisms, pre-restore verification. | Prevents compensation from overwriting valid changes from another workflow. |

A useful design rule is to **minimize the number of steps that must succeed together**. For example, if the schema permits, combine multiple attribute changes on one entry into a single LDAP Modify; avoid splitting them into two requests just to change two attributes on the same DN.

## 11. Testing: Proving Both Failures and Recovery

Testing a compensating transaction must focus on the **remaining state after failure points**, not just whether the method throws an exception.

| Test Case | How to Trigger the Scenario | What to Verify |
| --- | --- | --- |
| Happy path | Test LDAP has valid OU/group, test DB is ready. | User exists in directory, group contains DN, DB is in completed state. |
| Failure before `Add` | Do not send the first request. | No new user or new membership appears. |
| Failure when `Add` is rejected | Create duplicate UID or invalid schema in test directory. | Membership grant step does not run; no existing entry is mistakenly deleted. |
| Failure during group `Modify` | Bind account lacks permission to modify group. | User created by the workflow is compensated or clearly marked for recovery. |
| SQL failure after LDAP already modified | Intentionally fail the DB write step. | Membership is removed, user is deleted, or pending compensation work is recorded. |
| Connection loss after server commit | Fault injection after operation, before returning response. | Workflow inspects actual state before retrying/compensating. |
| Compensation also fails | Temporarily block ACL or LDAP server during undo step. | Error is not swallowed; `NEEDS_REVIEW`/`UNKNOWN` state remains for recovery. |
| Two workflows modify attribute concurrently | Interleave A/B runs, trigger A's late rollback. | Does not overwrite B's valid update; conflict is detected. |
| Process crash between steps | Stop the application after one step succeeds. | After restart, journal/recovery can resume or compensate. |

**Distinguishing unit tests and integration tests:** unit tests with mocks can verify **call order** and **compensation decisions**, but they cannot prove that the LDAP server enforces atomic Modify, translates error codes, applies schema/ACLs, or handles renames as expected. You need a test LDAP server (embedded or containerized) and a test DB to verify state after these scenarios.

Tests must only run against dummy data in an isolated environment. Never run connection-disruption, entry-deletion, or permission-changing scenarios against a production directory.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "LDAP has no atomicity." | A single LDAP ModifyRequest under LDAPv3 is atomic; the limitation is **no default atomicity across multiple requests**. |
| "Adding `@Transactional` makes LDAP roll back like SQL." | The annotation only operates within the scope of the configured transaction manager and managed resources. |
| "Compensation is the same as DB rollback." | Compensation issues new operations, which can fail, be observed externally, and collide with concurrent data changes. |
| "A timeout error means the operation did not run." | The server may have completed the request before the response was lost. |
| "Deleting and recreating an entry will definitely be identical." | Schema, DN, operational attributes, ACLs, and dependent systems may have changed. |
| "Re-running `Add` is always safe." | It can hit a duplicate DN or cause conflicts; state must be checked before retrying. |
| "If compensation fails, just ignore it." | Durable recovery state, alerts, and reconciliation are required. |
| "SQL and LDAP in the same method share one transaction." | The two systems require explicit coordination; a SQL transaction manager does not cover LDAP automatically. |
| "Restoring a snapshot is always safe." | It can overwrite newer changes made by another request after the snapshot was taken. |

## 13. Self-Study Exercises

1. Place the SQL sequence `BEGIN -> INSERT A -> INSERT B -> ROLLBACK` side by side with the LDAP sequence `Add A -> Modify B -> compensate`. Point out when intermediate data can be observed by other clients.
2. For granting group permissions to a user, build a table of **forward action**, **compensating action**, data to persist, and the `UNKNOWN` state to re-verify.
3. Based on RFC 4511, explain why one `ModifyRequest` with two changes on the same entry differs from two separate `modifyAttributes` calls.
4. An `ldapTemplate.bind(...)` call throws `CommunicationException`; a subsequent lookup shows the entry already exists. Is there enough information to delete the entry? What needs to be verified first?
5. Workflow A changes `mail` from `old` to `a`; workflow B changes it from `a` to `b`; A fails. Propose a strategy to prevent A's rollback from overwriting B.
6. Design an integration test that causes a failure in the SQL step after LDAP has already granted membership. Write the criteria to verify that the directory was compensated or the workflow recorded a reconciliation request.
7. An application configures only `DataSourceTransactionManager` and calls an LDAP repository inside `@Transactional`. Explain which part of the data is guaranteed to roll back and which part is not.

## 14. References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `ContextSource`, directory operations, and version-specific transaction support.
- [Spring Data LDAP Reference Documentation](https://docs.spring.io/spring-data/ldap/reference/): repositories, ODM, CRUD, and LDAP queries.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): `@Transactional`, transaction managers, rollback rules, and resource scope.
- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): LDAP operations and ModifyRequest atomicity.
- [RFC 5805 — Lightweight Directory Access Protocol (LDAP) Transactions](https://www.rfc-editor.org/rfc/rfc5805): optional LDAP Transactions extension; not equivalent to compensating transactions.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entry, DN, attribute, and schema models.
