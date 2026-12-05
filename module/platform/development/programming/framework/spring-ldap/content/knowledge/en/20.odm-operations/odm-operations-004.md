# Updating Objects and Detecting Attribute Changes in Spring LDAP ODM

In Spring LDAP, **Object-Directory Mapping (ODM)** maps an LDAP entry to an annotated Java object and writes changes back to the directory through `LdapTemplate.update(Object)`. For instance, an employee changes their display name, HR updates a description, or an admin system adds an email address. With ODM, developers modify fields on a Java object and call `update` instead of manually assembling individual `ModificationItem` instances.

However, **attribute change detection** in ODM must be understood accurately. `LdapTemplate.update` **reads the entry's current state from LDAP**, compares it with the values mapped from the object, and computes the required modification operations. It does not operate like a JPA/Hibernate persistence context that tracks every setter call on a managed object. Therefore, passing an object containing only a few fields or using a stale object under concurrent writes can produce unintended changes.

This lesson belongs to the **ODM operations** chapter and focuses on the update workflow, how to determine which attributes actually differ, mapping rules to watch out for, and how to test to update directory data safely.

## 1. From LDAP Entry to Java Object

Suppose the directory has the entry:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Nguyen
sn: Nguyen
description: Backend developer
mail: an.work@example.org
mail: an.personal@example.org
~~~

The application wants to change `description` to `Senior backend developer` while keeping the name and both emails intact. Using JNDI, a developer might construct a `ModificationItem` with `REPLACE_ATTRIBUTE`. With ODM, one can write:

~~~java
EmployeeEntry person = ldapTemplate.findByDn(dn, EmployeeEntry.class);
person.setDescription("Senior backend developer");
ldapTemplate.update(person);
~~~

When the DN does not change, Spring LDAP's update mechanism uses the current data in the directory and the mapped fields to generate corresponding `ModificationItem`s. This is a valuable convenience, but you must distinguish between **values placed in the object** and **values that actually changed on the server**.

## 2. How `LdapTemplate.update` Works

Spring LDAP provides ODM operations via `LdapOperations` / `LdapTemplate`:

| API | Role |
| --- | --- |
| `findByDn(Name, Class<T>)` | Reads an entry by DN and maps it to an entity |
| `find(LdapQuery, Class<T>)` | Searches for multiple entities via an LDAP query |
| `create(Object)` | Creates an LDAP entry from an entity |
| `update(Object)` | Updates an existing entry based on ODM metadata |
| `delete(Object)` | Deletes the entry identified by the entity |

According to the `LdapTemplate.update(Object)` JavaDoc, along the **standard update path when the DN is unchanged**, the flow can be visualized as:

~~~mermaid
flowchart TD
    A["Java entity with desired fields"] --> B["Determine DN from @Id or @DnAttribute"]
    B --> C{"Does computed DN differ from current DN?"}
    C -->|No| D["Read current entry from LDAP"]
    D --> E["ODM maps fields to desired attributes"]
    E --> F["Compare with freshly read LDAP state"]
    F --> G["Generate ModificationItems for differences"]
    G --> H["Send modifyAttributes to LDAP server"]
    C -->|Yes| I["Move-entry branch per ODM mechanism"]
    I --> J["Consider unbind/bind and specific risks"]
~~~

Practical takeaways:

1. **The Java object does not hold an automatic "original snapshot" to mark dirty fields like JPA.** Comparison happens against data re-read from the directory during `update`.
2. **Only ODM-managed fields participate in mapping.** `@Transient` excludes a field from persistence; `@Attribute` specifies the LDAP attribute name when it differs from the field name.
3. **Not every field modified via a setter is guaranteed to produce an LDAP change.** If the desired value already equals the server value, the diff calculator may skip generating a modification for that field.
4. **The array of modifications is an implementation detail, not a "one setter equals one REPLACE" contract.** For multi-valued attributes, the algorithm may examine the value set and compute corresponding changes.
5. **DNs have special rules.** If `@DnAttribute` is configured to compute the DN and the computed DN differs from `@Id`, the JavaDoc describes a **move branch via unbind then bind**. That is a different flow from regular attribute modification.

