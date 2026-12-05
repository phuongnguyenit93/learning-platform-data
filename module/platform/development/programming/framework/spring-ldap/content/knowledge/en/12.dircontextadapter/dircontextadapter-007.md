# Keeping Unchanged Attributes Intact During Updates

## Lesson Objectives

In **SPRING_LDAP**, updating an LDAP entry must guarantee one critical property: **modify only the attributes required by business logic, and keep unrelated attributes intact**. For example, when a user updates their work phone number, their name, email, groups, and other application data must not mysteriously disappear.

Spring LDAP's **`DirContextAdapter`** supports this via **change tracking** (*attribute modification tracking*). When the adapter is in **update mode**, calls such as `setAttributeValue`, `setAttributeValues`, `addAttributeValue`, or `removeAttributeValue` are used to compute `ModificationItem`s. `LdapTemplate.modifyAttributes(DirContextOperations)` can then send only that delta to the LDAP server rather than re-sending the entire profile.

This lesson belongs to the **DirContextAdapter** chapter and sits within the **SPRING_LDAP** learning path: from DN, schema, LDAP filters, and entry operations with `LdapTemplate`, `LdapClient`, or ODM, to `ContextSource` configuration, authentication, TLS, pooling, error handling, and secure directory testing.

After this lesson, you will be able to:

1. Distinguish a **new entry**, an **entry read for updating**, and the states of `DirContextAdapter`.
2. Execute the `lookupContext → setAttributeValue(s) → modifyAttributes` workflow for its intended purpose.
3. Prove that unmodified attributes are **omitted from the modification list**, distinguishing this from whether they were read into the application.
4. Properly handle **no change**, **value replacement**, **attribute removal**, and **multi-valued set replacement**.
5. Know when to construct explicit `ModificationItem[]` instead of relying on the adapter's snapshot.
6. Recognize **lost updates**, schema, ACLs, relative DNs, TLS, and errors when retrying write operations.
7. Write unit tests for diff computation and integration tests verifying entry state after updates.

## 1. Scenario: Editing a Phone Number Without Losing Other Information

Suppose a test LDAP server contains an entry:

```ldif
dn: uid=lan,ou=People,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
description: Engineering team member
telephoneNumber: +84 28 5555 0101
```

The business requirement is to **change `telephoneNumber` to `+84 28 5555 0199`**. The post-update result must be:

```ldif
dn: uid=lan,ou=People,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
description: Engineering team member
telephoneNumber: +84 28 5555 0199
```

All other lines must remain unchanged; there is no request to change `cn`, `sn`, `mail`, `description`, or `objectClass`. This is a **patch-style business contract**: touch only the specified field, and never treat the absence of a field in an HTTP request as an instruction to delete that field.

| Attribute | Before | Intent | After |
| --- | --- | --- | --- |
| `telephoneNumber` | `+84 28 5555 0101` | **Change** | `+84 28 5555 0199` |
| `mail` | `lan@example.org` | **Keep** | `lan@example.org` |
| `description` | Engineering team member | **Keep** | Unchanged |
| `cn`, `sn` | Full name / surname | **Keep** | Unchanged |
| `objectClass` | `inetOrgPerson` | **Keep** | Unchanged |

LDAP provides the `Modify` operation specifically to edit one or more attributes of **an entry**. There is no need to delete and recreate the entry just to change a phone number, nor to re-send all `Attributes` as a full replacement.

## 2. Three States of a Field in an Update Request

Before picking a Spring LDAP API, define what an update request means when a field is absent or empty:

| Application request | Recommended business contract | LDAP operation |
| --- | --- | --- |
| **No `mail` field** | Keep existing email | Generate no modification for `mail` |
| **`mail = "new@example.org"`** | Replace email | REPLACE/modify email value |
| **Explicit "delete email" request** | Remove optional attribute | REMOVE attribute if schema and permissions allow |
| **`mail = ""`** | Must be defined by API: reject or remove | Do not automatically guess "unchanged" |
| **New `telephoneNumber`** | Update phone number set per contract | Modify only the requested value set |

For HTTP PATCH APIs, it is strongly recommended to use a request representation capable of **distinguishing an "absent field" from a "field present with null value."** A plain Java POJO where `String mail` defaults to `null` may not adequately express these three states; the system must choose suitable syntax and deserializers.

**Principle:** Keeping unmentioned attributes intact is achieved not by reassigning old values to every attribute, but by **generating no modification operations for those attributes**.

## 3. How Does DirContextAdapter Perform Dirty Tracking?

In Spring LDAP, `DirContextAdapter` implements `DirContextOperations` and `AttributeModificationsAware`. By default, `DefaultDirObjectFactory` can build an adapter from `lookup` or `search` results.

When the adapter is initialized from a read entry and is in **update mode**, it compares the initial state with changes applied by code:

```mermaid
flowchart TD
    A["LdapTemplate.lookupContext(DN)"] --> B["DirContextOperations in update mode"]
    B --> C["Snapshot of read attributes"]
    C --> D["setAttributeValue / setAttributeValues / add / remove"]
    D --> E["getModificationItems(): only changed parts"]
    E --> F["LdapTemplate.modifyAttributes(context)"]
    F --> G["LDAP Modify at the entry's DN"]
    G --> H["Server checks ACL, schema, and applies changes"]
```

Key methods:

