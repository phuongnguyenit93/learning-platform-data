# Synchronizing Member Additions and Removals Without Losing Concurrent Changes

## 1. The Problem: Why Can Updating a Membership List Accidentally Wipe Data?

Suppose the LDAP group `cn=developers,ou=groups,dc=example,dc=org` has three members:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=example,dc=org
member: uid=an,ou=people,dc=example,dc=org
member: uid=minh,ou=people,dc=example,dc=org
```

Two requests arrive nearly simultaneously:

- Service A adds Hoa to the group.
- Service B removes An from the group.

If both services read the current list, mutate a copy in Java, and overwrite the **entire** `member` attribute, one update can silently erase the other's change.

```text
Initial state:     {Linh, An, Minh}

Service A reads:   {Linh, An, Minh}
Service B reads:   {Linh, An, Minh}

A computes new set:{Linh, An, Minh, Hoa}
B computes new set:{Linh, Minh}

A REPLACE member:  {Linh, An, Minh, Hoa}
B REPLACE member:  {Linh, Minh}

Final result:      {Linh, Minh}
                   Hoa is lost even though A's write succeeded.
```

The issue is not that LDAP cannot handle concurrent updates. The issue is **how the client sends the request**: replacing the whole value set from a potentially stale snapshot.

In the **SPRING_DATA_LDAP** module, Spring Data LDAP repositories/ODM and Spring LDAP's `LdapTemplate` handle entry mapping, DNs, `objectClass`, and group membership operations. For a multi-valued attribute like `member`, express intent per individual value:

- Add one member: LDAP `ADD_ATTRIBUTE` with the exact member DN.
- Remove one member: LDAP `REMOVE_ATTRIBUTE` with the exact member DN.
- Replace the whole list: `REPLACE_ATTRIBUTE` only when business logic genuinely requires full replacement alongside an appropriate concurrency strategy.

### Learning Objectives

After this lesson, you will be able to:

1. Explain lost updates when reading a group list and overwriting it completely.
2. Distinguish LDAP Modify `ADD`, `DELETE`, and `REPLACE` on a multi-valued attribute.
3. Submit one or more `ModificationItem` entries via `LdapTemplate.modifyAttributes`.
4. Use `DirContextOperations.addAttributeValue` and `removeAttributeValue` to express deltas.
5. Understand the atomicity of a single LDAP `ModifyRequest` and its limits.
6. Handle duplicate values, missing values, retries after timeouts, and concurrent operations.
7. Design idempotent sync, checkpointing, auditing, and reconciliation for group membership.
8. Test multiple concurrent writers modifying a group against a test directory.

## 2. LDAP Group Membership Is a Multi-Valued Attribute

An LDAP group typically represents members using a single attribute containing multiple values:

- `groupOfNames` normally uses the `member` attribute holding the full DN of each member.
- `groupOfUniqueNames` uses `uniqueMember`; values follow its schema-specific syntax.
- Active Directory normally uses `member` as a linked attribute for groups, alongside vendor-specific rules such as primary groups and range retrieval.
- Directories or applications may use other group schemas; never assume every group shares the same `objectClass` or attribute.

Example `groupOfNames`:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=example,dc=org
member: uid=an,ou=people,dc=example,dc=org
```

Here `member` is **one attribute with two values**, not two identically named keys in an ordinary map. Each value is a full DN, which may require escaping per RFC 4514 when constructed.

### 2.1. Group Schemas Have Their Own Constraints

| Object class | Membership attribute | Notes |
| --- | --- | --- |
| `groupOfNames` | `member` | Under the common schema, `member` is MUST and must have at least one value. |
| `groupOfUniqueNames` | `uniqueMember` | Uses unique member DN syntax; follow the corresponding schema. |
| `posixGroup` | `memberUid` | Typically holds string UIDs, not full DNs. |
| Active Directory group | `member` | Linked attribute; subject to scope/type and primary-group rules. |

Examples in this lesson use `groupOfNames` and full DNs. Removing the last member can be rejected by the server for violating `MUST`/schema. If empty groups are needed, choose an object class or data model approved by directory administrators; never disable schema checks just to make an operation succeed.

## 3. Three Distinct LDAP Modification Operations

RFC 4511 defines `ModifyRequest` with a sequence of modifications, each specifying an operation and an attribute:

| JNDI constant | LDAP operation | Meaning for a multi-valued attribute |
| --- | --- | --- |
| `DirContext.ADD_ATTRIBUTE` | `add` | Adds the specified values; creates the attribute if absent. |
| `DirContext.REMOVE_ATTRIBUTE` | `delete` | Removes the specified values; if no values are given, deletes the entire attribute. |
| `DirContext.REPLACE_ATTRIBUTE` | `replace` | Replaces the entire existing value set with the new set. |

Given the earlier example with `member={Linh, An, Minh}`:

```text
ADD member=Hoa
  => {Linh, An, Minh, Hoa}

REMOVE member=An
  => {Linh, Minh}

REPLACE member={Linh, Minh}
  => {Linh, Minh}
```