Spring LDAP handles this mechanism via `ObjectDirectoryMapper`, `DirContextAdapter`/`DirContextOperations`, and `LdapTemplate`'s modify methods. Do not interpret a single `update` call as a multi-entry transaction or optimistic locking.

## 3. Defining a Clear ODM Entity

A minimal entity must have `@Entry` and `@Id`. The example below also uses `@Attribute` to map exact LDAP names and `@Transient` for a UI-only field.

~~~java
import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

@Entry(
    base = "ou=people",
    objectClasses = {
        "inetOrgPerson", "organizationalPerson", "person", "top"
    }
)
public class EmployeeEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "description")
    private String description;

    @Attribute(name = "mail")
    private Set<String> emails;

    @Transient
    private boolean selectedInUi;

    public EmployeeEntry() {
    }

    public Name getDn() {
        return dn;
    }

    public void setDn(Name dn) {
        this.dn = dn;
    }

    public String getUid() {
        return uid;
    }

    public void setUid(String uid) {
        this.uid = uid;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getSurname() {
        return surname;
    }

    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getDescription() {
        return description;
    }

    public void setDescription(String description) {
        this.description = description;
    }

    public Set<String> getEmails() {
        return emails;
    }

    public void setEmails(Set<String> emails) {
        this.emails = emails;
    }

    public boolean isSelectedInUi() {
        return selectedInUi;
    }

    public void setSelectedInUi(boolean selectedInUi) {
        this.selectedInUi = selectedInUi;
    }
}
~~~

Points to understand:

- `@Id` stores the DN with type `javax.naming.Name`. If `ContextSource` sets base `dc=example,dc=org`, the DN passed to `LdapTemplate` is typically a **relative** DN such as `uid=an,ou=people`.
- `@Entry(objectClasses = ...)` declares the object classes within the mapping's scope. Include classes covering the attributes you intend to manage, chosen according to the server's actual schema.
- Java name `fullName` maps to LDAP `cn`, and `emails` maps to `mail`. Without `@Attribute`, Spring LDAP normally defaults to using the field name as the LDAP attribute name.
- `selectedInUi` is not written to LDAP because it carries `@Transient`.
- `Set<String>` fits multi-valued `mail` well because the order of LDAP attribute values usually carries no meaning. Verify converter support for the collection type in your Spring LDAP version.

The example avoids using `@DnAttribute` for the DN to prevent accidentally triggering a move operation when only updating attributes.

## 4. Complete Example: Read, Modify, and Update

The service below accepts a UID from business logic, reads the entity before updating `description`, calls `update`, and reads it back to confirm the value. It assumes `ContextSource` has base DN `dc=example,dc=org`, connects over TLS, and uses a bind account with read/write rights under `ou=people`.

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class EmployeeDirectoryService {

    private final LdapTemplate ldapTemplate;

    public EmployeeDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public EmployeeEntry changeDescription(
            String uid, String newDescription) {

        if (newDescription == null || newDescription.isBlank()) {
            throw new IllegalArgumentException("description must not be blank");
        }

        Name dn = userDn(uid);
        EmployeeEntry person =
            ldapTemplate.findByDn(dn, EmployeeEntry.class);

        person.setDescription(newDescription);
        ldapTemplate.update(person);

        // Confirm the observed state after update.
        EmployeeEntry confirmed =
            ldapTemplate.findByDn(dn, EmployeeEntry.class);
        if (!newDescription.equals(confirmed.getDescription())) {
            throw new IllegalStateException(
                "LDAP update was called but read-back value does not match"
            );
        }
        return confirmed;
    }

    private static Name userDn(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }
        return LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", uid)
            .build();
    }
}
~~~