| API | Role |
| --- | --- |
| `lookupContext(dn)` | Reads the entry and returns `DirContextOperations` suitable for updating |
| `getStringAttribute(name)` | Reads a single string value |
| `getStringAttributes(name)` | Reads a string value set (multi-valued) |
| `setAttributeValue(name, value)` | Sets one new value for the attribute |
| `setAttributeValues(name, values)` | Sets a multi-valued set; includes diff-detection logic |
| `addAttributeValue(name, value)` | Adds one value, typically avoiding duplicate additions |
| `removeAttributeValue(name, value)` | Removes a known value from a multi-valued attribute |
| `getModificationItems()` | Retrieves the computed `ModificationItem` array |
| `getNamesOfModifiedAttributes()` | Views names of attributes recorded as modified |
| `isUpdateMode()` | Checks update-tracking state |
| `modifyAttributes(ctx)` | Actually sends the LDAP Modify operation to the server |

Key point: **`setAttributeValue` is not yet a network call to update the server**. It changes the adapter's intended state. Only when code calls a write method such as `ldapTemplate.modifyAttributes(ctx)` is an LDAP Modify operation sent.

### 3.1. Update Mode vs. Create Mode

| Scenario | How context is created | Meaning |
| --- | --- | --- |
| Add a new entry | `new DirContextAdapter(dn)` | Build attributes for a non-existent entry, then `bind` |
| Update an existing entry | `ldapTemplate.lookupContext(dn)` | Receive snapshot with DN and state ready for modify |
| Manually build adapter to simulate existing entry | Initialize from `Attributes` + DN, verify/enable update mode | Primarily for tests and specialized tools |

Do not confuse `bind(ctx)`, `rebind(ctx)`, and `modifyAttributes(ctx)`:

- `bind` **creates an entry**, not updates an existing one.
- `modifyAttributes` sends modifications to an existing entry, suited for patches.
- `rebind` has delete/replace semantics for the binding/entry per the API and can lose data that is not re-declared. **Never choose `rebind` when the goal is to keep unchanged attributes.**

### 3.2. getModificationItems and Three Modification Types

JNDI represents modifications using `javax.naming.directory.ModificationItem` with these operations:

| Operation type | JNDI constant | Meaning |
| --- | --- | --- |
| ADD | `DirContext.ADD_ATTRIBUTE` | Add attribute or value if allowed by server |
| REMOVE | `DirContext.REMOVE_ATTRIBUTE` | Remove attribute or value as requested |
| REPLACE | `DirContext.REPLACE_ATTRIBUTE` | Replace an attribute's value set |

`DirContextAdapter` can compute appropriate ADD/REMOVE/REPLACE items based on initial and new values, yet **does not assume every attribute must always be REPLACED**. For some multi-valued attributes, Spring LDAP can compute per-value modifications so the whole set is not replaced.

The most important takeaway in this lesson: **an unchanged attribute does not appear in the `ModificationItem[]` array**, even when the adapter read it alongside other attributes.

## 4. Workflow for Updating Exactly One Attribute

Suppose the application already has valid `LdapTemplate` and `ContextSource` beans. With Spring Boot, an **illustrative** connection configuration is:

```properties
spring.ldap.urls=ldaps://ldap.example.org:636
spring.ldap.base=dc=example,dc=org
spring.ldap.username=cn=svc-editor,ou=Services,dc=example,dc=org
spring.ldap.password=${LDAP_BIND_PASSWORD}
```

This is sample data; running it requires an LDAP server, a trusted truststore, a schema, and an account authorized to modify only the required branch/attributes. Never commit real passwords to the repository.

### 4.1. Java Example: Changing Only the Phone Number

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

final class PersonDirectoryUpdater {
    private final LdapTemplate ldapTemplate;

