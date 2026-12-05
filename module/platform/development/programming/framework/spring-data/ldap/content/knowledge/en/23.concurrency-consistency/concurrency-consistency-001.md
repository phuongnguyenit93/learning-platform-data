# Multi-Entry Changes and Atomicity Boundaries in Spring Data LDAP

## 1. The Problem: A Business Operation May Touch Multiple Entries

In **Spring Data LDAP**, each directory record (*entry*) has a Distinguished Name (**DN**), a set of attributes, and `objectClass` values constrained by the schema. A Java application can access entries using a repository or `LdapTemplate` to search, add, modify, delete, and rename/move DNs. However, an application business operation often needs to update **multiple entries**.

For example, moving employee Lan from the `engineers` group to the `reviewers` group may require two modifications:

1. Add Lan's DN to the `uniqueMember` attribute of the `reviewers` group entry.
2. Remove Lan's DN from the `uniqueMember` attribute of the `engineers` group entry.

If step 1 succeeds but step 2 fails, the directory temporarily records Lan in **both groups**. This is the **atomicity boundary** problem: what does LDAP guarantee for each request, and what must the application handle itself when multiple requests form a single business operation?

This lesson focuses on designing safe multi-entry updates in Spring Data LDAP, distinguishing single-request LDAP atomicity from overall business consistency, and identifying write contention and synchronization issues across directory replicas.

## 2. The Atomic Unit of LDAP

**Atomicity** means that a group of changes is either applied completely or not applied at all. However, it is essential to clearly identify **which group of changes** is being guaranteed.

According to LDAPv3 (RFC 4511), changes within **a single `Modify` request for a single entry** are applied in exact order as an atomic operation. If the modification cannot complete due to schema violations, access permissions, or other conditions, the entry must not be left in a state where only part of that request's modification list was applied.

Suppose the entry `uid=lan,ou=people,dc=example,dc=org` contains:

| Attribute | Previous Value |
| --- | --- |
| `mail` | `lan@old.example.org` |
| `telephoneNumber` | `1001` |

A **single Modify request** can replace both `mail` and `telephoneNumber` at the same time. If the request is valid, both changes are applied; if an error causes the request to fail, neither attribute is partially updated on its own.

### Guarantee Scope Table

| Operation | Protocol-Guaranteed Boundary | What Cannot Be Inferred |
| --- | --- | --- |
| `Modify` one entry, containing multiple `ModificationItem`s | The modification list within **one request**, on **one entry** | Two consecutive `modifyAttributes(...)` calls form a single transaction |
| `Add` one entry | One add-entry request | Automatically succeeding in adding parent entries, groups, and related entries together |
| `Delete` one entry | One delete-entry request | Automatically cleaning up all references across other entries |
| `ModifyDN` | One DN rename/move request according to server semantics and capabilities | Sharing a transaction with other `Modify` or `Add` operations |
| Multiple requests sent sequentially | Each request has its own outcome | The entire sequence is automatically *all-or-nothing* |
| `Search` multiple entries | Returns entries matching the base DN, scope, and filter | Results are a point-in-time consistent snapshot of the entire tree |

> **Key takeaway:** A single `ModifyRequest` with multiple attribute changes on the **same entry** is an atomic unit. A business operation sending two `ModifyRequest`s to **two different entries** is not combined into a single transaction by LDAPv3 by default.

Single-request atomicity guarantees are not equivalent to full **ACID** properties across an entire application workflow. In particular, you cannot infer from it that operations across multiple entries are isolated from other readers, or that they can be rolled back like a relational database transaction.

## 3. Two Different Update Patterns with `LdapTemplate`

Assume `LdapTemplate` is configured with a `ContextSource` whose base DN is `dc=example,dc=org`. The `Name` arguments passed in the following examples are **DNs relative to the configured base**. The server uses an appropriate schema, the bind account has modification permissions, and the entries already exist.

### 3.1. Modifying Two Attributes on the Same Entry: One Atomic Unit

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;

public class DirectoryUpdater {
    private final LdapTemplate ldapTemplate;

    public DirectoryUpdater(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void updateContact(
            Name personDn,
            String newEmail,
            String newPhone) {

        ModificationItem[] changes = {
            new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("mail", newEmail)
            ),
            new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("telephoneNumber", newPhone)
            )
        };

        // Single LDAP Modify request: two changes on the same entry.
        ldapTemplate.modifyAttributes(personDn, changes);
    }
}
~~~

For example, the value of `personDn` is `new LdapName("uid=lan,ou=people")`. The `modifyAttributes(Name, ModificationItem[])` method sends **one** Modify operation for the entry; the two `ModificationItem`s do not become two independent requests.

There are three points to note:

