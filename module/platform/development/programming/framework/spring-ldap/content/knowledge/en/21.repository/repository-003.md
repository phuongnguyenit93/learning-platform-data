# Repository Method Query Conventions

## Learning Objectives

**Spring Data LDAP** provides a repository mechanism on top of **Spring LDAP**: instead of writing every search manually with `LdapTemplate.search(...)`, developers declare methods such as `findByUid(...)` or `findBySurnameAndEmail(...)`. Spring Data parses the **method name** and creates an LDAP Search matching the object's mapping metadata.

In the **Repository** chapter, this lesson helps you:

1. Distinguish **derived query methods** (queries derived from method names) from built-in CRUD methods and from `@Query` declaring an LDAP filter directly.
2. Understand the `find…By<Property><Keyword>` syntax, how `And`/`Or` conditions are combined, and which keywords are actually supported in Spring Data LDAP.
3. Write an ODM entity with `@Entry`, `@Id`, and `@Attribute`, and an `LdapRepository<T>` interface; recognize that Java property names differ from LDAP attribute names.
4. Choose appropriate return types, and handle 0 or multiple results, DNs, base DNs, ACLs, and multi-valued data.
5. Know when to switch to `@Query`, `LdapQuery`, or `LdapTemplate`; especially avoid mechanically applying Spring Data JPA pagination/sorting conventions to LDAP.
6. Design tests to catch wrong filters, wrong scopes, missing permissions, and LDAP injection risks.

This content applies to the **SPRING_LDAP** module when working with DNs, schema, filters, `ContextSource`, `LdapTemplate`, and ODM. `LdapClient` can be another option for direct programmatic queries, but **method-name query derivation** here is a feature of **Spring Data LDAP repositories**, not an automatic rule across all LDAP APIs.

## 1. How Is a Repository Created from an Interface?

With Spring Data LDAP, you declare an **ODM entity** representing an entry and a **repository interface**. Spring creates a proxy when the application context starts; when a declared query method is invoked, the proxy builds an LDAP query and executes it using the Spring LDAP infrastructure.

~~~mermaid
flowchart LR
    A["Service calls findBySurname('Tran')"] --> B["Spring Data LDAP repository proxy"]
    B --> C["Parse method name"]
    C --> D["ODM metadata + LDAP filter"]
    D --> E["LdapTemplate / ContextSource"]
    E --> F["LDAP server (schema, ACL, search)"]
    F --> G["LDAP entries"]
    G --> H["ODM maps to Java objects"]
~~~

A `findBy...` method **does not run SQL** and does not use tables and columns like JPA. It is translated into LDAP Search conditions over mapped attributes.

### 1.1. Sample ODM entity

Suppose the directory has base `dc=example,dc=org`, branch `ou=people`, and entry:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Tran
sn: Tran
mail: lan@example.org
telephoneNumber: +84 90 111 2222
~~~

Java class:

~~~java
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
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    @Attribute(name = "telephoneNumber")
    private String[] phoneNumbers;

    public DirectoryPerson() {
        // Constructor for ODM to instantiate the entity.
    }

    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getFullName() { return fullName; }
    public String getSurname() { return surname; }
    public String getEmail() { return email; }
    public String[] getPhoneNumbers() { return phoneNumbers; }
}
~~~

Key annotations:

| Annotation | Meaning for the Repository |
| --- | --- |
| `@Entry` | Declares the object classes and base for the entry type represented by the entity |
| `@Id` | Entry's DN identifier field; **type `javax.naming.Name`** |
| `@Attribute(name = "cn")` | Maps the Java property `fullName` to the LDAP attribute `cn` |
| `@Attribute(name = "mail")` | Maps the property `email` to the LDAP attribute `mail` |
| `@Transient` (if used) | Ignores a field used only for Java-side computation |
| `@DnAttribute` (if used) | Associates a field with an RDN component according to ODM rules |

**Note:** Derived queries are written using **entity property names**, not automatically using LDAP attribute names. For the entity above, the syntax is `findByFullName(...)`, not `findByCn(...)`, because the class has no property named `cn`.

### 1.2. Properly typed LDAP repository interface

~~~java
import java.util.List;
import java.util.Optional;

