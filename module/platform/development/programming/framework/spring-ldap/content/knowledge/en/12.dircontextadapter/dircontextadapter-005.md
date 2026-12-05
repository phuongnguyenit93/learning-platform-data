# addAttributeValue, removeAttributeValue, and replaceAttributeValue

When updating an entry via **Spring LDAP**, you often need to change **multi-valued** attributes: adding a member to `member`, removing a `mail` address, updating a `telephoneNumber` list, or replacing all values of an attribute. With JNDI's `modifyAttributes` alone, developers must construct the corresponding `ModificationItem` objects manually. **`DirContextAdapter`** simplifies this: it records the entry's state when read and computes the modifications to send to the LDAP server.

This lesson belongs to the **DirContextAdapter** chapter of the **SPRING_LDAP** module. Learners will use `LdapTemplate`, `ContextSource`, and `DirContextOperations` to practice updating directory data while considering schema, filters, DNs, access permissions, TLS, errors, and testing.

> **API Name Clarification:** Per the current Spring LDAP JavaDoc, `DirContextAdapter` provides `addAttributeValue(...)`, `removeAttributeValue(...)`, `setAttributeValue(...)`, and `setAttributeValues(...)`—it **does not have a `replaceAttributeValue(...)` method**. The phrase `replaceAttributeValue` in the lesson title refers to *the business task of replacing an attribute value*; this lesson shows the actual APIs used to achieve that goal. Do not write `ctx.replaceAttributeValue(...)` because that code will not compile against the official API.

**After this lesson, you will be able to:**

- Distinguish adding **one value**, removing **one value**, replacing **one value**, and replacing the **entire attribute**.
- Correctly use `addAttributeValue`, `removeAttributeValue`, `setAttributeValue`, and `setAttributeValues`.
- Understand `DirContextAdapter` in **update mode** and the meaning of `getModificationItems()`.
- Update an entry using `ldapTemplate.lookupContext(dn)` followed by `ldapTemplate.modifyAttributes(ctx)`.
- Compare DN values using `javax.naming.Name` rather than raw string comparison.
- Handle duplicates, schemas, hidden operational attributes, incomplete results, and connection drops during write operations.
- Write unit tests for pending changes and integration tests to verify that the server applies the modifications.

## 1. Why Must Multi-Valued Attribute Management Be Handled Carefully?

Consider a group entry:

```ldif
dn: cn=Engineering,ou=Groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: Engineering
member: uid=an,ou=People,dc=example,dc=org
member: uid=binh,ou=People,dc=example,dc=org
member: uid=chi,ou=People,dc=example,dc=org
```

`member` has **three values**, each being the DN of a member entry. Suppose we need to:

1. Add `uid=dung,...` while keeping An, Binh, and Chi.
2. Remove only `uid=binh,...`, without deleting the whole group.
3. Replace `uid=chi,...` with `uid=lan,...`, keeping the other values.

These are three operations with **different semantics**. If you use `setAttributeValues` and pass only one new value, you can **lose all remaining members**.

### 1.1. Distinguishing Entry, Attribute, and Attribute Value

```text
Entry (DN: cn=Engineering,ou=Groups,dc=example,dc=org)
│
├── cn
│   └── "Engineering"
│
├── objectClass
│   ├── "top"
│   └── "groupOfNames"
│
└── member
    ├── "uid=an,ou=People,dc=example,dc=org"
    ├── "uid=binh,ou=People,dc=example,dc=org"
    └── "uid=chi,ou=People,dc=example,dc=org"
```

- **Entry** is a record with a DN in the Directory Information Tree.
- **Attribute** is an attribute type, such as `member`.
- **Attribute value** is a specific value within that attribute, such as An's DN.
- **Schema** determines which attributes are valid, their syntax and matching rules, and whether they can hold multiple values or must be single-valued.

In LDAP, values of a multi-valued attribute generally have **no business-meaningful ordering**. Do not treat `member[0]` as the group owner or the first `mail` address as the primary email unless the schema/application explicitly defines it that way.

## 2. The Four Operations That Actually Exist in `DirContextAdapter`

To handle add/remove/replace requirements, start with this comparison table:

| Official API | Intent | Impact on other values |
| --- | --- | --- |
| `addAttributeValue("member", newDn)` | Add **one value** | Keeps existing values |
| `removeAttributeValue("member", oldDn)` | Remove **one specific value** | Keeps unselected values |
| `setAttributeValue("description", text)` | Set **one value** for the attribute | Other values of the same attribute are not preserved when setting a single value |
| `setAttributeValues("mail", values)` | Reset the **entire set of values** | The new set replaces the represented value set |
| `removeAttributeValue(...)` + `addAttributeValue(...)` | Replace **one element** in a multi-valued attribute | Aims to preserve unrelated elements |
| `ModificationItem(REPLACE_ATTRIBUTE, ...)` | Send an explicit LDAP **REPLACE** | Replaces **all values** of the attribute in that request |

There is **no** `DirContextAdapter.replaceAttributeValue(String, Object, Object)`. When you encounter this name in internal docs or exercises, do not guess its signature; determine whether the goal is to **replace one element** or **replace the entire attribute**, and pick the corresponding API.

### 2.1. Example on an Email Set

Initially:

```text
mail = { an@example.org, an.work@example.net }
```

