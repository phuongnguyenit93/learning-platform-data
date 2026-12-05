# Query Derivation from Method Names in Spring Data LDAP

In a directory management application, we often need to find employees by `uid`, surname, email, or a combination of multiple conditions. Writing LDAP filters manually for every case can fill the data access layer with strings like `(&(objectClass=inetOrgPerson)(sn=Nguyen)(mail=*@example.org))`. **Spring Data LDAP** allows you to express many common queries using **repository method names**: declare `findBySurnameAndEmailEndingWith(...)`, and the framework parses the name and generates the appropriate LDAP filter.

This lesson belongs to the **Repository Queries** chapter and focuses on **derived query methods**. The scope of the `SPRING_DATA_LDAP` module is accessing LDAP directory services via repositories and mapping hierarchical entries to Java; therefore, the examples consistently connect Java property names to DNs, `objectClass`, schema, base DN, safe filters, and real directory behavior.

## 1. Learning Objectives

After this lesson, you will be able to:

- Read and write method names such as `findBy…`, `findBy…And…`, and `findBy…Or…` with supported LDAP query keywords.
- Understand the difference between a **Java property name** and an **LDAP attribute name**, especially when using `@Attribute`.
- Explain how a method name becomes an LDAP search condition and how `@Entry` narrows down entry types.
- Choose between `List<T>` and `Optional<T>` return types based on result uniqueness.
- Know when to switch to `@Query`, `LdapQuery`, or `LdapTemplate`, and handle filters/inputs safely.
- Design integration tests to verify results against a directory with a real schema and ACLs.

## 2. The LDAP Query Model Behind Repositories

LDAP does not query tables and columns like SQL. It searches for **entries** in a directory tree based on a **base DN**, **search scope**, and **filter**.

For example, an entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

Hypothetical directory tree:

```text
dc=example,dc=org
└── ou=people
    ├── uid=lan
    ├── uid=minh
    └── uid=hoa
```

To find a person with `sn=Nguyen`, at the application logic level we need a filter such as:

```text
(&(objectClass=inetOrgPerson)(sn=Nguyen))
```

The `&` character is the **AND** operator; `(objectClass=inetOrgPerson)` restricts the entry type; `(sn=Nguyen)` restricts the attribute value. To find employees with the surname Nguyen whose email starts with `lan`:

```text
(&(objectClass=inetOrgPerson)(sn=Nguyen)(mail=lan*))
```

Here, `*` is a wildcard character in an LDAP filter; it is different from a literal `*` character treated as user input data. When deriving a query, Spring Data LDAP builds the corresponding search expression from the method name and entity metadata. The actual filter string may contain additional conditions or order branches differently, while preserving the same semantics.

**Remember:** `dn` identifies an entry within the tree; `uid`, `sn`, and `mail` are attributes of the entry. Querying by an attribute is not the same as looking up by DN.

## 3. Preparing the Entity and Repository

For consistent examples, assume a Spring Boot application is configured to connect to LDAP with base `dc=example,dc=org`, and the directory has an `ou=people` branch and an `inetOrgPerson`-compatible schema.