ADD/REMOVE affects only the **specified value**; all other values remain untouched. This is what makes them suitable for adding or removing individual members across multiple writers.

### 3.1. ADD Is Not REPLACE

```java
// Add only one member; preserve all other members.
ModificationItem addHoa = new ModificationItem(
    DirContext.ADD_ATTRIBUTE,
    new BasicAttribute("member", hoaDn.toString())
);

ldapTemplate.modifyAttributes(groupDn, new ModificationItem[] {addHoa});
```

Do not write:

```java
// RISKY: replaces the entire membership from an in-memory Java snapshot.
ModificationItem replaceMembers = new ModificationItem(
    DirContext.REPLACE_ATTRIBUTE,
    new BasicAttribute("member", allMembersFromEarlierSearch)
);
```

If another actor added a DN after the snapshot was read, `REPLACE_ATTRIBUTE` will wipe that DN from the set.

### 3.2. REMOVING One Value Is Not Deleting the Whole Attribute

```java
ModificationItem removeAn = new ModificationItem(
    DirContext.REMOVE_ATTRIBUTE,
    new BasicAttribute("member", anDn.toString())
);
```

When `BasicAttribute` contains a specific value, the intent is to delete **only that value** from `member`. If you create `BasicAttribute("member")` with no value, an LDAP delete operation can delete **the entire attribute**—which is never a safe way to remove one specific member.

## 4. Why Value-Level ADD/REMOVE Prevents Lost Updates

Revisiting the two concurrent requests:

```text
Initial state: {Linh, An, Minh}

A: ADD member=Hoa
B: REMOVE member=An

Server applies A then B:
  {Linh, An, Minh}
  -> {Linh, An, Minh, Hoa}
  -> {Linh, Minh, Hoa}

Server applies B then A:
  {Linh, An, Minh}
  -> {Linh, Minh}
  -> {Linh, Minh, Hoa}

Final result in either order:
  {Linh, Minh, Hoa}
```

Because the two requests act on **two distinct values** of the same attribute, ADD Hoa does not replace the member set and REMOVE An does not touch Hoa. The server processes each `ModifyRequest` as an atomic operation on the entry.

These are the main benefits of **delta updates**:

- No need to read the entire member set before adding/removing one DN.
- Never resend values that the request does not own.
- Reduces the chance of one writer overwriting another's change.
- Less data transferred when groups have many members.

**Limitation:** if two writers both ADD, or one writer ADDs while another REMOVEs **the exact same DN**, the final state depends on execution order. Delta updates alone do not decide which business intent wins.

## 5. Atomicity of a Single LDAP ModifyRequest

RFC 4511 specifies that the list of modifications in **one `ModifyRequest`** is applied by the server in order and as **one atomic operation**. If the server returns success, all changes in the request succeeded; if an error is returned, the client can expect no partial changes were applied.

For example, replacing an old member with a new member in **the same group entry**:

```java
ModificationItem[] replaceOneMember = {
    new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("member", oldMemberDn.toString())
    ),
    new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("member", newMemberDn.toString())
    )
};

ldapTemplate.modifyAttributes(groupDn, replaceOneMember);
```

Both changes live in one `ModifyRequest` targeting the same group DN. The server applies them in order: removing the old DN and then adding the new DN; the resulting entry must satisfy the group's schema.

### 5.1. Atomicity Is Scoped to One Entry and One Request

Do not overgeneralize atomicity to:

- An HTTP request spanning multiple LDAP groups.
- A loop calling `modifyAttributes` multiple times.
- Updating an LDAP group and an SQL database.
- Updating LDAP and publishing to Kafka.
- Multiple directory servers or naming contexts.

If a service updates 20 groups, the 13th request can fail after the first 12 groups were already updated. Design workflows with checkpoints, retries, idempotency, and reconciliation.

### 5.2. Missing Response After Sending Request: Indeterminate Outcome

If TCP drops or times out after the client sends `ModifyRequest` but before receiving `ModifyResponse`, the client **cannot know** whether the server applied it. RFC 4511 explicitly notes the state is indeterminate when `ModifyResponse` is not received.

Never retry blindly:

- ADD may return `attributeOrValueExists` if the previous request succeeded.
- REMOVE may return `noSuchAttribute` if the value was already deleted.
- Another operation on the same DN might have occurred after the first request.

Re-read the current state and compare against the **latest desired intent** before deciding whether to resend the delta.

## 6. Approach 1: Using ModificationItem Directly

This expresses intent most clearly when adding or removing a single member.

### 6.1. Safe DN Helper

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

static Name personDn(String uid) {
    return LdapNameBuilder.newInstance("ou=people")
        .add("uid", uid)
        .build();
}