| Goal | Call | Desired value set |
| --- | --- | --- |
| Add a secondary email | `addAttributeValue("mail", "an.hr@example.org")` | Three addresses |
| Remove work email | `removeAttributeValue("mail", "an.work@example.net")` | Only the other email remains |
| Replace only the work email | Remove old email then add new email | Other emails remain intact |
| Keep only the new email | `setAttributeValues("mail", new String[]{"an.new@example.org"})` | Only one address |
| Switch to a single value | `setAttributeValue("mail", "an.new@example.org")` | One address |

The rule is to **determine the scope of change before calling the API**. Replacing *one element* is different from replacing *the entire attribute*.

## 3. How It Works: Snapshot and Update Mode

`DirContextAdapter` implements `DirContextOperations` and `AttributeModificationsAware`. When created by Spring LDAP's default object factory from a `lookup/search` result, it can retain the original entry state to **track changes**.

```mermaid
flowchart TD
    A[lookupContext by DN] --> B[DirContextOperations in update mode]
    B --> C[add / remove / set attribute values]
    C --> D[getModificationItems]
    D --> E{Any changes to send?}
    E -->|Yes| F[LdapTemplate.modifyAttributes ctx]
    E -->|No| G[No write needed]
    F --> H[LDAP server checks schema and ACL]
    H --> I[Re-read to verify if needed]
```

Typical workflow:

```java
DirContextOperations ctx = ldapTemplate.lookupContext(relativeDn);

// Only adjusts state inside the adapter at this point.
ctx.addAttributeValue("mail", "an.work@example.net");

// Generates ModificationItems representing the diff.
ModificationItem[] changes = ctx.getModificationItems();

// Only this call requests a write to the LDAP server.
ldapTemplate.modifyAttributes(ctx);
```

Key points:

- `addAttributeValue`, `removeAttributeValue`, and `setAttributeValues` **do not send** LDAP requests on their own.
- `getModificationItems()` returns the changes currently tracked by the adapter, intended for use in `modifyAttributes`.
- `modifyAttributes(ctx)` is what sends **LDAP Modify** for the context's DN, provided it was initialized properly.
- The server can still reject the request due to schema, write permissions, naming attributes, or other policies.

### 3.1. What Is `update mode`?

There are two ways to use the adapter:

| Case | Creation | Purpose |
| --- | --- | --- |
| **New entry** | `new DirContextAdapter(dn)` | Populate attributes, then `bind` to create the entry |
| **Existing entry** | `ldapTemplate.lookupContext(dn)` | Read the record, modify values, then `modifyAttributes` |

For an entry being **updated**, the adapter must be in **update mode** to compute diffs. `lookupContext` is the standard way to obtain a context initialized for this operation.

If you manually instantiate `DirContextAdapter` with attributes/DN and want to use it like an existing entry, check `isUpdateMode()` and call `setUpdateMode(true)` when appropriate. `LdapTemplate.modifyAttributes(ctx)` requires a properly initialized `DirContextOperations`; do not take a freshly created empty context and call modify as if it had been read from LDAP.

### 3.2. `update()` Is Not Writing to the Server

`DirContextAdapter.update()` **does not mean** `ldapTemplate.modifyAttributes(ctx)`. Per the JavaDoc, `update()` updates internal state so getters return the new values and **clears the pending modification list**.

Therefore, do not write:

```java
// WRONG: calling update() before sending modifications can lose the diff.
DirContextOperations ctx = ldapTemplate.lookupContext(dn);
ctx.addAttributeValue("mail", "new@example.org");
ctx.update();
ldapTemplate.modifyAttributes(ctx);
```

In the example above, after `update()`, `getModificationItems()` may be empty. Retrieve/use modifications **before** resetting the baseline. In a normal repository flow, simply mutate the context and call `modifyAttributes(ctx)`; when you need to inspect the final state, re-read the entry from the server.

## 4. `addAttributeValue(...)`: Adding One Value

The JavaDoc declares two overloads:

```java
void addAttributeValue(String name, Object value);
void addAttributeValue(
    String name, Object value, boolean addIfDuplicateExists);
```

- When the attribute does not yet exist in the adapter, the method can create the attribute to hold the added value.
- The two-parameter overload **avoids adding duplicate values** according to how the adapter compares values.
- The three-parameter overload controls whether to attempt adding a duplicate in the **local model**.

### 4.1. Adding a Group Member

```java
DirContextOperations ctx = ldapTemplate.lookupContext(
    "cn=Engineering,ou=Groups"
);

ctx.addAttributeValue(
    "member",
    LdapUtils.newLdapName(
        "uid=dung,ou=People,dc=example,dc=org"
    )
);

ldapTemplate.modifyAttributes(ctx);
```

This example assumes `ContextSource.base = dc=example,dc=org`. The DN of the **group entry** passed to `lookupContext` is relative, whereas the `member` value is the **full DN of the user entry** per the group schema.

Use `LdapUtils.newLdapName(...)` to represent the DN as a `Name`, enabling the adapter to compare DNs using LDAP semantics rather than raw string comparison.

### 4.2. If the Value Already Exists

Suppose the group already contains:

```text
member: uid=an,ou=People,dc=example,dc=org
```

When calling:

```java
ctx.addAttributeValue(
    "member",
    LdapUtils.newLdapName(
        "uid=an,ou=People,dc=example,dc=org"
    )
);
```

the adapter typically **creates no modification** because the value is already present in the read snapshot, according to the adapter's comparison semantics.

For the overload:

```java
ctx.addAttributeValue("mail", "an@example.org", true);
```

`true` allows adding the value even if the adapter considers it a duplicate in the local representation. **Do not assume the LDAP server will accept duplicate values**: LDAP attributes are modeled as sets of values, and the server/schema may reject `attributeOrValueExists` or enforce other constraints. Only use this overload when you understand the server's policy and have a specific reason; by default, avoid duplicates.

### 4.3. When Should You Use It?

- Adding **one DN** to a group's `member`.
- Adding **one address** to `mail` if the schema permits multi-valued attributes.
- Adding a role or classification code **when the attribute is defined as multi-valued**.

If the attribute is `SINGLE-VALUE`, adding a second value can be rejected by the server. Do not use `addAttributeValue` to "update" a single-valued field that already has a value; use `setAttributeValue` or an appropriate replace mechanism.

## 5. `removeAttributeValue(...)`: Removing a Specific Value

API signature:

```java
void removeAttributeValue(String name, Object value);
```

The method requests removing one value from the attribute represented in the adapter. When the attribute **does not exist in the adapter**, the JavaDoc confirms it performs no action.

Example removing Binh from the group:

```java
DirContextOperations ctx = ldapTemplate.lookupContext(
    "cn=Engineering,ou=Groups"
);

ctx.removeAttributeValue(
    "member",
    LdapUtils.newLdapName(
        "uid=binh,ou=People,dc=example,dc=org"
    )
);

ldapTemplate.modifyAttributes(ctx);
```

After the operation succeeds, An's and Chi's `member` values are **not marked for removal** just because Binh was removed.

### 5.1. When the Value Does Not Exist

Suppose the group does not contain Binh. Calling `removeAttributeValue("member", DN_Binh)` on a fully read adapter may produce no diff. **This is behavior of the local snapshot**, not absolute proof that the server never had that value.

Warnings:

- If the snapshot did not request all `member` values, the adapter cannot compute the diff accurately.
- If ACLs hide some values, relying on the snapshot can be wrong.
- If someone else updated the entry after you read it, the server's state differs from your snapshot.

Do not treat "empty `getModificationItems()`" as proof that all systems are in the desired business state.

### 5.2. Removing the Last Element Can Violate Schema

With standard `groupOfNames` schema, `member` is usually a **MUST** attribute. Removing the last member so that the attribute disappears can be rejected by the server as a schema violation.

For a "group that can be empty" business requirement, choose an appropriate `objectClass`/group mechanism rather than trying to break schema rules. If you need to delete the entire group, that is a **delete entry** operation, not removing every `member` value at all costs.

### 5.3. Hidden Operational Attributes

The Spring LDAP FAQ explains a special case: many operational attributes are **not returned by the server in a default lookup**. If the adapter does not see them, `removeAttributeValue` can **have no effect** because the adapter thinks the attribute is absent.

Ways to handle this:

1. **Explicitly request the operational attribute name** during lookup, if permissions and the server allow it.
2. When writing is permitted, use an explicit `ModificationItem[]` instead of relying on snapshot-based diffing.

However, many operational attributes such as `modifyTimestamp` are server-maintained and marked `NO-USER-MODIFICATION`. **Do not attempt to edit/delete system metadata** just because direct modification items can be constructed.

## 6. "replaceAttributeValue": Understanding Replacement Properly

**There is no `replaceAttributeValue(...)` method in current `DirContextAdapter`.** Two real-world needs must be distinguished.

### 6.1. Replacing All Attribute Values

To set `description` to one string:

```java
ctx.setAttributeValue(
    "description",
    "Software engineer - platform team"
);
```

To replace the **entire email set**:

```java
ctx.setAttributeValues(
    "mail",
    new String[] {
        "an@example.org",
        "an.hr@example.net"
    }
);
```

`setAttributeValue` targets a single value; `setAttributeValues` targets a set of values. When update mode is enabled, the adapter computes the necessary diff. **There is no guarantee every `setAttributeValues` call produces exactly one `REPLACE_ATTRIBUTE`**: the adapter may compute granular changes or a replacement depending on values and schema capabilities.

If an empty array or `null` is passed to `setAttributeValues`, the JavaDoc notes that the attribute is removed in the adapter model. Avoid doing this on schema-required attributes or naming attributes.

### 6.2. Replacing Exactly One Element of a Multi-Valued Attribute

Suppose:

```text
mail = { an@example.org, an.old@example.net }
```

To change `an.old@example.net` to `an.new@example.net` while **keeping `an@example.org`**:

```java
ctx.removeAttributeValue(
    "mail", "an.old@example.net"
);
ctx.addAttributeValue(
    "mail", "an.new@example.net"
);
```

This expresses the intent to replace **one value** at the adapter layer. When `getModificationItems()` is generated, it may contain remove/add operations or an equivalent computed by the adapter; **do not rely on the exact item count or ordering** without verifying your version contract and schema.

An **application-defined** helper function might be named `replaceOneValue`:

