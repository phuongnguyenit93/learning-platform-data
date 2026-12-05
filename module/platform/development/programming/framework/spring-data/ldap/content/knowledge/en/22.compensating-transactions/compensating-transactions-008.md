# Rollback Limitations on Connection Loss or Compensation Failure

A service updates LDAP in multiple steps: modifying an employee attribute, removing the employee from the old group, and adding them to the new group. The final step triggers a business error, so Spring begins a rollback. Right at that moment, however, the LDAP connection drops. The application neither knows whether the final update reached the server nor can send the remaining compensating operations.

This is a critical limitation of **compensating transactions** in Spring LDAP. `ContextSourceTransactionManager` records state before modifying operations and attempts to execute reverse operations to restore data. This mechanism runs client-side, depends on the LDAP connection, and does not create a server-managed ACID transaction. If a network failure causes a transaction to fail, Spring LDAP explicitly notes that the transaction manager cannot restore state; rollback capability can be lost completely. LDAP also provides no isolation for this sequence of compensating operations. [ContextSourceTransactionManager API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html).

This lesson belongs to the **Compensating Transactions** chapter of the `SPRING_DATA_LDAP` module: accessing LDAP directory services through Spring Data LDAP, mapping hierarchical entries to Java objects, understanding DNs, `objectClass`, schemas, repositories, `LdapTemplate`, CRUD, safe filters, connection security, and directory testing. The focus is identifying indeterminate rollback states, handling compensation failures, and designing testable recovery workflows.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why `ContextSourceTransactionManager` rollback is **client-side compensation**, not server-side rollback.
- Distinguish operation failures that have a clear LDAP response from lost-response cases where it is **unknown whether the server applied the command**.
- Describe how Spring LDAP records pre-operation state, creates compensating executors, and runs compensating operations in reverse order.
- Identify causes of compensation failure: network issues, ACLs, schemas, DN changes, deleted entries, or edits made by another writer.
- Understand rollback limits when `DirContext` loses connectivity and when temporary-operation cleanup fails.
- Preserve both the original business error and rollback errors in logs/diagnostics.
- Avoid blindly retrying a write operation while the prior outcome remains unknown.
- Design an `UNKNOWN` state, durable recovery journal, reconciliation, and idempotent compensating operations.
- Inspect LDAP state after an incident using a fresh connection and an appropriately privileged identity.
- Write integration tests with fault injection to verify successful rollback, failed rollback, and unknown outcomes.

## 2. What Does Spring LDAP Rollback Actually Do?

The core LDAP protocol defines operations such as Add, Delete, Modify, and Modify DN. Each request is processed by the server and returns a response. Spring LDAP provides `ContextSourceTransactionManager` to coordinate multiple modifying operations by **recording the necessary state before each operation**, and then executing compensating operations if the transaction must roll back.

A transaction can be pictured as follows:

~~~text
Begin transaction
  |
  +-- Record state before operation A
  +-- Execute operation A
  |
  +-- Record state before operation B
  +-- Execute operation B
  |
  +-- Record state before operation C
  +-- Execute operation C
  |
  +-- Succeeded? -------------------- Yes --> Commit/cleanup
                 |
                 No
                 |
                 v
        Run compensation C
        Run compensation B
        Run compensation A
                 |
                 v
           End rollback
~~~

