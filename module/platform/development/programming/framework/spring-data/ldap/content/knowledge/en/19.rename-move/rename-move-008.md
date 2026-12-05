# Designing a Move Workflow with Verification and Recovery

## 1. Moving an LDAP Entry Is a Workflow, Not Just a Rename Command

In **Spring Data LDAP**, each directory entry is identified by a **Distinguished Name (DN)**. The DN describes the entry's position in the directory tree, for example:

~~~text
uid=alice,ou=people,dc=example,dc=org
~~~

When Alice moves to the contractor unit, the entry may be moved to another branch:

~~~text
Old DN: uid=alice,ou=people,dc=example,dc=org
New DN: uid=alice,ou=contractors,dc=example,dc=org
~~~

At the LDAP layer, this operation is typically represented by **ModifyDN**. Spring LDAP provides `LdapTemplate.rename(...)` to send the corresponding request to the directory server.

However, a move request in a real system can also affect:

- Groups storing the user's DN in `member` or `uniqueMember`.
- Attributes such as `manager`, `owner`, `seeAlso`, and custom attributes.
- Child entries if moving an OU or subtree.
- Repository entities holding the old DN in `@Id`.
- Databases, caches, search indexes, sessions, tokens, and integrated systems.
- Concurrent write flows that may continue using the old DN.
- Replicas that may observe the change at different times.

Therefore, a successful `rename` command only proves the server accepted the ModifyDN operation. It **does not prove that all relationships and data copies are consistent**.

This lesson guides you through designing a move workflow with verification, progress persistence, resumability after failures, and recovery plans. The focus is on **pre-checks, coordinated execution, post-verification, and completing only once postconditions are met**.

After this lesson, you will be able to:

1. Distinguish RDN renaming, parent changes, and subtree moves.
2. Build preflight checks to verify DNs, stable IDs, schemas, permissions, and references.
3. Use `LdapTemplate.rename(...)` within its proper scope.
4. Design persistent workflow state and safe idempotent handling.
5. Recover when errors happen before, during, or after ModifyDN.
6. Distinguish roll-forward recovery from compensation.
7. Test the workflow against a directory matching the deployment environment.

> **Principle:** Never determine success or failure solely from whether the client received a response. After a communication error, re-read the directory state using a stable identifier before re-running the operation.

## 2. Classifying Move Requests

Before designing a workflow, identify precisely which DN components the request changes.

### 2.1. Renaming an RDN

Changing the naming component on the entry:

~~~text
Before:
uid=alice,ou=people,dc=example,dc=org

After:
uid=alice.nguyen,ou=people,dc=example,dc=org
~~~

This change can affect the attribute used as the RDN, such as `uid`. The `deleteOldRDN` flag in LDAP ModifyDN determines whether the old RDN value is removed from the corresponding attribute.

If keeping the old value, verify the schema permits multi-valued attributes and whether the application actually treats it as an alias. Never assume retaining the old RDN acts as a universal alias mechanism.

### 2.2. Moving an Entry to Another Parent

Keeping the RDN while changing the parent:

~~~text
Before:
uid=alice,ou=people,dc=example,dc=org

After:
uid=alice,ou=contractors,dc=example,dc=org
~~~

LDAP ModifyDN can use `newSuperior` to specify the new parent. Both source and target parents, naming context, ModifyDN permissions, and server policies must be verified.

### 2.3. Moving a Subtree

Example moving an entire OU:

~~~text
Before:
ou=engineering,ou=departments,dc=example,dc=org
├── uid=alice
├── uid=bob
└── ou=projects
    └── cn=atlas

After:
ou=engineering,ou=contractors,dc=example,dc=org
├── uid=alice
├── uid=bob
└── ou=projects
    └── cn=atlas
~~~

Child entry DNs also change because a DN is built from the entire path to the root. Before moving a subtree, account for the number of child entries, references pointing to each entry, and the directory server's support for non-leaf ModifyDN.

### 2.4. Moving to Another Naming Context or Directory

Moving across naming contexts, partitions, or LDAP servers may be restricted by topology and implementation. Never assume a single `LdapTemplate.rename(...)` can move entries across all servers.

If source and target belong to independent directories, you usually must design a **migration workflow** consisting of exporting/reading data, creating entries at the target, verifying, migrating references/integrations, and finally handling the source entry per policy. This is not an atomic ModifyDN.

| Request type | Primary change | Prominent risks |
| --- | --- | --- |
| Rename RDN | Naming attribute component | Old RDN, uniqueness, and references |
| Change parent | `newSuperior` | Permissions, target parent, and DN references |
| Subtree move | DNs of parent entry and descendants | Large blast radius, multi-level references |
| Cross-naming-context/server move | Source and target in different directory regions | No shared atomic operation, replication, and data sync |

**The workflow contract must explicitly specify the move type.** Never accept an arbitrary `newDn` string from a request and assume it represents a valid move.

