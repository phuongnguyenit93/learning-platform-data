# Do Not Promise Atomicity Beyond the Directory's Capabilities

When developing a **Spring LDAP** application, it is easy to assume that a method annotated with `@Transactional` makes every LDAP operation succeed together or roll back together. That assumption can lead to serious bugs in account provisioning, permission revocation, and identity synchronization: an entry gets added while group membership fails to update, or LDAP changes while the database rolls back.

A core principle of the **Transaction** chapter is: **only promise the level of atomicity jointly supported by the LDAP protocol, the directory server, the client, and the actual configuration**. If a system only supports atomic execution within **a single Modify request on a single entry**, the application must not describe a sequence of multiple operations, multiple entries, multiple servers, or multiple systems as a single ACID transaction.

This lesson applies `LdapTemplate`, `LdapClient`, ODM, `ContextSource`, and related transaction mechanisms in Spring LDAP, while explaining how to verify directory capabilities, design honest API contracts, handle errors, and test directory access safely.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **atomicity**, **rollback**, **isolation**, **durability**, **replication consistency**, and **idempotency**.
2. Specify the atomicity guarantee of a single **LDAP ModifyRequest on one entry** under RFC 4511 and the limitations when issuing multiple requests.
3. Recognize that the LDAP Transactions extension (RFC 5805) is **optional** and must be verified on both the server and client sides.
4. Explain why `@Transactional`, `ContextSourceTransactionManager`, and transaction synchronization do not automatically create atomic commits between LDAP and JDBC/JPA or across multiple LDAP servers.
5. Design APIs and workflows that do not report success when steps remain unverified; handle `PENDING`, `PARTIAL`, and `UNKNOWN` states.
6. Build tests that demonstrate actual directory boundaries, including second-command failures, timeouts, failovers, permissions, and replication lag.

## 2. Reading the Words "Atomic" and "Transaction" Correctly

**Atomicity** means a group of changes is processed **all or nothing** within its promised scope. This differs from other properties:

| Concept | Question to Answer | LDAP Example |
|---|---|---|
| Atomicity | Can partial success occur within **the promised unit of operation**? | Multiple attribute modifications within **the same ModifyRequest** on one entry |
| Rollback | After a step succeeds, does the system have a way to undo it? | Sending a reverse Modify or deleting the newly added entry |
| Isolation | Can other clients see intermediate states? | Reading a newly created user before the group contains that member |
| Durability | After a success response, under what policy is data persisted? | Depends on the directory server's guarantees and configuration |
| Replication consistency | Once one server receives a change, when do other servers see it? | LDAP-A returns SUCCESS while LDAP-B still returns old data |
| Idempotency | Is resending an operation after an ambiguous error safe? | Resending Add may encounter `entryAlreadyExists` |

These terms are related yet **not interchangeable**. One atomic `Modify` on a single entry does not create isolation across **multiple requests**. A completed compensating transaction does not prove replicas have converged. An operation that can be safely retried does not mean the entire workflow has become atomic.

### Scope of the Promise

You must explicitly name **the unit** your system guarantees:

- One attribute?
- One `ModifyRequest`?
- One entry?
- Multiple entries on the same LDAP server?
- Multiple servers in the same replication cluster?
- A workflow spanning LDAP, SQL, and external systems?

Failing to define the unit leaves an "atomic" promise without verifiable meaning.

## 3. Capability Matrix: What May You Rely On?

