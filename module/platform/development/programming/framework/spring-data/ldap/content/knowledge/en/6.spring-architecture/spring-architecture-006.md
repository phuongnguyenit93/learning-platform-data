# ObjectDirectoryMapper and the ODM Mapping Mechanism

In **Spring Data LDAP**, an LDAP entry is not a row in an SQL table. An entry has a **Distinguished Name (DN)** that locates it in the directory tree, multiple attributes that can be multi-valued, and one or more `objectClass` values governing its valid structure. So developers do not have to manually read each `javax.naming.directory.Attribute` for every query, Spring LDAP provides **Object–Directory Mapping (ODM)**: the mechanism for converting between LDAP entries and Java objects. The central component of this mechanism is **`ObjectDirectoryMapper`**.

Within the **Spring Architecture** chapter, this lesson explains the position, responsibilities, and processing flow of `ObjectDirectoryMapper`; how `@Entry`, `@Id`, `@Attribute`, and `@DnAttribute` work together; its relationship with `LdapTemplate` and `LdapRepository`; the differences between ODM and `AttributesMapper`/`ContextMapper`; and what must be tested regarding DNs, schemas, CRUD, LDAP filters, access permissions, and connection security.

**Core idea:** ODM handles **data mapping**; it does not create LDAP schemas, determine access permissions on its own, generate arbitrary DNs, solve synchronization, or allow the application to view entries outside the directory's scope.

## 1. Starting from a Real LDAP Entry

Suppose a directory serves the naming context `dc=example,dc=org` with the following branches:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=u1001
│   └── uid=u1002
├── ou=groups
│   └── cn=developers
└── ou=service-accounts
    └── cn=svc-reader
```

An entry in LDIF:

```ldif
dn: uid=u1001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: u1001
cn: An Nguyen
sn: Nguyen
givenName: An
mail: an.nguyen@example.org
telephoneNumber: +84-28-0000-1234
```

This entry has characteristics that a Java object must represent accurately:

- **`dn`** is the current distinguished name: `uid=u1001,ou=people,dc=example,dc=org`.
- **RDN** `uid=u1001` is the name component placed beneath the parent `ou=people`.
- **`objectClass`** is a multi-valued attribute; in this example, the classes follow a standard inheritance hierarchy in the schema.
- **`uid`, `cn`, `sn`, `mail`** are LDAP attributes, not columns in a relational table.
- The **Schema** governs required attributes, optional attributes, value types, and matching rules.
- Read/write operations are further constrained by **ACLs** and the permissions of the account bound to the server.

When turning this entry into a `DirectoryPerson`, we have two options: map it manually with a custom mapper, or let the annotation-driven ODM mechanism do most of the work.

## 2. What Problem Does ODM Solve?

An application can call `LdapTemplate.search(...)` and extract values directly from `Attributes`:

```java
AttributesMapper<PersonView> mapper = attributes ->
        new PersonView(
                (String) attributes.get("uid").get(),
                (String) attributes.get("cn").get());
```

This approach works well when only a **small DTO** is needed. However, when an application has many queries, CRUD operations, and dozens of attributes, repeating attribute-reading code introduces problems:

1. Java property names may differ from LDAP names: `commonName` ↔ `cn`, `surname` ↔ `sn`.
2. The entry's DN must be preserved without confusing the DN with the `uid` attribute.
3. Every mapping must handle missing attributes, multi-valued attributes, and value types.
4. Create/update operations must convert object fields back into valid LDAP attributes.
5. Mapping logic can easily drift between reading and writing.

**ODM** centralizes the mapping description on an annotated entity so the same mapping contract is used consistently across multiple access paths.

### How does ODM differ from ORM?

| Aspect | ORM/JPA | LDAP ODM |
|---|---|---|
| Data source | SQL tables, rows, columns, relations | Directory Information Tree (DIT), entries, attributes |
| Object address | Typically a primary key | **DN**, which can change on move/rename |
| Record type description | Entity/table/column | `objectClass` and LDAP schema |
| Relationships | Foreign keys, joins, cascades | DN references, member/group, hierarchical structure |
| Query language | SQL/JPQL/Criteria | LDAP search filter + base DN + scope |
| Writing data | SQL INSERT/UPDATE/DELETE | LDAP add/modify/delete/modifyDN |
| Access security | Database + application mechanisms | LDAP bind, ACLs, TLS + application |

**Do not treat `@Entry` as a renamed `@Table`.** An LDAP tree can contain multiple naming contexts, entries do not necessarily share the exact same set of attributes, and ODM does not automatically provide JPA-style joins or cascades.

## 3. Where Does `ObjectDirectoryMapper` Sit in the Spring LDAP Architecture?

In terms of responsibilities, `ObjectDirectoryMapper` is the component that **converts between LDAP entries and Java objects based on ODM metadata**. In Spring LDAP versions with ODM support, the library provides a default implementation that reads annotations on the class/entity and performs the mapping.

Conceptual diagram:

```text
                  Business Service
                       │
           ┌───────────┴───────────┐
           │                       │
   LdapRepository<T>          LdapTemplate
           │                       │
           └───────────┬───────────┘
                       │
                ODM operations
                       │
               ObjectDirectoryMapper
           annotation metadata / conversion
                       │
              DirContextOperations
                DN + Attributes
                       │
               ContextSource / JNDI
                       │
        LDAP server (schema + ACL + TLS)