## 3. Directory Model and Reference Data

Suppose an organization has this structure:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=alice
│   └── uid=bob
├── ou=contractors
├── ou=groups
│   ├── cn=reviewers
│   └── cn=developers
└── ou=applications
    └── cn=approval-workflow
~~~

Alice currently resides in `ou=people`, is referenced by two groups, and is the manager of a workflow:

~~~ldif
dn: cn=reviewers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: reviewers
member: uid=alice,ou=people,dc=example,dc=org
member: uid=bob,ou=people,dc=example,dc=org

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: developers
uniqueMember: uid=alice,ou=people,dc=example,dc=org

dn: cn=approval-workflow,ou=applications,dc=example,dc=org
objectClass: top
objectClass: applicationProcess
cn: approval-workflow
manager: uid=alice,ou=people,dc=example,dc=org
~~~

When Alice moves OUs, referencing values may still hold the old DN if the server does not maintain them automatically.

### 3.1. Inventorying Reference Types

| Attribute | Example meaning | What to verify |
| --- | --- | --- |
| `member` | Group member | DN-valued; group may require at least one member |
| `uniqueMember` | Group member with unique identifier | Schema uses `NameAndOptionalUID`; must preserve optional UID component |
| `manager` | Manager | May be a single-valued attribute |
| `owner` | Owner | Depends on schema and application |
| `seeAlso` | Related entry | May be multi-valued |
| Custom DN attribute | Application-defined relationship | Check syntax and consumer conventions |
| `memberOf` | Groups containing user | May be a server-managed backlink/attribute; do not assume you can write it directly |

You cannot locate all references simply by searching `member`. Inventory schemas, objectClasses, referential integrity configuration, and integrated systems.

### 3.2. Server-Managed or Application-Managed References?

Before moving, establish who is responsible for maintaining each link:

- **Server-managed:** a mechanism such as OpenLDAP `slapo-refint` or Active Directory linked attributes is configured and verified for that exact attribute.
- **Application-managed:** the application must locate entries containing the old DN and update their values.
- **External-managed:** databases, caches, or other systems have their own workflows to update mappings.

OpenLDAP `slapo-refint` has supported-syntax limitations; never assume every DN-like attribute—especially `uniqueMember` with `NameAndOptionalUID`—is maintained by the overlay. In Active Directory, only attributes with schema-defined linked-attribute semantics are managed by the server as links. An attribute merely storing a DN-looking string does not automatically receive referential integrity.

**Never let both the server and the application update the same reference without clear rules.** After ModifyDN, re-read critical links to confirm who updated them.

## 4. Invariants to Define Before Implementation

A reliable workflow starts by defining **preconditions** and **postconditions**. Without knowing what a valid state looks like, the system cannot decide automatically whether to continue or recover.

### 4.1. Preconditions

Before execution, ensure:

- Source object is identified by a reliable stable ID.
- Current source DN points to that exact stable ID.
- Target DN is computed from approved business rules.
- Target parent exists and belongs to a supported naming context.
- Target DN is not already occupied by another entry.
- New RDN complies with schema and naming attributes.
- Service account holds required permissions on source, target, and references.
- Reference list and server-managed mechanisms have been identified.
- Competing writers are coordinated or a race-handling plan is in place.
- Workflow has an operation ID and can persist state prior to mutating the directory.

### 4.2. Postconditions

After the workflow reports completion, verify:

1. Target DN exists.
2. Stable ID at target DN matches the stable ID verified at the source.
3. Source DN no longer holds that object, unless an alias/another entry is permitted.
4. RDN and naming attributes hold the right values.
5. References were updated by the server or workflow per policy.
6. No stale references remain within managed scope.
7. Descendants have accurate DNs if moving a subtree.
8. Databases, caches, indexes, and integrated systems are updated or have a defined sync status.
9. Audit logs record requester, operation ID, old/new DNs, and verification outcome.
10. Relevant replicas have converged per system SLA.

A single successful lookup at the new DN is **not enough** to satisfy all postconditions.

## 5. Designing Preflight: Checks Before Making Changes

### 5.1. Identifying the Object by Stable ID

DNs can change. If the directory provides `entryUUID` or `objectGUID`, use that value to confirm the object before and after the move.

| Value | Role | Notes |
| --- | --- | --- |
| DN | Current entry position | Mutable |
| `uid` | Common business identifier attribute | May not be directory-wide unique and can change |
| `entryUUID` | Operational identifier in supporting LDAP servers | Not universal; check permissions and schema |
| `objectGUID` | Binary identifier in Active Directory | Must handle binary representation properly |
| Employee ID | Business identifier | Stable only if the organization guarantees uniqueness and non-reuse |

Example reading a stable ID with `LdapTemplate`:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.LdapTemplate;

