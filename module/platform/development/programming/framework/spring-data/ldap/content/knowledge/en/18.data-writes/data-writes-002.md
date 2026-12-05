# Setting Full `objectClasses` and Required Attributes

> **Chapter:** Data Writes  
> **Module:** SPRING_DATA_LDAP — interacting with an LDAP directory using Spring Data LDAP repositories, mapping entries to Java objects, and using Spring LDAP `LdapTemplate` for specific read/write operations.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `objectClass`, `ABSTRACT`, `STRUCTURAL`, `AUXILIARY`, `MUST`, and `MAY` attributes.
2. Derive the set of required attributes from the **object class inheritance chain**, avoiding missing `cn`/`sn` when creating an `inetOrgPerson`.
3. Create schema-compliant LDAP entries using LDIF or `LdapTemplate.bind(...)` with `DirContextAdapter`.
4. Configure `@Entry(objectClasses=...)`, `@Id`, `@Attribute`, and `@Transient` in Spring Data LDAP consistently with the schema.
5. Distinguish schema errors from DN errors, bind permissions, value syntax errors, and verify an entry after writing.

## 1. The Problem: Complete Java Data, Yet LDAP Rejects It

An account management application wants to store a user with the DN:

```text
uid=linh,ou=people,dc=example,dc=org
```

It attempts to send the following entry:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
mail: linh@example.org
```

A standard-schema-compliant LDAP server may return `objectClassViolation (65)` because the entry is missing **`sn`**, even though Java already has `uid`, `cn`, and `mail`. Java default values, JSON validation, or the `@Entry` annotation **do not automatically generate a value for `sn`**.

A valid basic entry needs to include:

```ldif
sn: Nguyen
```

The root cause lies in the schema: `inetOrgPerson` inherits from `organizationalPerson`, which inherits from `person`, and `person` requires both `cn` and `sn`.

**Key takeaway:** before creating an entry, choose the right LDAP classes, trace up through all parent classes, merge all `MUST` attributes, and send valid values along with the appropriate DN and write permissions.

## 2. LDAP Schema Structure

| Concept | Meaning | Example |
| --- | --- | --- |
| `objectClass` | Multi-valued attribute declaring the entry's schema classes | `top`, `person`, `organizationalPerson`, `inetOrgPerson` |
| `SUP` | Superclass; `MUST`/`MAY` attributes are inherited | `inetOrgPerson SUP organizationalPerson` |
| `ABSTRACT` | Abstract class, cannot describe a standalone entry | `top` |
| `STRUCTURAL` | Primary structural type of the entry, following one inheritance chain | `person`, `inetOrgPerson`, `organizationalUnit` |
| `AUXILIARY` | Adds extra attributes when permitted by schema and DIT content rules | Auxiliary classes supported by the directory |
| `MUST` | Required attributes that must have valid values | `person MUST (sn $ cn)` |
| `MAY` | Allowed attributes, not required by schema | `uid`, `mail` of `inetOrgPerson` |

```mermaid
flowchart TD
  A["top — ABSTRACT; requires objectClass"] --> B["person — STRUCTURAL; MUST cn, sn"]
  B --> C["organizationalPerson — STRUCTURAL; inherits cn, sn"]
  C --> D["inetOrgPerson — STRUCTURAL; MAY uid, mail, givenName..."]
  D --> E["Entry uid=linh,ou=people,..."]