```

The diagram depicts **the flow of responsibilities**; it does not assert that every repository call or every `LdapTemplate` operation goes through `ObjectDirectoryMapper`. For example:

- `ldapTemplate.findByDn(dn, DirectoryPerson.class)` and ODM operations use the entity's mapping.
- `ldapTemplate.lookup(dn, AttributesMapper<T>)` uses the **supplied mapper** to build a DTO rather than consulting `@Entry` on an entity.
- `ldapTemplate.search(query, ContextMapper<T>)` uses the `ContextMapper` provided by the application.
- `LdapRepository` provides a repository layer built on the mapping and corresponding LDAP operations, while still depending on `ContextSource` and query configuration.

### Responsibilities and limits of ObjectDirectoryMapper

| Does | Does NOT do on its own |
|---|---|
| Reads ODM annotations on supported entities | Create/modify the LDAP schema |
| Binds LDAP attribute names to Java properties | Decide which HTTP user is allowed to view data |
| Maps the DN into the `@Id` property | Generate DNs from an SQL sequence or guarantee immutable DNs |
| Maps valid attribute values to Java fields | Resolve all schema differences between OpenLDAP and AD |
| Supports mapping objects into LDAP data for writes | Guarantee transactions across multiple LDAP entries |
| Reuses mapping metadata across ODM operations | Negotiate TLS or decide bind credentials |

In typical applications, developers **do not need to call internal `ObjectDirectoryMapper` methods directly**. What matters is declaring entities accurately and choosing the right Spring LDAP ODM APIs; when custom behavior is required, check the extension points and contracts for the exact library version in use.

## 4. Declaring a Complete ODM Entity

Below is a Java class illustrating an `inetOrgPerson` entry under `ou=people`:

```java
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

    @Attribute(name = "givenName")
    private String givenName;

    @Attribute(name = "mail")
    private String email;

    public DirectoryPerson() {
        // No-arg constructor for ODM.
    }

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() { return surname; }
    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getGivenName() { return givenName; }
    public void setGivenName(String givenName) {
        this.givenName = givenName;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

Meaning of the annotations:

| Annotation | Effect |
|---|---|
| `@Entry(base = ...)` | Specifies the relative base in ODM configuration, matching the target directory tree |
| `@Entry(objectClasses = ...)` | Describes the entry's corresponding `objectClass` values |
| `@Id` on `Name dn` | Identifies the entry's DN in the mapping |
| `@Attribute(name = "uid")` | Maps LDAP attribute `uid` to Java field `uid` |
| `@Attribute(name = "cn")` | Maps LDAP `cn` to field `commonName` |
| `@Attribute(name = "mail")` | Maps LDAP `mail` to field `email` |

**Two different kinds of mapping:** `@Id` holds the **DN**, whereas `@Attribute` holds an **attribute value**. `uid` can be part of an RDN, yet the value `u1001` alone is not enough to substitute for `uid=u1001,ou=people` under a given context base.

### `javax.naming.Name` is not `jakarta.persistence.Id`

JNDI `javax.naming.Name` is a **Java SE** type and continues to be used when applications upgrade to Spring Framework 6 / Spring Boot 3. Import `org.springframework.ldap.odm.annotations.Id` instead of `jakarta.persistence.Id`. Never take a JPA entity and expect Spring LDAP to interpret JPA annotations as LDAP attributes.

## 5. From LDAP Entry to Java Object: The Read Path

Consider the entry from the start of the lesson and the `DirectoryPerson` entity. When an ODM operation searches for an entry:

1. **`ContextSource`** provides a JNDI context configured with the endpoint, base, and bind identity.
2. **`LdapTemplate`** performs the search/lookup using the required DN, search scope, and filter.
3. The directory returns the DN and permitted LDAP attributes.
4. **ODM/ObjectDirectoryMapper** selects `DirectoryPerson`'s metadata, instantiates the object, and populates properties from the returned attributes.
5. The `@Id Name dn` field is set to the DN managed by the mapping layer; whether it is relative or how it is represented must be checked against the actual context base.
6. The result is a Java object the service can use according to the application's contract.

Mapping illustration:

```text
LDAP result                                 Java DirectoryPerson
--------------------------------           --------------------------
dn: uid=u1001,ou=people,...         -----> dn: Name("uid=u1001,ou=people")
uid: u1001                           -----> uid: "u1001"
cn: An Nguyen                        -----> commonName: "An Nguyen"
sn: Nguyen                           -----> surname: "Nguyen"
givenName: An                        -----> givenName: "An"
mail: an.nguyen@example.org          -----> email: "an.nguyen@example.org"
```

This example assumes `LdapContextSource` uses base `dc=example,dc=org`. Thus the `Name` used in the API is typically a DN **relative to the context base**: `uid=u1001,ou=people`. Do not manually append `dc=example,dc=org` when the API expects a relative DN; nor should you assume `@Id` is always an absolute DN across every configuration.

### Lookup with `LdapTemplate.findByDn`

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DirectoryPersonReader {
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public DirectoryPerson findKnownPerson(String uid) {
        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        return ldapTemplate.findByDn(
                relativeDn, DirectoryPerson.class);
    }
}
```

`LdapNameBuilder` constructs DNs from components and escapes RDNs with valid syntax. For inputs containing commas, manual string concatenation like `"uid=" + uid + ",ou=people"` can corrupt the DN. **DN escaping is not the same as LDAP filter escaping**, nor does it replace caller authorization checks.

If the entry does not exist, the LDAP API may throw an exception or return a not-found result depending on the operation; the service must distinguish **not found**, ACL errors, authentication errors, and timeouts. Never collapse all exceptions into `null`.

## 6. Querying by Attribute: ODM Still Needs a Base and LDAP Filter

The application does not always know the current DN. A person might move to another OU or have their RDN renamed. When only `uid` is known, you must **search by attribute within the allowed scope**.

Example reading `DirectoryPerson` instances by `uid` using Spring LDAP ODM:

```java
import java.util.List;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectoryPeopleSearch {
    private final LdapTemplate ldapTemplate;

    public DirectoryPeopleSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryPerson> byUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid is required");
        }

        LdapQuery q = query()
                .base("ou=people")
                .where("uid").is(uid);

        return ldapTemplate.find(q, DirectoryPerson.class);
    }
}
```

Here **two mechanisms work together**:

- `query().base("ou=people").where("uid").is(uid)` describes the **scope and LDAP filter**; the builder API handles escaping values inside the filter.
- `find(q, DirectoryPerson.class)` instructs **ODM** to map matching entries into `DirectoryPerson`.

`ObjectDirectoryMapper` **does not decide the search base or business filter on its own**. The query layer must still enforce identity, permissions, search scope, and result limits. Querying the same `uid` across two different OUs can return multiple entries, so never assume `uid` is globally unique across all naming contexts.

## 7. How Does `LdapRepository` Use ODM Metadata?

`LdapRepository` provides a friendlier abstraction layer for repetitive queries. It uses entity metadata, query mechanisms, and corresponding LDAP operations; mapping semantics remain tied to `@Entry`, `@Id`, and `@Attribute`.

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findBySurname(String surname);

    List<DirectoryPerson> findByUid(String uid);
}
```

