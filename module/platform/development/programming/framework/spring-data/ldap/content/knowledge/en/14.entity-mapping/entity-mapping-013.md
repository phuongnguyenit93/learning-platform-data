# Verifying Which Fields Are Read, Written, or Ignored

## Lesson Objectives

In **SPRING_DATA_LDAP**, Spring LDAP Object-Directory Mapping (ODM) maps an LDAP entry to a Java object and translates the Java object back to the directory. Having a field in a class does not automatically mean it is always read, always written, or always ignored. The outcome depends on annotations, field names, DN, `objectClass`, schema, and bind identity permissions.

This lesson in the **Entity Mapping** chapter focuses on verifying every single field in an entity accurately:

- Which fields are read from LDAP?
- Which fields are written when creating or updating an entry?
- Which fields only extract data from the DN?
- Which fields are read but never written?
- Which fields are ignored completely by ODM?
- Which fields are automatically mapped by Java name even without annotations?

You will use **`@Entry`, `@Id`, `@Attribute`, `@DnAttribute`, and `@Transient`**, then run an integration test to compare values inside the Java object against actual values on the LDAP server.

After this lesson, you will be able to:

- Distinguish **readable**, **writable**, and **ignored** fields.
- Use **`@Attribute(readonly = true)`** to read a field without persisting it.
- Use **`@Transient`** so ODM skips a field during reads and writes.
- Recognize that unannotated fields are still mapped by Java field name.
- Combine **`@DnAttribute`** with **`@Transient`** to extract an RDN component without creating a duplicate LDAP attribute.
- Check DN, `objectClass`, attribute syntax, cardinality, and binary mapping.
- Write tests confirming which fields actually changed after create/update.
- Distinguish ODM behavior from limits imposed by schema, ACLs, and the LDAP server.

## 1. The Problem: A Java Field Can Behave in Multiple Ways

Suppose An's entry in the directory is:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
description: LDAP profile for An
employeeNumber: E-1042
mail: an@example.org
mail: an.tran@example.net
~~~

The application needs to read this profile, update the display name and `description`, while preserving `employeeNumber` managed by the HR system. The application also needs a convenience field `displayLabel` for UI rendering, yet this field does not exist in LDAP.

If all fields are mapped identically, several problems can occur:

- The application overwrites `employeeNumber` even though it does not own that data.
- `displayLabel` gets created as an unintended LDAP attribute.
- A field existing only in the DN gets written as an attribute.
- Multi-valued attribute `mail` gets collapsed to a single value.
- Operational or read-only fields cause the server to reject updates.

Therefore, before writing repositories or services, establish a **mapping contract table for every field**.

## 2. Read/Write/Ignore Matrix in Spring LDAP ODM

Key rules:

| Field Declaration | Read from LDAP | Written to LDAP | Meaning |
| --- | --- | --- | --- |
| Unannotated field | Yes | Yes | Mapped by Java field name by default |
| `@Attribute(name = "cn")` | Yes | Yes | Explicitly maps field to `cn` attribute |
| `@Attribute(name = "employeeNumber", readonly = true)` | Yes, if server returns attribute | No | Readable, but ODM does not persist field |
| `@Transient` | No | No | ODM ignores the field completely |
| `@DnAttribute(value = "uid")` | Yes, from the DN's RDN | Can participate in DN calculation if appropriate `index` is declared; field also maps as an attribute by default name if `@Transient` is absent | Maps a DN component to a `String` field |
| `@DnAttribute(value = "uid")` + `@Transient` | Yes, from RDN | Not written as an LDAP attribute | Uses DN component only; no attribute mapping |
| `@Attribute` + `@DnAttribute` on same field | Yes, from attribute and DN | Can write attribute and participate in DN calculation | When both LDAP attribute and RDN represent the same value |
| `@Id Name dn` | Holds entry's DN | Used as entry identifier | Not a regular LDAP attribute |

**Common pitfall:** lacking an annotation does not mean a field is ignored. ODM maps fields by Java name to an identically named LDAP attribute by default. To ignore a field, use **`org.springframework.ldap.odm.annotations.Transient`**.

### 2.1. `@Attribute` and `readonly`

`@Attribute` maps a Java field to an LDAP attribute. If `name` is specified, that LDAP name is used explicitly; if `name` is omitted, ODM uses the Java field name.

The `readonly` element of `@Attribute` means:

- ODM can still read the field when the LDAP server returns that attribute.
- ODM does not write/persist that field when creating or updating an entry.
- The value inside the Java object can be modified, but ODM will not write that change back to LDAP.

This fits data managed by another system or read-only/operational attributes. It does not grant read permissions on the server; ACLs and search requests still determine whether the attribute is returned.

### 2.2. `@Transient`

`@Transient` instructs ODM to ignore the field:

- Not read from LDAP.
- Not written to LDAP.
- The field can be used for computed data, temporary state, or presentation helpers in Java.

Import the **Spring LDAP ODM** annotation:

~~~java
import org.springframework.ldap.odm.annotations.Transient;
~~~

Do not confuse it with the identically named annotations from JPA or Spring Data. Those annotations belong to different mapping engines.

### 2.3. `@DnAttribute`

`@DnAttribute` extracts a value from a component of the distinguished name. Example DN:

~~~text
uid=an,ou=people,dc=example,dc=org
~~~

A field annotated with `@DnAttribute(value = "uid")` can receive the value **`an`** from the `uid` RDN.

Only **`String`** fields are supported for `@DnAttribute`. Do not apply this annotation directly to `Name`, `UUID`, or custom data types.

`@DnAttribute` does not automatically make a field DN-only. ODM still maps the field as an LDAP attribute using the default field name unless the field is marked `@Transient` or configured with an appropriate mapping. Therefore:

- Use `@DnAttribute` with `@Attribute` when the field represents both an LDAP attribute and an RDN component.
- Use `@DnAttribute` with `@Transient` when the field only extracts data from the DN without creating an attribute of the same name.

If `index` is declared on `@DnAttribute`, ODM can compute the DN on entity create or update. On update, changing DN components can cause an entry move/rename. Enable this behavior only when naming policies and rename permissions are strictly controlled.

## 3. Entry Model for Verification

The following example uses an entity covering every field type:

~~~java
package org.example.directory.persistence;

import java.util.List;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

@Entry(
    objectClasses = {
        "inetOrgPerson",
        "organizationalPerson",
        "person",
        "top"
    },
    base = "ou=people"
)
public class DirectoryPerson {

    @Id
    private Name dn;

    // Maps LDAP attribute uid.
    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    // Unannotated: maps by default to LDAP attribute description.
    private String description;

    // Readable, but changes from this application are not persisted.
    @Attribute(name = "employeeNumber", readonly = true)
    private String employeeNumber;

    // mail attribute can be multi-valued.
    @Attribute(name = "mail")
    private List<String> emails;

    // Only extracts uid from DN; does not map as an LDAP attribute.
    @DnAttribute(value = "uid")
    @Transient
    private String uidFromDn;

    // Java field for UI; completely ignored by ODM.
    @Transient
    private String displayLabel;

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }
    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }
    public String getDescription() { return description; }
    public void setDescription(String description) {
        this.description = description;
    }
    public String getEmployeeNumber() { return employeeNumber; }
    public void setEmployeeNumber(String employeeNumber) {
        this.employeeNumber = employeeNumber;
    }
    public List<String> getEmails() { return emails; }
    public void setEmails(List<String> emails) { this.emails = emails; }
    public String getUidFromDn() { return uidFromDn; }
    public void setUidFromDn(String uidFromDn) {
        this.uidFromDn = uidFromDn;
    }
    public String getDisplayLabel() { return displayLabel; }
    public void setDisplayLabel(String displayLabel) {
        this.displayLabel = displayLabel;
    }
}
~~~

### 3.1. Verification table for the entity

| Java Field | Mapping | Value After Reading Fixture | Written on Update? |
| --- | --- | --- | --- |
| `dn` | `@Id` | Entry DN | Used as identity; not an attribute |
| `uid` | `@Attribute(name = "uid")` | `an` | Yes, to LDAP attribute `uid` |
| `commonName` | `@Attribute(name = "cn")` | `An Tran` | Yes |
| `surname` | `@Attribute(name = "sn")` | `Tran` | Yes |
| `description` | Default mapping by field name | `LDAP profile for An` | Yes |
| `employeeNumber` | `@Attribute(readonly = true)` | `E-1042` if returned | No |
| `emails` | `@Attribute(name = "mail")` | Two emails | Yes, per collection/ODM semantics |
| `uidFromDn` | `@DnAttribute` + `@Transient` | `an` from DN | Not written as attribute |
| `displayLabel` | `@Transient` | `null` after ODM read | No |

