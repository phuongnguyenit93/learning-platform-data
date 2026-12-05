# Using `DirContextAdapter` to Determine Attribute Changes

## 1. The Problem: Updating a Few Fields Without Rewriting the Whole Entry

In the **SPRING_DATA_LDAP** module, we interact with the directory through **Spring Data LDAP** (repositories, Object-Directory Mapping) and **Spring LDAP** (`LdapTemplate`, `DirContextOperations`). Each entry resides at a **DN** (*distinguished name*) and holds attributes governed by `objectClass` and schema. When updating a user, an application often only wants to change an email, add a phone number, or remove a description value—**not** accidentally alter other attributes.

Suppose the entry is:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
telephoneNumber: +84 28 5555 0101
telephoneNumber: +84 90 1111 2222
description: Technical staff
```

One screen only allows editing `mail` and adding a phone number. If the service reconstructs the entire entry from an incomplete DTO or uses `REPLACE_ATTRIBUTE` for the whole phone number set, it can wipe out existing data.

**`DirContextAdapter`** solves the case of updating an entry you have read: it preserves the **initial attribute state**, allows setters/add/remove methods to mutate state **in memory**, and then produces a `ModificationItem[]` list describing the delta to send to the LDAP server. `LdapTemplate.modifyAttributes(DirContextOperations)` can use that list directly to execute an LDAP **ModifyRequest**.

### Objectives

After this lesson, you will be able to:

1. Explain the roles of `DirContextAdapter`, `DirContextOperations`, and `AttributeModificationsAware`.
2. Distinguish **initial state**, **in-memory Java state**, and **server-persisted state**.
3. Use `lookupContext`, `setAttributeValue`, `setAttributeValues`, `addAttributeValue`, and `removeAttributeValue` for their intended purposes.
4. Inspect `getModificationItems()`/`getNamesOfModifiedAttributes()` without leaking sensitive data.
5. Call `modifyAttributes(context)` **once** to persist detected changes, or explicitly build `ModificationItem[]` when needed.
6. Handle multi-valued attributes, nulls, schemas, write permissions, hidden attributes, race conditions, and safe retries.
7. Write integration tests against a real LDAP directory to prove only the intended fields change.

## 2. Change Detection Mechanism: From Snapshot to `ModificationItem`

`DirContextAdapter` belongs to `org.springframework.ldap.core`. According to the Spring LDAP documentation, when in **update mode**, it tracks changes against the attributes initialized from an LDAP lookup/search result and exposes `getModificationItems()`.

```text
LDAP server
  uid=linh,ou=people,dc=example,dc=org
  mail = linh@example.org
  telephoneNumber = {A, B}
           |
           | ldapTemplate.lookupContext(dn)
           v
DirContextAdapter / DirContextOperations
  original state : mail=old, phone={A,B}
  current state  : mail=old, phone={A,B}
           |
           | setAttributeValue("mail", "new")
           | addAttributeValue("telephoneNumber", "C")
           v
DirContextAdapter (JAVA ONLY)
  original state : mail=old, phone={A,B}
  current state  : mail=new, phone={A,B,C}
           |
           | getModificationItems()
           v
ModificationItem[] (delta to write)
           |
           | ldapTemplate.modifyAttributes(context)
           v
LDAP server: single Modify request to target DN
```

Three important points:

- **Getters/setters do not send a Modify request.** Reading a context and changing a field only mutates the Java object until a write method is called.
- **`getModificationItems()` also does not write.** It produces the descriptor of modifications currently tracked by the adapter.
- **Only `modifyAttributes(context)` asks the server to update.** The server may still reject it due to ACLs, schema, concurrent changes, or connection errors.

This is a form of **dirty tracking** at the LDAP layer, **not** Hibernate/JPA's persistence context and `flush()`. Never assume Spring Data LDAP has a session cache or multi-operation ACID transactions like a relational ORM.

### 2.1. Why can a delta be produced instead of the full entry?

`DirContextAdapter` can distinguish:

| Original State | Code Call | Final Intent |
| --- | --- | --- |
| `mail=old@example.org` | `setAttributeValue("mail","new@example.org")` | Replace email value. |
| No `description` | `setAttributeValue("description","Verified")` | Add attribute. |
| `telephoneNumber={A,B}` | `addAttributeValue("telephoneNumber","C")` | Add one value, keep A/B. |
| `telephoneNumber={A,B,C}` | `removeAttributeValue("telephoneNumber","B")` | Remove value B, keep A/C. |
| `description=A` | Set to attribute-absent state | Remove attribute if schema allows. |
| `cn=...` | Untouched | Do not include `cn` in modifications. |

This table shows **intent and final state**, not a guarantee that each row always turns into exactly **one** fixed JNDI code. The adapter computes the delta from the baseline, value sets, equality comparison, and library configuration; when you need to know the exact request, inspect the actual `ModificationItem[]`.

## 3. Related Interfaces and Classes

| Component | Package / Location | Purpose |
| --- | --- | --- |
| `DirContextAdapter` | `org.springframework.ldap.core` | Implementation of `DirContextOperations`; supports reading/editing attributes and computing deltas. |
| `DirContextOperations` | `org.springframework.ldap.core` | Entry manipulation interface with DN and attribute access/modification methods. |
| `AttributeModificationsAware` | `org.springframework.ldap.core` | Contract providing `getModificationItems()` for objects capable of reporting modifications. |
| `LdapDataEntry` | `org.springframework.ldap.core` or API-published package | Common operations: get/set/add/remove attribute values. |
| `LdapTemplate` | `org.springframework.ldap.core` | `lookupContext(Name)`, `modifyAttributes(DirContextOperations)` or `modifyAttributes(Name, ModificationItem[])`. |
| `ModificationItem` | `javax.naming.directory` | Each item pairs an operation code and an `Attribute` for LDAP Modify. |
| `BasicAttribute` | `javax.naming.directory` | Wraps an attribute name and one or more values. |
| `LdapNameBuilder` | `org.springframework.ldap.support` | Builds DNs from RDNs without unsafe string concatenation. |

`DirContextAdapter` does not replace JNDI exception types or server-side ACLs. Nor does it alter an attribute's `SINGLE-VALUE` definition in the LDAP schema.

### 3.1. Reading from the server puts the adapter into update mode

Typical flow:

```java
Name dn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "linh")
    .build();

