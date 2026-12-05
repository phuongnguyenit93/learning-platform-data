# What Is ODM and How Does It Differ from ORM?

In **Spring Data LDAP**, developers typically work with a Java object like `DirectoryPerson`, while the actual data is stored as an **entry in an LDAP directory tree**. The mechanism connecting these two worlds is called **ODM (Object–Directory Mapping)**. ODM resembles ORM (Object–Relational Mapping) in that it reduces manual data conversion work; however, LDAP's storage model, identity, querying, and updating differ significantly from those of a relational database.

This lesson in the **Entity Mapping** chapter helps you recognize ODM, properly distinguish it from ORM/JPA, and understand why Spring Data LDAP provides repositories along with a mechanism for mapping hierarchical entries to Java objects. Concepts such as DN, `objectClass`, schema, CRUD, and safe querying are the foundation for using repositories or `LdapTemplate` properly.

## 1. What Problem Does ODM Solve?

**LDAP (Lightweight Directory Access Protocol)** is a protocol for accessing directory services. Data is organized into a **Directory Information Tree (DIT)**, consisting of entries with hierarchical positions. Each entry carries a **Distinguished Name (DN)** and a set of attributes defined by the LDAP schema. An attribute can have multiple values.

For example, a user entry in the directory can be represented in LDIF:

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
```

When reading this entry, you need to distinguish:

- **DN** `uid=u1001,ou=people,dc=example,dc=org` identifies the unique position and name of the entry in the tree at the time of access. The components `uid=u1001`, `ou=people`, `dc=example`, `dc=org` are **Relative Distinguished Names (RDNs)** along the path to the root. A DN can change when an entry is renamed or moved.
- **`objectClass`** indicates which object classes the entry conforms to, thereby determining required (**MUST**) and allowed (**MAY**) attributes according to the schema. In this example, `person` requires attributes such as `cn` and `sn`.
- **Attributes** such as `cn`, `sn`, `mail` store the entry's values; you cannot simply assume every attribute is a single-valued SQL column.

In Java, without ODM, you have to retrieve `Attributes` from an LDAP search result, read each attribute, handle missing/multi-valued attributes, and convert them into objects. ODM uses mapping metadata to perform most of that work automatically:

```text
Java Application
  └── DirectoryPerson { dn, uid, commonName, surname, email }
                  ⇅ ODM: @Entry, @Id, @Attribute
LDAP Directory Service
  └── dc=example,dc=org
        └── ou=people
              └── uid=u1001  (entry has objectClass, cn, sn, mail, ...)
```

**ODM does not turn LDAP into SQL.** It maps data from an entry to a Java object and vice versa, while underlying operations still obey LDAP's DN structure, schema, search filters, and access permissions.

## 2. What Is ORM and Why Is It Easily Confused with ODM?

**ORM (Object–Relational Mapping)** maps Java objects to tables, rows, and columns in a relational database. In the Spring ecosystem, a familiar example is **JPA/Hibernate**: an `Employee` object typically represents a row in the `employee` table, `@Id` maps the primary key, and relationships can be expressed via `@ManyToOne`, `@OneToMany`, ...

ODM and ORM both give the impression of "working with objects instead of low-level data access syntax". However, an LDAP entry is part of a **hierarchical naming tree**, whereas an SQL row belongs to a **relational table**; this difference determines domain design and how business logic is written.

| Aspect | ODM with Spring Data LDAP | ORM with JPA/Hibernate |
|---|---|---|
| Data source | LDAP directory, tree of entries | RDBMS, tables/rows/columns |
| Mapping unit | LDAP entry and attributes | Entity and columns/table |
| Identifier | DN (`javax.naming.Name` in Spring LDAP ODM); tied to entry name and position | Primary key; usually independent of physical storage location |
| Structure description | `objectClass`, LDAP schema, MUST/MAY attributes | DDL, column types, key constraints, relationships |
| Attribute values | Can be multi-valued; data follows LDAP syntax/matching rules | Usually single-valued per column; multi-valued relationships are modeled via auxiliary or join tables |
| Querying | Search base, search scope, LDAP filter such as `(sn=Nguyen)` | SQL/JPQL, conditions, join, group by, aggregate |
| Data associations | Usually via DN or reference attributes, e.g., `member`; no built-in JPA associations | Foreign keys, joins, relationship mappings, and relationship fetching mechanisms |
| Updating | LDAP add/modify/delete; changing RDN or moving branches is a rename/move operation | SQL INSERT/UPDATE/DELETE; changing primary key has different semantics |
| Transactions | No default ACID transactions spanning multiple entries like RDBMS; depends on server capabilities/extensions | Usually ACID transactions provided by the database, integrated with `@Transactional` |
| Spring tools | `@Entry`, `@Attribute`, `@Id`, `LdapRepository`, `LdapTemplate` | `@Entity`, `@Column`, `@Id`, `JpaRepository`, `EntityManager` |

**Example of identity:** two entries `uid=u1001,ou=people,dc=example,dc=org` and `uid=u1001,ou=contractors,dc=example,dc=org` can share the same `uid` but have **different DNs**. Therefore, `uid` must not be treated as a global primary key unless the schema and directory policy guarantee that uniqueness. On the other hand, if a user is moved from `ou=people` to `ou=contractors`, the DN changes even though the user remains the same business entity.

## 3. How Is ODM Represented in Spring Data LDAP?

Spring Data LDAP uses **Spring LDAP's Object–Directory Mapping** mechanism and adds the repository abstraction. Common annotations reside in `org.springframework.ldap.odm.annotations`:

- `@Entry`: declares a Java class representing an LDAP entry, along with `objectClasses` and a relative `base` when needed.
- `@Id`: designates the field holding the DN, typically of type `javax.naming.Name`. This is **not** JPA's `@Id` (`jakarta.persistence.Id`).
- `@Attribute(name = "...")`: binds a Java field to an LDAP attribute name, such as field `surname` to `sn`.
- `@DnAttribute`: used when part of the DN is mapped from an attribute, useful when constructing the DN from RDN components. You need to clearly understand the base and RDN order before applying it.
- `@Transient`: marks data belonging to the Java object that is not mapped to an LDAP attribute.

### Example: mapping an LDAP entry to Java

```java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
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

    public DirectoryPerson() {}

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

