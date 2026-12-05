# Compensating Transactions Fail to Recover Completely on Failure

In **Spring Data LDAP**, a service may execute multiple repository or `LdapTemplate` operations to update entries, memberships, and directory structure. Spring LDAP's `ContextSourceTransactionManager` supports client-side compensating transactions: the library records state before each operation and runs inverse operations when Spring requests a rollback.

This mechanism recovers from many routine business errors, yet it does not create an ACID transaction on the LDAP server. The server knows nothing of transaction boundaries, does not lock entries for transactions, and maintains no commit log for clients to recover after a JVM crash. Network drops, process crashes, concurrent updates, permission changes, or failures during the commit/rollback phase itself can all leave the directory only partially recovered.

This lesson shows how to recognize those scenarios, determine the true state of directory data, and build controlled reconciliation and recovery workflows. The core principle is **never confuse requesting a rollback with proof that the rollback succeeded**.

After this lesson, you can:

- Describe Spring LDAP's recording, preparation, commit, and rollback phases.
- Distinguish a verified rollback, a failed rollback, and an indeterminate outcome.
- Analyze failure windows for `bind`, `unbind`, `rebind`, `rename`, and `modifyAttributes`.
- Pinpoint root causes across network failures, process crashes, ACLs, schemas, DN collisions, and concurrent writes.
- Understand why a compensating operation can overwrite another client's valid change.
- Design an operation journal, reconciliation workflow, and manual recovery procedure.
- Test step-by-step fault injection and verify final directory state.

## 1. What Does Incomplete Compensating Transaction Recovery Mean?

A transaction is considered fully recovered when post-rollback directory state matches pre-transaction business state across the data the application owns. With LDAP compensating transactions, this succeeds only if every compensating operation was recorded, the client can still reach the server, the inverse operation remains valid, and no other actor mutated related state.

Common symptoms:

- Service throws an exception after writing one or more entries.
- Spring triggers a rollback or raises an error during rollback.
- An entry was renamed to a temporary DN and never moved back to its original DN.
- A new entry was bound at the original DN while the old entry remains in a staging subtree.
- An attribute was modified yet the inverse modification was rejected.
- Some operations were undone while others remained applied.
- The JVM crashed mid-transaction; on restart, the directory retains intermediate state while the transaction manager has lost its in-memory operation stack.
- The client hits a timeout and cannot tell whether the final operation applied.

### 1.1. Distinguishing Three Outcomes

| Outcome | What Can Be Concluded | Status the App Should Record |
| --- | --- | --- |
| Confirmed rollback | Required compensating operations returned success and subsequent state was verified | COMPENSATED |
| Clear rollback failure | A compensating operation returned a deterministic error, e.g., insufficient access or DN conflict | COMPENSATION_FAILED |
| Indeterminate outcome | Connection drop/timeout when the compensating operation may have reached the server | UNKNOWN or RECONCILIATION_REQUIRED |

Never infer `COMPENSATED` merely because a method threw an exception. That exception may be the original business failure; the subsequent rollback operation may also fail. Likewise, do not treat every rollback error as proof the directory is definitely still wrong: the response may have been lost after the server executed the operation.

### 1.2. A Simple Example

An application creates an employee and adds them to a group:

~~~text
1. bind uid=lan,ou=people
2. modify cn=engineering,ou=groups
3. publish "employee-created" event
~~~

If step 2 fails, Spring attempts to unbind the entry created in step 1. However, if the server deleted the entry and the compensation response was lost, the application cannot determine state from the exception alone. If step 3 already published an event to a message broker, rolling back LDAP does not retract that event either.

Compensating transactions coordinate only LDAP operations recorded through the proxy. They do not automatically undo side effects in external systems.

## 2. How Spring LDAP Records and Undoes Operations

`ContextSourceTransactionManager` is a `PlatformTransactionManager`. It pairs with `TransactionAwareContextSourceProxy` so modifying operations flowing through `LdapTemplate` are recorded inside the transaction.

Within a transaction, each operation can pass through four phases:

1. **Recording:** reads/captures metadata needed to build the compensating operation.
2. **Preparation:** executes the initial operation or moves the entry into a temporary state.
3. **Commit:** completes pending cleanup, such as deleting an entry moved to a temporary DN.
4. **Rollback:** executes inverse operations to attempt restoring initial state.

### 2.1. Supported Operations

| LDAP Operation | Preparation | Commit | Rollback |
| --- | --- | --- | --- |
| `bind` | Creates entry at target DN | No additional action | Unbinds the newly created entry |
| `rename` | Changes DN | No additional action | Renames back to original DN |
| `unbind` | Renames original entry to temporary DN | Deletes entry at temporary DN | Renames entry back to original DN |
| `rebind` | Renames old entry to temporary DN | Binds new entry at original DN, then deletes temporary entry | Renames old entry back to original DN |
| `modifyAttributes` | Applies attribute modifications | No additional action | Sends inverse modifications |

Not every operation is handled via delete-and-recreate. `unbind` and `rebind` use a temporary DN because the client might not be able to read every attribute of an entry to reconstruct it faithfully. For `modifyAttributes`, Spring LDAP builds compensating `ModificationItem` entries from state captured prior to the operation.

### 2.2. The Operation Manager Maintains a Compensation Stack

The default implementation `DefaultCompensatingTransactionOperationManager` maintains a stack of `CompensatingTransactionOperationExecutor` instances and runs rollback in reverse order of the recorded operations.