DirContextOperations context = ldapTemplate.lookupContext(dn);
context.setAttributeValue("mail", "linh.new@example.org");
ldapTemplate.modifyAttributes(context);
```

With Spring LDAP's default object factory, `lookupContext` returns a `DirContextOperations` backed by `DirContextAdapter`. The adapter has received the **DN** and attribute state from the lookup, so it has the baseline needed to compute a delta.

If you manually instantiate `new DirContextAdapter(...)`, **do not assume** it is already in update mode or holds a snapshot of an existing entry. An adapter not properly initialized with DN/state/mode cannot substitute for looking up the entry before updating. Keep the distinction clear:

- **Create a new entry:** construct a new adapter, populate full `objectClass`/attributes, then call `bind`.
- **Modify an existing entry:** call `lookupContext` first, change only the required fields, then call `modifyAttributes`.

### 3.2. DN is the entry's name, not an arbitrary data field

In the example, Spring Boot configures `base=dc=example,dc=org`; thus the DN passed to `LdapTemplate` is `uid=linh,ou=people`. `uid=linh` is an **RDN** of the entry; changing a UID may require a **Modify DN/rename** operation rather than just modifying the `uid` attribute.

Do not use dirty tracking as a way to "move an entry to another OU". A rename/move operation in LDAP has its own semantics and can affect DNs referenced by groups or external systems.

## 4. Practical Spring Boot and LDAP Configuration

Assume **Java 17**, Spring Boot with the LDAP starter, and a test directory configured with `dc=example,dc=org`. Only perform write operations on a **test** directory; never run modify/delete exercises against live production data.

Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-ldap</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Illustrative `application.yml` configuration:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

Notes:

- `ldap.example.org` is an illustrative hostname, not a real endpoint.
- `LDAP_BIND_PASSWORD` must come from the environment/secret manager, never hardcoded or committed to Git.
- **LDAPS/StartTLS** with server certificate validation and proper truststore configuration is required; an `ldaps` URL is only effective when TLS verification succeeds.
- The bind account should only have read/write permissions on the attributes, OUs, and entries the application genuinely needs.
- An HTTP user being allowed to call an endpoint does not mean the LDAP bind account should hold all privileges; enforce authorization at both layers.

### 4.1. Relative DN and Full DN

```text
ContextSource base:
  dc=example,dc=org

DN passed to lookupContext:
  uid=linh,ou=people

Full DN on server:
  uid=linh,ou=people,dc=example,dc=org
```

Passing the full DN into `lookupContext` when the base already includes `dc=example,dc=org` can cause **base duplication** and result in `NameNotFoundException`. Use `LdapNameBuilder` to avoid RDN/escaping mistakes.

## 5. Minimal Example: Inspecting Changes Before Writing

A clear way to learn the mechanism is **fetch entry → edit attribute → inspect delta → write → re-read**.

```java
package com.example.directory;