static Name groupDn(String cn) {
    return LdapNameBuilder.newInstance("ou=groups")
        .add("cn", cn)
        .build();
}
```

`ContextSource.base` is assumed to be `dc=example,dc=org`, so these `Name` instances are relative DNs. Never concatenate raw input into DN strings because UIDs/CNs may contain commas, plus signs, or characters requiring escaping per RFC 4514.

### 6.2. Adding One Member

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

void addMember(LdapTemplate ldap, Name groupDn, Name memberDn) {
    ModificationItem add = new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("member", memberDn.toString())
    );

    ldap.modifyAttributes(groupDn, new ModificationItem[] {add});
}
```

This modification does not require an advance `lookup` of existing membership. The LDAP server itself handles adding the value to the group entry's current set.

### 6.3. Removing One Member

```java
void removeMember(LdapTemplate ldap, Name groupDn, Name memberDn) {
    ModificationItem remove = new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("member", memberDn.toString())
    );

    ldap.modifyAttributes(groupDn, new ModificationItem[] {remove});
}
```

If the group schema requires at least one member, deleting the last member may be rejected. Services should check policy before invoking the operation, or use a group model that allows empty sets.

### 6.4. Combining Multiple Changes on the Same Group

```java
ModificationItem[] changes = {
    new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("member", hoaDn.toString())
    ),
    new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("member", anDn.toString())
    )
};

ldapTemplate.modifyAttributes(groupDn, changes);
```

This is a single request modifying **one group entry**. The two changes run in declared order. If the request fails due to schema/ACLs, the server will not apply half the request and keep the other half.

## 7. Approach 2: Using DirContextOperations for Delta Tracking

Spring LDAP provides `DirContextOperations` and `DirContextAdapter` with APIs:

- `addAttributeValue(attributeName, value)`.
- `removeAttributeValue(attributeName, value)`.
- `setAttributeValues(attributeName, values)`.
- `getModificationItems()`.
- `LdapTemplate.modifyAttributes(context)`.

For multi-valued attributes, `addAttributeValue`/`removeAttributeValue` express per-value changes. Conversely, `setAttributeValues` expresses resetting **the entire value set**.

### 7.1. Adding a Member with a Looked-Up Context

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

void addMemberWithContext(
        LdapTemplate ldap, Name groupDn, Name memberDn) {

    DirContextOperations group = ldap.lookupContext(groupDn);
    group.addAttributeValue("member", memberDn.toString());

    // Inspect delta before writing; do not log sensitive DN values.
    var modifications = group.getModificationItems();
    if (modifications.length > 0) {
        ldap.modifyAttributes(group);
    }
}
```

`lookupContext` returns a context initialized from the existing entry in update mode under Spring LDAP's default configuration. `modifyAttributes(group)` extracts the DN and `ModificationItem` array from the context.

### 7.2. Removing a Member with Context

```java
void removeMemberWithContext(
        LdapTemplate ldap, Name groupDn, Name memberDn) {

    DirContextOperations group = ldap.lookupContext(groupDn);
    group.removeAttributeValue("member", memberDn.toString());

    var modifications = group.getModificationItems();
    if (modifications.length > 0) {
        ldap.modifyAttributes(group);
    }
}
```

Do not call `group.update()` to "commit". `DirContextAdapter.update()` updates the internal snapshot and can clear pending modifications; it does not send an LDAP `ModifyRequest`. You must call `ldap.modifyAttributes(group)` to persist changes.

### 7.3. When Can Context Deltas Still Suffer Lost Updates?

Dirty tracking only helps if the adapter emits per-value deltas. If a service:

1. Looks up all `member` values.
2. Edits the list in Java.
3. Calls `setAttributeValues("member", fullList)`.

that is still a full-set REPLACE and still vulnerable to lost updates.

Even with `addAttributeValue`/`removeAttributeValue`, the context snapshot can be stale and delta calculation can race on **the exact same value**. If the requirement is "modify only if the entry still matches the version I read", use conditional updates/assertions where supported by the server; dirty tracking by itself is not optimistic locking.

### 7.4. When the Attribute Was Not Returned by Lookup

If ACLs or projections omit `member`, the adapter does not know the original value set. In that case, `removeAttributeValue` may fail to generate a delta because the value is absent from the snapshot. When you only need to remove one specific DN and the account has Modify rights, sending `ModificationItem(REMOVE_ATTRIBUTE, ...)` directly can be more reliable.

Never infer that an attribute does not exist on the server just because `getStringAttributes("member")` returns null; the bind account might lack read permissions or the query might not have requested that attribute.

## 8. Duplicate and Missing Value Errors

The LDAP server validates values using the attribute's equality matching rule.

| Operation | Current state | Common outcome |
| --- | --- | --- |
| ADD `member=DN-A` | DN-A already present | `attributeOrValueExists` (LDAP result code 20). |
| ADD `member=DN-A` | DN-A absent | Added successfully if schema/ACLs allow. |
| REMOVE `member=DN-A` | DN-A absent | `noSuchAttribute` (LDAP result code 16). |
| REMOVE `member=DN-A` | DN-A present and schema permits | Value removed. |
| REMOVE attribute without specifying a value | Attribute exists | Deletes the entire attribute; very dangerous if intending to remove only one member. |

### 8.1. Equality Matching Rules Matter

LDAP does not compare every value with Java's `String.equals`. Matching rules are governed by the schema:

- Some attributes compare case-insensitively.
- DN-valued attributes follow DN matching rules.
- Some attributes use binary/octet-string or custom matching rules.

Do not manually lowercase DNs or UIDs and assume equivalence. Build DNs with `LdapNameBuilder` and let the server enforce matching rules.

### 8.2. Semantics for "Ensure Present" vs. "Ensure Absent"

Two business APIs might be:

- `ensureMember(group, user)`: after completion, the user's DN value must be in the attribute.
- `ensureNotMember(group, user)`: after completion, the user's DN value must be absent.

These differ from low-level commands:

- `addMember`: issues ADD; if already present, the server may return code 20.
- `removeMember`: issues REMOVE; if absent, the server may return code 16.

A service may treat those two result codes as **desired state already achieved**, but only after verifying the exact operation, DN, attribute, value, and policy. Never catch all errors broadly and treat them as idempotent success.

## 9. Retries and Idempotency When Connections Drop

### 9.1. Lost Response Scenario

```text
Client                         LDAP server
  |                                 |
  | Modify: ADD member=Hoa          |
  |------------------------------->|
  |                         Apply ADD
  |                         Commit entry
  |<--- ModifyResponse success ----X  Network lost
  |
  | Client timeout: unsure whether write succeeded?
