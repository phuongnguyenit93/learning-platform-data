# ModificationItem Generated from Changes on DirContextAdapter in Spring LDAP

## 1. Problem: Updating an Entry Without Manually Building ModificationItem Arrays

In an application using **Spring LDAP**, developers often read an entry, edit a few attributes, and send updates to the LDAP server. With the raw JNDI API, a common approach is manually constructing `ModificationItem` elements:

~~~java
ModificationItem[] changes = {
    new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", "alice.new@example.org")
    )
};

ldapTemplate.modifyAttributes(dn, changes);
~~~

This works well when you already know the exact modifications to send. However, when an entry has many optional fields, an edit form may change some attributes and leave the rest untouched. Manually building modification arrays easily leads to **overwriting existing values**, especially for multi-valued attributes.

Spring LDAP's **`DirContextAdapter`** solves part of this difficulty: the adapter represents an LDAP entry as `DirContextOperations`, provides methods to read/edit attributes, and can generate `ModificationItem`s from the changes made relative to the initial state. The key point is that **the adapter handles change tracking on the client side**; the LDAP server only sees a Modify request after the application explicitly calls the template.

Example processing flow:

~~~text
1. LDAP server returns Alice's entry
           |
           v
2. LdapTemplate.lookupContext(dn)
           |
           v
3. DirContextOperations / DirContextAdapter
   - attribute state when read
   - attribute state modified via adapter API
           |
           v
4. context.setAttributeValue("mail", "alice.new@example.org")
           |
           v
5. context.getModificationItems()
   -> ModificationItem[] representing changes
           |
           v
6. ldapTemplate.modifyAttributes(context)
           |
           v
7. LDAP Modify request -> server checks ACL, schema, DN
~~~

**Lesson Objectives:**

- Understand the roles of `DirContextAdapter`, `DirContextOperations`, and `ModificationItem` in Spring LDAP.
- Know how to read an entry with `lookupContext`, modify it via the adapter API, and send changes with `modifyAttributes`.
- Distinguish the three JNDI opcodes **ADD**, **REPLACE**, and **REMOVE** alongside state-tracking logic.
- Understand multi-valued attributes, no-ops, risks of bypassing the API, concurrency, and testing.
- Practice safe updates with DNs, schemas, TLS, pooling, and least-privilege LDAP permissions.

This lesson belongs to the **DirContextAdapter** chapter of the **Spring LDAP** module, connecting schemas, DNs, filters/searches, and entry operations via `LdapTemplate`, `LdapClient`, or ODM.

## 2. Components Involved in the Workflow

| Component | Where it lives | Role |
| --- | --- | --- |
| `DirContextOperations` | Spring LDAP | High-level interface for reading/modifying entry attributes |
| `DirContextAdapter` | Spring LDAP | Common implementation of `DirContextOperations` with diff calculation |
| `Attributes`, `Attribute` | JNDI | Set of attributes and their values |
| `ModificationItem` | JNDI | A single attribute modification action |
| `DirContext.ADD_ATTRIBUTE` | JNDI | Operation code to add an attribute/value |
| `DirContext.REPLACE_ATTRIBUTE` | JNDI | Operation code to replace a value set |
| `DirContext.REMOVE_ATTRIBUTE` | JNDI | Operation code to remove an attribute/value |
| `LdapTemplate` | Spring LDAP | Reads entries, sends LDAP Modify, and manages context lifecycle |
| `ContextSource` | Spring LDAP | Creates/provides bound contexts to access the server |

### 2.1. Distinguishing "Updating the Java Object" from "Updating the LDAP Server"

Consider this snippet:

~~~java
DirContextOperations context = ldapTemplate.lookupContext(dn);
context.setAttributeValue("mail", "alice.new@example.org");
~~~

At this point, you have only changed **the adapter object in memory**. The LDAP server has **not** received a Modify request merely because a setter was called.

You must follow up with:

~~~java
ldapTemplate.modifyAttributes(context);
~~~

Only this step instructs the template to send the modifications over the LDAP connection. Success or failure is determined by the server, ACLs, schema, and entry state.