Usage:

```java
import java.util.List;
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name id = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "u1001")
        .build();

// Find by DN:
var byDn = repository.findById(id);

// Find by LDAP attribute mapped via @Attribute:
List<DirectoryPerson> byUid = repository.findByUid("u1001");
```

| API | Input data | Purpose |
|---|---|---|
| `findById(Name)` | Entry DN | Locate the exact current entry |
| `findByUid(String)` | Value of `uid` attribute | Search by attribute condition |
| `findBySurname(String)` | Value of `surname` property | Maps to LDAP attribute `sn` |
| `LdapTemplate.find(query, type)` | Base, filter, scope | Dynamic search and ODM mapping |

The supported **query derivation** keywords depend on the Spring Data LDAP version; do not assume every Spring Data JPA keyword or expression works identically. For complex filters, AND/OR/NOT groupings, or fine-grained search scope control, `LdapTemplate` and the filter builder usually express intent more clearly.

**Repositories do not sit "outside" connection configuration:** repositories still access LDAP through the infrastructure configured by the application. If an application has multiple `LdapTemplate` or `ContextSource` beans (such as separate read/write sources), verify which bean the repository factory actually uses; entity annotations do not decide the bind account.

## 8. Comparing `ObjectDirectoryMapper` with `AttributesMapper` and `ContextMapper`

