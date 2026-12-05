# Designing Idempotent Operations and Reconciling Actual State

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish idempotency of an LDAP operation from whether a request can be resent without errors.
2. Design desired-state APIs: ensure a value is present or absent, rather than merely issuing per-call ADD/DELETE commands.
3. Handle timeouts and connection drops when it is unknown whether the LDAP server committed the change.
4. Reconcile actual state by re-reading the entry, relying on LDAP equality matching rules and a read source with appropriate read-after-write consistency.
5. Distinguish duplicate-value, missing-value, invalid-DN, insufficient-permission, and transient errors; never swallow all exceptions as a successful run.
6. Control lost updates and race conditions when multiple workers edit the same entry using LDAP Assertion Control or server-supported versioning mechanisms.
7. Build an operation journal/outbox, bounded retries, and reconciliation jobs for multi-entry update workflows.
8. Test repeated requests, post-commit timeouts, replica lag, concurrent conflicts, and partial failures against a real LDAP directory.

This lesson belongs to the **Concurrency and Consistency** chapter of the `SPRING_DATA_LDAP` module. A Java application accesses an LDAP directory service via Spring Data LDAP repositories, mapping hierarchical entries to Java objects, using DNs, `objectClass`, schema, repositories/`LdapTemplate`, CRUD, safe filters, connection security, and directory testing. When multiple requests or workers update the directory concurrently, the application must ensure the final state is correct even if an operation is retried, times out, or completes only partially.

## 1. Why Are Idempotent Operations Needed?

Suppose an application adds user An to the `developers` group:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan.tran,ou=people,dc=example,dc=org
```

The application sends an LDAP Modify ADD:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
changetype: modify
add: member
member: uid=an.nguyen,ou=people,dc=example,dc=org
```

The server may apply the change, yet the response is lost due to a network drop. The client sees only a timeout and does not know whether the request committed.

If it retries immediately, the server may return `attributeOrValueExists` because An is already a member. If the application treats every exception as a failure and runs compensation, it could mistakenly remove valid data.

```mermaid
sequenceDiagram
    participant App as Application
    participant LDAP as LDAP server
    App->>LDAP: ADD member = DN An
    LDAP->>LDAP: Commit change
    LDAP--xApp: Response lost / timeout
    App->>LDAP: Retry ADD member = DN An
    LDAP-->>App: attributeOrValueExists
    App->>LDAP: Re-read group.member
    LDAP-->>App: DN An is present
    App->>App: Mark state as achieved
```

This is a classic distributed-systems scenario: **the client cannot infer commit status solely from not receiving a response**.

### 1.1. Idempotency Is a Property of the Resulting State

An idempotent operation satisfies:

\[
f(f(x)) = f(x)
\]

That means applying the same intent multiple times causes no further state changes after the first application.

In LDAP, distinguish clearly:

| Concept | Example | Can the Raw Request Be Repeated Without Error? |
| --- | --- | --- |
| Single-value ADD command | Add DN to `member` | May fail if the value already exists |
| Single-value DELETE command | Remove DN from `member` | May fail if the value was already removed |
| Ensure-present intent | Ensure DN is present in `member` | Can be made idempotent via read, modify, and reconciliation |
| Ensure-absent intent | Ensure DN is no longer in `member` | Can be made idempotent via read, modify, and reconciliation |
| Full-set REPLACE | Set `member` to a specific set of values | State is repeatable, yet easily overwrites concurrent updates |

**Raw LDAP ADD/DELETE commands do not necessarily return success when repeated.** Idempotency must be designed at the business layer by defining the target state, inspecting actual state, and handling competing outcomes.

### 1.2. Desired State vs. Imperative Command

Compare two ways of expressing intent:

- **Command:** "Add An to developers."
- **Desired state:** "Ensure An is a member of developers."

A command describes only a single transition. Desired state describes **the condition that must hold after processing**.

| Command | Desired State |
| --- | --- |
| ADD `member=DN An` | `member` must contain DN An |
| DELETE `member=DN An` | `member` must not contain DN An |
| REPLACE `mail` | Email set must equal the authoritative email set |
| Rename user | User must reside at target DN and remain the same identity |
| Delete entry | Entry belonging to the deleted identity must no longer exist |
| Sync group | Membership in LDAP must match the chosen source of truth |

## 2. LDAP Outcomes That Require Careful Retry Handling

LDAP returns a result code for each request. Common results:

| Result Code | Name | Meaning During Updates |
| --- | --- | --- |
| 0 | `success` | Server reports the operation succeeded |
| 16 | `noSuchAttribute` | Attribute or value requested for removal does not exist |
| 20 | `attributeOrValueExists` | ADD of a value that already exists per equality matching rule |
| 32 | `noSuchObject` | Target entry DN does not exist |
| 34 | `invalidDNSyntax` | Invalid DN syntax |
| 49 | `invalidCredentials` | Invalid bind credentials |
| 50 | `insufficientAccessRights` | Bind identity lacks required permissions |
| 51 | `busy` | Server is busy; may retry per policy |
| 52 | `unavailable` | Server unavailable |
| 65 | `objectClassViolation` | Change violates entry schema/objectClass |
| 68 | `entryAlreadyExists` | ADD entry whose DN already exists |
| 122 | `assertionFailed` | Assertion Control condition did not hold |

### 2.1. Duplicate Does Not Always Mean Business Failure

If the goal is **ensure-present**, receiving result code 20 can mean:

- An earlier attempt already succeeded.
- Another worker added the value.
- An administrator just updated the group.
- The DN was formatted differently yet matches an existing value under the server's matching rule.