import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findBySurname(String surname);

    List<DirectoryPerson> findBySurnameAndEmail(
        String surname, String email
    );

    List<DirectoryPerson> findByFullNameStartingWith(String prefix);

    List<DirectoryPerson> findByFullNameContaining(String fragment);

    List<DirectoryPerson> findByEmailIsNotNull();

    Optional<DirectoryPerson> findByUid(String uid);
}
~~~

The methods do not need bodies; Spring Data LDAP derives the query from the method name, parameters, and entity metadata. Make sure the repository package is scanned with `@EnableLdapRepositories` or equivalent Spring Data LDAP configuration.

**Unlike some general repository examples:** `LdapRepository<T>` takes only **one generic type**, because the LDAP ID is fixed as `Name`. Do not declare `LdapRepository<DirectoryPerson, Long>` or assume the ID is an auto-incrementing number.

### 1.3. Repository configuration

Minimal Java configuration example:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration
@EnableLdapRepositories(
    basePackages = "com.example.directory.repository"
)
public class DirectoryRepositoryConfig {
}
~~~

A `ContextSource` and `LdapTemplate` must be configured in the application. Normally, Spring Data LDAP infrastructure looks up the `ldapTemplate` bean to execute repositories. The connection must have the correct base DN, a bind account with appropriate permissions, and LDAPS/StartTLS with certificate verification.

Illustrative connection properties only—**never** hardcode credentials:

~~~text
LDAP URL:      ldaps://ldap.example.org:636
Context base:  dc=example,dc=org
Entity base:   ou=people
Search data:   uid=lan,ou=people,dc=example,dc=org
~~~

Spring Data LDAP does not grant query permissions on behalf of the LDAP server and does not bypass schema. Search/read rights are still governed by the bind account and ACLs.

## 2. Method Naming Convention: Subject and Predicate

Common syntax:

~~~text
<subject>By<predicate>

findBySurname
findBySurnameAndEmail
findByFullNameStartingWith
findByEmailIsNotNull
~~~

Where:

- **Subject (the part before `By`):** describes the operation, such as `find…By`, `read…By`, or `get…By` in Spring Data conventions. Forms such as `exists…By` and `count…By` also belong to the general convention; **specific support depends on the module and version**.
- **Predicate (the part after `By`):** consists of **entity property names**, comparison keywords, and logical combinators such as `And` / `Or`.
- **Parameters:** used as matching values when building the LDAP filter. User-supplied values must be passed as parameters, never concatenated manually into LDAP filter strings.

### 2.1. No keyword: equality match

~~~java
List<DirectoryPerson> findBySurname(String surname);
~~~

With the call:

~~~java
List<DirectoryPerson> results =
    repository.findBySurname("Tran");
~~~

Conceptual filter meaning:

~~~ldap
(&(objectClass=inetOrgPerson)(sn=Tran))
~~~

The filter line is a **semantic illustration**, not a byte-for-byte guarantee of the actual generated filter: Spring Data may add `objectClass` conditions from entity metadata, interpret bases, and combine object classes differently depending on the version. The key point is that **`surname` is mapped to `sn`** and matched for equality.

The LDAP server determines case-sensitivity and normalization based on the **EQUALITY matching rule** of attribute `sn`. A method named `findBySurname` **does not guarantee** case-sensitive matching like Java's `String.equals`.

### 2.2. Combining multiple conditions: And and Or

~~~java
List<DirectoryPerson> findBySurnameAndEmail(
    String surname, String email
);

List<DirectoryPerson> findBySurnameOrFullName(
    String surname, String fullName
);
~~~

With two parameters, `And` means roughly:

~~~ldap
(&(sn=Tran)(mail=lan@example.org))
~~~

And `Or` means roughly:

~~~ldap
(|(sn=Tran)(cn=Lan Tran))
~~~

These examples omit the `objectClass` portion to focus on the conditions. When combining many `And` and `Or` branches in a very long method name, readability and testability drop quickly; switch to `@Query` or `LdapQueryBuilder` for an explicit filter.

**Do not treat `And` and `Or` as arbitrary string concatenation.** Spring Data's parser analyzes tokens against property names, parameter order, and operator rules. If a property name does not match the entity, the repository may fail query creation at startup.

## 3. Common Spring Data LDAP Query Keywords

The **Spring Data LDAP** documentation lists the following typical keywords. The table uses properties of the sample entity to avoid confusion with LDAP attribute names.

