# Required MUST and Optional MAY Attributes in LDAP Schema

In LDAP, every entry resides at a **Distinguished Name (DN)** and contains attributes. However, an entry cannot store arbitrary attributes: the directory's **schema** specifies what type of object the entry belongs to, which attributes must be present, and which attributes are allowed to appear. Two important keywords in an `objectClass` definition are **`MUST`** and **`MAY`**.

When using **Spring Data LDAP**, the application maps entries to Java objects via `@Entry`, `@Id`, and `@Attribute`, and uses repositories or `LdapTemplate` to perform CRUD operations. Understanding `MUST`/`MAY` helps predict why entry creation is rejected when a field is missing, why a Java field may be nullable while the directory rejects writes, and why an attribute not declared in the schema can cause an error even when Java accepts it.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the meaning of `MUST` and `MAY` in an LDAP `objectClass` definition.
- Distinguish **required by schema**, **allowed by schema**, and **required by business rules**.
- Determine the valid set of attributes when an entry has multiple `objectClass` values, including inherited classes.
- Analyze examples with `person`, `organizationalPerson`, and `inetOrgPerson` to understand the roles of `cn`, `sn`, `uid`, and `mail`.
- Create entries using `LdapTemplate.bind(...)` with the proper attributes, map them via Spring Data LDAP ODM, and diagnose errors when a `MUST` attribute is missing.
- Verify data and schemas on a test directory rather than inferring validity solely from Java classes.

## 2. What Does the Schema Govern?

An LDAP entry typically consists of a DN, one or more `objectClass` values, and other attributes. For example:

```ldif
dn: uid=alice,ou=people,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.com
```

Here:

- **DN** locates the entry in the tree, with RDN `uid=alice` and parent entry `ou=people,dc=example,dc=com`.
- **`objectClass`** describes the set of object classes the entry conforms to; each class brings schema rules.
- **Attribute types**, such as `cn` or `mail`, have their own definitions for syntax, matching rules, value cardinality, and other properties.
- **Attribute values** are the concrete data stored in the entry, such as `Nguyen`.

The schema can govern **entry structure**, **allowed attributes**, **required attributes**, **value syntax**, and **matching rules**. In real directories, ACLs, operational limits, and additional policies also apply; therefore, satisfying `MUST`/`MAY` alone is not enough to guarantee that every write operation will succeed.

## 3. `MUST` and `MAY` in an objectClass Definition

Consider a simplified definition close to the standard `person` object class:

```text
( 2.5.6.6 NAME 'person'
  SUP top
  STRUCTURAL
  MUST ( sn $ cn )
  MAY ( userPassword $ telephoneNumber $ seeAlso $ description ) )
```

Meaning:

| Component | Interpretation |
| --- | --- |
| `NAME 'person'` | Name of the object class. |
| `SUP top` | `person` inherits from `top`. |
| `STRUCTURAL` | This is a structural object class. |
| `MUST ( sn $ cn )` | A `person` entry must have `sn` and `cn`, unless the directory applies custom schema rules outside this example. |
| `MAY (...)` | Attributes in this list are allowed to appear, though not required solely by the `person` class. |
| `$` | Separator for **attribute names** in a schema list, not the RDN separator in a DN. |

**`MUST` means the attribute is required by the schema.** If `cn` or `sn` is missing when creating a `person` entry, a schema-enforcing server may reject the operation with an *object class violation* error.

**`MAY` means the attribute is permitted to be present**—not that the entry must contain it, and not that the client always has permission to read or write it. For instance, `telephoneNumber` being in `person`'s `MAY` list does not mean every user must have a phone number.

The `MUST`/`MAY` lists apply to **attribute types**, without prescribing specific string values. Whether `cn` is non-empty, follows a naming format, or has length limits depends on LDAP syntax, server constraints, and business validation.

### 3.1. `MAY` Does Not Mean “Any Other Attribute”

Suppose an entry only uses the classes in the example. If the application attempts to add an attribute not permitted in `MUST` or `MAY` of **any active object class**, the server may return a schema error. So the rule is not “optional fields can be sent arbitrarily.”