import javax.naming.Name;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class MailUpdateExample {
    private final LdapTemplate ldapTemplate;

    public MailUpdateExample(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void changeMail(String uid, String newMail) {
        Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

        // 1. Retrieve initial snapshot and DN from LDAP.
        DirContextOperations context = ldapTemplate.lookupContext(dn);

        // 2. Modify the Java object, NOT written to server yet.
        context.setAttributeValue("mail", newMail);

        // 3. Inspect metadata about planned modifications.
        ModificationItem[] changes = context.getModificationItems();
        for (ModificationItem change : changes) {
            System.out.println(
                "op=" + change.getModificationOp()
                + ", attribute=" + change.getAttribute().getID()
            );
        }

        // 4. Write only if there are actual changes.
        if (changes.length > 0) {
            ldapTemplate.modifyAttributes(context);
        }
    }
}
```

Explanation:

1. `lookupContext` retrieves the existing entry. Do not use `new DirContextAdapter()` to fake a snapshot before editing.
2. `setAttributeValue` updates the attribute value **in the object**.
3. `getModificationItems()` exposes the delta as `ModificationItem[]` containing the operation code and target attribute.
4. `modifyAttributes(context)` extracts the DN and delta from the context and sends **one Modify request** to the server if changes exist.

**Never log the full values inside `change.getAttribute()`**: modifications may contain emails, phone numbers, group DNs, or sensitive data. In real systems, log only allowed attribute names, operation type, request ID, and status, while controlling personal data exposure.

**Never call both write forms for the same delta:**

```java
// CORRECT: choose ONE write path.
ldapTemplate.modifyAttributes(context);

// OR (do not use together with the line above):
ldapTemplate.modifyAttributes(dn, context.getModificationItems());
```

Calling both sends duplicate operations: `ADD_ATTRIBUTE` may fail on duplicate values, `REMOVE_ATTRIBUTE` may hit already-deleted values, or you may create unnecessary race conditions.

## 6. `setAttributeValue`: Setting a Value, Not "Appending"

`setAttributeValue(String, Object)` sets the attribute's value in the context. Example:

```java
DirContextOperations context = ldapTemplate.lookupContext(userDn);

String before = context.getStringAttribute("mail");
context.setAttributeValue("mail", "linh.new@example.org");

ModificationItem[] changes = context.getModificationItems();
// Inspect op/attribute ID before deciding to write.
ldapTemplate.modifyAttributes(context);
```

For an attribute treated by the application as single-valued, this is a simple way to update it. However:

- `mail` in the directory is not guaranteed to be `SINGLE-VALUE` in every server schema; a business rule of one primary email **does not alter schema cardinality**.
- If an attribute currently has **multiple values**, calling `setAttributeValue` intends to reduce it to one value, risking loss of the other values.
- If `newMail` is invalid, the server may reject it with `invalidAttributeSyntax` or `constraintViolation`. Validate at the API/service layer before modifying.
- If another actor updates the email after lookup, your Modify may still overwrite their new value. Dirty tracking does not automatically create optimistic locking.

### 6.1. Initial state vs. current state

An assignment updates the context **immediately in Java**:

```java
DirContextOperations ctx = ldapTemplate.lookupContext(userDn);

String originalMail = ctx.getStringAttribute("mail");
ctx.setAttributeValue("mail", "new@example.org");
String localMail = ctx.getStringAttribute("mail");

// localMail is the current value in the adapter;
// that does NOT prove the server has written it.
```

If `modifyAttributes(ctx)` fails, the context still retains the intended value in memory. **Re-read LDAP with a fresh lookup** to verify server state; never treat a getter on a failed context as proof of a successful write.

### 6.2. Null, absent values, and PATCH semantics

A REST PATCH typically needs to distinguish three cases:

| HTTP Request | Intent | Handling |
| --- | --- | --- |
| `description` field omitted | Keep existing value. | Do not call the setter for this field. |
| New `description` provided | Replace description value/set per contract. | Call the corresponding setter and inspect the delta. |
| Request to clear `description` | Remove optional attribute. | Use an explicit removal operation per API and schema. |

Do not map fields **absent from JSON** to `null` and automatically call `setAttributeValue` for every field: that easily turns "unchanged" into "delete". Design a request model that tracks **which fields were sent**, or provide dedicated endpoints for deletion actions.

A required attribute under `objectClass`, such as `cn` or `sn` on `person`, cannot be deleted if doing so leaves the entry invalid. A Java setter accepting `null` does not mean the LDAP server will accept it.

## 7. `setAttributeValues` and Ordering of Multi-Valued Attributes

An LDAP attribute can hold multiple values, for example:

```ldif
telephoneNumber: +84 28 5555 0101
telephoneNumber: +84 90 1111 2222
```

If you want to **replace the entire set**:

```java
DirContextOperations context = ldapTemplate.lookupContext(userDn);

context.setAttributeValues("telephoneNumber", new String[] {
    "+84 28 5555 0101",
    "+84 90 3333 4444"
});

ModificationItem[] changes = context.getModificationItems();
ldapTemplate.modifyAttributes(context);
```

After a successful operation, the target set contains the two newly supplied values. The old number `+84 90 1111 2222` **is not retained** if omitted from the new array.

### 7.1. No default business ordering

LDAP multi-valued attributes fundamentally have set semantics and do not guarantee a stable order. If one read returns `{A, B}`, the next read may observe `{B, A}` with no semantic data change.

Spring LDAP provides an overload of `setAttributeValues` with an `orderMatters` parameter:

```java
context.setAttributeValues(
    "telephoneNumber",
    new String[] {"+84 28 5555 0101", "+84 90 1111 2222"},
    false // Mere reordering does not mean a change.
);
```

If `orderMatters=true` is enabled, the adapter treats input order as significant when computing the delta, yet **it does not turn the directory into an ordered list store**. Only use it when the schema/application has a specific contract on values and ordering, and verify against a real LDAP server.

### 7.2. Only adding one value? Do not replace everything

```text
Before: phone={A,B}

Goal: add C
  addAttributeValue(..., C)      -> {A,B,C}

Not as intended:
  setAttributeValues(..., {C})   -> {C}
                                     A/B may be lost
```

In environments where multiple services write concurrently, reading the whole set and replacing it can also overwrite a new value just added by another writer. When the requirement is only to add/remove a single value, prefer APIs expressing **value-level operations**.

## 8. `addAttributeValue` and `removeAttributeValue`

`DirContextOperations` provides:

```java
DirContextOperations context = ldapTemplate.lookupContext(userDn);

context.addAttributeValue(
    "telephoneNumber", "+84 90 3333 4444"
);

context.removeAttributeValue(
    "telephoneNumber", "+84 90 1111 2222"
);

ModificationItem[] changes = context.getModificationItems();
ldapTemplate.modifyAttributes(context);
```

Intent of this snippet:

- Keep `+84 28 5555 0101` (if currently present).
- Add `+84 90 3333 4444`.
- Remove `+84 90 1111 2222`.
- Leave other attributes such as `sn`, `cn`, and `objectClass` untouched.

**Note:** The adapter can generate separate `ADD_ATTRIBUTE`/`REMOVE_ATTRIBUTE` items for individual value changes, though the exact delta depends on baseline data and comparison logic; it is not guaranteed that every `addAttributeValue` call maps one-to-one to an item in `getModificationItems()`. Verify the generated modifications against your actual Spring LDAP version.

### 8.1. Duplicate values and equality matching rules

LDAP is not a Java `List` that accepts unlimited duplicates. The server uses the attribute's **matching rule** to decide whether two values are equivalent. Some fields are compared case-insensitively or normalized differently.

- `addAttributeValue(...)` operates on the in-memory Java state and has options for handling duplicates.
- The server remains the final authority: it may return `attributeOrValueExists` if an equivalent value already exists.
- If removing a value that the server no longer holds, you may receive `noSuchAttribute`.
- If the attribute is defined as `SINGLE-VALUE`, adding a second value may be rejected by schema rules.

Do not infer success just because the in-memory context accepted the value. Only a Modify request accepted by the server takes effect.

### 8.2. Group `member` example

Suppose the entry is:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=example,dc=org
member: uid=an,ou=people,dc=example,dc=org
```

To add Minh:

```java
Name groupDn = LdapNameBuilder.newInstance("ou=groups")
    .add("cn", "developers")
    .build();

Name fullMemberDn = LdapNameBuilder
    .newInstance("dc=example,dc=org")
    .add("ou", "people")
    .add("uid", "minh")
    .build();

DirContextOperations group = ldapTemplate.lookupContext(groupDn);
group.addAttributeValue("member", fullMemberDn.toString());
ldapTemplate.modifyAttributes(group);
```

`groupDn` is the DN relative to `ContextSource.base`, while `member` holds **full DNs**. `LdapNameBuilder` constructs DNs with proper escaping when UID values contain commas, plus signs, or special characters.

This demonstrates **updating a single value** in a multi-valued set. Using `setAttributeValue("member", fullMemberDn.toString())` here would overwrite all existing members.

**Concurrency caution:** when you do not need to read other attributes and the goal is strictly to add one member, sending a direct `ModificationItem(ADD_ATTRIBUTE, member)` avoids the lookup-then-modify race window; see Section 11.

## 9. Inspecting `getModificationItems` and Modified Attribute Names

Two noteworthy APIs:

- `getModificationItems()`: returns the `ModificationItem[]` describing planned changes.
- `getNamesOfModifiedAttributes()`: on `DirContextAdapter`, returns the names of attributes detected as modified.

Example printing only metadata for testing:

```java
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.DirContextOperations;

DirContextOperations context = ldapTemplate.lookupContext(userDn);
context.setAttributeValue("mail", "new@example.org");
context.addAttributeValue("telephoneNumber", "+84 90 3333 4444");

ModificationItem[] items = context.getModificationItems();
for (ModificationItem item : items) {
    String action = switch (item.getModificationOp()) {
        case DirContext.ADD_ATTRIBUTE -> "ADD";
        case DirContext.REPLACE_ATTRIBUTE -> "REPLACE";
        case DirContext.REMOVE_ATTRIBUTE -> "REMOVE";
        default -> "UNKNOWN";
    };
    System.out.printf("%s %s%n", action, item.getAttribute().getID());
}

if (context instanceof DirContextAdapter adapter) {
    String[] names = adapter.getNamesOfModifiedAttributes();
    // Only use names for data-minimized audit/metrics.
}
```

**Do not assume** `setAttributeValue` always generates `REPLACE_ATTRIBUTE` when the attribute was initially absent; in that case, the adapter may pick an equivalent modification to add the attribute. What matters is the **final business state** and a valid request, not guessing operation codes solely from setter names.

### 9.1. Verifying "no changes"

```java
DirContextOperations context = ldapTemplate.lookupContext(userDn);
ModificationItem[] baseline = context.getModificationItems();
// For a freshly looked-up and unmodified context, baseline is normally empty.

String existing = context.getStringAttribute("mail");
context.setAttributeValue("mail", existing);

ModificationItem[] afterSameValue = context.getModificationItems();
// For attributes with clear equality semantics, usually no actual
// modification is produced; test on your specific framework/schema version.
```

Do not rely blindly on delta counts when special matching rules, binary values, or unstable ordering are involved. If business logic does not require an update, compare/validate values before calling setters to avoid unnecessary modifications.

### 9.2. Do not use `getModificationItems` to confirm a successful write

```text
getModificationItems() = write plan (in-memory)
modifyAttributes(...)  = ask server to execute
new lookupContext(...) = observe persisted state
```

These are three distinct stages. If a Modify command fails due to ACLs, `getModificationItems()` still accurately describes the plan while the server remains unchanged.

## 10. Update Mode and the Adapter's `update()` Method

`DirContextAdapter` has an **update mode** state. For objects returned by default `lookupContext`, Spring LDAP infrastructure handles initialization so changes are tracked.

Several APIs can cause confusion:

| API | Meaning | Do Not Confuse With |
| --- | --- | --- |
| `setUpdateMode(true)` | Switches the adapter into change-tracking mode when manually initialized appropriately. | A command that sends data to LDAP. |
| `getModificationItems()` | Retrieves the array of changes since the baseline state. | Server-side commit. |
| `update()` on adapter | Syncs the **in-object** baseline/snapshot to the current state and clears tracked modifications. | `ldapTemplate.modifyAttributes(...)`. |
| `ldapTemplate.modifyAttributes(context)` | Sends the delta to the LDAP server. | Calling `context.update()`. |
| `ldapTemplate.bind(context)` | **Creates a new entry** from a context with DN/attributes set. | Updating an existing entry. |

**Major trap:** calling `context.update()` before `ldapTemplate.modifyAttributes(context)` **discards the pending modification list**. Per the Javadoc, `update()` synchronizes the internal snapshot with current values and makes `getModificationItems()` empty; it **does not** execute an LDAP Modify.

```java
DirContextOperations context = ldapTemplate.lookupContext(userDn);
context.setAttributeValue("mail", "new@example.org");

// DO NOT call context.update() here to "save".
// context.update();      // only resets in-memory state!

ldapTemplate.modifyAttributes(context);
```

When continuing edits across a long lifecycle, perform a **fresh lookup** after writing to obtain the current server state rather than assuming an adapter stays permanently synchronized with other writers.

### 10.1. Creating a new entry with `DirContextAdapter` vs. updating

When an entry does not exist yet, construct a new context and bind it:

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.support.LdapNameBuilder;

Name newDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "lab-user")
    .build();