```java
import org.springframework.ldap.core.DirContextOperations;

public static void replaceOneValue(
        DirContextOperations ctx,
        String attribute,
        Object oldValue,
        Object newValue) {

    ctx.removeAttributeValue(attribute, oldValue);
    ctx.addAttributeValue(attribute, newValue);
}
```

**This is a custom utility method, not a `DirContextAdapter.replaceAttributeValue` API.** When you need to ensure the old value exists, check the snapshot before calling it; when safety under concurrent updates is needed, add appropriate server-side concurrency controls rather than checking only in Java.

### 6.3. When Explicit LDAP REPLACE Is Required

JNDI defines the constant:

```java
DirContext.REPLACE_ATTRIBUTE
```

and the `javax.naming.directory.ModificationItem` class. If you need to express **replacing the entire attribute** on the server without relying on diffing, construct an explicit item:

```java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

ModificationItem replaceDescription = new ModificationItem(
    DirContext.REPLACE_ATTRIBUTE,
    new BasicAttribute(
        "description",
        "Software engineer - platform team"
    )
);

ldapTemplate.modifyAttributes(
    "uid=an,ou=People",
    new ModificationItem[] {replaceDescription}
);
```

Here `uid=an,ou=People` is a **relative** DN when `ContextSource.base = dc=example,dc=org`. `REPLACE_ATTRIBUTE` on a multi-valued attribute **replaces the entire set** with the `BasicAttribute` payload—it does not "replace one element while keeping unlisted elements."

### 6.4. API Selection Table by Intent

| Requirement | API |
| --- | --- |
| Add one member, keep other members | `addAttributeValue("member", memberDn)` |
| Remove one member, keep other members | `removeAttributeValue("member", memberDn)` |
| Change one address among multiple emails | `removeAttributeValue` + `addAttributeValue` |
| Set a new single-valued phone number | `setAttributeValue("telephoneNumber", phone)` |
| Replace the entire email list | `setAttributeValues("mail", emailArray)` |
| Require LDAP Replace for the whole attribute | `ModificationItem(DirContext.REPLACE_ATTRIBUTE, ...)` |
| Change an entry's DN | `ldapTemplate.rename(oldDn, newDn)`, **not an attribute setter** |

## 7. Comparing DNs in `member`: Use `Name`

For group membership, `member` values are typically **DNs**. Two DN strings can represent the same name despite differing in letter case and whitespace:

```text
uid=an,ou=People,dc=example,dc=org
UID=an, OU=People, DC=example, DC=org
```

If you pass the `member` value to `addAttributeValue` as a `String`, comparison may treat the two strings as different even though they refer to the same DN. The `DirContextAdapter` JavaDoc notes that when using `javax.naming.Name`, the adapter computes modifications based on **DN equality** rather than raw String equality.

Example:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapUtils;

Name member = LdapUtils.newLdapName(
    "UID=an, OU=People, DC=example, DC=org"
);

ctx.addAttributeValue("member", member);
```

In this simple scenario, if the entry already has the same DN under JNDI/Spring LDAP's naming rules, the adapter can avoid computing a duplicate value to add.

**Note:** `Name` equality does not prove that every matching rule of a specific LDAP server behaves identically, especially with custom syntaxes, normalization, or schemas. Testing against the target server is still necessary.

### 7.1. Entry DN vs. DN as Attribute Value

Suppose:

```java
Name groupRelativeDn = LdapNameBuilder.newInstance()
    .add("ou", "Groups")
    .add("cn", "Engineering")
    .build();

Name memberFullDn = LdapNameBuilder.newInstance()
    .add("dc", "org")
    .add("dc", "example")
    .add("ou", "People")
    .add("uid", "an")
    .build();