```

If you immediately retry ADD:

- If the earlier request never reached the server: retrying adds Hoa.
- If the earlier request succeeded: retrying may return `attributeOrValueExists`.
- If another actor removed Hoa in between: retrying could re-add Hoa, violating the latest intent.

### 9.2. Reconciliation Workflow Before Retrying

```text
1. Receive timeout / CommunicationException.
2. Do not advance the sync checkpoint.
3. Re-read group membership over a fresh connection.
4. Compare current state against desired state and source version.
5. If already matching: mark event as applied.
6. If not yet matching and event is still valid: send the corresponding delta.
7. If a newer event exists: apply business ordering or route to reconciliation.
```

For instance, an older event requests ADD Hoa, followed by a newer event requesting REMOVE Hoa. The consumer must not retry the older event after already processing the newer event.

### 9.3. Event Idempotency Keys

A sync event may carry:

```json
{
  "eventId": "group-event-2026-000042",
  "groupStableId": "group-7f2a",
  "memberStableId": "user-8c13",
  "operation": "ADD",
  "sourceVersion": "opaque-version"
}
```

This is an **application-defined event schema**, not an LDAP format. Consumers should persist processed event IDs or source versions to avoid out-of-order replays. Never use a DN as the sole idempotency key if DNs can change on user rename/move.

## 10. Two Writers Modifying the Same Member: Business Rules Decide the Winner

Value-level ADD/REMOVE eliminates lost updates between *different* members. When the *same* value is modified concurrently:

### 10.1. Two Requests ADDing the Same DN

```text
Initial: {Linh, An}

A: ADD Hoa
B: ADD Hoa

First request processed -> succeeds.
Second request -> typically attributeOrValueExists.

Final: {Linh, An, Hoa}
```

If the goal is ensure-present, the service can treat the duplicate error as desired state reached after verification. If each "add event" requires separate auditing, still record the event acknowledgement even though membership did not change.

### 10.2. One ADD Request and One REMOVE Request on the Same DN

```text
Initial: {Linh, An}

Order 1: ADD Hoa -> REMOVE Hoa
Final: {Linh, An}

Order 2: REMOVE Hoa -> ADD Hoa
Final: {Linh, An, Hoa}
```

The outcome depends on server processing order. LDAP has no awareness of business rules like "admin commands take precedence", "newer event timestamp wins", or "deny membership always wins".

If business rules must determine who wins:

- Serialize commands per `groupStableId` in a consistent orchestration layer.
- Use source sequence/version numbers and discard stale events.
- Store authoritative desired membership state centrally and reconcile.
- Or use conditional updates/assertion control if supported by the server.

You cannot resolve conflicting business intents on the same member merely by choosing ADD over REPLACE.

## 11. Conditional Updates with LDAP Assertion Control

RFC 4528 defines **Assertion Control**: the client sends an LDAP filter condition alongside an update operation. The server applies the operation only if the condition holds on the target entry; condition check and update execute as a single atomic step.

Conceptual example:

```text
Modify group entry
  Assertion: (modifyTimestamp=20261126120000Z)
  Changes:
    ADD member=uid=hoa,ou=people,...

If modifyTimestamp no longer matches the previously read value:
  server returns assertionFailed (122)
  change is not applied.
