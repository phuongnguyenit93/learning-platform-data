# Role of State Records and Recovery Operations

## Lesson Objectives

In **SPRING_DATA_LDAP**, a Java application can use **Spring Data LDAP repositories** or **LdapTemplate** to search, create, rename, modify, and delete entries. Each entry is identified by a **distinguished name (DN)** and obeys the **objectClass**, schema, and LDAP permissions. When a business process performs **multiple consecutive LDAP operations**, what happens if the third operation fails after the first two have already altered the directory?

That is the problem of **compensating transactions**. Spring LDAP supports **client-side compensating transactions**: recording information before editing, tracking operations, and attempting to execute reverse actions if the transaction needs to roll back. However, that rollback **is not a multi-operation ACID transaction managed by the LDAP server**. If the connection drops, the process dies, permissions change, or another client intervenes, the initial state may not be recoverable.

This lesson in the **Compensating Transactions** chapter focuses on the **role of state records and recovery operations**, covering both the rollback information Spring LDAP tracks in memory and the **durable workflow journal** an application can build for post-incident recovery.

After this lesson, you will be able to:

- Distinguish **before-images**, Spring LDAP's **operation recorder**, a **durable workflow journal**, and an **audit log**.
- Describe the **record -> prepare -> commit/rollback** steps for **bind, unbind, rebind, rename, and modifyAttributes**.
- Explain why a **temporary DN** is used when deleting or replacing an entry.
- Configure **ContextSourceTransactionManager** and **TransactionAwareContextSourceProxy** for a sequence of LDAP operations.
- Design states: **PREPARED**, **LDAP_APPLYING**, **OUTCOME_UNKNOWN**, **COMPENSATING**, **COMPENSATED**, and **NEEDS_RECONCILIATION**.
- Choose conditional recovery operations, handling concurrent modifications and uncertain write outcomes.
- Plan testing for network errors, rollback, post-restart recovery, and protecting sensitive data in the journal.

## 1. Scenario: Creating a User and Adding Them to a Group

Example directory:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   └── uid=binh
└── ou=groups
    └── cn=backend
~~~

A service receives a request to "create user Chi and add them to the backend group":

1. **LDAP Add** entry **uid=chi,ou=people,dc=example,dc=org**.
2. **LDAP Modify** to add Chi's DN to the **member** attribute of **cn=backend,ou=groups,dc=example,dc=org**.
3. Confirm that the entire business process succeeded.

If step 1 succeeds but step 2 fails because the **group does not exist** or the **service account lacks permission to edit member**, the directory already has user Chi without the group membership. One policy might require **deleting user Chi** to compensate; another policy might keep Chi in a pending admin state. The choice depends on the **business contract**, not an automatic decision by LDAP.

~~~mermaid
flowchart TD
    A["Receive request to create Chi"] --> B["LDAP Add user"]
    B --> C{"Succeeded?"}
    C -->|No| X["Classify error, do not delete existing entry"]
    C -->|Yes| D["LDAP Modify group"]
    D -->|Yes| E["COMPLETED"]
    D -->|No| F["COMPENSATION_PENDING"]
    F --> G["Verify entry was created by this workflow"]
    G --> H{"Safe to undo?"}
    H -->|Yes| I["LDAP Delete user"]
    I --> J{"Deletion verified?"}
    J -->|Yes| K["COMPENSATED"]
    J -->|No| L["NEEDS_RECONCILIATION"]
    H -->|No| L
~~~

**Note on write outcomes:** LDAP may have already processed the Add/Modify while the client lost connectivity before receiving the response. Therefore, a communication exception **does not prove** the server left the data untouched.

## 2. What Role Do State Records Play?

To reverse an operation, you first need to know the **DN**, the **operation type**, and the **state prior to modification**:

~~~text
Before:
  DN: uid=an,ou=people,dc=example,dc=org
  telephoneNumber: 111

Forward:
  REPLACE telephoneNumber = 222

Compensation:
  REPLACE telephoneNumber = 111
~~~

Without recording the value **111**, the application cannot deduce the state to restore. For **rename**, both the old DN and new DN must be remembered; for **bind**, the newly created entry's DN must be remembered; for a multi-valued **member** attribute, you must know the exact value that was added or removed.

### 2.1. Three Non-Equivalent Types of Records

| Type | Managed By | Purpose | Can It Auto-Recover After Java Process Death? |
| --- | --- | --- | --- |
| **Spring LDAP operation recorder** | In-JVM transaction manager/interceptor | Generates compensating operations for the active transaction | **No**, it is not a durable journal |
| **Durable workflow journal** | Application-built and persisted in a durable database | Tracks intent, steps, outcomes, and crash recovery | **Possibly**, if safe inspection and continuation logic exist |
| **Audit log** | Monitoring/compliance system | Traces who did what and when | Does not automatically hold enough before/after state to restore |

**An audit log does not replace a rollback journal.** A log saying "updated An's email" is insufficient for recovery without the prior value, version, evidence of whether the operation applied, and conflict policies. At the same time, a rollback journal may contain more sensitive data than an audit log; never dump the full journal to uncontrolled monitoring systems.

**A durable journal is an application-level architectural addition.** Spring LDAP does not create database tables to store transaction state and does not promise to resume rollback after a restart.

## 3. Spring LDAP's Compensating Transaction Mechanism

**ContextSourceTransactionManager** implements **PlatformTransactionManager** to manage a logical LDAP transaction on the client. **TransactionAwareContextSourceProxy** wraps the **ContextSource** so that LDAP-modifying operations are tracked. Underneath, the infrastructure uses **CompensatingTransactionOperationRecorder** instances to record data and **CompensatingTransactionOperationExecutor** instances to execute forward/reverse operations.

According to Spring LDAP documentation, each data-modifying operation can be broken down into:

1. **Recording:** capture the information required for compensation.
2. **Preparation:** execute the LDAP operation or move the entry to a temporary DN.
3. **Commit:** finish any remaining work when the logical transaction succeeds.
4. **Rollback:** attempt to execute reverse operations if the logical transaction fails.

### 3.1. Recovery Operations Table

| LDAP Operation | Recording | Prepare | Commit | Expected Rollback |
| --- | --- | --- | --- | --- |
| **bind / Add** | DN of the new entry | Create entry | No extra work needed | Delete the newly created entry |
| **rename / Modify DN** | Old DN, new DN | Rename to new DN | No extra work needed | Rename back to old DN |
| **modifyAttributes / Modify** | DN, before-state, and reverse modifications | Send LDAP Modify | No extra work needed | Send reverse **ModificationItem**s |
| **unbind / Delete** | Original DN, temporary DN | Rename entry to temporary DN | Delete temporary entry | Rename temporary DN back to original DN |
| **rebind / Replace entry** | Original DN, new attributes, temporary DN | Rename old entry to temporary DN | Bind new data at old DN, delete temporary old entry | Return original entry from temporary DN back to old position |

This is **Spring LDAP's compensating transaction mechanism**, not a requirement that every LDAP server implement transactions per this table. **A single LDAP Modify request on a single entry** follows protocol atomicity rules for that operation; however, **multiple Modifies/Adds/Deletes across multiple entries do not automatically become a multi-step atomic transaction**.

### 3.2. Rollback Does Not Provide Isolation

~~~text
T1: Service A changes An's description to "Pending".
T2: Service B reads "Pending".
T3: Service A fails at the next operation.
T4: Service A executes compensation -> original description.
~~~

Service B already observed the intermediate state at T2. Another LDAP client might also modify the entry before T4; if compensation blindly applies the old snapshot, it can overwrite a valid newer update.

Spring LDAP does not turn a directory into a database with **multi-entry transaction isolation**. Protection against conflicts must come from business policies/server-supported controls and verifying actual data.

## 4. Information That Should Be in a State Record

A recoverable workflow needs enough data to **know what it intended to do**, **verify whether it was done**, and **decide whether to reverse it**.

| Field | Example | Role |
| --- | --- | --- |
| **operationId** | UUID | Identifies one execution |
| **idempotencyKey** | Unique request key | Detects duplicate requests |
| **operationType** | ADD_ENTRY, MODIFY_ATTR, ADD_MEMBER | Selects recovery logic |
| **directoryAlias** | people-primary | Selects endpoint from configured allowlist |
| **targetDnRef** | Reference to DN | Locates the entry to inspect |
| **beforeStateRef** | Reference to protected snapshot | Knows data prior to modification |
| **desiredStateRef** | Reference / expected-state | Reconciles after a lost response |
| **step / status** | LDAP_APPLYING | Tracks confirmed step |
| **attemptCount / nextRetryAt** | 2 / timestamp | Bounded retries |
| **leaseOwner / leaseUntil** | worker-2 / timestamp | Prevents two workers processing simultaneously |
| **version / updatedAt** | 7 / timestamp | Checks concurrent state transitions |
| **lastErrorCategory** | NETWORK_UNKNOWN, ACL_DENIED | Assists operations |

An illustrative record:

~~~json
{
  "operationId": "967ca78e-9d8b-4bd1-8428-0297198ba3b3",
  "idempotencyKey": "req-2026-01183",
  "kind": "UPDATE_PHONE",
  "directoryAlias": "people-primary",
  "targetDnRef": "protected-ref-42",
  "beforeStateRef": "encrypted-snapshot-42",
  "desiredStateRef": "encrypted-desired-42",
  "step": "REPLACE_PHONE",
  "status": "LDAP_APPLYING",
  "attemptCount": 1,
  "version": 3,
  "lastErrorCategory": null
}
~~~

This is an **illustrative application-designed format**, not a file or object automatically emitted by Spring LDAP. If snapshots contain emails, phone numbers, DNs, or organizational details, they must still comply with data-protection policies. **Never store userPassword/unicodePwd, private keys, tokens, or bind passwords in plaintext in the journal** just for rollback convenience.

### 4.1. A Journal Alone Does Not Prove LDAP Applied the Operation

Suppose the service updates status to **LDAP_APPLYING**, sends the LDAP Modify, and then loses the TCP connection. The record only proves that **the request was intended and possibly sent**. There is not enough evidence to transition it to **FAILED** or **LDAP_APPLIED**. The accurate status is **OUTCOME_UNKNOWN** (or remaining in an in-flight state) so recovery can reconcile.

## 5. State Machine for a Recoverable Workflow

| State | Meaning | Next Action |
| --- | --- | --- |
| **RECEIVED** | Request received and inputs validated | Prepare before/desired state |
| **PREPARED** | Plan/before-state durably persisted | Start operation |
| **LDAP_APPLYING** | Handed off to send to LDAP, outcome uncertain | Await response or reconcile |
| **LDAP_APPLIED** | LDAP operation verified succeeded | Move to next step or complete |
| **COMPLETED** | All business conditions satisfied | End workflow |
| **COMPENSATION_PENDING** | A step needs to be reversed | Check preconditions |
| **COMPENSATING** | Restoring state | Verify postconditions |
| **COMPENSATED** | Compensated state verified | End undone workflow |
| **OUTCOME_UNKNOWN** | Unknown whether the server applied the request | Read actual state and reconcile |
| **NEEDS_RECONCILIATION** | Automatic recovery is no longer safe | Controlled operator/recovery handling |

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> PREPARED
    PREPARED --> LDAP_APPLYING
    LDAP_APPLYING --> LDAP_APPLIED: success confirmed
    LDAP_APPLYING --> OUTCOME_UNKNOWN: lost response
    LDAP_APPLYING --> COMPENSATION_PENDING: definite failure
    LDAP_APPLIED --> COMPLETED: all steps done
    LDAP_APPLIED --> COMPENSATION_PENDING: later step failed
    OUTCOME_UNKNOWN --> LDAP_APPLIED: actual matches desired
    OUTCOME_UNKNOWN --> PREPARED: proven not yet applied
    OUTCOME_UNKNOWN --> NEEDS_RECONCILIATION: conflicting data
    COMPENSATION_PENDING --> COMPENSATING
    COMPENSATING --> COMPENSATED: restoration verified
    COMPENSATING --> NEEDS_RECONCILIATION: conflict/error
    COMPLETED --> [*]
    COMPENSATED --> [*]