> **Rule:** calling a setter on `DirContextAdapter` does not mean changes are committed; `modifyAttributes` is the point where operations are sent to LDAP.

### 2.2. Why You Should Not Treat the Adapter as a Transactional ORM

`DirContextAdapter` has some characteristics similar to **dirty tracking**, but it is not an entity manager with transactions spanning multiple entries. Each LDAP Modify request operates on **a single entry**; reading and modifying two entries sequentially does not automatically form a multi-object transaction. If the server updates entry A and then fails on entry B, the adapter does not automatically roll back entry A.

Likewise, the adapter does not automatically resolve conflicts between two clients modifying the same entry concurrently.

## 3. Configuring ContextSource and LdapTemplate

This example uses a **test** LDAP server at `ldap.example.org`. The bind account needs appropriate permissions for reading and modifying the practiced attributes; do not use real passwords or production entries.

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryConfiguration {

    @Bean
    public LdapContextSource contextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
~~~

~~~yaml
# application.yml
app:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

Here:

- **URL** selects the server and protocol; `ldaps://` uses TLS from the start of the connection.
- **Base DN** `dc=example,dc=org` is the root for resolving relative DNs in template calls.
- **Bind DN** selects the service identity; for example `cn=directory-editor,ou=system,dc=example,dc=org`.
- **Password** is supplied via environment/secret manager, never hardcoded in source code or logs.

When a project uses Spring Boot LDAP auto-configuration, you can use the standard properties `spring.ldap.urls`, `spring.ldap.base`, `spring.ldap.username`, and `spring.ldap.password` matching your dependencies and version. Do not configure both manual beans and duplicate auto-configuration without verifying which beans get injected.

**Security:** you must verify LDAPS certificates and hostnames. If using `ldap://` with StartTLS, you must actually upgrade to TLS **before sending credentials**; simply setting an `ldap://` URL does not enable StartTLS automatically.

## 4. Foundational Example: Lookup, Modify Attribute, Send Modifications

Suppose an entry has the DN:

~~~text
uid=alice,ou=people,dc=example,dc=org
~~~

and data:

~~~ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
description: active
~~~

An operation changing email using the adapter:

~~~java
import javax.naming.Name;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Repository;

@Repository
public class PersonDirectoryRepository {

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void updateMail(String uid, String newMail) {
        if (uid == null || uid.isBlank()
                || newMail == null || newMail.isBlank()) {
            throw new IllegalArgumentException(
                    "uid and mail must not be blank");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        DirContextOperations context = ldapTemplate.lookupContext(dn);

        String oldMail = context.getStringAttribute("mail");
        if (newMail.equals(oldMail)) {
            return; // No need to send Modify if business value did not change.
        }

        context.setAttributeValue("mail", newMail);

        ModificationItem[] changes = context.getModificationItems();

        if (changes.length == 0) {
            return;
        }

        ldapTemplate.modifyAttributes(context);
    }
}
~~~

### 4.1. Role of Each Line

1. `LdapNameBuilder` constructs the relative DN `uid=alice,ou=people`, escaping RDNs instead of arbitrary string concatenation.
2. `ldapTemplate.lookupContext(dn)` reads the entry and returns a `DirContextOperations` holding initial data for diff comparison.
3. `getStringAttribute("mail")` reads the value for a single-email use case; in other applications, verify whether `mail` may be multi-valued.
4. `setAttributeValue("mail", newMail)` updates the value on the adapter, **without yet sending LDAP Modify**.
5. `getModificationItems()` produces the `ModificationItem` array so you can inspect what will be sent.
6. `ldapTemplate.modifyAttributes(context)` uses the adapter's DN and changes to send the update.

If your API version or object model uses the `modifyAttributes(dn, items)` overload, the application can explicitly pass the `changes` array retrieved from the adapter. **Choose only one submission path** per update batch: never call both `modifyAttributes(context)` and `modifyAttributes(dn, changes)` back-to-back, as that would send changes twice.

### 4.2. Base DN and DNs Passed to the Template

The sample configuration has `ContextSource.base = dc=example,dc=org`. Therefore:

~~~text
Relative DN in Java: uid=alice,ou=people
Full DN on server:   uid=alice,ou=people,dc=example,dc=org
~~~

Do not append `dc=example,dc=org` again to a relative DN when `ContextSource` already configures the base. If a user resides in a sub-OU such as `ou=engineering`, determine the real DN before lookup; do not assume all accounts live directly under `ou=people`.

## 5. How ModificationItem Is Generated from Adapter State

`DirContextAdapter` represents entry state and tracks changes through the adapter API. When created by looking up an existing entry, it holds **initial data** as a baseline to identify modified attributes.

A useful mental model:

~~~text
Before state (LDAP lookup)           After state (adapter)
------------------------------       ------------------------
mail: alice@example.org              mail: alice.new@example.org
description: active                   description: active
telephoneNumber: [a, b]              telephoneNumber: [a, b, c]
                                      |
                                      v
                           getModificationItems()
                                      |
                                      v
                        Meaningful changes to send
                        - mail value changed
                        - telephoneNumber value set changed
                          or appropriate add operation
                        - description unchanged
~~~

**What to avoid:** claiming that every `setAttributeValue` call **always** produces exactly one `REPLACE_ATTRIBUTE`, or that `addAttributeValue` **always** produces one `ADD_ATTRIBUTE`. The actual array can depend on the **original state**, whether the attribute exists / is single-valued / is multi-valued, the sequence of operations on the adapter, and how the library computes diffs in your specific version.

When you need to predict exact `ADD/REPLACE/REMOVE` codes, **inspect `getModificationItems()` directly and run tests** against the Spring LDAP version in use, rather than guessing from setter names.

### 5.1. When Nothing Changed

For example, if the entry already has `mail: alice@example.org` and the application edits nothing:

~~~java
DirContextOperations context = ldapTemplate.lookupContext(dn);
ModificationItem[] changes = context.getModificationItems();

if (changes.length == 0) {
    // No changes included by the adapter in the Modify request.
}
~~~

If the application calls a setter with an equivalent value, whether a modification is generated depends on the library version's **state comparison and tracking API**. A safe practice is adding a business precondition check beforehand (as in the email update example), and verifying `getModificationItems().length` when needed.

### 5.2. Adding a New Attribute vs. Changing an Existing Attribute

Suppose the entry does not yet have `description`:

~~~java
DirContextOperations context = ldapTemplate.lookupContext(dn);
context.setAttributeValue("description", "training account");

ModificationItem[] changes = context.getModificationItems();
~~~

At the LDAP level, the goal is for **the entry to have a new `description` value**. A change may be represented with an appropriate ADD/REPLACE operation, so do not deduce the opcode solely from the name `setAttributeValue`. Inspect `changes` if your logic needs to distinguish them.

Conversely, if `description` already exists, the setter describes **the desired value after editing**. This is completely different from the goal of "only appending one value" on a multi-valued attribute.

### 5.3. Removing One Value vs. Removing the Entire Attribute

For a multi-valued `description` attribute, there are two distinct needs:

- Removing **a single value** such as `training` while keeping `active`.
- Removing **all values** of the attribute, if the schema allows it.

Dedicated adapter APIs such as `removeAttributeValue` serve the first need. Emptying/removing an attribute can be expressed as `REMOVE_ATTRIBUTE` when converted to Modify.

**Do not use the same approach for every attribute.** If you delete `sn` on an `inetOrgPerson` entry, the server may reject it because `person` requires `sn`. If you touch an attribute in the RDN, you may need Modify DN/rename rather than deleting via a standard Modify.

## 6. Attribute-Editing Methods on DirContextOperations

Frequently used methods:

~~~java
DirContextOperations context = ldapTemplate.lookupContext(dn);

// Set a single value per business intent.
context.setAttributeValue("mail", "alice.new@example.org");

// Set the entire value set of a multi-valued attribute.
context.setAttributeValues(
        "telephoneNumber",
        new String[] {"+84 28 1111 2222", "+84 28 3333 4444"}
);

// Add a value to a multi-valued attribute.
context.addAttributeValue(
        "description",
        "engineering"
);

// Remove a value from a multi-valued attribute.
context.removeAttributeValue(
        "description",
        "training"
);

ModificationItem[] changes = context.getModificationItems();
~~~

The snippet above illustrates consecutive operations, **not a scenario guaranteed valid for every entry**. Verify that `description: training` exists before removing it; adding or removing can affect the same attribute multiple times, so the final modifications depend on the initial state and the sequence of operations performed.

### 6.1. `setAttributeValues` Is a Critical Decision

Suppose LDAP data contains:

~~~ldif
telephoneNumber: +84 28 1111 2222
telephoneNumber: +84 28 3333 4444
~~~

If a form only allows editing the first number and you call:

~~~java
context.setAttributeValues(
        "telephoneNumber",
        new String[] {"+84 28 9999 0000"}
);
~~~

you have just described a new value set **containing only one number**. The second number risks being removed from the entry, even though the form did not display it. Therefore, **never turn a form containing partial data into a full replacement of a multi-valued attribute**.

To "add one number" or "remove one number," use the API reflecting that intent, then inspect `getModificationItems()` and the re-read state. Contention with other clients must be handled via an appropriate concurrency strategy if lost updates are critical.

### 6.2. Difference Between Attribute Name and Attribute Value

`setAttributeValue("mail", value)` takes an **attribute name** and a **value**. The name `mail` should match the schema and an application allowlist; never let clients choose arbitrary field names.

A value passed directly to the adapter API is not an LDAP search filter snippet. Thus, **do not add filter parentheses** or filter-value escaping to "sanitize" an email before setting it. However, the application must still validate format, length, data type, and caller authorization.

## 7. Inspecting the ModificationItem Array to Understand the Delta

For learning and debugging, you can inspect the generated opcodes before sending. In production, **do not log sensitive attribute values**.

~~~java
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

ModificationItem[] items = context.getModificationItems();

for (ModificationItem item : items) {
    int operation = item.getModificationOp();
    String attributeId = item.getAttribute().getID();

    String operationName;
    switch (operation) {
        case DirContext.ADD_ATTRIBUTE:
            operationName = "ADD";
            break;
        case DirContext.REPLACE_ATTRIBUTE:
            operationName = "REPLACE";
            break;
        case DirContext.REMOVE_ATTRIBUTE:
            operationName = "REMOVE";
            break;
        default:
            operationName = "UNKNOWN";
    }

    System.out.println(operationName + " " + attributeId);
}
~~~

This is **illustrative code for a test application**. Printing `operationName` and `attributeId` can be helpful to observe structure; never log `item.getAttribute().toString()` directly when attributes contain emails, groups, credentials, or personal data.

### 7.1. Is Checking the ModificationItem Count Enough?

No. Suppose `getModificationItems()` has one element; you still need to know:

- Which attribute type does the element belong to?
- Is it ADD, REPLACE, or REMOVE?
- Does it carry a specific value or act on the entire attribute?
- Does it affect other values beyond the original intent?
- Does it violate schema, SINGLE-VALUE, or ACLs?

For integration tests, **checking the entry after Modify** is more important than mechanically asserting that the array always has one element with a fixed opcode across every library version.

### 7.2. Distinguishing Editing One Value from Replacing the Whole Set

In JNDI, the opcodes mean:

| Code | Common LDAP Modify meaning | Note |
| --- | --- | --- |
| `ADD_ATTRIBUTE` | Add attribute or value to multi-valued attribute | May fail on duplicate value or SINGLE-VALUE |
| `REPLACE_ATTRIBUTE` | Set new value set for the attribute | Old values are not kept unless included in the new set |
| `REMOVE_ATTRIBUTE` | Remove specified values or entire attribute | May fail if value/attribute does not exist |

`DirContextAdapter` generates `ModificationItem`s to represent **state-change results**, but it cannot infer whether UI intent was "add" or "overwrite" if code only supplies a new set of values. Choosing the right adapter method is therefore **more important** than relying on diff calculation to rescue an under-specified data design.

## 8. Common Mistake: Modifying Attributes Through a Backdoor

Once you have `DirContextOperations`, you might be tempted to access `getAttributes()` and mutate the JNDI object directly:

~~~java
// Do not rely on this mutation to ensure the adapter detects the delta:
context.getAttributes().put(
        new BasicAttribute("mail", "alice.new@example.org")
);
~~~

The problem: the adapter's change-tracking mechanism relies on **the modification method contract it exposes**. Mutating the `Attributes` collection or a retrieved `Attribute` directly can **bypass or corrupt** change recording, depending on implementation details.

**Use the adapter API instead:**

~~~java
context.setAttributeValue("mail", "alice.new@example.org");
ModificationItem[] items = context.getModificationItems();
~~~

Do not edit the internal `Attributes` set and assume `getModificationItems()` is guaranteed to detect every change.

### 8.1. Do Not Mix Multiple Update Paths on the Same Adapter

If a code path calls `setAttributeValues(...)` and also directly mutates a `BasicAttribute` returned by `getAttributes()`, it becomes hard to determine the final state seen by the tracker. Pick one clear approach—**the adapter's setter/add/remove methods**—and inspect the delta before sending.

### 8.2. An Adapter Created for a New Entry Differs from One Looked Up from the Server

Two scenarios must be kept separate:

- **Creating a new entry:** you can use a new `DirContextAdapter`, set `objectClass`, `cn`, and `sn`, then call `ldapTemplate.bind(...)`. This is LDAP **Add**, not modifying an entry with a baseline.
- **Updating an existing entry:** call `lookupContext(dn)` to get the current state, edit through the adapter, and call `modifyAttributes(...)`.

Do not create an empty adapter, set only `mail`, and expect it to know the remaining values of an existing entry on the server. Missing the original state can prevent changes from reflecting partial-update intent.

## 9. Multi-Valued Example: Keeping, Adding, and Removing a Description

Suppose Alice has:

~~~ldif
description: active
description: training
telephoneNumber: +84 28 1111 2222
~~~

Requirement: **remove `training` and add `engineering`**, keeping `active` and the existing phone number.

~~~java
import javax.naming.Name;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public void updateDescriptions(LdapTemplate template, String uid) {
    Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

    DirContextOperations context = template.lookupContext(dn);

    context.removeAttributeValue("description", "training");
    context.addAttributeValue("description", "engineering");

    ModificationItem[] changes = context.getModificationItems();
    if (changes.length == 0) {
        return;
    }

    template.modifyAttributes(context);
}
~~~

In practice, verify the initial data actually contains `description: training`. Otherwise, the adapter/server version and change policy may handle an absent value differently. Do not assume removing a non-existent value always succeeds without error.

After a successful update, the **expected business result** is:

~~~ldif
description: active
description: engineering
telephoneNumber: +84 28 1111 2222
~~~

Note that **multi-valued attribute values have no guaranteed business order**. In tests, compare value sets rather than relying on the first element's position.

### 9.1. Readback to Verify Data After Modify

You can look up the entry again (using an account with appropriate read permissions), retrieve all `description` values, and compare against the expected set:

~~~java
import java.util.HashSet;
import java.util.Set;
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;

Set<String> descriptions = template.lookup(
        dn,
        (AttributesMapper<Set<String>>) attrs -> {
            Set<String> result = new HashSet<>();
            Attribute description = attrs.get("description");

            if (description == null) {
                return result;
            }

            NamingEnumeration<?> values = description.getAll();
            try {
                while (values.hasMore()) {
                    result.add(String.valueOf(values.next()));
                }
            } finally {
                values.close();
            }

            return result;
        }
);
~~~

This snippet belongs inside a method that already has `template` and `dn`. When attribute data may be `byte[]`, use an appropriate mapper; converting to strings only applies to the text values in this example. Also, you cannot conclude a value **does not exist on the server** solely from a lookup hidden by ACLs.

## 10. Adapter and ModificationItem vs. Manual JNDI Operations

Both approaches create a Modify request for **a single DN**, but assign different responsibilities to the developer.

### 10.1. Building ModificationItem Manually

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

ModificationItem[] manual = {
    new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", "alice.new@example.org")
    )
};

ldapTemplate.modifyAttributes(dn, manual);
~~~

Benefit: code expresses the **exact Modify intent** for simple updates without needing a lookup just to compute a delta. Drawback: if code builds multiple conditional modifications depending on current state, you must manually handle existence checks and multi-valued attributes.

### 10.2. Read Entry, Edit Adapter, Retrieve Delta

~~~java
DirContextOperations context = ldapTemplate.lookupContext(dn);
context.setAttributeValue("mail", "alice.new@example.org");

ModificationItem[] calculated = context.getModificationItems();
ldapTemplate.modifyAttributes(context);
~~~

Benefit: useful when a UI edits a complex object, keeping old state and comparing against new data. Drawback: requires a prior lookup and is exposed to **race conditions** if the LDAP entry changes after being read; the adapter does not replace version synchronization.

| Criterion | Manual ModificationItem | DirContextAdapter computed delta |
| --- | --- | --- |
| Requires existing baseline entry | Does not necessarily need lookup | Usually looks up to establish baseline |
| Opcode control | Directly choose ADD/REPLACE/REMOVE | Inspect `getModificationItems()` after adapter calls |
| Multi-field form updates | Must build multiple conditional items | Can centralize state edits on the context |
| Avoiding multi-value overwrites | Depends on how items are built | Still depends on chosen set/add/remove methods |
| Passing to Spring LDAP | `modifyAttributes(dn, items)` | `modifyAttributes(context)` |
| Handling ACL, schema, conflicts | Server decides | **Server still decides** |

Do not view the adapter as always superior to the manual API. Choose the approach matching the number of fields, data preconditions, and concurrency needs of the application.

## 11. One LDAP Modify Is Atomic, But Lookup + Modify Is Not Automatically a Transaction

Under LDAP semantics, the list of changes in **a single Modify request on a single entry** is processed sequentially and atomically: if one change is invalid, the server must not leave the entry partially modified by that request.

Example:

~~~text
One request:
- Replace mail
- Add telephoneNumber
- Remove description=training

If all valid: apply all three.
If one part is invalid: the request must fail atomically.
~~~

However:

~~~text
lookupContext(dn)          <-- read at time T1
setAttributeValue(...)     <-- mutate adapter on client
modifyAttributes(context)  <-- send Modify at time T2
~~~

Between **T1** and **T2**, another client may edit that entry. The adapter typically computes the delta relative to baseline T1, which **does not guarantee protection against lost updates** under concurrent writes, especially for full-set replacements.

### 11.1. Choosing a Business-Appropriate Concurrency Strategy

Options worth considering:

- Use small add/remove value operations instead of replacing the entire multi-valued attribute when appropriate.
- Re-read data and check business invariants before/after sending.
- Use an LDAP assertion control or server-supported versioning mechanism if true concurrency preconditions must be enforced.
- Avoid assuming a sequence of operations across multiple entries will roll back together.
- If the connection drops after sending Modify, **re-read state before retrying**, because the server may have applied the change while the client missed the response.

Do not run two concurrent updates on a test entry once and treat a passing run as proof that the delta algorithm is always concurrency-safe.

## 12. Schema and Access Permissions: The Adapter Does Not Bypass the LDAP Server

A `ModificationItem[]` array that is structurally valid in Java can still be rejected by the LDAP server.

| Common LDAP code | Name | Case to examine |
| --- | --- | --- |
| **16** | `noSuchAttribute` | Deleting a non-existent value/attribute |
| **17** | `undefinedAttributeType` | Attribute type not defined in schema |
| **19** | `constraintViolation` | Constraint violation, e.g., single-valued attribute |
| **20** | `attributeOrValueExists` | Adding a duplicate value |
| **21** | `invalidAttributeSyntax` | Value has invalid syntax |
| **32** | `noSuchObject` | Target/base DN does not exist or is hidden |
| **50** | `insufficientAccessRights` | Bind identity lacks edit permission |
| **53** | `unwillingToPerform` | Server refuses per policy |
| **65** | `objectClassViolation` | Operation causes entry to violate MUST/MAY/objectClass |
| **67** | `notAllowedOnRDN` | Editing an RDN value in a disallowed manner |

Actual messages and codes depend on the LDAP server and security policy. Some servers mask permission details; do not assume every `noSuchObject` means the DN truly does not exist.

### 12.1. Distinguishing Adapter Errors from Server Errors

- **No ModificationItem:** the tracker may not have detected any change; do not assume "the server updated."
- **Adapter throws an exception when mutating state:** may be invalid data/type, null, or a Java-layer precondition.
- **Modify rejected by server:** may be due to ACLs, schema, attribute values, DN, or server policy.
- **TLS/bind/timeout errors:** infrastructure errors; there is no basis to conclude whether values were updated if the response was lost after sending the request.

Spring LDAP translates many JNDI exceptions into Spring LDAP runtime exceptions. Classify them so the service/API responds appropriately, rather than catching everything and returning success or "not found."

### 12.2. Least Privilege

`ContextSource.getReadWriteContext()` does not grant write permissions on its own; permissions depend on the bind DN and LDAP server ACLs. Applications that only perform lookups can use a reader account. Update features should use an editor account allowed to modify **only the specific OUs and attributes** permitted by business logic.

An endpoint letting clients pick arbitrary attribute names and calling `setAttributeValue(name, value)` is a risky design. Enforce an explicit allowlist, user authorization checks, and schema validation, avoiding unapproved edits to `objectClass`, sensitive attributes, or group data.

## 13. Testing How the Adapter Generates ModificationItems

There are two testing levels: **unit tests** for adapter/builder logic, and **integration tests** to prove the LDAP server executes the update.

### 13.1. A Complete Integration Test

Suppose the project has an `LdapTemplate` bean pointing to a test LDAP server and a schema-valid entry `uid=training-01,ou=people,...` has been created:

~~~java
import javax.naming.Name;
import javax.naming.directory.ModificationItem;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.junit.jupiter.api.Assertions.*;

class AdapterModificationIntegrationTest {

    private final LdapTemplate template;

    // Project test fixture/Spring Test supplies template.
    AdapterModificationIntegrationTest(LdapTemplate template) {
        this.template = template;
    }

    @Test
    void updatesMailThroughAdapter() {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "training-01")
                .build();

        DirContextOperations context = template.lookupContext(dn);

        context.setAttributeValue(
                "mail", "training-01-new@example.org");

        ModificationItem[] items = context.getModificationItems();
        assertTrue(items.length > 0);

        template.modifyAttributes(context);

        DirContextOperations after = template.lookupContext(dn);
        assertEquals(
                "training-01-new@example.org",
                after.getStringAttribute("mail")
        );
    }
}
~~~