Although all are "mappers", they serve **different abstraction levels**.

| Tool | Input | Output / goal | Best suited when |
|---|---|---|---|
| **ODM/ObjectDirectoryMapper** | LDAP entry, DN, and metadata of an `@Entry` class | Automatically mapped Java entity, plus write-path support | An entity is reused across repositories/ODM operations |
| **`AttributesMapper<T>`** | `javax.naming.directory.Attributes` | Application-specific DTO or value | Only a few attributes are needed, not a full entity |
| **`ContextMapper<T>`** | Entry context, typically `DirContextOperations` | Flexible DTO able to read DN and context metadata | You need the DN or entry metadata beyond plain attributes |

`AttributesMapper` example:

```java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public record PersonSummary(String uid, String commonName) {}

LdapQuery q = query()
        .base("ou=people")
        .where("uid").is("u1001");

AttributesMapper<PersonSummary> mapper = attrs ->
        new PersonSummary(
                (String) attrs.get("uid").get(),
                (String) attrs.get("cn").get());

List<PersonSummary> results =
        ldapTemplate.search(q, mapper);
```

This is an **illustrative snippet placed inside a method that already has an `ldapTemplate` variable**, not a complete Java source file. For optional LDAP attributes, check `attrs.get(...) == null`, and handle binary/multi-valued values according to the schema.

`ContextMapper` example to retrieve the name:

```java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<String> nameMapper = context -> {
    DirContextOperations entry =
            (DirContextOperations) context;
    return entry.getDn().toString();
};
```

**Practical choice:**

- If you want a domain object queried and updated with ODM APIs, use `@Entry` + `ObjectDirectoryMapper` via `LdapTemplate`/repository.
- If an endpoint only returns 2–3 fields from an LDAP search, an explicit `AttributesMapper` is concise and reduces memory overhead.
- If you need the DN/current context for reconciliation or export, consider `ContextMapper`.
- Do not map an entire entity full of sensitive attributes when the API only needs `uid` and `cn`; restrict **requested attributes** and DTO fields at the query layer.

## 9. The Reverse Path: From Java Entity to LDAP Data for Writes

ODM is not just for reading. For APIs that support writing entities, Spring LDAP uses metadata to convert data on the Java object into corresponding LDAP attributes and entry operations.

Conceptual flow:

```text
Java DirectoryPerson
    │
    ├── @Id Name dn
    ├── @Attribute uid, cn, sn, mail, ...
    └── @Entry objectClasses
          │
          ▼
   ODM mapping / conversion
          │
          ▼
 LDAP add / modify (depending on API)
          │
          ▼
  LDAP server checks
  schema + ACL + DN + write permission
```

Example preparing a new entry:

```java
DirectoryPerson person = new DirectoryPerson();
person.setDn(LdapNameBuilder.newInstance("ou=people")
        .add("uid", "u1003")
        .build());
person.setUid("u1003");
person.setCommonName("Chi Le");
person.setSurname("Le");
person.setGivenName("Chi");
person.setEmail("chi.le@example.org");
```

This is only the **input data**, not yet the entry-creation operation. In a write-enabled environment, ODM methods such as `ldapTemplate.create(person)` / `ldapTemplate.update(person)` (when supported by your Spring LDAP version) or repository operations can use the mapping to send requests. However, **check each method's specific contract** to see how create vs. update is determined and which attributes are replaced.

### Conditions ObjectDirectoryMapper cannot bypass

1. **Parent DN must exist:** `ou=people,dc=example,dc=org` must already be present.
2. **Entry DN must not collide:** add does not silently overwrite an existing entry.
3. **Valid object classes:** the server checks the schema and MUST/MAY attributes.
4. **Bind account must have sufficient rights:** a reader cannot create or modify entries simply because an entity is mapped.
5. **Values must match expected types:** binary, multi-valued, AD-specific syntax, ordering, and link structures.
6. **DN is chosen by business logic:** ODM does not auto-generate UIDs from a database sequence.