DirContextAdapter fresh = new DirContextAdapter(newDn);
fresh.setAttributeValues("objectClass", new String[] {
    "top", "person", "organizationalPerson", "inetOrgPerson"
});
fresh.setAttributeValue("uid", "lab-user");
fresh.setAttributeValue("cn", "Lab User");
fresh.setAttributeValue("sn", "User");

ldapTemplate.bind(fresh); // Creates entry, not Modify.
```

Run only against a test directory with an existing OU and an account authorized to create entries. `bind` requires schema-valid DN/`objectClass`/attributes; if the DN already exists, it is rejected. Do not use `bind` instead of `modifyAttributes` to "overwrite" an entry.

## 11. Comparing Adapter vs. Manual `ModificationItem[]`

There are two common ways to update LDAP:

### 11.1. Adapter: read, mutate object, extract delta

```java
DirContextOperations ctx = ldapTemplate.lookupContext(userDn);
ctx.addAttributeValue("telephoneNumber", "+84 90 3333 4444");
ldapTemplate.modifyAttributes(ctx);
```

Advantages:

- Convenient when the service already needs to read the entry for display or computing multiple changes.
- Avoids manually constructing each `BasicAttribute` and `ModificationItem`.
- Allows inspecting names of attributes planned for modification.
- Avoids including untouched fields in the Modify request if code only calls setters for relevant fields.

In return, you must understand baseline state, nulls/absent attributes, update mode, delta calculation, and concurrency between **lookup** and **modify**.

### 11.2. `ModificationItem`: direct modification without lookup

```java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