| Keyword | Example Method | LDAP Meaning |
| --- | --- | --- |
| No keyword | `findBySurname("Tran")` | `(sn=Tran)` |
| `Not` | `findBySurnameNot("Tran")` | `(!(sn=Tran))` |
| `IsNotNull` / `NotNull` | `findByEmailIsNotNull()` | `(mail=*)` |
| `IsNull` / `Null` | `findByEmailIsNull()` | `(!(mail=*))` |
| `StartingWith` | `findByFullNameStartingWith("Lan")` | `(cn=Lan*)` |
| `EndingWith` | `findByFullNameEndingWith("Tran")` | `(cn=*Tran)` |
| `Containing` | `findByFullNameContaining("an")` | `(cn=*an*)` |
| `Like` | `findByFullNameLike(value)` | Searches with an LDAP pattern according to module-supported semantics |
| `NotLike` / `IsNotLike` | `findByFullNameNotLike(value)` | Negates the `Like`-style condition |
| `LessThanEqual` | `findByAgeLessThanEqual(age)` * | LDAP `<=` if the attribute supports ORDERING |
| `GreaterThanEqual` | `findByAgeGreaterThanEqual(age)` * | LDAP `>=` if the attribute supports ORDERING |

*The rows with `Age` illustrate keywords from the module documentation; the `DirectoryPerson` entity above **does not declare an `age` property**, so you cannot copy those methods into the sample interface without adding the corresponding attribute and schema. LDAP also does not include an `age` attribute by default: verify syntax, ORDERING matching rules, and server support.

`LessThanEqual` and `GreaterThanEqual` must be understood according to LDAP ordering semantics, which differ from Java integer comparisons when an attribute is a string.

**Specifically:** The keyword list in **Spring Data Commons** is a *general* list shared across many datastores. Do not see `Between`, `Regex`, `In`, `IsEmpty`, `GreaterThan`, or complex operators in general documentation and assume Spring Data LDAP supports them. Check the **LDAP-specific keyword table** and test against your version.

### 3.1. IsNull means "attribute absent", not SQL NULL

LDAP has no concept of a `NULL` column like relational tables. Example:

~~~java
List<DirectoryPerson> findByEmailIsNull();
~~~

Equivalent filter meaning:

~~~ldap
(!(mail=*))
~~~

This means "no `mail` attribute value exists satisfying the presence condition", **not** finding a `mail` field containing a literal `null`. When entries are unreadable due to ACLs, search behavior also depends on the server's authorization model and search permissions.

### 3.2. StartingWith, EndingWith, and Containing

With:

~~~java
repository.findByFullNameStartingWith("Lan");
repository.findByFullNameEndingWith("Tran");
repository.findByFullNameContaining("an");
~~~

These represent prefix, suffix, and substring patterns against the LDAP attribute `cn`. Search speed depends on indexes, matching rules, and server policies. Substring searches over large datasets can be more expensive than exact equality matches.

Do not manually insert `*` into user input to "steer" the query when already using `StartingWith`/`Containing`. Treat input as **data**, and let Spring Data or Spring LDAP's filter API handle context-appropriate escaping.

### 3.3. Like and wildcard characters

`Like` is present in Spring Data LDAP's keyword list, yet pattern semantics can differ from expectations shaped by SQL `LIKE '%x%'`. LDAP filters use `*` for substrings and follow LDAP escaping rules. Explicitly test inputs, `*` characters, parentheses, and backslashes on your actual module version, and do not treat SQL `%x%` strings as LDAP patterns.

If the business requirement only needs starts-with, ends-with, or contains matching, `StartingWith`, `EndingWith`, and `Containing` usually **express intent more clearly** than `Like`.

## 4. Distinguishing Java Properties from LDAP Attributes

When writing a repository interface, the name segment after `By` refers to the **Java property of the ODM entity**:

~~~java
@Attribute(name = "cn")
private String fullName;

@Attribute(name = "mail")
private String email;
~~~

Therefore:

~~~java
// Valid for the current DirectoryPerson entity:
List<DirectoryPerson> findByFullName(String fullName);
List<DirectoryPerson> findByEmail(String email);

// Wrong if the entity has no property named "cn" or "mail":
// List<DirectoryPerson> findByCn(String cn);
// List<DirectoryPerson> findByMail(String mail);
~~~