After re-reading and verifying the right group and member, the application can return `ALREADY_SATISFIED`.

### 2.2. Missing Value Does Not Always Mean Business Failure

If the goal is **ensure-absent**, receiving result code 16 can mean:

- The value was already removed by an earlier attempt.
- Another worker just removed the value.
- The value never existed.
- The DN in the request does not match the actual value per schema/matching rules.

Re-read the group and verify the target state. If the DN is absent and the group still exists, the goal may already be satisfied.

### 2.3. Never Turn Every Exception into Success

Never write:

```java
try {
    ldapTemplate.modifyAttributes(groupDn, changes);
} catch (Exception ignored) {
    // Wrong: actual state is unknown.
}
```

An exception may indicate wrong credentials or TLS failure, missing ACLs, missing target entry, schema violation, server busy/unavailable, pre-commit or post-commit timeout, or duplicate/missing values.

Only treat the operation as having **reached the desired state** after re-reading the exact entry and verifying the required conditions.

## 3. Designing Ensure-Present and Ensure-Absent for One Member

Assume the group uses `groupOfNames`:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan.tran,ou=people,dc=example,dc=org
```

The application wants to ensure An's DN is in `member`, or ensure An's DN is absent from `member`.

### 3.1. Ensure-Present Flow

```mermaid
flowchart TD
    A["Receive request: ensure An is in developers"] --> B["Verify group exists and caller permissions"]
    B --> C["Read member state per LDAP matching rule"]
    C --> D{"Is An already a member?"}
    D -->|Yes| E["ALREADY_SATISFIED"]
    D -->|No| F["LDAP Modify ADD single value"]
    F --> G{"Clear response received?"}
    G -->|Success| H["APPLIED"]
    G -->|Duplicate / timeout| I["Re-read group from consistent read source"]
    I --> J{"Is An currently a member?"}
    J -->|Yes| E
    J -->|No or unreadable| K["Keep error/UNKNOWN state for follow-up"]
```

### 3.2. Ensure-Absent Flow

```mermaid
flowchart TD
    A["Receive request: ensure An is not in developers"] --> B["Verify group exists and caller permissions"]
    B --> C["Read member state"]
    C --> D{"Is An currently a member?"}
    D -->|No| E["ALREADY_SATISFIED"]
    D -->|Yes| F["LDAP Modify DELETE single value"]
    F --> G{"Clear response received?"}
    G -->|Success| H["APPLIED"]
    G -->|Missing value / timeout| I["Re-read group"]
    I --> J{"Is An still a member?"}
    J -->|No| E
    J -->|Yes or unreadable| K["Keep error/UNKNOWN state for follow-up"]
```

### 3.3. Verify Group Existence Separately

A search filter `(member=DN An)` returning empty may happen because the group exists without An, the group does not exist, the bind account lacks read/search permissions, or the search base/scope is wrong.

Therefore, when the business rule requires "ensuring membership of an **existing group**", verify group existence separately before treating an empty filter match as `ALREADY_ABSENT`.

For APIs intended to create the group if missing, that is a distinct workflow: separate **create group** from **ensure membership**.

## 4. Java Example with Spring LDAP

The following example applies to `groupOfNames` with `ContextSource.base` set to `dc=example,dc=org`:

- `groupRelativeDn` is the group's relative DN, e.g., `cn=developers,ou=groups`.
- `memberFullDn` is the user's full DN, e.g., `uid=an.nguyen,ou=people,dc=example,dc=org`.
- The check query uses `LdapQueryBuilder` so the LDAP server evaluates the equality matching rule for `member`.
- Writes use `LdapTemplate.modifyAttributes` to ADD/REMOVE exactly one value.

### 4.1. Illustrative Code

```java
import java.util.List;