- If one attribute is disallowed by the schema, or the account lacks permission to perform the request, the server returns an error instead of writing half of the modification list.
- `REPLACE_ATTRIBUTE` replaces the **entire set of values** of the attribute, even when the attribute is allowed to have multiple values. Do not use this operation when you only want to add or remove **a single element** of a multi-valued attribute.
- Atomicity applies per **single request**. If `updateContact(...)` is called twice, those two calls remain two independent requests.

### 3.2. Modifying Two Group Entries: A Business Operation Can Be Left Incomplete

The following snippet illustrates moving a member between two `groupOfUniqueNames` entries using the multi-valued `uniqueMember` attribute. The `memberFullDn` value must be the member's **full DN**, such as `uid=lan,ou=people,dc=example,dc=org`.

~~~java
public void moveMember(
        Name oldGroupDn,
        Name newGroupDn,
        String memberFullDn) {

    // Request 1: add Lan to the new group.
    ldapTemplate.modifyAttributes(newGroupDn,
        new ModificationItem[] {
            new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("uniqueMember", memberFullDn))
        });

    // Request 2: remove Lan from the old group.
    ldapTemplate.modifyAttributes(oldGroupDn,
        new ModificationItem[] {
            new ModificationItem(
                DirContext.REMOVE_ATTRIBUTE,
                new BasicAttribute("uniqueMember", memberFullDn))
        });
}
~~~

The two calls above are **two separate LDAP requests**. For example:

~~~java
moveMember(
    new LdapName("cn=engineers,ou=groups"),
    new LdapName("cn=reviewers,ou=groups"),
    "uid=lan,ou=people,dc=example,dc=org"
);
~~~

In Java, `moveMember(...)` can be placed in the same `DirectoryUpdater` class from the previous example; remember to import `javax.naming.ldap.LdapName` at the call site.

If the new group already contains Lan, the `ADD_ATTRIBUTE` operation may return `attributeOrValueExists`. If the old group does not contain Lan, the operation to remove a value may return `noSuchAttribute`. Removing the last member can also violate a group schema that requires at least one `uniqueMember`. A real-world workflow must handle these cases according to the **desired state** and business rules, rather than assuming all errors can be ignored.

## 4. Partial States and Operation Ordering

With a **add to the new group first, remove from the old group second** strategy, the following outcomes can occur:

| Point in Time | In `engineers` | In `reviewers` | Interpretation |
| --- | :---: | :---: | --- |
| Before starting | Yes | No | Initial state |
| After request 1 | Yes | Yes | Intermediate state, or leftover state when request 2 fails |
| After request 2 succeeds | No | Yes | Target state |
| Request 1 fails | Yes | No | Move has not occurred |
| Request 2 fails | Yes | Yes | Move is **incomplete**, requiring follow-up handling |

~~~mermaid
flowchart TD
    A["Initial: only in engineers"] --> B["Modify #1: add to reviewers"]
    B -->|Success| C["Intermediate: in both groups"]
    B -->|Failure| E["Unchanged: report error"]
    C --> D["Modify #2: remove from engineers"]
    D -->|Success| F["Completed: only in reviewers"]
    D -->|Failure| G["Incomplete: record and reconcile"]
~~~

The ordering of operations depends on the business objective. **Add first, remove second** minimizes the window during which the user belongs to no group, but may temporarily expand access privileges if groups are tied to security permissions. **Remove first, add second** avoids holding both sets of privileges simultaneously, but risks temporarily losing required access. There is no single order that is always right for every system.

Beyond LDAP errors, the application may crash, lose its connection, time out, or lose power **after the server has executed the request but before the client receives the response**. When encountering a timeout, the client cannot assume the request failed; it must **re-read the actual state** before retrying or compensating.

## 5. Why `@Transactional` Does Not Automatically Solve the Problem

Spring Data LDAP supports repository and `LdapTemplate` operations, while **Spring LDAP** provides a client-side compensating transaction mechanism through components such as `ContextSourceTransactionManager` when configured by the application. Three cases must be distinguished:

| Mechanism | What It Can Provide | Important Limitations |
| --- | --- | --- |
| No LDAP transaction manager configured | Independent LDAP operations | If the second command fails, the first command is not automatically reversed |
| Spring LDAP *compensating transaction* | Records operations to attempt compensating inverse operations on rollback | Does not create a true atomic transaction on the server; intermediate state can be observed; rollback may fail or conflict |
| LDAP Transaction extension, RFC 5805 | Server-side transaction mechanism for supported operations, if both server and client implement it | Optional extension; not enabled by default, and not automatically activated merely by `@Transactional` |

The `@Transactional` annotation only takes effect for the selected transaction manager and the resources managed by that manager. If the application uses a JDBC transaction manager, placing `@Transactional` around LDAP code **does not turn two `ldapTemplate.modifyAttributes(...)` calls into an LDAP transaction**.