This is a **test skeleton**; it requires a test fixture/Spring Test setup providing `LdapTemplate` and a real LDAP server, as well as creating/cleaning up test entry data. Do not assume the JUnit constructor in the example will be injected automatically without the corresponding test configuration.

Tests must ensure the initial dataset's `mail` value **differs** from the value being set; otherwise `items.length > 0` might not reflect the intended test condition. Initialize fixed baseline values or reset the entry before each case.

### 13.2. Scenarios to Verify

| Scenario | Input | Verification outcome |
| --- | --- | --- |
| No edits | Lookup, immediately call `getModificationItems()` | No delta to send |
| Replace mail | Old mail differs from new mail | Mail-related modification exists; readback shows new mail |
| Re-set old value | Assign same mail | Observe no-op/delta per version; do not guess from setter name |
| Add new description | Initially no description | After Modify, entry contains new value |
| Add one multi-valued item | Has `active`, add `training` | Keeps old value and adds new value |
| Remove one multi-valued item | Has `active` and `training` | Removes `training`, keeps `active` |
| Replace entire value set | Replace two values with one | Verify exact resulting value set |
| Missing write permission | Bind as reader | Server rejects Modify |
| Invalid schema | Delete MUST attribute | Server rejects; entry remains intact |
| Wrong DN/base | Entry does not exist | Proper DN error, not disguised as empty search result |
| Disconnect after send | Network interruption during test | Re-read state before retrying |
| Direct Attributes API | Edit via `getAttributes()` | Compare tracking with setters; verify avoiding off-contract paths |