### 3.1. Entity Mapping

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
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    // No-arg constructor, getters/setters omitted.
}
```

There are two naming layers to distinguish:

| Java Property | LDAP Attribute | Mapping Definition |
|---|---|---|
| `uid` | `uid` | `@Attribute(name = "uid")` |
| `fullName` | `cn` | `@Attribute(name = "cn")` |
| `surname` | `sn` | `@Attribute(name = "sn")` |
| `email` | `mail` | `@Attribute(name = "mail")` |
| `dn` | Distinguished Name | `@Id` from Spring LDAP ODM |

**Repository method names use Java property names.** Thus `findBySurname("Nguyen")` is valid with the mapping above, whereas `findBySn("Nguyen")` is invalid if the entity does not have a property named `sn`. Similarly, `findByEmail` uses the LDAP attribute `mail` and does not require a Java property named `mail`.

The `@Id` annotation in the example is `org.springframework.ldap.odm.annotations.Id` (not `org.springframework.data.annotation.Id`). With LDAP, the entity's ID is `javax.naming.Name`; do not assume the ID is `Long` as in many JPA repositories.

### 3.2. Repository with Derived Methods

```java
import java.util.List;
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {

    List<PersonEntry> findBySurname(String surname);

    List<PersonEntry> findBySurnameAndEmail(
        String surname, String email
    );

    List<PersonEntry> findBySurnameOrEmail(
        String surname, String email
    );

    List<PersonEntry> findByEmailStartingWith(String prefix);

    List<PersonEntry> findByEmailContaining(String fragment);

    List<PersonEntry> findByEmailIsNotNull();

    List<PersonEntry> findByEmailIsNull();

    Optional<PersonEntry> findByUid(String uid);
}
```

This repository has no hand-written implementation class. At application startup, Spring Data creates a proxy, resolves the corresponding entity, and prepares the query methods. When invoked, a method triggers an LDAP search. Returning `Optional<PersonEntry>` from `findByUid` only makes sense when the data and search base **guarantee at most one entry** matches `uid`; without that constraint, prefer returning `List<PersonEntry>`.

An LDAP repository can extend `LdapRepository<PersonEntry>` with just **one** type parameter. This interface also provides CRUD methods and a method accepting `LdapQuery`. Spring Data LDAP does not automatically create schemas, LDAP branches, or write permissions.

## 4. How Does the Framework Parse Method Names?

Consider the call:

```java
List<PersonEntry> results =
    repository.findBySurnameAndEmailStartingWith("Nguyen", "lan");
```

To make it work, add the declaration:

```java
List<PersonEntry> findBySurnameAndEmailStartingWith(
    String surname, String prefix
);
```

The method name can be broken down into parts:

```text
find  By  Surname  And  Email  StartingWith
│     │      │      │     │         │
│     │      │      │     │         └─ Prefix condition
│     │      │      │     └─────────── Java property "email"
│     │      │      └───────────────── AND
│     │      └──────────────────────── Java property "surname"
│     └─────────────────────────────── Start of condition section
└───────────────────────────────────── Search action
```

Interpretation of meaning:

1. `find…By` indicates this is a query method; the part after `By` is parsed into conditions.
2. `Surname` and `Email` must match properties on `PersonEntry`.
3. `And` combines both conditions so both must hold.
4. `StartingWith` requires the `email` attribute to start with the passed string.
5. Thanks to `@Attribute`, the filter uses LDAP attribute names `sn` and `mail` instead of `surname` and `email`.

With the sample data, the result is equivalent to the LDAP condition:

```text
(&(objectClass=inetOrgPerson)(sn=Nguyen)(mail=lan*))
```

This represents the **query semantics**, not a guarantee that the filter string will match character-for-character across all Spring Data LDAP versions. `@Entry(base = "ou=people")` together with the configured base limits where to search; `objectClasses` helps restrict entries by schema.

## 5. Important Keywords in LDAP Derived Queries

With `PersonEntry` above, illustrative methods include:

| Method Name | Meaning | Illustrative LDAP Filter (objectClass condition omitted) |
|---|---|---|
| `findByUid("lan")` | `uid` equals `lan` | `(uid=lan)` |
| `findBySurname("Nguyen")` | `sn` equals `Nguyen` | `(sn=Nguyen)` |
| `findBySurnameNot("Nguyen")` | `sn` does not equal `Nguyen` | `(!(sn=Nguyen))` |
| `findByEmailIsNotNull()` | Entry has the `mail` attribute | `(mail=*)` |
| `findByEmailIsNull()` | Entry lacks the `mail` attribute | `(!(mail=*))` |
| `findByEmailStartingWith("lan")` | `mail` starts with `lan` | `(mail=lan*)` |
| `findByEmailEndingWith("@example.org")` | `mail` ends with the given string | `(mail=*@example.org)` |
| `findByEmailContaining("nguyen")` | `mail` contains the given string | `(mail=*nguyen*)` |
| `findBySurnameAndEmail(…)` | Matches both attributes simultaneously | `(&(sn=…)(mail=…))` |
| `findBySurnameOrEmail(…)` | Matches at least one attribute | OR operation over `(sn=…)` and `(mail=…)` |

Variants such as `IsNotNull`/`NotNull`, `IsNull`/`Null`, `Not`, `Like`/`NotLike`, `GreaterThanEqual`, and `LessThanEqual` are also documented in the Spring Data LDAP query reference. However, their limitations must be clearly understood:

- **`IsNull` does not search for a Java `null` value stored on the server.** It searches for entries **missing** the corresponding LDAP attribute. The presence filter `(mail=*)` determines whether the attribute exists.
- **`StartingWith`, `EndingWith`, and `Containing`** are queries using LDAP wildcards; performance depends on indexes, matching rules, and the server. Queries starting with `*` can be expensive on large directories.
- **`Like` differs from the SQL `LIKE` operator.** Do not apply assumptions about SQL's `%` character. If custom patterns are required, check wildcard and filter encoding rules in the library version being used.
- **`GreaterThanEqual`/`LessThanEqual`** use LDAP comparisons supported by the attribute's schema and matching rules. They are not identical to SQL numeric or temporal comparisons.
- **Do not assume all Spring Data JPA keywords apply to LDAP.** The general Spring Data keyword table covers many stores; rely on the Spring Data LDAP supported list and test compatibility.

Extended examples:

```java
List<PersonEntry> findByEmailEndingWith(String domain);

