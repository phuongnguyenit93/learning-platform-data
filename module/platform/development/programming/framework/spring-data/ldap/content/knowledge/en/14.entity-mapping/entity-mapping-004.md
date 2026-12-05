# Configuring Entity Base in the Directory Tree

When accessing LDAP through **Spring Data LDAP**, a Java object is not stored in a "table" like in JPA. It corresponds to an **entry** in a directory tree (Directory Information Tree – DIT). An entry's position is determined by its **Distinguished Name (DN)**. Therefore, configuring the base is one of the most important decisions when mapping entities: the wrong base can cause the application to miss users, create entries in the wrong branch, or mishandle DNs.

This lesson belongs to the **Entity Mapping** chapter of `SPRING_DATA_LDAP`. You will coordinate three frequently confused concepts: **the base DN of `ContextSource`**, **`@Entry(base=...)` of the Java class**, and **`@Id` holding the DN of each entry**. The content covers Java examples, LDIF, repositories/`LdapTemplate`, CRUD, DN builders, multi-OU hierarchies, security, and testing with a directory.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain DN, RDN, naming context, search base, and an entry's position in the DIT.
2. Distinguish the effect of `spring.ldap.base` from `@Entry(base=...)` and `@Id`.
3. Determine relative/full DNs using a clear path-composition rule.
4. Declare `@Entry`, `@Id`, `@DnAttribute`, `@Attribute`, and `@Transient` in their proper roles.
5. Create and find entities in the `ou=people` branch using ODM or Spring Data LDAP repositories.
6. Use `LdapTemplate` with appropriate search base/scope and safe filters.
7. Avoid duplicated base errors, wrong RDN ordering, and passing full DNs where relative DNs are expected.
8. Test the mapping with LDIF, an LDAP server, and the application's actual Bind account.

## 2. Start from the LDAP Tree, Not from Java

Suppose a directory serving a corporate directory has this tree:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=groups
│   └── cn=engineering
└── ou=service
    └── cn=svc-reader
~~~

A user has the full DN:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

The components:

| Concept | Example | Meaning |
| --- | --- | --- |
| Naming context | `dc=example,dc=org` | Root data subtree served by the directory. |
| OU holding users | `ou=people,dc=example,dc=org` | A branch in the tree. |
| Lan's RDN | `uid=lan` | Entry name relative to its immediate parent entry. |
| Full DN | `uid=lan,ou=people,dc=example,dc=org` | Name distinguishing the entry in the directory. |
| Search base | `ou=people,dc=example,dc=org` | Starting point for a Search operation. |
| Bind DN | `cn=svc-reader,ou=service,dc=example,dc=org` | Identity of the connecting account, **not** a search base. |

In this example, `uid` is an LDAP attribute name that is also used as the RDN. This is a **design convention**: you may also encounter entries using `cn` as the RDN, or users located across multiple sub-OUs.

### LDIF of the user entry

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
~~~

The `inetOrgPerson` schema inherits from `organizationalPerson` and `person`. Therefore, `cn` and `sn` remain mandatory. `objectClass` describes **what type the entry is**; the DN tells **where the entry resides**. `@Entry(base)` does not replace schema requirements.

## 3. Three Base Layers to Distinguish

The same user can be described at three levels:

~~~mermaid
flowchart TD
    A["ContextSource.base<br/>dc=example,dc=org"] --> B["@Entry(base)<br/>ou=people"]
    B --> C["RDN from uid<br/>uid=lan"]
    C --> D["Full LDAP Entry<br/>uid=lan,ou=people,dc=example,dc=org"]
~~~

### 3.1. `spring.ldap.base`: shared root of ContextSource

Spring Boot example:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=svc-reader,ou=service,dc=example,dc=org
    password: "${LDAP_BIND_PASSWORD}"
~~~

In this configuration, `ContextSource` sets the root **`dc=example,dc=org`**. DNs passed into ordinary `LdapTemplate` operations can be **relative** to that root.

For example, operating on the relative DN:

~~~text
uid=lan,ou=people
~~~