Here, `@Entry` states that a `DirectoryPerson` object represents an LDAP entry with the declared group of object classes. The `commonName` field is stored in `cn`, and `surname` in `sn`. The `dn` field is the entry's address in the tree. **The LDAP server's schema** still determines whether the entry is valid: annotations do not allow writing an attribute forbidden by the schema, nor do they automatically resolve missing MUST attributes.

Mapping a `String` field assumes the application only needs a single value for that attribute. If the directory allows multiple values (for example, a person has multiple email addresses), design a collection type supported by ODM, verify the schema/matching rule, and check how the mapper reads/writes values; do not silently drop the remaining values.

### Corresponding Repository

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findBySurname(String surname);
}
```

With Spring Data LDAP's derived query method mechanism, `findBySurname("Nguyen")` searches by the Java property `surname`, which the mapper associates with the LDAP attribute `sn`. The result is a list of `DirectoryPerson` instances, not JPA rows. The repository must be configured to connect to the right LDAP server and scan this interface.

**Note:** These snippets illustrate the mapping approach and API. To actually run, the application also needs the Spring Data LDAP/Spring LDAP dependencies, connection configuration, a bind account with appropriate permissions, directory data, and the corresponding schema.

## 4. DN and RDN: Key Differences from SQL Primary Keys

In a relational database, an ID like `employee_id = 1001` is usually just a key value; changing departments does not necessarily change the ID. In LDAP, the DN represents the path to the entry:

```text
uid=u1001,ou=people,dc=example,dc=org
└── RDN       └── parent branch └── domain components
```

In a common configuration, `spring.ldap.base` is `dc=example,dc=org`; in that case, operations based on `LdapContextSource` typically use DNs **relative to this base**, such as `uid=u1001,ou=people`. Do not manually append `dc=example,dc=org` to every DN without checking the context's base; doing so easily causes duplicated suffixes or mislocated entries.

Example of building a relative DN to find the right entry:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "u1001")
    .build();

var found = directoryPersonRepository.findById(relativeDn);
```

The snippet above assumes `directoryPersonRepository` is injected, the directory contains `ou=people`, and the bind account has permission to read the entry. `LdapNameBuilder` helps construct DNs component by component (RDN by RDN), which is safer and more readable than concatenating DNs from user input. When **creating** a new entry, you need to determine how ODM builds the DN (for example, from `@DnAttribute` alongside `@Entry`) and how the repository recognizes a new entity; do not assume that simply setting `@Id` and calling `save()` will definitely perform an LDAP add. Create operations should be tested separately against a real or test directory.

**Changing a DN is not simply editing an ID:** changing `uid` in the RDN, renaming an entry, or moving an entry to another OU may require a rename/move operation (`LdapTemplate.rename(...)` or an equivalent facility) and reviewing DN references in other entries. You should not assume `save()` will automatically move an entry like updating a field in a table.

## 5. Querying and CRUD: Working with Objects, but with Different API Constraints

`LdapRepository` provides familiar repository operations and supports query methods for simple cases. For more specific directory queries, `LdapTemplate` gives control over **base**, **scope**, **filter**, and attributes to retrieve. Behind both are LDAP operations (search/add/modify/delete), not SQL statements.

Example of finding a person by `uid` using `LdapTemplate` and the query builder:

```java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class DirectoryLookup {
    private final LdapTemplate ldapTemplate;

    public DirectoryLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryPerson> findByUid(String userInput) {
        LdapQuery ldapQuery = query()
            .base("ou=people")
            .where("uid").is(userInput);

        return ldapTemplate.find(ldapQuery, DirectoryPerson.class);
    }
}
```