```

This can support optimistic concurrency on an entry if the server implements the control and exposes a suitable attribute/version. However:

- Not every LDAP server supports RFC 4528.
- Not all high-level Spring LDAP client APIs expose helpers for this control; JNDI request controls or extensions may be needed.
- `modifyTimestamp` granularity/semantics depend on the server; do not blindly treat it as a collision-free version counter.
- The assertion filter must test the exact condition; if using a business attribute, control who can modify it.

Never ship assumed assertion control code to production without verifying OID, encoding, criticality, server support, and JNDI provider behavior. Write integration tests confirming the server rejects stale updates with `assertionFailed`.

### 11.1. Assertions Do Not Replace Deltas

When adding only Hoa, still send `ADD_ATTRIBUTE`. Assertion Control adds a **precondition** permitting the update; it does not turn a full-set REPLACE into a good design. For non-conflicting single-value edits, deltas remain simpler and safer.

## 12. Directory-Specific Differences

### 12.1. OpenLDAP with groupOfNames

- `member` normally holds full DNs.
- `groupOfNames` schema requires at least one `member`.
- ACLs can restrict who may add/remove members and who may read membership.
- The `memberof` overlay (if configured) can maintain the reverse membership attribute; that is server configuration, not an automatic client effect.

### 12.2. Active Directory

- `member` is a linked group attribute with its own linking and replication rules.
- For large groups, the server may require **range retrieval** when reading `member`; a standard search does not necessarily return the whole list.
- `primaryGroupID` is a separate mechanism for primary groups; reading `member` alone will not reveal all memberships.
- Some linked attributes exhibit server-managed backlink/forward-link behavior.
- Group scope/type, domain boundaries, and ACLs must all be considered when modifying membership.

Never copy OpenLDAP `groupOfNames`/`member` examples straight onto AD without verifying schema and behavior. The Modify API still sends deltas, yet overall directory membership semantics are vendor-dependent.

### 12.3. Referrals and Multiple Replicas

If a group resides in another naming context or the server returns a referral:

- Identify which server actually receives the operation.
- Verify credentials and TLS on referral endpoints.
- Do not assume two replicas provide immediate read-after-write consistency.
- Reconcile against the authoritative source or tolerate replication lag per policy.

If a client reads from a lagging replica right after a successful write on another server, it may see stale state. Do not resend duplicate ADD/REMOVE operations just because a replica has not caught up yet.

## 13. Two-Way Sync: Separating Desired State from Deltas

A sync job might consume events from HR, IAM, or an application system:

```text
Source of truth
    |
    | event: ADD user Hoa to developers
    v
Sync consumer
    |
    | validate groupStableId/memberStableId
    | deduplicate eventId / sourceVersion
    v
LDAP ModifyRequest
    ADD member=HoaDN
    |
    v
LDAP group entry
    |
    +--> record result / checkpoint
```

When multiple sources write:

- Establish the **authoritative owner** of membership: LDAP, HR, IAM, or a central system.
- If LDAP is the source of truth, consumers must not overwrite admin edits with external snapshots without clear rules.
- If an external system is the source of truth, LDAP is a projection; reconcile individual members via deltas instead of REPLACE-ing the whole group on every poll.
- Record change origin, actor, timestamp, and version to investigate conflicts.

### 13.1. Snapshot Sync Toward a Desired Set

Sometimes business requirements truly call for synchronizing full membership from a source of truth. Compute:

```text
toAdd    = desiredMembers - currentMembers
toRemove = currentMembers - desiredMembers
```

Then send value-level ADD/REMOVE operations. Keep in mind **the `currentMembers` snapshot can become stale** before deltas are applied. If writers exist outside the source of truth:

1. Define who is allowed to modify groups.
2. Serialize writes or use conditional updates if needed.
3. Apply per-member deltas.
4. Run periodic reconciliation to fix drift.
5. Never delete members simply because a source snapshot was incomplete due to paging, ACLs, or timeouts.

### 13.2. Reading Complete Membership Before Reconciling

For large groups:

- Handle server-side paging or range retrieval.
- Check `SearchResultDone` and referrals.
- Distinguish hidden attributes from empty attributes.
- Never treat an incomplete page or partial result as a full snapshot.
- Advance checkpoints only after the entire batch is durably processed.

An incomplete snapshot paired with a full-set REPLACE is one of the fastest ways to accidentally wipe out membership.

## 14. Java Service Example: Add/Remove with Clear Business Errors

The service below restricts attribute names and builds DNs from validated UID/Group IDs. This example targets schemas using `member` containing full DNs.

```java
package com.example.directory;