Spring Data resolves `FullName` to the Java property `fullName`, and ODM maps it to the LDAP attribute `cn`. A common mistake is writing the **LDAP attribute name** in the interface when the ODM class renamed the field to fit the domain model.

Nested properties like `address.city` are supported at the generic parser level by many Spring Data modules, but LDAP does not have JPA-style relational object structures. **Do not assume** nested-path queries work just because JPA examples show `findByAddress_City(...)`. Verify what the mapper and LDAP attribute types actually support.

### 4.1. Special method name: findById is not findByUid

`LdapRepository<DirectoryPerson>` inherits CRUD methods such as:

~~~java
Optional<DirectoryPerson> findById(Name id);
boolean existsById(Name id);
void deleteById(Name id);
~~~

Here, `id` is the **entry's DN**, represented by the `@Id Name dn` field.

~~~java
Name dn = LdapNameBuilder.newInstance()
    .add("ou", "people")
    .add("uid", "lan")
    .build();

Optional<DirectoryPerson> byDn = repository.findById(dn);

// Completely different from searching by the uid attribute:
Optional<DirectoryPerson> byUid = repository.findByUid("lan");
~~~

The two methods have different contracts:

- `findById(Name)`: looks up by **specific DN**.
- `findByUid(String)`: searches by the **`uid` attribute** within the repository's base/scope.

Even if a DN currently uses `uid=lan`, the entry can be **moved** to another OU; then `findById` with the old DN will no longer find it, whereas a broader `uid` search may still locate it.

**Do not use `Long` or `String` as the generic ID out of JPA habit**; Spring Data LDAP documentation requires `javax.naming.Name`.

## 5. Return Types and Entry Cardinality

The same LDAP filter can match **0, 1, or many entries**. A method's return type must align with business expectations.

| Return Type | When to Use | Notes |
| --- | --- | --- |
| `List<DirectoryPerson>` | Multiple entries acceptable | Empty list when the base is valid and no entries match |
| `Optional<DirectoryPerson>` | Expecting at most one entry | Multiple matching entries typically throw an incorrect result size exception depending on module/API |
| `DirectoryPerson` | Expecting exactly or at most one object by contract | Handle the absent case according to version/contract |
| `boolean` from `existsById(Name)` | Checking a specific DN | Not a uniqueness check for `uid` across the tree |
| `Iterable<DirectoryPerson>` from CRUD | Reading multiple entries | Watch out for load and server limits |

Example of what a service should NOT do—picking the first element and assuming uniqueness:

~~~java
// May be wrong when uid is duplicated across multiple OUs:
List<DirectoryPerson> all = repository.findBySurname("Tran");
if (!all.isEmpty()) {
    DirectoryPerson arbitrary = all.get(0);
}
~~~

If business logic asserts that `uid` is unique, you must **define the uniqueness scope**, verify the LDAP server's policies/schema, and test duplicates across different branches. LDAP does not enforce global uniqueness constraints on arbitrary attributes by default.

### 5.1. Do not confuse an empty search with a missing base DN

- Search against a valid base where the filter matches nothing: an empty result is normal.
- Non-existent base DN/OU: the server may return `noSuchObject`, causing a naming error; do not treat that as "no employees exist".
- Bind account lacks read rights: results and messages may be restricted by ACLs; do not infer from an empty list that an entry was deleted.
- Connection, TLS, timeout, or schema errors: report the proper error category instead of collapsing everything into `Optional.empty()`.

## 6. When Method Names Are Not Enough: Use @Query

Do not stretch a method name into dozens of tokens to express complex conditions. **Spring Data LDAP** supports `org.springframework.data.ldap.repository.Query` to declare an LDAP filter directly on the method.

Example searching for profiles by email and surname in the people branch:

~~~java
import java.util.List;

import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;
import org.springframework.data.repository.query.Param;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findBySurname(String surname);

    @Query(
        value = "(&(objectClass=inetOrgPerson)(mail=:email)(sn=:surname))",
        base = "ou=people"
    )
    List<DirectoryPerson> findByContact(
        @Param("email") String email,
        @Param("surname") String surname
    );
}
~~~

In the example above:

- `@Query.value` is an **LDAP filter**, not SQL/JPQL.
- `:email` and `:surname` are named parameters.
- `base="ou=people"` is applied relative to Spring LDAP's search context; if `ContextSource` already has base `dc=example,dc=org`, do not duplicate it.
- `@Query` can also configure `searchScope`, `timeLimit`, and `countLimit` depending on the API version.

The filter above relies only on attributes present in the sample schema. Do not add conditions on non-existent or ACL-blocked attributes and blame the query method mechanism.

### 6.1. Named and positional parameters

Spring Data LDAP supports two binding styles in `@Query`:

~~~java
// Named parameter: readable, convenient for refactoring.
@Query("(mail=:email)")
List<DirectoryPerson> byMailNamed(@Param("email") String email);

// Positional parameter: index starts at 0.
@Query("(mail=?0)")
List<DirectoryPerson> byMailPositional(String email);
~~~

Prefer named parameters when conditions grow longer. With positional parameters, reordering method arguments can leave the filter runnable while silently matching against the wrong field.

### 6.2. Parameter encoding and LDAP injection

LDAP filters have special syntax characters such as `*`, `(`, `)`, `\\`, and NUL. If you concatenate strings manually:

~~~java
// Unsafe with untrusted input:
String filter = "(mail=" + emailFromRequest + ")";
~~~

users can alter the meaning of the search expression. For derived queries and standard `@Query` parameter binding, let the framework perform escaping as documented.

Spring Data LDAP supports `@LdapEncode` to customize encoding for **custom `@Query` parameters** in special cases; that annotation does not apply to derived queries. Customizing encoders or allowing wildcards must be strictly controlled by business rules so input protection is not accidentally weakened.

**Specific warning about SpEL in `@Query`:** Values from expressions or placeholders are not automatically escaped in the same way as normal string bindings. If you must use SpEL or environment properties to build a filter, handle safe encoding explicitly and never evaluate untrusted expressions. In many cases, SpEL can be avoided with named parameters or `LdapQueryBuilder`.

## 7. What Not to Assume from Spring Data JPA

Spring Data Commons shares **method-naming conventions**, but each datastore only supports a specific subset of features. For Spring Data LDAP, the current configuration documentation explicitly states that **paging and sorting are not supported at the LDAP repository level**.

| Expectation from JPA | Reality to Remember with Spring Data LDAP |
| --- | --- |
| `JpaRepository<Entity, Long>` | LDAP uses `LdapRepository<Entity>` and a `Name` DN as ID |
| `findById(42L)` | `findById(Name)` looks up by DN |
| `Page<T> findByX(..., Pageable)` | Repository pagination via `Pageable` is not provided by default |
| `findByXOrderByYAsc(...)` | Do not assume the repository generates an equivalent LDAP server-side sort |
| `findTop10By...` | Limiting keywords belong to the general parser; check exact module/version support |
| `Between`, `Regex`, or nested paths | Do not assume they work on LDAP just because they are listed in Spring Data Commons |
| Multi-table database transactions | LDAP has its own operation semantics and does not provide JPA-equivalent transactions |
| SQL `LIKE '%text%'` | LDAP uses filters and substring matching according to syntax/matching rules |

If you need **real LDAP paging**, use `LdapTemplate` with the **Simple Paged Results Control (RFC 2696)**, `PagedResultsDirContextProcessor`, or a compatible control API. If you need **server-side sorting**, use the **Server-Side Sorting Control (RFC 2891)** when supported by the LDAP server. Both require handling cookies, sort responses, server limits, and result consistency.

Never "simulate pagination" by loading all data via `repository.findAll()` and slicing the list on the client over a large directory: that neither reduces load nor avoids LDAP server limits.

## 8. Service Architecture: When Repository, When LdapTemplate?

A real application can combine both layers without conflict.

~~~text
Controller
    |
    v
PersonService
    |-------------------------------|
    v                               v
Spring Data LDAP Repository     LdapTemplate
(method-name / @Query)          (LdapQuery, search,
    |                             controls, batch)
    |-------------------------------|
                    v
           ContextSource / LDAP
~~~

**Prefer repositories** when you need CRUD or lookups by mapped attributes with concise conditions and no specialized controls.

**Prefer `@Query`** when you still want ODM results, yet the LDAP filter is complex or needs a specific base/scope without excessively long method names.

**Prefer `LdapTemplate` or `LdapClient`** when you need control over search scope, limits, paged results, sorting controls, multi-attribute modifications, or specialized handling beyond repository capabilities.