When `findByDn` or `update` fails (e.g., DN does not exist, insufficient permissions, schema violation, TLS failure), `LdapTemplate` throws the corresponding exception; the application must handle it at the business layer. `update` returns `void`, so reading back is an **optional verification step depending on needs**, not an absolute guarantee that no other process modified the data after the read. With replication, a read might hit a lagging replica.

To **delete an optional `description`**, use a dedicated workflow that sets that field to `null` and updates, after confirming the mapping/schema and how your version handles `null` conversion. Never implicitly turn a blank string or an omitted request field into a delete command.

## 5. Change Detection: "Java Value Differs from Current LDAP Value"

Suppose the LDAP state when `update` reads the entry is:

~~~text
cn          = An Nguyen
description = Backend developer
mail        = {an.work@example.org, an.personal@example.org}
~~~

Planned changes to the object:

| Entity Value Passed to Update | Compared to Current LDAP State | Meaning |
| --- | --- | --- |
| `description = "Senior backend developer"` | Differs from `Backend developer` | Description needs updating |
| `description = "Backend developer"` | Matches current value | No change needed for description |
| `mail = {work, personal, alt}` | Includes a new email | Email set needs updating |
| `mail = {work}` | Missing personal email | Personal email may be removed from LDAP |
| `selectedInUi = true` | `@Transient` field | Does not participate in LDAP attribute comparison |
| `dn` unchanged | Location unchanged | Follows regular attribute modification branch |

Do not infer the number of LDAP operations from the number of setter calls. For example, calling `person.setDescription(person.getDescription())` does not change content; conversely, an object built from stale data can **differ from the newer server state** even though the application did not intentionally edit that field.

### 5.1. Updating Multi-Valued Attribute Sets

For multi-valued `mail`, operate on the **complete set** instead of assigning a single value if the requirement is "add an email while keeping existing ones":

~~~java
EmployeeEntry person = ldapTemplate.findByDn(dn, EmployeeEntry.class);

Set<String> next = new java.util.HashSet<>(
    person.getEmails() == null ? Set.of() : person.getEmails()
);
next.add("an.project@example.org");

person.setEmails(next);
ldapTemplate.update(person);
~~~

If you only assign `Set.of("an.project@example.org")` to `emails`, the object describes the **entire new set** consisting of one email; older email values risk being deleted when ODM synchronizes the attribute. To add just one value under concurrent updates, consider using `ModificationItem` with `ADD_ATTRIBUTE` directly while handling the case where the value already exists.

Spring LDAP also supports `Set<Name>` for mapping DN-reference attributes in groups; when updating DN sets, ODM compares by DN equality rather than raw string representation. Always test in practice with your server's schema, canonical DNs, and converters.

## 6. Inspecting Exact Changes with `DirContextAdapter`

If you need to **inspect the list of attributes expected to change before sending**, drop down to `DirContextOperations` / `DirContextAdapter`. In update mode, the adapter can determine modified attributes via `getNamesOfModifiedAttributes()` and build `ModificationItem[]` via `getModificationItems()`.

~~~java
import java.util.Arrays;
import javax.naming.Name;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

public void updateDescriptionWithVisibleDiff(
        LdapTemplate template, Name dn, String newDescription) {

    DirContextOperations context = template.lookupContext(dn);
    context.setAttributeValue("description", newDescription);

    String[] names = context.getNamesOfModifiedAttributes();
    ModificationItem[] items = context.getModificationItems();

    // Log attribute names only; never log sensitive LDAP data.
    System.out.println("Modified attributes: " + Arrays.toString(names));

    if (items.length > 0) {
        template.modifyAttributes(context);
    }
}
~~~

**Note:** This is the `DirContextAdapter` update API, not a way to directly obtain the modification list from an ODM `EmployeeEntry`. Both share the idea of comparing attribute states, yet `LdapTemplate.update(Object)` does not return `ModificationItem[]` for the caller to inspect or approve. If a requirement demands previewing every modification of an object before updating, design a separate flow to compute/inspect differences and manage the risk of server state changing before write.