import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class GroupMembershipService {

    private final LdapTemplate ldap;

    public GroupMembershipService(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public void addMember(String groupCn, String memberUid) {
        Name groupDn = groupDn(groupCn);
        Name memberDn = personDn(memberUid);

        ModificationItem add = new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("member", memberDn.toString())
        );
        ldap.modifyAttributes(groupDn, new ModificationItem[] {add});
    }

    public void removeMember(String groupCn, String memberUid) {
        Name groupDn = groupDn(groupCn);
        Name memberDn = personDn(memberUid);

        ModificationItem remove = new ModificationItem(
            DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("member", memberDn.toString())
        );
        ldap.modifyAttributes(groupDn, new ModificationItem[] {remove});
    }

    private Name groupDn(String cn) {
        validateRdnValue(cn);
        return LdapNameBuilder.newInstance("ou=groups")
            .add("cn", cn)
            .build();
    }

    private Name personDn(String uid) {
        validateRdnValue(uid);
        return LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();
    }

    private void validateRdnValue(String value) {
        if (value == null || value.isBlank() || value.length() > 128) {
            throw new IllegalArgumentException("Invalid directory identifier");
        }
    }
}
```

Limitations to remember:

- This example assumes users reside directly under `ou=people`; if real DNs span multiple OUs, resolve DNs from a repository/search using a stable ID or appropriate directory mapping.
- Checking blank/length is only basic input validation, not a substitute for authorization and uniqueness checks.
- `LdapNameBuilder` handles RDN escaping; never let callers pick arbitrary OUs.
- Methods propagate Spring LDAP exceptions for service/controller layers to classify. Production systems should map duplicate/missing membership and ACL/schema errors into explicit business outcomes.

### 14.1. Never Build Filters from Raw Group/Member Input

To look up users/groups, use `LdapQueryBuilder` or RFC 4515 filter escaping. Never write:

```java
// UNSAFE if groupCn comes from a request.
String filter = "(cn=" + groupCn + ")";
```

DN escaping and filter escaping are two different syntaxes. Use `LdapNameBuilder` for DNs; use a query builder for filters.

## 15. Error Diagnosis and Response Handling

| Error/result code | Common cause | Action |
| --- | --- | --- |
| `attributeOrValueExists` (20) | ADDing a member that already exists per matching rule. | For ensure-present, verify state then treat as satisfied; do not swallow all errors. |
| `noSuchAttribute` (16) | REMOVing a value or attribute that does not exist. | Re-read state, distinguishing already-removed from wrong DN/attribute. |
| `noSuchObject` (32) | Wrong group DN or parent/base; entry does not exist. | Verify group DN, base DN, and replica. |
| `insufficientAccessRights` (50) | Bind account lacks permission to edit membership. | Inspect group ACLs; never work around with an admin account. |
| `objectClassViolation` (65) | Schema violation, e.g. deleting the last member of `groupOfNames`. | Check MUST/MAY and group model. |
| `constraintViolation` (19) | Vendor policy/server constraint, uniqueness, or size limit. | Inspect internal diagnostics and policy/schema. |
| `CommunicationException` | Network/TLS/timeout; response may have been lost after server write. | Re-read/reconcile before retrying. |
| `PartialResultException` | Referral/partial search or incomplete results. | Do not treat snapshot as complete; handle referrals/scope. |
| Re-read shows old state after success | Replica lag or reading the wrong server. | Check topology, authoritative source, and replication. |

### 15.1. Distinguishing "Member Does Not Exist" from "No Read Permission"

If `getStringAttributes("member")` returns null, it could mean:

- The group has no such attribute.
- The query only requested other attributes.
- ACLs hide `member` from the current principal.
- The server/replica returned incomplete results.

Never respond by issuing an empty REPLACE or deleting the attribute. A bind account with Modify rights but without Read rights may still execute specific deltas per ACL; confirm behavior through policy and testing rather than guessing.

### 15.2. Do Not Log Full Memberships

Group member lists can reveal identities, roles, and access privileges. Log:

- Controlled group stable ID or internal code.
- Operation ADD/REMOVE.
- Event ID/source version and outcome.
- LDAP result code/error category.
- Number of values changed.

Avoid logging full DNs, emails, usernames, or membership payloads unless justified and protected with proper audit access controls.

## 16. Integration Test: Two Writers Not Overwriting Each Other

Tests should run against an LDAP **test directory** with group/OU fixtures and a service account authorized to Modify. To prove behavior, run two independent deltas concurrently and read back the membership set from the server.

### 16.1. Fixture and Helpers

```java
package com.example.directory;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

@SpringBootTest
class ConcurrentMembershipDeltaIT {

    @Autowired
    private LdapTemplate ldap;