~~~

**Never transition states by guessing.** For example, **OUTCOME_UNKNOWN -> PREPARED** is only valid if there is sufficient evidence that the write was not applied and retry preconditions still hold. If the actual entry matches neither before nor desired, prefer **NEEDS_RECONCILIATION** rather than overwriting.

For multi-step workflows, maintain **per-step checkpoints**. A single boolean flag **rollbackSuccess** cannot tell you whether step 1 rolled back cleanly while step 2 was left half-done.

## 6. How to Recover Per LDAP Operation

### 6.1. Bind: Compensate via Unbind

~~~text
Forward: ADD uid=chi,ou=people,dc=example,dc=org
Undo:    DELETE uid=chi,ou=people,dc=example,dc=org
~~~

**Only delete** if there is evidence the entry was created by the workflow being recovered. If Add timed out and the DN already exists, that entry might have pre-existed or been created by another worker. If user Chi has already been added to other groups or had profile edits from another client, deleting can cause greater damage than leaving it in a pending state.

### 6.2. Modify: Compute the Inverse Operation

~~~text
Before:   telephoneNumber = 111
Forward:  REPLACE telephoneNumber = 222
Undo:     REPLACE telephoneNumber = 111
~~~

If the attribute did not exist previously, the corresponding compensation may be **REMOVE_ATTRIBUTE**, not setting an empty string. If **member** is multi-valued, undoing an **ADD of one DN** is typically **REMOVE of that exact DN**, not clearing the entire attribute.

Before automatically undoing, verify that the current value still equals **expected value 222**. If another client subsequently changed it to **333**, reverting **222 -> 111** would accidentally wipe out someone else's change. You can use version/metadata, optimistic concurrency rules, or **LDAP Assertion Control** if supported by the target directory; if verification fails, escalate to reconciliation.

### 6.3. Rename: Reverse the DN

~~~text
Forward:
  uid=an,ou=people,dc=example,dc=org
    -> uid=an,ou=alumni,dc=example,dc=org

Undo:
  uid=an,ou=alumni,dc=example,dc=org
    -> uid=an,ou=people,dc=example,dc=org
~~~

Rollback requires the old DN to remain unoccupied and the entry at the new DN to be the same entry renamed earlier. Schema constraints, ACLs, parent DNs, and group references can cause the reverse rename to fail.

### 6.4. Unbind: Temporary Rename to Preserve the Old Entry

Because the client may not be able to read every LDAP attribute (especially operational or restricted attributes), **reading Attributes and re-binding** does not guarantee intact restoration. Spring LDAP can execute:

~~~text
Original: uid=an,ou=people,dc=example,dc=org
Prepare:  uid=an_temp,ou=people,dc=example,dc=org
Commit:   Delete entry at temporary DN
Rollback: Rename temporary DN back to original DN
~~~

Temporary renaming is a **real LDAP operation**; other clients can see the temporary entry while the logical transaction runs. After a crash, temporary entries can be left behind and require reconciliation.

### 6.5. Rebind: Preserve the Old Version via a Temporary DN

**rebind** replaces the contents of an existing DN. Spring LDAP keeps the old entry at a temporary DN during preparation; at commit, it writes the new data at the original DN and deletes the temporary old entry. On rollback, the framework attempts to restore the old entry back to its original location.

Issues that can arise: lacking move permissions, temporary DN collisions, invalid new schema, or another actor claiming the original DN. Do not treat **rebind** as having the same safety profile as a **Modify** updating a single attribute.

## 7. TempEntryRenamingStrategy: The Temporary Area Is Also Managed State

| Strategy | How It Works | Risks |
| --- | --- | --- |
| **DefaultTempEntryRenamingStrategy** | Appends a suffix, typically **_temp**, to the RDN | Temporary entry stays in the same branch; searches can see it; unsuitable for recursive deletes |
| **DifferentSubtreeTempEntryRenamingStrategy** | Moves the entry to a separate subtree | Requires target subtree, ACLs, and cross-branch rename/move support |

Example:

~~~text
Original: uid=an,ou=people,dc=example,dc=org
Default:  uid=an_temp,ou=people,dc=example,dc=org
Separate: uid=an,ou=tx-temp,dc=example,dc=org
~~~

For **recursive subtree deletion**, changing the RDN while leaving the entry inside the same subtree can break deletion logic. Spring LDAP documentation recommends **DifferentSubtreeTempEntryRenamingStrategy** when entries genuinely need to move outside the branch being processed.

Before configuring a temporary area, ensure **ou=tx-temp** exists, the account has permission to rename in and out, names do not collide, schemas match, and the directory permits cross-branch moves. Never automatically purge every entry ending in **_temp** without proving which workflow owns it.

## 8. Configuring Spring LDAP Compensating Transactions

The JavaConfig example below follows the **Spring LDAP 4.1+** API, where **ContextSourceTransactionManager** has a constructor taking **ContextSource**. In older versions, manager instantiation may differ; check the Javadoc matching your dependency.

### 8.1. Connection Configuration

~~~yaml
app:
  ldap:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

This configuration is owned by the application to avoid relying on Spring Boot auto-configuration picking beans when multiple ContextSources exist. The LDAP server must be verified via **CA and hostname SAN** over LDAPS; never disable TLS verification just to make rollback succeed at any cost.

### 8.2. Target ContextSource, Proxy, and Transaction Manager