For small updates, such as changing only `mail`, you may choose **`LdapTemplate.modifyAttributes`** with `ModificationItem` instead of updating the entire entity, avoiding accidental changes to attributes outside the business scope.

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "u1001")
        .build();

ModificationItem replaceMail = new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("mail", "an.new@example.org"));

// Run only inside an authenticated and authorized write workflow.
// writeLdapTemplate.modifyAttributes(
//         dn, new ModificationItem[] { replaceMail });
```

**There is no automatic "JPA dirty checking" applied to every LDAP object.** Before calling update, understand which **LDAP modify operation** the API executes, which attributes are modified, and how nulls/collections are handled. Do not rely on mutating Java fields and waiting for an ORM transaction to flush changes automatically.

## 10. `@DnAttribute` and Building DNs from Properties

When an entry uses the RDN `uid=u1001`, the value of the `uid` attribute relates to the entry's name. ODM provides the `@DnAttribute` annotation to describe this relationship in applicable mappings.

```java
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;

// Inside a class annotated with @Entry and @Id Name dn:
@Attribute(name = "uid")
@DnAttribute(value = "uid")
private String uid;
```

Distinguish between:

- `@Id Name dn` stores the **name of the entire entry** according to context conventions.
- `@DnAttribute` describes a property whose value corresponds to an **RDN component**.
- `@Attribute` describes mapping to the LDAP attribute of the given name.

`@DnAttribute` can be useful when ODM needs to construct a DN for a new entry from annotated properties. However, it **does not** replace `@Id`, does not guarantee UID uniqueness on its own, and is not a reason to turn every field into a DN component.

When a DN contains multiple RDNs of the same attribute type, or when the schema/server uses `CN=...` instead of `UID=...` (common in AD), specify the exact position of the DN component and test the mapping against the documentation for your specific Spring LDAP version.

## 11. Multi-Valued Attributes, Binary Types, and Missing Values

An LDAP entry can have one or many values for the same attribute. Group example:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=u1001,ou=people,dc=example,dc=org
member: uid=u1002,ou=people,dc=example,dc=org
```

With ODM mappings, a **collection** must properly represent multi-valued attributes; never take only the first value and drop the rest. Illustrative model:

```java
import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=groups",
    objectClasses = {"top", "groupOfNames"}
)
public class DirectoryGroup {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String name;

    @Attribute(name = "member")
    private Set<String> memberDns;

    public DirectoryGroup() {}
    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public Set<String> getMemberDns() { return memberDns; }
    public void setMemberDns(Set<String> memberDns) {
        this.memberDns = memberDns;
    }
}
```

The example above assumes mapping multi-valued `member` to a collection is **supported by your ODM version** and the directory permits reading membership. Depending on data types and update requirements, verify the appropriate element type, null/empty handling, and how the server validates membership DNs.

### Three common pitfalls

**1. Missing attributes:** `mail` is optional in many schemas. If an entry lacks `mail` or an ACL hides it, the Java field may have no value. Do not assume an empty string and an absent attribute mean the same thing when writing back.

**2. Multi-valued attributes:** groups have multiple `member` values. The mapping and update layer must preserve **set-of-values** semantics, avoiding situations where adding one new value accidentally erases existing entries.

**3. Binary values:** Active Directory's `objectGUID` and certain photo/certificate attributes are typically returned as byte arrays or specialized formats. **Do not force every attribute into a `String`**; stringifying binary data and writing it back can corrupt it. If custom converters are needed, inspect the library version's supported extension points.

## 12. ODM Does Not Automatically Map Relationships Like JPA

For the group `cn=developers`, `member` values contain **reference DNs**. ODM can map them into a Java field, but it **does not automatically load every corresponding `DirectoryPerson` like a JPA `@OneToMany` relationship**.

```text
DirectoryGroup.memberDns
    ├── "uid=u1001,ou=people,dc=example,dc=org"
    └── "uid=u1002,ou=people,dc=example,dc=org"
         │
         ▼
  If Person objects are needed:
  application explicitly looks up/searches
  within permitted scope + ACL
```

Issues the application must handle itself:

- **DNs change on move/rename:** referencing attributes may need update checks depending on server mechanisms.
- **Nested groups:** algorithms and depth limits are required if business logic expands nested group memberships.
- **ACLs:** being able to read a group does not mean being able to read all attributes of every member.
- **Performance:** looping lookups per member can cause N+1 LDAP operations; measure and optimize for your server.
- **Avoiding cycles:** nested group relationships can form a graph, not a guaranteed acyclic Java object tree.
- **Schema constraints:** some group objectClasses require at least one member; deletion/update rules are not like an SQL join table.