Some directories have extended object classes or custom schema policies; use them only when you understand their allowed scope. Do not add an open-ended class like `extensibleObject` just to bypass schema errors in regular applications: doing so makes the data model loose and hard to govern.

### 3.2. `MUST` Is Different from “Each Attribute Has Only One Value”

`MUST` only requires the attribute to be present per schema. Whether an attribute may have **one** or **multiple** values is determined by the **attribute type** definition, such as the `SINGLE-VALUE` flag if present. `MAY` does not determine cardinality either.

| Concept | Example Question |
| --- | --- |
| `MUST` | Must the entry contain the `sn` attribute? |
| `MAY` | Is the entry allowed to store `telephoneNumber`? |
| `SINGLE-VALUE` | Can that attribute hold more than one value? |
| Syntax/matching rule | Is the value valid and how is it compared? |
| ACL | Is the application account allowed to read or update that attribute? |

## 4. objectClass Inheritance: MUST and MAY Accumulate

LDAP has an object class hierarchy. A familiar chain when managing users is:

```mermaid
flowchart TB
  T["top (ABSTRACT)"]
  P["person (STRUCTURAL)"]
  O["organizationalPerson (STRUCTURAL)"]
  I["inetOrgPerson (STRUCTURAL)"]
  T --> P --> O --> I
```

An `inetOrgPerson` entry inherits the constraints of `organizationalPerson`, `person`, and `top`. In particular, `person` requires `cn` and `sn`; those requirements **do not disappear** just because the entry includes the `inetOrgPerson` subclass.

| Object class | Typical role | Some related attributes |
| --- | --- | --- |
| `top` | Root abstract class in the object class hierarchy. | Defines the required `objectClass` attribute. |
| `person` | Basic person schema. | `MUST`: `cn`, `sn`; may permit `telephoneNumber`, `description`, ... |
| `organizationalPerson` | Extends user data within an organization. | May additionally permit `title`, `ou`, `postalAddress`, ... |
| `inetOrgPerson` | Extends for directory/Internet users. | May permit `uid`, `mail`, `givenName`, `displayName`, ... |

The `MAY` entries in the table list **examples only**, not a complete RFC list or specific directory configuration. Always cross-check the active schema when confirming a particular attribute.

**Accumulation rule:** if an attribute is `MUST` in a parent class or another active class, the entry must still have that attribute even if the subclass does not repeat it. The effective set of allowed attributes is the union of active definitions, subject to the directory's schema rules.

### 4.1. Example: Why Can `uid` Be Optional While `sn` Is Not?

In a typical `inetOrgPerson` schema:

- `cn` and `sn` are required by the inherited `person` class.
- `uid` and `mail` are usually allowed (`MAY`) attributes in the corresponding class hierarchy.
- The application may **require `uid` by business rules** because it uses `uid` as the account ID or RDN, even though `inetOrgPerson`'s schema does not require every entry to have `uid`.

Therefore, do not conclude “`uid` needs no validation” just because it is in `MAY`. If an endpoint creates an entry at DN `uid=alice,ou=people,...`, the entry naming rules and account policies make `uid` mandatory data.

### 4.2. Multiple objectClasses in the Same Entry

An entry typically declares ancestor classes such as `top`, `person`, `organizationalPerson`, and `inetOrgPerson`. The schema server checks the set of object classes, distinguishing **structural** from **auxiliary**:

- **Structural object class** defines the entry's primary structural type; structural classes outside the same hierarchy cannot be arbitrarily combined if prohibited by the schema.
- **Auxiliary object class** can add `MUST`/`MAY` attributes when permitted to be applied to the entry.
- An attribute marked `MUST` in an applied auxiliary class must still be satisfied; you cannot check `MUST` only from the primary structural class.

For example, if a custom auxiliary class requires `employeeNumber`, an entry carrying that class can be rejected if `employeeNumber` is missing, even though `inetOrgPerson` does not require it.

## 5. Three Entries: Valid, Missing MUST, and Missing MAY

Assume the directory permits the user structure in the example and the parent entry already exists.

**Case A — all MUST attributes and some MAY attributes present:**

```ldif
dn: uid=alice,ou=people,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.com
```