public String readEntryUuid(
        LdapTemplate ldapTemplate,
        Name relativeDn) {

    return ldapTemplate.lookup(
        relativeDn,
        new String[] {"entryUUID"},
        attrs -> {
            Attribute value = attrs.get("entryUUID");
            return value == null ? null : String.valueOf(value.get());
        }
    );
}
~~~

This snippet illustrates servers supporting `entryUUID`. For Active Directory, use an adapter that reads `objectGUID` as binary and converts it per convention. Never share one generic string converter across all directories.

If no stable ID is available, define a business key with strict uniqueness or require a manual verification step. Never treat DN as an immutable identifier.

### 5.2. Computing Source and Target DNs Safely

Assuming `ContextSource.base=dc=example,dc=org`, Spring LDAP typically uses relative DNs:

~~~java
import javax.naming.Name;

import org.springframework.ldap.support.LdapNameBuilder;

Name oldDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "alice")
    .build();

Name newDn = LdapNameBuilder.newInstance("ou=contractors")
    .add("uid", "alice")
    .build();
~~~

Use `LdapNameBuilder` to handle DN components containing special characters. Never concatenate raw strings or call `split(",")`. DN escaping per RFC 4514 differs from LDAP filter value escaping per RFC 4515.

The full DN stored by a group entry in `member` may be:

~~~text
uid=alice,ou=people,dc=example,dc=org
~~~

Meanwhile, `LdapTemplate` APIs operating with base-relative DNs may accept:

~~~text
uid=alice,ou=people
~~~

Establish clear conventions for DN forms in commands, logs, and databases; avoid appending the suffix twice.

### 5.3. Verifying Source and Target

Preflight should perform these read checks:

- Look up the source DN and read the stable ID.
- Confirm the stable ID matches the exact object requested to move.
- Look up the target DN to check for collisions.
- Look up the target parent to confirm existence and proper naming context.
- Read attributes involved in the RDN.
- Identify `objectClass` and schema-defined `MUST` attributes.
- Inspect references and permitted search scopes.

Checking that the target DN does not yet exist is only a **preflight check**, not a race-prevention lock. Another client can still create an entry at that DN afterward. The server remains the final authority for ModifyDN; handle entry-already-exists errors properly.

### 5.4. Checking Permissions and Scope

The account executing the move requires matching permissions, potentially including:

- ModifyDN permission on the source entry.
- Child-creation or equivalent permission on the target parent.
- Read permission on the stable ID and references to inspect.
- Modify permission on group entries if the application updates references itself.
- Appropriate read/write permissions on non-LDAP systems.

Never grant directory-wide admin rights just to make a workflow run. If part of the references are unreadable due to ACLs, the workflow cannot claim a complete inventory.

## 6. Coordinating Concurrent Changes

A valid preflight can become stale if another system modifies the entry or group memberships mid-move.

Example:

~~~text
10:00:00  Workflow finds Alice's references
10:00:05  Another app adds Alice to the on-call group using the old DN
10:00:10  Workflow renames Alice
10:00:15  Workflow updates only the references found at 10:00:00
~~~

The `on-call` group may retain the old DN because it was not in the initial inventory.

### 6.1. Locking by Stable ID

If all mutations pass through the same application service, you can lock by stable ID:

~~~text
lock key = directoryId + stableEntryId
~~~

The lock must have a lease/timeout and live in a shared store if the application runs multiple instances. This lock coordinates only **writers that honor the locking mechanism**; it does not stop an LDAP administrator or external app from editing the directory directly.

### 6.2. Maintenance Window or Write Freeze

For a critical object or large subtree, you may need to:

- Pause related sync jobs and writers.
- Block membership edits during the move window.
- Notify integrated systems of the maintenance window.
- Re-open writes only after references and caches are verified.

Do not hold an open SQL transaction across the entire LDAP move duration. Use a persistent workflow with state and leases instead of holding long-lived transaction resources.

### 6.3. Capturing Inventory and Re-Checking After Move

Even with internal writers locked, external writers may not comply. Therefore, after renaming, search again for the old DN across inventoried attributes and naming contexts. Post-move reconciliation is part of the workflow, not an optional cleanup chore for spare time.

## 7. Persistent Stateful Workflow

Never write a long method executing multiple LDAP commands and only persist `success=true` at the end. If the process stops mid-way, the system must know how far it got.

### 7.1. State Model

A workflow can use these states:

| State | Meaning |
| --- | --- |
| `REQUESTED` | Request received and assigned an operation ID |
| `VALIDATED` | Preconditions verified |
| `QUIESCED` | Competing writers coordinated |
| `RENAMED` | Entry verified at new DN |
| `REFERENCES_RECONCILED` | Managed DN references updated/reconciled |
| `EXTERNALS_UPDATED` | Databases, caches, and integrated systems updated |
| `VERIFIED` | All postconditions satisfied |
| `COMPLETED` | Workflow finished and audited |
| `RETRYABLE_FAILURE` | Error resumable once recovery conditions pass |
| `NEEDS_MANUAL_REPAIR` | State cannot be resolved automatically safely |
| `CANCELLED` | Cancelled prior to any irreversible change |