Each Spring LDAP-supported modifying operation has a matching recorder/executor. The recorder captures pre-operation data; the executor performs the operation, commit, or rollback depending on the transaction outcome. `DefaultCompensatingTransactionOperationManager` manages the stack of executors and executes rollback in **reverse order**. [DefaultCompensatingTransactionOperationManager API](https://docs.spring.io/spring-ldap/reference/4.0/api/java/org/springframework/transaction/compensating/support/DefaultCompensatingTransactionOperationManager.html).

Operations tracked by the transaction-aware proxy include:

- `bind`
- `unbind`
- `rebind`
- `rename`
- `modifyAttributes`

Recording and compensation only work when operations go through a `TransactionAwareContextSourceProxy` wired to the same `ContextSource` as `ContextSourceTransactionManager`. If code bypasses the proxy and uses a different `ContextSource`, the manager cannot fully track those changes. [Spring LDAP transaction manager](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html).

### 2.1. Why Can This Not Be Called an ACID Rollback?

There are three limits to keep in mind:

1. **Client-side:** Spring records data and sends reverse operations over an LDAP connection. The server does not hold a single shared transaction across the entire sequence.
2. **No isolation:** another client can read or edit the same entry while the application's transaction is running.
3. **Network-dependent:** if a transaction fails due to a network failure, the transaction manager has no way to guarantee restoration of LDAP state.

Therefore, "Spring invoked rollback" and "the directory has definitely returned to its exact initial state" are two different conclusions. You need to know whether compensating operations were sent, whether the server returned a success response, and whether the final state was verified.

## 3. Four States to Distinguish During Incident Handling

In operations, do not rely solely on `SUCCESS` and `FAILED` labels. With LDAP, at minimum distinguish:

| State | Meaning | Next Action |
|---|---|---|
| `KNOWN_REJECTED` | Server returned an LDAP result code confirming the operation was rejected | Analyze the error; for a single rejected Modify request, changes in that request are not applied per RFC 4511 semantics |
| `KNOWN_APPLIED` | Client received a success response | Record that the server confirmed the operation |
| `OUTCOME_UNKNOWN` | Request may have reached the server, but client received no response | Re-read state before retrying or compensating |
| `COMPENSATION_FAILED` | A compensating operation returned an error or could not finish | Record that recovery requires handling |
| `COMPENSATION_UNKNOWN` | Compensating operation may have been applied by the server, but response was lost | Reconcile before retrying |
| `STATE_VERIFIED` | Re-read the directory and confirmed state matches recovery target | Close recovery record |

`KNOWN_APPLIED` only means the server returned a success response for that single operation. It does not mean the whole multi-operation workflow succeeded. `STATE_VERIFIED` is the result of a post-incident reconciliation step and cannot be inferred merely from a Java method not throwing an exception.

### 3.1. A Single Modify Request Has Its Own Atomicity

RFC 4511 specifies that the server returns a `ModifyResponse` for a `ModifyRequest`. If the response reports an error, the client can expect none of the modifications in that request were applied; if it reports success, all modifications in that request were applied. However, if **no response is received**, the client cannot determine whether the operation was applied. [RFC 4511 — LDAP Modify operation](https://www.rfc-editor.org/rfc/rfc4511).

~~~text
Server returns resultCode = insufficientAccessRights
  -> Known that the request was rejected.

Server returns resultCode = success
  -> Known that the request completed.

TCP/TLS drops after sending request, before receiving response
  -> Unknown whether the request was applied.
~~~

Never convert `OUTCOME_UNKNOWN` into `KNOWN_REJECTED` merely because Java threw `CommunicationException` or `SocketException`.

## 4. Connection Loss at Different Moments

Where the failure occurs in the operation lifecycle determines what can be concluded:

| Moment of Connection Loss | What the Client Knows | Risk |
|---|---|---|
| Before establishing a connection | The LDAP request could not have been sent over that connection | Usually no change from this request; still verify no other retry/connection ran |
| During bind | Cannot finish the authentication session | Cannot assume subsequent operations ran |
| Before sending LDAP request | If verified that the request was never sent | Operation was not received by the server over that connection |
| After sending request, before response | Unknown whether the server applied it | `OUTCOME_UNKNOWN` |
| After success response, before persisting app state | LDAP confirmed it, but the app may not have saved progress | Journal may not reflect the change yet |
| While running compensation | Unknown whether the compensating operation was applied | `COMPENSATION_UNKNOWN` |
| During commit cleanup | Forward operations may have finished, but temporary data was not cleaned up | Entries at temporary DNs or unfinished cleanup states may remain |

Spring LDAP states this network failure limit directly: when a transaction fails due to a network error, `ContextSourceTransactionManager` has no way to recover directory state; rollback capability can be completely lost. Consequently, a connection error does not prove data reverted to its pre-transaction state.

### 4.1. Example: Lost Response After Adding a Group Member

The application sends:

~~~java
ModificationItem addMember = new ModificationItem(
    DirContext.ADD_ATTRIBUTE,
    new BasicAttribute("member", memberDn)
);

ldapTemplate.modifyAttributes(
    groupDn,
    new ModificationItem[] { addMember }
);
~~~

The LDAP server may have added `memberDn` to the group, yet the connection closed before the response reached the client. Java receives an exception and does not know whether the member was added.

If you immediately re-invoke the same `ADD_ATTRIBUTE` command, the server may return `attributeOrValueExists` if the first attempt succeeded. If the application misreads that error as "still failed to add" and tries a different path, data reconciliation becomes even harder.

The right approach is:

1. Record the outcome as `UNKNOWN`.
2. Reconnect to the proper directory endpoint/naming context.
3. Read the group entry and its `member` attribute.
4. Compare current state with prior state and desired state.
5. Choose the next action based on what was read, not guesswork from the exception.

## 5. When a Compensating Operation Fails

A transaction may successfully capture initial data and send a compensating operation, only for the server to reject it. Common causes include:

| Cause | Example | Consequence |
|---|---|---|
| Network still down | Connection drops as rollback starts | Cannot send compensating operation or receive response |
| ACL changed | Service account lost permission to edit group | Compensation hits `insufficientAccessRights` |
| Entry already deleted | Target DN no longer exists | Compensation targets a nonexistent DN |
| Entry renamed/moved | Another writer moved the entry to another OU | Old DN no longer points to the expected entry |
| Data edited by another writer | Current attribute differs from before-image | Blind compensation may overwrite newer changes |
| Temporary DN occupied | Another entry already exists at temporary DN | Rename/restore cannot run |
| Schema or constraint | Compensating operation creates an invalid state | Server rejects modification |
| Missing initial data | Account lacked read access to an attribute needed for restore | Compensation has an incomplete before-image |
| Cleanup failure | Entry kept at temporary location could not be deleted | Temporary data remains in directory |

**A failed rollback does not mean every compensation failed.** Some steps may have executed, some did not run, and some have unknown outcomes. Inspect each operation in the workflow and verify actual directory state.

### 5.1. Compensation May Not Be a Simple Inverse

For example:

- `bind` is usually compensated by `unbind`.
- `modifyAttributes` requires inverse `ModificationItem`s based on prior values.
- `rename` requires renaming the DN back to its original location.
- `unbind` cannot always be compensated by re-binding from a copy of attributes, because reading all original attributes may not be permitted.

To handle `unbind`, Spring LDAP uses a special strategy: `UnbindOperationExecutor` can **rename the entry to a temporary DN** inside `performOperation()`. At commit, the temporary entry is unbound; at rollback, the executor renames the entry back to its original DN. [UnbindOperationExecutor API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/transaction/compensating/UnbindOperationExecutor.html).

If the rollback rename fails, the entry can remain at the temporary DN. If commit cleanup fails, the temporary entry may remain undeleted. Therefore, operational procedures must know how to find and reconcile temporary DNs per the active strategy and version.

## 6. Multi-Step Workflow Example and Compensation Order

Suppose employee Lan is transferred from group `developers` to `platform`. Workflow:

1. Remove Lan's DN from `developers`.
2. Add Lan's DN to `platform`.
3. Update Lan's `description` attribute.

If step 3 fails due to a business error, the transaction manager requests recorded operations to be compensated in reverse order:

~~~mermaid
sequenceDiagram
    participant S as MembershipService
    participant L as LDAP
    S->>L: REMOVE member from developers
    L-->>S: success
    S->>L: ADD member to platform
    L-->>S: success
    S->>L: MODIFY description
    L-->>S: error
    Note over S: Begin compensation
    S->>L: Compensate ADD: REMOVE member from platform
    S->>L: Compensate REMOVE: ADD member back to developers
    L-->>S: Outcome of each compensating operation
~~~

The diagram illustrates the **intent** of compensation. In practice, an operation clearly rejected by the server may not have created changes needing compensation; the recorder/executor manages those details. Never manually re-implement the rollback stack based on application guesswork.

### 6.1. Imperative Service Example

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class MembershipTransactionService {

    private final LdapTemplate ldapTemplate;

    public MembershipTransactionService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Transactional(transactionManager = "ldapTxManager")
    public void moveMember(
            Name oldGroupDn,
            Name newGroupDn,
            Name personDn) {

        String memberDn = personDn.toString();

        ModificationItem removeFromOld = new ModificationItem(
            DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("member", memberDn)
        );

        ModificationItem addToNew = new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("member", memberDn)
        );

        ldapTemplate.modifyAttributes(
            oldGroupDn,
            new ModificationItem[] { removeFromOld }
        );

        ldapTemplate.modifyAttributes(
            newGroupDn,
            new ModificationItem[] { addToNew }
        );

        // Simulate a business error after two LDAP operations.
        throw new IllegalStateException(
            "Simulated validation failure"
        );
    }
}
~~~

Conditions for this example:

- `LdapTemplate` must use `TransactionAwareContextSourceProxy`.
- `ldapTxManager` must use the matching target `ContextSource`.
- `oldGroupDn` and `newGroupDn` belong to the configured naming context.
- The service account has permission to read data needed for recording and to run compensating operations.
- The `developers` group still retains at least one other member if the `groupOfNames` schema forbids empty `member`.
- `personDn` is built/validated from trusted data; never accept arbitrary DNs from clients.

The runtime exception escapes the method so the transaction interceptor triggers rollback. Never catch and discard exceptions inside a transactional method.

### 6.2. ContextSource and Transaction Manager Configuration

Explicit configuration example:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.transaction.compensating.manager.ContextSourceTransactionManager;
import org.springframework.ldap.transaction.compensating.manager.TransactionAwareContextSourceProxy;

@Configuration
class LdapTransactionConfiguration {

    @Bean("transactionAwareContextSource")
    ContextSource transactionAwareContextSource(
            @Qualifier("targetContextSource") ContextSource target) {
        return new TransactionAwareContextSourceProxy(target);
    }

    @Bean("ldapTemplate")
    LdapTemplate ldapTemplate(
            @Qualifier("transactionAwareContextSource")
            ContextSource transactionAware) {
        return new LdapTemplate(transactionAware);
    }

    @Bean("ldapTxManager")
    ContextSourceTransactionManager ldapTxManager(
            @Qualifier("targetContextSource") ContextSource target) {
        return new ContextSourceTransactionManager(target);
    }
}
~~~

This is an illustrative configuration following the referenced Spring LDAP API. Package names and constructors can change across major versions; verify against your actual dependencies. What remains invariant in this model is:

- The transaction manager receives the **target ContextSource**.
- `LdapTemplate` uses the **`TransactionAwareContextSourceProxy`** wrapping that target.
- Both beans must reference the exact same target context source.
- Write operations must pass through the proxy to be recorded.

Do not create a second `LdapTemplate` backed by the raw source and invoke it inside the same workflow; operations bypassing the proxy will not participate in compensation.

## 7. Preserving Both Business Errors and Rollback Errors

When a business method throws an exception, the Spring transaction interceptor invokes rollback. If rollback itself triggers a system error, the exception observed by the caller may be `TransactionSystemException` or another transaction exception depending on version and execution path.

Spring Framework provides `TransactionSystemException` to represent transaction system failures; this class exposes `getApplicationException()` and `getOriginalException()` to access the original application error when present. [TransactionSystemException API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/TransactionSystemException.html).

### 7.1. Catching Errors Outside the Transaction Proxy

Place a non-transactional facade calling a separate transactional bean:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.TransactionSystemException;

@Service
public class MembershipFacade {

    private final MembershipTransactionService transactionService;
    private final RecoveryRecorder recoveryRecorder;

    public MembershipFacade(
            MembershipTransactionService transactionService,
            RecoveryRecorder recoveryRecorder) {
        this.transactionService = transactionService;
        this.recoveryRecorder = recoveryRecorder;
    }

    public void moveMember(
            Name oldGroupDn,
            Name newGroupDn,
            Name personDn,
            String operationId) {

        try {
            transactionService.moveMember(
                oldGroupDn, newGroupDn, personDn
            );
        } catch (TransactionSystemException ex) {
            Throwable original = ex.getOriginalException();
            Throwable application = ex.getApplicationException();

            recoveryRecorder.recordRollbackFailure(
                operationId,
                original,
                application,
                ex
            );

            throw ex;
        }
    }
}
~~~

`RecoveryRecorder` is an application component you implement to write durable recovery logs. The snippet above only shows where to catch errors; add operation metadata, protected DN/aggregate identity, before/after state, and error classification.

If rollback completes normally, callers typically receive the original business exception. If rollback hits a system failure, the transaction exception can surface instead. Never assume a single exception carries enough information to prove the entire directory was restored.

### 7.2. Do Not Swallow Errors or Invoke Rollback a Second Time

Do not do this:

~~~java
try {
    transactionService.moveMember(...);
} catch (Exception ex) {
    log.warn("LDAP failed", ex);
    // Continue and return success to the caller.
}
~~~

And never invoke a second manual rollback after the transaction proxy has already finished rolling back. If recovery is still needed, that is a **new recovery workflow** after reading actual directory state, not re-running an already-finished transaction rollback.

Always preserve:

- The original error that triggered rollback.
- Any error thrown while executing compensation.
- Which operations were confirmed succeeded.
- Which operations returned a clear error response.
- Which operations lost responses and have unknown outcomes.

## 8. Distinguishing Incomplete Rollback from Unverified Rollback

Three useful conclusion levels exist:

| Conclusion Level | What Is Known | Safe to Close Incident? |
|---|---|---|
| `ROLLBACK_REQUESTED` | Transaction manager began processing rollback | No |
| `COMPENSATION_EXECUTED` | Compensating operations ran and returned success on the client path | Not necessarily verified globally |
| `STATE_VERIFIED` | Re-reading the directory shows state matches before-image/recovery target | Can close if no steps remain pending |

A rollback method finishing normally is a positive signal, yet for critical business operations the application should still verify key invariants afterward—especially when replicas, caches, or multiple writers exist.

If rollback throws an exception, never log `ROLLBACK_COMPLETE`. Record `COMPENSATION_FAILED` or `COMPENSATION_UNKNOWN` depending on the error type and create a recovery item.

## 9. Connection Loss While Rollback Is in Progress

This scenario differs from connection loss during forward business operations:

1. Operation A was confirmed by the server.
2. Operation B was confirmed by the server.
3. Operation C failed; transaction requests rollback.
4. Compensation for B is sent to LDAP.
5. The server may have applied compensation for B, but the response was lost.
6. Compensation for A may not have been sent or cannot be sent because the connection is dead.

The resulting state can look like:

~~~text
Operation A: forward applied
Operation B: forward applied
Operation C: known rejected
Compensation B: outcome unknown
Compensation A: not confirmed
Overall state: PARTIAL_OR_UNKNOWN
~~~

You cannot deduce where entries stand from a stack trace. You must reconnect, read data, and reconcile every DN/attribute involved in the workflow.

### 9.1. When the Server Returns a Clear Error Response

If compensating `REMOVE_ATTRIBUTE member=...` returns `noSuchAttribute`, the entry may have lacked that value before compensation, or another writer removed it. Do not automatically treat every `noSuchAttribute` as success; verify desired state and business semantics.

If compensation returns `insufficientAccessRights`, that is an authorization error; do not keep retrying with the same principal. If it returns `noSuchObject`, inspect the DN, parent, renames, and endpoint before deciding how to recover.

## 10. Why Can Concurrent Writers Make Compensation Dangerous?

`ContextSourceTransactionManager` provides no isolation. Another client can modify an entry while transaction A is running.

Example:

~~~text
Initial: description = "Developer"

Transaction A:
  Change description to "Platform Engineer"

Client B:
  Change description to "Engineering Lead"

Transaction A:
  Later step fails
  Compensation writes back "Developer"
~~~

If compensation overwrites using the stale before-image, Client B's valid edit is lost.

This is not a bug unique to the LDAP client. It is a consequence of compensating with a new write operation in a directory without cross-operation isolation.

### 10.1. Reducing Overwrite Risk

- Compensate only the specific attribute/value owned by the workflow.
- Never replace an entire entry from an old snapshot when only one attribute changed.
- Use immutable values or version attributes if supported by the data model.
- Use LDAP Assertion Control (RFC 4528) when supported by the server to require that current state still matches a precondition before editing.
- Whenever current state differs from both the before-image and expected after-image, route to reconciliation/manual review instead of overwriting.
- Partition ownership: avoid having two workflows manage the same attribute/entry without a conflict policy.

Assertion Control does not create a multi-entry transaction; it only lets a single operation execute conditionally if the assertion holds.

## 11. Designing Compensation That Can Be Retried Safely

Not every compensating operation is idempotent. For example:

- A second `ADD_ATTRIBUTE member=X` can fail with attribute-value already exists.
- A second `REMOVE_ATTRIBUTE member=X` can fail with no value to remove.
- `rename oldDn -> newDn` can fail if the entry already moved or the target DN is occupied.
- `unbind` can fail if another writer already deleted the entry.

Before retrying, you must determine **current state** and **target state**.

### 11.1. Reconciliation Pattern for a Single Member Value

The business goal is that `personDn` is no longer present in `oldGroupDn`.

Procedure:

1. Read the group from LDAP over a fresh connection.
2. Inspect the `member` attribute.
3. If the value is already absent, mark compensation as having reached its goal.
4. If the value is still present, check version/ownership and write permissions.
5. Send a conditional removal if supported by the server; otherwise apply the defined conflict policy.
6. Re-read to verify.
7. Persist the outcome alongside the operation ID.

Pseudo-code:

~~~java
public RecoveryResult ensureMemberAbsent(
        Name groupDn,
        String memberDn) {

    GroupSnapshot current = directoryReader.readGroup(groupDn);

    if (!current.members().contains(memberDn)) {
        return RecoveryResult.ALREADY_RESTORED;
    }

    if (!recoveryPolicy.mayModify(current, memberDn)) {
        return RecoveryResult.CONFLICT_REQUIRES_REVIEW;
    }

    directoryWriter.removeMember(groupDn, memberDn);

    GroupSnapshot verified = directoryReader.readGroup(groupDn);

    return verified.members().contains(memberDn)
        ? RecoveryResult.STILL_PRESENT
        : RecoveryResult.RESTORED;
}
~~~

`GroupSnapshot`, `directoryReader`, `directoryWriter`, `recoveryPolicy`, and `RecoveryResult` are application abstractions, not built-in Spring LDAP classes. The goal of this example is illustrating **read first, validate, modify, re-read** instead of blind retries.

## 12. Durable Recovery Journal

The transaction manager holds compensation data for an active transaction, but the application needs a separate mechanism to recover after JVM shutdown, process crashes, or prolonged network outages.

A recovery journal can store:

| Field | Meaning |
|---|---|
| `operation_id` | Unique workflow ID; used as idempotency key |
| `aggregate_key` | Logical key of person/group, not necessarily the raw DN |
| `target_dn_ref` | DN or protected/masked reference for logging |
| `operation_sequence` | Order of the operation in the workflow |
| `operation_type` | `MODIFY`, `BIND`, `UNBIND`, `RENAME` |
| `before_state` | Pre-operation state needed for recovery |
| `desired_state` | Desired business state |
| `forward_status` | `PLANNED`, `APPLIED`, `REJECTED`, `UNKNOWN` |
| `compensation_status` | `NOT_REQUIRED`, `PENDING`, `APPLIED`, `FAILED`, `UNKNOWN` |
| `attempt_count` | Number of recovery attempts tried |
| `last_error` | Error category and sanitized details |
| `updated_at` | Timestamp of last state update |

Never store raw passwords, bind credentials, or full personal profiles in the journal. `before_state` can hold sensitive data; restrict read access, encrypt it, and enforce appropriate retention.

### 12.1. State Machine Example

~~~mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> FORWARD_SENT
    FORWARD_SENT --> APPLIED: response success
    FORWARD_SENT --> REJECTED: response error
    FORWARD_SENT --> UNKNOWN: response lost
    APPLIED --> COMPENSATION_PENDING: rollback requested
    UNKNOWN --> RECONCILIATION_PENDING
    COMPENSATION_PENDING --> COMPENSATED: compensation success
    COMPENSATION_PENDING --> COMPENSATION_FAILED: explicit failure
    COMPENSATION_PENDING --> COMPENSATION_UNKNOWN: response lost
    COMPENSATION_FAILED --> RECONCILIATION_PENDING
    COMPENSATION_UNKNOWN --> RECONCILIATION_PENDING
    RECONCILIATION_PENDING --> STATE_VERIFIED: state matches target
    RECONCILIATION_PENDING --> MANUAL_REVIEW: conflict or unsafe
    RECONCILIATION_PENDING --> COMPENSATION_PENDING: safe retry
    COMPENSATED --> STATE_VERIFIED
    STATE_VERIFIED --> [*]
~~~

This is an illustrative business state machine. Spring LDAP does not automatically generate these states; the application must persist and manage them.

### 12.2. An Outbox Does Not Turn LDAP into an ACID Transaction

You can persist intended changes in a database outbox and let a worker execute the LDAP workflow. This prevents losing **business intent** on process crash and enables controlled retries and reconciliation.

Still, the database outbox and LDAP remain two separate systems. Using an outbox does not create a single shared transaction spanning both the database commit and multiple LDAP operations. The worker must still handle `UNKNOWN`, compensation failures, idempotency, and directory state reconciliation.

## 13. Do Not Blindly Retry After Network Errors

A retry policy must distinguish reads, writes, and compensations:

| Scenario | Policy |
|---|---|
| Search connect failure before sending request | Can retry within limits if deadline permits |
| Modify receives explicit LDAP error response | Fix root cause; do not mechanically retry the exact same request |
| Modify loses response | Re-read state before deciding whether to retry |
| Compensation hits ACL/schema error | Do not keep retrying; fix permissions/schema or escalate to review |
| Compensation loses response | Re-read state before deciding |
| LDAP server reports busy/unavailable | Exponential backoff with jitter, bounded attempts and total time |
| Target DN occupied or entry moved | Reconcile using stable identifier; never overwrite blindly |

Unbounded retries can trigger a retry storm and overload the LDAP server. Non-idempotent write retries can duplicate data or overwrite another client's edits.

### 13.1. Practical Rules

- Enforce an overall deadline for the workflow and per attempt.
- Use exponential backoff with jitter.
- Cap the maximum number of attempts.
- Classify retryable versus non-retryable errors.
- Do not retry after caller cancellation if a write operation has an unknown outcome.
- Log each attempt and response/result code.
- Once retry budget is exhausted, move to `MANUAL_REVIEW` or a recovery queue instead of looping forever.

## 14. Recovery Workflow When the Directory Reconnects

When LDAP comes back online after an outage:

1. **Pause new writes to affected aggregates** while current state is unknown.
2. Query recovery records in `UNKNOWN`, `COMPENSATION_FAILED`, or `COMPENSATION_UNKNOWN`.
3. Connect to the right LDAP endpoint/naming context using a service account authorized to read and recover.
4. Read relevant DNs and attributes over a fresh connection.
5. Compare actual state against `before_state` and `desired_state`.
6. Classify: back at old state, already at target state, intermediate state, or conflict.
7. Execute compensation/retry only if current state permits and will not overwrite out-of-band edits.
8. Re-read after recovery and mark `STATE_VERIFIED`.
9. If safe determination is impossible, leave pending and escalate to an operator.

### 14.1. Reading from the Right Directory Node

If a directory has multiple replicas, reading from an unsynchronized node can return stale data. Reconciliation must account for topology and consistency requirements:

- Read from a writable/authoritative node when required.
- Never treat a stale replica as proof an operation did not apply.
- Record which endpoint/node was queried.
- Wait for replication per policy if workflows depend on replication.
- Never blindly retry across multiple nodes.

## 15. Unbind/Rebind Cases and Temporary DNs

Spring LDAP may move an entry to a temporary DN when executing `unbind` or `rebind`, because reading all attributes to rebuild an entry is not always feasible. On rollback, the executor renames the entry from the temporary DN back to the original DN; on commit, it deletes the entry from the temporary location.

This raises several diagnostic questions when errors occur:

- Is the entry currently at the original DN or the temporary DN?
- Which strategy in the current version generated the temporary DN?
- Does the temporary DN's parent still exist?
- Does the account have permission to rename between the two locations?
- Did another entry claim the original DN before rollback?
- Did post-commit cleanup delete the temporary entry?

Never invent a heuristic to find temporary DNs from default names without checking the actual `TempEntryRenamingStrategy` and configuration. For cleanup failures, use the application's configured strategy to locate and reconcile the exact entry.

## 16. Useful LDAP Result Codes When Diagnosing Compensation

| LDAP Result Code | Name | Common Meaning in Recovery |
|---:|---|---|
| 16 | `noSuchAttribute` | Attribute/value to remove no longer exists |
| 19 | `constraintViolation` | Compensation violates a constraint |
| 20 | `attributeOrValueExists` | Value already present, possibly because the earlier operation succeeded |
| 21 | `invalidAttributeSyntax` | Compensating value has invalid syntax |
| 32 | `noSuchObject` | DN or parent cannot be found |
| 34 | `invalidDNSyntax` | Compensating DN is invalid |
| 49 | `invalidCredentials` | Bind account failed authentication |
| 50 | `insufficientAccessRights` | Lacks permission to execute compensating operation |
| 51 | `busy` | Server temporarily busy |
| 52 | `unavailable` | Directory unavailable |
| 53 | `unwillingToPerform` | Server rejects operation due to policy/constraint |
| 68 | `entryAlreadyExists` | Target DN already exists |

Result codes only describe operations that received a response. When a response is lost, the client does not know the result code—use `UNKNOWN` and re-read state.

## 17. Controlling Permissions So Compensation Can Run

A common design mistake is giving the service account enough permissions for forward business operations while leaving it **short on permissions for reverse operations**.

Examples:

- Allowed to add an entry, but not allowed to delete it.
- Allowed to remove a member from a group, but not allowed to add them back.
- Allowed to rename an entry to a temporary OU, but not allowed to rename it back to the original OU.
- Allowed to edit `mail`, but lacking read permission on the old value needed to compensate.
- Allowed to read an entry, but restricted from reading sensitive attributes.

Therefore, when designing ACLs for a compensable workflow, verify **both forward permissions and compensation permissions** on the exact DNs and attributes.

Never grant directory-wide admin rights just to make rollback easier. Scope permissions to the required OUs and operations, and test with the real service account.

## 18. Failure Injection Testing

Unit tests with mocks can verify exception classification and recovery record writes. However, to validate network limits and LDAP protocol behavior, you need integration tests against an isolated directory or test proxy capable of injecting network faults.

### 18.1. Test Matrix

| Scenario | How to Trigger Error in Test Env | What to Verify |
|---|---|---|
| Business exception after two successful Modifies | Throw runtime exception after second step | Spring calls compensation in reverse order |
| Forward Modify rejected by LDAP | Use under-privileged account or invalid schema | Request gets error response; inspect state per result code |
| Forward response lost | Proxy cuts connection after server receives request | Client records `OUTCOME_UNKNOWN`; re-reads before retrying |
| Rollback connection lost | Cut network after business exception triggers rollback | Does not report `ROLLBACK_COMPLETE`; creates recovery record |
| Compensation rejected by ACL | Revoke test permission for reverse operation | Records `COMPENSATION_FAILED` and reason |
| Compensation response lost | Cut connection after server receives undo operation | Records `COMPENSATION_UNKNOWN`; reconciles |
| Entry renamed by another writer | Second client renames DN between forward and rollback | Does not overwrite; detects conflict |
| Temporary DN cleanup error | Block rename/unbind during cleanup step | Check leftover temporary entry and reconcile |
| Replica lag | Read from lagging node | Do not draw conclusions from stale replica |
| Recovery re-run | Run the same recovery job multiple times | No duplicates or corruption of already-correct state |

### 18.2. Testing Successful Rollback After a Business Error

A basic integration test can verify final group state:

~~~java
@Test
void restoresMembershipWhenLaterStepFails() {
    assertThatThrownBy(() ->
        membershipService.moveMemberAndFail(
            oldGroupDn, newGroupDn, personDn
        )
    ).isInstanceOf(IllegalStateException.class);

    Set<String> oldMembers = directoryReader.readMembers(oldGroupDn);
    Set<String> newMembers = directoryReader.readMembers(newGroupDn);

    assertThat(oldMembers).contains(personDn.toString());
    assertThat(newMembers).doesNotContain(personDn.toString());
}
~~~

`membershipService.moveMemberAndFail(...)` is a test-only method or test fixture designed to throw after the forward operations. `directoryReader` should read using a fresh context, not relying on the transaction-bound `DirContext` just used in the workflow.

This test proves that compensation restored the checked invariants in the test directory. It does not prove every network failure can be rolled back.

### 18.3. Testing Failed Rollback

A separate test should deliberately cause the compensating operation to be rejected—for example, by changing test ACLs or using a test LDAP proxy that rejects the reverse operation.

What to assert:

- Caller receives the version-appropriate transaction/system exception.
- Recovery journal records the operation ID and original error.
- Recovery status is not marked `STATE_VERIFIED`.
- Directory is re-read to identify which steps were applied.
- No automatic retry runs while state remains unverified.
- After fixing ACLs or restoring connectivity, the recovery workflow can re-run safely.

Never rely on a mock throwing an exception to prove whether the LDAP server applied or rejected a request.

### 18.4. Testing Lost Responses

Network fault injection must occur **after the server receives the request but before the client receives the response**. This is the most important scenario for verifying `OUTCOME_UNKNOWN`.

A TCP/TLS proxy or LDAP test harness can simulate this. After the fault occurs:

1. Reconnect.
2. Lookup entry/group.
3. Check whether values changed.
4. Retry only when current state and policy permit.
5. Verify the recovery record transitions to the right state.

A test that merely drops the socket before sending the request fails to reproduce the ambiguity of a lost response.

## 19. Logging, Metrics, and Alerting

A recovery log should describe the operation without exposing directory data:

~~~text
event=ldap.compensation.failed
operationId=7d81a4
workflow=move-membership
step=remove-from-old-group
targetRef=group:developers
forwardStatus=APPLIED
compensationStatus=FAILED
ldapResult=insufficientAccessRights
recoveryRequired=true
~~~

Metrics to collect:

- Number of transaction rollbacks requested.
- Number of compensations completed.
- Number of explicit compensation failures.
- Number of operations with unknown outcome.
- Number of pending recovery jobs.
- Retry counts and manual-review escalations.
- Time from failure to verified state.
- Count of entries remaining at temporary DNs if workflows use temporary DNs.

Never put raw DNs, UIDs, emails, or PII-containing filters into metric labels. Use controlled aliases or hashes/reference IDs; keep detailed diagnostics in access-controlled logs.

### 19.1. When to Alert Immediately

- `OUTCOME_UNKNOWN` on critical write operations.
- `COMPENSATION_FAILED` due to ACL/schema errors.
- Temporary DNs lingering past expiration.
- Continuously growing recovery queue.
- An operation ID retrying repeatedly without converging.
- Multiple transactions editing the same aggregate/entry concurrently.
- Repeated LDAP node disconnects during rollback phases.

Do not alert solely on total exception count. A read-only error can be far less severe than a compensation failure leaving memberships or accounts inconsistent.

## 20. APIs and Caller Responses When Rollback Is Uncertain

If a profile update fails and compensation also fails, never return a message saying "rolled back, data unchanged."

You can return a response with an operation ID for caller tracking:

~~~json
{
  "status": "RECOVERY_REQUIRED",
  "operationId": "7d81a4",
  "message": "Directory update could not be confirmed. Recovery is in progress."
}
~~~

This is an illustrative response contract. Production APIs may return `500` or `503` depending on cause and retryability, while clearly stating **the update outcome is not yet confirmed**.

Never expose internal DNs, LDAP server hostnames, bind DNs, raw diagnostic messages, or before-image data to unauthorized callers.

## 21. When to Use Saga/Reconciliation Instead of Relying Only on the Transaction Manager

Spring LDAP compensation is useful for small workflows whose operations are reversible and whose restoration data can be captured completely. However, if a business flow spans multiple systems, lasts a long time, involves concurrent writers, or must recover across process crashes, design an application-level saga/recovery workflow:

- Each step has an operation ID and durable state.
- Operations are idempotent or conditional.
- Current state can be read and reconciled against before/desired state.
- Bounded retries, backoff, and dead-letter/manual review exist.
- Operators have tooling to inspect and resolve recovery items.
- Audit trails capture which actor/worker ran forward and compensating steps.

If business rules demand strict atomicity across multiple LDAP changes, re-evaluate your modeling: batch changes into a single LDAP Modify request if on the same entry and semantically sound; use a state/flag attribute to represent workflow phases; or choose a transactional storage system. Never use `@Transactional` as a promise of atomicity across multiple LDAP entries.

## 22. Rollback Failure Handling Checklist

| Question | What to Verify |
|---|---|
| Are `ContextSource` and proxy wired right? | Transaction manager uses target; `LdapTemplate` uses transaction-aware proxy |
| Which operations were confirmed by the server? | Separate `APPLIED`, `REJECTED`, `UNKNOWN` |
| Did any operation lose its response? | Never retry before re-reading state |
| Which compensations ran? | Track by sequence and operation ID |
| Was compensation rejected by ACL/schema? | Verify permissions and result code |
| Was the entry's DN changed? | Lookup via stable identifier and check temporary DNs |
| Did another writer edit the same entry? | Compare before-image with current state |
| Was the before-image complete? | Had read access and saved all values needed to restore |
| Was there a cleanup error? | Inspect temporary entries and commit cleanup steps |
| Was the original exception preserved? | Inspect `TransactionSystemException` and cause/application exception |
| Is there a recovery journal? | State persisted durably, not only in memory |
| Are retries idempotent? | Check state before resending |
| Was the directory re-read? | Verified against an authoritative node |
| Any PII/secrets leaked in logs? | No DNs, credentials, or sensitive attributes exposed |
| Was lost response tested? | Fault injected after server received request |
| Did recovery converge? | Close only once state is verified |

## 23. Practice Exercises

### Exercise 1 — Classify Outcomes

A `modifyAttributes` request is sent to LDAP, and the client receives `CommunicationException`. Classify the result as `KNOWN_REJECTED`, `KNOWN_APPLIED`, or `OUTCOME_UNKNOWN`? List the steps required before retrying.

### Exercise 2 — Reverse-Order Compensation

A workflow executes `bind` on a new entry, `modifyAttributes` on a group, and `rename` on an entry. The final step throws an exception. List the compensation order used by the default operation manager and describe one reason each compensating step could fail.

### Exercise 3 — Lost Response During Rollback

Operation B was applied. During rollback, compensation for B is sent, but the response is lost. Why can you not conclude B was restored? Design a read query to verify state.

### Exercise 4 — Concurrent Writers

Transaction A changes `description`; client B changes `description` before A rolls back. Why might A's compensation overwrite B's data? Propose using attribute ownership or Assertion Control to mitigate the risk.

### Exercise 5 — Temporary DNs

An `unbind` is moved to a temporary DN. Rollback loses connectivity before renaming back. Describe how to locate the temporary entry per configured strategy, verify its attributes, and decide on safe recovery.

### Exercise 6 — Exception Diagnostics

A caller receives `TransactionSystemException`. Identify how to extract both the original application exception and the rollback system exception, and how to log both in the recovery journal without losing the root cause.

### Exercise 7 — Recovery Journal

Design a table storing operation ID, DN reference, before-state, desired-state, forward status, compensation status, attempt count, and last error. Explain how to protect sensitive data in before-state.

### Exercise 8 — Failure Injection

Write an integration test plan for three scenarios: LDAP rejects compensation, forward Modify response is lost, and compensation response is lost. For each case, specify the journal states and reconciliation steps.

### Exercise 9 — Idempotent Compensation

A compensation removing a member from a group might run multiple times. Design a workflow that checks membership before sending Modify and re-reads afterward. How do you handle the case where another client already modified the entry?

### Exercise 10 — Choosing a Recovery Architecture

A workflow updates LDAP and a database, can run for several minutes, and must resume after a JVM restart. Why does wrapping both resources in one `@Transactional` not guarantee XA? Propose a saga/outbox with operation IDs and reconciliation.

## 24. Conclusion and References

`ContextSourceTransactionManager` provides **client-side compensating transactions**: Spring LDAP records pre-operation state for modifying operations and attempts to restore it using reverse operations. This mechanism is helpful, but it is not an ACID transaction. Network failures can eliminate rollback capability entirely; losing a response after sending Modify leaves the client unable to tell whether the request applied; concurrent writers can cause compensation to overwrite newer data.

When rollback or a compensating operation fails, preserve the business error and rollback error separately, mark `UNKNOWN` whenever certainty is impossible, reconnect, and read the directory to reconcile. Retry only after verifying current state and confirming compensation is safe. For critical or long-running workflows, use a durable recovery journal, idempotency, reconciliation, metrics, and manual-review procedures.

Official references:

- [Spring LDAP — ContextSourceTransactionManager API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html)
- [Spring LDAP — DefaultCompensatingTransactionOperationManager API](https://docs.spring.io/spring-ldap/reference/4.0/api/java/org/springframework/transaction/compensating/support/DefaultCompensatingTransactionOperationManager.html)
- [Spring LDAP — UnbindOperationExecutor API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/transaction/compensating/UnbindOperationExecutor.html)
- [Spring LDAP — ModifyAttributesOperationExecutor API](https://docs.spring.io/spring-ldap/reference/4.1-SNAPSHOT/api/java/org/springframework/ldap/transaction/compensating/ModifyAttributesOperationExecutor.html)
- [Spring Framework — TransactionSystemException API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/TransactionSystemException.html)
- [Spring Framework — PlatformTransactionManager API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/PlatformTransactionManager.html)
- [RFC 4511 — LDAP Modify operation and response semantics](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528)