    PersonDirectoryUpdater(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    void changePhone(String uid, String newPhone) {
        if (uid == null || uid.isBlank()
                || newPhone == null || newPhone.isBlank()) {
            throw new IllegalArgumentException("uid/phone required");
        }

        // DN relative to ContextSource.base = dc=example,dc=org.
        Name dn = LdapNameBuilder.newInstance()
                .add("ou", "People")
                .add("uid", uid)
                .build();

        // Read current state; adapter is in update mode.
        DirContextOperations ctx = ldapTemplate.lookupContext(dn);

        // Touch only the field requested by business logic.
        ctx.setAttributeValue("telephoneNumber", newPhone);

        // Diff can be inspected before writing.
        if (ctx.getModificationItems().length == 0) {
            return; // No effective changes according to the adapter.
        }

        // Send modifications computed by the adapter to the LDAP server.
        ldapTemplate.modifyAttributes(ctx);
    }
}
```

Read this sequence per its **contract**:

1. Build the DN with `LdapNameBuilder`; do not manually concatenate user input into DN strings.
2. `lookupContext(dn)` reads the entry and supplies an adapter with a snapshot suitable for diff calculation.
3. `setAttributeValue("telephoneNumber", newPhone)` updates only this attribute's intended value.
4. `getModificationItems()` is the delta computed by Spring LDAP, **not all attributes of the entry**.
5. `modifyAttributes(ctx)` performs the write. The server still verifies permissions, schema, and active constraints.

If the new value already equals the old value under the adapter's comparison, the modification count can be 0. In that case, the example proactively skips the write request. If you need an audit log for every incoming request **even when nothing changed**, record a separate business audit event rather than modifying an LDAP attribute just to produce a side effect.

**DN warning:** This example assumes the entry lives directly under `ou=People`. If entries can live in multiple OUs, search with an appropriate filter to find the real DN first, then use that exact DN for lookup/update; never infer location from `uid` alone.

### 4.2. Before and After State Does Not Mean "Saved"

```text
LDAP Server: phone = 0101, mail = lan@example.org
  |
  | lookupContext()
  v
Adapter: phone = 0101, mail = lan@example.org
  |
  | setAttributeValue("telephoneNumber", "0199")
  v
Adapter: phone = 0199 (intended); mail remains unchanged
  |
  | getModificationItems()
  v
Diff: only telephoneNumber changed
  |
  | ldapTemplate.modifyAttributes(ctx)
  v
LDAP Server: applies Modify if ACL/schema pass
```

Calling `ctx.getStringAttribute("telephoneNumber")` on the adapter after setting it reflects the intended value in internal state; **it does not prove the server saved it successfully**. To verify server state, re-read the entry after `modifyAttributes(ctx)` succeeds using an appropriate context and process.

### 4.3. Why Not Re-Send All Attributes?

An anti-pattern for patches is mapping a DTO and overwriting all fields from the request:

```java
// Error-prone: request only has telephoneNumber, while other fields are null.
ctx.setAttributeValue("cn", request.fullName());
ctx.setAttributeValue("mail", request.email());
ctx.setAttributeValue("telephoneNumber", request.phone());
ldapTemplate.modifyAttributes(ctx);
```

Here, `null` values for `fullName` or `email` may be interpreted by the API as an **intent to delete those attributes**. Unrelated data could be wiped, or the LDAP server could reject the request because a required attribute was deleted.

Instead, represent **which fields were requested to be updated**:

```java
// Pseudocode illustrating PATCH contract; does not assume record distinguishes
// "missing field" from "field present with null value".
if (patch.hasField("telephoneNumber")) {
    String nextPhone = patch.requiredString("telephoneNumber");
    ctx.setAttributeValue("telephoneNumber", nextPhone);
}
if (patch.hasField("description")) {
    ctx.setAttributeValue(
            "description",
            patch.optionalStringOrNull("description")
    );
}
ldapTemplate.modifyAttributes(ctx);
```

In the snippet above, `patch` is an illustrative abstraction to be implemented using your actual request-handling library. Do not copy this pseudocode into production without defining `hasField`, validation, and your application's null-handling rules.

## 5. Setting the Same Value: No-Op vs. Rewriting

Suppose `description` is initially `"Engineering team member"`. If you call:

```java
DirContextOperations ctx = ldapTemplate.lookupContext(dn);

ctx.setAttributeValue(
        "description",
        "Engineering team member");

int count = ctx.getModificationItems().length;
```

In update mode, the adapter compares against the initial state and usually produces no modification for an unchanged value. If you call `setAttributeValue` with a different new value, the adapter adds that attribute to the modification list.

Do not blindly apply `equalsIgnoreCase` or `trim()` to decide "no difference" for every attribute: LDAP schemas have varying **matching rules**, and client-side comparison in the adapter does not replace server-side checks. For DN-valued attributes, Spring LDAP supports **`javax.naming.Name`** to compare using DN semantics; see the multi-valued section in Section 7.

**Skipping unchanged values** is an operational optimization, not a concurrency-control mechanism. Between lookup and modify, another client can still edit the entry.

## 6. Distinguishing "Keep", "Delete Attribute", and "Missing Due to ACL"

An attribute can be absent from the adapter because:

- The entry genuinely **lacks the attribute**.
- The client **did not request** the attribute in lookup/search.
- The bind account **lacks ACL read permission** for that attribute.
- The attribute is operational and the server returns it only when explicitly requested.

When the goal is to **keep** that attribute, the safest approach is usually **not calling a setter/remover for it**. Never "restore" missing values with empty strings, `null`, or defaults.

### 6.1. Intentional Deletion

If business logic requires deleting `description` (an optional attribute permitted by schema and ACL), the deletion must be expressed **explicitly**:

```java
DirContextOperations ctx = ldapTemplate.lookupContext(dn);
ctx.setAttributeValues("description", new Object[0]);
ldapTemplate.modifyAttributes(ctx);
```

Per the `DirContextAdapter.setAttributeValues` Javadoc, an empty value array (or `null` for this overload) means removing the attribute. However, **only when the adapter has a proper snapshot** can it compute the diff accurately. If the attribute was not loaded due to projection or ACLs, requesting removal via the diff-based API may fail to generate the modification expected by the caller.

Do not delete `sn` or `cn` just because a form omitted them: `inetOrgPerson` and its inherited object class chain enforce required attributes, and the LDAP server will reject invalid actions.

### 6.2. Operational Attributes Are an Important Exception

Attributes like `createTimestamp` and `modifyTimestamp` are typically server-managed **operational attributes**, not returned alongside default user attributes. The Spring LDAP FAQ explains that if `DirContextAdapter` did not read the attribute, calling `removeAttributeValue(...)` may **create no modification**, because from the adapter's perspective the value does not exist.

If there is a legitimate requirement to edit an attribute absent from the snapshot:

1. Use a `lookup`/`search` overload explicitly requesting the target attribute and retrieve the adapter via a suitable context mapper.
2. Or construct explicit `ModificationItem[]` and call `LdapTemplate.modifyAttributes(dn, changes)` when you know the exact intent and have permission.
3. Verify schema/ACLs and server rules; many operational attributes **cannot be modified** even if explicitly requested by the client.

Do not use the ability to build `ModificationItem[]` to try bypassing ACLs. Actual permissions are always enforced by the server.

## 7. Multi-Valued Attributes: Preserving Untouched Values

A `groupOfNames` group can contain multiple `member` entries:

```ldif
dn: cn=Developers,ou=Groups,dc=example,dc=org
objectClass: groupOfNames
cn: Developers
member: uid=lan,ou=People,dc=example,dc=org
member: uid=mai,ou=People,dc=example,dc=org
```

If the business contract is to **add one person to the group**, do not do:

```java
// WRONG for an "add" requirement: replaces entire set with one member.
ctx.setAttributeValues("member",
        new String[] {"uid=nam,ou=People,dc=example,dc=org"});
```

`setAttributeValues` represents the **new complete value set of the attribute**. Passing only one member risks deleting the remaining members upon update.

### 7.1. Adding/Removing Exactly One Value

To add one member while keeping other members intact:

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.support.LdapNameBuilder;

Name groupDn = LdapNameBuilder.newInstance()
        .add("ou", "Groups")
        .add("cn", "Developers")
        .build();

// The member attribute stores the full DN from directory root,
// unlike the relative DN passed to LdapTemplate.
Name memberDn = LdapNameBuilder.newInstance(
        "dc=example,dc=org")
        .add("ou", "People")
        .add("uid", "nam")
        .build();

DirContextOperations ctx = ldapTemplate.lookupContext(groupDn);
ctx.addAttributeValue("member", memberDn);
ldapTemplate.modifyAttributes(ctx);
```

To remove that member, call `ctx.removeAttributeValue("member", memberDn)` using the same DN representation and permissions. `addAttributeValue` normally avoids adding duplicate values; there is no need to read members into a `String[]`, insert one, and REPLACE the entire set just to add one person.

**Watch DN and escaping:** `member` values store **full DNs**; `groupDn` passed to `LdapTemplate` is usually **relative** to `ContextSource`'s base. Use `LdapNameBuilder` for DNs, not filter escaping.

### 7.2. Comparing DNs by Name

The DN `uid=LAN,ou=People,dc=example,dc=org` can represent the same name as `UID=lan,OU=People,DC=example,DC=org` under LDAP naming semantics. If code treats them as two distinct `String`s, redundant modifications can be generated.

Spring LDAP supports passing `javax.naming.Name` to attribute-manipulation methods to compute diffs **by DN equality**, rather than Java string equality alone.

```java
// Existing member set may store DNs as strings.
Name sameMember = LdapNameBuilder.newInstance(
        "dc=example,dc=org")
        .add("ou", "People")
        .add("uid", "LAN")
        .build();

ctx.addAttributeValue("member", sameMember);
// When an equivalent DN already exists, the builder can avoid duplicate modifications.
```

Do not assume every multi-valued attribute is DN-valued. Pass `Name` only when the attribute's schema specifies DN syntax, such as `member` or `uniqueMember` in compatible schemas.

### 7.3. Full Set Replacement and Value Ordering

`setAttributeValues("member", values)` can be used when the business logic genuinely intends to **reset the entire member list**. By default, with the two-argument method, **order is not considered significant** when computing changes. The `setAttributeValues(name, values, orderMatters)` overload lets you specify that reordering should also count as a change.

However, multi-valued LDAP attributes are normally modeled as **unordered sets**. Only set `orderMatters=true` when the schema/server and business requirements genuinely demand it, and verify on your specific directory server.

Some attributes lack an appropriate **equality matching rule**; the server may reject individual add/remove value operations. Newer Spring LDAP versions offer advanced configuration to force full-attribute REPLACE diffing in such cases. If you encounter schema/matching rule errors, consult Spring LDAP documentation **for your exact version**, rather than blindly switching every multi-valued update to REPLACE.

## 8. Three Easily Misused APIs

### 8.1. `getModificationItems()` Only Inspects the Diff

```java
DirContextOperations ctx = ldapTemplate.lookupContext(dn);
ctx.setAttributeValue("description", "Verified");

var changes = ctx.getModificationItems();
// changes are intended modifications, not yet server write results.
```

`getModificationItems()` returns the `ModificationItem[]` to send in LDAP Modify. It does not mean changes have been saved. It can be used to verify the count or names of modified attributes in unit tests and to build safe audit policies.

If debugging, log only **attribute names and operation types**, never full sensitive values or secrets. A field like `userPassword` must never be logged just because a modification was generated.

### 8.2. `ctx.update()` Is Not a Server Write Operation

The method name `update()` on `DirContextAdapter` is especially misleading. According to the Javadoc, it updates attribute state **inside the adapter**, making getters reflect the new values and **clearing the tracked modification list**.

```java
DirContextOperations ctx = ldapTemplate.lookupContext(dn);
ctx.setAttributeValue("description", "Verified");

// DO NOT call update() to "save" to LDAP:
ctx.update();

// Diff may now be empty; server has not been asked to Modify.
ldapTemplate.modifyAttributes(ctx);
```

The snippet above can trick the author into thinking the data was saved, while `ctx.update()` actually discarded the pending modifications. **To send an LDAP Modify operation, call `ldapTemplate.modifyAttributes(ctx)` (or the equivalent `LdapClient` API)**—never use `ctx.update()` as a commit command.

After sending a write operation, if you need to confirm actual values, **look up again** instead of relying on an adapter mutated in memory. Never reuse a stale snapshot across multiple independent requests.

### 8.3. `rebind` Is Not a Partial Update

```java
// Do not use rebind to change one attribute when the requirement
// is "keep all other attributes intact".
ldapTemplate.rebind(ctx);
```

`rebind` has entry/binding replacement semantics, potentially replacing the attribute set with the supplied data. Attributes omitted from the new object are not automatically preserved. When business logic calls for a patch, prefer **Modify**.

## 9. Incomplete Snapshot: What Happens If a Field Was Not Read?

This is a critical edge case when reusing `DirContextAdapter`:

```text
Actual LDAP entry:
  uid=lan
  cn=Lan Nguyen
  mail=lan@example.org
  description=Working

Lookup only requests:
  uid, cn

Adapter sees:
  uid=lan
  cn=Lan Nguyen
  (no mail/description data in snapshot)
```

From the adapter's perspective, **not returned** and **does not exist** can look identical. If code wants to remove an old value of `description`, yet the adapter never read that attribute, snapshot-based comparison may fail to produce the expected REMOVE request.

Conversely, if code sets a new value on an unloaded attribute, it is overwriting an **unknown prior state**. That may be fine if the contract requires **setting an absolute value regardless of prior state**, but wrong if the contract requires **"replace only when the previous value equals X."**

### 9.1. When Can You Use a Full Snapshot?

For normal edits, `lookupContext(dn)` using `ContextSource` and the default factory lets the application work with **user attributes** returned by the server under the account's permissions. This is the right case for dirty tracking.

However, not every attribute is returned by default. Operational attributes, ACL-hidden attributes, scoped attributes, or range-retrieved data may need special handling.

### 9.2. When You Must Explicitly Read Attributes Before Editing

For cases requiring edits to an attribute omitted from default lookup results, use a lookup API that requests specific attributes:

```java
import javax.naming.Name;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

String[] attrsToRead = {"cn", "description"};

DirContextOperations ctx = ldapTemplate.lookup(
        dn,
        attrsToRead,
        (ContextMapper<DirContextOperations>) raw ->
                (DirContextOperations) raw
);

ctx.setAttributeValue("description", "Verified");
ldapTemplate.modifyAttributes(ctx);
```

This code **assumes `DefaultDirObjectFactory`** returns an object compatible with `DirContextOperations`. If using a custom factory, check the object type before casting or pick an appropriate mapping API. Do not use this example to try editing server-managed operational attributes.

### 9.3. When Changes Must Be Explicit, Independent of a Snapshot

If business logic already defines an **explicit operation on one attribute** and does not need the adapter to diff against read values, you can use `ModificationItem[]`:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

ModificationItem[] changes = {
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("description", "Verified")
    )
};

