# Finding by Attribute and Derived Query Limitations in Spring LDAP Repository

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish looking up an entry by **DN** from searching for entries by **attribute** in an LDAP tree.
2. Declare an ODM entity and `findBy...` methods on `LdapRepository`, and understand how they translate into LDAP search filters.
3. Choose suitable derived query operators and avoid confusion with SQL/JPA syntax.
4. Recognize the limitations of deriving queries from method names, especially for dynamic filters, search scopes, pagination, and sorting.
5. Switch to `@Query` or `LdapQueryBuilder` when you need control over filters, base DN, scope, result count, and query timeout.

> **Context:** Spring LDAP provides `ContextSource`, `LdapTemplate`, and `LdapClient` to connect, authenticate, and operate on directories. **Spring Data LDAP** adds the Repository layer to organize queries via interfaces. This lesson focuses on searching for entries using Repositories; securing connections with LDAPS/StartTLS, authorization, and directory testing still apply just like with other Spring LDAP APIs.

## 1. From DN to Searching by Attribute

LDAP stores data as **entries** in a hierarchical tree. Each entry has a unique **distinguished name (DN)** within the tree and a set of attributes governed by schema.

Example of an LDIF entry (assuming the application configures `ContextSource` with base DN `dc=example,dc=org`):

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
givenName: Lan
mail: lan@example.org
```

- **Lookup by DN:** when you know the exact `uid=lan,ou=people,dc=example,dc=org`, use `repository.findById(Name)` (the ID is the DN, not the `uid` string).
- **Search by attribute:** when you know `uid=lan` or `sn=Nguyen`, perform a **search** with a filter such as `(uid=lan)` or `(&(sn=Nguyen)(givenName=Lan))`.
- **Search base:** the root DN limiting which subtree is scanned, such as `ou=people`; in this example, it is a **relative** path with respect to `ContextSource`'s base DN.
- **Search scope:** `OBJECT` searches only the base entry itself, `ONELEVEL` searches direct children, and `SUBTREE` searches all deeper levels as well.

Do not equate `uid` with DN: `uid` is an attribute that may serve as the RDN component in this example, but it cannot substitute for the full DN path. Query results also depend on search base, scope, the bind account's ACLs, and attribute matching rules on the LDAP server.

## 2. Preparing the ODM Entity and Repository

A Spring Data LDAP Repository requires an **ODM entity** annotated with `@Entry` and `@Id` from `org.springframework.ldap.odm.annotations`. The ID field type is `javax.naming.Name` (for example an `LdapName`), not `Long` as in many JPA repositories. `LdapRepository` accepts only **one** generic type.

```java
package example.directory;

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
    private String cn;

    @Attribute(name = "sn")
    private String sn;

    @Attribute(name = "givenName")
    private String givenName;

    @Attribute(name = "mail")
    private String mail;

    public DirectoryPerson() {}

    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getCn() { return cn; }
    public String getSn() { return sn; }
    public String getGivenName() { return givenName; }
    public String getMail() { return mail; }
}
```

In practice, if a Java field name differs from the LDAP attribute name, declare `@Attribute(name = "...")` to map them; names used in **derived methods** are based on the entity's **Java properties**, while LDAP filters must target the mapped attributes. `@Entry(objectClasses = ...)` describes the entry type so ODM selects matching entries; `base` defines the directory branch for the entity.

```java
package example.directory;

import java.util.List;
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository extends LdapRepository<DirectoryPerson> {
    List<DirectoryPerson> findByUid(String uid);

    Optional<DirectoryPerson> findByMail(String mail);

    List<DirectoryPerson> findBySnAndGivenName(String sn, String givenName);

    List<DirectoryPerson> findBySnOrGivenName(String sn, String givenName);

    List<DirectoryPerson> findByCnStartingWith(String prefix);

    List<DirectoryPerson> findByMailIsNotNull();
}
```

To use this interface, the application needs version-compatible Spring LDAP / Spring Data LDAP dependencies, a working `ContextSource` and `LdapTemplate`, and repository scanning enabled via `@EnableLdapRepositories` (or the corresponding auto-configuration). The examples assume a test connection to a directory that already contains sample entries and a bind account with read rights.

### Example call from a service

```java
package example.directory;