Actual values also depend on whether the server returns the attribute, the schema permits it, and the bind identity has corresponding ACLs. The table describes ODM's mapping rules and does not replace server verification.

## 4. `@Entry` and `objectClass` Determine Entity Scope

`@Entry` is not just a class label. It declares the `objectClass` values the entity represents and can specify a base DN.

Suppose an actual entry has:

~~~ldif
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
~~~

If the entity manages fields defined by `inetOrgPerson`, declare the full corresponding `objectClass` chain in `@Entry`. If you only declare `person` and `top`, the entity should not be assumed capable of managing all `inetOrgPerson` attributes.

For an entry to be treated by ODM as matching an entity, the object classes present on the entry must be declared in `@Entry`. For example, when an entry has `inetOrgPerson`, `organizationalPerson`, `person`, and `top`, declaring only `person`/`top` is insufficient to match that entry under ODM rules.

Rules to remember:

- `@Entry` and `@Id` are mandatory annotations for managed ODM entities.
- `@Id` must be a field of type `javax.naming.Name` or an appropriate subtype.
- Declared `objectClass` values must match the entry managed by the entity.
- When creating a new entry via ODM, the object classes declared in `@Entry` are used.
- The server schema still enforces `MUST`/`MAY` attributes, syntax, and constraints.

**Do not treat `objectClass` as an auto-written field list.** Just because an `objectClass` permits an attribute does not mean the Java entity maps that attribute.

## 5. Unannotated Fields Are Still Mapped

This is a common source of bugs when a class is extended:

~~~java
@Entry(objectClasses = {"person", "top"})
public class PersonEntry {
    @Id
    private Name dn;

    private String description;

    private String internalNote;
}
~~~

Both `description` and `internalNote` are treated by default as LDAP attributes with those exact names. If the schema does not allow `internalNote` or the server rejects that attribute, create/update can fail.

If `internalNote` is only used in Java:

~~~java
@Transient
private String internalNote;
~~~

If it must map to an attribute with a different name:

~~~java
@Attribute(name = "employeeNumber")
private String staffCode;
~~~

Review entities with the principle **every field must be intentional**: default mapping, explicit mapping, read-only, DN-only, or transient.

## 6. Reading Entries: Verifying Values from LDAP

You can use `LdapTemplate`'s object mapping methods:

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

DirectoryPerson person = ldapTemplate.findOne(
        query()
            .where("uid").is("an"),
        DirectoryPerson.class);
~~~

Or find multiple entries:

~~~java
List<DirectoryPerson> people = ldapTemplate.find(
        query()
            .where("objectClass").is("inetOrgPerson"),
        DirectoryPerson.class);
~~~

In this example, `@Entry` already declares `base` as `ou=people`, so that base is not repeated in the ODM query. If you need to override the search base for a use case, verify the base and DN composition rules for your Spring LDAP version.

After reading, verify each group:

~~~java
assertEquals("an", person.getUid());
assertEquals("an", person.getUidFromDn());
assertEquals("An Tran", person.getCommonName());
assertEquals("Tran", person.getSurname());
assertEquals("LDAP profile for An", person.getDescription());
assertEquals("E-1042", person.getEmployeeNumber());
assertEquals(2, person.getEmails().size());
assertNull(person.getDisplayLabel());
~~~

These assertions assume the fixture and test server return all requested attributes. If `employeeNumber` is `null`, check the search request, ACLs, and whether the attribute exists before concluding the annotation is wrong.

### 6.1. Read-only does not mean operational attribute

`@Attribute(readonly = true)` is an application mapping policy: ODM does not persist the field. It can be used for:

- Attributes managed by an HR system or another provisioning pipeline.
- Server-generated attributes.
- Operational attributes like `createTimestamp` or `entryUUID` if returned by the server.
- Values only read for display or reconciliation.

However, operational attributes often have special retrieval rules. Some servers require clients to explicitly request operational attributes or use special notation; ACLs may also hide them. With Active Directory, identifiers like `objectGUID` are binary and require matching mapping.

Therefore, verify two things separately:

1. **Does the server return the attribute in searches/lookups?**
2. **If the Java field holds a value, does ODM write that field back?**

Do not use `@Attribute(readonly = true)` to replace ACLs or to hide sensitive data from Java objects.

## 7. Writing Entries: Verifying Which Fields Are Persisted

After reading an entry, modify several fields:

~~~java
person.setCommonName("An Tran Updated");
person.setDescription("Profile reviewed by directory app");

// Intentionally modify two non-writable fields.
person.setEmployeeNumber("SPOOFED-9999");
person.setDisplayLabel("An - Updated");

ldapTemplate.update(person);
~~~

Expected mapping outcome:

- `commonName` is written to LDAP attribute `cn`.
- `description` is written because unannotated fields still map by name.
- `employeeNumber` is not persisted by ODM because `readonly = true`.
- `displayLabel` is ignored by ODM because of `@Transient`.
- `uidFromDn` is ignored as an LDAP attribute due to `@Transient`.

After updating, **re-read the entry from the server** to verify:

~~~java
DirectoryPerson reloaded = ldapTemplate.findOne(
        query()
            .where("uid").is("an"),
        DirectoryPerson.class);

assertEquals("An Tran Updated", reloaded.getCommonName());
assertEquals("Profile reviewed by directory app",
        reloaded.getDescription());
assertEquals("E-1042", reloaded.getEmployeeNumber());
assertNull(reloaded.getDisplayLabel());
~~~

Do not assert only on the in-memory object. That object can retain `SPOOFED-9999` even though ODM never wrote it; only re-reading from LDAP proves what the server actually stored.

### 7.1. Do create and update follow the same field rules?

In ODM, mapped writable fields participate in persistence during create/update. `readonly` fields are not persisted; `transient` fields are ignored. However, create and update differ in entry state:

| Scenario | What to Verify |
| --- | --- |
| Create new entry | Valid DN, `objectClass`, and `MUST` attributes complete; `readonly`/`transient` not written |
| Update existing entry | Writable fields updated; `readonly` not written; `transient` not written |
| DN changes | Only occurs per `@Id`/`@DnAttribute` rules and `index` configuration; verify rename |
| Attribute cleared on Java object | Verify ODM/version update semantics; do not assume all nulls behave identically |
| Server rejects update | Distinguish schema violation, ACL, duplicate value, and connection errors |

If a use case requires **modifying only a specific attribute or value**, consider `LdapTemplate.modifyAttributes` instead of relying on whole-entity ODM sync. For multi-valued attributes, test ADD/REMOVE/REPLACE explicitly.

## 8. `@DnAttribute`: Field Comes from DN, Not Necessarily from an Attribute

Suppose the DN is:

~~~text
uid=an,ou=people,dc=example,dc=org
~~~

Mapping only to read `uid` from the DN:

~~~java
@DnAttribute(value = "uid")
@Transient
private String uidFromDn;
~~~

This field receives `an` from the RDN. `@Transient` guarantees ODM will not create an LDAP attribute named `uidFromDn` or `uid` for this field. If the entity also needs the `uid` LDAP attribute, declare a separate field or combine `@Attribute` and `@DnAttribute` on the same field.

In the illustrative entity, `uid` is mapped from the LDAP attribute via `@Attribute`, while `uidFromDn` is mapped from the RDN via `@DnAttribute` + `@Transient`. Separating them helps tests clearly verify both data sources. If you want a single Java field to represent both the LDAP attribute and the RDN, combine both annotations:

~~~java
@Attribute(name = "uid")
@DnAttribute(value = "uid")
private String uid;
~~~

### 8.1. When does `@DnAttribute` need `index`?

Without `index`, `@DnAttribute` can extract a DN component by name during reads. When you want ODM to compute the DN during create/update, declare `index` on all `@DnAttribute` fields participating in DN calculation. Once `index` is specified, `index` determines the RDN position and `value` name is no longer used to pick the component.

Example relative DN structure:

~~~text
uid=an,ou=engineering
~~~

DN components are indexed according to the RDN order used by `LdapName`. Check official examples and write tests against your application's real DNs before allowing updates to an RDN field to move entries automatically.

### 8.2. Comparing three ways to map RDNs

| Declaration | Java Value Comes From | Writes LDAP Attribute? | Can Participate in DN Calculation? |
| --- | --- | --- | --- |
| `@DnAttribute(value = "uid")` | RDN `uid` | Yes, by default field name if `@Transient` is absent | Yes, when appropriate `index` is declared |
| `@DnAttribute(value = "uid")` + `@Transient` | RDN `uid` | No | Yes, when appropriate `index` is declared |
| `@Attribute(name = "uid")` + `@DnAttribute(value = "uid")` | LDAP attribute `uid` and RDN `uid` | Yes | Yes, when appropriate `index` is declared |