Example:

~~~text
Preparation:
  A. bind user
  B. modify group
  C. rename profile

Rollback in reverse order:
  C. rename profile back to old DN
  B. restore group
  A. unbind user
~~~

Reverse ordering handles stack-style dependencies. However, it provides no isolation and does not guarantee every inverse operation will succeed. When one rollback step fails, inspect the specific exception/logs and reconcile the directory; never assume remaining steps finished.

### 2.3. Transaction Manager and Proxy Must Share the Same `ContextSource`

Critical wiring:

~~~text
Root ContextSource
       |
       +----------------------> ContextSourceTransactionManager
       |
       +--> TransactionAwareContextSourceProxy
                    |
                    v
                LdapTemplate
                    |
                    v
              LDAP operations
~~~

`ContextSourceTransactionManager` takes the root `ContextSource`. `LdapTemplate` takes the `TransactionAwareContextSourceProxy` wrapping that exact `ContextSource`. The proxy holds the `DirContext` for the transaction and intercepts modifying operations.

If `LdapTemplate` uses a different context source, or some calls hit the unwrapped context source / raw JNDI context, those calls fall outside the compensating transaction.

### 2.4. Transactions Should Wrap Business Use Cases

Transaction boundaries normally sit on the service method executing a use case:

~~~java
@Service
public class EmployeeProvisioningService {

    private final LdapTemplate ldapTemplate;

    public EmployeeProvisioningService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Transactional(transactionManager = "ldapTxManager",
                   rollbackFor = Exception.class)
    public void provision(EmployeeEntry employee) throws Exception {
        ldapTemplate.create(employee);
        addEmployeeToDefaultGroup(employee);
        updateProvisioningMarker(employee);
    }
}
~~~

This illustrates the service boundary. `ldapTemplate` must be wired through the transaction-aware proxy sharing the manager's target `ContextSource`. `rollbackFor = Exception.class` makes policy explicit when methods can throw checked exceptions; with Spring's default rule alone, checked exceptions do not trigger rollback automatically.

Never catch an exception and return a normal success value inside a transactional method if you still want rollback:

~~~java
@Transactional(transactionManager = "ldapTxManager")
public boolean provision(EmployeeEntry employee) {
    try {
        ldapTemplate.create(employee);
        updateGroups(employee);
        return true;
    } catch (DataAccessException ex) {
        log.error("Provision failed", ex);
        return false; // Spring sees a normal return
    }
}
~~~

Here, the exception was swallowed and the method returned normally. If local handling is needed, mark the transaction rollback-only using Spring's mechanism or rethrow the exception across the transactional boundary. Also remember self-invocation within the same bean bypasses the transaction proxy.

## 3. Why Can Rollback Fail to Restore State Completely?

Compensating rollback is a fresh sequence of LDAP operations. It is subject to every network, ACL, schema, naming context, and concurrency condition of normal operations.

### 3.1. Connection Loss Before or During Rollback

~~~text
Application                  LDAP server
    |                            |
    | 1. bind / modify            |
    |---------------------------->|
    |                            | Applied
    |<----------------------------|
    |         success             |
    |                            |
    | 2. business error           |
    |                            |
    | 3. compensation             |
    |---------------------------->|
    X       connection lost       |
                                 |
~~~

The server has no awareness of Spring's transaction. If the connection drops, the manager cannot ask the server to abort an open transaction. For a compensating operation already sent whose response was lost, the client cannot tell whether it ran.

### 3.2. JVM Crash Loses the In-Memory Operation Stack

The default operation manager keeps executors in memory. If the process is killed after preparation modified the directory but before commit/rollback, the executor stack is not automatically recovered on restart.

Example:

~~~text
T0: rename uid=lan -> uid=lan_temp
T1: JVM crash
T2: application restarts
T3: no transaction stack remains in new process
T4: entry still resides at uid=lan_temp
~~~

This is why critical workflows need a durable application-managed operation journal. Never treat the in-memory transaction manager as a durable recovery log.

### 3.3. Concurrent Writers Mutate the Same Entry

Spring LDAP does not provide transaction isolation. Another client can observe intermediate state and modify the same entry:

~~~text
T0 App A: rename uid=lan -> uid=lan_temp
T1 App B: bind new uid=lan
T2 App A: rollback rename uid=lan_temp -> uid=lan
T3 Server: rejects because DN uid=lan already exists
~~~

App A's rollback fails even though its compensating request is syntactically valid. Another transaction altered the precondition needed to restore state.

### 3.4. ACLs or Schema Change Mid-Transaction

An operation can succeed during preparation while its inverse is rejected:

- The service account has permission to rename into staging, but lacks permission to rename back into the original OU.
- An administrator modifies ACLs mid-transaction.
- Schema/`objectClass` changes invalidate an earlier attribute value.
- The temporary DN resides in a naming context that disallows the expected move.
- Service account credentials expire or lock out.

Do not test only with a Directory Admin bind account. Test with minimal production-equivalent permissions across preparation, commit, and rollback.

### 3.5. Target DN Occupied or Entry Moved

Rollback of `rename` requires the original DN to remain unoccupied. If another client creates an entry at that DN or another process moves the staged entry, the reverse rename fails.

For `rebind`, commit has multiple steps: creating the new entry at the original DN and deleting the old entry at the temporary DN. If one step succeeds and the next fails, the directory holds both the new entry and the old staged copy.

### 3.6. Inverse Operations Are Not True Mathematical Inverses