import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class DirectoryLookupService {
    private final DirectoryPersonRepository people;

    public DirectoryLookupService(DirectoryPersonRepository people) {
        this.people = people;
    }

    public List<DirectoryPerson> findNguyenNamedLan() {
        return people.findBySnAndGivenName("Nguyen", "Lan");
    }

    public List<DirectoryPerson> findNamesStartingWith(String prefix) {
        return people.findByCnStartingWith(prefix);
    }
}
```

Spring Data creates the interface implementation at application startup. For `findBy...` methods, the framework **parses the method name**, combines it with ODM metadata, and generates the LDAP filter; developers do not have to write an implementation class for each simple query.

## 3. How Spring Derives `findBy...` into an LDAP Filter

Method names have two parts: the prefix `find...By` specifies the search operation, and the part after `By` specifies properties and operators. `And` and `Or` combine conditions.

| Method on `DirectoryPersonRepository` | LDAP Filter Meaning (Illustrating the Condition Part) |
| --- | --- |
| `findByUid("lan")` | `(uid=lan)` |
| `findBySnAndGivenName("Nguyen", "Lan")` | `(&(sn=Nguyen)(givenName=Lan))` |
| `findBySnOrGivenName("Nguyen", "Lan")` | `(\|(sn=Nguyen)(givenName=Lan))` |
| `findByCnStartingWith("Lan")` | `(cn=Lan*)` |
| `findByMailIsNotNull()` | `(mail=*)` |

These are **illustrative filter fragments**, not necessarily the exact final string sent over the wire: queries over ODM entities typically include corresponding `objectClass` conditions, and results must lie within the search base/scope and satisfy schema.

For instance, `findBySnAndGivenName("Nguyen", "Lan")` is logically equivalent to:

```text
(&
  (objectClass=inetOrgPerson)
  (sn=Nguyen)
  (givenName=Lan)
)
```

In the LDAP protocol, a filter is written as a single string, such as `(&(objectClass=inetOrgPerson)(sn=Nguyen)(givenName=Lan))`. Filters may include additional `objectClass` conditions from ODM; the example above merely illustrates the concept.

### Practical keywords

| Keyword in Method Name | LDAP Effect | Notes |
| --- | --- | --- |
| No suffix, `Is` | Equality match `=` | Relies on the attribute's matching rule on the server |
| `And`, `Or` | Filters `&`, `\|` | Many conditions make names long and hard to maintain |
| `StartingWith` | Substring `(attr=value*)` | Can be expensive if the attribute is not indexed |
| `EndingWith` | Substring `(attr=*value)` | Often unable to leverage indexes depending on server |
| `Containing` | Substring `(attr=*value*)` | Restrict very short search strings |
| `IsNotNull`, `NotNull` | Presence `(attr=*)` | Checks that the attribute **exists**, not SQL `NOT NULL` |
| `IsNull`, `Null` | Negated presence `(!(attr=*))` | Attribute absent; there is no SQL NULL cell concept |
| `Not` | Negated match `(!(attr=value))` | Be careful when entries lack the attribute |
| `GreaterThanEqual`, `LessThanEqual` | Comparison `>=`, `<=` | Meaningful only if schema/server supports an ordering matching rule |

For wildcard matching, prefer `StartingWith`, `EndingWith`, and `Containing` when they match your intent. Do not treat `Like` as SQL `LIKE '%...%'`: LDAP filters use `*`, and parameter interpretation depends on the operator supported by Spring Data LDAP. Keywords listed in *Spring Data Commons* are not guaranteed to be implemented for LDAP; check the **store-specific** documentation and test against your target LDAP server.

### Multiple vs. single entry results

- Choose `List<DirectoryPerson>` if multiple results are possible.
- Choose `Optional<DirectoryPerson>` if, given the data, schema, and search scope, the condition is expected to match **at most one** entry.
- If a method expects one result yet the filter matches several entries, an incorrect result size error (`IncorrectResultSizeDataAccessException`) can occur; switch to `List` or tighten the condition rather than assuming LDAP picks the first entry.
- `findById(Name dn)` is an inherited repository method intended for **DNs**. For instance, `new LdapName("uid=lan,ou=people")` may be a relative DN under the directory configuration, but `"lan"` cannot replace it.

## 4. Limitations of Derived Queries

Derived queries fit searches with few conditions that rarely change. As requirements grow more complex, method names become hard to read and cannot express all LDAP features.

**4.1. Cannot flexibly express arbitrary filter structures.** A person-search screen might accept `uid`, `mail`, and `sn` while allowing any field to be omitted. Predefining combinations like `findByUidAndSn...` causes an explosion of methods. A filter with nested groups `(&(...)(|(...)(...)))`, negations, presence checks, or exclusions by organization also quickly exceeds what method names can cleanly express.

**4.2. Not all LDAP search parameters fit in a method name.** Search base, scope (`OBJECT`/`ONELEVEL`/`SUBTREE`), `countLimit`, `timeLimit`, requested return attributes, and result-processing policies must be configured via an appropriate API or annotation. There is no universal `findBy...` naming convention for all of these options.

**4.3. LDAP repositories do not provide JPA-style sorting and paging.** Although *general* Spring Data documentation shows `Pageable`, `Sort`, and `OrderBy` examples, **Spring Data LDAP** documentation explicitly notes that paging and sorting are not supported for Spring LDAP Repositories. Do not copy a Spring Data JPA `Page<...> findBy...` example into LDAP without verifying it. `countLimit` is a **cap on the number of entries** returned by a single search, **not** deterministic ordered pagination; if LDAP paged-results/sort controls are needed, design a dedicated mechanism and verify server support.

**4.4. Execution semantics live on the LDAP server.** LDAP does not guarantee that all attributes support ordering or substring operators in the same way. Case sensitivity, Vietnamese diacritics, and multi-valued attributes are matched according to schema matching rules, not Java's `String.equals`. The server also enforces its own size/time limits, indexes, and ACLs.

**4.5. String filters do not replace other operations.** Querying membership on `member`/`uniqueMember` (DNs), schema interpretation, referral handling, multi-branch queries, or relational-style joins are not SQL ORM joins. You can search by an attribute containing a DN, but that does not provide automatic JPA relationships.

### Two meanings of "limit"

| Type of Limit | Question | Solution |
| --- | --- | --- |
| **Derivation capability limits** | Can a `findBy...` name express the filter and dynamic conditions? | `@Query`, `LdapQueryBuilder`, custom repository |
| **Execution limits** | At most how many entries to return, for how long, and in which branch? | `@Query(countLimit = ..., timeLimit = ...)` or `LdapQueryBuilder.countLimit(...).timeLimit(...)`, appropriate base/scope |

## 5. When Filters Are Static but Complex: `@Query`

Spring Data LDAP's `@Query` (`org.springframework.data.ldap.repository.Query`) lets you write an LDAP filter directly, bind parameters, and specify search constraints. Example: find people who have `mail`, belong to a given `departmentNumber`, and reside only under `ou=people`.

```java
package example.directory;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;
import org.springframework.ldap.query.SearchScope;