will correspond to the full LDAP entry:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

This configuration applies uniformly to components sharing that `ContextSource`: user entities, groups, and queries executed by `LdapTemplate`.

**Note:** `spring.ldap.username` is the DN used for authentication (Bind) and normally must be the **full DN** of the service account, even when `spring.ldap.base` is set. Do not guess and append or strip `dc=example,dc=org` on the Bind DN.

### 3.2. `@Entry(base=...)`: logical root of an entity type

~~~java
@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class DirectoryPerson {
    // ...
}
~~~

`@Entry(base="ou=people")` specifies the root of the entries represented by the `DirectoryPerson` class. According to the Spring LDAP ODM API, **this base is appended to DNs computed by ODM** from fields annotated with `@DnAttribute`.

This is **entity metadata**, not server connection configuration; it does not create the `ou=people` entry, and it is **not an authorization policy**. The directory must already have the `ou=people` branch before child entries can be created.

### 3.3. `@Id`: DN of a specific entry

~~~java
@Id
private Name dn;
~~~

This field stores the LDAP identity of **a single entry**. The required type is `javax.naming.Name`, which can be represented by `LdapName`. Do not use `Long`, `UUID`, or mistakenly import `org.springframework.data.annotation.Id` as is common with some other repository types.

When `ContextSource` has a base, Spring's LDAP APIs typically work with **DNs relative to the context**. For Lan's entry, an example is `uid=lan,ou=people`. The DN in `@Id` does not automatically become a standalone RDN `uid=lan` simply because the entity has `@Entry(base="ou=people")`.

**Point to test:** a crucial distinction is whether the DN is **computed by ODM from `@DnAttribute`** or **assigned directly to `@Id` by the developer**. `@Entry(base)` is used for DN computation; do not assume the framework will automatically fix every explicit DN or safely strip duplicated bases. Verify actual behavior before write operations.

## 4. DN Composition Rule for the Basic Example

For an employee residing directly under `ou=people`:

| Layer | Value |
| --- | --- |
| ContextSource base | `dc=example,dc=org` |
| Entity base | `ou=people` |
| RDN | `uid=lan` |
| DN relative to ContextSource | `uid=lan,ou=people` |
| Full DN | `uid=lan,ou=people,dc=example,dc=org` |

You can remember it with this diagram:

~~~text
uid=lan  +  ou=people  +  dc=example,dc=org
   |             |                |
   |             |                +-- ContextSource base
   |             +------------------- @Entry(base)
   +-------------------------------- Entry RDN
~~~

**Do not swap positions:** `uid=lan,ou=people` and `ou=people,uid=lan` are two structurally different DNs. The leftmost side is the RDN closest to the entry; moving right moves toward the root of the tree.

Do not assume every DN passing through Spring LDAP should always be joined with commas using a manual formula. DNs have escaping syntax and can contain complex RDNs. The formula above helps **visualize the structure**, while Java code should use `LdapNameBuilder` or `LdapName`.

## 5. Entity Example with @Entry(base) and @DnAttribute

`@DnAttribute` maps part of a DN to a Java field. When `index` is declared, Spring LDAP ODM can **compute the DN for the entity** during creation, lookup for updates, or deletion, combined with `@Entry`'s base.

`DirectoryPerson.java`:

~~~java
package com.example.directory.model;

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

    // index=0: RDN closest to @Entry(base) in the computed DN.
    // Also, uid is an LDAP attribute to be stored on the entry.
    @DnAttribute(index = 0)
    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getFullName() { return fullName; }
    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getSurname() { return surname; }
    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) {
        this.email = email;
    }
}
~~~

Roles not to confuse:

- `@Entry` declares the **objectClass** and base of the entity class. When **creating**, ODM only uses the set of object classes declared in the mapping metadata.
- `@Id` holds the DN, of type `Name`. Not the user ID field `uid`.
- `@DnAttribute(index=0)` makes `uid` participate in the **computed** DN. When there is only one RDN component before `@Entry(base)`, `uid` is that RDN.
- `@Attribute(name="uid")` keeps `uid` mapped as an LDAP attribute with a value. `@DnAttribute` **does not automatically make the field transient**.
- `cn` and `sn` are mandatory attributes from the object class chain `person → organizationalPerson → inetOrgPerson`.
- `mail` is an optional attribute under the standard schema, though it may be required by application business rules.