A compensating operation is constructed from state read prior to the operation. It is not a pure mathematical inverse independent of intervening mutations.

Example:

~~~text
Initial: mail = old@example.org
App A:   REPLACE mail = new@example.org
App B:   REPLACE mail = other@example.org
App A rollback: REPLACE mail = old@example.org
~~~

App A's rollback overwrites App B's valid update. The directory ends up matching A's starting snapshot while silently losing B's newer update.

For multi-valued attributes, adding/removing individual values has different semantics from replacing the whole attribute. For server-managed operational attributes, clients cannot accurately restore prior values.

### 3.7. Side Effects Outside LDAP

`ContextSourceTransactionManager` coordinates only LDAP operations through the managed context. It never rolls back:

- JDBC writes.
- HTTP calls to other services.
- Published messages.
- Sent emails/notifications.
- File/object storage updates.
- Audit events in external systems.

If a use case touches LDAP and external systems, design an application workflow/saga tracking per-resource state.

## 4. Failure Windows by LDAP Operation

### 4.1. `bind`

Preparation creates a new entry. Rollback uses `unbind` to remove it.

| Failure Window | Possible State |
| --- | --- |
| Error before `bind` reaches server | Entry does not exist yet |
| `bind` succeeds, subsequent step fails | New entry needs to be removed |
| Compensating `unbind` rejected by ACL | New entry still remains |
| Compensating `unbind` times out | Unknown whether entry remains or was deleted |
| Another client modifies entry before rollback | `unbind` may delete data added by another client |

Before concluding an entry should be deleted, verify its DN, business ID, and operation ID. Never delete an entry solely because its DN matches the initial request.

### 4.2. `unbind`

Preparation renames the original entry to a temporary DN. Commit deletes the temporary entry; rollback renames it back to the old DN.

| Failure Window | Possible State |
| --- | --- |
| Rename to temporary DN fails | Entry likely remains at original DN |
| Rename succeeds, JVM crashes | Entry sits at temporary DN |
| Rollback rename back to old DN hits collision | Entry remains in staging; original DN belongs to another entry |
| Commit `unbind` times out | Temporary entry may remain or already be deleted |
| ACL changes before commit | Temporary entry remains despite incomplete transaction |

Never schedule a cron job to delete every entry ending in `_temp`. A temporary suffix alone does not prove the entry was committed for deletion.

### 4.3. `rebind`

Preparation preserves the old entry at a temporary DN. Commit binds the new entry at the original DN and unbinds the temporary entry. Rollback attempts to return the old entry to the original DN.

| Failure Window | Possible State |
| --- | --- |
| Rename of old entry fails | Old entry likely remains at original DN |
| Rename succeeds, bind of new entry fails | Old entry sits at temporary DN |
| Bind of new entry succeeds, unbind of old entry fails | New entry exists at original DN and old entry remains in staging |
| Rollback rename of old entry hits collision | Old entry cannot return to original DN |
| Response lost after bind/unbind | State must be re-read from server |

`rebind` involves multiple steps during commit. When commit fails, never assume the manager automatically recovered earlier steps.

### 4.4. `rename`

Preparation renames the entry from source DN to target DN; rollback renames it back.

Rollback can fail if:

- The source DN was reused.
- The target DN no longer exists.
- Another client moved the entry further.
- ACLs forbid reverse rename.
- The rename crossed an unsupported naming context/server boundary.
- The entry has children causing the directory to reject non-leaf moves.

Before retrying, read both source and target DNs and compare stable identifiers if available.

### 4.5. `modifyAttributes`

Preparation applies changes; rollback sends compensating `ModificationItem` entries generated from prior state.

Risks:

- Original values could not be read completely.
- Multi-valued attributes mutated concurrently.
- Another client modified the same attribute.
- The inverse modification violates current schema or ACLs.
- Server-managed operational attributes cannot be restored by clients.
- The inverse operation's response was lost.

Do not assume modify rollback always replaces the entire entry back to its initial snapshot. The executor builds compensating modifications per operation; exact behavior depends on modification type and recorded state.

An LDAP `ModifyRequest` can carry multiple `ModificationItem`s, and the server applies that list atomically per RFC 4511. Thus, a single Modify request not acknowledged as successful by the server should not be described as restoring some attributes while skipping others. Partial states occur across **multiple separate `ModifyRequest`s** within a transaction, or when the client loses a response and cannot tell whether a request applied.

## 5. Commit Failures Can Also Leave Intermediate State

Many applications focus solely on rollback failures. Yet commit itself can issue new LDAP operations, especially for `unbind` and `rebind`.

Example `rebind` commit:

~~~text
Old entry already at temporary DN
        |
        v
Bind new entry at original DN
        |
        v
Unbind old entry at temporary DN
~~~

If the new bind succeeds while unbinding the temporary entry fails:

- The original DN holds the new entry.
- The temporary DN still holds the old entry.
- The caller receives a commit error.
- Retrying the entire use case hits `entryAlreadyExists` or triggers duplicate side effects.

For `unbind`, commit deletes the temporary entry. If the server deleted the entry and the response was lost, the caller cannot tell whether commit finished. Once deleted, an entry cannot be restored via rename.

### 5.1. Distinguishing Business Failures from Commit Failures

| Error Category | Meaning | Action |
| --- | --- | --- |
| Exception in service before commit | Spring may start rollback per rollback rules | Verify compensation outcome |
| Exception in compensating operation | Rollback not fully confirmed | `COMPENSATION_FAILED` or `UNKNOWN` |
| Exception during commit cleanup | Initial operation may be partially applied | Reconcile before retrying |
| Timeout after commit operation | Server may already have completed | Reconcile real state |