ModificationItem addPhone = new ModificationItem(
    DirContext.ADD_ATTRIBUTE,
    new BasicAttribute("telephoneNumber", "+84 90 3333 4444")
);

ldapTemplate.modifyAttributes(
    userDn, new ModificationItem[] {addPhone}
);
```

Advantages:

- Clearly expresses "add only this value" or "remove only this value".
- No need to read the entire entry first; fewer requests and a narrower **lost update** window.
- Can be used when an operational attribute is omitted by `lookupContext` yet policy genuinely permits modifying it.

Limitations:

- The developer must choose the exact operation and value set.
- If the value already exists, ADD may return `attributeOrValueExists`.
- If the value does not exist, REMOVE may return `noSuchAttribute`.
- Still requires schema, DN, ACL, input escaping, and post-timeout reconciliation checks.

### 11.3. Decision table

| Need | Preferred | Reason |
| --- | --- | --- |
| Update a few simple fields after reading a profile | `DirContextAdapter`/`DirContextOperations` | Computes delta from the read data. |
| Add one phone number without needing old values | `ModificationItem(ADD_ATTRIBUTE, ...)` | No lookup needed; clear intent. |
| Remove one DN from a `member` set | `ModificationItem(REMOVE_ATTRIBUTE, ...)` | Lower risk of replacing the entire membership set. |
| Edit multiple fields of the same entry in one pass | Adapter + `modifyAttributes(context)` or one `ModificationItem[]` array | Can send a single LDAP ModifyRequest. |
| Replace the entire value set per API contract | `setAttributeValues` or `REPLACE_ATTRIBUTE` | Must accept losing old values outside the new set. |
| Create a new entry | `bind`/repository create | Not a dirty update of an existing entry. |
| Change DN/RDN/OU | `rename`/Modify DN (with policy) | Not a regular attribute update. |

## 12. Blind Spots When an Attribute Was Not Read

A particularly important detail about `DirContextAdapter`: **it computes deltas based on the attributes present in its initial snapshot**. Per the Spring LDAP FAQ, **operational attributes** are usually **not returned unless explicitly requested**.

If the adapter lacks an attribute in its lookup data, calling:

```java
DirContextOperations context = ldapTemplate.lookupContext(userDn);
context.removeAttributeValue("someOperationalAttribute", "value");
ldapTemplate.modifyAttributes(context);
```

may **produce no meaningful modification**, because the adapter does not know that value exists on the server. The same can happen for attributes omitted due to projections or ACLs.

### 12.1. Do not treat a missing snapshot attribute as proof the server lacks data

Suppose the server has `telephoneNumber={A,B}`, but the bind account is only allowed to read `cn`. If the adapter sees `telephoneNumber` as **absent**, it cannot compute an accurate delta against the server's actual set. This is not a bug in dirty tracking, but an **input visibility limitation**.

Causes to distinguish:

| Symptom | Possibilities | How to Check |
| --- | --- | --- |
| `getStringAttributes("telephoneNumber")==null` | Attribute absent, hidden by ACL, or lookup requested a narrow projection. | Compare permissions and projection using a sufficiently privileged test account. |
| Operational field missing | By default, servers omit operational attributes. | Request specific attribute names using supporting APIs. |
| `getModificationItems()` empty after remove | Context lacked the target value or operation produced no delta. | Inspect baseline state and ACLs; do not assume the server modified anything. |
| Lookup succeeds but Modify is rejected | Read and write permissions differ. | Check server ACLs; do not switch to admin bind as a workaround. |

### 12.2. Two approaches noted by Spring LDAP

1. **Explicitly fetch the needed attributes** using lookup/search overloads that accept an attribute list, then use a `ContextMapper` returning a valid `DirContextAdapter` or `DirContextOperations` to compute the delta.
2. **Send `ModificationItem[]` manually** when removing/adding a specific value, without needing a full snapshot, provided the account has valid permissions.

Example of the second approach:

```java
ModificationItem change = new ModificationItem(
    DirContext.REMOVE_ATTRIBUTE,
    new BasicAttribute("description", "An old note")
);
ldapTemplate.modifyAttributes(userDn, new ModificationItem[] {change});
```

Never use this example to modify server-managed operational attributes such as `createTimestamp` or `entryUUID`—even if explicitly requested, they generally forbid user modification. "Unable to read" is also **not** a valid reason to grant overly broad write permissions.

## 13. Service Layer: Writing Proper PATCH Semantics

A service should provide **dedicated methods** for permitted change types rather than forwarding raw attribute names and operation codes from HTTP requests into LDAP.

```java
package com.example.directory;

import java.util.Objects;
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryContactService {
    private final LdapTemplate ldapTemplate;

    public DirectoryContactService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean changeEmail(String uid, String email) {
        Objects.requireNonNull(uid);
        Objects.requireNonNull(email);
        // In a real app: validate email, caller permissions, and UID.

        Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

        DirContextOperations ctx = ldapTemplate.lookupContext(dn);
        if (Objects.equals(ctx.getStringAttribute("mail"), email)) {
            return false; // No business change to write.
        }

        ctx.setAttributeValue("mail", email);
        if (ctx.getModificationItems().length == 0) {
            return false;
        }

        ldapTemplate.modifyAttributes(ctx);
        return true;
    }
}
```

**Example limitation:** `return true` means `modifyAttributes` completed without throwing an exception; it does not guarantee another actor did not modify the entry immediately afterward. If strict state-dependent decisions are required, use mechanisms suited to the directory and business rules.

### 13.1. DTOs should only expose editable fields

Instead of:

```text
PATCH /ldap/entries/{dn}
{
  "attributeName": "objectClass",
  "operation": "REPLACE_ATTRIBUTE",
  "value": "..."
}
```

design the API as:

```text
PATCH  /users/{uid}/contact-email
POST   /users/{uid}/phone-numbers
DELETE /users/{uid}/phone-numbers/{phoneId}
```

The service layer restricts editable attributes: `mail`, `telephoneNumber`. Attributes such as `objectClass`, `userPassword`, privileged group `member` lists, and DNs/RDNs require separate permissions/workflows. DTO validation and Spring Security protect HTTP, while **LDAP ACLs on the bind account** remain a mandatory defense layer.

### 13.2. Changing a DN is not just modifying `uid`

If the RDN is `uid=linh`, changing `uid` in the adapter without changing the DN can leave the entry inconsistent or be rejected by schema/naming constraints. When business logic requires changing an identifier, consider `LdapTemplate.rename(oldDn,newDn)`, group references, and external system impacts. Never use `setAttributeValue("uid", "...")` as a general DN-renaming solution.

## 14. `DirContextAdapter` vs. ODM Repositories

Spring Data LDAP ODM maps entries to Java entities:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class DirectoryPerson {
    @Id
    private Name dn;

    @DnAttribute(value = "uid", index = 0)
    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String mail;

    public DirectoryPerson() {}
    // Add necessary getters/setters in a real project.
}
```