With compensating transactions, for example, if request 1 adds Lan to the new group and request 2 fails, the framework may attempt to remove Lan from the new group. However, if another actor modified that group in the meantime, the compensating action may conflict with or undo a valid change. The compensation itself can also fail due to network loss or permissions. Therefore, this approach must not be described as an ACID rollback.

**RFC 5805** defines a server-side LDAP transaction extension. Whether it can be used requires checking the server's advertised capabilities (for example, relevant OIDs in `supportedExtension` of the Root DSE), implementation documentation, supported operation limits, and integration test results. A standard Spring LDAP client does not automatically turn a sequence of operations into an RFC 5805 transaction without a dedicated implementation.

## 6. Write Contention: Even a Single Entry Can Suffer Lost Updates

Single-request atomicity **does not prevent lost updates** when multiple clients read and then write concurrently.

Suppose a group's `uniqueMember` attribute initially contains `[A]`:

1. Client X reads `[A]` and prepares to write `[A, B]`.
2. Client Y also reads `[A]` and prepares to write `[A, C]`.
3. X sends `REPLACE_ATTRIBUTE(uniqueMember=[A, B])`, which succeeds.
4. Y sends `REPLACE_ATTRIBUTE(uniqueMember=[A, C])`, which succeeds.

The final result is `[A, C]`: element `B` added by X has been overwritten. **Each request is still atomic**, yet the read–modify–write cycle of the two clients is unprotected against contention.

When you only want to add or remove a value of a multi-valued attribute, prefer `ADD_ATTRIBUTE` / `REMOVE_ATTRIBUTE` so the server applies the change **directly to the current entry**, avoiding reading the whole list and calling `REPLACE_ATTRIBUTE` with a stale copy.

To guard changes based on a previously read state, LDAP provides the **Assertion Control** (RFC 4528): the server executes an operation only if the assertion condition holds at processing time. Version or modification attributes can be used if the server supports them and allows reading them; if the condition no longer holds, the client receives an error and re-reads to recompute the change. Attributes such as `modifyTimestamp`, `entryCSN`, or `uSNChanged` vary in support and semantics across directories; do not assume they are always a unique version counter, have sufficient resolution, or behave identically across all replicas.

Calling `Compare` before `Modify` **cannot replace** an assertion within the same operation: between the two requests, the entry can still be modified by another actor. Application-side locking is also only effective when **all writers** respect the same locking mechanism, including administrative tools and other services.

## 7. Strategies for Ensuring Consistency When Multiple Entries Must Be Modified

### 7.1. Prefer a Data Model Updatable Within a Single Entry

If a business rule can be expressed across multiple attributes of **a single entry**, bundle the changes into **one** `ModifyRequest`. For example, updating an employee's `mail` and `telephoneNumber` simultaneously has a clear atomicity guarantee compared to updating two independent entries.

Do not cram data from multiple objects into one entry solely for atomicity: schema, attribute sizes, access control, and queries must still remain appropriate. For membership relationships between **two independent groups**, multi-entry updates usually cannot be eliminated completely.

### 7.2. Design a Recoverable Workflow

When no suitable server-side transaction is available, treat multi-entry updates as a **multi-step process** and clearly define the target state.

A workflow can be structured in the following order:

1. **Define the target:** record the request to move Lan from the old group to the new group, along with a unique operation ID.
2. **Read and validate:** verify the DNs, entry types (`objectClass`), required attributes, update permissions, and current membership state.
3. **Execute:** send the individual `ModifyRequest`s in an order aligned with security/access policies.
4. **Verify:** re-read **both groups** after updating; mark the operation complete only if the actual state matches the desired state.
5. **Recover:** on error or timeout, record an uncertain outcome and run reconciliation: complete the missing step or compensate **after inspecting the current state**.

When multiple systems coordinate, the workflow log should be stored in a **durable store** so progress can recover after an application restart. Writing a log to a database outside LDAP and modifying LDAP are two separate systems: they **do not automatically share an ACID transaction**. Designs using events, outbox, saga, or periodic reconciliation typically aim for **eventual consistency**, with clearly defined retry and deduplication behavior.

### 7.3. State-Based Retries, Not Blind Re-Execution

A failure after a timeout may mean the server already succeeded, so retries must evaluate completion conditions:

| Re-Observed Situation | Action to Take |
| --- | --- |
| Lan is only in the old group | Continue updating in the chosen order |
| Lan is in both groups | If the target is only the new group, verify and remove from the old group |
| Lan is only in the new group | Mark complete; do not add again |
| Lan is in neither group | Handle according to security policy; check whether another actor modified the entries |
| Group/entry no longer exists | Stop, record the error, and handle the DN structure change |