You do not have to use these exact names, but every state must define clear **entry criteria, actions, and transition conditions**.

### 7.2. Workflow Diagram

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATED: Preflight PASS
    VALIDATED --> QUIESCED: Coordinate writers
    QUIESCED --> RENAMED: ModifyDN and verify
    RENAMED --> REFERENCES_RECONCILED: Repair/verify references
    REFERENCES_RECONCILED --> EXTERNALS_UPDATED: Update copies
    EXTERNALS_UPDATED --> VERIFIED: Check postconditions
    VERIFIED --> COMPLETED: Audit + release lock
    REQUESTED --> CANCELLED: Cancel before changes
    VALIDATED --> RETRYABLE_FAILURE: Transient error
    QUIESCED --> RETRYABLE_FAILURE: Error before ModifyDN
    RENAMED --> RETRYABLE_FAILURE: Reference update error
    REFERENCES_RECONCILED --> NEEDS_MANUAL_REPAIR: Unclear conflict
    RETRYABLE_FAILURE --> VALIDATED: Retry from re-read state
    NEEDS_MANUAL_REPAIR --> REFERENCES_RECONCILED: Manually repaired and verified
~~~

States must be persisted durably. When the application restarts, workers can read in-flight operations and **reconcile against current directory state** before resuming.

### 7.3. Persisting the Operation Record

An orchestration record may include:

| Field | Purpose |
| --- | --- |
| `operationId` | Unique identifier for the move request |
| `directoryId` | Source directory/partition |
| `stableId` | Object identifier |
| `oldDn` | Pre-move DN |
| `newDn` | Target DN |
| `moveType` | RENAME, MOVE, or SUBTREE_MOVE |
| `status` | Workflow state |
| `referencePlan` | List of reference types and maintenance strategies |
| `completedSteps` | Steps already verified |
| `attemptCount` | Attempt count per step |
| `lastErrorCode` | Normalized error code, containing no secrets |
| `createdAt`, `updatedAt` | Operational metadata |
| `requestedBy` | Requester identity per audit policy |

Never store LDAP passwords, bind credentials, or full sensitive entries in the operation record. Store a minimal reference list or re-query on resume depending on audit and data-protection policies.

### 7.4. Java Model for Move Requests

~~~java
import java.time.Instant;
import java.util.UUID;

public record MoveCommand(
    UUID operationId,
    String directoryId,
    String stableId,
    String oldDn,
    String newDn,
    MoveType moveType,
    Instant requestedAt
) {}

public enum MoveType {
    RENAME,
    MOVE,
    SUBTREE_MOVE
}

public enum MoveStatus {
    REQUESTED,
    VALIDATED,
    QUIESCED,
    RENAMED,
    REFERENCES_RECONCILED,
    EXTERNALS_UPDATED,
    VERIFIED,
    COMPLETED,
    RETRYABLE_FAILURE,
    NEEDS_MANUAL_REPAIR,
    CANCELLED
}
~~~

This is an illustrative model. In real systems, parse `oldDn` and `newDn` into `LdapName` when used, validate against directory rules, and persist recoverable representations. Never substitute an application-generated `UUID` for the entry's stable ID; `operationId` and `stableId` serve two different purposes.

## 8. Executing ModifyDN with Spring LDAP

### 8.1. The rename API

`LdapTemplate` can perform a rename via:

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;

public final class EntryMover {

    private final LdapTemplate ldapTemplate;

