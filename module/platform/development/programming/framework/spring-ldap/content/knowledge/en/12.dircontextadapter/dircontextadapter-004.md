# setAttributeValue and setAttributeValues in DirContextAdapter

When a Spring LDAP application needs to create or update an entry, modifying attributes directly via JNDI `Attributes`/`ModificationItem` can be verbose: you have to construct the right value types, determine which attributes changed, and send the changes to the LDAP server. **`DirContextAdapter`** provides convenience methods for manipulating attributes, among which **`setAttributeValue(String, Object)`** sets a single value and **`setAttributeValues(String, Object[])`** sets the entire value set of an attribute.

The two methods are easily confused. For example, wanting to **add** a second email to `mail` and calling `setAttributeValue("mail", ...)` resets the attribute to a single value instead of keeping the old ones. Conversely, when creating an entry with multiple `objectClass` values, calling only a single-value setter will not represent the schema structure properly.

This lesson belongs to the **DirContextAdapter** chapter of the **Spring LDAP** module. It focuses on the semantics of setting single vs. multiple values, the flow of creating and updating entries with `LdapTemplate`, the change-tracking mechanism, schema constraints, and how to test operations safely.

After this lesson, you will be able to:

- Distinguish `setAttributeValue`, `setAttributeValues`, `addAttributeValue`, and `removeAttributeValue`.
- Choose the appropriate setter for single-valued or multi-valued attributes per the LDAP schema.
- Create new entries using `DirContextAdapter` and `LdapTemplate.bind(...)`.
- Read an existing entry with `lookupContext(...)`, update attributes, and call `modifyAttributes(...)`.
- Explain `getModificationItems()`, update mode, and the rule that ignores order changes on multi-valued attributes.
- Handle attribute removal, null values, DN typed values, binary attributes, ACL/TLS, and schema errors.
- Write unit tests and integration tests to verify entries after writing.

## 1. Sample Data: An Entry with Single-Valued and Multi-Valued Attributes

Suppose the LDAP server contains this entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
displayName: Lan N.
description: Engineer
mail: lan@example.org
mail: lan.work@example.org
```

This example assumes `ContextSource.base = "dc=example,dc=org"`. When calling Spring LDAP, the entry's DN relative to the base context is `uid=lan,ou=people`.

| Attribute | Value in example | Appropriate manipulation |
| --- | --- | --- |
| `uid` | `lan` | Usually set a single value per application convention |
| `sn` | `Nguyen` | Must remain valid because `person` requires `sn` |
| `displayName` | `Lan N.` | Can be replaced entirely with a single value |
| `description` | `Engineer` | Can hold multiple values per schema, though the example uses one |
| `mail` | Two emails | Use the multi-value setter if you want to replace the **entire set** |
| `objectClass` | Four object class names | Use the multi-value setter when **creating** the entry |

**The valid number of values is decided by the schema**, not by the setter's name. Some LDAP attributes permit multiple values; some are marked `SINGLE-VALUE`. `setAttributeValue` cannot force a multi-valued schema to become single-valued, nor does `setAttributeValues` allow setting multiple values for an attribute restricted to a single value by the schema.

## 2. Where Does DirContextAdapter Fit in Spring LDAP?

`DirContextAdapter` belongs to the `org.springframework.ldap.core` package and implements `DirContextOperations`. It stores attributes along with DN information, provides APIs to read and modify attributes, and can generate a JNDI-compatible list of changes.

```text
Application / Repository
         │
         ├─ Create new ─ new DirContextAdapter(dn)
         │                       │ setAttributeValue(s)
         │                       ▼
         │                LdapTemplate.bind(ctx)
         │
         └─ Update ───── LdapTemplate.lookupContext(dn)
                                 │
                                 ▼
                         DirContextOperations
                         setAttributeValue(s)
                                 │
                                 ▼
                       getModificationItems()
                                 │
                                 ▼
                    LdapTemplate.modifyAttributes(ctx)
                                 │
                                 ▼
                            LDAP server