~~~java
package org.example.directory.config;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.transaction.compensating.manager.ContextSourceTransactionManager;
import org.springframework.ldap.transaction.compensating.manager.TransactionAwareContextSourceProxy;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration(proxyBeanMethods = false)
@EnableTransactionManagement
public class LdapCompensatingConfig {

    @Bean("rawLdapContextSource")
    LdapContextSource rawLdapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.password}") String password) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source;
    }

    @Bean("txAwareLdapContextSource")
    ContextSource transactionAwareContextSource(
            @Qualifier("rawLdapContextSource") ContextSource target) {
        return new TransactionAwareContextSourceProxy(target);
    }

    @Bean("transactionalLdapTemplate")
    LdapTemplate transactionalLdapTemplate(
            @Qualifier("txAwareLdapContextSource") ContextSource proxy) {
        return new LdapTemplate(proxy);
    }

    @Bean("ldapTransactionManager")
    ContextSourceTransactionManager ldapTransactionManager(
            @Qualifier("rawLdapContextSource") ContextSource target) {
        // Manager uses the target ContextSource, not the proxy.
        return new ContextSourceTransactionManager(target);
    }
}
~~~

**Important condition:** the template needs **TransactionAwareContextSourceProxy** so LDAP Modifies/Adds/Deletes are tracked by the recorder, while the manager attaches to the **target raw ContextSource**. Passing an unwrapped ContextSource to the template breaks the compensating interceptor path, even if the service has **@Transactional**.

If the application has a JDBC/JPA transaction manager, always specify **transactionManager** explicitly on LDAP methods. Having two transaction managers in Spring **does not create a distributed transaction between LDAP and the database**.

### 8.3. Service with Two LDAP Operations

~~~java
package org.example.directory.service;

import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class UserProvisioningService {
    private final LdapTemplate ldapTemplate;

    public UserProvisioningService(
            @Qualifier("transactionalLdapTemplate")
            LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Transactional(transactionManager = "ldapTransactionManager")
    public void createAndAssign(String uid, String cn, String sn) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
        if (cn == null || cn.isBlank()
                || sn == null || sn.isBlank()) {
            throw new IllegalArgumentException("cn/sn required");
        }

        Name userDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid).build();
        Name fullUserDn = LdapNameBuilder
                .newInstance("dc=example,dc=org")
                .add("ou", "people")
                .add("uid", uid).build();
        Name groupDn = LdapNameBuilder.newInstance("ou=groups")
                .add("cn", "backend").build();

        Attributes attributes = new BasicAttributes(true);
        BasicAttribute objectClasses = new BasicAttribute("objectClass");
        objectClasses.add("top");
        objectClasses.add("person");
        objectClasses.add("organizationalPerson");
        objectClasses.add("inetOrgPerson");
        attributes.put(objectClasses);
        attributes.put("uid", uid);
        attributes.put("cn", cn);
        attributes.put("sn", sn);

        // 1. Add entry; framework records DN for compensation.
        ldapTemplate.bind(userDn, null, attributes);

        // 2. Add member; attribute holds full DN, not relative DN.
        ModificationItem addMember = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", fullUserDn.toString()));
        ldapTemplate.modifyAttributes(
                groupDn, new ModificationItem[]{addMember});
    }
}
~~~

If **bind** succeeds but **modifyAttributes** throws a runtime exception, the Spring transaction interceptor will attempt to roll back the recorded operations. However, **rollback can fail** if the directory loses connectivity or forbids the undo operation. Never report **restored** before verifying actual state.

Prerequisites for the example:

- Parent entries **ou=people** and **ou=groups** already exist; **cn=backend** is a **groupOfNames** group with a **member** attribute.
- ContextSource base is **dc=example,dc=org**. **userDn/groupDn** are relative DNs; **fullUserDn** is the reference DN stored in `member`.
- The account has sufficient permissions and valid TLS; production code should also add uniqueness checks, duplicate membership handling, retries, and validation.
- The public **@Transactional** method is invoked **through the Spring proxy**, not self-invoked within the same class expecting the transaction interceptor to run.

### 8.4. Version Limitations and JDBC

Spring LDAP 4.0 documentation explicitly notes that **JDBC Transaction Integration** from older versions **has been removed**. Do not copy **ContextSourceAndDataSourceTransactionManager** configurations from old documentation and assume Spring LDAP 4.x still supports them. Even in older versions with a combined manager, never infer that **LDAP and JDBC commit atomically like XA**.

Spring LDAP's operation recorder serves **the active in-process transaction**; it **does not persist a durable journal** and does not promise to resume rollback after a JVM restart.

## 9. Durable Journal: Supplementary Guarantee for Long-Running Workflows

For workflows with just a few brief LDAP operations, an in-JVM compensating transaction can suffice for many cases. However, if a workflow also spans databases, external APIs, or queues, or must survive restarts, an application-managed **durable state record** is needed.

An illustrative table:

~~~sql
CREATE TABLE directory_workflow (
    operation_id       UUID PRIMARY KEY,
    idempotency_key    VARCHAR(128) UNIQUE NOT NULL,
    directory_alias    VARCHAR(64) NOT NULL,
    operation_type     VARCHAR(64) NOT NULL,
    target_dn_ref      VARCHAR(256) NOT NULL,
    before_state_ref   VARCHAR(256),
    desired_state_ref  VARCHAR(256),
    current_step       VARCHAR(64) NOT NULL,
    status             VARCHAR(40) NOT NULL,
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    next_retry_at      TIMESTAMP WITH TIME ZONE,
    lease_owner        VARCHAR(128),
    lease_until        TIMESTAMP WITH TIME ZONE,
    last_error_code    VARCHAR(80),
    version            BIGINT NOT NULL DEFAULT 0,
    updated_at         TIMESTAMP WITH TIME ZONE NOT NULL
);
~~~