```

According to [RFC 4512](https://www.rfc-editor.org/rfc/rfc4512.html), each entry must have a **single structural object class chain**. Therefore `person` → `organizationalPerson` → `inetOrgPerson` is a valid chain. However, you cannot arbitrarily place both `inetOrgPerson` and `organizationalUnit` on the same entry because they are two structural classes with no inheritance relationship.

`MUST` attributes of parent classes remain mandatory on child classes. According to [RFC 4519](https://www.rfc-editor.org/rfc/rfc4519.html), `person` requires `sn` and `cn`. According to [RFC 2798](https://www.rfc-editor.org/rfc/rfc2798.html), `inetOrgPerson` adds `MAY` attributes such as `uid`, `mail`, and `givenName`, without adding new `MUST` attributes beyond the inheritance chain.

### What is truly required for `inetOrgPerson`?

| Attribute | Status per standard schema | When is a value needed? |
| --- | --- | --- |
| `objectClass` | Required on the entry, containing the applicable schema classes | Always |
| `cn` | `MUST` inherited from `person` | Always |
| `sn` | `MUST` inherited from `person` | Always |
| `uid` | `MAY` in `inetOrgPerson` | Needed if `uid=...` is chosen as the RDN or required by business logic |
| `mail` | `MAY` in `inetOrgPerson` | When an email exists and business logic allows/requires it |
| `givenName` | `MAY` in `inetOrgPerson` | When storing a given name |

`uid` is not a `MUST` of `inetOrgPerson` per the RFC, but in the DN example `uid=linh,...` it is the **attribute used as the RDN**. The directory may enforce naming/entry constraints and require a corresponding value. Business requirements such as "email must be present" do not turn `mail` into a `MUST` in the standard schema.

In addition, real directories (OpenLDAP, Active Directory, or other products) may enforce extended schemas, DIT content rules, naming restrictions, ACLs, or custom policies. Therefore, inspect the running schema rather than assuming every server has policies identical to the RFCs.

## 3. Common Schema Patterns When Writing Data

| Entry | Corresponding `objectClasses` | `MUST` Attributes | Notes |
| --- | --- | --- | --- |
| Basic Person | `top`, `person` | `cn`, `sn` | Does not allow `uid`/`mail` by default |
| Organizational Person | `top`, `person`, `organizationalPerson`, `inetOrgPerson` | `cn`, `sn` | Allows `uid`, `mail` per RFC 2798 |
| OU | `top`, `organizationalUnit` | `ou` | Often used as a parent DN, e.g. `ou=people` |
| Member Group | `top`, `groupOfNames` | `cn`, `member` | `member` is a DN; standard `groupOfNames` requires at least one member |

The `top` class has the `objectClass` attribute. An RFC 4512-compliant LDAP server may **automatically add parent classes** when a client declares only the subclass; however, when using Spring LDAP ODM you should declare the full class chain in `@Entry`, because that list is used for mapping and entry creation operations.

If you want to add an auxiliary class to a user, verify whether the directory allows combining that class with the chosen structural class. An auxiliary class can introduce additional `MUST` attributes; adding only the class name without the required values will still cause a schema error.

## 4. Creating Valid LDIF with an Existing Parent

Assume the directory uses the tree:

```text
dc=example,dc=org
└── ou=people
    └── uid=linh
```

The parent `ou=people,dc=example,dc=org` must exist before adding the user. In an empty test directory, you can initialize the entries sequentially:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
```

In a directory that already has the root/OU, only create the new entry; re-importing the parent will hit an **entry already exists** error. The sample above assumes the server accepts the `domain`, `organizationalUnit`, and `inetOrgPerson` schemas. The name and email data are for practice purposes only.

Keep these distinctions in mind:

- `dn: uid=linh,...` is the name/location of the entry;
- `uid: linh` is an attribute of the entry;
- `objectClass` is a **multi-valued attribute**, not a single string containing comma-separated class names.