Do not treat reading `names` as proof of a successful write. Only after `modifyAttributes` completes without error—and after reading back when needed—do you have grounds to report the observed state.

## 7. ODM Update Differs from Single-Attribute PATCH

Suppose an HTTP API receives the payload:

~~~json
{
  "description": "Senior backend developer"
}
~~~

If you instantiate a new `EmployeeEntry` and set only `dn` and `description`, fields `cn`, `sn`, `mail`, and `uid` may be `null`. Calling `ldapTemplate.update(partialObject)` in this situation is **dangerous**: ODM may treat missing values in the object as the desired state and wipe out stored data. It **does not automatically infer** that fields absent from an HTTP payload mean "keep unchanged".

Two common implementation approaches:

**A. Read full entity, edit needed field, update entity**

~~~java
EmployeeEntry person = ldapTemplate.findByDn(dn, EmployeeEntry.class);
person.setDescription(newDescription);
ldapTemplate.update(person);
~~~

This approach is readable when the entity is fully mapped and the number of managed attributes is moderate. However, because there are separate read and write calls and the object may become stale relative to the server, concurrent updates must be considered.

**B. Send only the exact attribute to modify**

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

ModificationItem[] changes = {
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("description", newDescription)
    )
};
ldapTemplate.modifyAttributes(dn, changes);
~~~

In approach B, the write operation explicitly targets updating `description`, making it suitable for PATCH-style APIs, sensitive attributes, or cases where unrelated fields must not be overwritten. Write permissions, schema, data validation, and concurrent update conflicts still need handling.

| Need | Approach to Consider | What to Control |
| --- | --- | --- |
| Update full object, stable model | `LdapTemplate.update(entity)` | Mapping of all fields, DN, concurrent conflicts |
| Edit only a single well-scoped attribute | `modifyAttributes(dn, mods)` | Specify exact ADD / REPLACE / REMOVE operation |
| Inspect changes before writing | `lookupContext` + `DirContextOperations` | Time window between read/compare/write |
| Move entry to another DN | Dedicated rename/move workflow | Entry preservation, DN references, atomicity, permissions |

## 8. Concurrent Updates: Where Data Loss Easily Occurs

The tricky part of ODM is that `update` compares the **submitted object** against the **entry currently on the server**. Suppose:

~~~text
T0: LDAP has cn = "An Nguyen", description = "Backend developer".
T1: Client A reads object: cn = "An Nguyen".
T2: Client B updates LDAP: cn = "An N.", description unchanged.
T3: Client A only calls setDescription("Senior backend developer").
T4: Client A calls ldapTemplate.update(object read at T1).
~~~

At T4, object A still holds `cn = "An Nguyen"`, while the server has `cn = "An N."`. ODM's comparison can treat this as **a difference that needs writing**, reverting `cn` to the old value and losing B's update. This is a classic **lost update**; ODM does not automatically provide optimistic locking like JPA's `@Version`.

To reduce this risk:

1. **Limit editable attributes** per business rules and avoid passing partially constructed objects.
2. **Prefer targeted field edits** using `ModificationItem` when updating a single attribute.
3. **Enforce versioning or conditional writes** if the directory supports them. Consider LDAP assertion control (RFC 4528), server-supported controls/extensions, or application-level mechanisms; this requires explicit design and does not happen automatically in `update(Object)`.
4. **Read back to confirm** both preserved attributes and new values. Reading back only reveals observed state and does not replace concurrency control.
5. **Do not retry blindly** on errors or timeouts: the first attempt may already have been applied.

If `@DnAttribute(index = ...)` is used to compute the DN, modifying DN-participating fields can trigger an **entry move**, which per JavaDoc takes an `unbind` then `bind` path. Those two steps are not equivalent to an atomic Modify DN operation and can impact references, ACLs, server-managed attributes, or child entries. For OU-change/rename workflows, design and test a dedicated flow instead of inadvertently changing a field that participates in the DN.