ldapTemplate.modifyAttributes(dn, changes);
```

This is an **intentional REPLACE** on `description`. Other attributes not present in the array are not targeted for modification by this request. However, the application still needs the right DN, schema compliance, permissions, and concurrency handling with other clients.

If the requirement is to **delete an optional attribute**, use `DirContext.REMOVE_ATTRIBUTE` with a `BasicAttribute` matching full-attribute removal in JNDI/LDAP; verify behavior on your target server. Never construct an arbitrary `ModificationItem[]` from untrusted JSON.

## 10. Dirty Tracking Is Not Optimistic Locking

Sending only changed attributes lowers the risk of overwriting **unrelated fields**. However, it **does not fully solve concurrent updates**.

For example, two clients edit `description` concurrently:

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as LDAP Server
    A->>S: Lookup entry (description = X)
    B->>S: Lookup entry (description = X)
    A->>S: Modify description = Y
    S-->>A: Success
    B->>S: Modify description = Z
    S-->>B: Success
    Note over S: Final description = Z
```

Client B can overwrite A's change because the snapshot contains no built-in version check. This is a **lost update** on the very same attribute.

If two clients update two different attributes, using LDAP Modify touching only individual attributes reduces collisions compared to replacing the whole entry. Still, you must account for cross-attribute constraints, schema, and product consistency requirements.