```

- `groupRelativeDn` is used in `ldapTemplate.lookupContext(...)`, **relative to `ContextSource.base`**.
- `memberFullDn` is the **full DN value** of the member stored inside the `member` attribute.

Do not confuse the two contexts simply because both are `Name` objects. RDN/DN values must align with the system's schema and naming context.

### 7.2. Avoid Manually Fixing Special Characters

If an RDN contains a comma:

```text
cn=Doe\, Jane,ou=People,dc=example,dc=org
```

Use `LdapNameBuilder` or `LdapUtils.newLdapName` to construct the `Name`. Do not concatenate `"cn=" + input + ",ou=People..."`, as input can break DN syntax.

DN escaping (RFC 4514) is **different** from filter escaping (RFC 4515). For DN-based update operations, construct a proper `Name`; when searching for groups by `member`, use `LdapQueryBuilder` to escape filter data.

## 8. A Complete Repository Example Using `LdapTemplate`

Suppose the directory service has `ContextSource.base = dc=example,dc=org` and the bind account has permission to edit `member` on `groupOfNames` groups.

Java example:

```java
import javax.naming.Name;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class GroupMembershipRepository {

    private final LdapTemplate ldapTemplate;

    public GroupMembershipRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    private static Name groupDn(String groupName) {
        return LdapNameBuilder.newInstance()
            .add("ou", "Groups")
            .add("cn", groupName)
            .build();
    }

    private static Name memberDn(String uid) {
        return LdapNameBuilder.newInstance()
            .add("dc", "org")
            .add("dc", "example")
            .add("ou", "People")
            .add("uid", uid)
            .build();
    }

    public void addMember(String group, String uid) {
        DirContextOperations ctx =
            ldapTemplate.lookupContext(groupDn(group));

        ctx.addAttributeValue("member", memberDn(uid));
        applyIfChanged(ctx);
    }

    public void removeMember(String group, String uid) {
        DirContextOperations ctx =
            ldapTemplate.lookupContext(groupDn(group));

        ctx.removeAttributeValue("member", memberDn(uid));
        applyIfChanged(ctx);
    }

    public void replaceMember(
            String group, String oldUid, String newUid) {
        DirContextOperations ctx =
            ldapTemplate.lookupContext(groupDn(group));

        ctx.removeAttributeValue("member", memberDn(oldUid));
        ctx.addAttributeValue("member", memberDn(newUid));
        applyIfChanged(ctx);
    }

    private void applyIfChanged(DirContextOperations ctx) {
        ModificationItem[] changes = ctx.getModificationItems();
        if (changes.length == 0) {
            return; // Adapter detected no diff to write.
        }
        ldapTemplate.modifyAttributes(ctx);
    }
}
```

**Illustrative assumptions:**

- `People` and `Groups` both reside under `dc=example,dc=org`.
- Members are identified by `uid`; in a real system you must use the user entry's actual DN rather than assuming every user shares the same DIT location.
- Groups use `groupOfNames` and the schema permits the chosen operations.
- `member` is fully readable under the bind account's permissions.
- `replaceMember` in this example performs **remove old then add new** without separately verifying the old value existed; when business rules require replacing **strictly** an existing member, verify the old value exists in the snapshot and handle concurrency.

### 8.1. Role of `applyIfChanged`

`getModificationItems()` shows whether the adapter produced any modification requests. When empty, the example avoids sending an unnecessary network request.

**However, "no diff" does not prove the server is in the desired business state in every situation**: the context may not have read all attributes, the snapshot may be stale, or the server may have received concurrent updates. For sensitive authorization operations, design proper verification and auditing.

### 8.2. When `ContextSource.base` Differs from User Organization

If users are stored under nested OUs or another suffix, a hardcoded `memberDn(uid)` pointing to `ou=People` will be wrong. Look up the actual DN from a trusted identity source and wrap it in a `Name`. Never allow request input to arbitrarily dictate the member DN or group DN being edited.

### 8.3. Write Operations Are Not LDAP Filters

`addAttributeValue("member", memberDn)` is not a search filter. It describes a change on an entry already identified by DN. If you need to locate the group first, build a safe filter with `LdapQueryBuilder`; do not manually concatenate `(member=... )` from input.

## 9. `LdapClient` Can Use the Same Modification Array

`DirContextAdapter` is not tightly coupled to `LdapTemplate`. Newer Spring LDAP documentation also illustrates the flow:

```java
// ldapClient and dn are already configured.
DirContextOperations ctx = ldapClient.search()
    .name(dn)
    .single();

ctx.addAttributeValue("mail", "an.work@example.net");

ldapClient.modify(dn)
    .attributes(ctx.getModificationItems())
    .execute();
```

The meaning is equivalent: load the entry into an adapter in update mode, edit attributes, obtain `ModificationItem[]`, and send to the server.

Depending on the Spring LDAP version, `LdapClient`'s fluent API may vary slightly. Choose `LdapTemplate.modifyAttributes(ctx)` when you want a concise flow directly with an existing adapter.

**Do not call `ldapClient.modify(dn).attributes(...)` with an empty array unless the use case requires it**; you can check `getModificationItems().length > 0` as in the `LdapTemplate` example.

## 10. Differences Between Local Diff and LDAP Modify

Spring LDAP's adapter computes diffs **in memory**, whereas the LDAP server evaluates the request against its schema and live state upon receipt.

| Layer | What it does | Limitations |
| --- | --- | --- |
| `DirContextAdapter` | Stores read data and requested changes | May only see attributes returned by projection/ACL |
| `getModificationItems()` | Produces `ModificationItem[]` from local state | Does not guarantee server acceptance |
| `LdapTemplate.modifyAttributes` | Sends LDAP Modify command for target DN | Subject to network, permission, and schema errors |
| LDAP server | Applies modifications per schema/matching/ACL | Subject to concurrent updates or replication lag |

### 10.1. Three Types of `ModificationItem`

In JNDI, `DirContext` defines:

```java
DirContext.ADD_ATTRIBUTE
DirContext.REMOVE_ATTRIBUTE
DirContext.REPLACE_ATTRIBUTE
```

Example of direct operation items:

```java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

ModificationItem add = new ModificationItem(
    DirContext.ADD_ATTRIBUTE,
    new BasicAttribute("mail", "an.work@example.net")
);

ModificationItem remove = new ModificationItem(
    DirContext.REMOVE_ATTRIBUTE,
    new BasicAttribute("mail", "an.old@example.net")
);