    @Test
    void independentAddAndRemovePreserveBothIntents() throws Exception {
        String suffix = UUID.randomUUID().toString().replace("-", "")
            .substring(0, 10);
        String groupCn = "lab-" + suffix;
        Name groupDn = groupDn(groupCn);
        String linhDn = personDn("linh").toString();
        String anDn = personDn("an").toString();
        String hoaDn = personDn("hoa-" + suffix).toString();

        Attributes attrs = new BasicAttributes(true);
        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("groupOfNames");
        attrs.put(classes);
        attrs.put("cn", groupCn);
        Attribute initialMembers = new BasicAttribute("member");
        initialMembers.add(linhDn);
        initialMembers.add(anDn);
        attrs.put(initialMembers);

        boolean created = false;
        try {
            ldap.bind(groupDn, null, attrs);
            created = true;

            // Two writers wait on the same latch, then send deltas concurrently.
            ModificationItem addHoa = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", hoaDn)
            );
            ModificationItem removeAn = new ModificationItem(
                DirContext.REMOVE_ATTRIBUTE,
                new BasicAttribute("member", anDn)
            );

            ExecutorService writers = Executors.newFixedThreadPool(2);
            CountDownLatch ready = new CountDownLatch(2);
            CountDownLatch start = new CountDownLatch(1);
            try {
                Future<?> addTask = writers.submit(() -> {
                    ready.countDown();
                    start.await();
                    ldap.modifyAttributes(
                        groupDn, new ModificationItem[] {addHoa});
                    return null;
                });
                Future<?> removeTask = writers.submit(() -> {
                    ready.countDown();
                    start.await();
                    ldap.modifyAttributes(
                        groupDn, new ModificationItem[] {removeAn});
                    return null;
                });

                assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
                start.countDown();
                addTask.get(10, TimeUnit.SECONDS);
                removeTask.get(10, TimeUnit.SECONDS);
            } finally {
                start.countDown();
                writers.shutdownNow();
                writers.awaitTermination(5, TimeUnit.SECONDS);
            }

            String[] members = ldap.lookup(
                groupDn,
                new String[] {"member"},
                (org.springframework.ldap.core.AttributesMapper<String[]>)
                    ConcurrentMembershipDeltaIT::readMembers
            );

            assertThat(members)
                .contains(linhDn, hoaDn)
                .doesNotContain(anDn);
        } finally {
            if (created) {
                ldap.unbind(groupDn);
            }
        }
    }

    private static String[] readMembers(Attributes attributes)
            throws javax.naming.NamingException {
        Attribute member = attributes.get("member");
        if (member == null) return new String[0];
        java.util.List<String> values = new java.util.ArrayList<>();
        javax.naming.NamingEnumeration<?> all = member.getAll();
        try {
            while (all.hasMore()) {
                values.add(String.valueOf(all.next()));
            }
        } finally {
            all.close();
        }
        return values.toArray(String[]::new);
    }

    private static Name groupDn(String cn) {
        return LdapNameBuilder.newInstance("ou=groups")
            .add("cn", cn).build();
    }

    private static Name personDn(String uid) {
        return LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid).build();
    }
}
```

The test mapper is cast to `AttributesMapper<String[]>` to select the `lookup` overload that reads `Attributes`. Fixtures `linh`/`an` must exist if the server enforces referential integrity on member DNs. This test was not built or run during authoring.

### 16.2. Cleaner Mapper Form for Projects

To separate the mapper from the `lookup` call, declare it explicitly:

```java
AttributesMapper<String[]> memberMapper =
    ConcurrentMembershipDeltaIT::readMembers;