## 13. DN, Rename/Move, and Entity Lifecycle

One of the biggest differences between ODM and ORM is that `@Id Name` holds a **DN that can change** when an entry's RDN is renamed or moved.

```text
Before: uid=u1001,ou=people,dc=example,dc=org
After:  uid=u1001,ou=contractors,dc=example,dc=org
```

When a user moves to another OU, the entry may still represent the same person, yet:

- A previously loaded `DirectoryPerson.getDn()` still holds the old DN.
- `repository.findById(oldDn)` no longer finds the current entry.
- Caches and target records keyed by DN can create duplicates or orphans.
- If the application searches strictly under `ou=people`, the moved entry is now **out of scope**, even though it exists in another branch.

**Do not mutate the `dn` field on a Java object and assume `save()` performs an LDAP modifyDN/rename.** Relocating an entry requires a dedicated workflow, checking permissions, target DN, and the appropriate rename API (such as `LdapTemplate.rename`), followed by reading back to verify.

In identity synchronization problems, consider a correlation key **more stable than DN** when provided by the server, such as `entryUUID` in some LDAP directories or `objectGUID` in AD. Lifecycle/migration semantics of these IDs depend on the product; never assume a server ID is globally immutable across every operation.

## 14. Mapping, Search Scope, and LDAP Filters Are Separate Layers

Suppose an entity maps `@Entry(base = "ou=people")`, yet the system searches under the wrong suffix. ODM can be **100% correct** while the query still finds zero entries. When diagnosing, separate:

| Layer | Question |
|---|---|
| Endpoint | Which LDAP server/domain controller are we connecting to? |
| Naming context | Does the server host the suffix/partition containing the entry? |
| Context base | Is `LdapContextSource.setBase(...)` set correctly? |
| Search base/scope | Does the query start at the right OU and search deep enough? |
| Filter | Do the `uid`/`objectClass`/AND/OR conditions actually match? |
| ACL | Does the bind principal have permission to see the entry/attributes? |
| Schema | Do attributes match the expected names, types, and object classes? |
| ODM mapping | Do `@Attribute`/`@Id` fields match the search results? |

**LDAP filters must be value-escaped:** use `LdapQueryBuilder` or `EqualsFilter` for user input; never build strings like `"(uid=" + input + ")"`. **DNs must be RDN-escaped:** use `LdapNameBuilder` instead of string concatenation.

Query limits also matter. Even if an entity only has four fields, a search with an overly broad base and filter `(objectClass=*)` can still read vast numbers of entries. ODM does not cap resource usage automatically.

## 15. Security When Using ODM and Repositories

ODM does not provide security if the connection and authorization layers are poorly designed. For Spring Data LDAP applications:

1. **LDAPS or StartTLS:** verify certificate chains and hostnames; never fall back to SIMPLE bind over cleartext.
2. **Least-privilege bind accounts:** search services should use an account restricted to reading permitted entries/attributes; write workflows should use a separate identity with narrowly scoped rights when needed.
3. **Service authorization:** controllers must never directly expose `repository.save` or `delete` to arbitrary requests; verify who is allowed to view/edit which entry.
4. **Map only needed attributes:** do not request or return password hashes, tokens, SIDs, ACLs, or unnecessary personal data.
5. **Prevent LDAP injection:** use filter builders and DN builders; never accept raw filters, raw base DNs, or sensitive attribute names from clients.
6. **Logging controls:** log operation type, duration, error codes, and correlation IDs; avoid logging full DNs and email values.
7. **Audit write operations:** record the actor, modified fields, LDAP outcome, and business reason, masking private details.
8. **Server differences:** AD, OpenLDAP, and other directories have distinct object classes, attributes, permissions, and password rules; annotations do not erase those differences.

If `LdapTemplate.find(...)` succeeds yet the `email` field is null, do not immediately conclude the mapper is broken: the attribute may genuinely be absent or hidden by an ACL. Verify with an authorized test account and the directory's schema.

## 16. Common Errors and How to Handle Them