ModificationItem replaceAll = new ModificationItem(
    DirContext.REPLACE_ATTRIBUTE,
    new BasicAttribute("mail", "an.new@example.net")
);
```

`ADD_ATTRIBUTE` on a multi-valued attribute adds a value; `REMOVE_ATTRIBUTE` specifying a concrete value removes that value; `REPLACE_ATTRIBUTE` replaces **with the sent value set**, rather than "find old string and replace in place."

Combining items must obey the schema. When exact server-side operations are required, you can use `ldapTemplate.modifyAttributes(dn, new ModificationItem[]{...})`.

### 10.2. Does the Adapter Always Generate ADD and REMOVE?

**Do not assume so.** `DirContextAdapter` may optimize changes, group by attribute, or emit `REPLACE` under specific conditions; Spring LDAP versions may differ in those choices.

For example, when updating `mail` from `{a,b}` to `{a,c}`, you are requesting the **final state**. Do not write tests asserting exact `ModificationItem` counts or ordering unless guaranteed by contract. Better yet, test that:

1. The final data is correct.
2. Unrelated values are preserved.
3. The server succeeds in accordance with schema and ACLs.
4. Requests do not write unnecessarily or fail when there are no changes.

### 10.3. Attributes Without an Equality Matching Rule

Some attribute types may not declare an equality matching rule. Requesting **removal of a single value** may not be supported by the server. Spring LDAP 4.2 documentation describes `DirContextAdapter#setMayRemoveByValue` to force full-attribute REPLACE calculation for special attributes when needed, if your version provides this API.

Do not assume `setMayRemoveByValue` exists in every Spring LDAP version; check the JavaDoc and your project dependencies. In older versions, you may need to build an explicit `ModificationItem(REPLACE_ATTRIBUTE, ...)` per the schema.

## 11. New Entries vs. Updating Existing Entries

An entry that does not yet exist needs **`bind`** with all schema-required attributes. Do not call `modifyAttributes` as though it already lived on the server.

Example creating a new group:

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance()
    .add("ou", "Groups")
    .add("cn", "Platform")
    .build();

DirContextAdapter ctx = new DirContextAdapter(dn);

ctx.setAttributeValues(
    "objectClass",
    new String[] {"top", "groupOfNames"}
);
ctx.setAttributeValue("cn", "Platform");
ctx.addAttributeValue(
    "member",
    LdapUtils.newLdapName(
        "uid=an,ou=People,dc=example,dc=org"
    )
);

// Create entry with the chosen DN.
ldapTemplate.bind(ctx);
```

This is a **creation** operation, not an update: a `groupOfNames` entry requires `cn` and `member` under standard schemas.

Conversely, when the group already exists:

```java
DirContextOperations ctx =
    ldapTemplate.lookupContext("cn=Platform,ou=Groups");

ctx.addAttributeValue("member", memberDn);
ldapTemplate.modifyAttributes(ctx);
```

Distinguishing `bind` from `modifyAttributes` is fundamental to avoiding writing the wrong entry or losing data during updates.

## 12. Controlling Concurrent Updates

A classic risk with the **read → modify locally → write** flow is someone else's change occurring after you read the snapshot.

```text
T1: App A reads member = {An, Binh}
T2: App B adds Chi → member = {An, Binh, Chi}
T3: App A setAttributeValues(member, {An, Dung})
T4: App A writes REPLACE or an inappropriate diff
```

If App A **replaces the entire attribute**, Chi can be lost from the list even though App A never intended to remove Chi.

Design recommendations:

- When adding/removing a single value, prefer **value-level** operations if the schema and server support them.
- When replacing the whole value set, account for the risk of **lost updates**.
- For workflows requiring strict concurrency, use **assertion controls / version tokens** if the LDAP server supports them and the application controls them.
- Do not treat reading `modifyTimestamp` and comparing on the client as an atomic server-side transaction.
- When a write loses its network response, the outcome may be **indeterminate** (the server may have already applied it); do not blindly retry.

In particular, `member` edits are **potential access-permission changes**. Ensure proper auditing, authorization, and concurrency testing.

## 13. Common Errors and How to Handle Them

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `replaceAttributeValue(...)` says "Cannot resolve method" | This API does not exist in `DirContextAdapter` | Use `setAttributeValue`, `setAttributeValues`, or remove + add |
| `removeAttributeValue` creates no modification | Attribute absent in snapshot, value mismatch, or not returned | Check projection, ACLs, and DN equality |
| Adding a value causes server duplicate error | Duplicate value under server's matching rule | Use `Name` for DNs; avoid the allow-duplicate overload |
| Adding to single-valued attribute is rejected | `SINGLE-VALUE` schema | Use appropriate set/REPLACE |
| Removing last member fails | `member` may be MUST in `groupOfNames` | Inspect group's `objectClass`/schema |
| `modifyAttributes(ctx)` fails state check | Context lacks valid DN or is not in update mode | Use `lookupContext` for existing entries |
| `getModificationItems()` empty after `update()` | `update()` reset internal diff | Do not call it before sending modifications |
| `setAttributeValues` wipes other values | Replaced the **entire set**, not one element | Use individual add/remove or verify full new set |
| Entry/attribute lacks edit permission | Bind account ACL/role insufficient | Verify permissions on DN and attribute |
| Receiving `SchemaViolationException` | `objectClass`/MUST/syntax or DN constraint violated | Inspect schema and payload |
| Unknown whether operation ran after disconnect | Network dropped after server may have applied it | Read/reconcile state; do not blindly retry |
| Group still holds old member DN after user rename | Referential integrity not guaranteed on all servers | Check reference-DN update mechanism |

**Do not convert every exception into an empty list or "not found."** In Spring LDAP, JNDI errors are translated into runtime exceptions under `org.springframework.ldap`. Connection failures, insufficient permissions, schema violations, and duplicate values each carry distinct meanings.

## 14. Unit Testing `DirContextAdapter`

Mappers and local diff operations can be tested **without an LDAP server** using `BasicAttributes` and `DirContextAdapter`.

### 14.1. Building the Base Entry

JUnit 5 example for Java 17+:

```java
import static org.junit.jupiter.api.Assertions.*;