List<PersonEntry> findBySurnameNot(String excludedSurname);

List<PersonEntry> findBySurnameAndEmailContaining(
    String surname, String emailFragment
);
```

These names are useful when requirements are clear and there are few conditions. If names grow too long or complex grouping of conditions is needed, explicit queries will be easier to read and test.

## 6. Combining Conditions with And and Or

LDAP filters support:

- AND: `(&(sn=Nguyen)(mail=lan@example.org))`.
- OR: `(|(sn=Nguyen)(mail=lan@example.org))`.
- NOT: `(!(sn=Nguyen))`.

Spring Data parses method names containing `And` and `Or` to construct the corresponding conditions:

```java
// Requires both surname = "Nguyen" AND email = "lan@example.org"
List<PersonEntry> findBySurnameAndEmail(
    String surname, String email
);

// Requires either surname = "Nguyen" OR email = "lan@example.org"
List<PersonEntry> findBySurnameOrEmail(
    String surname, String email
);
```

In real-world projects, do not rely on intuition regarding `And` and `Or` precedence when mixing multiple operators, such as `findBySurnameAndUidOrEmail`. LDAP filters support grouping with parentheses, but method names are not meant to express arbitrary nested grouping structures. For logic like `(A OR B) AND (C OR D)`, write an explicit filter using `@Query` or `LdapQueryBuilder`.

**Example:** the requirement "people with surname Nguyen or Tran, who also have a company email" requires grouping:

```text
(&(objectClass=inetOrgPerson)
  (|(sn=Nguyen)(sn=Tran))
  (mail=*@example.org))
```

This is a case where expressing the structure explicitly is preferable to forcing it into a long, hard-to-maintain method name.

## 7. Choosing Return Types and Uniqueness Conditions

The method name determines the **search condition**, while the return type tells the application how many **entries** it expects:

```java
List<PersonEntry> findBySurname(String surname);