The SQL above is illustrative, suited for DBMSs with **UUID** and **TIMESTAMP WITH TIME ZONE**; adjust for your actual database. **target_dn_ref** can be an encrypted/HMAC identifier instead of a plaintext DN. **before_state_ref/desired_state_ref** should point to protected snapshots with restricted read access. Never store attributes like **userPassword**, **unicodePwd**, or private keys "for easy rollback."

**This is not a database schema provided by Spring LDAP.** The transaction writing the database row is independent of the LDAP operation. Coordination must happen through **state transitions, outbox/saga, and reconciliation**, never by claiming cross-system commits are atomic.

### 9.1. Write-Ahead: Persist Intent Before Sending to LDAP

A workflow can follow this sequence:

1. Receive request, check **idempotencyKey** and caller permissions.
2. Read **before-state** at the authorized DN, compute **desired-state**, and select an approved compensation.
3. **Commit journal PREPARED** in a database transaction before sending anything to LDAP.
4. Transition state to **LDAP_APPLYING** via a conditional update (**compare-and-set**).
5. Send the LDAP operation through the securely configured LdapTemplate.
6. Upon receiving a success response, write **LDAP_APPLIED** and proceed.
7. Upon a definite rejection error, record the error category and trigger compensation; upon a lost response, write **OUTCOME_UNKNOWN** when possible.
8. A **recovery worker** reads unfinished operations, claims a lease, queries actual LDAP state, and decides whether to continue, roll back, or reconcile.
9. Mark **COMPLETED** or **COMPENSATED** only after verifying the final state.

~~~mermaid
sequenceDiagram
    participant API as Spring API
    participant DB as Durable journal
    participant LDAP as LDAP server
    participant Recovery as Recovery worker
    API->>DB: INSERT PREPARED + beforeRef + operationId
    DB-->>API: Commit
    API->>DB: CAS PREPARED -> LDAP_APPLYING
    API->>LDAP: LDAP Add/Modify
    alt Success response
        LDAP-->>API: success
        API->>DB: UPDATE LDAP_APPLIED
    else Lost response
        LDAP--xAPI: socket closed
        API->>DB: OUTCOME_UNKNOWN if still alive
        Recovery->>DB: Claim lease
        Recovery->>LDAP: Read actual state
        LDAP-->>Recovery: Actual attributes / DN
        Recovery->>DB: Reconcile / COMPENSATION_PENDING
    end
~~~

**CAS** can be implemented with a SQL update **WHERE operation_id = ? AND version = ? AND status = 'PREPARED'** and checking the affected row count. **Leases** prevent multiple workers from processing the same request simultaneously. However, **CAS/leases on the journal do not create an exactly-once effect on LDAP**: a worker can die right after the server executes the operation, and another worker must still inspect actual state.

### 9.2. Illustrative Java Interfaces for the Journal

~~~java
package org.example.directory.workflow;

public enum WorkflowState {
    PREPARED,
    LDAP_APPLYING,
    LDAP_APPLIED,
    COMPLETED,
    OUTCOME_UNKNOWN,
    COMPENSATION_PENDING,
    COMPENSATING,
    COMPENSATED,
    NEEDS_RECONCILIATION
}
~~~

~~~java
package org.example.directory.workflow;

import java.time.Instant;
import java.util.UUID;

public record WorkflowRecord(
        UUID operationId,
        String idempotencyKey,
        String directoryAlias,
        String targetDnRef,
        String beforeStateRef,
        String desiredStateRef,
        WorkflowState state,
        long version,
        Instant updatedAt) {
}
~~~

~~~java
package org.example.directory.workflow;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

public interface WorkflowJournal {
    // Must commit durably before sending to LDAP;
    // idempotencyKey requires a unique constraint.
    void createPrepared(WorkflowRecord record);

    // Only one actor may transition state with a matching version.
    boolean transition(
            UUID operationId,
            long expectedVersion,
            WorkflowState expectedState,
            WorkflowState nextState);

    // Implementation must use leases/fencing for concurrent handling.
    List<WorkflowRecord> claimRecoverable(
            Instant now, int limit);
}
~~~

This is an **illustrative application contract**, not a complete JdbcRepository. A real implementation must verify affected rows, isolation, lease durations, versions, and DB write errors. If **transition** returns **false**, the worker must abort the planned operation because another worker may have taken ownership.

### 9.3. Do Not Wrap Two Systems in One @Transactional and Assume Atomicity

Flawed mental model:

~~~java
@Transactional
public void updateBoth() {
    jdbcTemplate.update("UPDATE app_user SET status = ? WHERE id = ?",
            "ACTIVE", userId);
    ldapTemplate.modifyAttributes(userDn, modifications);
    // No atomic commit/rollback guarantee across both JDBC and LDAP.
}
~~~

If Spring picks the JDBC manager, that transaction protects database operations belonging to that manager; LDAP does not join automatically. If Spring picks **ContextSourceTransactionManager**, JDBC operations are likewise not managed as part of LDAP compensation. To coordinate both, use a **transactional outbox** or a journal-backed workflow with idempotency checks and reconciliation.

## 10. Recovery Worker: Deciding Based on Actual State

A recovery worker **must not blindly resend Modify whenever it sees LDAP_APPLYING**. The safe procedure is:

1. **Claim a lease** by operationId/version, ensuring no other worker processes the operation concurrently.
2. Validate **directoryAlias** against an allowlist in application configuration; never turn arbitrary URLs stored in the journal into a ContextSource.
3. Read the entry at the exact DN and endpoint using the appropriate base DN, scope, schema, and permissions.
4. Compare **actual state** with **before** and **desired** according to LDAP attribute matching rules.
5. If actual already matches desired, mark **LDAP_APPLIED** without resending the operation.
6. If actual still matches before, you may retry **only after verifying no out-of-band changes occurred** and retry budget remains.
7. If actual conflicts with both before and desired, do not overwrite: mark **NEEDS_RECONCILIATION**.
8. If undoing is required, check compensation preconditions, execute, and re-read to verify.
9. Log outcome/correlationId selectively, update checkpoint, and release lease.