Spring's transaction status tracks framework orchestration. It is not a per-entry LDAP recovery inventory. Persist separate business workflow state if the use case must survive crashes.

## 6. Common Symptoms and Root Causes

| Symptom | Possible Cause | Evidence to Collect |
| --- | --- | --- |
| Entry remains in staging OU | JVM crash, failed rollback rename, commit never ran | Temporary DN, operation ID, audit log, entry UUID |
| Original DN has new entry, staging still has old entry | Incomplete `rebind` commit | Compare stable IDs and attributes |
| Rollback rename gets `entryAlreadyExists` | Another client recreated original DN | Look up both source and destination |
| Modify rollback fails with `insufficientAccessRights` | ACL changed or missing permission | Bind identity, effective ACLs, LDAP result code |
| Modify rollback hits schema error | Schema changed or invalid inverse modification | Attribute syntax/`objectClass`/schema version |
| Connection reset during rollback | Network, server restart, load balancer timeout | Trace ID, timestamp, server audit |
| Only part of subtree processed | Recursive delete spans multiple operations | List of DNs by depth and operation sequence |
| Service returns error yet data changed | Operation succeeded, response lost | Re-read authoritative directory |
| Search surfaces temporary entry | Staging lies inside search base or broad ACL | Base DN, scope, filter, and referrals |
| Rollback never ran despite exception | Exception caught, checked exception outside rollback rules, proxy bypassed | Call path, annotations, transaction logs |

### 6.1. Never Diagnose from Message Text Alone

Spring LDAP translates JNDI exceptions into `DataAccessException` or specialized subclasses. Log message strings alone cannot distinguish:

- Explicit LDAP result codes.
- Timeouts before sending the request.
- Timeouts after the request reached the server.
- Errors during context close.
- Transaction proxy/wiring bugs.

Record exception class, cause chain, LDAP result code if present, operation type, and phase. Never log bind passwords, full entries, or sensitive raw attributes.

## 7. Designing an Operation Journal for Crash Recovery

The built-in transaction manager tracks operations to roll back within the current transaction's lifetime. To survive JVM crashes, maintain a durable application-level journal.

An operation record might store:

| Field | Purpose |
| --- | --- |
| `operationId` | Unique identifier for the use case |
| `stepId` | Workflow step identifier |
| `directoryId` | Logical directory being updated |
| `operationType` | `bind`, `unbind`, `rebind`, `rename`, `modify` |
| `targetIdentity` | Stable business ID/`entryUUID`/`objectGUID` if available |
| `sourceDn` / `targetDn` | Pre- and post-operation DNs, encrypted/redacted as needed |
| `beforeFingerprint` | Fingerprint of fields needed for recovery |
| `desiredFingerprint` | Fingerprint of desired state |
| `phase` | `PREPARED`, `APPLIED`, `COMPENSATING`, `UNKNOWN`, etc. |
| `attempt` | Execution/compensation attempt count |
| `lastResultCode` | Most recent LDAP result code |
| `updatedAt` | Timestamp of last update |

You do not need to store full LDAP entries in the journal. Persist only the minimum needed for reconciliation and recovery, obeying data-protection policies. If storing snapshots, encrypt them and restrict access.

### 7.1. Application-Layer State Machine

~~~text
RECEIVED
   |
   v
IN_PROGRESS
   |
   +---- commit confirmed --------> COMPLETED
   |
   +---- business failure --------> ROLLBACK_REQUESTED
                                      |
                                      v
                               COMPENSATING
                                 /      \
                                /        \
                     all verified      failure/timeout
                           |                |
                           v                v
                     COMPENSATED       RECONCILIATION_REQUIRED
                                            |
                                            v
                                      RECONCILING
                                       /   |    \
                                      /    |     \
                                  RESTORED PARTIAL UNKNOWN
                                     |      |      |
                                     v      v      v
                                  RECOVERED MANUAL_REVIEW
~~~

These states belong to your application journal, not an enum built into `ContextSourceTransactionManager`.

### 7.2. Recording Journal Entries Before and After Each Step

A workflow can:

1. Record `IN_PROGRESS` with the operation ID.
2. Record step `PREPARED` with DN/identity before sending the LDAP request.
3. Execute the operation.
4. On success, record `APPLIED`.
5. On lost response, record `UNKNOWN`.
6. If rollback is needed, record `COMPENSATING` before sending the inverse operation.
7. Record `COMPENSATED` only after success response and read-back verification.

The journal and LDAP share no atomic transaction. A crash can still happen between writing the journal and calling LDAP, or between LDAP success and updating the journal. Reconciliation remains essential.

## 8. Reconciliation Workflow When Rollback Is Incomplete

Reconciliation determines actual directory state and decides whether to resume compensation, finish forward progress, or escalate to manual handling.

### 8.1. Step 1: Prevent Competing Mutations

- Pause sync jobs or retries touching the same logical resource if feasible.
- Acquire an application lock keyed by business key if supported by your architecture.
- Never lock the entire directory when only one DN is affected.
- Record the timestamp and server endpoint inspected.

Application locks do not replace LDAP-side transaction isolation. They only reduce contention among writers participating in that lock mechanism.

### 8.2. Step 2: Gather Actual State

For each target, inspect:

- Original DN.
- Temporary/staging DN if applicable.
- Stable identifier such as `entryUUID` or `objectGUID` if provided by the server.
- Relevant domain attributes.
- Operational timestamps/versions if available and their semantics are understood.
- DN references in groups or other entries.
- Directory server audit logs if available.

Never check only `exists(DN)`. A DN may have been reused by a different entry.

### 8.3. Step 3: Classify by Observed State

| Original DN | Temporary DN | Identity Evidence | Resolution Path |
| --- | --- | --- | --- |
| Old entry present | Absent | ID matches | Likely recovered; verify attributes and references |
| Absent | Old entry present | ID matches | Entry still staged; consider renaming back or finishing commit per journal |
| New entry present | Old entry present | Two distinct IDs | Incomplete `rebind` commit; delete neither before confirming policy |
| Different entry present | Old entry present | Distinct IDs | DN conflict; isolate for manual handling |
| Absent | Absent | Audit confirms delete completed | May mark complete if business logic confirms |
| Absent | Absent | No evidence | `UNKNOWN`; inspect audit/replication logs or manual review |

### 8.4. Step 4: Choose Recovery vs. Forward Completion

Restoring the old state is not always the right choice. For example:

- If an account deletion was approved and the delete commit actually succeeded, mark `COMPLETED`.
- If the transaction failed before commit and the original entry sits in staging, rename it back to the old DN.
- If the old DN was reused, never rename over the new entry.
- If both old and new entries exist, decide which to keep based on the operation journal and business ID.

Every decision requires authorized logic or personnel, justification, and an audit trail.

### 8.5. Step 5: Verify After Remediation

After any corrective operation:

1. Re-read source and target DNs.
2. Verify stable ID and business attributes.
3. Verify group memberships and DN references.
4. Run business searches with real base and scope.
5. Confirm no unexpected staging entries remain.
6. Update the journal to `RECOVERED` or `MANUAL_REVIEW`.

Close the incident only after state is verified, not merely because an LDAP call returned success.

## 9. Handling Remaining Staging Cases

### 9.1. Unbound Entry Still Sitting at a Temporary DN

Check:

- Is the original DN currently empty?
- Does the temporary DN carry the original entry's stable identity?
- Does the operation journal indicate commit or rollback?
- Does the service account have permission to rename back?
- Has another client created a new entry at the original DN?

If the original DN is empty and identity matches the old entry, rename it back under an approved recovery procedure. If the original DN already exists, never overwrite or unbind it automatically.

### 9.2. `rebind` Leaves Both New and Old Copies

Inspect contents and stable IDs:

~~~text
Original DN:
  uid=lan,ou=people
  employeeNumber=E-104
  mail=lan.new@example.org

Staging DN:
  uid=lan_temp,ou=tx-staging
  employeeNumber=E-104
  mail=lan.old@example.org
~~~

If both share the same business identity, check whether the request was in commit or rollback. Never delete the staging entry until confirming the new original copy is accepted and all references match.

### 9.3. Multiple `ModifyRequest`s in a Transaction Are Only Partially Compensated

Compare each separate `ModifyRequest` executed by the transaction:

| Separate Operation | Before Value | After Preparation | After Rollback |
| --- | --- | --- | --- |
| Modify #1: `mail` | `old@example.org` | `new@example.org` | `old@example.org` |
| Modify #2: `telephoneNumber` | `100` | `200` | `200` |
| Modify #3: `description` | `staff` | `staff-reviewed` | `staff` |

This illustrates three separate `ModifyRequest`s in one transaction: compensation for #1 and #3 is verified, while #2 did not restore. A single Modify request with multiple `ModificationItem`s remains atomic per LDAP; never assume a rejected single Modify applied half its items. Check the transaction log and server audit before issuing follow-up modifications. For multi-valued attributes, compare value sets and semantics; never replace all values blindly when another client made valid edits.

## 10. Why Must Compensation Never Be Blindly Auto-Retried?

Compensating operations may be non-idempotent or unsafe once state changes.

Examples:

- A second rename back to the old DN may fail with `noSuchObject` because the entry already returned.
- A second compensating `unbind` may fail with `noSuchObject` or accidentally delete a newly created entry if the DN was reused.
- A second inverse `modify` may overwrite another client's later change.
- A second compensating `bind` may hit `entryAlreadyExists`.

Before every retry:

1. Read current state.
2. Verify identity and operation ID.
3. Check whether compensation's desired state is already met.
4. Verify DN/ACL/schema preconditions.
5. Dispatch the operation only if current state still permits it.
6. Re-read afterward to confirm.

If the server supports LDAP Assertion Control, applications can implement conditional updates/renames. However, `ContextSourceTransactionManager` does not automatically turn every compensation into a conditional operation; that logic must be built and tested separately.

## 11. Configuration and Wiring Mistakes That Prevent Rollback

Not every failure to restore an entry is a server error. Sometimes the transaction manager was never enlisted in the operation.

| Misconfiguration / Broken Call Path | Consequence |
| --- | --- |
| `LdapTemplate` uses root `ContextSource` instead of transaction-aware proxy | Modifying operations are not intercepted properly |
| Manager uses a different `ContextSource` than template | Transaction binds to a different resource |
| A DAO creates `InitialDirContext` directly | Operations bypass the proxy |
| Repository uses a different template | Repository writes sit outside the expected transaction |
| Service calls transactional method via self-invocation | Spring proxy is bypassed |
| Exception is caught and swallowed | Method exits normally with no automatic rollback |
| Checked exception excluded from rollback rules | Transaction commits under default rollback rules |
| Multiple transaction managers exist, only one specified | Only resources bound to that manager are coordinated |