Repository:

```java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
    Optional<DirectoryPerson> findByUid(String uid);
}
```

| ODM / `LdapRepository.save(entity)` | `DirContextAdapter` + `LdapTemplate` |
| --- | --- |
| Works primarily with **Java entities** and annotations. | Works with **entry contexts** and specific attributes. |
| Fits model-driven user profile CRUD workflows. | Fits inspecting deltas or editing specific fields precisely. |
| Framework determines how to persist from mapping/entity state. | Can inspect `getModificationItems()` before writing. |
| Requires controlling mappings for multi-valued fields and DNs. | Requires understanding snapshots, update mode, and delta behavior. |
| Does not automatically grant write rights to all attributes. | Also cannot bypass schema or LDAP ACLs. |

Do not treat a repository like an "SQL persistence engine" capable of rolling back across fields or entries. **Both approaches use LDAP operations** and are bound by server constraints. For adding one member to a large group, a direct `ModificationItem(ADD_ATTRIBUTE)` is often better suited than saving the entire set.

## 15. Atomicity and Concurrent Updates

### 15.1. A single `ModifyRequest` is applied atomically

Under RFC 4511, modifications within **one** LDAP `ModifyRequest` are executed in order and as an atomic operation on that entry. `ldapTemplate.modifyAttributes(context)` can transmit the adapter-computed `ModificationItem`s in one such request.

```text
lookupContext(dn)
    |
set mail
add telephoneNumber
    |
getModificationItems() -> [changes to write]
    |
modifyAttributes(context) -> single LDAP ModifyRequest
    |
server accepts all or rejects per Modify semantics
```

However, this is **not** an ACID transaction across:

- Two separate `modifyAttributes` calls.
- Two entries with different DNs (e.g., updating a user and then a group).
- LDAP and an SQL database.
- An HTTP API and a message queue or another remote service.

If business logic requires cross-system consistency, design compensation/reconciliation or server-supported transaction mechanisms; do not assume JPA `@Transactional` will roll back LDAP.

### 15.2. Dirty tracking does not prevent lost updates

```text
T0:  telephoneNumber={A,B}
T1:  Service X lookup -> snapshot {A,B}
T2:  Service Y ADD C  -> server {A,B,C}
T3:  Service X setAttributeValues({A,D})
T4:  X sends Modify   -> may replace/overwrite set containing C
```

Even though X uses `DirContextAdapter`, X's snapshot is **stale**. If X replaces the whole set, Y may lose C. To add only D, use `addAttributeValue` or `ModificationItem(ADD_ATTRIBUTE, D)`; avoid replacing the whole set unnecessarily.

For "update only if the entry has not changed since read", inspect server-supported assertion/conditional update mechanisms or concurrency controls **actually supported by the server** and business policy. `DirContextAdapter` **does not automatically add optimistic locking**.

### 15.3. After a timeout, you cannot be sure whether the server wrote

When calling `modifyAttributes(context)`, a network failure can happen **after the server has processed the request** but before the client receives the response. Therefore:

1. Treat the error as an **unknown outcome**, do not assume "not written".
2. Use a valid connection to re-read the entry.
3. Compare server state with the business target.
4. Retry only when necessary, with bounds, accounting for already added/removed values.

After a write, an older adapter instance may not reflect changes from other actors; fetch a fresh context for subsequent updates.

## 16. Diagnosing Errors When Using the Adapter

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Setter ran but LDAP did not change | `modifyAttributes` not called, or delta is empty. | Check `getModificationItems()` and write path. |
| `getModificationItems()` empty despite expected change | Value matched baseline; `update()` was called; attribute absent from snapshot; mutated outside supported APIs. | Check lookup/set/get sequence; never call `update()` before writing. |
| Re-reading current object shows new email while server has old | Adapter getters read **local state**. | Use a fresh `lookupContext` to verify the server. |
| Added one number and old numbers disappeared | `setAttributeValue` or `setAttributeValues` replaced the whole set. | Use `addAttributeValue` or `ModificationItem` ADD. |
| Cannot remove an operational attribute | Lookup did not request/could not read attribute; some attrs forbid user modification. | Check projections, schema, ACLs; do not try to edit server-managed metadata. |
| `NameNotFoundException` | Wrong relative DN/base or entry does not exist. | Compare `ContextSource.base` and actual DN via `ldapsearch`. |
| `NoPermissionException` | Bind account lacks Modify permission. | Review least-privilege ACLs; do not switch to admin to hide errors. |
| `SchemaViolationException` | `objectClass` violation, missing `MUST`, or cardinality exceeded. | Inspect schema and post-change value set. |
| `attributeOrValueExists` | ADD of an existing value. | Check matching rules and current state. |
| `noSuchAttribute` | REMOVE of non-existent attribute/value. | Verify removal request and actual server values. |
| `CommunicationException` | TLS, DNS, timeout, or server unavailable. | Check transport channel and unknown state after Modify. |
| Updated wrong entry | RDN/base duplicated or client built DN via unescaped string. | Use `LdapNameBuilder`, verify DN before writing. |