    public EntryMover(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void move(Name oldDn, Name newDn) {
        ldapTemplate.rename(oldDn, newDn);
    }
}
~~~

DNs are passed per `ContextSource` conventions (typically relative DNs if a base is configured). The server executes ModifyDN and enforces:

- Whether the source entry exists.
- Whether the new parent exists and is permitted.
- Whether the target DN collides.
- Whether schema and naming rules are satisfied.
- ModifyDN permissions and naming context/subtree constraints.

`LdapTemplate.rename` does not automatically find and update all group references across the application. Nor does it update databases, caches, or tokens.

### 8.2. Separating DN Computation from Execution

Never let a controller accept arbitrary raw `oldDn` and `newDn` values. The application service should:

1. Accept the stable ID and business target info (e.g., `targetOu`).
2. Resolve the current DN from the directory.
3. Construct the new DN using `LdapNameBuilder`.
4. Verify old/new DNs fall within permitted scopes.
5. Create the operation record.
6. Call `rename` only after preflight and coordination finish.

This reduces the risk of callers moving arbitrary entries or injecting DNs pointing to unmanaged naming contexts.

### 8.3. Post-Rename Verification

After ModifyDN, re-read the new DN and stable ID:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.LdapTemplate;

public String readStableId(
        LdapTemplate ldapTemplate,
        Name dn,
        String idAttribute) {

    return ldapTemplate.lookup(
        dn,
        new String[] {idAttribute},
        attrs -> {
            Attribute id = attrs.get(idAttribute);
            return id == null ? null : String.valueOf(id.get());
        }
    );
}
~~~

Compare the stable ID at the new DN against the value recorded in the operation record. Never compare only `uid` if UIDs can change or be reused.

Read the old DN to confirm the entry is no longer at its previous location. If a different entry now exists at the old DN, do not delete it assuming it is a duplicate; verify its stable ID and handle the conflict.

## 9. Updating DN References According to Plan

### 9.1. If the Directory Maintains Links Automatically

If the server has referential integrity configured and tested for a specific attribute:

1. Execute ModifyDN.
2. Re-read group/reference entries.
3. Confirm values now point to the new DN.
4. Do not send another manual remove/add pass if the server already updated them.
5. If an attribute is not managed by the server mechanism, place it in a separate application-managed reference plan.

For instance, OpenLDAP `slapo-refint` requires attribute configuration and has syntax limitations. Active Directory linked attributes apply only to attributes with link metadata. Never extrapolate behavior from one attribute to custom attributes.

### 9.2. If the Application Must Replace `member` Values

For `groupOfNames` and DN-syntax `member`, you can swap one value via a single LDAP Modify containing REMOVE and ADD on the same group entry:

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;

public void replaceMemberDn(
        LdapTemplate ldapTemplate,
        Name groupDn,
        String oldFullDn,
        String newFullDn) {

    ModificationItem[] changes = {
        new ModificationItem(
            DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("member", oldFullDn)
        ),
        new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("member", newFullDn)
        )
    };

    ldapTemplate.modifyAttributes(groupDn, changes);
}
~~~

This snippet only illustrates `member` holding full DNs. It does not apply directly to `uniqueMember` if values include an optional UID component. For `uniqueMember`, parse and preserve that component per schema.

Both `ModificationItem` entries are sent inside **one Modify request for one group entry**; that does not make updating multiple group entries a single transaction. If the old value is already gone, re-read state before deciding the next step. If the group requires at least one member, ensure the resulting state remains schema-valid.

### 9.3. Updating Single-Valued Attributes Like `manager`

For single-valued attributes, `REPLACE_ATTRIBUTE` can be used after verifying syntax and policy:

~~~java
ModificationItem[] changes = {
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("manager", newFullManagerDn)
    )
};

ldapTemplate.modifyAttributes(entryDn, changes);
~~~

Never blindly replace every occurrence of the old DN string across every attribute. An attribute may be plain text, DN-valued, `NameAndOptionalUID`, or a vendor-specific structure. Update only verified attributes.

### 9.4. Many References Mean Many Steps

Suppose Alice belongs to 30 groups and is referenced by 4 manager entries. Each group/entry is a separate LDAP entry; the workflow must record the outcome of each Modify call.

~~~text
reference 1: reviewers      -> VERIFIED
reference 2: developers     -> VERIFIED
reference 3: on-call        -> PENDING
reference 4: approval-flow  -> PENDING
...
~~~

If the request updating reference 3 fails, do not roll back everything with one blanket command. Re-read each entry, determine its current value, and execute only the missing work.

## 10. Updating Databases, Caches, and Integrated Systems

LDAP and the application database are two independent storage systems. Spring's `@Transactional` for a database does not cover LDAP ModifyDN.

A typical workflow:

~~~mermaid
sequenceDiagram
    participant API as Move service
    participant DB as Workflow DB / Outbox
    participant LDAP as LDAP directory
    participant Cache as Cache / Search index
    API->>DB: Save operation REQUESTED
    API->>LDAP: Preflight + read stable ID
    API->>DB: Save VALIDATED
    API->>LDAP: ModifyDN
    LDAP-->>API: ModifyDN result
    API->>LDAP: Verify new DN and references
    API->>DB: Update currentDn + workflow state
    API->>Cache: Invalidate/update by stable ID
    API->>DB: Mark COMPLETED
~~~

### 10.1. Outbox or Workflow Record

Before calling LDAP, persist the operation intent in the internal database. Once the LDAP move succeeds, update the operation state and emit an outbox event so other consumers refresh caches/indexes.

If the process stops after LDAP moved the entry but before the database commit, the next run must:

1. Read the unfinished operation.
2. Resolve the stable ID at the old DN and new DN.
3. Determine whether the directory already moved the entry.
4. Continue updating the database/outbox if the new DN already holds the right object.
5. Never run ModifyDN again merely because DB state has not yet updated.

This is a form of **recoverable saga/workflow**, not a distributed transaction.

### 10.2. Caches and Tokens

If a cache key is the DN, invalidate the old key and populate the new DN mapping. Even better, if a stable ID is available, use the stable ID as the cache key and store the current DN as an updatable value.

Tokens/sessions containing the old DN require a clear policy:

- Short-lived tokens expiring naturally?
- Introspection or resolving stable ID to current DN?
- Revoking sessions upon move?
- Does the application use DN as an authorization claim?