For **stronger concurrency control**, consider:

- **Assertion control** or a conditional modify mechanism genuinely supported by the LDAP server and library.
- Checking a version/timestamp attribute before updating, understanding that **separate read–compare–write still has a race condition** without an atomic server-side condition.
- Synchronizing/serializing updates at the application layer when all writers pass through a single control point.
- Designing business conflict resolution, conflict notifications, and controlled retries.

Do not assume `DirContextAdapter` or `LdapTemplate.modifyAttributes` provides built-in optimistic locking like JPA's `@Version`. Different servers vary in controls, transactions, and replication policies.

### 10.1. A Timeout After Sending Modify Does Not Mean the Operation Failed

Suppose the LDAP server applied the change, but the connection dropped before the client received the response:

```text
App sends Modify(description = Y)
Server may have applied it
Network drops before response
App is uncertain of final state
```

In this situation:

1. Do not immediately retry a multi-valued ADD/REMOVE with side effects.
2. If possible, look up the current state with an authorized account and compare against the target.
3. Account for concurrency: the re-read value may have been changed by another writer.
4. Return an "indeterminate/needs reconciliation" business status per contract if state cannot be verified.

Never catch every exception and return `false` or `List.of()` as if the server definitely did not execute the change.

## 11. Unit Test: Proving Unchanged Attributes Are Not Written

No LDAP server is required to test how `DirContextAdapter` computes modifications. You can use `BasicAttributes` and a test DN to construct an in-memory adapter.

### 11.1. Test Fixture

```java
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.LdapName;
import org.springframework.ldap.core.DirContextAdapter;

static DirContextAdapter sampleEntry() throws Exception {
    BasicAttributes attrs = new BasicAttributes(true);
    attrs.put("objectClass", "inetOrgPerson");
    attrs.put("uid", "lan");
    attrs.put("cn", "Lan Nguyen");
    attrs.put("sn", "Nguyen");
    attrs.put("mail", "lan@example.org");
    attrs.put("description", "Initial");

    DirContextAdapter adapter = new DirContextAdapter(
            attrs, new LdapName("uid=lan,ou=People"));
    adapter.setUpdateMode(true);
    return adapter;
}
```

This is a **unit test fixture**, not the recommended way to build adapters for production writes. In real applications, use `lookupContext(dn)` to get the server-returned DN/snapshot. Setting `setUpdateMode(true)` in the fixture is an explicit step to test dirty tracking.

### 11.2. Test One Field Changes While Other Fields Remain Intact

JUnit 5 example sharing the `sampleEntry()` helper:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;
import javax.naming.directory.ModificationItem;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;