import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class GroupMembershipService {

    public enum Result {
        APPLIED,
        ALREADY_SATISFIED
    }

    private final LdapTemplate ldapTemplate;

    public GroupMembershipService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Result ensureMemberPresent(
            Name groupRelativeDn,
            Name memberFullDn) {

        requireDn(groupRelativeDn, "groupRelativeDn");
        requireDn(memberFullDn, "memberFullDn");
        assertGroupExists(groupRelativeDn);

        if (containsMember(groupRelativeDn, memberFullDn)) {
            return Result.ALREADY_SATISFIED;
        }

        ModificationItem add = new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("member", memberFullDn.toString())
        );

        try {
            ldapTemplate.modifyAttributes(
                groupRelativeDn,
                new ModificationItem[] {add}
            );
            return Result.APPLIED;
        } catch (RuntimeException writeFailure) {
            // Response may have been lost after server commit.
            try {
                if (containsMember(groupRelativeDn, memberFullDn)) {
                    return Result.ALREADY_SATISFIED;
                }
            } catch (RuntimeException readFailure) {
                writeFailure.addSuppressed(readFailure);
            }
            throw writeFailure;
        }
    }

    public Result ensureMemberAbsent(
            Name groupRelativeDn,
            Name memberFullDn) {

        requireDn(groupRelativeDn, "groupRelativeDn");
        requireDn(memberFullDn, "memberFullDn");
        assertGroupExists(groupRelativeDn);

        if (!containsMember(groupRelativeDn, memberFullDn)) {
            return Result.ALREADY_SATISFIED;
        }

        ModificationItem remove = new ModificationItem(
            DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("member", memberFullDn.toString())
        );

        try {
            ldapTemplate.modifyAttributes(
                groupRelativeDn,
                new ModificationItem[] {remove}
            );
            return Result.APPLIED;
        } catch (RuntimeException writeFailure) {
            // Consider satisfied only if the group still exists and member is absent.
            try {
                assertGroupExists(groupRelativeDn);
                if (!containsMember(groupRelativeDn, memberFullDn)) {
                    return Result.ALREADY_SATISFIED;
                }
            } catch (RuntimeException readFailure) {
                writeFailure.addSuppressed(readFailure);
            }
            throw writeFailure;
        }
    }

    private boolean containsMember(
            Name groupRelativeDn,
            Name memberFullDn) {

        LdapQuery membershipQuery = query()
            .base(groupRelativeDn.toString())
            .searchScope(SearchScope.OBJECT)
            .attributes("cn")
            .where("objectClass").is("groupOfNames")
            .and("member").is(memberFullDn.toString());

        List<String> matches = ldapTemplate.search(
            membershipQuery,
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get()
        );

        return !matches.isEmpty();
    }

    private void assertGroupExists(Name groupRelativeDn) {
        ldapTemplate.lookup(
            groupRelativeDn,
            (AttributesMapper<Boolean>) attrs -> Boolean.TRUE
        );
    }

    private static void requireDn(Name dn, String name) {
        if (dn == null || dn.size() == 0) {
            throw new IllegalArgumentException(name + " is required");
        }
    }
}
```

### 4.2. What This Code Guarantees and Its Limits

This code demonstrates an **ensure-state pattern with post-error reconciliation**:

- Verifies the group exists before modifying.
- Skips sending Modify if the target state already holds.
- ADDs or REMOVEs only **one `member` value**.
- If writing throws an exception, re-reads to check whether the target state was nonetheless reached.
- If readback fails to verify, preserves the original exception and attaches the readback error so the caller can handle the uncertain state.

However, it is **not a linearizable compare-and-set operation**:

- A race window exists between the read and Modify steps.
- Another worker can mutate the group after the read.
- Readback results are trustworthy only when reading from an endpoint with appropriate consistency, not a lagging replica.
- The methods support only `groupOfNames`/`member`; groups using `uniqueMember` or `memberUid` need separate adapters.
- Callers must still enforce business authorization rather than relying solely on the service account's ACLs.
- If the group is deleted after the initial lookup, Modify may fail; never mistake a non-existent group for absent membership.

If the read query fails due to ACLs or server unavailability, the code throws an error instead of assuming success. That behavior is essential whenever actual state cannot be verified.

### 4.3. Relative DN and Full DN

Example invocation:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name groupRelativeDn = LdapNameBuilder
    .newInstance("ou=groups")
    .add("cn", "developers")
    .build();

Name memberFullDn = LdapNameBuilder
    .newInstance("dc=example,dc=org")
    .add("ou", "people")
    .add("uid", "an.nguyen")
    .build();

GroupMembershipService.Result result =
    service.ensureMemberPresent(groupRelativeDn, memberFullDn);
```

Never swap the two DN forms:

- The group DN is the **address of the entry being modified**, typically relative to the `ContextSource` base in these examples.
- The user DN is the **value stored in `member`**, typically a full DN.
- Use a builder rather than concatenating strings from user input.
- A parseable DN does not prove an entry exists; look up or search against the right server.

## 5. Reconciling Actual State Instead of Only Inspecting Responses

A success response shows the server accepted the operation, yet multi-replica/multi-worker applications must still check **the state the business cares about**.

### 5.1. Target-Condition Reconciliation

Example goal:

```text
Desired:
  group developers has member An
  group developers does not have member Mai

Actual:
  member = {Lan, An, Mai}
```

Reconciliation outcome:

```text
An:
  Already present -> do not send ADD

Mai:
  Present -> send single-value REMOVE

Lan:
  Outside desired change -> leave untouched
```

Do not read the full list and REPLACE with a stale snapshot when you only want to change An/Mai. A REPLACE could wipe out another member just added by an administrator.

### 5.2. Reconciliation Requires an Authoritative Source

Before fixing drift, establish **which system owns the desired state**:

| Model | Source of Desired State | Role of LDAP |
| --- | --- | --- |
| LDAP is system of record | LDAP entries/attributes | Authoritative data source |
| Application manages groups | Application database or identity service | Projection synchronized to LDAP |
| Bidirectional sync | Requires per-attribute/field ownership rules | Both systems exchange versioned changes |
| Multiple apps writing | Requires authorization and merge rules | Directory is shared by competing actors |

If both a database and LDAP are treated as authoritative for the same membership without arbitration rules, reconciliation can endlessly add and delete the same value.

**Without a clear source of desired state, you cannot decide which LDAP data constitutes drift.**

### 5.3. Comparison Model

```mermaid
flowchart LR
    D["Desired state from authoritative source"] --> R["Reconciliation worker"]
    L["Actual state in LDAP"] --> R
    R --> C{"Difference?"}
    C -->|No| S["Mark synchronized"]
    C -->|Yes| P["Create repeatable operation"]
    P --> W["LDAP Modify"]
    W --> V["Re-read and verify"]
    V --> S
```

The reconciliation worker must scope itself to attributes and entries the application is authorized to manage. Never scan and overwrite the whole DIT if the service owns only one specific OU/group.

## 6. Handling Timeouts and Unknown Outcomes

### 6.1. A Timeout Does Not Mean the Operation Did Not Run

A client can time out at several points:

1. The request never reached the server.
2. The server received the request but did not execute it yet.
3. The server finished executing, before sending the response.
4. The response was sent, but the network dropped.
5. The client received the response, then crashed before saving the outcome to its database.

In cases 3–5, the directory state may have changed even though the application never recorded success.