public interface DepartmentPeopleRepository
        extends LdapRepository<DirectoryPerson> {

    @Query(
        value = "(&(objectClass=inetOrgPerson)(departmentNumber=?0)(mail=*))",
        base = "ou=people",
        searchScope = SearchScope.SUBTREE,
        countLimit = 100,
        timeLimit = 3000
    )
    List<DirectoryPerson> findPeopleWithEmailInDepartment(String department);
}
```

In the example above:

- `?0` references the first parameter (zero-based). Named binding such as `:department` can be used if parameter name discovery is configured appropriately.
- `countLimit = 100` tells the search to return at most 100 entries; it does **not imply** the top 100 entries in any deterministic order.
- `timeLimit = 3000` caps search duration using the JNDI/LDAP mechanism to prevent runaway queries; results and exceptions upon hitting the threshold depend on the server/driver.
- `base` and `searchScope` narrow the directory area searched, reducing load and preventing accidental reads from other branches.

**Filter safety:** use bound parameters rather than concatenating user data into the `@Query` string. String parameters are encoded according to LDAP filter escaping rules. However, SpEL expressions and property placeholders inside `@Query` are not escaped by default like regular parameters and must be handled carefully if any part of the value can be controlled by users.

**Version note:** modern Spring Data LDAP documentation also supports a dynamic `Limit` parameter on some query methods; if used alongside `@Query(countLimit=...)`, the `Limit` parameter may override the annotation's limit. When targeting multiple versions, check the actual dependency API instead of assuming all Spring Data Commons features are present.

## 6. When Conditions Change at Runtime: `LdapQueryBuilder`

If users choose optional filters dynamically, build an `LdapQuery` in code and pass it to **`LdapRepository.findAll(LdapQuery)`** or `LdapTemplate.find(LdapQuery, Entity.class)`.

```java
package example.directory;