Example service using a repository while keeping the HTTP layer independent of LDAP filters:

~~~java
import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class PeopleDirectoryService {

    private final DirectoryPersonRepository repository;

    public PeopleDirectoryService(DirectoryPersonRepository repository) {
        this.repository = repository;
    }

    public List<DirectoryPerson> searchBySurname(String surname) {
        if (surname == null || surname.isBlank()) {
            throw new IllegalArgumentException("surname must not be blank");
        }
        return repository.findBySurname(surname);
    }
}
~~~

This illustrates layer organization, not an endorsement of returning raw ODM entities from every public API. Map entities to DTOs containing only authorized public fields, excluding unnecessary sensitive DNs or attributes.

## 9. Common Mistakes When Naming Query Methods

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Startup fails saying property `Cn` not found | Method is `findByCn` while entity only has `fullName` | Name it `findByFullName` or update the mapping |
| Repository bean is not created | Missing `@EnableLdapRepositories` or package outside scan scope | Check scan configuration and dependencies |
| Generic repository declared incorrectly | Using `LdapRepository<Entity, Long>` out of JPA habit | Change to `LdapRepository<Entity>`, ID is `Name` |
| Empty results despite existing entries | Wrong base/scope/filter/objectClass or ACLs | Check `@Entry`, `ContextSource.base`, search rights, and filter |
| `findById("lan")` does not fit | LDAP ID is a DN, not a `uid` value | Use `findById(Name)` or `findByUid(String)` |
| Expected one object, got multiple results | Attribute is not unique in search scope | Narrow scope and enforce business constraints; use List if multiples are possible |
| `IsNull` misunderstood | Assumed searching for literal SQL NULL | Check presence filter `(!(attr=*))` |
| `Like` yields unexpected results | Confused SQL wildcard syntax with LDAP substrings | Use `StartingWith` / `Containing`; test patterns |
| Sort/page behavior differs from JPA | LDAP repositories lack equivalent pagination/sorting | Use LDAP controls via `LdapTemplate` |
| Error comparing `<=`/`>=` | Attribute has no suitable ORDERING rule | Check schema and matching rules |
| `@Query` has malformed filter or injection | Raw input concatenation; unescaped SpEL | Use named parameters/builders and appropriate encoders |
| Timeout when using `Containing` | Overly broad search, missing index, or server limit | Narrow base/scope, add index, analyze filter |

**Diagnostic order:** First verify **Java property names and mappings**, next inspect **filter/schema/base DN**, and finally distinguish **ACLs, server limits, and connection errors**. Never "fix" a startup error caused by a bad method name by loosening LDAP ACLs.

## 10. Testing Derived Queries Against a Real LDAP Server

A unit test that only mocks `DirectoryPersonRepository` does not prove that Spring Data parses the method name properly or that the server evaluates the filter as expected. Run integration tests against an LDAP server compatible with your target environment.

Prepare an OU with test data:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Tran
sn: Tran
mail: lan@example.org

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Minh Le
sn: Le
mail: minh@example.org

dn: uid=binh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: binh
cn: Binh Tran
sn: Tran
~~~

Test cases:

| Case | Call | Expected Outcome |
| --- | --- | --- |
| Equality | `findBySurname("Tran")` | Returns Lan and Binh if schema/ACLs allow |
| And | `findBySurnameAndEmail("Tran", "lan@example.org")` | Only Lan |
| Or | `findBySurnameOrFullName("Le", "Lan Tran")` | Minh and Lan |
| StartingWith | `findByFullNameStartingWith("Lan")` | Finds Lan by prefix |
| Containing | `findByFullNameContaining("Tran")` | Finds entries whose `cn` contains `Tran` |
| IsNull | `findByEmailIsNull()` | Finds Binh because `mail` is absent |
| IsNotNull | `findByEmailIsNotNull()` | Finds Lan and Minh |
| No matches | `findByUid("unknown")` | `Optional.empty()` if none match |
| DN lookup | `findById(Name of uid=lan)` | Returns Lan's object at the exact DN |
| Java name differs from LDAP | `findByFullName("Lan Tran")` | Searches by `cn`, not an attribute named `fullName` |
| Special character input | Parameter containing `*` or parentheses | Does not alter filter structure |
| Misconfiguration | Search base does not exist | Raises an appropriate error instead of silently returning empty |
| Missing permissions | Account cannot search/read entries | Preserves ACL restriction; does not mask as success |