| Scope or Feature | Guarantee You Can Rely On | What Must **Not** Be Inferred |
|---|---|---|
| One `ModifyRequest` with multiple changes on **one entry** | RFC 4511 specifies that the modification list of a single Modify request is applied in order as **one atomic operation** | Does not make subsequent Modify requests atomic |
| Two `ModifyRequest`s on the same entry | Each request has its own outcome | No default shared rollback |
| `Add` user then `Modify` group | Two independent requests in standard LDAP usage | Not automatically "all succeed or all fail" |
| `ModifyDN` and updating related entries | Behavior of each individual operation/extension and server rules | Does not guarantee all application references update atomically |
| LDAP Transactions extension per RFC 5805 | **May** support multi-operation transactions within extension limits if implemented by server and client | Do not assume every LDAP server, Spring API, or operation type supports it |
| Spring LDAP compensating transaction | Client attempts reverse operations upon rollback | Not server-side atomic rollback; can fail or expose intermediate states |
| `@Transactional` with JDBC/JPA | Selected manager controls the database transaction | LDAP does not automatically join the SQL transaction |
| `@TransactionalEventListener(AFTER_COMMIT)` | Runs listener only at the commit phase of the matching transaction | Does not create an SQL–LDAP atomic commit or durable callback |
| LDAP replication | Changes may replicate per server topology and policies | Does not guarantee all replicas see changes simultaneously |

**Key practical point:** If a server vendor merely describes a feature as "supports transactions," check the **exact scope** of the guarantee: which operations are permitted, which naming contexts apply, size/time limits, crash behavior, and interaction with replication.

## 4. The Clearest Guarantee: One ModifyRequest on One Entry

Under LDAP RFC 4511, a `Modify` request contains a list of modifications processed in order as **one atomic operation** on the target entry. If any modification makes the request invalid, the server must not apply the remaining modifications of **that same request** piecemeal.

Suppose an entry contains:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
displayName: Lan Nguyen
telephoneNumber: 0900000000
```

The application needs to update `displayName` and `telephoneNumber` together. The way to leverage LDAP's defined atomicity is combining them into **a single call** to `LdapTemplate.modifyAttributes(...)` with multiple `ModificationItem`s.

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryProfileService {

    private final LdapTemplate ldapTemplate;

    public DirectoryProfileService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void updateContact(String uid, String name, String phone) {
        // Assumes ContextSource has base dc=example,dc=org.
        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        ModificationItem[] changes = {
                new ModificationItem(
                        DirContext.REPLACE_ATTRIBUTE,
                        new BasicAttribute("displayName", name)),
                new ModificationItem(
                        DirContext.REPLACE_ATTRIBUTE,
                        new BasicAttribute("telephoneNumber", phone))
        };

        // One LDAP ModifyRequest for one entry.
        ldapTemplate.modifyAttributes(relativeDn, changes);
    }
}
```

Execution preconditions: the entry must exist, the object class/schema must allow the attributes, the bind account must have write permissions, and input values must be properly validated. `LdapNameBuilder` constructs and escapes DN components; never concatenate raw user-supplied strings into DNs.

### Small Difference in Java, Big Difference in Guarantees

**One request:**

```java
ldapTemplate.modifyAttributes(dn, new ModificationItem[] {
    replaceDisplayName,
    replaceTelephoneNumber
});
```

If one modification in the request is invalid, no partial change from that request succeeds.

**Two requests:**

```java
ldapTemplate.modifyAttributes(
    dn, new ModificationItem[] { replaceDisplayName });

ldapTemplate.modifyAttributes(
    dn, new ModificationItem[] { replaceTelephoneNumber });
```

If the first command succeeds and the second fails, the `displayName` change **can remain** on the server.

Two calls inside the same Java method, using the same `LdapTemplate` or the same connection, do not automatically become one atomic unit. Adding `@Transactional` takes effect only according to **the specific transaction manager, context path, and transaction features configured**; never generalize from the annotation alone.

### Modifying Multiple Attributes Does Not Mean Modifying Everything Together

A `ModifyRequest` targets only **one destination DN**. It cannot simultaneously create a new user and update a different group entry. Grouping attribute edits for entry-level atomicity is a solid choice when it fits the data model, but cannot solve a cross-entry operation that the protocol does not support that way.

## 5. Multi-Step Workflows: Partial Success Is a Real State

Consider an account creation and permission assignment API:

1. `Add` user `uid=lan,ou=people,dc=example,dc=org`.
2. `Modify` group `cn=editors,ou=groups,dc=example,dc=org` to add Lan's DN to the `member` attribute.
3. Persist provisioning status in SQL.

```mermaid
flowchart TD
    A["Start provisioning"] --> B["LDAP Add user"]
    B -->|Success| C["LDAP Modify editors group member"]
    C -->|Success| D["Write status to SQL"]
    D -->|Success| E["Workflow complete per verification criteria"]
    C -->|Error| F["User created; membership not updated"]
    D -->|Error| G["LDAP changed; SQL may not have committed"]
    F --> H["Compensate / retry / reconcile"]
    G --> H
```

| Where Failure Occurs | State That May Remain | May You Return "All Rolled Back"? |
|---|---|---|
| Add user explicitly rejected | User not created by failed request | Cannot claim other systems rolled back |
| Modify group rejected after Add succeeded | User exists without new membership | **No** unless compensation is verified |
| SQL commit fails after both LDAP commands succeeded | LDAP changed, SQL not saved in transaction | **No** |
| LDAP timeout with no response | Unknown whether server accepted the request | **No**; must re-read |
| Compensating Delete user fails | User may remain after logical rollback | **No** |
| Every step succeeds on writer | Writer holds new state | Cannot infer all replicas converged |

### Java Example: Two Changes Mean Two Requests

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

@Service
public class DirectoryProvisioningService {

    private final LdapTemplate ldapTemplate;

    public DirectoryProvisioningService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createUserAndGrantEditors(
            String uid, String commonName, String surname) {

        // DNs passed to the template are relative to
        // base dc=example,dc=org on ContextSource.
        Name userDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        Name editorsDn = LdapNameBuilder.newInstance("ou=groups")
                .add("cn", "editors")
                .build();

        Name fullUserDn = LdapNameBuilder
                .newInstance("dc=example,dc=org")
                .add("ou", "people")
                .add("uid", uid)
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

        // Request #1: create the user entry.
        ldapTemplate.bind(userDn, null, attributes);

        // Request #2: update a separate group entry.
        ModificationItem addMember = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", fullUserDn.toString()));
        ldapTemplate.modifyAttributes(
                editorsDn, new ModificationItem[] { addMember });
    }
}
```

The example assumes the user does not yet exist, the `editors` group schema accepts `member`, the OUs exist, and the bind account has sufficient permissions. Some directories use a different group attribute (such as `uniqueMember`) and must be adapted to the actual schema.

**Actual contract of this method:** if both calls return normally, the writer confirmed both requests; if a call throws an error, the application must verify what earlier requests applied. **You cannot promise two atomic requests from this code alone**.

## 6. Inspecting Directory Capabilities Before Designing Transactions

A directory may offer capabilities via the LDAP standard, extensions, and product-specific behavior. **Never infer capabilities from a product name, from using Spring LDAP, or from a single test.**

### 6.1. Inspecting the Root DSE and Extensions

The LDAP root DSE typically advertises capabilities such as `supportedExtension`, `supportedControl`, `supportedFeatures`, and naming contexts. You can read the root DSE with an LDAP client tool:

```bash
ldapsearch -x \
  -H "ldaps://ldap.example.org:636" \
  -s base -b "" \
  supportedExtension supportedControl supportedFeatures namingContexts