If actual entries have additional object classes beyond the configuration or attributes defined by an extended schema, adjust the mapping accordingly. Do not treat `@Entry` as a mechanism that automatically alters the schema on the LDAP server.

## 6. Creating an Entry with ODM to Observe DN Calculation

Using `LdapTemplate` with ODM:

~~~java
import org.springframework.ldap.core.LdapTemplate;

public class PersonCreator {

    private final LdapTemplate ldapTemplate;

    public PersonCreator(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createLan() {
        DirectoryPerson person = new DirectoryPerson();
        person.setUid("lan");
        person.setFullName("Nguyen Thi Lan");
        person.setSurname("Nguyen");
        person.setEmail("lan@example.org");

        // Do not accept a full DN from an HTTP request.
        // ODM computes the DN from @DnAttribute(index=0) and @Entry(base).
        ldapTemplate.create(person);
    }
}
~~~

With `spring.ldap.base=dc=example,dc=org`, the expected entry read back from the directory is:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
~~~

**Conditions for successful creation:**

1. Naming context `dc=example,dc=org` and parent entry `ou=people` must exist.
2. Server must have the `inetOrgPerson` schema loaded.
3. Connecting account must have **Add** permission on the target branch.
4. `uid` is valid per business rules and no entry with the same DN exists.
5. `cn` and `sn` must have schema-compliant values.
6. Field types, mapper, and Spring LDAP version must support the ODM configuration in use.

Because this example computes the DN via `@DnAttribute`, **let ODM generate the DN**; do not simultaneously assign `@Id` with a DN already containing `ou=people` and assume the framework will always handle it "only once". If you choose explicit DN assignment, follow the different rules in Section 8.

## 7. Finding Entities: Repositories and Query Scope

A Spring Data LDAP repository uses the ODM-declared entity:

~~~java
import java.util.Optional;

import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    Optional<DirectoryPerson> findByUid(String uid);
}
~~~

Call:

~~~java
Optional<DirectoryPerson> person = repository.findByUid("lan");
~~~

Notes:

- `findByUid` is derived from the Java property name `uid` and LDAP mapping `@Attribute(name="uid")`.
- `Optional` means the application expects at most one result. The LDAP schema does not automatically enforce `uid` uniqueness across **all DNs**, so data constraints must be designed within scope.
- `@Entry(base="ou=people")` describes where the entity's entries normally reside, but do not treat this annotation as an **ACL**, or assume all custom queries regardless of base/scope are locked inside `ou=people`.
- For multi-condition queries, use `LdapTemplate` or `LdapQueryBuilder` to make base, scope, and filter explicit.

### Finding with LdapTemplate using an explicit base

~~~java
import java.util.List;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public class PersonSearchService {

    private final LdapTemplate ldapTemplate;

    public PersonSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryPerson> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid is required");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .countLimit(20)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.find(query, DirectoryPerson.class);
    }
}
~~~

Here `.base("ou=people")` on `LdapQueryBuilder` specifies the **search base** for this Search operation. It is interpreted relative to `ContextSource.base`, not as an instruction to "append `ou=people` onto itself" from `@Entry`.

With `SearchScope.ONELEVEL`, the query searches **direct children** of `ou=people`. If employees reside deeper under `ou=engineering,ou=people`, consider `SearchScope.SUBTREE`, while controlling Search size/time limits.

### Comparison table of base types

| Where Declared | Example | Scope of Effect |
| --- | --- | --- |
| `spring.ldap.base` | `dc=example,dc=org` | Shared root for ContextSource's LDAP operations. |
| `@Entry(base)` | `ou=people` | Root metadata of the entity, used when ODM computes DNs. |
| `LdapQueryBuilder.base(...)` | `ou=people` | Starting point specifically for the Search request being built. |
| `@Id Name dn` | `uid=lan,ou=people` | Name of **one** entry, usually relative to ContextSource. |
| `groupOfNames.member` | `uid=lan,ou=people,dc=example,dc=org` | **Attribute value** referencing an entry, requires a full DN. |