With a standard schema and appropriate write permissions, this entry satisfies `cn` and `sn` required by `person`; `uid` and `mail` are present as needed by the application.

**Case B — missing `sn`, which is a MUST:**

```ldif
dn: uid=bob,ou=people,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: bob
cn: Bob Tran
```

A server enforcing the standard schema for this hierarchy will reject creating the entry because `sn` is missing, typically returning LDAP result code **65** (`objectClassViolation`). The error may surface via an exception translated by Spring LDAP from JNDI.

**Case C — omitting `mail`, which is a MAY attribute:**

```ldif
dn: uid=carol,ou=people,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: carol
cn: Carol Le
sn: Le
```

Omitting `mail` **does not by itself** violate a typical `inetOrgPerson` schema. Even so, if the system requires an email for notifications or login workflows, the **application** API must validate that condition before creating the entry.

## 6. Comparing MUST/MAY Against Spring Data LDAP ODM Metadata

In Spring Data LDAP, an entity can be declared as:

```java
package com.example.directory;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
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

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    protected DirectoryPerson() {
        // For ODM mapping.
    }

    // Getters/setters according to how the application organizes entities.
}
```

**What to understand when looking at the Java code:**

- `@Entry(objectClasses=...)` declares the expected LDAP classes; actual `MUST`/`MAY` definitions remain governed by the server-side schema.
- `@Id` maps the entry's DN, not an “optional” data field just because `uid` may be in `MAY`.
- `@Attribute(name="cn")` maps `commonName` to `cn`. `commonName` is the Java property name; `cn` is the LDAP attribute type.
- The fact that the Java field `surname` can be `null` **does not change** the fact that LDAP `person` requires `sn`.
- An empty `email` field may satisfy the schema yet still violate **product rules** if the application requires an email.

**LDAP MUST is not equivalent to Bean Validation `@NotNull`.** Java annotations help catch issues before sending to LDAP, while the server schema rejects entries if attributes are missing or invalid. Relying solely on Java fields leaves data created by jobs, batches, or other tools able to bypass a controller's validation layer.

### When Reading an Entry Missing a MAY Attribute

Not every `inetOrgPerson` entry will have `mail`. Mapping code and UIs must accept the absence of an optional attribute, or explicitly flag insufficient data for a use case:

```java
String email = person.getEmail();
if (email == null || email.isBlank()) {
    // Example: allow profiles without email, or require adding one
    // before using notification features.
}
```

Do not automatically insert empty strings for all `MAY` attributes; some directories enforce syntax constraints and may reject such values. “Omitting an attribute” is different from “sending an attribute with an empty value.”

## 7. Creating Entries with LdapTemplate: Sending the Right Attributes

When you want direct control over the attribute set, `LdapTemplate.bind(...)` is one way to create an entry:

```java
package com.example.directory;

import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonDirectoryWriter {
    private final LdapTemplate ldapTemplate;

    public PersonDirectoryWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Name create(String uid, String cn, String sn, String mail) {
        if (uid == null || uid.isBlank()
                || cn == null || cn.isBlank()
                || sn == null || sn.isBlank()) {
            throw new IllegalArgumentException(
                    "uid, cn, and sn must not be missing");
        }

        // Assume spring.ldap.base = dc=example,dc=com.
        // DN passed to LdapTemplate is relative to the context base.
        Name relativeDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", uid)
                .build();

        BasicAttributes attributes = new BasicAttributes(true);
        BasicAttribute objectClasses = new BasicAttribute("objectClass");
        objectClasses.add("top");
        objectClasses.add("person");
        objectClasses.add("organizationalPerson");
        objectClasses.add("inetOrgPerson");
        attributes.put(objectClasses);

        // The uid, cn, and sn values are validated according to business rules.
        attributes.put("uid", uid);
        attributes.put("cn", cn);  // MUST from person.
        attributes.put("sn", sn);  // MUST from person.

        // mail is allowed but not required in the example schema.
        if (mail != null && !mail.isBlank()) {
            attributes.put("mail", mail);
        }

        ldapTemplate.bind(relativeDn, null, attributes);
        return relativeDn;
    }
}
```

Example invocation:

```java
Name dn = personDirectoryWriter.create(
        "alice", "Alice Nguyen", "Nguyen", null);
// Entry still has cn, sn, and uid; mail is omitted.
```

Calling `bind` on `LdapTemplate` **adds a new entry at the DN**, rather than performing an LDAP Bind to authenticate a connection. The connecting account must have permission to create entries; the parent `ou=people,dc=example,dc=com` must exist. If the DN already exists, the server typically rejects duplicate creation; do not treat `bind` as an update operation.

**Note on validation:** this example only checks `null`/blank strings to focus on `MUST`. Real applications must validate format, length, allowed attribute/branch names, and sensitive data. `LdapNameBuilder` escapes DNs; it does not replace schema or write-permission checks. For dynamic filter queries, use `LdapQueryBuilder` to escape values in the proper context.

### 7.1. Diagnosing a Missing MUST

If you remove the line:

```java
attributes.put("sn", sn);
```

the `inetOrgPerson` entry can be rejected due to missing `sn`. To verify the cause, inspect:

1. The entry's `objectClass` and the parent class chain enforced by the schema.
2. `MUST` attributes inherited from each class and any auxiliary classes used.
3. The actual attribute name sent, e.g., `sn` rather than the Java property name `surname`.
4. Whether the attribute was included in the final payload before calling `bind`.
5. The LDAP exception/result code and server response; permission restrictions or a missing parent can also cause creation to fail for different reasons.

Do not work around it by removing the `objectClass` that requires `sn` if the goal is to store a schema-valid `inetOrgPerson`.

## 8. When Updating an Entry: MUST Must Still Be Preserved

`MUST` is also checked on operations that **modify an entry**, not just on creation. If an existing entry requires `cn`, deleting the last value of `cn` can cause the directory to reject the modification command.

Example scenario to handle:

```text
Before: objectClass=inetOrgPerson, cn=Alice Nguyen, sn=Nguyen
Request to remove all sn values
After request: objectClass=inetOrgPerson, cn=Alice Nguyen, no sn remaining
Expected result: directory rejects because a required attribute is missing.
```

Conversely, if `mail` is an attribute only in `MAY` with no additional policies, deleting `mail` from an entry usually does not violate `MUST` constraints. However, the write operation could still be rejected by ACLs or other rules.

### 8.1. Changing objectClass Can Change the MUST/MAY Set

If the application adds an auxiliary class with a new `MUST` or modifies the class configuration in a server-permitted way, the entry's required attribute set can change. You must inspect **the schema applicable after the change**, avoiding sending update commands while looking only at the old schema.

Renaming a DN via `Modify DN` also involves the RDN. The naming attribute value in the RDN must typically exist in the entry per naming rules; changing the RDN can alter related values depending on whether the old RDN value is kept or deleted. Do not assume changing `uid` in a Java object automatically renames the entry's DN.

## 9. MUST/MAY and Business Rules

The directory schema is a shared contract across applications using the same directory. An individual application may want stricter constraints:

| Attribute | Per typical `inetOrgPerson` schema | Per example business rules | Conclusion |
| --- | --- | --- | --- |
| `cn` | `MUST` (via `person`). | Required for directory display. | Required at both layers. |
| `sn` | `MUST` (via `person`). | Required when creating a user. | Required at both layers. |
| `uid` | Typically `MAY`. | Required, unique within the account branch. | Application validates; directory enforces DN and configured uniqueness rules. |
| `mail` | Typically `MAY`. | May be required before using email features. | Not every entry needs mail, though specific workflows may require it. |
| `telephoneNumber` | May be allowed via parent class. | Not required. | Omit when no data is provided. |

**Distinguish “allowed” from “authorized”:** `MAY` only speaks to the schema; an account lacking permission to modify `mail` will still be rejected when updating `mail`, even though the attribute is schema-valid.

**Distinguish “MUST have an attribute” from “value satisfies business rules”:** an entry having `cn` per schema does not guarantee its display name meets application standards. Conversely, a value passing Java validation can still be rejected by the server if it violates LDAP syntax or directory policies.

## 10. Reading and Checking the Actual Schema