| Symptom | Causes to check | How to handle |
|---|---|---|
| `@Id` declared as `String` | ODM expects DN of type `javax.naming.Name` | Change to `Name`, import the right Spring LDAP `Id` |
| `commonName` field has no data | Forgot `@Attribute(name="cn")` or ACL hides `cn` | Check actual LDAP name, schema, and ACLs |
| Entity maps, yet `findById` returns empty | Wrong relative DN or entry moved OU | Compare current DN against context base and `@Entry` |
| Error saving a new entry | Parent missing, duplicate DN, missing `sn`/`cn` | Check schema, OU, and add permissions |
| `update` modifies more fields than expected | Misunderstood API update semantics | Use `modifyAttributes` with an allowlist for narrow patches |
| `mail` is null | Optional attribute / ACL | Design field as optional; avoid blindly writing back null |
| Group loses members | Incorrect multi-valued mapping/write | Check collection type and add/remove value operations |
| Binary attribute corrupted | Coerced `byte[]` to `String` | Use appropriate field type/converter |
| Rename creates duplicate entry | Edited `@Id` and called save instead of rename | Use modifyDN/rename workflow |
| Repository uses unexpected bind account | Multiple ContextSource/LdapTemplate beans ambiguously wired | Check wiring and test ACLs |
| Account exists on server but search misses it | Wrong base/scope/filter or insufficient permissions | Check RootDSE, DN, scope, and search logs |
| LDAPS/StartTLS error | Truststore, hostname, handshake, or policy | Fix at transport layer; do not blame ODM |

When debugging, check the **raw LDAP entry and query configuration** first before blaming the mapper. Schema or ACL errors need appropriate error reporting rather than being masked as "object not found".

## 17. Testing ODM from Unit Tests to a Real Directory

### 17.1. Testing the DN builder

To prevent DN errors before mapping:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import javax.naming.Name;
import javax.naming.ldap.LdapName;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapNameBuilder;

class DirectoryDnTest {

    @Test
    void buildsRelativeUserDn() throws Exception {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "u1001")
                .build();