## 8. When You Want to Assign the DN Explicitly Instead of Letting ODM Compute It

Some business cases use complex RDNs, need to determine the OU dynamically, or must move entries across branches. In such cases, you can choose to **build the DN in service code** and use `LdapTemplate.bind(...)` or the appropriate ODM API.

Example of building a context-relative name:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();

// uid=lan,ou=people
~~~

Building a full name if genuinely needed:

~~~java
Name fullDn = LdapNameBuilder
        .newInstance("dc=example,dc=org")
        .add("ou", "people")
        .add("uid", "lan")
        .build();

// uid=lan,ou=people,dc=example,dc=org
~~~

**Do not pass `fullDn` directly into every operation if `ContextSource` already has a base.** Under this lesson's configuration, ordinary `LdapTemplate` operations expect the relative DN `uid=lan,ou=people`. This difference is a common source of duplicated-base errors.

When using an explicit `@Id` on an entity, standardize on one DN convention (relative to ContextSource) and test read/create/update/delete. `@Entry(base)` applies to **computed** DNs; do not rely on the framework to "auto-correct" manually misconstructed DNs.

### Example of creating an entry directly with LdapTemplate.bind

When you want to control the DN and attributes yourself instead of relying on `@DnAttribute`:

~~~java
import java.util.List;
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class ExplicitDnCreator {

    private final LdapTemplate ldapTemplate;

    public ExplicitDnCreator(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void create(String uid, String cn, String sn) {
        if (uid == null || !uid.matches("[a-z][a-z0-9_-]{2,31}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        Attributes attrs = new BasicAttributes(true);
        BasicAttribute classes = new BasicAttribute("objectClass");
        for (String clazz : List.of(
                "top", "person", "organizationalPerson", "inetOrgPerson")) {
            classes.add(clazz);
        }

        attrs.put(classes);
        attrs.put("uid", uid);
        attrs.put("cn", cn);
        attrs.put("sn", sn);

        ldapTemplate.bind(dn, null, attrs);
    }
}
~~~

In `LdapTemplate`, `bind(dn, null, attrs)` is an **entry creation** operation, not an LDAP Bind for connection authentication. The snippet illustrates the flow when the service builds the DN; in a real project, validate `cn`/`sn`, handle DN conflicts, restrict write permissions, and do not allow clients to pick the OU arbitrarily.

The ODM approach in Section 6 and the `bind` approach here are **two implementation styles**. Pick one primary approach per use case to avoid duplicated base calculation/attachment.

## 9. Multi-OU Tree Configuration: Is an Entity's Base Fixed?

When users are organized by department, the tree may look like:

~~~text
dc=example,dc=org
└── ou=people
    ├── ou=engineering
    │   └── uid=lan
    └── ou=sales
        └── uid=mai
~~~

Here `@Entry(base="ou=people")` can hold the **common root**, while the remaining DN components are computed from fields annotated with `@DnAttribute(index=...)`.

### How `@DnAttribute` indexing works

Example of two identifying fields on another entity:

~~~java
@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class DepartmentPerson {

    @Id
    private Name dn;

    @DnAttribute(index = 1)
    @Attribute(name = "uid")
    private String uid;

    @DnAttribute(index = 0)
    @org.springframework.ldap.odm.annotations.Transient
    private String ou;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    // Constructors/getters/setters added in the application.
}
~~~

If `uid=lan` and `ou=engineering`, the expected computed DN is:

~~~text
uid=lan,ou=engineering,ou=people
~~~

Full DN:

~~~text
uid=lan,ou=engineering,ou=people,dc=example,dc=org
~~~

Spring LDAP documentation illustrates `index=0` for the RDN component **closest to the base** and `index=1` for the component to its left. `@Transient` on the `ou` field in this example makes it used only for building the DN, **not** written as an `ou` attribute on the user entry. `ou` can be kept as an entry attribute if the schema and business rules allow, provided the mapping is declared accordingly.

**Important precondition:** the parent entry `ou=engineering,ou=people,dc=example,dc=org` must exist before creating Lan. `@Entry` and `@DnAttribute` do not automatically create parent OUs. Additionally, when searching:

- `ONELEVEL` under `ou=people` only finds immediate child OUs, **not** Lan/Mai at deeper levels.
- `SUBTREE` under `ou=people` can find entries in sub-OUs as well (if the filter matches and ACLs permit).
- When the organization changes OU structure, design a Move/Rename workflow; do not merely edit a string in Java and assume all `member` links have been updated.

For a complex multi-OU tree or frequent branch moves, building the DN manually may be easier to control than asking ODM to compute every case. Compare both approaches via integration tests.

## 10. Does Changing an Entity's Base Move Data?

**No.** Editing the annotation:

~~~java
@Entry(base = "ou=staff", objectClasses = { /* ... */ })
~~~

does not create a new OU and does not automatically move old entries out of `ou=people`. It only changes how the application describes/computes entry locations.

If employees are still stored under `ou=people` while newly deployed code searches only under `ou=staff`, the following may occur:

- Queries/repositories fail to find existing entries.
- New create operations go into a different OU.
- `NameNotFoundException` if `ou=staff` does not exist yet.
- Data for the same user exists in two branches, or duplicate `uid` values appear under different DNs.
- Groups have `member` pointing to old DNs, while a system searching under the new base cannot see the users.

When migrating from `ou=people` to `ou=staff`, a plan is required:

1. Create the target OU according to schema and ACLs.
2. Determine source/target DNs for each entry.
3. Use LDAP **Modify DN / Rename / Move** per server capabilities and relevant permissions.
4. Check references in group `member` or other DN attributes; referential integrity updates are not enabled by default on every directory.
5. Check other systems storing old DNs.
6. Switch application configuration and observe Search/CRUD results.
7. Have a rollback or reconciliation plan for partially migrated entries.

Changing an annotation **is not a data migration**. Do not treat changing a base like renaming a table in a relational database.

## 11. Comparing Base Organization Across Multiple Entities

An application may have both users and groups:

~~~java
@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
class PersonEntry {
    @Id Name dn;
    // ...
}

@Entry(
    base = "ou=groups",
    objectClasses = { "top", "groupOfNames" }
)
class GroupEntry {
    @Id Name dn;
    // ...
}
~~~

Both share `ContextSource.base=dc=example,dc=org`.

| Entity | `@Entry(base)` | Full DN Example |
| --- | --- | --- |
| `PersonEntry` | `ou=people` | `uid=lan,ou=people,dc=example,dc=org` |
| `GroupEntry` | `ou=groups` | `cn=engineering,ou=groups,dc=example,dc=org` |

This allows a module to map **hierarchical entries** while sharing a single connection configuration. However, the group entity must use its own schema (`groupOfNames` requires `cn` and at least one `member`); you cannot apply `inetOrgPerson` to groups simply to reuse a Java class.

### Reference DNs in groups must be full DNs

In `groupOfNames`, the `member` attribute holds member DNs:

~~~ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering
member: uid=lan,ou=people,dc=example,dc=org
~~~

When using `LdapTemplate` with `ContextSource.base=dc=example,dc=org`, the DN **used to modify the group** can be `cn=engineering,ou=groups`. However, the **value of the `member` attribute** must be `uid=lan,ou=people,dc=example,dc=org`.

This is an important exception to the "use relative DNs" rule: **DNs stored inside attribute values or used when Binding usually must be fully qualified**, because the LDAP server needs to resolve the referenced object across the entire tree.

## 12. Safety When Working with Base and DN

### 12.1. Do not let clients decide the LDAP branch

Example of a request that should not be accepted directly:

~~~json
{
  "uid": "lan",
  "dn": "uid=lan,ou=admins,dc=example,dc=org",
  "objectClasses": ["inetOrgPerson", "otherClass"]
}
~~~

The client should send a business ID, while the service determines the permitted branch:

~~~java
Name safeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", validatedUid)
        .build();
~~~

`@Entry(base)` **does not prevent a user with LDAP privileges from accessing other branches**; to protect data, use server-side ACLs and check API caller authorization. Do not rely solely on the path in the annotation.

### 12.2. DN escaping and filter escaping are not the same

- DNs follow RFC 4514 syntax; use `LdapNameBuilder` or `LdapName`.
- Search filters follow RFC 4515 syntax; use `LdapQueryBuilder`, `EqualsFilter`, or an appropriate escaping API.
- `uid=lan*` in a filter is a different scenario from a DN containing a literal `*` character.
- Only accept attribute/filter names from an allowlist; do not concatenate raw expressions supplied by an HTTP client.

Example of a proper query:

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(inputUid);
~~~

Avoid:

~~~java
// DO NOT use with untrusted input:
String rawFilter = "(uid=" + inputUid + ")";
~~~

### 12.3. TLS and connection accounts

- Use **LDAPS** or **StartTLS established before Simple Bind**.
- Verify the certificate chain, trusted CA, and hostname.
- Never commit Bind passwords to source control.
- Use read-only accounts for lookups; grant Add/Modify/Delete permissions only when the API genuinely needs them.
- If multiple OUs have different security policies, configure branch-level ACLs; do not use `@Entry(base)` as a security boundary.
- Do not log sensitive DNs or profile attribute values unnecessarily.

## 13. Common Errors When Configuring Base

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| `No Such Object (32)` | Wrong base DN or parent OU does not exist yet. | Use `ldapsearch` to check naming context and parent entry. |
| Search returns empty | Wrong search base/scope, non-matching LDAP filter, or ACL hiding data. | Compare `base` + `scope` + filter with CLI using the same Bind DN. |
| Duplicated `ou=people` or `dc=example,dc=org` in DN | Manually built a full DN even though ContextSource/ODM already adds the base. | Distinguish DNs computed by `@DnAttribute` from explicitly assigned DNs. |
| Repository cannot find old entries after deploy | `@Entry(base)` changed while actual entries remain in the old branch. | Search directly and plan a Move/Rename. |
| Entry creation fails with `objectClassViolation` | Missing `cn`/`sn` or object class mapping violates schema. | Check LDIF and `@Entry(objectClasses)` metadata. |
| `Insufficient Access Rights (50)` | Bind account lacks read/write permission on that branch. | Verify ACLs with the exact service account. |
| `NameAlreadyBoundException` | DN already exists; possibly due to running fixtures repeatedly. | Search by DN and handle conflicts. |
| Reading group returns no members | Relative DN used as `member` value or missing read permission. | Verify full DNs in the `member` attribute. |
| `findByUid` returns multiple results | `uid` is not constrained to be unique within scope. | Design a uniqueness policy and handle duplicate data. |
| `ONELEVEL` search misses users in sub-OUs | Entries live deeper than the search base. | Use controlled `SUBTREE` or adjust the search base. |
| Changed `@Entry(base)` and expected entries to move automatically | Annotations do not perform migrations. | Create a Modify DN plan and verify group references. |
| TLS fails | Untrusted CA or hostname mismatch. | Fix certificate/truststore; do not disable TLS verification. |

## 14. Hands-On Verification with ldapsearch

Assume an OpenLDAP test server with naming context `dc=example,dc=org`, branch `ou=people`, and Lan's entry from Section 2. Use a test account with read permission on the right branch, and LDAPS with a valid certificate.

### 14.1. Check the naming context

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "dc=example,dc=org" -s base \
  "(objectClass=*)" dn objectClass
~~~

If the root entry does not exist, operations under `ou=people` will not work according to the expected structure either.

### 14.2. Check the parent entry

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s base \
  "(objectClass=organizationalUnit)" dn ou
~~~

Expect the entry `ou=people,dc=example,dc=org`. Having the branch name in `@Entry(base)` does not replace creating the parent OU on the server.

### 14.3. Check users in the OU

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(&(objectClass=inetOrgPerson)(uid=lan))" \
  dn objectClass uid cn sn mail
~~~

Expect to find `uid=lan,ou=people,dc=example,dc=org`. If the LDAP CLI finds it while the repository does not, focus on checking **ContextSource base**, `@Entry(base)`, `@Id`, search base/scope, and how ODM builds the DN before suspecting missing data.

The `-W` option prompts for the password interactively, avoiding writing passwords on the command line. Do not use real data and do not disable TLS verification in labs.

## 15. Integration Testing Matrix

A good test must verify the **DN in the directory**, not just assert Java fields.

| Test Case | Setup | Expectation |
| --- | --- | --- |
| ODM creates under the right base | `@Entry(base="ou=people")` + `@DnAttribute(index=0)` with `uid=lan`. | Entry at `uid=lan,ou=people,dc=example,dc=org`. |
| Parent OU does not exist | `ou=people` does not exist yet. | Entry creation fails; application reports a controlled error. |
| Missing schema-required attribute | Missing `sn` when creating `inetOrgPerson`. | Directory rejects per schema. |
| Correct query base | `LdapQueryBuilder.base("ou=people")`, scope ONELEVEL. | Finds users directly under this OU. |
| Query scope too narrow | User resides under `ou=engineering,ou=people`. | ONELEVEL misses it; SUBTREE can find it. |
| DN relative to context | Access `uid=lan,ou=people`. | Right entry within the naming context. |
| Full DN passed where relative DN is expected | Access with `uid=lan,ou=people,dc=example,dc=org` when context already has base. | Do not assume the framework strips the base; test to catch duplication errors. |
| Inconsistent `@Entry(base)` and explicit DN | Manually assign `@Id` to the wrong branch. | Detect error before writing to the wrong entry. |
| Multi-level `@DnAttribute` | Have `ou=engineering` and `uid=lan` in the DN. | Computed DN is `uid=lan,ou=engineering,ou=people` relative to context. |
| Changed annotation without migrating data | Only change base from people to staff. | Old entries remain in people; no automatic migration occurs. |
| Group containing `member` | Reference Lan from Engineering. | `member` value is a full DN. |
| Read-only service account | Attempt `save` or `create`. | Directory rejects write operation per ACL. |
| Username with special characters | Call builder and filter with test input. | Properly escaped; no unintended RDN or filter injection. |
| TLS invalid certificate | Invalid CA/hostname configuration. | Connection fails; does not downgrade to plaintext. |

### Example JUnit test

You can use Spring Boot Test with a test LDAP directory pre-populated with entries. The following example only reads data and does not modify shared data:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

@SpringBootTest
class EntityBaseIntegrationTest {

    @Autowired LdapTemplate ldapTemplate;

    @Test
    void findsPersonInExpectedOu() {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .where("uid").is("lan");

        List<DirectoryPerson> people =
                ldapTemplate.find(query, DirectoryPerson.class);

        assertEquals(1, people.size());
        assertEquals("lan", people.get(0).getUid());
        assertEquals("Nguyen Thi Lan", people.get(0).getFullName());
    }
}
~~~

Other integration tests should create a user with `@DnAttribute`, then run `ldapsearch` or a lookup to confirm the **actual full DN**. This is especially important if the same application uses multiple different contexts/bases.

## 16. Choosing a Base Strategy in Real Projects

There are three common approaches:

| Design | Advantages | Cautions |
| --- | --- | --- |
| One shared ContextSource base, multiple `@Entry(base)` | Easy to manage multiple user/group entities in the same domain. | Need to understand computed DNs and how repositories/ODM use base. |
| ContextSource base set directly to the application's OU | Short relative DNs; fits services using only one branch. | Harder to operate on groups/other branches with the same context; remember full DNs for references. |
| Shared ContextSource base + explicit DN via `LdapNameBuilder` | Flexible when nesting, creating, and moving entries. | Service code must enforce a consistent DN convention; easy to duplicate base if assembled incorrectly. |

The choice depends on the DIT model, access permissions, number of entry types, and likelihood of OU changes. A useful rule is to choose **one stable root at ContextSource**, declare **each entity's root explicitly**, and use **only one DN construction strategy** per use case.

## 17. Practice Exercises

**Exercise 1 – Compute DN.** With `spring.ldap.base=dc=example,dc=org`, `@Entry(base="ou=people")`, and `uid=mai` as RDN, write the relative DN and full DN. Answer: `uid=mai,ou=people` and `uid=mai,ou=people,dc=example,dc=org`.

**Exercise 2 – Detect wrong base.** An application already has `ContextSource.base=dc=example,dc=org` but passes `uid=lan,ou=people,dc=example,dc=org` into an operation expecting a relative DN. Explain why you should check for root duplication and fix it using a DN builder.

**Exercise 3 – Two entities.** Create `@Entry(base="ou=groups")` for a `groupOfNames` entry and `@Entry(base="ou=people")` for users. State the DN used to operate on the group and the full DN required in `member`.

**Exercise 4 – Multi-level OU.** Place Lan at `uid=lan,ou=engineering,ou=people,dc=example,dc=org`. Choose the appropriate `@DnAttribute` indices and compare `ONELEVEL`/`SUBTREE` search results from `ou=people`.

**Exercise 5 – Migration.** When changing branches from `ou=people` to `ou=staff`, design a checklist for moving entries and verifying groups referencing them by DN. Why is editing the annotation alone not enough?

**Exercise 6 – Security.** For an API receiving `uid` from a client, build the DN using `LdapNameBuilder` and the Search filter using `LdapQueryBuilder`. Explain the roles of LDAP ACLs and HTTP authn/authz.

## 18. Self-Review Questions

1. Does `@Entry(base="ou=people")` create the `ou=people` entry on the directory?
2. How do `spring.ldap.base` and `@Entry(base)` differ in scope of effect?
3. What data type must `@Id` use? Does it represent the DN or `uid`?
4. When `@DnAttribute(index=0)` is declared on `uid`, what does ODM use it for?
5. Why does `@DnAttribute` not automatically cause a Java field to be skipped when writing LDAP attributes?
6. When is `@Transient` needed for a DN component?
7. With `ContextSource.base=dc=example,dc=org`, what DN is used for operations looking up an entry relatively?
8. Why must `groupOfNames.member` contain full DNs?
9. Why does `SearchScope.ONELEVEL` not find entries in grandchild OUs?
10. Does changing `@Entry(base)` automatically Move/Rename existing entries?
11. What should you check when `ldapsearch` finds an entry but the repository does not?
12. Why does `@Entry(base)` not replace ACLs and API caller authentication?

**Key takeaway:** `spring.ldap.base` sets the root for **ContextSource**; `@Entry(base)` describes the root of **an entity class** and participates in DN computation via ODM; `@Id` represents the DN of **a single entry**. With Lan's user example: **`uid=lan` + `ou=people` + `dc=example,dc=org`** produces the full DN `uid=lan,ou=people,dc=example,dc=org`. Avoid manual DN string concatenation, do not confuse search base with Bind DN, and verify actual mappings using a test directory.

### References

- [Spring LDAP – Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@DnAttribute`, `@Attribute`, and DN computation.
- [Spring LDAP – @Entry API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/annotations/Entry.html): meaning of the `base` and `objectClasses` properties.
- [Spring LDAP – Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource.base`, relative/full DNs, and Bind DN configuration.
- [Spring Data LDAP – Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): repositories with `@Id` of type `Name`.
- [Spring Data LDAP – Usage](https://docs.spring.io/spring-data/ldap/reference/ldap/usage.html): `@Entry(base)` entity examples and repository access.
- [RFC 4512 – LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DIT, DN, schema, and object classes.
- [RFC 4514 – LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN/RDN and escaping.
- [RFC 4515 – LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filters and escaping search values.