### 11.1. Verifying Wiring

Checklist:

- Manager and `LdapTemplate` target the exact same underlying `ContextSource`.
- `LdapTemplate` receives `TransactionAwareContextSourceProxy`.
- `ContextSourceTransactionManager` receives the target `ContextSource`.
- Repositories are built from that same `LdapTemplate`/`ContextSource` configuration.
- `@Transactional` sits on methods invoked through the Spring proxy.
- `rollbackFor` covers the relevant exception types.
- No raw JNDI contexts or second connection sources appear in the same workflow.

### 11.2. Checking Transaction Boundaries

Overly broad transactions hold contexts longer and widen the window for intermediate state. Avoid HTTP calls, user prompts, file transfers, or slow work inside LDAP transactions.

When a use case spans multiple systems, split it into a workflow with explicit steps and states. Never wrap LDAP, JDBC, HTTP, and a message broker in one `@Transactional` expecting them to roll back together.

## 12. Recursive Delete and Subtree Staging

Deleting a subtree usually executes a depth-first sequence of deletes; standard LDAP Delete removes only leaf entries. With `DefaultTempEntryRenamingStrategy`, temporary entries remain inside the source tree with renamed RDN suffixes. Parent entries may still retain children and fail to rename/delete in the intended order.

For transactions creating/deleting subtrees, Spring LDAP documents `DifferentSubtreeTempEntryRenamingStrategy` to move temporary entries into a dedicated pre-existing staging subtree.

Even with a staging subtree:

- ACLs must allow renaming/moving into staging and back.
- Temporary DNs must avoid collisions.
- Search filters/bases must prevent temporary entries from leaking into normal queries.
- Crash reconciliation is still required.
- The server must support moving/ModifyDN within that naming context.

Never treat switching strategies as a guarantee of complete rollback. The strategy only chooses temporary DNs; it provides no durable journal, isolation, or automatic crash cleanup.

## 13. Operational Runbook for Compensation Failures

Follow a practical runbook sequence:

### 13.1. Preserve Evidence

- Record operation ID, trace ID, transaction manager, and logical directory.
- Capture exception/cause chains and LDAP result codes.
- Record timestamps for start, preparation, and commit/rollback attempts.
- Log policy-redacted source/target DNs.
- Gather server audit logs and replication status if available.
- Never delete staging entries before capturing snapshots/reconciling.

### 13.2. Contain Blast Radius

- Identify all entries and attributes touched by the transaction.
- Identify other clients/jobs that may have written to the same DNs.
- Pause automatic retries for the affected operation ID.
- Check side effects in JDBC, message brokers, and external systems.

### 13.3. Assess State

- Look up original DN, temporary DN, and target DN.
- Compare stable identities.
- Compare pre/post attributes against the journal.
- Inspect references and memberships.
- Identify which server/replica was read and check replication lag.

### 13.4. Execute Remediation

- If state is already valid, update the journal once read-back evidence is recorded.
- If safe compensation is possible, run small, logged steps and verify each outcome.
- On DN conflicts or ambiguous identity, escalate to manual review.
- If completing forward progress instead, verify business approval first.
- Never run a blanket cleanup script over all staging entries.

### 13.5. Close the Incident

- Re-read data after remediation.
- Verify business searches and group references.
- Update the journal/audit trail.
- Document root cause and failure window.
- Add a reproducing integration test.
- Re-enable retries/jobs only once state is unambiguous.

## 14. Designing Durable Workflows Instead of Long Transactions

For critical flows, model each step explicitly as a workflow:

~~~text
Provision employee
    |
    v
Create LDAP entry
    |
    v
Verify LDAP entry
    |
    v
Add group membership
    |
    v
Verify membership
    |
    v
Publish completion event
~~~

Each step carries:

- Operation ID and step ID.
- Pre/post state.
- Dedicated retry policy.
- Dedicated compensation logic.
- Reconciliation query.
- Timeouts and escalation rules.

Example workflow state table:

| Step | State | Compensation |
| --- | --- | --- |
| Create person | APPLIED | Delete exact entry if identity still matches |
| Add membership | UNKNOWN | Read membership, then decide |
| Update profile | NOT_STARTED | None needed |
| Publish event | NOT_STARTED | None needed |

If membership failed to apply, the workflow retries that step after verifying state. If safe recovery is impossible, transition to `MANUAL_REVIEW` and preserve evidence. This is an application-level saga/workflow, not a built-in durable saga feature of Spring LDAP.

### 14.1. Operation Journal and Outbox

When publishing events after LDAP updates:

- Persist the intent/event in a durable outbox.
- Emit events only after LDAP state is verified per policy.
- Enforce consumer idempotency keys.
- Reconcile between the outbox and the directory.

An outbox does not form a shared transaction with LDAP. It captures intent and supports safe re-delivery, while crashes between LDAP writes and outbox updates still require handling.

### 14.2. Limits with JDBC

Spring LDAP 4.0 removed the legacy JDBC Transaction Integration. Never assume `@Transactional` on a service merges LDAP and JDBC into an atomic transaction. When a use case spans both resources, use explicit workflows/journals, conditional retries, and clear compensations.

## 15. Logging, Metrics, and Alerting

Log per operation rather than only a stack trace at request exit.

Useful fields:

- `operationId`, `stepId`, `traceId`.
- `directoryId`, `operationType`.
- `phase`: `RECORD`, `PREPARE`, `COMMIT`, `ROLLBACK`, `RECONCILE`.
- Redacted DN or reference ID.
- LDAP result code and exception class.
- Attempt number and latency.
- Stable identity/fingerprint if permitted.
- Read-back outcome and final state.

Recommended metrics:

| Metric | Meaning |
| --- | --- |
| `ldap_compensation_attempt_total` | Total compensating operations attempted |
| `ldap_compensation_failure_total` | Failed compensations |
| `ldap_compensation_unknown_total` | Operations ending with indeterminate outcomes |
| `ldap_staging_entry_count` | Detected staging entries |
| `ldap_reconciliation_backlog` | Workflows awaiting reconciliation |
| `ldap_reconciliation_age_seconds` | Age of unresolved incidents |
| `ldap_commit_cleanup_failure_total` | Errors during commit cleanup phase |
| `ldap_rollback_duration` | Rollback latency |

Never put DNs, usernames, emails, or operation IDs into metric labels due to high cardinality and PII exposure. Use controlled logs/traces for correlation.

### 15.1. Alerts Should Fire When

- Any compensation failure occurs.
- Any operation stays in `UNKNOWN` beyond a threshold.
- Staging entries persist longer than operational bounds.
- Commit cleanup fails.
- Reconciliation backlog grows continuously.
- Rollback timeout rates spike after deployments or directory maintenance.

A staging entry's presence does not automatically mean an error; check the operation journal and transaction age.

## 16. Testing Failure Windows

Unit tests verify mappers and exception classification. To verify real compensation behavior, run integration tests against an LDAP server with controlled fault injection.

### 16.1. Test Matrix

| Test | Injection Point | Expected Outcome |
| --- | --- | --- |
| Bind then rollback | After bind, before next step | Entry is unbound and verified by read-back |
| Unbind rollback | After rename to temporary DN | Entry renamed back to original DN |
| Unbind commit | After staging rename, while deleting temporary DN | Commit error classified and reconciliation inspects |
| Rebind commit | After binding new entry, before unbinding old entry | Both copies detected without blind deletion |
| Multiple ModifyRequest rollback | After multiple separate modifies, fail compensation of one step | Identify exactly which step compensated; verify atomicity per ModifyRequest |
| Rename rollback | After rename, before rollback | Entry returns to source DN |
| Network drop | While sending compensation | `UNKNOWN`/`RECONCILIATION_REQUIRED` |
| Process kill | After preparation, before commit | Journal detects unfinished operation |
| DN collision | Another client creates original DN before rollback | Conflict detected, no overwrite |
| ACL revoked | Revoke move/delete rights between phases | Compensation failure recorded |
| Schema change | Alter schema between prepare and rollback | Constraint/schema failure detected |
| Concurrent modify | Client B edits same attribute | Never silently overwrite newer edits |
| Recursive delete | Error mid-tree | Pinpoints which nodes were staged/deleted |
| Swallowed exception | Catch exception inside transactional method | Test proves transaction does not auto-rollback |
| Wrong `ContextSource` | Template bypasses proxy | Test detects operation was not enlisted |

### 16.2. Simulating Lost Responses

A fault-injecting proxy in test environments can:

1. Forward the LDAP request to the server.
2. Wait for the server to process it.
3. Drop the response on the return path.
4. Let the application receive `CommunicationException`/timeout.
5. Re-read the directory over a fresh connection.

This tests the distinction between "server never applied" and "server applied but response was lost". Closing the socket before the request reaches the server never tests that crucial failure window.

### 16.3. Testing Concurrent Writers

Coordinate two clients with a latch/barrier:

~~~text
Client A: stage rename entry
Client B: create/reuse original DN
Client A: trigger rollback
Test: inspect original DN and staging DN
~~~

The expectation is detecting the conflict rather than overwriting B's entry. Avoid long `Thread.sleep` calls that create flaky race tests.

### 16.4. Post-Test Verification

- Original DN.
- Temporary DN.
- Stable identity.
- Domain attributes.
- Membership references.
- Staging subtree.
- Operation journal.
- Server audit logs if supported in test environment.

Never assert solely on exception types. A transaction test is valuable only when it verifies final LDAP state.

## 17. Common Failures and Resolutions

| Symptom | Root Cause | Resolution |
| --- | --- | --- |
| Exception thrown yet entry stuck at temporary DN | Rollback never ran or reverse rename failed | Check transaction proxy, journal, ACLs, and target DN |
| Rollback restores only some attributes | Inverse modification failed or concurrent update | Compare each attribute and re-read |
| New and old entries both exist | Incomplete `rebind` commit | Compare identities, choose forward or compensate |
| Rollback hits `entryAlreadyExists` | Original DN was reused | Never overwrite; manual conflict resolution |
| Compensation timeout | Unknown whether server applied it | Mark `UNKNOWN` and reconcile |
| Staging entry deleted by mistake | Cleanup by TTL/suffix lacked identity checks | Stop blind cleanup; use journal and stable IDs |
| No rollback on checked exception | Rollback rules exclude checked exceptions | Configure `rollbackFor` appropriately |
| No rollback when catching exception | Method exited normally | Rethrow or mark rollback-only |
| Repository writes do not roll back | Repository uses different `ContextSource`/template | Align bean wiring |
| Raw JNDI writes do not roll back | Bypassed transaction-aware proxy | Route calls through managed resources |
| Rollback clobbers another client's update | Lack of isolation/conditional compensation | Application-level assertions/versions/locks |
| Subtree delete fails mid-way | Temporary rename stayed inside source subtree | Pick staging strategy and test recursive flow |
| Logs claim rollback without verification | Log event recorded attempt only | Separate `ROLLBACK_REQUESTED` from `COMPENSATED` |