```

In a typical configuration, Spring LDAP's `DefaultDirObjectFactory` creates a `DirContextAdapter` when looking up or searching an entry. The API returns `DirContextOperations` so code works at the interface level.

Distinguish **changes in the adapter** from **writes to the server**:

1. Calling `setAttributeValue(...)` or `setAttributeValues(...)` changes data on the adapter object.
2. When the adapter is in **update mode**, it tracks differences from the initial attributes to provide `ModificationItem[]`.
3. Only when `ldapTemplate.modifyAttributes(ctx)` (or an appropriate modify API) is called is the LDAP server asked to update.
4. For a new entry, `ldapTemplate.bind(ctx)` creates the entry with the populated attributes; it does not update an existing entry.

**Do not call a setter and assume the LDAP server has already changed.** `DirContextAdapter` is an adapter/state holder for attributes; each setter is not a remote write call.

## 3. The Two Main Methods and Their Different Meanings

### 3.1. setAttributeValue(String name, Object value)

Use when you want to set **a single value** for an attribute:

```java
context.setAttributeValue("displayName", "Lan Nguyen");
context.setAttributeValue("sn", "Nguyen");
```

This means setting the named attribute to the new value. If the attribute previously had multiple values, **do not treat this as adding a value**. For attributes whose existing values must be preserved, be explicit about whether you are replacing everything or adding a single value.

The `value` argument has type `Object` because LDAP/JNDI has string attributes, byte arrays, or DN-typed values. The actual data type must be compatible with the attribute's syntax on the directory server.

### 3.2. setAttributeValues(String name, Object[] values)

Use when you want to set the **entire set of values**:

```java
context.setAttributeValues(
    "mail",
    new String[] {"lan@example.org", "lan.work@example.org"}
);
```

If `mail` currently has `old@example.org`, and the new array **does not contain** that old address, the adapter computes changes so that the desired state is the new set of values. This method is **not an automatic union** between the new array and the old data.

Setting `objectClass` values when creating an entry:

```java
context.setAttributeValues(
    "objectClass",
    new String[] {
        "top",
        "person",
        "organizationalPerson",
        "inetOrgPerson"
    }
);
```

The object classes define schema constraints. With `inetOrgPerson`, the sample dataset includes `cn` and `sn` as required by the `person` class; `uid`, `mail`, and `displayName` are attributes appropriate for the example. Depending on the server, the schema may enforce additional constraints.

### Quick Comparison Table

| API | Intent expressed | Example |
| --- | --- | --- |
| `setAttributeValue(name, value)` | Set one new value for the attribute | Change `displayName` |
| `setAttributeValues(name, values)` | Set the **full value set** of the attribute | Replace two emails with three new emails |
| `addAttributeValue(name, value)` | **Add** one value to an existing attribute | Add an email/group member |
| `removeAttributeValue(name, value)` | **Remove** a specific value | Remove one email, keep others |
| `setAttributeValues(name, emptyArray)` | Remove the attribute from the attribute set | Delete optional `mail` attribute |

> The plural Java name `setAttributeValues` **does not mean** every attribute is stored in ordered form or allows multiple values. Cardinality validity, syntax, object classes, and matching rules are still determined by the LDAP schema/server.

## 4. Distinguishing Full Replacement from Adding/Removing One Value

Initially an entry has:

```ldif
mail: lan@example.org
mail: lan.work@example.org
```

If you want to **replace the entire list** with one address:

```java
context.setAttributeValues("mail", new String[] {
    "lan.new@example.org"
});
```

The desired state after writing is that `mail` only contains `lan.new@example.org`.

If you want to **keep the two old addresses and add one more**:

```java
context.addAttributeValue("mail", "lan.other@example.org");
```

If you want to **remove only** `lan.work@example.org`:

```java
context.removeAttributeValue("mail", "lan.work@example.org");
```

If you call:

```java
// NOT suitable for an "add email" requirement:
context.setAttributeValue("mail", "lan.other@example.org");
```

that is a request to **set the attribute to one value**, not keep existing values and append. This is an easy business bug to introduce when a UI screen sends only the changed slice while the adapter is treated like an "append" operation.

**Choose behavior according to the API contract**:

- **PUT/replace** style: client sends the full desired email list → use `setAttributeValues`.
- **Add one** style: client sends one email to add → use `addAttributeValue`.
- **Remove one** style: client sends one email to remove → use `removeAttributeValue`.

Do not infer that missing list items mean "delete" when the client only sends partial values. The boundary between **no update**, **replace all**, and **delete attribute** must be clearly defined at the business layer.

## 5. Removing an Attribute: Empty Array and Null

Per the contract of `DirContextAdapter.setAttributeValues`, if the array argument is `null` or has **length 0**, the corresponding attribute is removed from the adapter's state:

```java
// Explicit way to remove all mail values:
context.setAttributeValues("mail", new String[0]);