```mermaid
sequenceDiagram
    participant Worker
    participant LDAP
    participant Journal as Operation journal
    Worker->>Journal: Write PENDING
    Worker->>Journal: Write APPLYING
    Worker->>LDAP: Modify ADD/DELETE
    LDAP->>LDAP: Commit
    LDAP--xWorker: Timeout / process crash
    Worker->>Journal: Re-read unfinished operation
    Worker->>LDAP: Query actual state
    LDAP-->>Worker: Current state
    Worker->>Journal: APPLIED or UNKNOWN/CONFLICT
```

### 6.2. States of an Operation

An operation journal can track statuses such as:

| Status | Meaning |
| --- | --- |
| `PENDING` | Intent recorded, not yet sent to LDAP |
| `APPLYING` | Worker is executing the request |
| `UNKNOWN` | Uncertain whether the request committed |
| `APPLIED` | Desired state verified in LDAP |
| `ALREADY_SATISFIED` | Target state already matched before write or was achieved by another actor |
| `CONFLICT` | Actual state conflicts with intent or identity no longer matches |
| `RETRYABLE` | Transient error eligible for retry |
| `FAILED` | Non-retryable error requiring config/permission/data fixes |

`UNKNOWN` is a critical state: never convert it into `FAILED` or `APPLIED` solely on the basis of a timeout.

### 6.3. Recovery Procedure

When a worker restarts:

1. Find `APPLYING` or `UNKNOWN` operations whose lease has expired.
2. Re-read the **entry matching the exact identity** in LDAP.
3. Evaluate the desired-state condition.
4. If already achieved, mark `APPLIED`/`ALREADY_SATISFIED`.
5. If not yet achieved and no conflict exists, re-send the ensure-state operation.
6. If the DN was reused for a different entry or the desired-state source changed, mark `CONFLICT` for handling.
7. If unreadable due to LDAP unavailability/ACL, keep `UNKNOWN` or `RETRYABLE` and retry with backoff.

**Never automatically roll back simply because the client missed a response.** A rollback could undo a committed operation and destroy another worker's valid change.

## 7. Operation IDs, Journals, and Outbox

### 7.1. Why Is an Operation ID Needed?

Suppose a client submits the same request twice due to double-clicking, gateway retries, and queue redelivery. The application needs to recognize them as **the same business intent**.

An operation record might store:

```text
operationId: 8c0f... (UUID)
operationType: ENSURE_MEMBER_PRESENT
targetIdentity: group-stable-id
targetDnAtRequest: cn=developers,ou=groups,dc=example,dc=org
attribute: member
valueIdentity: person-stable-id
valueDnAtRequest: uid=an.nguyen,ou=people,dc=example,dc=org
desiredState: PRESENT
status: PENDING
attempt: 0
createdAt: ...
updatedAt: ...
```

These fields are illustrative; avoid storing passwords, access tokens, or unnecessary personal data. DNs may be sensitive under organizational policy, so restrict journal read access and retention periods.

**The LDAP server does not understand this operationId on its own.** The application-tier journal deduplicates requests and recovers workflows. To determine commit status after a crash, the worker still must inspect actual directory state.

### 7.2. Outbox When the Application Database Is Authoritative

If the application database manages membership and LDAP is a projection, a **transactional outbox** can be used:

```mermaid
flowchart TD
    A["API receives request to add user to group"] --> B["DB transaction"]
    B --> C["Update desired membership"]
    B --> D["Write outbox event in same transaction"]
    D --> E["Worker reads outbox"]
    E --> F["Ensure membership in LDAP"]
    F --> G["Re-read actual state"]
    G --> H["Mark event applied"]
    H --> I["Periodic reconciliation"]
```

The database transaction ensures desired state and outbox event are written atomically **inside the database**. It does not make the subsequent LDAP operation part of that same transaction.

If the worker crashes after LDAP commits but before marking the outbox event done, the event will be redelivered. **Idempotent ensure-state** and reconciliation allow the subsequent attempt to recognize that the state is already satisfied.

### 7.3. Do Not Assume Exactly-Once Delivery

With networks, queues, and process crashes, practical systems are designed around:

- **At-least-once delivery:** an event can be delivered multiple times.
- **Idempotent consumer:** repeated worker execution still converges on the desired state.
- **Durable journal:** tracks which work remains pending/unknown.
- **Reconciliation:** detects drift even if events were lost or unexpected failures occurred.

Never claim "exactly once" merely because a message queue supports acknowledgements. Queue acknowledgements do not prove LDAP and the database committed atomically.

## 8. ADD, DELETE, and RENAME of Entries Also Need Reconciliation

### 8.1. Adding an Entry

An ADD request can time out after the server already created the entry:

- On retry, if `entryAlreadyExists` is returned, look up the target DN.
- Compare the stable identity or required authoritative attributes.
- If the entry matches the exact object the operation intended to create, the desired state can be considered achieved.
- If the DN is already occupied by a different entry, return `CONFLICT`; never treat every `entryAlreadyExists` as success.

Never rely solely on `cn` or DN as proof of identity if those values can be renamed or reused.

### 8.2. Deleting an Entry

If retrying DELETE returns `noSuchObject`:

- Verify the entry belonging to the target identity is truly absent.
- If DNs can be reused, check the stable ID before deleting or concluding.
- Never delete a newly created entry at the same DN after the original operation already completed.

If the business goal is to delete "the object with ID X", distinguish **object X** from **whatever entry currently occupies the old DN**.

### 8.3. Renaming/Moving an Entry

After a Modify DN timeout:

| Re-Read State | Action |
| --- | --- |
| Old DN has matching stable ID, new DN empty | Rename likely did not commit; may proceed per policy |
| Old DN empty, new DN has matching stable ID | Rename already reached desired state |
| New DN holds a different stable ID | Conflict; do not overwrite target entry |
| Both old and new DNs hold entries | Investigate; do not assume success |
| Neither DN is readable | UNKNOWN; await readability/reconciliation |
| Both old and new DNs empty | May have been deleted or wrong lookup; inspect journal/audit |

A DN is an **address**, not necessarily an immutable identity. When the server provides durable IDs such as `entryUUID` or `objectGUID`, use them to verify the same entry across renames/moves. These attributes are server-dependent and must not be assumed identical across all directories.

## 9. Concurrency: Read-Modify-Write Can Lose Updates

Suppose a group has:

```text
member = {An, Lan}
```

Two workers both read the snapshot:

- Worker A wants to add Minh.
- Worker B wants to add Mai.

If each builds a new set and sends REPLACE:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant LDAP
    A->>LDAP: Read {An, Lan}
    B->>LDAP: Read {An, Lan}
    A->>A: Build {An, Lan, Minh}
    B->>B: Build {An, Lan, Mai}
    A->>LDAP: REPLACE member = {An, Lan, Minh}
    B->>LDAP: REPLACE member = {An, Lan, Mai}
    Note over LDAP: Minh is lost because B used a stale snapshot
```

Both requests may succeed, leaving only Mai in the final result. This is a **lost update**.

### 9.1. Modifying One Value with ADD/DELETE

If the goal is to add Minh and Mai independently, each worker should send:

```text
Worker A: ADD member = DN Minh
Worker B: ADD member = DN Mai
```

Both ModifyRequests on the same entry are processed by the server; each modifies only one value. This typically avoids overwriting the membership set from stale snapshots.

Still, you must handle:

- Two workers concurrently ADDing the same DN.
- One worker ADDing while another DELETEs the same DN.
- Whether business rules allow or forbid conflicting intents.
- Commit order potentially determining the final state.

**Idempotency does not resolve conflicting intents.** If two actors desire different states, you need ownership rules, versioning, or a conflict policy.

### 9.2. REPLACE Can Be Idempotent Yet Still Unsafe

Repeating `REPLACE member={An,Lan,Mai}` multiple times converges to the same set when no other writer interferes. Yet it can erase newer changes from other actors.

Distinguish:

- **Idempotent:** repeating the same operation yields the same state.
- **Concurrent-safe:** does not lose valid updates from other actors.
- **Atomic:** server does not expose partial intermediate states.
- **Consistent:** readers observe states satisfying defined guarantees.

An operation can be idempotent yet **not concurrent-safe**.

## 10. LDAP Assertion Control for Precondition Checks During Writes

RFC 4528 defines **LDAP Assertion Control**, OID:

```text
1.3.6.1.1.12
```

This control lets the client attach a filter as a **precondition** on an LDAP operation. The server evaluates the assertion against the target entry while executing the operation; if the condition is false, the operation fails with `assertionFailed` (result code 122).

Conceptual example:

```text
Apply change only if entry still has:
  modifyTimestamp = previously read timestamp

Or:
  appRevision = 42
```

This detects stale snapshots before mutating data.

### 10.1. Comparing Read-Check-Write and Assertions

| Approach | Issue |
| --- | --- |
| Read, then Compare request, then Modify | Another actor can modify between Compare and Modify |
| Read, then unconditional Modify | Can overwrite newer state |
| Modify with Assertion Control | Server evaluates precondition atomically with the operation on target entry |
| LDAP transaction extension | Can group multiple operations if server supports it; not portable |

**A separate Compare operation does not create compare-and-set.** Attach the assertion control to the write operation itself.

### 10.2. Using a Version Attribute When Possible

If your application owns a custom schema, it can define a revision attribute:

```text
appRevision: 42
```

The client reads revision 42 and sends a Modify asserting revision is still 42 while incrementing it to 43 in the same request. If another actor updated first, the assertion fails and the client must re-read and decide.

Some directories have their own operational change tokens:

- OpenLDAP can provide `entryCSN` per replication/provider semantics.
- Active Directory has `uSNChanged` per naming context/DC.
- `modifyTimestamp` is a common operational attribute, yet its resolution and semantics do not make it a portable version counter.

Never use these attributes as global versions without understanding their scope, replication behavior, and server update semantics.

### 10.3. Limits of Assertion Control

- The server must support RFC 4528 and permit the control.
- The client must send the control properly; do not assume every `LdapTemplate` API attaches assertions automatically.
- An assertion checks **the entry being operated on**, and does not create a multi-entry transaction.
- An unsupported critical control typically fails with unavailable critical extension; never silently drop the control.
- If the condition references an unreadable attribute or lacks the expected matching rule, choose another design.

With JNDI, controls are sent through `LdapContext` LDAPv3 controls; with Spring LDAP, inspect your exact version's API/context callbacks to manage control lifecycles safely. Never copy a control snippet from another provider without integration testing.

## 11. LDAP Transactions Are Not a Default Portable Feature

RFC 5805 describes the LDAP Transactions Extension, but support is **server-dependent**. Not every OpenLDAP deployment, Active Directory domain, or LDAP appliance provides the same capabilities.

If a server supports the transaction extension, multiple LDAP operations can be grouped according to the product's documented semantics. However:

- Spring `@Transactional` does not create an RFC 5805 LDAP transaction by default.
- An LDAP transaction does not encompass the application database.
- Replication and external systems do not commit as part of a distributed transaction automatically.
- You must verify extension support, ACLs, operation limits, and abort/disconnect behavior.

For multi-group or multi-entry workflows, **journal + idempotent operations + reconciliation** is usually far easier to operate than relying on a non-portable transaction extension.

## 12. Reconciliation for Multi-Entry Workflows

Suppose an application needs to add An to three groups:

```text
developers
reviewers
engineering
```

Outcome:

```text
developers: success
reviewers: timeout (unknown)
engineering: insufficientAccessRights
```

Never report "completed" merely because one of the three groups succeeded.

### 12.1. Recording Progress per Target

A parent operation can contain child tasks:

| Operation | Target | Desired State | Status |
| --- | --- | --- | --- |
| op-100 | developers | An PRESENT | APPLIED |
| op-100 | reviewers | An PRESENT | UNKNOWN |
| op-100 | engineering | An PRESENT | FAILED / ACL |
| op-100 | Overall | An in all three groups | PARTIAL |

Each subtask needs its own operation ID or idempotency key, target identity, desired state, attempt count, and reconciliation outcome.

### 12.2. Never Compensate Blindly

A dangerous handling pattern:

- developers succeeded.
- reviewers timed out.
- engineering was rejected by ACL.
- The application automatically removes An from developers to "roll back everything".

Meanwhile, an administrator may have added An to developers for a separate valid reason. Blind compensation erases someone else's change.

Before compensating:

1. Determine which operations actually committed.
2. Inspect current state and value actor/owner if audit history exists.
3. Verify whether compensation still aligns with the latest desired state.
4. If evidence is insufficient, mark PARTIAL/CONFLICT and escalate to reconciliation or an authorized operator.

In many identity workflows, **moving forward toward the approved desired state** is safer than rolling back on stale assumptions.

### 12.3. Saga/Outbox and Final State

```mermaid
flowchart TD
    A["DB updates desired memberships + outbox"] --> B["Worker processes developers"]
    B --> C["Ensure + readback"]
    C --> D["Worker processes reviewers"]
    D --> E["Ensure + readback"]
    E --> F["Worker processes engineering"]
    F --> G["Ensure + readback"]
    G --> H{"All achieved?"}
    H -->|Yes| I["COMPLETED"]
    H -->|No, transient error| J["RETRYABLE / UNKNOWN"]
    H -->|No, conflict or ACL| K["PARTIAL / NEEDS_ATTENTION"]
    J --> L["Retry with backoff + reconcile"]