```

This example only illustrates **reading capabilities**. Depending on the server and ACLs, the root DSE might not return all attributes; some servers require authentication or advertise capabilities differently. Never print credentials into shell history, and never disable TLS certificate validation "for a quick test."

RFC 5805 describes the **LDAP Transactions extension** with a flow to start a transaction, attach operations to it, and end the transaction. Knowing the server has the extension is not enough: the client must **actually send the required extended operations/controls**, and all business operations must fit within what the extension permits.

**Warning:** `LdapTemplate` and `LdapClient` do not automatically activate RFC 5805. Seeing an extension in `supportedExtension` does not prove the application uses it.

### 6.2. Checking Per Server and Per Environment

When multiple nodes exist, check the capabilities and configuration of **the endpoints actually participating**:

- Do writer and replica servers share the same version, schema, policies, and permissions?
- Are there read-only endpoints, write-accepting endpoints, or rerouting proxies?
- Is a server-side transaction restricted to a single connection or naming context?
- How does the server handle errors, connection drops, timeouts, and replication?
- Does the client/JNDI API support the required extension?
- Do all application calls pass through the exact connection/context used for the transaction?

A capability advertised by server A **must not automatically be attributed** to B, especially during staggered cluster upgrades or failover to a node with different policies.

### 6.3. Evidence-Based Capability Checklist

| Question | Required Evidence | Without Evidence |
|---|---|---|
| Is one Modify atomic on the target entry? | RFC 4511 spec, tests for valid and invalid ops, server behavior | Do not generalize across multiple requests |
| Are multi-request transactions supported? | Server docs, root DSE/extension, client implementation, and integration tests | Assume **no** multi-request transactions |
| Does the server guarantee rollback after a crash? | Specific extension/product contract and failure tests | Design `UNKNOWN` state / reconciliation |
| Do replicas receive changes before the server returns SUCCESS? | Replication docs and measurements on the real topology | Do not promise read-after-write across replicas |
| Do SQL and LDAP commit atomically together? | Real distributed transaction coordinator supported by all resources | Design per-system workflows and states |
| Can compensation perform all reverse operations? | ACL/schema/connection path and rollback-failure tests | Require a manual recovery procedure |

**A product contract should include only guarantees backed by real capabilities and proper tests**, not wishful outcomes assumed by the designer.

## 7. Proper Roles of Spring Transactions and LDAP Compensating Transactions

### 7.1. `@Transactional` Does Not Automatically Choose the Right Resource

In an application with both LDAP and SQL:

```java
@Transactional(transactionManager = "databaseTransactionManager")
public void updateEmployee() {
    // ... repository.save(...) belongs to the SQL transaction
    // ... ldapTemplate.modifyAttributes(...) is a separate LDAP request
}
```

The annotation selects the database transaction manager. If `ldapTemplate.modifyAttributes(...)` succeeds while the SQL transaction rolls back, the LDAP change **may still persist**.

If `transactionManager = "ldapTransactionManager"` is specified with a proper `ContextSourceTransactionManager`, LDAP's compensating transaction mechanism can **attempt to compensate** executed commands. This differs from server-side rollback: it issues reverse requests and can fail during compensation.

### 7.2. Conditional Configuration of Compensating Transactions

When a project uses this mechanism, typically:

- `ContextSourceTransactionManager` is created with the target `ContextSource`.
- `TransactionAwareContextSourceProxy` wraps the target source.
- `LdapTemplate` (or supported client) uses the **wrapped context**.
- The service method is invoked through a Spring AOP proxy so `@Transactional` actually applies.
- Rollback rules are configured appropriately for the business exceptions.

**Limitations you must state explicitly:**

1. Compensation consists of new LDAP operations; there is no isolation across multiple requests.
2. If network/ACL/schema conditions change, reverse operations can fail.
3. Other clients may already have observed or modified the entry while the logical transaction was running.
4. Data replicated to replicas may receive undo operations only after a delay.
5. Compensation does not automatically create a shared atomic commit between LDAP and SQL.

### 7.3. Transaction Synchronization Only Controls Timing

`TransactionSynchronization` or `@TransactionalEventListener(phase = AFTER_COMMIT)` can be used to issue LDAP commands **after SQL commits successfully**.

```java
@org.springframework.transaction.event.TransactionalEventListener(
    phase = org.springframework.transaction.event.TransactionPhase.AFTER_COMMIT
)
public void afterEmployeeCommitted(EmployeeChanged event) {
    // Sync LDAP after the source transaction has committed.
    // LDAP can still fail; SQL cannot roll back at this point.
}
```

Even when the callback succeeds, it does not make the SQL–LDAP transaction atomic. Nor is the callback durably persisted if the application crashes between SQL commit and callback execution.

For critical data such as identities and access permissions, persist an **outbox event in the same SQL transaction** and use a worker for processing, retries, and reconciliation rather than relying solely on in-memory callbacks.

## 8. When Multi-Request Atomicity Is Unavailable: Designing Safe Workflows

If a workflow must perform multiple LDAP requests, you must acknowledge the possibility of **intermediate states**.

### 8.1. Explicit State Model

For example, a permission-provisioning feature might use:

| Status | Meaning to Verify |
|---|---|
| `PENDING` | Request accepted, LDAP steps not yet verified |
| `USER_CREATED` | User entry verified on the writer |
| `GROUP_UPDATED` | Membership update verified on the writer |
| `READY` | All mandatory business conditions verified |
| `COMPENSATING` | Attempting to return changes to a safe state |
| `PARTIAL` | Some steps succeeded while a mandatory step failed |
| `UNKNOWN` | Unclear whether a request applied due to timeout or lost response |
| `NEEDS_REVIEW` | Cannot safely reconcile/recover automatically |

These status names are an **application design pattern**, not built-in LDAP/Spring LDAP statuses. Never transition to `READY` simply because no exception was caught across code with multiple side effects.

If `editors` permission is a prerequisite for system access, define behavior in `PENDING`/`PARTIAL`/`UNKNOWN` according to the rule: **never grant access before mandatory conditions are verified**.

### 8.2. Step Journal and Compensation

```mermaid
flowchart TD
    A["Save operationId and intent"] --> B["Send LDAP request"]
    B --> C{"Outcome"}
    C -->|SUCCESS| D["Verify or record step succeeded"]
    C -->|Explicit error| E["Attempt to compensate prior step"]
    C -->|Timeout/lost response| F["UNKNOWN: re-read state"]
    F -->|Already applied| D
    F -->|Not applied| E
    F -->|Uncertain| G["NEEDS_REVIEW"]
    D --> H{"All mandatory steps done?"}
    H -->|Yes| I["READY"]
    H -->|Not yet| B
    E --> J{"Undo verified?"}
    J -->|Yes| K["COMPENSATED"]
    J -->|No| G