import java.util.List;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

@Service
public class SafeDirectorySearch {
    private final DirectoryPersonRepository people;

    public SafeDirectorySearch(DirectoryPersonRepository people) {
        this.people = people;
    }

    public List<DirectoryPerson> findBySurname(String surname) {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .countLimit(50)
            .timeLimit(2000)
            .where("objectClass").is("inetOrgPerson")
            .and("sn").is(surname);

        return people.findAll(query);
    }
}
```

Key distinction: `LdapQueryBuilder` is purpose-built for LDAP, allowing you to set `base`, `searchScope`, `countLimit`, and `timeLimit` **before** calling `where(...)` to construct the filter. You can use `.is(...)`, `.like(...)`, `.isPresent()`, `.not()`, and combine condition groups. The builder escapes values for standard matching conditions, reducing LDAP filter injection risk compared to manual string concatenation.

Example building the logic `(&(objectClass=inetOrgPerson)(|(sn=Nguyen)(sn=Tran)))`:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery q = query()
    .base("ou=people")
    .countLimit(100)
    .where("objectClass").is("inetOrgPerson")
    .and(query().where("sn").is("Nguyen").or("sn").is("Tran"));
```

Do not mix `.filter("...")` and `.where(...)` on the same builder. A raw `.filter(String)` **does not automatically escape** inputs; if you must use a formatted filter, prefer `.filter("(&(uid={0})(mail=*))", uid)` or the `Filter` API with encoded parameters, and test special characters such as `*`, `(`, `)`, `\\`, and NUL. With dynamic search base configuration, **restrict allowed branches** rather than accepting arbitrary DNs from clients.

### Comparison for choosing the API

| Case | Preferred Solution | Reason |
| --- | --- | --- |
| Search by fixed `uid`, `mail`, `sn` | `findByUid`, `findByMail`, `findBySn` | Concise, expressive, reusable |
| Combine 2–3 simple `And`/`Or` conditions | Derived query | No manual filter writing needed |
| Static LDAP filter with grouping/negation and search limits | `@Query` | Explicit control over LDAP filter, base, and thresholds |
| Optional filters or filters varying per request | `LdapQueryBuilder` + `findAll(LdapQuery)` | Compose conditions through a safe API |
| Handling LDAP controls or lower-level operations than Repository | `LdapTemplate` / `LdapClient` | Fine-grained control over search and response |

## 7. Common Errors and Operational Principles