```

A workflow may span multiple worker runs. The overall status transitions to `COMPLETED` only when **every mandatory task has been verified**.

## 13. Classified and Bounded Retries

Do not retry every error the same way.

| Error Category | Example | Policy |
| --- | --- | --- |
| State already reached | Duplicate ADD, readback confirms member present | Return ALREADY_SATISFIED |
| State already absent | Missing-value DELETE, readback confirms absent | Return ALREADY_SATISFIED |
| Transient failure | Server busy/unavailable, network reset | Backoff, max attempts, reconciliation |
| Unknown outcome | Timeout after sending Modify | Read actual state before retrying |
| Data error | Invalid DN, objectClassViolation | Do not retry until data/schema is fixed |
| Permission error | Invalid credentials, insufficientAccessRights | Do not keep retrying; fix config/ACLs |
| Conflict | Assertion failed, target DN claimed by other identity | Re-read and apply conflict policy |
| Limit exceeded | Size/time/admin limit | Reduce scope, paginate, optimize query, or request proper privileges |

### 13.1. Exponential Backoff and Jitter

Example strategy:

```text
attempt 1: delay ~200 ms
attempt 2: delay ~400 ms
attempt 3: delay ~800 ms
attempt 4: delay ~1.6 s
...
delay = min(maxDelay, baseDelay * 2^attempt) + randomJitter
```

These are illustrative values; tune according to latency, SLAs, and LDAP server limits. Configure:

- Maximum attempt count.
- Overall operation deadline.
- Jitter so multiple workers do not retry in lockstep.
- Circuit breaker or concurrency limits when the server is overloaded.
- Dead-letter/needs-attention queue for non-recoverable errors.

After every timeout, **reconcile before re-sending a write**. Backoff does not replace reading state.

### 13.2. Do Not Retry Non-Recoverable Errors

Errors such as `invalidCredentials` or `insufficientAccessRights` are rarely resolved by waiting 500 ms and trying again. Relentless retries can trigger account lockouts or amplify server load.

## 14. Periodic Reconciliation and Drift Detection

An event-driven worker can miss events due to misconfiguration, queue issues, deployments, or out-of-band edits. Critical systems therefore need **periodic reconciliation**.

### 14.1. Reconciliation Scope

- Only groups/users owned by the application.
- Only attributes defined in the sync contract.
- Only naming contexts/OUs the service is authorized to manage.
- Bounded page sizes, runtimes, and query rates.
- A **dry-run** mode reporting drift without mutating data.
- Auditing of every auto-fix and count of changed values.

Never scan the entire DIT and delete every value missing from your database if your database is only authoritative for a subset of memberships.

### 14.2. Common Types of Drift

| Drift | Example | Action |
| --- | --- | --- |
| Missing value | Desired has An, LDAP does not | Ensure-present |
| Extra value | Desired omits Mai, LDAP still has Mai | Ensure-absent if app owns that value |
| Stale DN | User's DN changed, group retains old DN | Resolve new identity then reconcile |
| Duplicate event | Same request processed multiple times | Deduplicate + ensure-state |
| Partial update | One group succeeded, another timed out | Resume per subtask |
| Replica lag | Writer updated, reader does not see it yet | Wait for consistency; read proper endpoint |
| Identity conflict | Old DN reused by another entry | Do not auto-fix; verify stable ID |
| Schema drift | Attribute/objectClass deviates from contract | Alert; do not force writes |

### 14.3. Cursors, Watermarks, and Full Scans

For large directories, you can use:

- Product-specific incremental change tracking.
- Operational change attributes such as `entryCSN` or `uSNChanged` when semantics are thoroughly understood.
- LDAP Content Synchronization or persistent search if supported by the server.
- Paginated periodic full scans to catch residual drift.

Never use `modifyTimestamp` as a flawless change feed across every server: replication, timestamp resolution, and update semantics vary.

## 15. Security and Data Safety in Repeatable Operations

An idempotent API is still dangerous if the caller is unauthorized to request that desired state.

- Verify the caller's **business authorization** before writing to LDAP with a service account.
- Grant the service account write access only to required entries/attributes.
- Use LDAPS/StartTLS with certificate validation.
- Use `LdapNameBuilder` for DNs and `LdapQueryBuilder` for dynamic filters.
- Never log or store bind passwords, tokens, or raw credentials in the operation journal.
- Protect the journal because DNs and group memberships may be sensitive data.
- Never allow clients to supply arbitrary group DNs to a privileged writer.
- Enforce limits on batch sizes, retry counts, request rates, and reconciliation runtime.
- Audit operation ID, actor, target identity, desired state, outcome, and timestamp per policy.
- For sensitive role changes, re-verify authorities/caches/sessions after directory convergence.

**Idempotency does not imply authorization.** Authorization must be evaluated for every business intent and target.

## 16. Testing Idempotency, Concurrency, and Reconciliation

Mocks can verify that a service calls the right API, yet cannot prove an LDAP server handles schema, matching rules, ACLs, transactions/controls, or replication accurately.

### 16.1. Minimal LDAP Fixture

```ldif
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

dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen

dn: uid=lan.tran,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan.tran
cn: Lan Tran
sn: Tran

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan.tran,ou=people,dc=example,dc=org
```

The fixture starts with Lan as initial member; An is the new user added/removed in tests.

### 16.2. Test Matrix

| Test | Action | Expected Outcome |
| --- | --- | --- |
| First ensure-present | Add An | APPLIED, An appears |
| Second ensure-present | Resend same intent | ALREADY_SATISFIED, no duplicate |
| First ensure-absent | Remove An | APPLIED, An absent |
| Second ensure-absent | Resend | ALREADY_SATISFIED |
| Race duplicate | Two workers concurrently ADD An | One mutates; other re-reads and converges |
| Delete race | Two workers concurrently REMOVE An | One deletes; other verifies absent |
| Pre-commit timeout | Request fails to reach server | Readback sees unmet state; bounded retry |
| Post-commit timeout | Server commits, response dropped | Readback sees desired state; no blind re-write |
| Crash after LDAP commit | Process dies before updating journal | New worker reconciles and marks applied |
| Replica lag | Write primary, read stale replica | Do not conclude failure from stale read |
| Non-existent group | Ensure member | Target-missing error; never report absent success |
| Read-only ACL | Send Modify | insufficientAccessRights; no infinite retries |
| Remove last member | GroupOfNames has one member left | Schema rejects or explicit group policy handles it |
| Concurrent REPLACE | Two workers use different snapshots | Test exposes lost update |
| Assertion Control | Revision changes before Modify | assertionFailed, worker re-reads |
| Reused DN | Another entry claims old DN | CONFLICT based on stable identity |
| Multi-group partial | One group fails, another succeeds | Journal preserves per-group progress |
| Dry-run reconciliation | Introduce drift | Reports drift without modifying LDAP |
| Retry deadline | Prolonged server unavailability | Stops retrying and transitions to needs-attention |

### 16.3. Testing with Two Concurrent Workers

Use a `CountDownLatch` or barrier in JUnit so two threads read state before dispatching ADD. The goal is to trigger a controlled race:

```java
// Test sketch: LDAP fixture and service are test resources.
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Callable<GroupMembershipService.Result> task = () -> {
    ready.countDown();
    start.await();
    return service.ensureMemberPresent(groupDn, anDn);
};

Future<GroupMembershipService.Result> first = executor.submit(task);
Future<GroupMembershipService.Result> second = executor.submit(task);

ready.await();
start.countDown();

GroupMembershipService.Result r1 = first.get();
GroupMembershipService.Result r2 = second.get();