import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.ModificationItem;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.support.LdapUtils;

class DirContextAdapterDiffTest {

    private DirContextAdapter existingGroup() {
        Attributes attrs = new BasicAttributes(true);

        attrs.put("cn", "Engineering");
        BasicAttribute members = new BasicAttribute("member");
        members.add("uid=an,ou=People,dc=example,dc=org");
        members.add("uid=binh,ou=People,dc=example,dc=org");
        attrs.put(members);

        DirContextAdapter ctx = new DirContextAdapter(
            attrs,
            LdapUtils.newLdapName("cn=Engineering,ou=Groups")
        );
        ctx.setUpdateMode(true);
        return ctx;
    }

    @Test
    void addingNewMemberCreatesPendingModification() {
        DirContextAdapter ctx = existingGroup();

        ctx.addAttributeValue(
            "member",
            LdapUtils.newLdapName(
                "uid=chi,ou=People,dc=example,dc=org"
            )
        );

        ModificationItem[] changes = ctx.getModificationItems();
        assertTrue(changes.length > 0);
    }

    @Test
    void addingSameDnWithDifferentLetterCaseCanBeNoOp() {
        DirContextAdapter ctx = existingGroup();

        ctx.addAttributeValue(
            "member",
            LdapUtils.newLdapName(
                "UID=an, OU=People, DC=example, DC=org"
            )
        );

        assertEquals(0, ctx.getModificationItems().length);
    }