class DirContextAdapterChangeTest {

    @Test
    void onlyDescriptionIsModified() throws Exception {
        DirContextAdapter ctx = sampleEntry();
        assertTrue(ctx.isUpdateMode());
        assertEquals(0, ctx.getModificationItems().length);

        ctx.setAttributeValue("description", "After update");

        ModificationItem[] mods = ctx.getModificationItems();
        Set<String> modifiedNames = Arrays.stream(mods)
                .map(item -> item.getAttribute().getID()
                        .toLowerCase(java.util.Locale.ROOT))
                .collect(Collectors.toSet());

        assertEquals(Set.of("description"), modifiedNames);
        assertEquals("lan@example.org",
                ctx.getStringAttribute("mail"));
        assertEquals("Lan Nguyen",
                ctx.getStringAttribute("cn"));
    }
}
```

The test only proves **the adapter computes a diff for `description`** and other fields are not marked for modification. It does not connect to LDAP, write to a server, or prove ACL/schema permission for the update.

Notes for organizing the example in a project:

- Place `sampleEntry()` in the same test class or a test helper with appropriate visibility.
- Imports are shown per section for readability; when combining into a single Java file, consolidate imports at the top.
- Depending on filters/schemas/library versions, `ADD/REMOVE/REPLACE` details may vary; assert attribute names and final effects rather than depending on an unguaranteed array order.

### 11.3. Test That Unchanged Values Generate No Modification

```java
@Test
void sameDescriptionMeansNoEffectiveModification() throws Exception {
    DirContextAdapter ctx = sampleEntry();
    ctx.setAttributeValue("description", "Initial");
    assertEquals(0, ctx.getModificationItems().length);
}
```

With the adapter in update mode, setting a value equal to what was already read does not need to generate an LDAP modification. This is useful when a request re-submits unchanged data.

### 11.4. Test That update() Only Clears Internal Change State

```java
@Test
void localUpdateClearsPendingModifications() throws Exception {
    DirContextAdapter ctx = sampleEntry();
    ctx.setAttributeValue("description", "After update");
    assertTrue(ctx.getModificationItems().length > 0);

    ctx.update(); // Affects only adapter; does not call LDAP server.
    assertEquals(0, ctx.getModificationItems().length);
}
```

This is a very important test to avoid confusing `ctx.update()` with `ldapTemplate.modifyAttributes(ctx)`. The test does not use an LDAP server, so nothing writes directory data.

### 11.5. Test Multi-Valued Attribute Set

For an attribute holding two phone numbers, when only one number changes, the unrelated `mail` and `cn` fields still remain unmodified:

```java
@Test
void multivalueUpdateMustNotModifyUnrelatedAttributes()
        throws Exception {
    DirContextAdapter ctx = sampleEntry();
    ctx.setAttributeValues("telephoneNumber", new String[] {
            "+84 28 5555 0101",
            "+84 28 5555 0199"
    });

    Set<String> names = Arrays.stream(ctx.getModificationItems())
            .map(m -> m.getAttribute().getID())
            .collect(Collectors.toSet());

    assertTrue(names.contains("telephoneNumber"));
    assertFalse(names.contains("mail"));
    assertFalse(names.contains("cn"));
}
```

This test checks **which attributes appear in the diff**, not whether the server accepts the new values or whether the schema actually allows two values for that attribute. That is the job of integration tests.

## 12. Integration Test: Must Be Proven on an LDAP Server

Unit tests evaluate dirty tracking, but **only the directory server knows** ACLs, schemas, matching rules, RDN constraints, and real data state. Maintain a dedicated test LDAP server with entries and accounts isolated from production.

### 12.1. Scenario-Based Test Suite

| Case ID | Scenario | Expected outcome to verify |
| --- | --- | --- |
| **KEEP-01** | Change `telephoneNumber`, touch no other fields | After re-lookup, `mail`, `cn`, `sn`, `description` remain unchanged |
| **KEEP-02** | Set `description` to current value | Diff produces no unnecessary changes |
| **KEEP-03** | Change `description` from A to B | LDAP applies only the `description` modification intent |
| **KEEP-04** | HTTP PATCH omits `mail` field | Does not delete or overwrite email |
| **KEEP-05** | HTTP PATCH explicitly requests deleting `description` | Deleted per contract; other fields untouched |
| **KEEP-06** | Attempt to delete required `sn` attribute | LDAP rejects per schema; entry remains consistent |
| **KEEP-07** | Add one `member` value to a multi-member group | Existing members remain present |
| **KEEP-08** | Remove one existing `member` | Other members are not removed |
| **KEEP-09** | Add an already-present equivalent DN using `Name` | Avoids redundant modification via DN equality |
| **KEEP-10** | Operational attribute not returned by default | Do not assume snapshot-based REMOVE will work |
| **KEEP-11** | Read-only account attempts modify | Server rejects per ACL |
| **KEEP-12** | Wrong DN or non-existent entry | Reports proper error type; does not create unintended entry |
| **KEEP-13** | Disconnect before receiving Modify response | No blind retry; includes reconciliation step |
| **KEEP-14** | Untrusted TLS certificate | Connection rejected; no downgrade to plain LDAP |
| **KEEP-15** | Two clients change `description` concurrently | Observe lost update risk and application handling |
| **KEEP-16** | Use `rebind` on test fixture | Observe difference from modify; never apply to real data |

### 12.2. Independent Verification Sequence with ldapsearch

In a test environment, a read-authorized account can inspect before/after state:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" -W \
  -b "uid=lan,ou=People,dc=example,dc=org" \
  -s base "(objectClass=*)" \
  uid cn sn mail description telephoneNumber
```