String[] members = ldap.lookup(
    groupDn,
    new String[] {"member"},
    memberMapper
);
```

`readMembers` must handle `NamingException` and close `NamingEnumeration`; never call `toString()` on the `Attribute` object itself because that is not a stable DN list for comparison.

### 16.3. True Parallel Testing

To test concurrency, run two tasks concurrently via `ExecutorService`/`CountDownLatch`:

1. Both tasks wait on the latch.
2. Task A prepares `ADD member=Hoa`.
3. Task B prepares `REMOVE member=An`.
4. Release the latch so both tasks execute together.
5. Wait for both responses.
6. Re-read membership over a fresh connection.
7. Assert Linh and Hoa are present, while An is absent.

Expected outcome is order-independent because the two operations act on different member DNs. This test catches code that accidentally performs full-set `REPLACE`.

**Note:** this test validates preservation of two independent deltas; it does not guarantee a deterministic result for every race on the *same* member.

## 17. Additional Test Cases

| Case | Operation | Expectation |
| --- | --- | --- |
| ADD a new DN | ADD_ATTRIBUTE | Succeeds; existing members remain intact. |
| ADD an already-present DN | ADD_ATTRIBUTE | Duplicate result; state holds one value per equality rule. |
| REMOVE a present DN | REMOVE_ATTRIBUTE | Only that DN is removed. |
| REMOVE an absent DN | REMOVE_ATTRIBUTE | `noSuchAttribute` or server-defined outcome; reconcile desired state. |
| Two concurrent ADDs for different DNs | Two ModifyRequests | Both DNs are preserved. |
| Two concurrent REMOVEs for different DNs | Two ModifyRequests | Both DNs are removed, subject to schema constraints. |
| Concurrent ADD and REMOVE for the same DN | Two ModifyRequests | Result follows server order; business rules decide winner. |
| Two deltas in one ModifyRequest | ADD + REMOVE | Server applies sequentially, atomically on the group entry. |
| REPLACE from stale snapshot | One writer adds, another replaces | Test proves the newly added member can be lost. |
| Remove last member of `groupOfNames` | REMOVE_ATTRIBUTE | Rejected by schema if MUST is violated. |
| ACL forbids Modify | ADD/REMOVE | `insufficientAccessRights`. |
| Timeout after Modify | Drop response | Re-read before retrying. |
| Missing Read ACL while Modify is allowed | Direct REMOVE | Verify behavior per server policy; do not infer from null snapshot. |
| Large Active Directory group | Range retrieval | Read full membership using AD mechanism. |

## 18. Pre-Synchronization Checklist

- [ ] Identified the actual group `objectClass` and membership attribute.
- [ ] Ensured member DNs are complete, under the right base, and safely escaped.
- [ ] Adding a single member uses only `ADD_ATTRIBUTE`.
- [ ] Removing a single member uses only `REMOVE_ATTRIBUTE` with a specific value.
- [ ] Never using `REPLACE_ATTRIBUTE` from a potentially stale snapshot when only a delta is intended.
- [ ] Understood that one `ModifyRequest` is atomic per entry, not a transaction across multiple groups/systems.
- [ ] Defined handling for duplicate ADD and missing REMOVE.
- [ ] After timeouts, re-read/reconcile before retrying.
- [ ] Have source versions/event IDs to prevent stale or duplicate event replays.
- [ ] Have conflict-resolution rules when ADD and REMOVE target the same member concurrently.
- [ ] Evaluated Assertion Control if conditional updates are needed and supported by the server.
- [ ] Verified `groupOfNames`/`groupOfUniqueNames`/AD group schemas and last-member constraints.
- [ ] Never treating Search snapshots as complete if ACLs, paging, referrals, or range retrieval are incomplete.
- [ ] Have integration tests on an isolated directory with two concurrent writers.
- [ ] Have auditing and metrics without exposing full membership lists.

## 19. Practice Exercises

1. Given `member={Linh, An, Minh}`, write three `ModificationItem`s to add Hoa, remove An, and replace the entire set with `{Linh, Minh}`. Explain which operations preserve out-of-snapshot changes.
2. Describe the interleaving of two writers: A adds Hoa, B removes An. Why do two value-level deltas preserve both intents?
3. Replace those two operations with two `REPLACE_ATTRIBUTE` calls based on the same snapshot. Write a timeline demonstrating the lost update.
4. Why can `DirContext.REMOVE_ATTRIBUTE` with a valueless `BasicAttribute` delete the entire `member` attribute?
5. LDAP returns `attributeOrValueExists` on ADD. Under what circumstances can this be treated as idempotent success, and what must be verified first?
6. A REMOVE request times out after sending. How do you determine whether the server removed the member without causing business errors on retry?
7. Two writers concurrently ADD/REMOVE the same DN. Why can't LDAP know "which command is newer" if the application does not supply versioning/ordering?
8. Design a sync event carrying `eventId`, `groupStableId`, `memberStableId`, operation, and `sourceVersion`.
9. Explain the atomicity of a single `ModifyRequest` and why it does not extend across 20 groups or LDAP+SQL.
10. Design an `ExecutorService`/`CountDownLatch` test to run two deltas on different members concurrently.
11. For `groupOfNames`, why can removing the last member be rejected by the schema? Suggest an appropriate group model if empty groups are required.
12. For large Active Directory groups, why might a single Search not return all `member` values? Outline how to handle range retrieval and primary groups.
13. A `DirContextOperations` adapter cannot see `member` due to ACLs. Why might `removeAttributeValue` fail to produce a delta?
14. When is LDAP Assertion Control useful? What server and client requirements must be verified?

## 20. References

- [RFC 4511 — LDAP Protocol, Section 4.6 Modify Operation](https://www.rfc-editor.org/rfc/rfc4511): ADD/DELETE/REPLACE semantics, ordering, and atomicity of a single `ModifyRequest`.
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528): conditional updates, test-and-set/test-and-clear, and `assertionFailed`.
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `modifyAttributes(Name, ModificationItem[])` and `modifyAttributes(DirContextOperations)`.
- [Spring LDAP API — DirContextOperations](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/DirContextOperations.html): `addAttributeValue`, `removeAttributeValue`, update mode, and modification tracking.
- [Spring LDAP — Simplifying Attribute Access and Manipulation with DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html): reading/editing attributes and generating modification deltas.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and ODM mapping for entries/groups.
- [Oracle Java SE 17 — DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html): `ADD_ATTRIBUTE`, `REMOVE_ATTRIBUTE`, `REPLACE_ATTRIBUTE`, and JNDI Modify.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): attribute syntax, equality matching rules, `objectClass`, and schema.
- [RFC 4514 — LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): member DN representation and escaping.
- [Microsoft Learn — Active Directory Attribute Range Retrieval](https://learn.microsoft.com/en-us/windows/win32/adsi/attribute-range-retrieval): reading multi-valued membership attributes.
- [Microsoft Learn — Group Objects](https://learn.microsoft.com/en-us/windows/win32/ad/group-objects): group attributes and semantics in Active Directory.
- [OpenLDAP Administrator's Guide — Overlays](https://www.openldap.org/doc/admin26/overlays.html): overlays and auxiliary behavior affecting membership/references.