Never let a stale DN in a JWT or long-lived cache keep granting permissions after the directory has changed.

## 11. Recovery Plan: Roll Forward or Compensate?

### 11.1. Prefer Roll Forward When State Has Already Changed

If ModifyDN succeeded while a reference update step failed, the more controllable option is usually **continuing to complete the move**:

- Verify the entry at the new DN by stable ID.
- Find references still holding the old DN.
- Continue updating the missing references.
- Update DB/caches and verify postconditions.
- Record audit logs once the entire workflow completes.

Rolling forward avoids flipping DNs back and forth, though it is only suitable when the new DN remains an acceptable business state and missing steps can be repaired.

### 11.2. When Is Compensation/Rollback Needed?

Compensation may be required when:

- The target DN is no longer acceptable per business requirements.
- A post-move policy check discovers an unrecoverable condition at the new DN.
- A downstream system cannot proceed with the changed state.
- An explicit operational decision mandates reverting to the old location.

Before rolling back, verify:

1. The entry at the new DN still matches the original stable ID.
2. The old DN has not been claimed by another entry.
3. No new business changes occurred at the new DN that rollback would lose.
4. Updated references can be safely reverted.
5. Server-managed referential integrity supports the reverse operation as expected.
6. Consumers/caches/databases can handle compensation.
7. Competing writers can be coordinated throughout the process.

Never roll back solely because an LDAP call threw an exception. The exception may have occurred after the server already completed the operation.

### 11.3. Compensation Is Not Transaction Rollback

A compensation is **a brand-new operation** intended to bring the system close to its prior state. It can fail itself and must be tracked like a separate workflow.

~~~text
Move executed:
  old DN -> new DN
  references old -> new

Compensation requested:
  new DN -> old DN
  references new -> old
  cache/database -> old mapping
~~~

No single universal ordering fits every directory when reversing a rename and multiple references. During transition, there may be a window where some entries point to the old DN and others point to the new DN. Coordinate writers, choose a risk-minimizing order, persist per-step state, and verify after each step.

If the server manages references automatically, verify reverse-rename behavior before letting the app touch them. Never run manual compensation on attributes already updated automatically by the server.

## 12. Error Handling by Stage of Occurrence

| Error stage | Possible state | Safe action |
| --- | --- | --- |
| Preflight | No LDAP change yet | Fix conditions or cancel workflow |
| After saving intent, before ModifyDN | Operation exists, directory unchanged | Safe to resume after re-checking preconditions |
| ModifyDN returns collision | Target DN occupied by another entry | Stop, verify stable ID; never overwrite |
| Connection lost during ModifyDN | Commit outcome unknown | Read old/new DNs by stable ID on an authoritative node |
| Rename succeeded, reference update failed | Entry at new DN, links incomplete | Prefer roll forward or stateful repair |
| DB update failed after LDAP | LDAP changed, internal copy may be stale | Resume workflow; update DB/outbox by stable ID |
| Cache invalidation failed | Directory and DB may be right, cache stale | Retry invalidation and rely on TTL/fail-safe bounds |
| Replicas not yet converged | Another node may still return old DN | Monitor replication; do not declare topology-wide completion yet |
| Compensation failed | System left in partial state | Enter manual-repair state; never mark rollback succeeded |

### 12.1. CommunicationException During ModifyDN

A special case:

~~~text
Client sends ModifyDN
        |
        v
LDAP server executes rename successfully
        |
        v
Response is lost on the network
        |
        v
Client receives CommunicationException
~~~

The client does not know whether the request never reached the server or the response was lost after execution. Never blindly re-send ModifyDN.

How to resolve:

1. Use a healthy connection to an authoritative directory node or designated endpoint.
2. Look up both the old DN and new DN.
3. Read the stable ID wherever the entry is found.
4. Decide according to this matrix:

| Old DN | New DN | Stable ID | Conclusion and action |
| --- | --- | --- | --- |
| Present | Absent | Old DN has matching ID | Rename not observed; inspect error and conditionally retry |
| Absent | Present | New DN has matching ID | Rename occurred; continue workflow |
| Present | Present | One or both IDs differ | Collision/conflict; halt automation and investigate |
| Absent | Absent | Not found | Possible wrong endpoint, ACL, replica, or deleted entry; needs manual repair |
| Unknown | Unknown | Unreadable | Remain in unknown state; never retry blindly |

When reading from a lagging replica, the old DN may still appear after the writer already processed the rename. Verify node/consistency model and wait for replication per policy rather than concluding from a single read.

## 13. Handling Subtrees and Cross-Directory Moves

### 13.1. Subtree Move

When moving a parent OU, descendant DNs change along the new path. The workflow must:

- Count and identify child entries by stable ID if available.
- Confirm the server supports ModifyDN for non-leaf entries.
- Identify references pointing to every descendant.
- Check time and load limits.
- Verify results on both the new parent and child DNs.
- Update copies and caches for the entire subtree.