Run the command once **before** and once **after** the application executes `modifyAttributes(ctx)`. Expectation: only the business-requested attribute changed; other attributes match their previously recorded values within the limits of permissions and server consistency.

Never put real credentials on the command line; `-W` prompts for the password. The client must trust the server certificate. If the directory has replicas, keep replication lag in mind: reading from another node immediately after writing may not yet show the new state.

### 12.3. Distinguishing "Unchanged" from "No Read Permission"

Suppose `mail` is absent from the response for a read-only account even though it exists on the server. A test inspecting only that account's result **cannot conclude `mail` was preserved**. To verify, reconcile using an account with appropriate permissions in the **test environment**, or verify before/after per organization-approved audit procedures.

Never expand a production service account's permissions just to make tests easier to write.

## 13. Error Handling and Authorization

Spring LDAP does not guarantee an update will succeed just because the adapter computed a diff. The server can return errors:

| Situation | Cause | Resolution |
| --- | --- | --- |
| `lookupContext` cannot find DN | Wrong name, deleted entry, or wrong base | Report proper not-found; verify relative DN |
| `modifyAttributes` rejected | ACL forbids editing or wrong account | Separate permission errors from empty data |
| Schema violation | Invalid required attribute, type, or object class | Inspect schema and field rules; do not skip validation |
| Multi-valued attribute lacks remove-by-value support | Missing equality matching rule or server constraint | Use update method compatible with schema/server |
| `ClassCastException` from lookupContext | `DirObjectFactory` did not return `DirContextOperations` | Check object factory configuration |
| Timeout or lost connection | Unclear whether server applied Modify | Reconcile before deciding to retry |
| RDN changed via setter | Attribute value changed without renaming DN | Use `rename` when contract actually requires DN change |

**Do not catch every exception and treat the update as a simple success or failure.** For write operations, especially when a response is lost, state may be indeterminate. Return a meaningful business status so the caller knows whether reconciliation is required.

### 13.1. Least Privilege, TLS, and Pooling

In a typical architecture:

```text
DirectoryQueryService
  -> LdapTemplate/ContextSource: svc-reader, read-only permissions

DirectoryUpdateService
  -> LdapTemplate/ContextSource: svc-editor,
     modifies only permitted attributes/branches
```

Before updating:

1. **Application authorization:** is the caller allowed to edit this entry and this attribute?
2. **LDAP ACLs:** does the service identity have permission only on the target branch/attributes, without unnecessary broad admin privileges?
3. **TLS:** use LDAPS or StartTLS with certificate/hostname verification; never disable certificate validation just to make connections succeed.
4. **DN:** use `LdapNameBuilder` for dynamic RDN data; never concatenate strings arbitrarily.
5. **Input validation:** verify type, length, and semantics of values before generating modifications.
6. **Connection management:** verify pooling with TLS, bind identity, and timeouts; never reuse a context under another user's identity.
7. **Logging:** log operation type, modified attribute names, timestamp, and correlation ID; avoid logging unnecessary profile contents.

**Distinguish authentication from updates:** Finding an entry or executing a successful Modify with a service account **does not prove** the end user logged in validly. If the application needs to authenticate users, use a dedicated authentication flow. Never treat an empty password as a valid credential in simple bind.

## 14. Mistakes That Accidentally Lose Attributes

| Mistake | Why it causes problems | Solution |
| --- | --- | --- |
| Converting every missing field in PATCH to `null` and calling setter | May become an attribute-deletion intent | Distinguish absent/set/clear before modifying |
| Copying the entire DTO into the adapter to "sync" | Unrequested fields get touched too | Call setters only for fields changed per contract |
| Using `rebind` to change `telephoneNumber` | Replaces entry instead of Modify; risks losing other attributes | `lookupContext + modifyAttributes` |
| Calling `ctx.update()` and thinking it saved | Clears internal diff without issuing LDAP Modify | Call `ldapTemplate.modifyAttributes(ctx)` |
| Creating `new DirContextAdapter(dn)` and using it as an existing snapshot | That is entry-creation mode; lacks baseline state | Use `lookupContext(dn)` for updates |
| Reading incomplete attributes and concluding they do not exist | May be projection/ACL/operational attribute | Request needed attributes explicitly; verify permissions |
| `setAttributeValues("member", new[]{oneDn})` when intending to add one member | Can replace the entire member set | `addAttributeValue` or per-value modification |
| Treating `member` as an arbitrary string | DN equality differs from String equality | Use `Name` if the attribute is DN-valued |
| Using `setAttributeValue` to change RDN | Editing an attribute does not change the DN | Use `rename` when DN change is needed |
| Testing diff only in unit tests | Misses schema, ACL, network, and replication errors | Integration test and re-read entry |
| Assuming dirty tracking is locking | Another client can modify the same field between lookup/modify | Implement concurrency control per server capabilities |
| Retrying write immediately on timeout | Server may have applied the command | Reconcile state and retry conditionally |

## 15. Comprehensive Exercise: Updating a Profile Without Losing Data

**Context:** An employee management app uses Spring LDAP. Users may edit their **phone number** and **description** on a profile they are authorized to update. `uid`, `cn`, `sn`, `mail`, and `objectClass` must stay unchanged when only the phone number is edited.

### Practice Requirements