### 13.3. Testing Without Depending on Exact Opcode Counts

A test asserting only `items[0].getModificationOp() == DirContext.REPLACE_ATTRIBUTE` can tie itself tightly to one library version's delta algorithm. For business logic, prioritize verifying:

- Which attributes actually changed.
- That unrelated attributes remain intact.
- That multi-valued items are preserved or removed **as requested**.
- Whether the LDAP server returned success or the proper error.
- That the post-update readback is accurate.

You can add opcode-specific tests if the system relies on an explicit `getModificationItems()` output contract and pins the Spring LDAP version; such tests then highlight upgrade risks.

## 14. Practice: Observe the Delta and Update a Test Entry

**Context:** A profile page allows editing email and a set of `description` notes, while preserving the user's `uid`, `cn`, and phone number.

1. Create a schema-valid `training-01` entry in a test OU; prepare `mail` and two `description` values.
2. Configure `LdapContextSource` with certificate-verified LDAPS, `ContextSource.base`, and an editor account permitted to write only inside the test OU.
3. Use `ldapTemplate.lookupContext(dn)` to read the entry into `DirContextOperations`.
4. Call `getModificationItems()` **before making edits**; verify there is no delta to send.
5. Call `setAttributeValue("mail", ...)` with a new email; inspect the `ModificationItem` array and log only **attribute name + operation code**, not the email.
6. Add a `description` value, then remove an old value via the adapter API. Observe the array changes and explain why you shouldn't assume a single fixed opcode without verifying.
7. Call `ldapTemplate.modifyAttributes(context)` **once**; look up again to verify the new email, accurate notes, and untouched unrelated attributes.
8. Try `setAttributeValues` replacing all of `description`; identify the risk of losing a value not shown by the form.
9. Retry the same operation with a read-only reader account; verify the server rejects it and the entry stays unchanged.
10. Attempt to modify a required attribute violating schema in the test directory; confirm the error and the atomicity of a Modify request.
11. Simulate a concurrent update occurring between lookup and modify; explain how to avoid lost updates and why the adapter does not perform optimistic locking on its own.
12. Clean up/remove test data, ensuring no credentials, sensitive DNs, or full entries leak into logs.