**Do not** catch every `NamingException` and return "no changes" or "user not found". If a Modify is rejected, report the failure appropriately and preserve the cause for internal diagnostics; never expose raw LDAP diagnostic messages containing sensitive data in API responses.

### 16.1. Which changes may go unobserved by the adapter?

- Attributes not returned during lookup due to ACLs or explicit projections.
- Operational attributes not explicitly requested.
- Changes made on the server **after** the lookup.
- Changes made through another JNDI API outside the adapter object.
- Mutating internal structures returned by a getter instead of calling `setAttributeValue`, `addAttributeValue`, or `removeAttributeValue`, when the API does not guarantee tracking such mutations.

Therefore, adapter dirty tracking is a **mechanism for computing a delta from the state it knows**, not a directory-wide change auditing system.

## 17. Integration Testing Against a Real LDAP Directory

Unit tests with mocks can prove the service calls `modifyAttributes(context)` and skips empty deltas. However, only **integration tests** verify that the LDAP server actually accepts the Modify, schema, ACLs, and post-write attribute state.

### 17.1. Test matrix

| Case | Action | Expectation |
| --- | --- | --- |
| Freshly looked-up unmodified context | `getModificationItems()` | Empty array. |
| Change `mail` | `setAttributeValue` then check delta | Modification on `mail`; server updates once Modify succeeds. |
| Add a phone | `addAttributeValue` | Existing phones are preserved. |
| Remove a phone | `removeAttributeValue` | Other phones are preserved. |
| Set new phone set | `setAttributeValues` | Server set matches new set regardless of order. |
| Mutated locally, not Modified yet | Adapter getter | Shows new value, while a fresh server lookup still shows old value. |
| Call `update()` before Modify | Inspect delta | Adapter clears pending changes; not for committing. |
| Attribute omitted from lookup | Remove hidden value | Do not assume a delta exists; inspect projection/ACLs. |
| Read-only bind attempts write | `modifyAttributes` | Rejected by server. |
| Remove `MUST` field | Remove last `sn` | Rejected by schema; entry is not partially altered. |
| ADD duplicate value | Re-add existing phone | Server may reject; handle state cleanly. |
| Concurrent updates | Two clients edit concurrently | Document lost update behavior and protect if required. |

### 17.2. Integration test example: compute delta then cross-check on server

The JUnit 5 test below assumes a Spring Boot test profile connected to a **test** directory with `ou=people` present and a bind account authorized to create/edit/delete fixtures. Never run against a production directory.

```java
package com.example.directory;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Arrays;
import java.util.Set;
import java.util.UUID;
import java.util.stream.Collectors;
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.ModificationItem;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

@SpringBootTest
class DirContextAdapterChangesIT {

    @Autowired
    private LdapTemplate ldap;

    @Test
    void tracksThenWritesOnlyRequestedChanges() {
        String uid = "lab" + UUID.randomUUID()
            .toString().replace("-", "").substring(0, 10);
        Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

        Attributes attributes = new BasicAttributes(true);
        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attributes.put(classes);
        attributes.put("uid", uid);
        attributes.put("cn", "Lab " + uid);
        attributes.put("sn", "Test");
        attributes.put("mail", "old@example.org");
        attributes.put("telephoneNumber", "+84 28 5555 0101");

        boolean created = false;
        try {
            ldap.bind(dn, null, attributes);
            created = true;

            DirContextOperations context = ldap.lookupContext(dn);
            assertThat(context.getModificationItems()).isEmpty();

            context.setAttributeValue("mail", "new@example.org");
            context.addAttributeValue(
                "telephoneNumber", "+84 90 3333 4444");

            ModificationItem[] changes = context.getModificationItems();
            Set<String> modifiedAttributeNames = Arrays.stream(changes)
                .map(item -> item.getAttribute().getID().toLowerCase())
                .collect(Collectors.toSet());

            assertThat(modifiedAttributeNames)
                .contains("mail", "telephonenumber");

            // Not committed yet: server still holds the old email.
            assertThat(ldap.lookupContext(dn)
                .getStringAttribute("mail")).isEqualTo("old@example.org");

            ldap.modifyAttributes(context);

            DirContextOperations after = ldap.lookupContext(dn);
            assertThat(after.getStringAttribute("mail"))
                .isEqualTo("new@example.org");
            assertThat(after.getStringAttributes("telephoneNumber"))
                .containsExactlyInAnyOrder(
                    "+84 28 5555 0101",
                    "+84 90 3333 4444"
                );
            assertThat(after.getStringAttribute("sn"))
                .isEqualTo("Test");
        } finally {
            if (created) {
                ldap.unbind(dn);
            }
        }
    }
}
```

What this test proves in a suitable environment:

- After lookup, the adapter has a baseline; editing a few attributes creates a delta.
- **Before Modify**, the server has not changed.
- **After Modify**, the new email and both phone numbers are read back from the server.
- `sn` was not lost even though the service did not explicitly update it.

Do not assert the ordering of `ModificationItem`s or byte size of the request unless the framework promises such a contract. Results depend on the test LDAP server's schema and ACLs; if `finally` hits a network error, clean up the fixture via a separate test cleanup procedure. This code snippet is reference material and was not compiled/executed during authoring.

### 17.3. Negative tests and atomicity

In the test directory, add scenarios for:

1. Binding with a read-only account; calling `modifyAttributes` and confirming server rejection.
2. Removing all `sn` values from a `person` entry; confirming a schema error and that the entry remains intact.
3. Sending `ModificationItem[]` with two modifications where one is invalid; verifying atomicity of **one** LDAP `ModifyRequest`.
4. Having two clients concurrently read and update a multi-valued attribute; observing when full `REPLACE` causes lost updates.
5. Simulating timeout/disconnect and reconciling state after the request.

These tests require a dedicated directory without touching real users' data or groups.

## 18. Diagnosing with `ldapsearch` and Request Inspection

To verify server state after a write:

```bash
ldapsearch -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "uid=linh,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" uid cn sn mail telephoneNumber
```

Here `ldapsearch -b` takes the **full DN**, while `LdapTemplate.lookupContext` with `ContextSource.base=dc=example,dc=org` takes the relative DN.