When a DN component field changes, the consequence can be an entry rename or move. This can affect:

- Group attributes such as `member`/`uniqueMember`.
- `manager`, `seeAlso`, or other DN reference attributes.
- Caches, databases, indexes, and other services.
- OU-inherited ACLs and authorization policies.

Do not expose RDN fields for client updates if the use case is not permitted to alter the naming structure.

## 9. Multi-Valued Attributes and Data Types

ODM does not map only `String`. Java types must be compatible with LDAP syntax and configured converters.

### 9.1. Multi-valued attributes

Example where `mail` has two values:

~~~ldif
mail: an@example.org
mail: an.tran@example.net
~~~

Mapping:

~~~java
@Attribute(name = "mail")
private List<String> emails;
~~~

Or use `Set` when the application needs deduplication semantics:

~~~java
import java.util.Set;
import javax.naming.Name;

@Attribute(name = "uniqueMember")
private Set<Name> members;
~~~

For DN-valued attributes, Spring LDAP ODM supports `Name`. DN comparisons should follow `Name` semantics rather than raw string equality because formatting/escaping can differ.

If a field carries both `@Attribute` and `@DnAttribute`, the LDAP attribute value and RDN must remain consistent per the application's naming policy. Validate this condition on create/update; do not rely on mapping to reconcile two conflicting values.

### 9.2. Binary attributes

Photo example:

~~~java
@Attribute(
    name = "jpegPhoto",
    type = Attribute.Type.BINARY
)
private byte[] photo;
~~~

`type = BINARY` instructs the JNDI provider to return data as `byte[]`. For string attributes, the default type is `STRING`. Never map binary data arbitrarily as `String`; data can be corrupted by encoding.

### 9.3. Attribute syntax and converters

`@Attribute` can declare a `syntax` OID to help ODM pick an appropriate conversion. If the Java type is not supported by default converters, configure a `Converter`/`ConversionService` compatible with `ObjectDirectoryMapper`.

Workflow:

1. Identify the attribute's LDAP syntax in the schema.
2. Determine the desired Java data type.
3. Check whether default converters support it.
4. Register bidirectional converters if needed.
5. Test reads and writes with representative data, including `null`, binary, and boundary values.

Do not stop at verifying Java compilation succeeds. A converter can compile yet fail parsing when real LDAP data differs from assumed formats.

## 10. Schema and ACLs Can Cause Results to Differ from Annotations

Annotations describe the application's mapping. The LDAP server still decides whether reading/writing an attribute is permitted.

| Scenario | Observable Result | How to Distinguish |
| --- | --- | --- |
| Attribute does not exist | Java field is `null` | Inspect the actual entry |
| Attribute exists but ACL blocks read | Field may not be returned | Check permissions using an authorized test account |
| Search did not request operational attribute | Operational field is not populated | Request the attribute properly and verify on server |
| Field mapped to wrong name | Field `null` or not updated | Check `@Attribute.name` and schema |
| Attribute does not belong to matching `objectClass` | ODM fails to match or server rejects create/update | Check `@Entry.objectClasses` |
| Missing `MUST` attribute | Server returns schema violation | Supply valid data |
| Wrong syntax/type | Conversion error or constraint violation | Check syntax OID and converters |
| Readonly attribute | ODM does not write field | Compare server value before/after update |
| Transient field | ODM does not read/write field | Verify no corresponding LDAP attribute exists |
| Service account lacks write permission | Insufficient access rights | Check ACLs; do not change annotations to bypass permissions |

**Never conclude a field is ignored solely from a `null` value.** `null` can result from a missing attribute, ACLs, projections, server behavior, or misconfigured mappings. Use fixtures and inspect the directory directly to classify the cause.

## 11. Separating Mapping Tests from Business Logic Tests

Maintain at least three layers of tests:

1. **Mapping policy unit tests:** verify which fields mappers/services use and ensure ignored fields are not leaked into responses.
2. **ODM integration tests:** read/write entities against a test LDAP server to confirm annotations execute as expected.
3. **Schema/ACL integration tests:** run with a bind identity and schema close to production to verify the server accepts/rejects properly.

### 11.1. Test fixture

Load the entry into the test directory:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
description: LDAP profile for An
employeeNumber: E-1042
mail: an@example.org
mail: an.tran@example.net
~~~