Do not catch all exceptions and blindly treat them as success. Only treat errors such as `attributeOrValueExists` or `noSuchAttribute` as **acceptable** when you have verified the final state is genuinely correct and doing so does not mask schema, ACL, or concurrent modification errors.

### 7.4. If True Multi-Entry Atomicity Is Required

For strict *all-or-nothing* requirements, verify whether the directory server supports a compatible server-side transaction (such as RFC 5805), whether the client actually sends the operations within that transaction, and whether the transaction scope/limits satisfy the business requirement. Otherwise, the application must change its data model or adopt a workflow with reconciliation; never promise strict atomicity based solely on retries or compensation.

## 8. Consistency Across Multiple LDAP Replicas

In a directory system with replication, **the success of a write on one server does not guarantee that all replicas immediately see the change**. An application may write to node A and then search through node B and observe stale state. For multi-entry operations, replication lag can also cause readers to observe mixed combinations of states.

When immediate verification after a write is required, clearly account for the directory topology:

- Re-read from the same server that received the write, or use consistency mechanisms provided by the server.
- Distinguish genuine write failures from reading from an out-of-sync replica.
- Do not read stale data and immediately overwrite newer data; when needed, use server-supported concurrency control.
- Define replication SLAs, the maximum acceptable duration of intermediate states, and handling procedures when synchronization lags.

LDAP filters and search scopes (`OBJECT`, `ONELEVEL`, `SUBTREE`) determine **which entries are searched**, whereas replication and server configuration determine **which version of the data** a client can see. These two concepts cannot substitute for one another.

## 9. Testing Atomicity Boundaries

Testing only the "both commands succeed" case is insufficient. An integration test suite should run against a directory compatible with production, such as a test LDAP server with matching schema and ACLs.

| Scenario | How to Test | What to Verify |
| --- | --- | --- |
| One `Modify` with two attributes, where the second violates schema | Send both changes together in a single request | No state where only one attribute was changed |
| Updating two groups, request 2 is rejected | Configure ACLs / invalid schema / controlled fault injection | Request 1 may already be written; workflow detects and recovers |
| Lost response after request 1 | Simulate timeout or connection drop | Application re-reads before retrying and does not issue invalid updates |
| Two clients modifying the same multi-valued attribute | Run concurrent read–replace or add/remove operations | Observe lost-update risk and verify the mitigation |
| Two clients concurrently moving members | Execute two potentially conflicting workflows | Clear target state, errors reconciled, no unguaranteed ordering assumed |
| Replica lags behind the write node | Read-after-write across different nodes | Application handles out-of-sync data properly |
| Configured `@Transactional`/compensation | Force the second request to fail and observe the server | Do not confuse compensating behavior with a true server transaction |

In tests, assert the **directory state after an error**, rather than merely asserting that an exception was thrown. Also, for `uniqueMember` operations, ensure the test group does not violate schema rules when removing members; any claims about rollback must be grounded in the transaction manager configuration and the capabilities of the LDAP server in use.

## 10. Self-Check Questions

1. A `Modify` request with three `ModificationItem`s on the same entry fails at schema validation. Does the entry retain the first two modifications? Why?
2. Why is wrapping two `LdapTemplate.modifyAttributes(...)` calls with `@Transactional` insufficient to claim atomicity across two entries?
3. When moving a member between two groups, what state results if adding succeeds but removing fails? What should be done when the client receives a timeout?
4. Why does reading `uniqueMember` and then calling `REPLACE_ATTRIBUTE` with the full list easily cause a *lost update*? When should `ADD_ATTRIBUTE` / `REMOVE_ATTRIBUTE` be used?
5. If an application writes successfully to replica A but reads stale data from replica B, does that prove the write operation failed?
6. How does a compensating mechanism differ from an RFC 5805 server transaction in terms of atomicity, observability of intermediate state, and recoverability?

## 11. Summary

In Spring Data LDAP, **a single Modify request on a single entry** is the fundamental atomicity boundary you can rely on. When a business operation modifies **multiple entries**, you must clearly define the target state, partial-completion risks, write contention, and replication effects. Prefer a single request when the data model allows; otherwise, choose between true server-side transactions (when supported) and workflows with retry, compensation, and reconciliation depending on consistency requirements. Every approach should be verified against the actual directory and schema of the target deployment.

### References

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol, Section 4.6 Modify Operation](https://www.rfc-editor.org/rfc/rfc4511#section-4.6).
- [RFC 4528 — Lightweight Directory Access Protocol (LDAP) Assertion Control](https://www.rfc-editor.org/rfc/rfc4528).
- [RFC 5805 — Lightweight Directory Access Protocol (LDAP) Transactions](https://www.rfc-editor.org/rfc/rfc5805).
- [Spring LDAP Reference — Transactions](https://docs.spring.io/spring-ldap/reference/transaction-support.html).
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html).