Optional<PersonEntry> findByUid(String uid);
```

`findBySurname` can match many people with the same surname, so it returns `List<PersonEntry>`. `findByUid` returns `Optional` for cases designed to match at most one entry. If multiple entries satisfy a single-result query, the call may throw an exception about the result count; `Optional` does not safely turn a query into "pick the first person".

Distinguish three cases:

| Actual Condition | With `List<PersonEntry>` | With `Optional<PersonEntry>` |
|---|---|---|
| No matching entry | Empty list | `Optional.empty()` |
| One matching entry | Single-element list | `Optional` containing the entry |
| Multiple matching entries | Multi-element list | May fail due to expecting a single result |

Additionally:

- `repository.findById(name)` is a CRUD operation searching by **DN**, managed by `@Id`. It differs from `findByUid("lan")`, which searches by the `uid` attribute.
- Do not use `findById(String)` to replace a `uid` query: the ID of an LDAP repository is `javax.naming.Name`.
- Uniqueness of `uid` is usually enforced only by organizational policy or a specific tree scope, not inherently by LDAP syntax.

**Important LDAP repository limitation:** Do not blindly copy `Pageable`, `Page<T>`, `Sort`, or `OrderBy…` from JPA examples into an LDAP repository assuming they are supported. The LDAP repository configuration documentation explicitly notes that paging and sorting are not supported through the standard repository layer due to protocol characteristics. If server-side pagination is needed, look into appropriate LDAP controls and APIs, configure the directory, and test them separately.

## 8. How Do Property Names, DNs, and Schemas Affect Queries?

A derived query is only built correctly when both the **Java mapping** and the **directory schema** are right:

1. **Java names must match:** `findByFullName(...)` points to the `fullName` property, which maps to the LDAP attribute `cn`. `findByCn(...)` is invalid if the class does not declare a `cn` property.
2. **Object classes must match:** With `@Entry(objectClasses = …)`, queries should only apply to entries of the mapped type. LDAP servers may use different schemas, especially Active Directory.
3. **Base DN must match:** `ou=people` and `ou=contractors` may contain identical `uid` values; changing the search base changes the result set.
4. **Schema and matching rules determine matching behavior:** Many string attributes use case-insensitive matching, but not all attributes behave the same way. Do not assume `IgnoreCase` from other stores is equivalent to an LDAP matching rule.
5. **Multi-valued attributes must be understood properly:** An LDAP attribute can hold multiple values. An equality condition usually matches if a matching value exists in the value set; the mapped Java result must also fit the data type.

Therefore, the same `findBySurname("Nguyen")` method can yield different results across directories if data, schema, base, or ACLs differ. A method name that is valid in Java does not prove the query will return results on a real directory.

## 9. Filter and Input Safety

Suppose a user submits an employee code through an API:

```java
String suppliedUid = request.uid();
List<PersonEntry> entries = repository.findByUid(suppliedUid);
```

**Do not** manually concatenate filters into strings like this:

```java
// Wrong: untrusted input is inserted directly into filter syntax.
String unsafe = "(uid=" + suppliedUid + ")";
```

If the input contains `*`, `(`, `)`, `\`, or special bytes, the filter's meaning can be altered or become invalid, leading to **LDAP injection**. With derived queries, the framework constructs the condition from a fixed structure and handles parameter values via the query API; you do not need to manually add parentheses or wildcard characters to the input.

When switching to `@Query`, directly bound parameters are also encoded according to default LDAP filter rules (Spring Data LDAP documentation references RFC 2254 for this). However, **SpEL expressions** and **property placeholders** in queries are not automatically escaped by the same mechanism; if you use them with untrusted data, you must handle escaping separately and test thoroughly.

Best practices to follow:

- Fix attributes and base DNs according to business logic; never let users arbitrarily decide filter structure or search roots.
- Enforce sensible input constraints per field type (e.g., employee ID length) and check authorization before looking up sensitive information.
- Never treat the result of `findByUid` as having **authenticated** a user; password authentication belongs to a separate security flow, typically integrated via Spring Security LDAP.
- Connect to the directory over TLS outside test environments, verify certificates, and use a bind account with least privilege.

## 10. When Derived Queries Are No Longer Suitable

### 10.1. Using `@Query` for Clear Fixed Filters

When conditions require multiple logical groups or specific attributes, you can declare an explicit query:

```java
import java.util.List;
import org.springframework.data.ldap.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends LdapRepository<PersonEntry> {

    @Query(
        "(&(objectClass=inetOrgPerson)" +
        "(|(sn=Nguyen)(sn=Tran))" +
        "(mail=:email))"
    )
    List<PersonEntry> findSelectedPeopleByEmail(
        @Param("email") String email
    );
}
```

`:email` is a **bind value**, not a fragment of filter syntax entered by the user. The example query selects people with `sn=Nguyen` or `sn=Tran` and an email equal to the passed value. The example code only illustrates when business logic genuinely requires a fixed restriction to two surnames; dynamic filters built from user input must be designed separately to avoid unsafe string concatenation.

### 10.2. Using `LdapQuery` with Repositories for Dynamic Conditions

`LdapRepository<T>` has a method that directly accepts `org.springframework.ldap.query.LdapQuery`:

```java
import java.util.List;
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public List<PersonEntry> searchByUid(
        PersonRepository repository, String uid) {

    LdapQuery ldapQuery = query()
        .where("uid").is(uid);

    return repository.findAll(ldapQuery);
}
```

This approach separates **fixed attribute names** from **data values**, builds filters via a builder, and is more flexible when conditions arise at runtime. Since `@Entry(base = "ou=people")` already defines the entity's location, verify the interaction between the entity's base, `ContextSource`, and the query when adding `query().base(...)`.

### 10.3. Using `LdapTemplate` When Lower-Level Control Is Needed

When you need to customize scope, retrieve a subset of attributes, handle groups, or perform specialized LDAP operations, Spring LDAP's `LdapTemplate` is usually appropriate:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public List<String> lookupNames(LdapTemplate template, String uid) {
    return template.search(
        query().base("ou=people").where("uid").is(uid),
        (AttributesMapper<String>) attrs ->
            attrs.get("cn").get().toString()
    );
}
```