1. Prepare a test directory server with two OUs: `ou=People` and `ou=Groups`; create at least one person entry and one group with two members.
2. Configure `ContextSource` with LDAPS, base DN `dc=example,dc=org`, and a writer account restricted to **only the branches/attributes needing edits**.
3. Build a PATCH API that distinguishes three states: **field omitted**, **field has a new value**, and **explicit deletion request**.
4. Use `LdapNameBuilder` to build the DN, or search to locate the real DN when entries live across multiple OUs.
5. Use `LdapTemplate.lookupContext(dn)` and call setters only for fields present in the request.
6. Inspect the attribute names in `getModificationItems()` before calling `modifyAttributes(ctx)`. Do not log personal data values.
7. Update `telephoneNumber` and compare all readable attributes of the entry before and after; prove unrequested fields did not change.
8. Send a request updating only `description` without `mail`; confirm the email is not deleted.
9. Add a `member` to the group via `addAttributeValue`, then verify the two previous members remain.
10. Write unit tests on `DirContextAdapter` in update mode covering no-op, single-attribute change, attribute removal, and multi-valued edits.
11. Write integration tests for ACL rejection, invalid schema, non-existent DN, TLS failure, and uncertain state after timeout.
12. Explain why `rebind` or `ctx.update()` fails the "keep unchanged attributes" contract.

### Acceptance Criteria

| Criterion | What must be proven |
| --- | --- |
| **Correct operation** | Updates entry via LDAP Modify instead of delete-and-recreate |
| **Correct fields** | Only fields requested by PATCH appear in the modification list |
| **Data preservation** | Unrequested fields remain accurate when re-read from the server |
| **Multi-valued** | Adding/removing one value does not wipe other values |
| **Security** | TLS verified, least-privilege ACLs, no secret logging |
| **Resilience** | LDAP/timeout errors are not masked as empty results or success |
| **Testing** | Includes diff unit tests and integration tests verifying actual entries |

### Self-Check Questions

**1.** Has calling `ctx.setAttributeValue("telephoneNumber", "...")` updated the LDAP server yet?

**Answer:** Not yet. That is an intended change on the adapter. You must call `ldapTemplate.modifyAttributes(ctx)` or an equivalent write API.

**2.** Why don't you need to re-call `setAttributeValue("mail", oldMail)` when only changing the phone number?

**Answer:** Because the contract does not ask to edit `mail`. Generating no modification for it is how existing data is preserved.

**3.** Should a request omitting `mail` be treated as "delete mail"?

**Answer:** No, unless the API explicitly defines that contract. Normally PATCH must distinguish **absent** from **intentional deletion**.

**4.** If `getModificationItems()` returns an empty array, does that mean the server finished updating?

**Answer:** No. Either nothing changed, or code called `ctx.update()` and cleared internal diffs. An empty array is not proof of a server write.

**5.** Why can `rebind` be dangerous for partial updates?

**Answer:** Because it has entry/binding replacement semantics; attributes not re-declared may not be preserved. `modifyAttributes` is the proper operation for partial updates.

**6.** Is `setAttributeValues("member", new String[]{newDn})` appropriate for adding one person to a group?

**Answer:** Not if the contract is strictly **add**. It represents the entire new set and risks removing existing members. Use `addAttributeValue("member", memberDn)` with an appropriate DN type.

**7.** If two clients edit the same attribute concurrently, does the adapter prevent lost updates automatically?

**Answer:** No. Dirty tracking computes diffs against a snapshot; it is not an atomic version-checked transaction.

**8.** Why might `removeAttributeValue("someOperationalAttribute", value)` produce no modification?

**Answer:** Because operational attributes may not be returned by default; the adapter does not see that value in its snapshot. Choose an appropriate read/update method and check server permissions.

**9.** How do `ctx.update()` and `ldapTemplate.modifyAttributes(ctx)` differ?

**Answer:** `ctx.update()` updates the adapter's internal state and discards diffs; `ldapTemplate.modifyAttributes(ctx)` sends the Modify command to the directory server.

**10.** Why aren't passing diff unit tests enough to prove a safe update implementation?

**Answer:** Unit tests do not verify schema, ACLs, TLS, server results, concurrency, or replication. Integration testing and entry reconciliation are required.

## Summary

To **keep unchanged attributes intact during updates**, start with the business contract: modify only requested fields and distinguish **keep**, **replace**, and **delete**. In Spring LDAP, the typical pattern is:

```java
DirContextOperations ctx = ldapTemplate.lookupContext(dn);
ctx.setAttributeValue("telephoneNumber", newPhone);
ldapTemplate.modifyAttributes(ctx);
```

`DirContextAdapter` in update mode computes `ModificationItem[]` from the old snapshot so unrelated attributes do not have to be rewritten. However, this feature **does not guarantee** a complete snapshot, does not solve lost updates, does not replace ACL/TLS/schema checks, and cannot mutate server state directly via `ctx.update()`. For multi-valued attributes, operational attributes, or snapshot-independent edits, pick the right API and test against a real directory.

### References

- **Spring LDAP Reference — Simplifying Attribute Access and Manipulation with DirContextAdapter**: https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html.
- **Spring LDAP Javadoc — DirContextAdapter**: https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextAdapter.html.
- **Spring LDAP Javadoc — DirContextOperations**: https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextOperations.html.
- **Spring LDAP Javadoc — LdapOperations / LdapTemplate**: https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html.
- **Spring LDAP FAQ — Operational Attributes**: https://docs.spring.io/spring-ldap/reference/faq.html.
- **Java SE JNDI API**: `javax.naming.directory.ModificationItem`, `DirContext`, `BasicAttribute`, `Attributes`.
- **RFC 4511 — LDAP: The Protocol**: Modify operation, results, and error codes.
- **RFC 4512 — LDAP: Directory Information Models**: attribute types, object classes, schema.
- **RFC 4514 — String Representation of Distinguished Names**: DN/RDN and escaping.
- **RFC 4515 — String Representation of Search Filters**: escaping filter values when searching for a DN by attribute.