Fixtures must be reset before each test. Use an isolated test directory; never run write tests against production.

### 11.2. Reading and writing test with `LdapTemplate` ODM

Integration test example:

~~~java
package org.example.directory;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import org.example.directory.persistence.DirectoryPerson;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;

@SpringBootTest
class DirectoryPersonMappingIntegrationTest {
    @Autowired
    private LdapTemplate ldapTemplate;

    @Test
    void readsWritableReadonlyAndTransientFieldsCorrectly() {
        DirectoryPerson person = ldapTemplate.findOne(
                query()
                    .where("uid").is("an"),
                DirectoryPerson.class);

        assertNotNull(person);
        assertEquals("an", person.getUid());
        assertEquals("an", person.getUidFromDn());
        assertEquals("An Tran", person.getCommonName());
        assertEquals("E-1042", person.getEmployeeNumber());
        assertEquals(2, person.getEmails().size());
        assertNull(person.getDisplayLabel());

        person.setCommonName("An Tran Updated");
        person.setDescription("Reviewed by directory app");
        person.setEmployeeNumber("SPOOFED-9999");
        person.setDisplayLabel("Temporary UI label");

        ldapTemplate.update(person);

        DirectoryPerson reloaded = ldapTemplate.findOne(
                query()
                    .where("uid").is("an"),
                DirectoryPerson.class);

        assertEquals("An Tran Updated", reloaded.getCommonName());
        assertEquals("Reviewed by directory app",
                reloaded.getDescription());
        assertEquals("E-1042", reloaded.getEmployeeNumber());
        assertNull(reloaded.getDisplayLabel());
    }
}
~~~

The test proves four points:

- Regular `@Attribute` fields are read and written.
- Unannotated fields are still mapped by name and written.
- `@Attribute(readonly = true)` is read, while changes made in Java are not written back.
- `@Transient` is neither populated nor persisted by ODM.

If the test gets `null` for `employeeNumber`, verify the fixture and ACLs first. If the server does not return that attribute, use a readable user-defined attribute to verify `readonly`; do not conclude the `readonly` annotation does not work.

### 11.3. Checking LDAP values directly after update

To verify exactly what the server stored, read raw attributes with `LdapTemplate`:

~~~java
import org.springframework.ldap.core.AttributesMapper;

String employeeNumber = ldapTemplate.lookup(
        person.getDn(),
        (AttributesMapper<String>) attrs ->
                (String) attrs.get("employeeNumber").get());

assertEquals("E-1042", employeeNumber);
~~~

Also verify ignored attributes were not created:

~~~java
Boolean ignoredAttributesExist = ldapTemplate.lookup(
        person.getDn(),
        (AttributesMapper<Boolean>) attrs ->
                attrs.get("displayLabel") != null
                || attrs.get("uidFromDn") != null);

assertFalse(ignoredAttributesExist);
~~~

A raw lookup verifies directory state independently of the Java object still sitting in memory.

### 11.4. Testing DN-only fields

For a field with `@DnAttribute` and `@Transient`:

~~~java
assertEquals("an", person.getUidFromDn());
~~~

After updating, read the `uid` LDAP attribute and DN to ensure:

- The `uid` LDAP attribute remains `an` if the `uid` field is mapped with `@Attribute`.
- The DN still complies with naming policy.
- No `uidFromDn` attribute was created.

If you want to change an RDN, separately test `index` configuration, rename outcomes, old/new DNs, and related references. Do not use the test above to conclude every `@DnAttribute` automatically moves entries.

## 12. Test Matrix to Complete

| Test Case | Operation | Expected Result |
| --- | --- | --- |
| Field with `@Attribute` | Read and update | Java field receives value; LDAP attribute changes |
| Unannotated field | Read and update | ODM maps by field name; attribute changes |
| `readonly` field | Read, modify in Java, update | Readable; LDAP keeps original value |
| `@Transient` field | Read and update | Not populated; no LDAP attribute created/updated |
| `@DnAttribute` field | Read entry | Extracts right RDN component |
| `@DnAttribute` + `@Transient` | Read/update | Reads from DN; does not write matching attribute |
| `@Attribute` + `@DnAttribute` | Read/update | Field represents both attribute and RDN per configuration |
| `@Id Name` | Read entry | Valid DN, not mapped as an attribute |
| Multi-valued attribute | Read and write list | No unintended value loss |
| Binary attribute | Read/write `byte[]` | No data corruption |
| Non-existent attribute | Read | Handled as `null` per policy |
| ACL-hidden attribute | Read | Distinguished from mapping error where possible |
| Operational attribute | Read | Populated only when server returns it and ACL permits |
| Missing `MUST` attribute | Create | Server rejects per schema |
| Wrong `objectClass` | Find/create/update | ODM/server reports appropriate error |
| Wrong DN `index` | Create/update | Test catches miscalculated DN before release |