In critical tests, verify the **DNs or UIDs of every returned entry**, not just the count. For attributes with case-insensitive matching rules, assert expectations according to **LDAP semantics**, rather than blindly applying Java string equality.

### 10.1. Simplified integration test example

Assuming the test environment created the entries above and the repository is injected:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class DirectoryPersonRepositoryIT {

    @Autowired
    DirectoryPersonRepository repository;

    @Test
    void shouldDeriveQueryFromJavaPropertyName() {
        List<DirectoryPerson> results =
            repository.findByFullName("Lan Tran");

        assertThat(results)
            .extracting(DirectoryPerson::getUid)
            .contains("lan");
    }

    @Test
    void shouldMatchMissingAttribute() {
        List<DirectoryPerson> results =
            repository.findByEmailIsNull();

        assertThat(results)
            .extracting(DirectoryPerson::getUid)
            .contains("binh");
    }
}
~~~

This is an illustration to highlight **query derivation results**. A real test must also provision and clean up LDAP test data, isolate the environment, use an appropriately scoped read account, and ensure it never connects to production by mistake.

## 11. Self-Practice Exercises

Given an entity with properties `uid`, `fullName`, `surname`, and `email`, mapped to LDAP attributes `uid`, `cn`, `sn`, and `mail`:

1. Declare `findByFullNameEndingWith(String suffix)`; write the semantically equivalent LDAP filter.
2. Declare a method finding people with `surname="Tran"` **and** `email` present. Explain why `IsNotNull` does not compare against a literal `null`.
3. Write two distinct methods to read by **DN** and by **uid**. Point out the appropriate parameter types.
4. Use `@Query` with named parameters for a combined condition on `mail` and `sn` under `ou=people`.
5. Suppose `uid` appears in two OUs. If the method returns `Optional<DirectoryPerson>`, what can happen? Redesign the contract.
6. A user enters `a*)(uid=*)` as a search value. Why must this value never be concatenated directly into an LDAP filter?
7. Write a test proving `findByFullName("Lan Tran")` queries LDAP attribute `cn`, not `fullName`.
8. If an API needs to return 20 entries at a time with server-side sorting, would you use a repository method name or LDAP controls? Explain the limitation.

**Self-assessment:** You have mastered this lesson when you can look at a signature like `findByFullNameStartingWith("Lan")` and identify the **Java property**, **LDAP attribute**, **filter logic**, **search scope**, **return type**, and **server conditions that can cause results to differ from expectations**.

## 12. Key Takeaways

With **Spring Data LDAP**, **method query conventions** let you declare many queries purely via interface method names: `findBySurname`, `findBySurnameAndEmail`, `findByFullNameContaining`, `findByEmailIsNull`, and so on. The parser reads the **Java properties of the ODM entity**, and Spring LDAP builds an LDAP Search aligned with the schema and mapping.

**Do not equate LDAP repositories with JPA repositories.** A `Name`-typed DN is the ID, supported keywords have datastore-specific boundaries, and filters obey LDAP matching rules and ACLs; in particular, **paging/sorting are not supported by default at the repository layer**. When method names become too complex, use `@Query` with safe parameter binding; when you need paged results, sorting controls, or deeply customized searches, move to `LdapTemplate`/`LdapClient`.

## References

- [Spring Data LDAP — Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html): how queries are derived from method names, supported keyword table, and `@Query`.
- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): `LdapRepository<T>`, `Name`-typed DNs, repository enablement, and paging/sorting limitations.
- [Spring Data LDAP — Defining Query Methods](https://docs.spring.io/spring-data/ldap/reference/repositories/query-methods-details.html): subject/predicate structure, keywords, and special method names.
- [Spring Data LDAP — Repository Query Keywords](https://docs.spring.io/spring-data/ldap/reference/repositories/query-keywords-reference.html): general keyword reference and notes on verifying datastore-specific support.
- [Spring Data LDAP — @Query API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/Query.html): filter, base, searchScope, timeLimit, countLimit.
- [Spring LDAP — ODM](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@Attribute`, and LDAP entry mapping.
- [RFC 4515 — LDAP String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter syntax and special character escaping.