The examples in this lesson use common LDAP schemas. Production directories may enable **extended schemas**, define custom object classes, or apply different operational rules. Whenever you need certainty about whether an attribute is `MUST` or `MAY`, inspect the schema active on the server rather than relying solely on Java field names or general documentation.

A systematic approach:

1. Identify the actual `objectClass` values in the entry or creation payload.
2. Look up the object class definitions and `SUP` relationships up to parent classes.
3. Gather the effective `MUST` and `MAY` attributes, including auxiliary classes.
4. Also check **attribute type** definitions: syntax, `SINGLE-VALUE`, matching rules, and corresponding limits.
5. Check DIT/naming rules, ACLs, and directory-specific policies.
6. Create/modify entries in a **test directory** to verify actual behavior and error messages.

### 10.1. Schema Is Often Published via the subschema Entry

LDAP provides a schema publication mechanism: the `subschemaSubentry` operational attribute can point to the DN of the entry containing effective schema definitions. In the subschema entry, attributes like `objectClasses` and `attributeTypes` describe the schema structure. Read permissions and support depend on the directory; not every application is allowed to query the schema.

Conceptual CLI query example (DN, URL, and account must be adjusted):

```bash
# Identify the subschema entry as published by the server.
ldapsearch -LLL -x -H ldaps://ldap.example.com:636 \
  -D "cn=readonly,dc=example,dc=com" -W \
  -b "dc=example,dc=com" -s base "(objectClass=*)" subschemaSubentry
```

Once you obtain the subschema entry's DN, you can query that exact DN requesting `objectClasses`/`attributeTypes` to read the definitions. Do not assume the subschema is always `cn=schema` or that the entire server uses a single subschema.

This is a **read-only** diagnostic operation; do not modify schemas on a live directory without an appropriate administrative process.

## 11. Common Errors and How to Distinguish Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Adding `inetOrgPerson` with only `uid` and `cn` is rejected. | Missing `sn` from `person`'s `MUST`. | Supply a valid `sn`; review all parent classes. |
| Missing `mail` causes an application error upfront. | `mail` is required by business rules, not necessarily by LDAP schema. | Separate business validation errors from server errors. |
| Adding an arbitrary attribute is rejected. | Attribute is not in valid `MUST`/`MAY` of the object classes. | Check schema; only use permitted attributes. |
| Removing `cn` from an existing entry fails. | Leaves the entry missing a `MUST` attribute. | Do not delete the last `cn` value if the class still requires it. |
| Adding a custom `objectClass` suddenly requires new fields. | The new auxiliary/structural class adds `MUST` attributes. | Check the new class definition and inspect the payload. |
| Java field has a value but server reports a schema error. | Wrong `@Attribute` name, invalid syntax/cardinality, or object class disallows the attribute. | Cross-check the actual LDAP payload and schema `attributeTypes`. |
| Adding entry fails even though all `MUST` attributes are present. | Missing parent, invalid DN/RDN, missing write permission, or other policy. | Check result code, DN, ACLs, and directory state. |
| Treating `null` and empty string identically for optional attributes. | Payloads can differ between omitting an attribute and sending an empty value. | Omit attributes without data; validate against actual syntax. |

LDAP result code **65** usually indicates **objectClassViolation**. However, a write error does not always carry code 65: `noSuchObject` (32), `invalidDNSyntax` (34), `insufficientAccessRights` (50), or other constraints must also be considered depending on the situation. Spring LDAP typically translates JNDI exceptions into Spring's exception hierarchy, so diagnostic details should be recorded in appropriate technical logs rather than returned verbatim to clients.

## 12. Testing Schema Against a Dedicated Directory

A unit test checking only that a Java class has `cn`/`sn` does not prove the server accepts the entry. A better approach is integration testing against a test LDAP directory whose schema matches the target environment:

- **Success:** create an `inetOrgPerson` with `cn`, `sn`, and `uid`; verify the entry exists and has the expected attributes.
- **Missing MUST:** attempt creation with `cn` but without `sn`; expect the server to reject per schema.
- **Missing MAY:** create without `mail`; confirm the schema permits this in the tested configuration.
- **Update violating MUST:** try removing the last `sn` of an entry; expect rejection while the object class still requires it.
- **Unknown attribute:** try adding an attribute not allowed by the schema; observe the actual error and handling.
- **Inheritance and auxiliary:** with custom schemas, test the new `MUST` attributes when adding classes.