## 13. Common Errors

| Symptom | Cause | How to Handle |
| --- | --- | --- |
| Unannotated field appears in LDAP | ODM maps by field name by default | Add `@Transient` if the field is Java-only |
| `readonly` field still shows modified value in object after update | `readonly` only stops ODM persist; does not reset Java field | Re-read entity to confirm server state |
| `@Transient` field is always `null` after find | Expected behavior | Compute field in service after mapping |
| DN component written as attribute | `@DnAttribute` still maps attribute by default | Combine with `@Transient` if only DN is needed |
| Cannot read operational attribute | Server omits attribute or ACL hides it | Request attribute properly and check server |
| ODM fails to match entry | `@Entry` missing required `objectClass` | Declare `objectClass` matching the entry |
| Update drops multi-valued entries | Collection/ODM update semantics unverified | Test list and use `modifyAttributes` for value-level edits |
| Update triggers schema violation | Missing `MUST` or wrong syntax | Compare against schema and fixture |
| Binary field conversion error | Wrong `Attribute.Type` or converter | Select `BINARY` and test `byte[]` |
| DN changes unexpectedly | Wrong `@DnAttribute` `index` and naming policy | Test computed DN before permitting updates |

## 14. Practice Exercises

1. Create `DirectoryPerson` with `@Id`, `@Attribute`, default field, `readonly`, and `transient`.
2. Seed an entry with `uid`, `cn`, `sn`, `description`, `employeeNumber`, and two `mail` values.
3. Write a test proving unannotated fields are still mapped by name.
4. Make `employeeNumber` `readonly`, edit its value in Java, then update; verify LDAP preserves the original value.
5. Mark `displayLabel` as `@Transient`; prove it is neither read nor written.
6. Create field `uidFromDn` using `@DnAttribute` + `@Transient` and verify the value from the RDN.
7. Try declaring `@Attribute` + `@DnAttribute` on the same `uid` field; explain both mapping sources.
8. Add `jpegPhoto` as `byte[]` and test `Attribute.Type.BINARY`.
9. Try reading an operational attribute on a test LDAP server and document the conditions required for the server to return it.
10. Write a schema violation test omitting a `MUST` attribute; distinguish mapping errors from server errors.
11. Modify an RDN component with `@DnAttribute` `index` configured in a test environment; verify old/new DNs and references.
12. Write a mapping table for a real application entity: field, read source, write target, annotation, ACL, and corresponding test.

## 15. Summary

To know whether a field is read, written, or ignored, check **annotations and actual ODM behavior**:

- **`@Attribute`** maps a field to an LDAP attribute; by default, the field is readable and writable.
- **`@Attribute(readonly = true)`** allows reading without persisting the field.
- **`@Transient`** causes ODM to skip the field on reads and writes.
- Unannotated fields are still mapped by Java name.
- **`@DnAttribute`** extracts a DN component and participates in attribute mapping by default unless combined with `@Transient`.
- **`@Id Name`** holds the entry's DN.

Annotations specify how the application maps data. The final outcome still depends on `objectClass`, schema, LDAP syntax, ACLs, search requests, and server implementation. Therefore, verify by reading an entry, modifying each field, calling create/update, and reading back directly from the LDAP server. That is how you distinguish a field ignored by ODM from a field not returned by the server or not permitted to be written.

### References

- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html) — `@Entry`, `@Id`, `@Attribute`, `@DnAttribute`, `@Transient`, and object mapping methods.
- [Spring LDAP — Attribute annotation API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/odm/annotations/Attribute.html) — `readonly`, `syntax`, `type`, and `name`.
- [Spring LDAP — Transient annotation API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/odm/annotations/Transient.html) — fields not persisted.
- [Spring Data LDAP — Usage](https://docs.spring.io/spring-data/ldap/reference/ldap/usage.html) — ODM entities and repository usage.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512) — entry, `objectClass`, attribute types, and schema.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511) — Search, Add, and Modify operations.