### 10.1. Single-Attribute Reconciliation Table

Suppose the journal records:

~~~text
Before:  department = Engineering
Desired: department = Platform
~~~

| Actual from LDAP | Possible Interpretation | Action |
| --- | --- | --- |
| **Platform** | Modify likely applied | Confirm via operationId/preconditions and mark APPLIED |
| **Engineering** | Possibly not applied, or reverted by someone else | Check version and evidence before retrying |
| **Security** | Modified outside this workflow | NEEDS_RECONCILIATION |
| Entry missing | Deleted/renamed or wrong DN | Verify naming; do not recreate blindly |
| Unreadable due to network/ACL | Actual state unknown | Back off, keep UNKNOWN, and alert |

For the multi-valued **member** attribute, value order is not meaningful. For DN values, compare using LDAP syntax/matching rules rather than relying solely on **String.equals**. For passwords, never construct a before-state from a password that cannot or should not be read.

### 10.2. Why a Write Timeout Is a Dangerous Scenario

~~~mermaid
sequenceDiagram
    participant Client as Client
    participant Server as LDAP server
    Client->>Server: Add uid=chi
    Server->>Server: Execute Add successfully
    Server--xClient: Network drops before response
    Note over Client: CommunicationException
    Note over Server: Entry may already exist
~~~

If you resend Add, LDAP may return **entryAlreadyExists (68)**. Code 68 does not prove the entry was created by the current request: another client might have created that DN. Read the entry, inspect ownership markers/operationId or application-defined idempotency criteria, and only then decide.

## 11. Choosing Compensation by Safety Level

| Reverse Operation | Precondition Before Automating | When Is Human Review Needed? |
| --- | --- | --- |
| **Delete newly Added entry** | Evidence the entry was created by this operation and has not been modified or referenced externally | Entry has new edits, new links, or unclear ownership |
| **Restore old attribute** | Actual still matches expected forward state; complete snapshot | Another client edited it; snapshot is stale |
| **Remove newly added member** | Verify the membership was added by this workflow | Member already existed beforehand or was re-added |
| **Re-add removed member** | Snapshot confirms member existed prior to operation | Group deleted, schema/ACL changed |
| **Rename back to old DN** | Old DN vacant, new DN holds same entry, parent valid | Old DN occupied, missing rename permission |
| **Move temporary entry back** | Temporary DN linked to operationId, no conflict | Cannot verify temporary entry belongs to workflow |
| **Retry LDAP search** | Bounded filter/scope, transient errors only | Budget exhausted, ACL violation |
| **Retry LDAP write** | Verified not yet applied and safe to retry | Outcome unknown or conflicting data |

An **idempotent** policy does not mean "catch every exception and return success." For instance, **ADD member** returning **attributeOrValueExists (20)** could mean the member was already present beforehand; the application must confirm that keeping the membership is business-valid.

## 12. Multi-Step Workflows and Reversal Order

Suppose:

~~~text
S1: Add user Chi
S2: Add Chi to group backend
S3: Set description per sync requirement
~~~

If S3 fails after S1 and S2 succeeded, the compensating plan is typically derived in reverse order:

~~~text
Undo S2: Remove Chi's membership from backend
Undo S1: Delete entry Chi
~~~

This order reduces the chance of leaving a group referencing a deleted user. Still, every step needs **state records and guards**:

- Did S2 definitely **newly add** the membership, or did the membership exist beforehand?
- Was entry Chi definitely created by S1 and untouched by other actors?
- If Undo S2 succeeds but Undo S1 fails, the journal must retain **partial compensation** and resume from the remaining step.
- If LDAP returns an ambiguous error during an undo operation, transition compensation to **OUTCOME_UNKNOWN** too—never blindly mark it completely failed.

**Steps that cannot be fully undone:** sending notification emails, publishing events to external systems, resetting passwords, or granting access already consumed by another system. LDAP rollback cannot "unsend" an email or erase side effects others already observed. Distinguish **reversible**, **compensable with side effects**, and **irreversible** steps in workflow design.

## 13. Recovery Limitations and Risks

### 13.1. Connection Loss or Process Crash

If rollback needs to send an LDAP operation while the connection is broken, Spring LDAP **cannot force the LDAP server to undo a sequence of operations by itself**. A durable journal enables later recovery, not instant restoration. If the process crashes while a temporary DN exists, a runbook may be needed to clean up.

### 13.2. Concurrency and Isolation

Spring LDAP provides no isolation across multiple LDAP clients. A snapshot can become stale before compensation runs. Use preconditions and reconciliation, and avoid recovering by **replacing the entire entry** when only one field needs updating.

### 13.3. Schema/ACL Changes

The LDAP server enforces schemas and ACLs even on Undo operations. An account permitted to add an entry but lacking permission to delete, or a renamed parent, can cause rollback to fail. **objectClassViolation (65)** and **insufficientAccessRights (50)** are signals to investigate, not reasons to bypass controls.

### 13.4. Leftover Temporary DNs

Temporary entries can remain after a crash. Never clean up using a wildcard like **uid=*_temp**, because an entry with that suffix does not necessarily belong to the current transaction. Identify ownership via **operationId, timestamps, owner, journal, DN, and actual state**.

### 13.5. Replication and Data Freshness

If a directory has multiple replicas or Active Directory domain controllers, reading from a different node can return stale values. Never conclude an LDAP Modify did not happen based solely on a lagging replica. Recovery should know which endpoint handled the write, required consistency levels, and reasonable replication delays.

## 14. Journal Safety and Security

A workflow journal stores sensitive technical details such as DNs, mappings, before-state, and desired-state. A sound design must:

- Use **LDAPS/StartTLS** with valid CAs and hostnames; never disable TLS verification to test rollback.
- Restrict writer/compensator LDAP permissions by OU and attribute; avoid domain-wide admin rights when unnecessary.
- Connect only to **managed `directoryAlias` endpoints**; never turn raw URLs from requests or journals into a ContextSource.
- Encrypt snapshots containing PII, restrict journal read access, apply retention/expiration, and follow policy-compliant deletion procedures.
- Never store **userPassword/unicodePwd**, bind passwords, keys, or tokens in logs/JSON.
- Build DNs using **LdapNameBuilder** and filters using **LdapQueryBuilder** to prevent injection.
- Bound retry counts, timeouts, and recovery worker concurrency/rate; avoid query storms when the directory is degraded.
- Audit workflow state transitions (who, when, why) while masking DNs/PII as required.
- Protect operator actions such as "force retry," "force compensate," and "delete temporary entry" with proper authorization and confirmation.

## 15. Testing Rollback and Recovery

Distinguish two test categories:

1. **Compensating transaction tests:** verify that Spring LDAP records and compensates operations within `@Transactional` when an exception occurs.
2. **Durable recovery tests:** verify that the journal survives restarts, and workers handle unknown outcomes, competing leases, and conflicting states without overwriting data.

### 15.1. LDAP Test Fixture

~~~ldif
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

dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran

dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend
member: uid=an,ou=people,dc=example,dc=org
~~~

**groupOfNames** requires at least one **member** value. In a test deleting the last member, the server may return a schema violation. Suffixes/parents must exist first; do not re-import entries already present on the server.

### 15.2. Test Matrix

| Case | Setup / Failure Point | Expectation |
| --- | --- | --- |
| Add user + member succeeds | Sufficient ACLs/schema | User and membership verified |
| Step 2 fails | Use nonexistent group / denied permission | Compensation attempts to delete user; re-read actual state |
| Add duplicate DN | Pre-create user | Must not delete pre-existing entry during compensation |
| Modify then rollback | Change telephoneNumber and intentionally throw runtime exception | Restores exact before-state when no concurrency |
| Rename then rollback | Rename user within test OU, trigger error afterward | Entry returns to original DN if no conflict |
| Unbind then rollback | Unbind inside transaction, then throw error | Entry returns from temporary DN to original DN |
| Commit unbind | No error triggered | Temporary entry is deleted |
| Recursive delete | Use test subtree and appropriate renaming strategy | Do not leave temporary entries inside the subtree being deleted |
| Lost response after Add | Network fault injection in test | Journal marks UNKNOWN; recovery does not blindly re-Add |
| App dies after PREPARED | Kill test process before LDAP | Worker evaluates as unapplied before resuming |
| App dies after LDAP success | Kill process before writing APPLIED | Read actual LDAP, mark APPLIED |
| Concurrent modification | Another client modifies attribute after snapshot | Do not overwrite; NEEDS_RECONCILIATION |
| Missing Undo permission | Revoke delete/rename ACL in test | Record rollback failure; do not report COMPENSATED |
| Lagging replica | Read from another replica or simulate lag | Recovery waits or reads authoritative endpoint per policy |
| Two workers recover concurrently | Both claim one operationId | Lease/CAS allows only one worker to coordinate |

Only inject network faults, kill processes, or run recursive deletes against an **isolated authorized test directory**. Never use production LDAP to "test rollback durability."

### 15.3. Spring Integration Test Example

The example below uses **UserProvisioningService** from Section 8 and requires a fixture with a **nonexistent group** so the second operation fails. The method is invoked through the Spring proxy, not internally:

~~~java
package org.example.directory;

import javax.naming.Name;
import org.example.directory.service.UserProvisioningService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class CompensationIntegrationTest {
    @Autowired UserProvisioningService provisioningService;

    @Autowired
    @Qualifier("transactionalLdapTemplate")
    LdapTemplate template;

    @Test
    void reversesAddWhenSubsequentModifyFails() {
        String uid = "test-compensate-42";

        // Fixture must cause the Add member step to be rejected.
        // Confirm this uid does not exist prior to the test.
        assertThrows(RuntimeException.class,
                () -> provisioningService.createAndAssign(
                        uid, "Test Compensation", "Compensation"));

        Name personDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid).build();

        // When rollback can complete, the test entry no longer exists.
        assertThrows(org.springframework.ldap.NameNotFoundException.class,
                () -> template.lookup(
                        personDn,
                        (AttributesMapper<String>) attrs ->
                                (String) attrs.get("uid").get()));
    }
}
~~~

**The test is only meaningful when the fixture actually causes step 2 to fail** and the account has sufficient permissions to roll back. Never assume test LDAP always satisfies this. Clean up leftover test entries safely afterward, and consider using an independent read-only template when verifying post-rollback state.

### 15.4. Testing the Journal as a State Machine

Many recovery rules can be unit-tested without an LDAP server:

~~~text
PREPARED -> LDAP_APPLYING            : CAS allows only one worker to transition
LDAP_APPLYING -> OUTCOME_UNKNOWN     : on lost response
OUTCOME_UNKNOWN -> LDAP_APPLIED      : actual matches desired
OUTCOME_UNKNOWN -> PREPARED          : only when proven unapplied
OUTCOME_UNKNOWN -> NEEDS_RECONCILIATION: actual conflicts
COMPENSATING -> COMPENSATED          : restoration verified
COMPENSATING -> NEEDS_RECONCILIATION : missing permission/conflict
COMPLETED -> COMPENSATING            : reject unless a new workflow starts
~~~

These tests verify **orchestration logic**, whereas integration tests verify whether a **real LDAP server** allows the operations, renames, and ACLs.

## 16. Diagnostics Table and Operations Runbook