## 9. Testing Updates and Change Detection

Java-layer unit tests can verify that a service modifies the right fields and selects the right method. However, to confirm that ODM generates the expected LDAP changes, write **integration tests** against a test LDAP server with schema and permissions resembling production.

### 9.1. Test Matrix

| Initial State | Operation | Expected on Read-Back |
| --- | --- | --- |
| `description=A`, `cn=An` | Change description to B | `description=B`, `cn=An` |
| `description=A` | Update object still holding A | No unexpected LDAP content changes |
| `mail={a,b}` | Add c by creating set `{a,b,c}` | `mail={a,b,c}`, a/b preserved |
| `mail={a,b}` | Assign set `{c}` | Only c remains per full-set replacement contract |
| `selectedInUi=false` | Set `selectedInUi=true` then update | No `selectedInUi` attribute in LDAP |
| Entry with required attributes | Create object missing `cn`, call update | Must be caught and handled; not treated as a safe PATCH |
| Client A holds stale object | Client B edits `cn`, then A updates description | Detect risk of overwriting B's newer value |
| Old entry DN differs from DN computed by `@DnAttribute` | Update object | May enter move branch; verify DN, entry, and side effects |
| Bind account lacks write permission | Update a field | Receive permission error; never report success |

### 9.2. Integration Test Example (Illustrative Skeleton)

The test below assumes a test fixture provides an `LdapTemplate` pointing to a test LDAP server and has seeded entry `uid=an,ou=people,dc=example,dc=org`. The test reads back both the modified attribute and attributes that must remain intact:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapNameBuilder;

class EmployeeOdmUpdateIntegrationTest {

    private final LdapTemplate ldapTemplate;