    @Test
    void removingMissingMemberIsNoOpInSnapshot() {
        DirContextAdapter ctx = existingGroup();

        ctx.removeAttributeValue(
            "member",
            LdapUtils.newLdapName(
                "uid=not-here,ou=People,dc=example,dc=org"
            )
        );

        assertEquals(0, ctx.getModificationItems().length);
    }
}
```

The example tests the **diff computed by the adapter in memory**. It does not verify that a real server accepts the change: testing ACLs, schemas, matching rules, and replication requires running integration tests.

### 14.2. Additional Tests Worth Writing

| Case | What to verify |
| --- | --- |
| Add a new member | Modification generated and after write the server contains the new value |
| Add existing member using `Name` | Does not create unwanted duplicates |
| Remove a member | Other values remain |
| Remove unreadable attribute | Do not falsely assume the operation succeeded |
| Replace one email out of two | The remaining email is preserved |
| `setAttributeValues` on whole set | New set is exact and test reflects replace-all semantics |
| `update()` before writing | Understand diff reset; avoid misusing in repositories |
| Add to `SINGLE-VALUE` | Server rejects properly per schema |
| Remove last `member` of `groupOfNames` | Server enforces MUST constraint |
| DN containing escaped comma | `Name` constructs and compares accurately |
| Write during network drop | Does not auto-retry indefinitely |
| User lacks group edit permission | Fails safely without privilege escalation |

**Do not depend on value order** for `member` or `mail` in test assertions. You can compare sets if the schema ensures uniqueness, while verifying actual server state after the operation.

## 15. Safety Rules When Updating LDAP

Operations in this lesson can alter **group membership and access permissions**. Therefore:

1. **TLS:** use LDAPS or StartTLS with certificate/hostname verification; never send credentials over unprotected connections.
2. **Least privilege:** service accounts should only be permitted to edit attributes/groups required by business logic.
3. **Validate input:** never let a request arbitrarily choose group DNs or member DNs outside the approved business scope.
4. **Use `Name` in the right context:** the DN of the target entry may be relative to `ContextSource.base`; DNs used as `member` values are usually full DNs.
5. **Do not manually edit operational metadata:** `modifyTimestamp` and `entryUUID` usually disallow user modification and follow separate rules.
6. **Do not log sensitive data:** employee DNs, emails, permission groups, filters, and credentials require strict logging policies.
7. **Watch concurrency:** replacing the entire attribute can erase values another caller just added.
8. **Audit:** record who requested permission changes, which group, and before/after values per security policy.
9. **Preserve accurate error reporting:** avoid assuming a network error means the write did not execute.
10. **Test close to production:** embedded LDAP servers may differ from real servers in schema, ACLs, and feature support.

## 16. Hands-on Exercises

Assume `ContextSource.base = dc=example,dc=org`. A group:

```text
cn=Engineering,ou=Groups,dc=example,dc=org
member = {
  uid=an,ou=People,dc=example,dc=org,
  uid=binh,ou=People,dc=example,dc=org,
  uid=chi,ou=People,dc=example,dc=org
}
```

**Exercise 1.** To add Dung to the group while keeping the three current members, which method should you call?

**Exercise 2.** To remove only Binh from the group, should you use `removeAttributeValue` or `setAttributeValues` with an array containing only An?

**Exercise 3.** Can you write `ctx.replaceAttributeValue("member", oldDn, newDn)` with current official `DirContextAdapter`? Explain how to replace one element.

**Exercise 4.** When you want to replace the **entire `mail` set** with two new addresses, which method should you use?

**Exercise 5.** Why might `ctx.addAttributeValue("member", newDnAsString)` handle duplicates differently from using `Name`?

**Exercise 6.** `ctx.removeAttributeValue("modifyTimestamp", oldTimestamp)` produces no diff. Can you conclude the server lacks `modifyTimestamp`?

**Exercise 7.** `getModificationItems()` is empty after the learner calls `ctx.update()`. What is the cause? What is the right call order with `modifyAttributes`?

**Exercise 8.** To replace `description` with a single value on the server using an explicit LDAP `REPLACE_ATTRIBUTE`, which classes/constants are needed?

**Exercise 9.** A `groupOfNames` group has only one `member` left. What error can removing the last value cause, and why?

**Exercise 10.** The client receives `CommunicationException` after sending an add-member command. Can you immediately retry and be certain it won't cause duplicate effects?

**Exercise 11.** If an attribute's schema has no equality matching rule, why might per-value deletion be unsuitable? Name an alternative.

**Exercise 12.** What is the difference between `ldapTemplate.bind(new DirContextAdapter(dn))` and `ldapTemplate.modifyAttributes(ldapTemplate.lookupContext(dn))`?

### Suggested Answers

1. `ctx.addAttributeValue("member", memberDn)` followed by `ldapTemplate.modifyAttributes(ctx)`.
2. `removeAttributeValue("member", dnBinh)`, because you need to remove **one value**, not replace the entire member set.
3. **No**. Use `removeAttributeValue(oldDn)` then `addAttributeValue(newDn)`, or rebuild the entire set with `setAttributeValues` if business logic intends replace-all.
4. `setAttributeValues("mail", new String[]{...})`.
5. `String` equality differs from **DN equality**; `Name` helps the adapter recognize equivalent DNs under LDAP name syntax.
6. **No**. The attribute might not have been requested during lookup, may be hidden by ACLs, or may be server-managed metadata. Do not directly edit operational attributes if the schema disallows it.
7. `update()` resets pending modifications in the adapter. You must mutate the context, obtain the diff, and call `ldapTemplate.modifyAttributes(ctx)` **before resetting the baseline**.
8. `ModificationItem`, `BasicAttribute`, and `DirContext.REPLACE_ATTRIBUTE`; pass the item array to `ldapTemplate.modifyAttributes(dn, items)`.
9. `member` is typically a **MUST** attribute of `groupOfNames`; causing it to disappear can violate the schema.
10. **Not necessarily**. The server may have added the value and the response was lost. Reconcile state and manage retries/idempotency carefully.
11. The server may not support deleting a specific value. You can use `REPLACE_ATTRIBUTE` for the entire set if allowed by schema, or a Spring LDAP diff-control API supported by your version.
12. `bind` creates a new entry at the chosen DN; `lookupContext` followed by `modifyAttributes` updates an existing entry from a snapshot/adapter in update mode.

## 17. Key Takeaways

- **`DirContextAdapter` provides `addAttributeValue`, `removeAttributeValue`, `setAttributeValue`, and `setAttributeValues`; `replaceAttributeValue` does not exist in current JavaDocs.**
- **Add** appends one value; **remove** deletes one value; **single/multi-value set** defines the desired attribute state; explicit **`REPLACE_ATTRIBUTE`** replaces the entire set with the sent payload.
- `lookupContext` reads an entry in update mode; `getModificationItems()` generates pending modifications; `modifyAttributes` requests the server to write. `update()` is not an LDAP write command.
- For `member` holding DNs, use `javax.naming.Name` and DN equality; do not use string equality or concatenate unescaped DNs.
- Schema, ACLs, operational attributes, cardinality, concurrency, and connection state can all affect the outcome.
- In authorization workflows, verify impact and audit changes. Neither treat a sent operation with a lost response as a guaranteed failure, nor retry blindly without limits.

### References

- [Spring LDAP — DirContextAdapter JavaDoc](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextAdapter.html): add/remove/set APIs, update mode, `Name` equality, `getModificationItems`, and `update()`.
- [Spring LDAP — LdapDataEntry API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/LdapDataEntry.html): attribute manipulation contract.
- [Spring LDAP — LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html): `lookupContext`, `modifyAttributes(DirContextOperations)`, and `bind`.
- [Spring LDAP — Simplifying Attribute Access and Manipulation with DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html): lookup/update flow, multi-valued attributes, and DN comparison.
- [Spring LDAP — FAQ: Operational Attributes](https://docs.spring.io/spring-ldap/reference/faq.html): why `removeAttributeValue` may fail to detect unreturned attributes.
- [Spring LDAP 4.2 — Customizing DirContextAdapter Modifications](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html): `setMayRemoveByValue` and attributes without equality rules in supported versions.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): LDAP Modify, ADD/DELETE/REPLACE, and result codes.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html): schema, attribute types, single/multi-value, and matching rules.
- [RFC 4514 — LDAP DN String Representation](https://www.rfc-editor.org/rfc/rfc4514.html): DN representation and characters needing escaping.
- [RFC 4515 — LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515.html): filter escaping when searching entries before updating.