If LDIF data contains special or non-ASCII characters, follow the encoding and Base64 `::` rules per [RFC 2849](https://www.rfc-editor.org/rfc/rfc2849.html). If generating a DN from Java data, use `LdapNameBuilder` for safe escaping rather than raw string concatenation.

## 5. Implementation with `LdapTemplate`

Spring LDAP provides `DirContextAdapter` to set attributes and `LdapTemplate.bind(DirContextOperations)` to create the entry. The following example assumes `spring.ldap.base=dc=example,dc=org`, the parent `ou=people` already exists, and the `LdapTemplate` bean is configured.

```yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
```

`ldap.example.org` is an illustrative hostname. In a real system, you need the actual URL, trusted CA certificate configuration, and a bind account with permission to create entries under the target OU.

### Java: creating a complete entry

```java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonWriter {

    private final LdapTemplate ldapTemplate;

    public PersonWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void create(String uid, String cn, String sn, String mail) {
        if (uid == null || uid.isBlank()
                || cn == null || cn.isBlank()
                || sn == null || sn.isBlank()) {
            throw new IllegalArgumentException(
                    "uid, cn, and sn must have values");
        }

        // DN relative to spring.ldap.base=dc=example,dc=org.
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        DirContextAdapter entry = new DirContextAdapter(dn);

        entry.setAttributeValues("objectClass", new String[] {
                "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        entry.setAttributeValue("uid", uid);
        entry.setAttributeValue("cn", cn);
        entry.setAttributeValue("sn", sn);

        if (mail != null && !mail.isBlank()) {
            entry.setAttributeValue("mail", mail);
        }

        ldapTemplate.bind(entry);
    }
}
```

Example call against a prepared test directory:

```java
PersonWriter writer = new PersonWriter(ldapTemplate);
writer.create("linh", "Linh Nguyen", "Nguyen", "linh@example.org");
```

**Explanation of design decisions:**

1. `LdapNameBuilder.newInstance("ou=people").add("uid", uid)` creates `uid=linh,ou=people` under the configured base; it handles escaping RDN values according to LDAP DN rules.
2. `setAttributeValues("objectClass", ...)` sets **multiple values** for a single LDAP attribute. The classes form the proper chain for `inetOrgPerson`.
3. `cn` and `sn` are `MUST`; Java validation gives early feedback when blank, while the server still checks schema/syntax/ACL.
4. `uid`, though `MAY` in the schema, is still stored because the application uses it as the RDN.
5. `mail` is optional; do not pass placeholder values or empty strings when absent.
6. `bind` is a creation operation. If the DN already exists, handle the duplicate entry error; do not overwrite the existing entry by default.

**Relative DN note:** `LdapTemplate` is configured with `spring.ldap.base`; passing `dc=example,dc=org` again inside `dn` can duplicate the suffix. If no base is configured, the DN construction must be adjusted accordingly.

### How to add the `objectClass` attribute?

Do not set `objectClass` using a single string like `"top,person,inetOrgPerson"`. That is a single attribute value and does not represent three classes. Use `setAttributeValues` with an array, or multiple `objectClass: ...` lines in LDIF.

To **modify an existing entry**, prefer `ldapTemplate.lookupContext(dn)`, update the desired attributes, and call `ldapTemplate.modifyAttributes(context)`. Do not overuse `rebind`, because a full replacement can cause data loss or violate schema constraints.

## 6. Configuring `@Entry(objectClasses=...)` in Spring Data LDAP

Spring Data LDAP repositories operate through Spring LDAP ODM. Entity classes use annotations from `org.springframework.ldap.odm.annotations`.

```java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

@Entry(objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
})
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

    @Transient
    private String labelForUi;

    public DirectoryPerson() { }

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) { this.commonName = commonName; }

    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

Repository:

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    DirectoryPerson findByUid(String uid);
}
```

According to [Spring LDAP ODM](https://docs.spring.io/spring-ldap/reference/odm.html), `@Entry` defines the LDAP classes to which the entity is mapped; when ODM creates a new entry, **only the declared classes** are written. To map attributes of `inetOrgPerson`, you must declare the relevant classes in the chain as shown. `@Id` must map the DN with type `javax.naming.Name`. JPA/Spring Data Commons `@Id` does not replace ODM `@Id`.

`@Attribute(name="sn")` maps the `surname` field to the LDAP `sn` attribute. Conversely, `labelForUi` is used only in Java, so it carries `@Transient`. **ODM maps fields by default**, even fields without `@Attribute`; if you add a field that does not belong to the schema, the server may reject the write.

The example above **omits `base` in `@Entry`** to clearly illustrate a DN computed relative to `spring.ldap.base`. If your project uses `@Entry(base="ou=people")` and `@DnAttribute`, design the DN/index consistently; do not add `ou=people` or the `ContextSource` base twice.

### Be careful with `repository.save(entity)`

`LdapRepository` provides `save(...)`, but choosing **create** versus **update** depends on the "new entity" state. Under Spring Data's state-detection mechanism, a non-`null` ID can cause the entity to be treated as **already existing**. Therefore, if you manually set the DN and call `save` for a user that does not yet exist, it may take the update path and fail.

Intentional ways to handle this:

- Use `@DnAttribute` with the appropriate `index` so ODM computes the DN from attributes when creating a new entity; understand how `@Entry.base` and `ContextSource` interact for the DN.
- When you must pre-assign the DN and control the new state, examine `Persistable`/`isNew()` and ensure the state flag is not written as an LDAP attribute (use `@Transient` appropriately).
- For scenarios that need to clearly demonstrate adding an entry along with `MUST` attributes, use `LdapTemplate.bind(...)` as shown in Section 5.

You do not need to change your repository creation strategy just because `sn` is missing or `objectClass` is wrong: those are data/schema issues to fix.

## 7. Extension Case: Custom Attributes and Auxiliary Classes

Suppose you want to store `employeeNumber`: RFC 2798 lists this attribute under `MAY` of `inetOrgPerson`. You can add it if the directory supports the corresponding schema and the bind account has permission.

However, if the application has a team-defined field `internalCostCenter`:

1. Look up `attributeTypes` to see whether the attribute name is defined on the server.
2. Look up `objectClasses` to see which class allows or requires `internalCostCenter`.
3. Determine whether that class is `AUXILIARY` or `STRUCTURAL`, whether it is compatible with the `inetOrgPerson` chain, and whether it is permitted by DIT content rules.
4. If the additional class has `MUST` attributes, provide all corresponding values.
5. Synchronize `@Entry` and `@Attribute` mappings, then test creating an entry in a test directory first.

Do not add a new `objectClass` just to "allow" an arbitrary field. RFC 4512 restricts changing the structural class of an existing entry; changing object type may require a migration strategy rather than a direct modification.

## 8. Inspecting the Live Schema

LDAP servers typically publish the subschema DN in the `subschemaSubentry` attribute, which can be queried via the root DSE or a relevant entry. Example against a test OpenLDAP server:

```bash
ldapsearch -x -H ldap://localhost:389 -s base -b "" subschemaSubentry
```

After obtaining the subschema DN (for example `cn=Subschema`, shown here for illustration), query:

```bash
ldapsearch -x -H ldap://localhost:389 \
  -s base -b "cn=Subschema" objectClasses attributeTypes
```

Replace the DN with the actual value; you may need to bind and have permission to view the schema. In real environments, use LDAPS or StartTLS with certificate verification.

When reading an object class, follow `SUP` all the way to the top and merge all `MUST` attributes; also inspect the `MAY` list, supported attribute types, and DIT content rules. That is the authoritative basis for determining what makes a valid entry on a **specific directory**.

## 9. Identifying Common Write Errors

| LDAP result code | Common Issue | How to Fix |
| --- | --- | --- |
| `objectClassViolation (65)` | Missing `MUST`, disallowed attribute, invalid class chain | Check `objectClass` and `MUST`/`MAY` inheritance |
| `undefinedAttributeType (17)` | Attribute does not exist in server schema | Fix attribute name / schema extension |
| `invalidAttributeSyntax (21)` | Value has wrong type/format | Check attribute syntax, e.g., numeric or DN |
| `constraintViolation (19)` | Schema/policy constraint violation | Read diagnostic message and directory policy |
| `noSuchObject (32)` | Parent DN does not exist, wrong base DN | Create parents in order or fix the DN |
| `entryAlreadyExists (68)` | Target DN already exists | Choose another DN or use an intentional update flow |
| `insufficientAccessRights (50)` | Bind DN lacks permission to add entry/write attribute | Verify ACLs and bind account |
| `notAllowedOnRDN (67)` | Attempted to delete an attribute used in the RDN via modify | Use proper rename/ModifyDN operation |
| `objectClassModsProhibited (69)` | Attempted prohibited structural class change | Revisit model and migration plan |

Spring LDAP translates JNDI/LDAP exceptions into Java exceptions. Therefore, inspect the entire **exception chain**, LDAP result code, and server diagnostic message; do not rely solely on the outer exception when troubleshooting.

### Two error cases to distinguish

Missing `sn` in an `inetOrgPerson`:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
```

→ Missing a `MUST` attribute required by `person`, likely resulting in error `65`. **Do not remove `person`**, because `inetOrgPerson` inherits directly from it.

Mixing two structural classes from different chains:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: organizationalUnit
uid: linh
cn: Linh Nguyen
sn: Nguyen
ou: people
```

→ `inetOrgPerson` and `organizationalUnit` are two independent structural classes; adding `ou` does not make the combination valid under the standard.

## 10. Verifying the Entry After Writing

With an LDAP client that has read permissions and a test environment:

```bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=reader,ou=service,dc=example,dc=org" \
  -W \
  -b "uid=linh,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" dn objectClass uid cn sn mail
```

`-W` prompts for the password interactively. Verify that the DN is correct, `objectClass` is accurate, `cn`/`sn` are present, `uid` matches the RDN, `mail` appears when provided, and no unintended internal Java fields were written.

If using Spring Boot embedded LDAP or another test server, build a test suite covering these scenarios:

1. **Happy path:** create an `inetOrgPerson` entry with `cn`/`sn`/`uid`; then read back the exact DN and attributes.
2. **Missing `cn`:** server rejects; no new entry exists.
3. **Missing `sn`:** server rejects; no new entry exists.
4. **Without `mail`:** entry remains valid under the standard schema.
5. **Duplicate DN:** second creation attempt fails with entry already exists.
6. **Non-existent parent:** `noSuchObject` error, distinct from schema errors.
7. **Disallowed attribute:** include an attribute name outside the schema and observe the response.
8. **Input with special characters in RDN:** verify `LdapNameBuilder` produces a safe DN.

For write testing, use a dedicated test directory/LDAP container and an account with only the necessary permissions; do not run destructive error tests against a production directory.

## 11. Another Case: `groupOfNames` Also Has Its Own `MUST`

Group example:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=example,dc=org
```

Under the standard schema, `groupOfNames` requires `cn` and `member`. Thus, an empty group missing `member` may be rejected, even if the Java application allows `members = []`. The parent `ou=groups` must also exist and the bind identity must have permission to create entries/write `member`. This illustrates that each LDAP entry type has its own set of `MUST` attributes.

## 12. Self-Assessment Questions

**Question 1.** In `inetOrgPerson`, are `cn`, `sn`, `uid`, and `mail` `MUST` or `MAY`?  
**Answer:** `cn`/`sn` are `MUST` inherited from `person`; `uid` and `mail` are `MAY` per RFC 2798, though `uid` is still needed if used as the RDN.

**Question 2.** When `spring.ldap.base=dc=example,dc=org`, which relative DN is used to create `uid=mai,ou=people,dc=example,dc=org`?  
**Answer:** `uid=mai,ou=people`, constructed via `LdapNameBuilder.newInstance("ou=people").add("uid","mai").build()`.

**Question 3.** Why can an entity with `@Attribute(name="mail")` still fail when `@Entry` only contains `top` and `person`?  
**Answer:** ODM does not describe classes that govern the `mail` attribute, while standard `person` does not allow `mail`; you must use `inetOrgPerson` or an appropriate schema class and declare it completely.

**Question 4.** How do `noSuchObject (32)` and `objectClassViolation (65)` differ?  
**Answer:** `32` usually relates to a non-existent DN/parent; `65` usually indicates a schema violation involving `objectClass`/`MUST`/`MAY`.

## 13. Pre-Write Checklist

- [ ] Identified the `DN`, RDN, and verified the parent DN exists; did not double-append the base DN.
- [ ] Selected the proper `objectClass` chain without mixing independent structural classes.
- [ ] Looked up and provided all `MUST` attributes of the class and its parent classes.
- [ ] Distinguished schema `MUST` attributes from RDN constraints and business requirements.
- [ ] Stored `MAY` attributes only when data has a value and the server permits them.
- [ ] Declared full classes in `@Entry(objectClasses=...)`, used `javax.naming.Name` for `@Id`, and marked non-persisted fields `@Transient`.
- [ ] Understood `save` create/update behavior when an entity has a DN.
- [ ] Built DNs with `LdapNameBuilder` and secured binds with LDAPS/StartTLS where appropriate.
- [ ] Verified ACLs, handled duplicate DN/schema errors, and read back the entry after creation.
- [ ] Ran tests against a writable test directory without exposing sensitive data.

## References

- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html)
- [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html)
- [RFC 2798 — inetOrgPerson Object Class](https://www.rfc-editor.org/rfc/rfc2798.html)
- [RFC 2849 — LDAP Data Interchange Format](https://www.rfc-editor.org/rfc/rfc2849.html)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP — DirContextAdapter: Adding and Updating Data](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html)
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — LdapNameBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapNameBuilder.html)
- [Spring Data LDAP — Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring Data LDAP — Entity State Detection](https://docs.spring.io/spring-data/ldap/reference/data-commons/is-new-state-detection.html)