// Also requests attribute removal per setAttributeValues contract:
context.setAttributeValues("mail", (Object[]) null);
```

When the adapter is a looked-up entry in update mode, this change is included in the modification list to send to the server upon `modifyAttributes`. **Deleting an optional attribute differs from setting it to an empty string**:

```java
// Not the way to represent "attribute no longer exists":
context.setAttributeValue("displayName", "");
```

An empty string may be invalid under LDAP syntax, rejected by the server, or carry a different meaning from an absent attribute. Do not use it in place of removal.

For `setAttributeValue(name, null)`, do not rely on unverified assumptions that every version/provider handles it identically. If business logic needs to delete an attribute, using **`setAttributeValues(name, new Object[0])`** is explicit, documented in the API, and easy to test.

**Do not delete required attributes** like `person`'s `cn`/`sn` just because a form submitted an empty value. The server may return a schema/objectClass error and the entry will not be updated as expected.

## 6. Creating a New Entry with setAttributeValue(s) and bind

Example of creating a new user in `ou=people,dc=example,dc=org`. Assume `ContextSource.base = "dc=example,dc=org"` and the parent entry `ou=people` already exists.

```java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PeopleWriter {
    private final LdapTemplate ldapTemplate;

    public PeopleWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createPerson(
            String uid, String commonName, String surname,
            String[] emails) {

        if (uid == null || uid.isBlank()
                || commonName == null || commonName.isBlank()
                || surname == null || surname.isBlank()) {
            throw new IllegalArgumentException(
                "uid, commonName and surname are required");
        }
        if (emails == null) {
            throw new IllegalArgumentException("emails must not be null");
        }

        Name dn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", uid)
            .build();

        DirContextAdapter context = new DirContextAdapter(dn);
        context.setAttributeValues("objectClass", new String[] {
            "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        context.setAttributeValue("uid", uid);
        context.setAttributeValue("cn", commonName);
        context.setAttributeValue("sn", surname);
        if (emails.length > 0) {
            context.setAttributeValues("mail", emails);
        }

        ldapTemplate.bind(context);
    }
}
```

Key points to understand:

1. `LdapNameBuilder` constructs a well-formed DN and escapes RDN values (e.g., a `uid` containing commas). Avoid uncontrolled string concatenation for DNs.
2. `new DirContextAdapter(dn)` creates an adapter for a **new entry**. Here, setters prepare the attribute set for `bind`.
3. `setAttributeValues("objectClass", ...)` sets the relevant object classes. This is a multi-valued attribute.
4. `setAttributeValue` sets a single value for `uid`, `cn`, and `sn` on the sample entry.
5. `setAttributeValues("mail", emails)` sets all emails if the array is non-empty. Since `mail` is optional in this example, an empty array means **do not add the mail attribute** upon creation.
6. **`ldapTemplate.bind(context)`** is what actually submits the entry creation request. If the DN already exists or schema/ACL disallows it, the server returns an appropriate error.

**The example is only an entry-creation operation.** Production applications need input validation (format/length limits, duplicates, size), an account authorized to create entries in the target OU, TLS, and error-handling/monitoring mechanisms.

### Do Not Mistake "Called Setters" for "Sent Bind"

You can create a `DirContextAdapter`, populate dozens of attributes, and never call `bind`: the LDAP server at that point **does not have the new entry**. Likewise, if `bind` fails, do not report success merely because the preceding setters ran without throwing an exception.

## 7. Updating an Existing Entry with lookupContext and modifyAttributes

For an entry already on the server, the workflow is:

```text
1. Determine the exact DN
         ↓
2. ldapTemplate.lookupContext(dn)
         ↓
3. setAttributeValue(s) on context in update mode
         ↓
4. Context records ModificationItem[]
         ↓
5. ldapTemplate.modifyAttributes(context)
         ↓
6. Re-read entry to verify when needed
```

Java example updating display name and **replacing all** emails:

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonUpdateRepository {
    private final LdapTemplate ldapTemplate;

    public PersonUpdateRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void replaceProfile(
            String uid, String newDisplayName, String[] desiredEmails) {

        if (newDisplayName == null || newDisplayName.isBlank()) {
            throw new IllegalArgumentException("displayName is required");
        }
        if (desiredEmails == null) {
            throw new IllegalArgumentException(
                "desiredEmails must be supplied, even when empty");
        }

        Name dn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", uid)
            .build();

        // Read existing entry and establish baseline for modification tracking.
        DirContextOperations context = ldapTemplate.lookupContext(dn);

        context.setAttributeValue("displayName", newDisplayName);
        context.setAttributeValues("mail", desiredEmails);

        // Send changes computed by the adapter to the server.
        ldapTemplate.modifyAttributes(context);
    }
}
```

In the method above, the business contract is **replace the entire email profile**:

- `desiredEmails = {"new@example.org"}` → only the new address remains (if accepted by the server).
- `desiredEmails = {}` → removes the `mail` attribute.
- `desiredEmails = null` → **rejected at the application layer**; avoids accidentally wiping mail when the caller omits the field.

If the business logic only wants to **append one email**, use `context.addAttributeValue("mail", email)` instead of `setAttributeValues(...)`.

**Important:** `lookupContext(dn)` fetches the entry in a change-trackable form; in Spring LDAP's default configuration, the looked-up entry's adapter is in update mode. If you manually instantiate an adapter from existing data to pass to `modifyAttributes`, you must verify the DN and enable `setUpdateMode(true)` properly; do not simply create `new DirContextAdapter(dn)` and treat it as an entry read from the server.

## 8. Change Tracking Mechanism and ModificationItem[]

A major strength of `DirContextAdapter` is computing **attribute diffs**. For an entry in update mode, the adapter records edits and produces a `javax.naming.directory.ModificationItem[]`:

```java
DirContextOperations context = ldapTemplate.lookupContext(dn);
context.setAttributeValue("displayName", "Lan Nguyen");
context.setAttributeValues("mail", new String[] {
    "lan@example.org", "lan.new@example.org"
});

ModificationItem[] changes = context.getModificationItems();
// The changes array describes the pending modifications to send to the server.

ldapTemplate.modifyAttributes(context);
```

This snippet assumes a class/method that already has `ldapTemplate` and `dn`, and requires importing `javax.naming.directory.ModificationItem`. Treat `changes` as a **description of pending changes**, and do not assert that the array always contains one `REPLACE_ATTRIBUTE` item per setter.

Depending on old and new data, the adapter may generate:

| JNDI ModificationItem Type | Meaning |
| --- | --- |
| `DirContext.ADD_ATTRIBUTE` | Add values/attribute |
| `DirContext.REMOVE_ATTRIBUTE` | Remove values/attribute |
| `DirContext.REPLACE_ATTRIBUTE` | Replace attribute's value set |

If the new value does not differ from the current value, the adapter may **generate no modification** for that attribute. For multi-valued attributes, it may compute **additions or removals for only the changed values**, rather than replacing the entire attribute. Exact diff calculation depends on attribute types, equality semantics, and adapter configuration.

Therefore, unit tests should verify the **desired state** and only assert modification types/counts when explicitly guaranteed by the API. Do not write business logic that depends on every setter always generating exactly one `ModificationItem`.

### Update Mode vs. New-Entry Mode

| State | Characteristics |
| --- | --- |
| **New entry / bind** | Build the initial attribute set with setters, then call `bind` |
| **Existing entry / modify** | Read baseline, enable update mode, setters are compared against prior values to compute diffs |

Calling `setUpdateMode(true)` on an object **does not automatically load old data** from the server. To update an existing entry via diff tracking, the best starting point is usually `lookupContext(dn)`.

A method named `update()` on the adapter re-synchronizes internal state and discards computed modifications; **do not confuse** it with an LDAP server update call. Remote writes must go through `modifyAttributes(...)` or an equivalent modify API.

## 9. Multi-Valued Attribute Ordering and orderMatters

Multi-valued LDAP attributes **usually do not guarantee order**. For example:

```ldif
mail: lan@example.org
mail: lan.work@example.org
```

If the application merely swaps the order of the two elements:

```java
context.setAttributeValues("mail", new String[] {
    "lan.work@example.org", "lan@example.org"
});
```

Under the default contract of `setAttributeValues(name, values)`, **reordering alone produces no change** when the adapter compares values in update mode. That matches the semantics of an unordered value set.

Spring LDAP also provides an overload:

```java
context.setAttributeValues(
    "mail",
    new String[] {"lan.work@example.org", "lan@example.org"},
    true // orderMatters
);
```

When `orderMatters = true`, the adapter records a change even if only the order changed. **This does not guarantee the LDAP server will store or return values in the new order**, nor does it turn a standard LDAP attribute into a schema-enforced ordered list.

For `mail` or `cn`, the default `orderMatters = false` is usually better. If business logic requires a primary email, explicitly model that attribute or priority state; do not pick the "first element" after reading from the directory.

## 10. Attributes Containing DNs and Name-Based Comparison

Some attributes, such as `member` in many group schemas, contain **DNs of other entries**. DN strings can differ in casing or escaping while still representing the same name under DN rules.

`DirContextAdapter` supports `javax.naming.Name` values in setters/add/remove methods and uses **DN comparison semantics** when computing changes. Illustrative example:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapUtils;

Name memberDn = LdapUtils.newLdapName(
    "uid=lan,ou=people,dc=example,dc=org");

groupContext.addAttributeValue("member", memberDn);
```

Here `groupContext` is a `DirContextOperations` obtained from the group entry. The API can recognize a DN written differently yet equivalent in name, thereby reducing the risk of adding duplicate values due to formatting differences.

However:

- The `member` attribute name and the group's object class must be valid per the LDAP server's schema.
- Passing `Name` aids DN comparison; it **does not guarantee** the referenced entry exists or that the caller has permission to modify the group.
- If stored data is not a valid DN string, some typed `Name` comparisons can throw `IllegalArgumentException`.
- The DN inside `member` is an **attribute value**, distinct from the DN of the group entry itself.

Do not use plain Java string comparison to enforce DN equality rules where name accuracy matters.

## 11. Binary Attributes and Object Types

Both setters accept `Object`/`Object[]`, so they are not limited to strings. For instance, the `jpegPhoto` attribute can hold binary data:

```java
byte[] photoBytes = loadValidatedPhotoBytes();
context.setAttributeValue("jpegPhoto", photoBytes.clone());
```

This snippet assumes an application-implemented `loadValidatedPhotoBytes()` method; it is not a built-in Spring LDAP API.

**One `byte[]` is one binary value**, not one byte per attribute value. You must verify:

1. Does the schema allow the `jpegPhoto` attribute and the proper object class?
2. Does the JNDI provider return/accept `byte[]` as expected?
3. Has the image data been validated for format, size, and access permissions?
4. Is a defensive copy needed when passing or storing a mutable array?
5. Are byte arrays or personal data being unnecessarily logged?

Do not arbitrarily convert photos to `String` or include large binary attributes in every profile-read query. Likewise, numeric, timestamp, or DN attributes must follow their respective LDAP syntaxes and matching rules.

## 12. Schema, DN, ACLs, and Update Limitations

**Setters on the adapter do not bypass LDAP server constraints.** For example:

- `objectClass` values must be compatible with each other and with the entry's MUST/MAY attributes.
- `SINGLE-VALUE` disallows storing multiple values as a list.
- Removing a required attribute can trigger a schema error.
- RDN values require special handling when renaming an entry.
- ACLs may allow reading while **forbidding modify/bind**.
- Operational or server-managed attributes may be rejected if a client attempts to write them.

### Do Not Use Setters to Rename an Entry

If the DN is `uid=lan,ou=people,dc=example,dc=org`, changing:

```java
context.setAttributeValue("uid", "lan2");
```

**does not automatically rename the entry** to `uid=lan2,ou=people,...`. Changing a DN/RDN requires an appropriate rename/modrdn operation, such as `LdapTemplate.rename(...)`, while respecting the server's RDN preservation constraints. Do not use setters as an entry-relocation mechanism.

### Beware of Incomplete Read Data

If an adapter is built from a lookup/search returning only **a subset of attributes**, unloaded data may be interpreted as absent from the baseline. Deleting or diffing operational/server-managed attributes may not generate expected modifications or may fail on write.

Before modifying an attribute:

1. Ensure the entry is looked up with all attributes relevant to the operation.
2. Verify read and write permissions of the bind account.
3. Do not conclude an attribute "does not exist" merely because projection/ACLs omitted it.
4. For operational attributes requiring special handling, consider a lookup overload requesting specific attributes or constructing explicit `ModificationItem[]` per the API contract.

### Connections and Operational Characteristics

Use **LDAPS or StartTLS** with verified certificates, protect bind credentials, and scope write permissions by OU/attribute. Do not log passwords, sensitive DNs, photos, or profile data without a business justification.

A single `modifyAttributes(context)` call submits the entry's changes under LDAP Modify semantics. However, **multiple modify calls across multiple entries do not form an automatic distributed transaction**. If updates must be coordinated across multiple entries or external systems, design appropriate error handling/retries; do not treat local adapter changes as proof the server committed.

## 13. Unit Testing Setters and the Diff Mechanism

`DirContextAdapter` methods can be unit tested **without an LDAP server** using JNDI `BasicAttributes` and JUnit 5. Below are API-focused tests without network mocking:

```java
import static org.junit.jupiter.api.Assertions.*;

import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.support.LdapNameBuilder;

class DirContextAdapterSetterTest {

    private Name dn() {
        return LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", "lan")
            .build();
    }

    @Test
    void setSingleValueChangesLocalAttribute() {
        DirContextAdapter ctx = new DirContextAdapter(dn());

        ctx.setAttributeValue("displayName", "Lan Nguyen");

        assertEquals("Lan Nguyen",
            ctx.getStringAttribute("displayName"));
    }

    @Test
    void setMultipleValuesKeepsAllValues() {
        DirContextAdapter ctx = new DirContextAdapter(dn());

        ctx.setAttributeValues("mail", new String[] {
            "lan@example.org", "lan.work@example.org"
        });

        assertEquals(
            2, ctx.getStringAttributes("mail").length);
    }

    @Test
    void changingAttributeInUpdateModeCreatesModifications() {
        Attributes attrs = new BasicAttributes(true);
        attrs.put("displayName", "Old Name");

        DirContextAdapter ctx = new DirContextAdapter(attrs, dn());
        ctx.setUpdateMode(true);

        ctx.setAttributeValue("displayName", "New Name");

        assertEquals("New Name",
            ctx.getStringAttribute("displayName"));
        assertTrue(ctx.getModificationItems().length > 0);
    }

    @Test
    void reorderingUnorderedValuesIsNotAChange() {
        Attributes attrs = new BasicAttributes(true);
        Attribute mail = new BasicAttribute("mail");
        mail.add("lan@example.org");
        mail.add("lan.work@example.org");
        attrs.put(mail);

        DirContextAdapter ctx = new DirContextAdapter(attrs, dn());
        ctx.setUpdateMode(true);
        ctx.setAttributeValues("mail", new String[] {
            "lan.work@example.org", "lan@example.org"
        });

        assertEquals(0, ctx.getModificationItems().length);
    }

    @Test
    void emptyArrayRemovesOptionalAttributeLocally() {
        DirContextAdapter ctx = new DirContextAdapter(dn());
        ctx.setAttributeValue("description", "Engineer");

        ctx.setAttributeValues("description", new String[0]);

        assertFalse(ctx.attributeExists("description"));
    }
}
```

Meaning:

- The first test confirms the setter updates the **in-memory object**, not that LDAP received the data.
- The second test confirms `setAttributeValues` stores a multi-element value set.
- The third test constructs an adapter with initial data, enables update mode, and verifies modifications exist when a value changes.
- The fourth test confirms that **reordering** multi-valued items is not treated as a change by default.
- The fifth test checks removing an optional attribute via an empty array.

If using a different Spring LDAP or Java version, run tests against the project's actual dependencies. These unit tests **do not replace** testing schema, ACLs, connectivity, and data against an LDAP server.

## 14. Integration Testing with a Test Directory

Prepare a test LDAP server or embedded LDAP with an appropriate schema, parent entry `ou=people,dc=example,dc=org`, and a bind account authorized to operate on the test branch. An integration test suite should include:

1. **Create:** call `ldapTemplate.bind(ctx)` with multi-valued `objectClass`, `cn`, `sn`, `uid`; look up again and verify the entry exists.
2. **Replace single:** update `displayName` with `setAttributeValue` then `modifyAttributes`; re-read the new value.
3. **Replace multi:** replace two emails with one email; verify the old email is gone.
4. **Add one:** use `addAttributeValue("mail", ...)` and verify old emails are retained.
5. **Remove one:** use `removeAttributeValue`; verify only the selected value is removed.
6. **Remove entire optional attribute:** use `setAttributeValues("mail", new String[0])` then modify; verify `mail` is absent.
7. **Schema:** try setting multiple values on a `SINGLE-VALUE` attribute or removing `sn`; the server must enforce constraints and return an appropriate error.
8. **DN:** changing `uid` via a setter must not be expected to rename the DN; test renaming with the proper API in a separate test.
9. **ACL/TLS:** a read-only user must not be able to modify entries; invalid TLS certificates/bind credentials must fail and never report a successful write.
10. **Order:** changing the position of email values must not be used to test returned order; compare as **value sets**.

When testing error cases, use only **non-production** OUs and data. Do not attempt to write to a shared directory or run schema-breaking tests on real data.

## 15. Common Errors and Diagnostics

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Wanted to add an email, but old emails disappeared | Used `setAttributeValue` or `setAttributeValues` with an incomplete set | Use `addAttributeValue` or pass the full value set |
| Lookup after setter still shows old data | Forgot `modifyAttributes` or `bind` failed | Separate local changes from server writes |
| `getModificationItems()` is empty | Value unchanged, multi-value reordered, or adapter not in update mode | Check baseline, mode, and before/after values |
| Cannot change `sn`/`cn` | Schema/RDN/ACL disallows changing it that way | Check MUST attributes, RDN, and permissions |
| Set `""` to delete attribute, but server rejected | Empty string differs from absent attribute | Use `setAttributeValues(name, new Object[0])` for optional attributes |
| Deleting attribute with empty array had no expected effect | Attribute not loaded in baseline or server-managed | Check projection/ACLs, consider `ModificationItem` |
| Reordering `mail` was not persisted | `setAttributeValues` ignores order by default | Usually expected behavior; do not assume LDAP stores order |
| Added member with same DN but different formatting | DN values should be compared by name semantics | Use `Name` typed values where appropriate |
| `setAttributeValue("uid", ...)` did not change DN | Setter is not a rename operation | Use rename/modrdn API |
| Update fails even though account can read entry | Read permission does not imply write permission | Check ACLs for the attribute/OU |
| Bind fails even though attributes look right | Missing parent entry, duplicate DN, schema missing object class/MUST | Check DIT, schema, and LDAP error code |
| Changing `objectClass` broke required attributes | Reset an invalid `objectClass` list | Do not update blindly; understand the schema first |

One bug needing special attention in form integration: **distinguishing an omitted field from an explicitly cleared field**. For a profile patch request, do not call `setAttributeValues("mail", new String[0])` just because the request lacks a `mail` key. Doing so would **wipe all emails** when the application actually intended to leave them untouched.

## 16. Self-Check Exercise

Given the entry:

```ldif
dn: uid=mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Mai Pham
sn: Pham
displayName: Mai P.
mail: mai@example.org
mail: mai.team@example.org
```

Assume `ContextSource.base = "dc=example,dc=org"` and you obtained `DirContextOperations ctx = ldapTemplate.lookupContext(dn)`, where `dn = uid=mai,ou=people`.

**Question 1.** To change `displayName` to `Mai Pham`, which method should you use?

**Question 2.** To keep the existing emails and add `mai.new@example.org`, which method should you use?

**Question 3.** To replace both old emails with strictly `mai.primary@example.org`, which method should you use?

**Question 4.** To completely delete the `mail` attribute, what is the clearest call?

**Question 5.** After calling setters on `ctx`, what step is still missing to send the changes to the LDAP server?

**Question 6.** Why shouldn't you call `setAttributeValue("uid", "mai2")` to change the DN?

**Question 7.** When resetting `objectClass`, why must you keep classes and attributes compliant with the schema?

**Question 8.** If you swap the positions of two emails using the default `setAttributeValues`, should a modification be generated?

**Question 9.** When `mail` was not returned during lookup, can you conclude the entry has no emails to delete?

**Question 10.** Does an in-memory unit test using `DirContextAdapter` prove the LDAP server will accept the attribute edit?

### Answers and Explanations

1. `ctx.setAttributeValue("displayName", "Mai Pham")`: sets a single new value.
2. `ctx.addAttributeValue("mail", "mai.new@example.org")`: adds one value without replacing the whole set.
3. `ctx.setAttributeValues("mail", new String[] {"mai.primary@example.org"})`: sets the full new value set.
4. `ctx.setAttributeValues("mail", new String[0])`: requests removal of an optional attribute.
5. Call `ldapTemplate.modifyAttributes(ctx)`; setters only prepare changes inside the adapter.
6. Changing an attribute value does not automatically change the RDN/DN; rename/modrdn requires a dedicated API and schema compliance.
7. The schema defines objectClass/MUST/MAY; accidental removal can make the entry invalid and rejected by the server.
8. No; the default overload ignores order-only differences. Multi-valued LDAP attributes generally have no guaranteed order.
9. No. The attribute might have been excluded from the projection or hidden by ACLs; verify data and permissions before deleting.
10. No. Unit tests only verify Java adapter behavior; you must run integration tests on a representative server to verify schema, ACLs, and TLS.

## 17. Summary and References

**`setAttributeValue`** sets a single new value for an attribute; **`setAttributeValues`** sets the **entire value set**. When adding or removing an individual value, use `addAttributeValue` or `removeAttributeValue` instead of accidentally replacing the whole set. Passing an empty array to `setAttributeValues` is an explicit way to delete an optional attribute, while null values from forms must be handled according to the business contract.

In Spring LDAP, `DirContextAdapter` holds attributes and helps compute `ModificationItem[]` in update mode. Creating a new entry requires `bind`, whereas updating an already-read entry requires `lookupContext` → setters → `modifyAttributes`. Data writes remain subject to schema constraints, ACLs, DN/RDN rules, attribute types, TLS, and LDAP server behavior.

Official references:

- [Spring LDAP — Simplifying Attribute Access and Manipulation with DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html): creating entries, updating, and modification calculation.
- [Spring LDAP — DirContextAdapter API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextAdapter.html): `setAttributeValue`, `setAttributeValues`, update mode, and `getModificationItems`.
- [Spring LDAP — DirContextOperations API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextOperations.html): methods to modify and retrieve attributes on a context.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `bind`, `lookupContext`, and `modifyAttributes`.
- [Spring LDAP — Pooling and Connection Security](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, secure connections, and resource management.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): schema, objectClass, attribute types, and syntaxes.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Bind, Add, Modify, ModifyDN, and server errors.