1. **Wrong ID type:** declaring `LdapRepository<DirectoryPerson, Long>` is wrong. Use `LdapRepository<DirectoryPerson>` and `@Id Name dn` from Spring LDAP ODM.
2. **Wrong mapping:** a method named `findBySurname` is only valid if the entity has a Java property `surname`; if the property is `sn`, use `findBySn`. If Java uses `surname` while LDAP uses `sn`, map it with `@Attribute(name="sn")`.
3. **Wrong base DN:** with `ContextSource` base `dc=example,dc=org`, query `base("ou=people")` is a relative branch. Appending the root DN again can search the wrong location.
4. **Misreading empty results:** distinguish no matching entries from wrong search scope, mismatched schema/`objectClass`, insufficient bind permissions, or server-imposed limits. Do not jump to the conclusion that the directory has no users.
5. **Scanning the entire directory:** avoid `findAll()` over large trees or `Containing` with very short strings. Set an appropriate base and count/time limits; verify indexes on `uid`, `mail`, and `sn` per business needs.
6. **Concatenating filters from input:** strings like `"(&(uid=" + input + ")(objectClass=person))"` risk LDAP injection. Use parameter binding / `LdapQueryBuilder` and allowlists for attribute names and base DNs.
7. **Confusing limits with completeness:** a search truncated by `countLimit` or a server size limit does **not** return all matching entries. Surface this truncation in the API/UX.
8. **Forgetting connection security:** use LDAPS or StartTLS per infrastructure configuration, validate certificates, bind with a least-privilege account, and never write passwords or sensitive identifying details into logs.

## 8. Practice Exercise

Suppose the directory `ou=people,dc=example,dc=org` contains three people:

| uid | sn | givenName | mail |
| --- | --- | --- | --- |
| `lan` | `Nguyen` | `Lan` | `lan@example.org` |
| `nam` | `Nguyen` | `Nam` | `nam@example.org` |
| `mai` | `Tran` | `Mai` | *(no `mail` attribute)* |

**Tasks:**

1. Add `findBySn(String sn)` and `findByMailIsNull()` to the Repository; predict the returned `uid` lists.
2. Write `findBySnAndGivenName` to find the `uid=lan` entry; describe the generated LDAP filter portion.
3. Build a query for entries where `mail` is present under `ou=people`, limited to 2 results and a 1-second timeout using `LdapQueryBuilder`.
4. Explain why `countLimit(2)` does not guarantee getting `lan` and `nam` in the exact order shown in the table.
5. Try the input `"Nguyen*)(uid=*)"` in the surname filter; verify that using `.is(input)` does not turn the value into arbitrary filter syntax.

**Answer hints:** `findBySn("Nguyen")` matches `lan` and `nam`; `findByMailIsNull()` matches `mai`; `findBySnAndGivenName("Nguyen", "Lan")` represents `(&(sn=Nguyen)(givenName=Lan))` plus object-class selection conditions. Task 3 uses `.base("ou=people").countLimit(2).timeLimit(1000).where("mail").isPresent()` (along with `objectClass` conditions when needed). Task 4: LDAP searches have no guaranteed stable ordering by default; treat truncation as a **cap**, not an ordering or pagination guarantee.

When testing against a real directory or test fixture, verify **0**, **1**, and **many** results; entries with missing attributes; wrong scopes; Vietnamese diacritics; characters requiring escaping; and results truncated by server limits. Compare returned DNs against the expected branch and do not assert uniqueness based solely on `findBy...`.

## References

- [Spring Data LDAP — Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html): derived keywords, `@Query`, binding, and escaping.
- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): `@EnableLdapRepositories`, ODM, ID types, and paging/sorting limitations.
- [Spring Data LDAP — `LdapRepository` API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/LdapRepository.html): `findAll(LdapQuery)`, `findOne(LdapQuery)`.
- [Spring Data LDAP — `@Query` API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/Query.html): base, scope, countLimit, and timeLimit.
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `LdapQueryBuilder`, filters, search scope, and query limits.
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@Attribute`.