Example JUnit 5 test skeleton when the application has `PersonDirectoryWriter` from above and the test directory already contains `ou=people`:

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;

import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

@SpringBootTest
class PersonSchemaIT {
    @Autowired PersonDirectoryWriter writer;
    @Autowired LdapTemplate ldapTemplate;

    @Test
    void createsPersonWithoutOptionalMail() {
        Name dn = writer.create(
                "schema-example", "Schema Example", "Example", null);

        try {
            String surname = ldapTemplate.lookup(
                    dn,
                    (AttributesMapper<String>) attrs ->
                            attrs.get("sn").get().toString());
            assertNotNull(surname);
        } finally {
            ldapTemplate.unbind(dn);
        }
    }
}
```

This test uses a fixed UID for readability; when running repeatedly or concurrently on a shared test directory, allocate unique UIDs, restrict permissions/deletion strictly to entries created by the test, and clean up test data intentionally. Never run create/delete tests on a production directory.

To test a **missing MUST**, do not use `writer.create(...)` which already validates `sn` eagerly, because Java validation will block it before reaching the server. Construct a separate test payload intentionally omitting `sn`, send it to the test directory, and inspect the actual LDAP error. That proves the server enforces the constraint, unlike merely proving the application's validator works.

## 13. Practice Exercises

**Exercise 1.** `inetOrgPerson` inherits from `person`. The `person` class has `MUST (sn $ cn)`. Is an entry with `uid` and `cn` but without `sn` valid?

**Answer:** No, if the directory enforces the standard schema hierarchy. `sn` remains required because it is inherited from `person`.

**Exercise 2.** `mail` is a `MAY` attribute. A user has no `mail`; is it necessary to add `mail: ""` for the entry to be valid?

**Answer:** No. An optional attribute can be **absent**. Sending an empty value is not equivalent to omitting the attribute and may be invalid under syntax/policy rules.

**Exercise 3.** Why might an API need to validate `uid` even though `uid` is not a `MUST` of `inetOrgPerson`?

**Answer:** The API uses `uid` as an identifier and in the RDN `uid=...`, making it required data by business rules and naming conventions. `MAY` does not eliminate application-specific requirements.

**Exercise 4.** An entry has both `cn` and `sn`, yet is rejected when adding a custom-invented `favoriteColor` attribute. Why?

**Answer:** The schema may not permit `favoriteColor` in the active object classes, or this attribute type may not be defined yet. You must check the schema; `MAY` cannot be treated as “allowing any arbitrary attribute.”

**Exercise 5.** A new auxiliary class has `MUST employeeNumber`. An `inetOrgPerson` entry that was previously valid is rejected after adding the new class. Explain.

**Answer:** When the auxiliary class is applied, its `MUST` attributes are added to the existing requirements. The entry needs a valid `employeeNumber` per its definition and corresponding permissions/policies.

**Exercise 6.** A form has `@NotNull` on `surname`. Why should you still test write operations directly against a test directory?

**Answer:** Bean Validation only checks data passing through the code path that uses it. The directory has its own schema, ACLs, syntaxes, and naming rules, and other applications may write data; integration tests confirm that server constraints are genuinely enforced.

## 14. Takeaways

- `MUST` is a **required attribute** per `objectClass`; `MAY` is an **attribute allowed but not required solely by that class**.
- `MUST`/`MAY` rules are **inherited** via `SUP` and can be supplemented by other active object classes, including auxiliary classes.
- For a typical `inetOrgPerson`, `cn` and `sn` are required via `person`; `uid` and `mail` may be schema-optional yet become **business-required**.
- `MUST`/`MAY` differ from `SINGLE-VALUE`, attribute syntax, matching rules, and ACL permissions; all of them still affect write operations.
- `@Entry`, `@Attribute`, and Java fields only describe **ODM mapping**. The directory enforces the schema; the application should validate early to surface clear errors.
- Creating, updating, and deleting attribute values must all keep the entry schema-compliant. When in doubt, inspect schema definitions and test against a dedicated directory.