Never check only the root OU DN and conclude all child entries moved cleanly. For directories with limits or custom semantics, test on the actual version/server.

### 13.2. Moving Between Naming Contexts or Servers

If source and target do not belong to a directory scope capable of ModifyDN, design a two-sided migration:

1. Read source entries and descendants per schema.
2. Transform DNs and DN-valued references to the target naming context.
3. Create parents and entries at the target in proper order.
4. Verify stable ID/business mappings, attributes, binary values, and group memberships.
5. Cut over traffic or consumers to the target per plan.
6. Reconcile data during the migration window.
7. Handle the source entry only after the target is verified and approved.

An export/import may not preserve operational attributes such as `entryUUID`, `createTimestamp`, `modifyTimestamp`, password policies, or vendor-specific metadata. Explicitly decide which values are kept, which are newly generated by the target server, and how stable IDs map between the two directories.

## 14. Testing the Workflow Against a Real Directory

Mocking `LdapTemplate.rename` only verifies the method call. It does not prove the server actually executes ModifyDN, updates references, or enforces schema like production. Integration tests against the right directory type and referential integrity configuration are mandatory.

### 14.1. Test Dataset

Minimal fixture requirements:

- Root naming context.
- Source OU and target OU.
- A user with a stable identifier.
- One or more groups referencing the user.
- Another entry with `manager` pointing to the user.
- Multi-valued and single-valued references.
- A pre-existing target DN to test collisions.
- A test case for nested groups or subtrees if supported by business rules.

Do not re-import root entries if the container already bootstraps the naming context. Each write/delete test should use isolated DNs and clean up safely.

### 14.2. Test Matrix

| Scenario | Action | Outcome to verify |
| --- | --- | --- |
| Successful move | Move Alice to target OU | New DN holds the same stable ID |
| Target collision | Pre-create entry at target DN | Workflow halts without overwriting |
| Non-existent parent | Specify invalid target OU | Preflight fails before ModifyDN |
| Missing ModifyDN permissions | Bind read-only account | Directory rejects; workflow never reports complete |
| Server-managed reference | Rename with active overlay/link | References updated by server mechanism |
| App-managed reference | Rename on server without auto-update | Workflow updates and verifies references |
| `uniqueMember` | Includes optional UID component | Value preserved or handled per schema |
| Last group member | Delete/replace final member | No `MUST` attribute violation |
| Partial failure | Error on third group | Resume only unfinished steps |
| Lost ModifyDN response | Drop network at exact moment | Resolve state using stable ID |
| Concurrent writer | Add membership mid-move | Lock/freeze or reconciliation catches it |
| Subtree move | Move OU with descendants | Child entry DNs verified |
| Cross-context | Move across partitions/servers | Uses migration workflow; does not assume atomic ModifyDN |
| Replica lag | Read immediately from replica after write | Waits for convergence per policy; no false rollback |
| Cache/DB failure | LDAP succeeds, DB errors | Workflow resumes and updates copies |
| Compensation | Attempt moving entry back to old DN | Runs only when preconditions verify |

### 14.3. Before-and-After State Assertions

An integration test should verify at minimum:

1. Stable ID at old DN before move.
2. Target DN has no entry yet.
3. Pre-move references hold the old DN.
4. Call `LdapTemplate.rename`.
5. Stable ID at new DN still matches the initial value.
6. Old DN no longer holds the same object.
7. References are updated by server or workflow per policy.
8. Repository finds the entry by the new DN.
9. DB/cache copies are updated by stable ID.
10. Operation record transitions to `COMPLETED` only once all postconditions pass.

### 14.4. Fault Injection

To test recovery, use a network proxy in tests or an adapter injecting failures at each point:

~~~text
Test A:
  Preflight -> PASS
  ModifyDN -> error before sending request
  Resume -> verify old DN, retry

Test B:
  Preflight -> PASS
  ModifyDN -> server commits, response lost
  Resume -> read new DN + stable ID, continue references

Test C:
  ModifyDN -> PASS
  Reference 1 -> PASS
  Reference 2 -> error
  Resume -> repair only reference 2 and remaining missing references

Test D:
  LDAP -> PASS
  Database commit -> error
  Resume -> update DB/outbox by stable ID
~~~

Never run tests against a production directory. Fault injection must isolate endpoints and data so shared systems are unaffected.

## 15. Security, Auditing, and Operations

- Grant ModifyDN permissions only on approved OUs/entries.
- Grant Modify permissions only on attributes used to maintain references.
- Use LDAPS or StartTLS with verified CA and hostname checks.
- Never accept arbitrary DNs or LDAP filters from callers without scope validation.
- Use `LdapNameBuilder` to construct DNs and filter builders to encode assertion values.
- Audit operation ID, stable ID, old/new DNs, actor, timestamps, and per-step states.
- Never log passwords, tokens, full entries, or unnecessary personal data.
- Track metrics for active workflows, time spent per state, retry counts, partial failures, dangling references, and reconciliations.
- Alert on workflows stuck in `NEEDS_MANUAL_REPAIR` or overdue.
- Do not release write freezes until required references and consumers are verified.
- For authorization, enforce cache TTLs and fail-safe policies while directories/replicas converge.