        assertEquals(new LdapName("uid=u1001,ou=people"), dn);
    }

    @Test
    void escapesCommaInRdnValue() throws Exception {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "team,east")
                .build();

        assertEquals(
                new LdapName("uid=team\\,east,ou=people"),
                dn);
    }
}
```

This unit test only verifies DN parsing/escaping. It does not prove ODM creates entities successfully or that the directory has proper ACLs.

### 17.2. Testing against a directory

Set up a test directory with a schema supporting `inetOrgPerson`, entry `uid=u1001` under `ou=people`, and a bind account with read permissions. Test matrix:

| Test | Expectation |
|---|---|
| `findByDn` with valid DN | Returns `DirectoryPerson` with matching `@Id` and attributes |
| `repository.findById` | Returns matching entity or empty depending on current DN |
| `find(query, DirectoryPerson.class)` | Maps multiple entries matching base/filter |
| Renamed Java property | `@Attribute(name="cn")` still reads LDAP `cn` properly |
| Missing `mail` | Mapper handles optional field cleanly |
| Multiple `member` values | Mapping preserves all multi-valued entries |
| DN containing comma | Parser and builder handle RDN escaping properly |
| Same UID in different OUs | Does not conflate two distinct entries into one |
| Rename/move | Old ID stops matching; new DN reflects new location |
| Schema-violating entry on write | Server rejects; application classifies the error |
| Reader attempts write | LDAP ACL rejects even if service passes a valid object |
| Invalid TLS/hostname | Connection refused; no cleartext fallback |

**Do not rely solely on mocking `LdapTemplate`.** Mocks verify service logic, not LDAP schemas, real entries, ODM mapping behavior, or ACLs. For write tests, use only authorized test accounts and synthetic data; read back entries and clean up test data safely after each run.

### 17.3. Cross-checking mapping attribute by attribute

When a test fails, narrow down using a known entry:

1. Use a trusted LDAP client to read the exact DN/base and required attributes.
2. Verify `objectClass` and required attributes exist.
3. Use `LdapTemplate.lookup(dn, AttributesMapper)` to check whether a manual mapper reads the values.
4. Try `LdapTemplate.findByDn(dn, Entity.class)` using the same context.
5. Compare which field diverges (DN, name, type, null, collection, converter), then fix the mapping.
6. Test the repository once ODM via `LdapTemplate` succeeds, isolating repository wiring/query derivation issues.

This sequence pinpoints whether the fault lies in **server/schema**, **search/context**, **ODM metadata**, or **repository configuration**.

## 18. Performance and Long-Term Entity Design

ODM reduces boilerplate, yet **does not make LDAP searches inherently faster**. Speed depends on:

- Search base, scope, filters, and attribute indexes on the directory server.
- Number of matched entries, number of returned attributes, and size of multi-valued/binary attributes.
- Connection count, binds, TLS handshakes, pooling, and timeouts.
- Extra queries made by services to resolve member DNs or groups.
- Object mapping overhead when returning large result sets.

If a REST API only needs names and UIDs for a list view, you usually do not need to load memberships, certificates, or hundreds of attributes into an entity before building the response. Use a **DTO mapper** and limit requested attributes instead of full ODM entities.

**Do not assume automatic relationship mapping:** if each user triggers 10 additional group lookups, LDAP operations grow linearly. Measure per-layer latency, actual request counts, pool wait time, and server search time; do not optimize merely by increasing connection counts.

With multiple entry types (users, groups, service accounts), create **separate mapped entities** and attach `@Entry` to the exact schema. Never build a giant catch-all entity trying to hold every objectClass and relying on nulls to classify types at runtime.

## 19. Practice Exercises

A system has two entries:

```text
uid=u1001,ou=people,dc=example,dc=org
cn=Developers,ou=groups,dc=example,dc=org
```

The user entry has `objectClass=inetOrgPerson`, `uid=u1001`, `cn=An Nguyen`, `sn=Nguyen`; the group has `objectClass=groupOfNames`, `cn=Developers`, and two `member` values. Spring LDAP's context base is `dc=example,dc=org`.

Answer the following:

1. What is `ObjectDirectoryMapper` responsible for on the read path, and which component actually executes the LDAP search?
2. Why must the `@Id` field be of type `Name` rather than holding the `uid` value?
3. How should `@Entry` and `@Attribute` be configured so Java property `commonName` reads LDAP `cn`?
4. When only a `uid` + `cn` DTO is needed, what advantage does `AttributesMapper` have over creating a full ODM entity?
5. How do `LdapTemplate.findByDn` and `LdapTemplate.search(query, mapper)` differ?
6. Why is `repository.findByUid("u1001")` not synonymous with `findById(...)`?
7. If the user moves to `ou=contractors`, what happens to stored DNs and sync jobs?
8. If a group contains multiple `member` values, what Java type and tests should be chosen to avoid losing values?
9. When updating a single `mail` field, why might `modifyAttributes` be preferable to updating the entire entity?
10. When a mapper "does not see mail", how do you distinguish a missing attribute, an ACL restriction, and a mapping bug?

**Self-check hints:** `ObjectDirectoryMapper` handles **data conversion** from annotations; `LdapTemplate` and the JNDI layer execute LDAP operations. DN is the entry address; `uid` is merely a business attribute. `AttributesMapper` fits small DTOs, while ODM fits reused entities. Update and rename are distinct LDAP operations. For optional/multi-valued data, verify against the real schema and permissions.

## 20. Checklist and Summary

Before introducing an ODM entity into a Spring Data LDAP application, verify:

- [ ] Clearly distinguish **`ObjectDirectoryMapper`**, `LdapTemplate`, `LdapRepository`, `ContextSource`, and the LDAP server.
- [ ] Entity has `@Entry` and `@Id Name`; properly imports `org.springframework.ldap.odm.annotations`.
- [ ] Fields use `@Attribute(name=...)` matching actual LDAP attribute names and schema.
- [ ] `@DnAttribute` is used only when a property genuinely corresponds to an RDN per the ODM contract.
- [ ] Understand **relative DNs** with respect to the context base and the impact of changing RDN/OU.
- [ ] Choose ODM vs. `AttributesMapper`/`ContextMapper` to match data volume and operation needs.
- [ ] Missing, multi-valued, and binary attributes are mapped and tested with appropriate types.
- [ ] Searches use safe base/filter/scope; use LDAP filter/DN builders instead of concatenating user input.
- [ ] Writes respect schema, ACLs, and business workflows; do not assume JPA dirty checking.
- [ ] Least-privilege LDAP account, LDAPS/StartTLS with certificate verification, and write-operation auditing are in place.
- [ ] Tested against a directory, covering `findByDn`, repository methods, rename, missing attributes, ACLs, and TLS failures.
- [ ] Metrics exist to separate LDAP search cost from object mapping overhead.

**Conclusion:** `ObjectDirectoryMapper` is the link enabling Spring LDAP to turn an LDAP entry—with its DN, `objectClass`, and attributes—into a Java entity via ODM metadata, and back again on writes. It works alongside `LdapTemplate` and repositories rather than **replacing** the query, connection, schema, or ACL layers. Understanding this boundary helps you build maintainable Spring Data LDAP applications with accurate mappings, safe CRUD operations, and precise diagnostics.