```

Before compensating, the application needs to know **the pre-change state** and **who owns the change**. For example:

- If the entry already existed before the operation, never Delete the entry just to roll back the new workflow.
- If the membership already existed beforehand, never remove it as a reverse operation.
- If another client just edited `displayName` after the operation, restoring an old snapshot may overwrite a valid update.
- If deleting an entry with unreadable attributes, adding a new entry may not restore it completely.

For operations that must recover across restarts, store the operation log **durably** with operation ID, step, DN, status, verification result, and retry count; never store unnecessary secrets. LDAP outcomes and the SQL journal can still be out of sync temporarily: include handling for **`UNKNOWN`**.

### 8.3. Safe Retries Do Not Equal Atomicity

```text
send LDAP Add
  -> client timeout
  -> server may have created entry
  -> blindly retry Add
  -> may receive entryAlreadyExists
```

Instead of treating a timeout as guaranteed failure, re-read from the appropriate write endpoint and determine:

- Did the entry already exist beforehand, or was it created by this operation?
- Has the attribute value reached the desired state?
- Is there an operation/version marker distinguishing old and new changes?
- Is there a conflict from another client or un-replicated updates?

For single-valued attributes, `REPLACE_ATTRIBUTE` with an explicit target value is usually safer to retry than cumulative operations. For multi-valued memberships, Add/Delete only the specific value being adjusted, read before writing, and consider assertion controls if supported by server/client. **Read-then-write does not provide isolation by itself**, because another client can write between the two calls.

## 9. Limits Across Multiple LDAP Servers

An LDAP server returning `SUCCESS` does not mean all other servers have received the change. In a writer-and-replica topology, the following can occur:

```mermaid
sequenceDiagram
    participant App as Spring LDAP Application
    participant A as LDAP-A Writer
    participant B as LDAP-B Replica
    App->>A: Modify user displayName
    A-->>App: SUCCESS
    App->>B: Search user immediately after write
    B-->>App: Old value
    A-->>B: Replicate change
    App->>B: Search after synchronization
    B-->>App: New value