// Read group on LDAP server: member An appears once.
assertTrue(readMembers(groupDn).contains(anDn));
```

This is a sketch; create/shut down the executor, handle test timeouts, and reset fixtures in real tests. Never merely assert the two futures threw no errors; **re-read the LDAP state** and verify other members remain intact.

### 16.4. Fault Injection for Post-Commit Timeouts

An essential test:

1. LDAP server receives Modify ADD and commits.
2. A test proxy blocks or drops the response to the client.
3. Application catches the timeout and records operation `UNKNOWN`.
4. Worker restarts or retries.
5. Worker queries the group from a consistent endpoint.
6. Worker sees An is already a member and marks `APPLIED`/`ALREADY_SATISFIED`.
7. Verify existing member Lan was not lost.

This test proves the application survives scenarios where **the server changed state without the client knowing**.

### 16.5. Testing Multi-Entry Reconciliation

Create three groups; arrange for one to succeed, one to time out post-commit, and one to fail with an ACL error. Verify:

- Overall operation does not report COMPLETED.
- The successful task is not destructively re-written.
- The UNKNOWN task is re-read.
- The ACL task moves to NEEDS_ATTENTION/FAILED without endless retries.
- Once permissions are fixed, reconciliation resumes and converges.
- No blind compensation removes valid memberships added by other actors.

## 17. Common Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| Retry ADD gets duplicate error | Prior attempt committed or another actor added | Readback; if member present, return ALREADY_SATISFIED |
| Retry DELETE gets noSuchAttribute | Value already removed | Readback; verify group still exists and member is absent |
| Timeout treated as definite failure | Client missed response | Mark UNKNOWN and reconcile |
| All exceptions swallowed | Missing error classification | Mark achieved only after verifying actual state |
| Unbounded retries | Missing deadline/backoff | Bound attempts; add exponential backoff and jitter |
| Other members lost after sync | REPLACE from stale snapshot | Single-value ADD/REMOVE or assertion/versioning |
| Two workers add/remove opposite ways | No conflict policy | Define owner, version, or conflict resolution |
| Missing group reported as absent | Empty filter treated as membership absent | Look up group separately |
| Readback shows stale value | Reading lagging replica | Read from writer or consistency-guaranteed endpoint |
| Rename retry hits existing DN | Target DN claimed or rename already committed | Compare stable identity; never conclude from DN alone |
| Rollback erases other actor's edit | Compensation based on old snapshot | Reconcile toward current desired state |
| Duplicate outbox processing writes repeatedly | Non-idempotent consumer | Operation ID + ensure-state + readback |
| Assertion failed blindly retried | Precondition changed | Re-read and decide from new state |
| LDAP transaction does not work | Server lacks extension support | Use workflow journal/reconciliation |

## 18. Self-Check Exercises

Suppose the `developers` group initially contains Lan. The application wants to ensure An is present and Mai is absent.

**Question A.** Why can a committed LDAP ADD that timed out on the client still cause a retry to receive `attributeOrValueExists`?

**Question B.** With desired state "An must be a member", when ADD returns result code 20, what must be done before returning success?

**Question C.** With desired state "Mai is not a member", why can `noSuchAttribute` indicate the goal is already met?

**Question D.** Why is an empty `member=DN` search insufficient to prove the group does not exist?

**Question E.** Why is an ensure-present method that reads first and then ADDs still not linearizable with two workers?

**Question F.** How does LDAP Assertion Control differ from a separate Compare request?

**Question G.** Why can `REPLACE_ATTRIBUTE` with a previously read member set lose another actor's update even though REPLACE is idempotent?

**Question H.** After a Modify DN timeout, why can you not conclude success solely because the target DN exists?

**Question I.** What does a transactional outbox guarantee inside the database, and what does it not guarantee between the database and LDAP?

**Question J.** When a workflow updates three groups and only two have been verified, what should the overall status be?

### Suggested Answers

- **A:** The server may have committed before the response was lost; the retried ADD hits the already-present value.
- **B:** Re-read the exact group from a consistent endpoint; if the member is genuinely present, the desired state is met; otherwise preserve error/UNKNOWN.
- **C:** The value was removed by an earlier attempt or another actor; verify the group still exists and the member is absent.
- **D:** A missing group, ACL restrictions, wrong scope, or wrong filter can also return empty results; look up the group separately.
- **E:** Another actor can mutate between read and ADD; duplicates can occur. True CAS requires assertion control/versioning if supported by the server.
- **F:** Compare and Modify are two separate operations with a race window in between; assertion control attaches the condition to Modify itself.
- **G:** REPLACE can overwrite a member added after the snapshot was read, even though repeating the same set leaves the same state.
- **H:** The target DN might already belong to a different entry; inspect stable identity, old DN, and actual state.
- **I:** Outbox records desired state and event atomically inside the database; it does not form a shared transaction with LDAP.
- **J:** PARTIAL/UNKNOWN or NEEDS_ATTENTION depending on errors; only COMPLETED when every mandatory target is verified.

## 19. Key Takeaways

- **Design around desired state:** ensure-present and ensure-absent are far more resilient than retrying raw ADD/DELETE commands as-is.
- **A timeout is an unknown state**, not proof the server failed to commit.
- **Re-read the right entry from the right endpoint** before retrying; rely on LDAP matching rules rather than Java string comparisons alone.
- **Duplicate/missing value errors are signals to reconcile**, not excuses to swallow every exception.
- **Idempotent does not mean concurrent-safe:** REPLACE can be repeatable yet still lose updates from other actors.
- Use single-value ADD/REMOVE, Assertion Control, or versioning when race detection is required.
- For multi-entry workflows, use an operation journal/outbox, per-task progress tracking, bounded retries, and periodic reconciliation.
- Never compensate blindly; always verify identity and the latest desired state before reverting changes.
- Test post-commit timeouts, crashes, replica lag, duplicate requests, ACLs, and partial failures against a real LDAP server or isolated test environment.

## References

1. [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html) — Modify, Add, Delete, Modify DN, and result codes.
2. [RFC 4528 — Lightweight Directory Access Protocol (LDAP) Assertion Control](https://www.rfc-editor.org/rfc/rfc4528.html) — atomic conditions attached to operations.
3. [RFC 5805 — Lightweight Directory Access Protocol (LDAP) Transactions](https://www.rfc-editor.org/rfc/rfc5805.html) — server-dependent transaction extension.
4. [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517.html) — equality matching rules.
5. [RFC 4514 — LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html) and [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html) — DN and filter escaping.
6. [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html) — `groupOfNames` and `member`.
7. [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html) — `lookup`, `search`, and `modifyAttributes`.
8. [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — ContextSource, query builder, and LDAP operations.
9. [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — repositories and Object-Directory Mapping.
10. [Microsoft — LDAP Result Codes](https://learn.microsoft.com/en-us/windows/win32/ldap/ldap-result-codes) — result codes in the Active Directory LDAP client API.