`userInput` is passed into the filter-building API so it is properly escaped according to LDAP rules. **Do not** concatenate strings like `"(uid=" + userInput + ")"`, because special characters such as `*`, `(`, `)`, `\\` can alter the meaning of the filter and cause LDAP injection. Filter escaping also differs from RDN/DN escaping; use the dedicated API for each case.

Data lifecycle comparison:

| Intent | Spring Data LDAP | ORM/JPA |
|---|---|---|
| Read | `findById(...)`, query method, or LDAP search | `findById(...)`, JPQL, SQL |
| Create | Create entry with valid DN, object classes, and attributes | INSERT row satisfying table constraints |
| Modify attributes | LDAP modify; subject to schema and ACL limits | UPDATE columns, following transactions and JPA mapping |
| Delete | LDAP delete; may be rejected if entry has children | DELETE row; consider foreign keys/cascade |
| Rename/relocate | Rename/move DN, must account for tree and references | Usually update attribute/foreign key |

**Note on transactions:** do not assume that a series of `repository.save()` or `LdapTemplate` operations across different entries will roll back together like a JPA transaction. An LDAP server may offer proprietary extensions or transaction features, but that is not a default guarantee of Spring Data LDAP. For synchronized updates across multiple entries, you need appropriate error handling, retries, or compensating actions.

## 6. Scenarios Where ODM Cannot Be Applied with an ORM Mindset

### Scenario A: Users belonging to multiple groups

In a relational database, you might have `users`, `groups`, `user_group`, using foreign keys and `@ManyToMany`. In LDAP, a group can be a `groupOfNames` entry containing multiple `member` values holding member DNs. ODM can map `member` into a collection of DNs, **but does not automatically provide joins, lazy loading, or JPA cascades** to turn them into complete user objects. To retrieve information for each member, the application must perform appropriate lookups, control the number of queries, and handle DNs that no longer exist.

### Scenario B: Moving a user to another OU

A department changes from `ou=people` to `ou=alumni`. In ORM, updating `department_id` may suffice. In LDAP, the entry's DN changes, so a rename/move operation and updating entries that reference it by DN may be necessary. Some directories manage references automatically via their own mechanisms; do not treat that as universal behavior across all LDAP servers.

### Scenario C: Adding a new attribute to a Java entity

Adding an `@Attribute(name = "employeeNumber")` field is not like running a migration to add a column. The LDAP schema of the object class must allow that attribute; the bind account must have write permission. Otherwise, the server may return a schema violation or insufficient access rights error, even though the Java class compiles cleanly.

### Scenario D: Generating multi-table reports and statistics

SQL/JPA is usually suitable when business logic requires complex joins, aggregates, relational data constraints, and multi-record transactions. LDAP excels at looking up identities, users, groups, and hierarchical configurations, but is not designed to replace all query capabilities of an RDBMS.

## 7. Practical Checklist When Building an LDAP Entity

Before writing a repository or calling `save()`, thoroughly verify:

1. **Base DN and path:** Is the DN absolute or relative to `ContextSource`? Which OU does the entry reside in? What is the impact of changing OUs?
2. **Schema:** Which `objectClass` values are used? Which attributes are required, allowed, single-valued, or multi-valued? Which attribute is the RDN?
3. **Mapping:** `@Id` is `Name`; `@Attribute` points to the exact LDAP name; the object has a constructor and fields/data types supported by the mapper.
4. **Querying:** Limit search base and scope appropriately; use the filter builder/escaping instead of string concatenation; note pagination and server result size limits.
5. **Security:** Use LDAPS or StartTLS based on infrastructure capabilities, verify server certificates, keep bind passwords out of source code, grant least privilege, and avoid logging sensitive information.
6. **Integration testing:** Test against an LDAP directory with a schema matching the target environment (an embedded/test directory can be used), checking read/write/delete, DN changes, multi-valued attributes, schema errors, permission errors, and filters with special characters.

An important note: **Spring Data LDAP is a tool for mapping and accessing LDAP, not a renamed version of Spring Data JPA**. Repositories make the API easier to learn, but application correctness still depends on understanding DNs, schemas, `objectClass`, directory querying, and LDAP server update semantics.

## 8. Self-Check Through an Example

Suppose an application needs to store employee accounts for other systems to look up and authenticate; at the same time, it needs to store orders, payment details, and revenue statistics.

- **Identity/user/group part:** an LDAP directory and ODM are usually reasonable when the organization already has an LDAP system as the source of truth for these items. A `DirectoryPerson` maps to an entry based on DN and schema.
- **Order/payment/reporting part:** RDBMS and ORM are better suited for data relationships, transactions, and aggregate queries. An `OrderEntity` maps to a table and has a primary key.
- **Connecting the two parts:** you can store a stable application identifier and perform LDAP lookups when needed. You should not blindly use the DN as an immutable foreign key, because rename/move can change the DN.

**Key takeaway:** ODM maps **Java object ↔ LDAP entry**, with DN and schema; ORM maps **Java object ↔ relational row**, with primary key and relational model. This distinction helps you choose the right entity design, repository, search filters, and update handling in Spring Data LDAP.