When deep diagnostics are needed:

- Compare before/after values with `ldapsearch` using **the exact principal** the application uses.
- Inspect attribute names and operation codes in `getModificationItems()`, without logging sensitive values in full.
- Verify schema `MUST`/`MAY` and `SINGLE-VALUE` if the server rejects the request.
- Check `ContextSource.base`, DN escaping, and filters if the wrong entry is targeted.
- Inspect authorized LDAP server logs if you need proof the Modify request reached the server.
- For PKIX/TLS errors, verify the truststore and hostname; never disable certificate validation.

### 18.1. Habits that easily corrupt data

| Habit | Consequence | Alternative |
| --- | --- | --- |
| Calling `context.update()` to "save". | Clears pending internal delta without sending LDAP Modify. | Call `ldapTemplate.modifyAttributes(context)`. |
| Reporting success because getter shows new value after setter. | Verifies only the Java object. | Write and re-lookup when reconciliation is needed. |
| Setting every field from a DTO, including unset nulls. | Can unintentionally delete fields. | Tri-state PATCH / allowlist. |
| Setting one new phone on a multi-valued attribute. | Can wipe out old phones. | `addAttributeValue`/`ADD_ATTRIBUTE`. |
| Replacing the whole group `member` set to add one DN. | Drops other members, especially under concurrent writes. | `addAttributeValue` or `ADD_ATTRIBUTE` per DN. |
| Enabling LDAP admin privileges to bypass errors. | Widens blast radius if the app has bugs. | Grant least-privilege ACLs and diagnose schema. |
| Ignoring `PartialResultException`/search errors. | Snapshot may be incomplete. | Handle errors rather than treating partial data as authoritative. |
| Calling `modifyAttributes(context)` and `modifyAttributes(dn, items)` back-to-back. | Sends modifications twice. | Pick one write path. |

## 19. Practice Exercises

1. For an entry with `mail=old`, `telephoneNumber={A,B}`, and `sn=Nguyen`, use `lookupContext`, change mail, and add C. Before writing, describe which data lives in the adapter and which data remains on the server.
2. Write a method returning the **names of attributes planned for modification** from `getModificationItems()`. Why should you avoid logging full values?
3. Compare `setAttributeValue("telephoneNumber","C")`, `setAttributeValues("telephoneNumber",{"A","C"})`, and `addAttributeValue("telephoneNumber","C")` when the prior state is `{A,B}`.
4. A developer calls `context.update()` right after a setter and then `modifyAttributes(context)`. Predict the outcome, explain it via update mode, and fix the code.
5. Design an email PATCH handling three cases: field omitted, field with new value, and request to remove an optional field. How do you avoid accidentally deleting data?
6. Write an integration test against a test LDAP server verifying the server email **has not changed before Modify** and **has changed after Modify**. The test must also verify `sn` remains intact.
7. An attribute does not appear in `lookupContext` because read access is blocked. Analyze why `removeAttributeValue` may produce no delta and when to use `ModificationItem[]` directly.
8. Compare dirty tracking of `DirContextAdapter` with `LdapRepository.save(entity)`. When should you use explicit `ADD_ATTRIBUTE`?
9. Two services update the same `member` set. Write a timeline illustrating a lost update caused by `setAttributeValues` and how value-level ADD/REMOVE reduces risk.
10. Distinguish `getModificationItems()`, `ldapTemplate.modifyAttributes(context)`, and `ldapTemplate.bind(context)`: which only computes, which writes, and which creates a new entry?
11. Explain why a single `ModifyRequest` can be atomic while multiple `ModifyRequest`s or LDAP+SQL do not automatically form a transaction.
12. Describe how to reconcile after a `CommunicationException` when an ADD phone number operation may already have been executed by the server.

### Checklist before handing off the feature

- [ ] Determined the exact relative DN compared to `ContextSource.base`.
- [ ] `lookupContext` retrieves the right entry and all attributes needing modification.
- [ ] Clearly understood update mode and the adapter's baseline state.
- [ ] Setters/add/remove called according to exact business intent.
- [ ] Checked `getModificationItems()` or modified field names.
- [ ] Did not call `update()` in place of Modify.
- [ ] Called **only one** write path for the same delta.
- [ ] Did not use full `REPLACE` when only adding/removing a single value.
- [ ] Considered schema `MUST`/`MAY`/`SINGLE-VALUE` and LDAP ACLs.
- [ ] Prevented overwriting concurrent changes or implemented a handling strategy.
- [ ] Configured and verified secrets/TLS/filter/DN escaping.
- [ ] Added integration tests against a dedicated directory, including positive/negative cases.
- [ ] Handled retries after unknown-outcome errors.

## 20. References

- [Spring LDAP — Simplifying Attribute Access and Manipulation with DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html): creating `DirContextAdapter`, managing attributes, retrieving modifications, and writing via LDAP.
- [Spring LDAP API — DirContextAdapter](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/DirContextAdapter.html): update mode, `getModificationItems()`, `getNamesOfModifiedAttributes()`, `update()`, and setters.
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `lookupContext`, `modifyAttributes(DirContextOperations)`, `bind`, and other overloads.
- [Spring LDAP FAQ — Operational Attributes](https://docs.spring.io/spring-ldap/reference/faq.html): why adapters omit operational attributes in snapshots and how to handle it.
- [Spring LDAP API — LdapDataEntry](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/LdapDataEntry.html): `getStringAttributes`, `setAttributeValues`, `addAttributeValue`, `removeAttributeValue`.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories, ODM, and directory CRUD.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): LDAP `ModifyRequest` and single-request atomicity.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entries, attributes, `objectClass`, and schema.
- [RFC 4514 — DN String Representation](https://www.rfc-editor.org/rfc/rfc4514) and [RFC 4515 — LDAP Search Filter](https://www.rfc-editor.org/rfc/rfc4515): safe escaping for DNs and filters.
- [Java SE 17 — ModificationItem](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/ModificationItem.html) and [DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html): JNDI ADD/REPLACE/REMOVE semantics.