```

The diagram illustrates **a possibility**, not a specific replication timeframe. Consistency depends on server and configuration.

Distinguish these two statements:

- "The LDAP writer confirmed the change." — can be inferred from a valid SUCCESS response from the writer.
- "All LDAP servers hold the same data." — **cannot be inferred** from the writer's SUCCESS response alone.

Permission revocation is especially sensitive: a replica slow to update memberships can keep returning old values. Applications making authorization decisions must have policies for endpoints, freshness, caches/tokens, and fail-safe behavior when state is unclear.

Even when a server supports RFC 5805, never infer that a server-side transaction **commits simultaneously on every replica**. Replication guarantees must be checked independently.

## 10. Writing API Contracts That Are Honest About Capabilities

A common design mistake is an API returning:

```json
{
  "success": true,
  "message": "User and entire LDAP cluster updated atomically"
}
```

when the implementation merely sent two independent requests to a single writer. This is a **misleading scope claim** and tempts callers into acting on unverified state.

For multi-step workflows, expose explicit state instead:

```json
{
  "operationId": "onboard-2026-001",
  "status": "PENDING",
  "completedSteps": ["CREATE_USER"],
  "pendingSteps": ["ADD_GROUP_MEMBERSHIP"]
}
```

Once mandatory steps are verified:

```json
{
  "operationId": "onboard-2026-001",
  "status": "READY",
  "verifiedOn": "ldap-writer",
  "details": "User and membership verified on the write endpoint"
}
```

The payloads above **illustrate application contracts only**, not an LDAP standard format. If verification occurred only on the writer, `verifiedOn` must state that clearly; never say "cluster synchronized" when replicas have not been checked.

In safety-critical workflows, the application should also return **an ID to query status** and support retries by operation ID, avoiding creating a brand-new workflow every time a user clicks again.

### Distinguishing Practical Commitment Levels

| Wording in API / Docs | Use Only When |
|---|---|
| "Modify request accepted by server X" | A success response was received from X |
| "Both LDAP steps completed on writer" | Each step was confirmed; when needed, the writer was re-read |
| "Workflow ready" | All mandatory conditions for safe operation are met |
| "Change reached replica Y" | State/version was verified on Y |
| "Rollback succeeded" | State of all changes needing restoration within the claimed scope was re-verified |
| "Atomic between LDAP and SQL" | Only when a genuinely supported mechanism is verified for that scope; never claim based on `@Transactional` |
| "Outcome unknown" | Timeout/lost response or state cannot yet be verified; reconciliation required |

## 11. Checklist Before Putting a Guarantee into Technical Documentation

- [ ] Defined the **unit of atomicity**: request, entry, multiple entries, server, or multiple systems.
- [ ] Distinguished **LDAP RFC 4511** semantics from vendor extensions or proprietary behaviors.
- [ ] If multi-request transactions are required, verified both server and client support that extension/mechanism, with tests on the deployment server.
- [ ] Explicitly identified Spring's transaction manager and the `ContextSource` used by `LdapTemplate`/`LdapClient`/ODM.
- [ ] Did not assume JPA `@Transactional` will roll back LDAP.
- [ ] If using compensating transactions, also tested scenarios where **reverse operations fail**.
- [ ] Clarified where a SUCCESS response applies: which writer, which replicas, which naming context.
- [ ] Designed timeouts, `UNKNOWN` state, conditional retries, state verification, and reconciliation.
- [ ] Permission grant/revocation flows do not assume success before LDAP is verified.
- [ ] Verified TLS is enabled, and the service account has necessary permissions without overly broad ACLs.
- [ ] APIs, logs, runbooks, and dashboards reflect the exact verified guarantee level.
- [ ] Added tests for network failures, replication lag, failover, and concurrent conflicts where the application relies on them.

## 12. Testing Actual Directory Capabilities

Do not use a mocked `LdapTemplate` as proof of atomicity. Mocks only confirm which Java methods were called; they cannot prove the LDAP server applied each change, what other clients see, or whether replicas converged.

### 12.1. Functional and Failure Test Suite

| Test Case | Setup | Outcome to Evaluate |
|---|---|---|
| One valid ModifyRequest | Change two attributes on the same entry | Both changes applied |
| One ModifyRequest with an invalid item | Include one schema/ACL-violating change in the same request | No individual change from the failed request is applied |
| Two ModifyRequests, second fails | First request valid; second rejected | First request may persist; no shared rollback promised |
| Add user succeeds, Modify group rejected | Missing group write permissions or misconfiguration | User may persist; verify compensation and actual outcome |
| Timeout during Add or Modify | Drop response after server may have processed | `UNKNOWN` state; re-read before retrying |
| Compensating transaction interrupted | Connection loss or missing permissions during undo | Intermediate data may remain; detect and reconcile |
| SQL rollback after LDAP write | Call LDAP inside JPA transaction service, trigger SQL error | LDAP does not auto-roll back with SQL |
| SQL commit, LDAP callback fails | Sync via `AFTER_COMMIT` then force LDAP error | SQL remains committed; worker must recover |
| Writer A succeeds, replica B lags | Write A then read B before and after replication | Observe stale read and latency |
| Two writers modify same entry | Create controlled conflict | Analyze directory conflict resolution rules |

### 12.2. Measurement and Verification Procedure

1. Prepare a test LDAP server or replica cluster with schema and ACLs matching production.
2. Record the **before state** of the user, group, and relevant attributes.
3. Send the exact planned requests and inject an error at a fixed point; record DN, endpoint, result code, and timestamp.
4. Re-read data over **an independent LDAP connection** to the writer server, then to replicas if testing replication.
5. For timeout cases, do not automatically mark the request failed; compare actual state against desired state.
6. Evaluate retry, compensation, overwrite protection, and final business state policies.
7. Clean up test data by operation ID, deleting only entries created and owned by the test.

Test documentation must distinguish **"rollback requested"**, **"reverse command returned SUCCESS"**, and **"directory verified in desired state"**.

### 12.3. Test Skeleton with Re-Read Assertions

```java
// JUnit-style pseudocode: requires wiring an LDAP test server,
// fixtures, and a dedicated DirectoryProbe for the test environment.
@Test
void failedSecondRequestDoesNotImplyAtomicRollback() {
    String uid = "atomicity-test-001";
    seedUser(uid);

    updateFirstAttributeSuccessfully(uid);

    assertThrows(
        RuntimeException.class,
        () -> updateSecondAttributeWithInvalidValue(uid));

    // Must verify actual state; failure of the second request
    // does not prove the first request rolled back.
    assertTrue(directoryProbe.firstChangeIsStillPresent(uid));
}
```

This example is a **test skeleton**, not standalone runnable code. `seedUser`, `updateFirstAttributeSuccessfully`, `updateSecondAttributeWithInvalidValue`, and `DirectoryProbe` must be implemented according to your specific schema/server. Never stop at `assertThrows`: what must be proven is the final directory state.

## 13. Design Approaches When Business Logic Truly Demands "All or Nothing"

If the requirement "creating a user and assigning a group must take effect together" is not guaranteed across entries by the directory, consider changing the **business model**:

**Option A — Narrow the unit of change.** If the attributes to update belong to **the same entry**, group them into a single `ModifyRequest`. Do this only when the schema and domain semantics allow it; never force misplaced data just to avoid transactions.

**Option B — Accounts with a pending state.** Create the user in a disabled/unprivileged state, update memberships, verify conditions, and only then allow access. You must confirm the activation flag is actually enforced by authentication, handle replication, and define rollback if the final step fails.

**Option C — Workflow with compensation and reconciliation.** Keep a durable step log, design conditional reverse operations, retry, detect conflicts, and move to `NEEDS_REVIEW` when automatic recovery fails.

**Option D — Transactional outbox between SQL and LDAP.** When SQL is the source of truth, store business data and sync events in the same SQL transaction; a worker processes LDAP idempotently, verifies, and reconciles. This achieves **durable sync intent**, accepting eventual consistency across systems.

**Option E — Genuine transaction extensions.** Apply only when you have verified the exact product, version, client, topology, operation limits, and failure behavior required by the business. Never write code assuming an extension is active merely because the server advertises support.

Every option must align with security requirements. For permission revocation, "unsynchronized grant" and "unsynchronized revocation" carry different risk profiles; define safe behavior accordingly.

## 14. Hands-On Exercise

Implement **"Create employee and grant editors permission"** on a test LDAP server:

1. Use `LdapTemplate` to send one `ModifyRequest` with two attributes on a user entry; make one attribute invalid and verify the entire request applies no partial change.
2. Split the two changes into **two requests**, trigger an error on the second request, and observe the first request persisting.
3. Create a new user then add its DN to a group. Block the group Modify operation and describe what data remains without compensation.
4. Configure and test `ContextSourceTransactionManager` with `TransactionAwareContextSourceProxy` if supported by your Spring LDAP version and environment; contrast compensating rollback with ACID transactions.
5. Read the root DSE to gather capabilities and check RFC 5805 support in server docs if available. Conclude multi-request transaction support only after real client usage and passing tests.
6. Simulate a timeout right after the server receives a request. Implement the `UNKNOWN` state and inspect LDAP before retrying.
7. Write an API contract returning `PENDING`, `READY`, `PARTIAL`, or `NEEDS_REVIEW` based on verified state.
8. If two LDAP replicas are available, test read/write differences and revise success messages to reflect the exact verified endpoint.
9. If SQL is involved, design an outbox and state precisely what it guarantees and what it does not guarantee.

**Submission requirements:** a **claim → capability → evidence → limitation** table, at least three integration tests asserting LDAP state, and an explanation of safe handling when compensation or sync fails.

## 15. Key Takeaways

**Atomicity always has a scope.** In standard LDAP usage, the clearest guarantee is a single `ModifyRequest` containing multiple changes on **one entry**; a series of LDAP commands, multiple entries, multiple replicas, or an SQL–LDAP workflow require different mechanisms and cannot assume the same guarantee.

Spring LDAP provides directory access APIs and client-side compensating transaction support; Spring Framework manages SQL transactions and synchronization callbacks. Together, they still do not turn the system into a **distributed ACID transaction**. Without matching capabilities, design around **verifiable state, idempotency, conditional compensation, retries, reconciliation, and honest API contracts**.

### References

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): semantics of `Modify Operation` and LDAP requests.
- [RFC 5805 — LDAP Transactions](https://www.rfc-editor.org/rfc/rfc5805): optional transaction extension for compatible LDAP servers and clients.
- [RFC 4533 — LDAP Content Synchronization Operation](https://www.rfc-editor.org/rfc/rfc4533): LDAP content synchronization; does not create strongly consistent reads on its own.
- [Spring LDAP — Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, DNs, LDAP access, and version-specific transaction support.
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): `@Transactional` scope and rollback rules.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` and transaction phases.
- Documentation **for the exact LDAP product deployed**: multi-request transaction capabilities, schema/ACLs, replication, failover, and disconnection limits.