## 18. Practice Exercises

**Question 1.** Why can `ContextSourceTransactionManager` not guarantee rollback when the connection drops?

*Hint:* The LDAP server is unaware of client-side transactions; the manager cannot dispatch compensating operations if connectivity is lost.

**Question 2.** Why can a JVM crash after `unbind` renames to a temporary DN leave behind a staging entry?

*Hint:* The default operation executor stack lives in memory; a restarted process lacks a durable transaction log to resume automatically.

**Question 3.** A rollback `rename` receives `entryAlreadyExists` at the original DN. Should you delete the entry at the original DN and retry?

*Hint:* No. That DN may have been reused by another client; verify stable identity and business ownership first.

**Question 4.** Why can a `modify` rollback overwrite valid data written by another client?

*Hint:* Compensation relies on previously captured state without isolation; another client can edit the same attribute after preparation.

**Question 5.** What state results when a `rebind` commit fails after binding the new entry but before deleting the old entry?

*Hint:* The new entry exists at the original DN while the old entry remains at the temporary DN.

**Question 6.** Why should a cron job never blindly delete every entry with a `_temp` suffix?

*Hint:* It ignores transaction/identity/commit state and could destroy the only recoverable copy of an entry.

**Question 7.** What must you inspect if a repository fails to roll back even though the service method has `@Transactional`?

*Hint:* Whether the repository uses the right template/context source, whether the transaction proxy is invoked, and whether the exception triggers rollback rules.

**Question 8.** When should a workflow transition to `MANUAL_REVIEW`?

*Hint:* On DN conflicts, ambiguous identity, both old/new entries coexisting, or when compensating operations cannot run safely.

**Question 9.** Why is a "rollback started" log message insufficient to mark a transaction `COMPENSATED`?

*Hint:* It records only intent/attempt; you need operation outcomes and read-back verification.

**Question 10.** Why is an application operation journal needed even though Spring LDAP records operations internally?

*Hint:* The transaction manager's internal stack is not a durable crash-recovery log; an application journal enables reconciliation and operations recovery.

## 19. Key Takeaways

- `ContextSourceTransactionManager` provides **client-side compensating transactions**, not isolated server-side transactions.
- Spring LDAP records operations and creates executors to run preparation, commit, or rollback.
- The default operation manager keeps a compensation stack and rolls back in reverse order.
- Connection drops can prevent sending compensations or lose responses; outcomes must be treated as `UNKNOWN`.
- JVM crashes lose the in-memory operation stack and leave intermediate state behind.
- Concurrent writers can reuse DNs or edit attributes, causing inverse operations to fail or overwrite newer data.
- `unbind` and `rebind` involve staging/commit cleanup; commit failures can also leave temporary entries behind.
- `modifyAttributes` compensation cannot guarantee exact restoration under concurrent updates or rejected inverse modifications.
- Ensure the manager and `LdapTemplate` share the same target `ContextSource`, with the template wrapped in `TransactionAwareContextSourceProxy`.
- Swallowed exceptions, checked exceptions outside rollback rules, self-invocation, or raw JNDI contexts prevent rollback from firing as expected.
- Never auto-purge staging entries solely by suffix or TTL; verify operation ID and stable identity.
- Critical workflows need a durable operation journal, state machine, reconciliation, audit trail, and manual recovery.
- Mark `COMPENSATED` only after directory state is verified via read-back.
- Test fault injection, network loss, process crashes, concurrent writers, ACL/schema changes, and commit cleanup.

**Official references:**

- [Spring LDAP 4.2 — Transaction Support](https://docs.spring.io/spring-ldap/reference/transaction-support.html): compensating transaction lifecycle, operation matrix, isolation/network limits, and configuration.
- [Spring LDAP API — ContextSourceTransactionManager](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html): client-side limits, target `ContextSource`, and proxy.
- [Spring LDAP API — TransactionAwareContextSourceProxy](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/TransactionAwareContextSourceProxy.html): holding `DirContext` in transactions and intercepting modifying operations.
- [Spring LDAP API — DefaultCompensatingTransactionOperationManager](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/transaction/compensating/support/DefaultCompensatingTransactionOperationManager.html): operation executor stack and reverse rollback order.
- [Spring LDAP API — CompensatingTransactionOperationExecutor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/transaction/compensating/CompensatingTransactionOperationExecutor.html): perform, commit, and rollback contracts.
- [Spring LDAP API — ModifyAttributesOperationExecutor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/ModifyAttributesOperationExecutor.html): compensating modifications for `modifyAttributes`.
- [Spring LDAP API — UnbindOperationExecutor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/UnbindOperationExecutor.html): original DN, temporary DN, commit, and rollback for `unbind`.
- [Spring Framework — Rolling Back a Declarative Transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html): rollback rules and exception behavior.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): semantics of LDAP operations, ModifyDN, and result codes.
- [RFC 5805 — LDAP Transactions (Experimental)](https://www.rfc-editor.org/rfc/rfc5805): LDAP transaction extension; not equivalent to Spring LDAP client-side compensation.