The example assumes the found entry has a `cn` attribute. For heterogeneous directories, missing attributes must be handled. Choose the simplest abstraction level that expresses the query while remaining clear about the base DN, filter, and access permissions.

| Requirement | Solution to Consider |
|---|---|
| Search by one or a few fixed properties | Derived query `findBy…` |
| Multiple `AND`/`OR` branches needing clear grouping | `@Query` |
| Combining optional conditions at runtime | `LdapQueryBuilder` and `LdapRepository.findAll(query)` |
| Deeply customized scope, attributes, mapping, or LDAP operations | `LdapTemplate` |
| Identity authentication, login permission checks | Spring Security LDAP and security policies |

## 11. Business Example: Looking Up Employees by Surname and Email Domain

Suppose a directory service needs to find people with surname `Nguyen` and an email under `example.org`. Start with a readable repository:

```java
public interface PersonRepository extends LdapRepository<PersonEntry> {

    List<PersonEntry> findBySurnameAndEmailEndingWith(
        String surname, String suffix
    );
}
```

The service processes input and invokes the method:

```java
import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class DirectoryService {
    private final PersonRepository people;

    public DirectoryService(PersonRepository people) {
        this.people = people;
    }

    public List<PersonEntry> peopleInDomain(
            String surname, String emailDomain) {

        String domainSuffix = "@" + emailDomain;
        return people.findBySurnameAndEmailEndingWith(
            surname, domainSuffix
        );
    }
}
```

The logical result is entries with `sn=Nguyen` **and** `mail` ending with `@example.org`. Because `emailDomain` comes from the caller, a production system should validate it against an allowed set of domains and verify API permissions, rather than trusting any arbitrary string as a valid domain.

On directories with many entries, a suffix query `(mail=*@example.org)` can be expensive due to the leading wildcard. If business requirements allow, search by better-indexed fields or use a classification attribute provided by the directory to narrow down the entry set.

## 12. Integration Testing for Derived Methods

Derived queries must be tested against a directory with a schema and data close to production. Mocking a repository only verifies that the service called the right method; it **does not test** filters, mapping, scope, matching rules, or access permissions.

Suppose the test directory contains:

| Relative DN under `ou=people` | `uid` | `sn` | `mail` |
|---|---|---|---|
| `uid=lan` | `lan` | `Nguyen` | `lan@example.org` |
| `uid=minh` | `minh` | `Nguyen` | `minh@example.org` |
| `uid=hoa` | `hoa` | `Tran` | No `mail` attribute |

Scenarios to verify:

1. `findBySurname("Nguyen")` returns two entries: `lan` and `minh`.
2. `findBySurnameAndEmailStartingWith("Nguyen", "lan")` returns only `lan`.
3. `findBySurnameOrEmail("Tran", "minh@example.org")` returns `hoa` and `minh`.
4. `findByEmailIsNull()` returns `hoa`; `findByEmailIsNotNull()` returns `lan` and `minh`.
5. `findByUid("nobody")` returns an empty result. The case of multiple entries sharing the same `uid` should verify proper handling for a single-result return type.
6. Calling `findByUid("la*n")` must **not** interpret the `*` in the input as a wildcard matching all IDs starting with `la`; test parentheses and backslashes as well.
7. A bind account with insufficient privileges may not see certain entries/attributes; verify application behavior when the directory denies access, exceeds result size limits, or loses connection.
8. Verify `@Attribute` fields whose names differ from Java properties (`surname` → `sn`, `email` → `mail`) and base DNs to catch misconfigurations.

When implementing tests, you can use an embedded LDAP server or a container running a matching directory. Load fixtures into an isolated branch, clean up data after tests, and never allow tests to write to a production directory. CRUD operations, DN renames, and schema changes should have separate tests since read-only queries do not verify them.

## 13. Common Errors and Root-Cause Diagnosis

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Repository fails to initialize; reports unrecognized property | Name `findBySn` does not match Java property `surname` | Compare method name against Java fields/getters and `@Attribute` mappings. |
| Query runs but does not find expected person | Wrong base DN, `objectClass`, or scope | Check actual DNs, entry class, and `ContextSource` configuration. |
| `Optional` throws a multiple-results error | Search does not guarantee uniqueness | Narrow the base/filter or switch to a list return type. |
| `findByEmailIsNull` yields unexpected results | Entry actually lacks `mail` attribute, or read access is restricted | Check data/ACLs using equivalent test credentials. |
| Search with wildcards is too slow | `Containing`, `EndingWith` prevent effective index usage | Choose indexed search attributes and limit search scope. |
| `Pageable` or `Sort` does not work | Applying relational repository assumptions to LDAP | Use LDAP-specific APIs/protocol controls when pagination or sorting is needed. |
| Search fails for certain inputs | Manual filter concatenation, wrong escaping, or incompatible schema matching rule | Use query builder/binding; test `*`, `(`, `)`, `\`. |
| Method name too long and hard to understand | Business logic has multiple grouped conditions | Use `@Query` or a builder to express logic clearly. |

When investigating, log necessary operational details such as query type and execution time, but avoid logging raw sensitive data or credentials. You can inspect filters in a test environment using non-sensitive data.

## 14. Practice Exercises

**Exercise 1 – Reading mappings.** Given `private String fullName` annotated with `@Attribute(name = "cn")`, write a repository method to retrieve all entries whose display name is exactly `Lan Nguyen`. Explain why it should not be named `findByCn`.

**Exercise 2 – Combining conditions.** Write a method to find people with `sn=Nguyen` and an email starting with `lan`. Write the semantically equivalent LDAP filter.

**Exercise 3 – Presence filters.** Explain the difference between `findByEmailIsNull()` and `findByEmailIsNotNull()`. How do they relate to the filters `(!(mail=*))` and `(mail=*)`?

**Exercise 4 – Single results.** When should you return `Optional<PersonEntry>` vs. `List<PersonEntry>`? What happens if two entries share the same `uid` within the search scope?

**Exercise 5 – Safety.** Explain the risk of `"(uid=" + input + ")"` when `input` contains `*` or parentheses; describe a safe approach using a repository or query builder.

**Exercise 6 – Choosing the tool.** If a requirement asks for people matching `(sn=Nguyen OR sn=Tran) AND email in example.org`, would you choose a method name, `@Query`, or `LdapQueryBuilder`? Explain your choice and point out the condition part that needs grouping.

## 15. Takeaways and References

Query derivation turns common directory search needs into concise Java method names. A signature like `findBySurnameAndEmailStartingWith` works only when the parser recognizes the entity properties, mappings point to the right LDAP attributes, and the base DN, schema, ACLs, and matching rules support the search. For complex logic, use `@Query`, `LdapQuery`, or `LdapTemplate`; always verify parameter escaping, access control limits, and results against a real directory.

Official documentation to reference as Spring Data LDAP versions evolve:

- [Spring Data LDAP – Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html)
- [Spring Data LDAP – Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring LDAP – Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html)
- [Spring Data LDAP – `LdapRepository<T>` API](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/LdapRepository.html)
- [RFC 4515 – String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