A workflow that passes technically yet has not been validated on the production topology still requires post-deployment monitoring. Results on embedded LDAP do not prove linked-attribute or referential integrity behavior across all vendors.

## 16. Operational Checklist for a Move Request

Before running:

- [ ] Confirm requester and business purpose.
- [ ] Resolve stable ID and current DN.
- [ ] Determine move type: RDN, parent, subtree, or cross-directory.
- [ ] Validate target DN, parent, schema, and permissions.
- [ ] Inventory references and classify server-managed vs. application-managed.
- [ ] Persist operation ID and intent durably.
- [ ] Coordinate writers and maintenance window if required.

During execution:

- [ ] Record state after each verified step.
- [ ] Execute ModifyDN once per operation state.
- [ ] After communication errors, re-read old/new DNs by stable ID.
- [ ] Update references per the chosen strategy.
- [ ] Update DB/caches/indexes via outbox or workflow.
- [ ] Bound retries and keep partial state when uncertain.

After execution:

- [ ] Verify the new DN holds the matching stable ID.
- [ ] Verify the old DN no longer holds the same entry.
- [ ] Verify group/manager/custom references.
- [ ] Verify descendants if it was a subtree move.
- [ ] Verify databases, caches, and consumers.
- [ ] Reconcile replication across topology.
- [ ] Record audit logs and mark `COMPLETED` only when postconditions pass.
- [ ] Release locks/write freezes.

## 17. Self-Check Questions

1. How does renaming an RDN differ from changing a parent?
2. Why does ModifyDN not automatically update all group references?
3. Which conditions must be checked before moving an entry?
4. Why is a DN not a stable identifier? When should you use `entryUUID` or `objectGUID`?
5. How does `ContextSource.base` affect DNs passed into `LdapTemplate.rename`?
6. Why does checking that the target DN does not exist fail to eliminate race conditions?
7. When does a directory server maintain references automatically? Why verify attribute by attribute?
8. Why must `uniqueMember` be handled differently from `member`?
9. Why must a workflow persist state after each step instead of a single final `success` flag?
10. If ModifyDN loses its response due to `CommunicationException`, how do you know whether the server committed?
11. Why prefer rolling forward in most cases where rename succeeded but reference updates are incomplete?
12. Which conditions must hold before executing compensation?
13. Why is rollback a brand-new operation rather than a transaction rollback?
14. How do you prevent another application from adding the old DN to a group mid-move?
15. Why does `@Transactional` not guarantee transactions spanning LDAP and databases?
16. If a workflow moves a subtree, which descendants must be verified?
17. When must you use an export/import migration instead of a single ModifyDN?
18. Why should you never mark `COMPLETED` immediately after `LdapTemplate.rename` returns?
19. Design a test simulating a server commit where the ModifyDN response is lost.
20. When should a workflow transition to `NEEDS_MANUAL_REPAIR` instead of continuing to retry?

## 18. Summary

A safe LDAP move must be designed as a **stateful workflow**, not just a single `rename` call. Start by identifying the move type, stable ID, source/target DNs, schema, permissions, references, and concurrent writers. Execute ModifyDN with Spring LDAP when supported by the server, then verify the entry and maintain links according to the directory's referential integrity mechanism.

If execution fails mid-way, re-read directory state and resume from the operation record. When ModifyDN loses its response, the outcome may be unknown; when some group references are already updated, the workflow must know precisely which step remains. **Roll forward** is usually easier to control once the new DN is valid; compensation should only be used after verifying safe reversibility.

Finally, LDAP and databases/caches do not participate in a single default global transaction. Use operation IDs, outboxes, idempotency, reconciliation, auditing, and vendor-matched integration tests so workflows survive restarts, network failures, and concurrent updates.

### References

- [RFC 4511 — Lightweight Directory Access Protocol: ModifyDN Operation](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512).
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514).
- [RFC 4515 — LDAP String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515).
- [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519).
- [RFC 4530 — entryUUID LDAP Operational Attribute](https://www.rfc-editor.org/rfc/rfc4530).
- [Spring LDAP Reference — Basic Usage and LdapTemplate](https://docs.spring.io/spring-ldap/reference/basic-usage.html).
- [Spring LDAP Reference — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html).
- [Spring LDAP API — LdapOperations](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html).
- [OpenLDAP Administrator's Guide — Referential Integrity Overlay](https://www.openldap.org/doc/admin26/guide.html).
- [Microsoft Learn — Linked Attributes](https://learn.microsoft.com/en-us/windows/win32/ad/linked-attributes).