### Self-Check Questions

1. How does `lookupContext(dn)` differ from a new adapter used to create an entry?
2. Does calling `setAttributeValue` change data on the LDAP server?
3. What does `getModificationItems()` return, and why should you examine it against the original data?
4. Can you assume `addAttributeValue` always generates exactly one `ADD_ATTRIBUTE`?
5. Why can mutating `getAttributes()` directly prevent the tracker from detecting deltas properly?
6. When does `setAttributeValues` risk losing multi-valued data?
7. Why shouldn't you call both `modifyAttributes` overloads back-to-back for the same update?
8. If an LDAP Modify request is atomic, why do lookup + modify still carry a race condition risk?
9. Which aspects belong to the client-side adapter, and which are decided by schema/ACLs on the LDAP server?
10. Why must you re-read entry state when a connection times out after sending a write request?

## 15. Summary

**`DirContextAdapter` and `DirContextOperations`** let you work with entry attributes in Spring LDAP like a Java object while generating **`ModificationItem[]`** from the changes tracked by the adapter. The standard workflow is **`lookupContext(dn)` → edit via `setAttributeValue`/`setAttributeValues`/`addAttributeValue`/`removeAttributeValue` → inspect `getModificationItems()` → `modifyAttributes(context)`**. Do not guess ADD/REPLACE/REMOVE opcodes solely from setter names and do not bypass tracking by mutating `Attributes` directly. The adapter does not replace checking DNs, schemas, ACLs, least privilege, TLS, multi-valued semantics, or concurrency strategies. Testing both planned modifications and **actual state after Modify** is the way to ensure accurate, safe, and maintainable LDAP updates.