| Symptom | Possible Cause | Remediation Step |
| --- | --- | --- |
| User still exists after exception in @Transactional | LdapTemplate bypassed transaction-aware proxy or rollback failed | Check manager/proxy, root cause, and actual LDAP |
| Temporary DN remains after crash | Commit or rollback did not finish | Cross-check journal/operationId; never delete by name pattern |
| Rollback Modify fails | ACL, schema, or concurrent change | Read state, move to RECONCILIATION |
| Rename back to old DN fails with **68** | Old DN occupied | Do not overwrite; investigate conflict |
| **noSuchObject (32)** during Undo | DN, parent, temporary entry missing or wrong base | Check full/relative DN and replication |
| **insufficientAccessRights (50)** | Writer lacks compensation permissions | Inspect ACLs; use an operator with approved privileges |
| **objectClassViolation (65)** | Restoration violates current schema | Inspect objectClass, MUST/MAY attributes, and snapshot |
| **CommunicationException** after write | Uncertain outcome | Re-read and reconcile; never retry or delete blindly |
| Journal COMPLETED but LDAP differs | Replication lag, external client edit, journal bug | Reconcile by operationId |
| Two recovery workers send Modify | Missing lease/fencing or expired lease | Enforce CAS/ownership and idempotency |

**Runbook** for cases that do not recover automatically:

1. Identify operationId, directoryAlias, status, lease, timestamp, and recorded succeeded steps.
2. Read **actual LDAP state** from an authoritative endpoint while protecting retrieved data.
3. Compare before/desired state, preconditions, and any edits made by other clients.
4. Assess schema, ACLs, referential integrity, replication, and downstream systems that already consumed events.
5. Decide whether to retry, compensate, move forward, or close with a manual decision.
6. Only transition state with evidence; every manual intervention must be audited—never edit DB rows arbitrarily.
7. If a temporary DN remains, handle it via the journal keyed by operationId, never via a wildcard cleanup job.

## 17. Common Misconceptions

**"@Transactional turns multiple LDAP operations into an ACID transaction."** No. Spring LDAP provides client-side compensation, without multi-entry isolation or atomic commit like a database transaction.

**"Spring LDAP automatically saves rollback logs to a database."** No. The recorder serves in-process transactions; a durable journal must be designed by the application.

**"An exception means LDAP changed nothing."** No. The server may have executed the request before the response was lost.

**"Rollback always returns LDAP to its exact previous state."** No. Network failures, ACLs, schema, concurrency, and other clients can cause undo to fail.

**"Reading Attributes before unbind and re-binding is enough."** No. Clients may not be able to read operational/hidden attributes; one strategy preserves the original entry via a temporary rename.

**"Commit means nobody saw intermediate states."** False. Client-side compensation has no multi-operation isolation.

**"OUTCOME_UNKNOWN can be treated as FAILED and retried immediately."** No. You must re-read the directory before retrying a write operation.

**"An audit log is a rollback journal."** No. Audit logs typically lack snapshots and data needed to decide compensation.

**"Any entry ending in _temp can be deleted after one day."** No. You must verify which workflow owns it and what the original state was.

**"JDBC @Transactional will roll back LDAP."** No. Each relies on a different transaction mechanism; Spring LDAP 4.0 removed legacy JDBC transaction integration.

## 18. Summary and Self-Study Exercises

**State records** are the foundation for knowing what a workflow **intended to do, which steps ran, what the prior state was, and how it can compensate**. Spring LDAP uses **ContextSourceTransactionManager** with **TransactionAwareContextSourceProxy** to track **bind, unbind, rebind, rename, and modifyAttributes** operations and attempt recovery during rollback.

However, this is **not a multi-entry server-side transaction**. For critical workflows, supplement it with a **durable journal, idempotency keys, OUTCOME_UNKNOWN state, leases/CAS, actual LDAP inspection, and reconciliation**. Compensation must respect **DNs, objectClasses, schemas, LDAP ACLs, TLS**, and concurrent updates from other systems.

**Exercises:**

1. For **REPLACE telephoneNumber from 111 to 222**, what information must be recorded to compensate? What happens if another client already changed it to 333?
2. Why does **unbind** compensation use a temporary DN instead of simply reading Attributes and re-binding? Explain the limitations.
3. Build a **record / prepare / commit / rollback** table for **bind, rename, and modifyAttributes**.
4. Design a state machine for **creating a user + adding to a group**. If the group does not exist, which step is compensated first?
5. A service hits CommunicationException after Add; a retry returns entryAlreadyExists (68). What evidence is needed to draw a conclusion?
6. Why does **LdapTemplate** use a transaction-aware proxy while the transaction manager uses the target ContextSource?
7. Compare an in-RAM operation recorder, a durable workflow journal, and an audit log when the JVM crashes right after an LDAP Modify.
8. What parent, schema, ACL, and uniqueness conditions must be verified when using **DifferentSubtreeTempEntryRenamingStrategy**?
9. Design a test that forces rollback to fail due to missing permission to delete the user. Which state must the journal record?
10. Explain why **JDBC @Transactional** does not prove that LDAP and the database committed atomically.

### References

- [Spring LDAP — Transaction Support](https://docs.spring.io/spring-ldap/reference/transaction-support.html) — client-side compensating transactions, record/prepare/commit/rollback table, and renaming strategies.
- [Spring LDAP — ContextSourceTransactionManager Javadoc](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html) — manager mechanics and limitations under network failure and concurrency.
- [Spring LDAP — TransactionAwareContextSourceProxy Javadoc](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/TransactionAwareContextSourceProxy.html) — intercepting write operations to record rollback operations.
- [Spring LDAP — DefaultTempEntryRenamingStrategy Javadoc](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/support/DefaultTempEntryRenamingStrategy.html) — suffix-based temporary DN handling.
- [Spring LDAP — DifferentSubtreeTempEntryRenamingStrategy Javadoc](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/support/DifferentSubtreeTempEntryRenamingStrategy.html) — separate temporary subtree for unbind/rebind.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) and [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — ContextSource, LdapTemplate, repositories, and ODM.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511) — LDAP Modify/Add/Delete/Modify DN and result codes.
- [RFC 5805 — LDAP Transactions](https://www.rfc-editor.org/rfc/rfc5805) — optional protocol extension; do not assume server support or confuse with Spring LDAP compensation.