    // Example: test fixture injects ldapTemplate and seeds LDAP data.
    EmployeeOdmUpdateIntegrationTest(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Test
    void updateDescriptionKeepsOtherMappedValues() {
        Name dn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", "an")
            .build();

        EmployeeEntry before = ldapTemplate.findByDn(dn, EmployeeEntry.class);
        String oldName = before.getFullName();
        var oldEmails = before.getEmails() == null
            ? java.util.Set.<String>of()
            : java.util.Set.copyOf(before.getEmails());

        before.setDescription("Senior backend developer");
        ldapTemplate.update(before);

        EmployeeEntry after = ldapTemplate.findByDn(dn, EmployeeEntry.class);
        assertEquals("Senior backend developer", after.getDescription());
        assertEquals(oldName, after.getFullName());
        assertEquals(oldEmails, after.getEmails());
    }
}
~~~

This is an **illustrative skeleton** requiring JUnit/Spring Test and fixture configuration in your project before running; declaring a constructor alone does not cause JUnit to instantiate `LdapTemplate`. Manage test entry lifecycles, clean up test data, and never run against production. Tests should also cover multi-valued attributes, missing attributes, schema errors, and intentional concurrent writes.

### 9.3. Tracking Attributes Actually Sent Over the Network

To verify "only field X changed", inspect both **before/after state** and **recorded LDAP operations** when needed. You can use the test LDAP server's audit log or authorized traffic-inspection tools in the test environment. Inspecting the Java object after `setDescription` alone does not show whether the server received `ADD_ATTRIBUTE`, `REPLACE_ATTRIBUTE`, or `REMOVE_ATTRIBUTE`. Never log passwords, tokens, or sensitive values.

When data is blocked by ACLs or normalized by the LDAP server, comparisons may yield unexpected results. Cross-check schema, matching rules, multi-valued fields, and bind account permissions. Reading back from a replica can also be affected by replication lag.

## 10. Common Errors and Misconceptions

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `update` wipes out emails omitted from payload | Partial entity where unpopulated fields still participate in mapping | Use full entity or `modifyAttributes` for target field |
| Updating description also changes `cn` | Stale object compared to LDAP modified by another client | Control concurrency; update specific field |
| No update visible on server | New value equals old value, ACL denied, or reading wrong replica | Check exceptions, actual state, endpoints, and audit logs |
| Update moves entry to another branch | Modifying a `@DnAttribute`-mapped field changes computed DN | Separate rename/move flow; verify DN before update |
| Updated object does not auto-refresh | `update` returns `void`; Java entity is not a live view of LDAP | Re-read by DN when confirmation is needed |
| Schema error when writing attributes | `@Entry` mismatches objectClasses, wrong attribute name/type, or missing required field | Review schema, converters, and objectClasses |
| Multi-entry operations assumed atomic | Each update call applies only to its target entry | Design server-appropriate transaction/compensation logic |
| Unreadable attribute becomes `null` | ACL or query omits the attribute | Do not interpret `null` as a delete request; check permissions and mapping |

In Spring LDAP ODM, LDAP/JNDI exceptions are translated into Spring LDAP's runtime exception hierarchy when invoked through `LdapTemplate`. Classify entry-not-found, insufficient permissions, name collisions, schema violations, connection/TLS issues, and business conflicts. For sensitive fields like `userPassword`, avoid updating them like ordinary text fields; use the password change workflow supported by your LDAP server.

## 11. Practice Exercises

An `EmployeeEntry` entity read at 09:00 has `cn="An Nguyen"`, `description="Backend developer"`, and `mail={work,personal}`. Then:

1. The application sets `description="Senior backend developer"` and calls `update`. With no concurrent writes and an unchanged DN, which attribute should differ?
2. The application creates a **new** entity, assigns only `dn` and `description`, leaves all other fields `null`, and calls `update`. Why must this not be treated as a single-field PATCH?
3. Before A calls `update`, another application changes `cn` to `An N.`. What hazard arises when A still uses its stale object?
4. To add a third email while keeping previous emails, how should the collection be modified?
5. Does a field annotated with `@Transient` create a corresponding LDAP attribute after `update`?
6. If modifying a `@DnAttribute` field produces a different computed DN, can you assume `update` will only send `modifyAttributes`?
7. If business logic only updates `description`, when should you choose `ModificationItem(REPLACE_ATTRIBUTE, ...)`?

**Hints:** (1) only `description` should differ while other values remain intact; (2) unassigned fields may be interpreted as the desired state and remove attributes; (3) lost update, reverting `cn` to its old value; (4) read the full set then add the email, or use controlled direct `ADD_ATTRIBUTE`; (5) no; (6) no, it may enter the move/unbind/bind path; (7) when a tightly scoped PATCH is needed to avoid affecting unrelated attributes or risking concurrent overwrite.

## 12. Key Takeaways

- `LdapTemplate.update(Object)` updates an LDAP entry based on ODM metadata, **reads current state**, and computes differences between LDAP and entity data.
- This mechanism is **not JPA-style dirty tracking**: stale Java objects or partial objects can lead to unintended diffs.
- `@Entry`, `@Id`, `@Attribute`, `@Transient`, and `@DnAttribute` determine which objects and attributes participate in mapping. DNs follow dedicated update/move rules.
- For multi-valued attributes, think in terms of the **entire set of values**; replacing a set with a single element can delete the others.
- If you only want to edit a single attribute, `modifyAttributes(dn, ModificationItem[])` usually expresses the operation more clearly. `DirContextAdapter` lets you inspect `getModificationItems()` before sending updates.
- ODM does not automatically guarantee optimistic locking, snapshots across multiple calls, or atomicity of DN-change flows. Protect write permissions, control concurrency, and verify against a suitable LDAP server.

### References

- [Spring LDAP — Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP — LdapTemplate.update(Object) API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — ObjectDirectoryMapper API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/core/ObjectDirectoryMapper.html)
- [Spring LDAP — DirContextAdapter and getModificationItems()](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/DirContextAdapter.html)
- [Spring LDAP — Updating data with DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html)
- [RFC 4511 — LDAP Modify Operation](https://www.rfc-editor.org/rfc/rfc4511.html#section-4.6)
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528)
