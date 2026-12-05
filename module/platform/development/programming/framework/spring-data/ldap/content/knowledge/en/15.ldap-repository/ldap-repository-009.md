# Passing `LdapQuery` to `findOne` and `findAll`

Spring Data LDAP provides two repository methods that directly accept an `LdapQuery` object: `findOne(LdapQuery)` and `findAll(LdapQuery)`. This is useful when search criteria are determined at runtime — for example, a user enters a UID, department filters vary by screen, or a service needs to scope a search to a specific directory branch.

`LdapQuery` describes **how to search**: base DN, search scope, LDAP filter, list of attributes to return, count limit, and time limit. The repository uses that query to find entries and then maps results into the ODM entity declared with `@Entry`, `@Id`, and `@Attribute`.

The two methods serve different purposes:

- `findOne(query)` is used when business logic expects **zero or exactly one** entry. The return type is `Optional<T>`; if multiple entries match, Spring Data throws `IncorrectResultSizeDataAccessException`.
- `findAll(query)` is used when business logic accepts **zero, one, or many** entries. The return type is `List<T>`; if nothing matches, an empty list is returned.

This lesson belongs to the **LDAP Repository** chapter of the `SPRING_DATA_LDAP` module. We will create a repository, build queries with `LdapQueryBuilder`, choose base/scope/filter, use both methods, understand cardinality limits, protect filters from LDAP injection, and test against a directory with real data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the role of `LdapQuery` in Spring Data LDAP.
2. Distinguish `LdapRepository` from `CrudRepository` when passing dynamic queries.
3. Declare an ODM entity with DN, objectClass, and mapped attributes.
4. Build an `LdapQuery` using `LdapQueryBuilder.query()`.
5. Choose a search base and `SearchScope` matching the DIT structure.
6. Combine `is`, `like`, `isPresent`, `gte`, `lte`, `and`, and `or` conditions.
7. Use `findOne(LdapQuery)` for queries expecting at most one result.
8. Use `findAll(LdapQuery)` for queries returning a list.
9. Understand behavior when there are no results, multiple results, or the directory returns limit errors.
10. Prevent LDAP injection when conditions include user-supplied data.
11. Use `attributes`, `countLimit`, and `timeLimit` intentionally.
12. Understand why LDAP repositories do not support paging/sorting like relational database repositories.
13. Write integration tests for single result, multiple results, empty results, and unsafe filter inputs.

## 2. What Is `LdapQuery`?

`LdapQuery` is a description of an LDAP query. It does not connect to the server itself and does not hold result entities. The repository accepts the query, executes a Search through Spring LDAP, and uses ODM to map matching entries to the repository's entity type.

A query can describe these components:

| Component | Meaning | Example |
| --- | --- | --- |
| Base DN | Starting point for Search in the DIT | `ou=people` |
| Search scope | Depth of the Search | `ONELEVEL` |
| Filter | Condition entries must match | `(objectClass=inetOrgPerson)` |
| Attributes | Attributes the server should return | `uid`, `cn`, `mail` |
| Count limit | Maximum number of entries the client requests | `100` |
| Time limit | Maximum time for the Search | `2000` milliseconds |

Conceptually:

~~~mermaid
flowchart TD
    A["LdapQueryBuilder"] --> B["LdapQuery"]
    B --> C["LdapRepository.findOne(query)"]
    B --> D["LdapRepository.findAll(query)"]
    C --> E["LDAP Search + ODM mapping"]
    D --> E
    E --> F["Optional<Entity>"]
    E --> G["List<Entity>"]
~~~

A query is an object that can be built in a service from runtime parameters. For instance, the same repository can search by UID, email, full name, or group without writing a new repository method for every combination of conditions.

## 3. Repository Must Extend `LdapRepository`

To accept an `LdapQuery` parameter directly, the interface must extend `org.springframework.data.ldap.repository.LdapRepository`.

~~~java
package com.example.directory.repository;

import org.springframework.data.ldap.repository.LdapRepository;

import com.example.directory.model.DirectoryPerson;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
}
~~~

`LdapRepository<T>` is the LDAP-specific repository and defaults the ID type to `javax.naming.Name`. It provides inherited CRUD methods along with two LDAP-specific overloads:

~~~java
Optional<T> findOne(LdapQuery ldapQuery);

List<T> findAll(LdapQuery ldapQuery);
~~~

If the interface extends only `CrudRepository`, you get standard CRUD operations, but not these two `findOne(LdapQuery)` and `findAll(LdapQuery)` overloads.

### 3.1. Enabling Repository Scanning

Example Java configuration:

~~~java
package com.example.directory.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration
@EnableLdapRepositories(
        basePackages = "com.example.directory.repository"
)
public class DirectoryRepositoryConfiguration {
}
~~~

Spring Data LDAP scans the declared package and creates beans for the repository interfaces. The application must also have `ContextSource` and `LdapTemplate` configured. By default convention, repositories use the `LdapTemplate` bean named `ldapTemplate`; if your application has multiple templates/directories, configure the proper template reference on the repository per your version.

The example assumes connection beans are configured at application startup. Use endpoints, Bind DNs, TLS, and ACLs suited to your environment; never put real passwords in source code.

## 4. The ODM Entity Managed by the Repository

Spring Data LDAP repositories use Spring LDAP's Object-Directory Mapping (ODM). Entities must use annotations in package `org.springframework.ldap.odm.annotations`.

Example directory user entry:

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

Corresponding entity:

~~~java
package com.example.directory.model;

import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(objectClasses = {
        "top",
        "person",
        "organizationalPerson",
        "inetOrgPerson"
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

    public String getCommonName() {
        return commonName;
    }

    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() {
        return surname;
    }

    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
~~~

Key annotations:

- `@Entry` declares the objectClasses the entity represents.
- `@Id` maps the entry's DN to a `javax.naming.Name` field.
- `@Attribute` maps a Java field to an LDAP attribute name.
- `@DnAttribute` can map an RDN component from the DN into a Java field.
- `@Transient` marks a field not mapped by ODM to an LDAP attribute.

**Note on objectClass:** actual entries may carry multiple inherited and structural objectClasses. The objectClasses ODM manages must be declared properly in `@Entry`. If the entity maps attributes belonging to `inetOrgPerson`, declare the related objectClasses as shown above. Never use Spring Data Commons' `@Id` instead of Spring LDAP ODM's `@Id`.

## 5. Creating `LdapQuery` with `LdapQueryBuilder`

Import the builder:

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;
~~~

A simple query finding a user by UID:

~~~java
LdapQuery ldapQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("lan");
~~~

Corresponding logical filter:

~~~text
(&(objectClass=inetOrgPerson)(uid=lan))
~~~

This Search starts at `ou=people` and considers only direct child entries in that OU. QueryBuilder lets you set search parameters first, then declare the filter.

### 5.1. Default Values

| Property | Default / Meaning |
| --- | --- |
| `base` | Empty DN relative to the root configured on `ContextSource`. |
| `searchScope` | `SUBTREE` when using Spring LDAP's default. |
| `countLimit` | `0`, meaning no limit set by the query. |
| `timeLimit` | `0`, meaning no limit set by the query. |
| `attributes` | `null`, meaning request default/all attributes per Search controls. |
| Filter | **Required**. |

If no base is declared, Search can start from `ContextSource`'s root and the default scope may scan the entire subtree. In real applications, always specify base and scope to avoid overly broad queries.

### 5.2. Query Building Order

Set base, scope, attributes, and limits before starting the filter:

~~~java
LdapQuery ldapQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("objectClass", "uid", "cn", "sn", "mail")
        .countLimit(100)
        .timeLimit(2_000)
        .where("objectClass").is("inetOrgPerson")
        .and("sn").is("Nguyen");
~~~

Once you begin declaring the filter with `where` or `filter`, QueryBuilder does not allow going back to alter non-filter Search parameters. Build queries in sequence: **base/scope/projection/limits → filter**.

### 5.3. Base DN and `ContextSource` Base

Suppose `ContextSource` has:

~~~text
base = dc=example,dc=org
~~~

Then `base("ou=people")` in `LdapQuery` is a DN relative to that base. Search starts at:

~~~text
ou=people,dc=example,dc=org
~~~

Do not re-append `dc=example,dc=org` to the query base if `ContextSource` already applies it. Conversely, if ContextSource configures no base, the query must use the full DN matching your actual setup.

`@Entry(base = "ou=people")` is metadata about the root DN for the ODM entity. `LdapQuery.base(...)` defines the search base for a specific query. The two concepts are related yet serve different roles; keep them consistent to avoid searching the wrong branch or building invalid DNs.

## 6. `SearchScope`: `OBJECT`, `ONELEVEL`, and `SUBTREE`

`SearchScope` controls the depth of an LDAP Search:

| Scope | Scope Coverage | Use Case |
| --- | --- | --- |
| `OBJECT` | Only the entry at the base DN itself | Checking a single entry whose DN is already known. |
| `ONELEVEL` | Direct child entries of the base | Listing users directly inside `ou=people`. |
| `SUBTREE` | The base and all descendants | Finding users across nested OUs/departments. |

Illustration:

~~~text
ou=people
├── uid=lan
├── uid=minh
└── ou=engineering
    ├── uid=mai
    └── uid=nam
~~~

- `OBJECT` at `ou=people` inspects only the OU entry.
- `ONELEVEL` at `ou=people` inspects Lan, Minh, and OU engineering.
- `SUBTREE` at `ou=people` inspects Lan, Minh, OU engineering, Mai, and Nam.

### Choosing Scope by Business Need

If finding users directly inside the people OU, `ONELEVEL` is typically clearer than `SUBTREE`. If your organization nests multiple OUs and you need users underneath, use `SUBTREE` with a sufficiently narrow filter.

Do not pick `SUBTREE` merely because it "finds data easily". Overly broad searches can:
- Increase directory load.
- Return entries from unrelated branches.
- Expose data beyond application permissions.
- Hit size limits or time limits sooner.

## 7. Using `findOne(LdapQuery)`

`findOne` is suitable when the filter is expected to match at most one entry, such as a UID guaranteed by administration to be unique within the search scope.

~~~java
import java.util.Optional;

public Optional<DirectoryPerson> findByUid(String uid) {
    LdapQuery ldapQuery = query()
            .base("ou=people")
            .searchScope(SearchScope.ONELEVEL)
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

    return personRepository.findOne(ldapQuery);
}
~~~

Consuming the result:

~~~java
Optional<DirectoryPerson> person = findByUid("lan");

if (person.isPresent()) {
    System.out.println(person.get().getCommonName());
} else {
    System.out.println("User not found");
}
~~~

Or using `Optional` helpers:

~~~java
DirectoryPerson person = findByUid("lan")
        .orElseThrow(() ->
                new PersonNotFoundException("Person not found"));
~~~

### 7.1. Three Cases of `findOne`

| Matching Entries | Result |
| ---: | --- |
| 0 | `Optional.empty()` per the repository Optional contract. |
| 1 | `Optional.of(entity)`. |
| More than 1 | `IncorrectResultSizeDataAccessException`. |

`findOne` does not mean "grab any first entry". It expresses an expectation of at most one result. If data has multiple matching entries, that signals an overly broad filter or data violating business uniqueness assumptions.

### 7.2. Why You Should Not Use `countLimit(1)` to Fake `findOne`

Example unsuitable when uniqueness must be checked:

~~~java
LdapQuery queryWithLimit = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .countLimit(1)
        .where("mail").is(email);
~~~

If multiple entries share the same email, the count limit may cap returned entries before the application detects multiple matches. You might then miss the cardinality error and silently receive one entry.

Build selective filters and enforce uniqueness via schema/policy or data governance rather than relying on result limits to mask duplicates.

### 7.3. Searching by Potentially Non-Unique Attributes

For example, `cn` (common name) is usually not unique. A directory may have several people named "Nguyen Van An". Query:

~~~java
LdapQuery queryByCommonName = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson")
        .and("cn").is("Nguyen Van An");
~~~

If business logic wants to display everyone sharing that name, use `findAll`. If business logic wants one specific person, include a unique identifier such as UID or a uniquely managed employee ID.

## 8. Using `findAll(LdapQuery)`

`findAll` fits queries that may return multiple entries:

~~~java
public List<DirectoryPerson> findBySurname(String surname) {
    LdapQuery ldapQuery = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .where("objectClass").is("inetOrgPerson")
            .and("sn").is(surname);

    return personRepository.findAll(ldapQuery);
}
~~~

If no entries match, the method returns an empty list. Handling it:

~~~java
List<DirectoryPerson> people = findBySurname("Nguyen");

if (people.isEmpty()) {
    System.out.println("No results");
} else {
    people.forEach(person ->
            System.out.println(person.getUid()));
}
~~~

### 8.1. When to Use `findAll` Instead of `findOne`?

| Need | Method |
| --- | --- |
| Look up one person by unique UID | `findOne` |
| Find everyone with the same surname | `findAll` |
| Find all users in child OUs of a department | `findAll` |
| Check whether an email is shared by multiple entries | `findAll` or `findOne` with duplicate handling |
| Find all groups containing a member DN | `findAll` |
| Ensure only one entry satisfies the condition | `findOne` |

### 8.2. Result Ordering

LDAP Search does not automatically guarantee result ordering by name, UID, or creation time. `findAll` returns a `List`, but you must not assume the first element is the newest or highest-priority user.

Do not write:

~~~java
DirectoryPerson first = repository.findAll(query).get(0);
~~~

and treat the first element as the right answer when the filter can match multiple entries. If business logic requires a single entry, use `findOne` with a unique condition. If sorting is required, LDAP repositories do not offer SQL-style sorting; choose an appropriate mechanism at the query/server layer and verify directory support.

## 9. Combining Filter Conditions

`LdapQueryBuilder` supports common filter conditions.

| Syntax | LDAP Filter | Meaning |
| --- | --- | --- |
| `where("uid").is("lan")` | `(uid=lan)` | Equality comparison. |
| `where("cn").like("Lan*")` | `(cn=Lan*)` | Wildcard match. |
| `where("mail").isPresent()` | `(mail=*)` | Attribute presence. |
| `where("sn").not().is("Nguyen")` | `(!(sn=Nguyen))` | Negate condition. |
| `where("employeeNumber").gte("1000")` | `(employeeNumber>=1000)` | Greater-than-or-equal per matching rule. |
| `where("employeeNumber").lte("1999")` | `(employeeNumber<=1999)` | Less-than-or-equal per matching rule. |

### 9.1. Combining with AND

~~~java
LdapQuery query = query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .where("objectClass").is("inetOrgPerson")
        .and("departmentNumber").is("ENG")
        .and("employeeType").is("Employee");
~~~

Logical filter:

~~~text
(&(objectClass=inetOrgPerson)
  (departmentNumber=ENG)
  (employeeType=Employee))
~~~

### 9.2. Combining with OR

~~~java
LdapQuery query = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson")
        .and(query()
                .where("uid").is("lan")
                .or("uid").is("minh"));
~~~

Equivalent logical filter:

~~~text
(&(objectClass=inetOrgPerson)
  (|(uid=lan)(uid=minh)))
~~~

### 9.3. Prefix or Wildcard Search

~~~java
LdapQuery query = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson")
        .and("cn").like("Nguyen*");
~~~

`like` allows using the `*` wildcard. If the search value comes from user input and business logic only intends exact matching, use `is`. Only use `like` when the application intentionally provides pattern search.

### 9.4. Checking Attribute Presence

~~~java
LdapQuery query = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson")
        .and("mail").isPresent();
~~~

This filter is useful when finding entries that have an email attribute. Attribute presence does not guarantee a valid or unique value; business validation must still be performed separately.

### 9.5. Note on `gte`/`lte`

`gte` and `lte` produce LDAP `>=` and `<=` filters. Comparison semantics depend on the attribute's syntax and matching rule on the server. If an attribute is stored as a string, do not assume the directory compares numerically like Java:

~~~text
"100" and "20"
~~~

These may be compared lexicographically rather than as integers unless the schema defines an appropriate numeric matching rule. Verify schema and matching rules before using range conditions on numbers, dates, or versions.

## 10. Safe Filters and Preventing LDAP Injection

Queries often receive data from HTTP requests, messages, or forms. Values such as UID, email, or username must be inserted into filters safely.

### 10.1. Using `where().is()` with Dynamic Values

~~~java
public List<DirectoryPerson> searchByName(String name) {
    LdapQuery ldapQuery = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .where("objectClass").is("inetOrgPerson")
            .and("cn").is(name);

    return personRepository.findAll(ldapQuery);
}
~~~

`where("cn").is(name)` builds the filter condition via the builder; the value is encoded to protect the filter. The attribute name `cn` must be defined by the application, never taken arbitrarily from the client.

### 10.2. Never Concatenate Input into a Filter

Do not write:

~~~java
String filter = "(uid=" + uidFromRequest + ")";

LdapQuery ldapQuery = query()
        .base("ou=people")
        .filter(filter);
~~~

If a user supplies a value containing filter control characters like `*`, `(`, `)`, or `\`, the filter's meaning can be altered unexpectedly. That is an LDAP injection vulnerability.

### 10.3. Using Parameterized Filter Formats

When a filter string is needed, QueryBuilder's parameterized overload encodes values:

~~~java
LdapQuery ldapQuery = query()
        .base("ou=people")
        .filter("(&(objectClass=inetOrgPerson)(uid={0}))", uidFromRequest);
~~~

`MessageFormat`-style placeholders use `{0}`, `{1}`. Parameter values are encoded with `LdapEncoder.filterEncode` before being substituted into the filter.

### 10.4. Hardcoded Filters Only for Trusted Content

The overload:

~~~java
query().filter("(objectClass=inetOrgPerson)");
~~~

uses a literal filter and does not auto-escape or validate its content. It fits static filters controlled by the developer. Never concatenate user input into this overload.

### 10.5. Filter Escaping Differs from DN Escaping

The two encodings solve different contexts:

| Data | Purpose | Relevant API |
| --- | --- | --- |
| Value inside an LDAP search filter | Prevents values from altering filter syntax | `LdapEncoder.filterEncode` |
| RDN value inside a DN | Properly represents a DN naming component | `LdapNameBuilder` or appropriate DN encoder |

Never substitute DN escaping for filter escaping or vice versa. When querying a `member` attribute whose value is a DN, that DN value must still be filter-encoded when placed into a filter.

## 11. Selecting Attributes to Return

`LdapQueryBuilder.attributes(...)` specifies the LDAP attributes the server should return:

~~~java
LdapQuery query = query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .attributes("objectClass", "uid", "cn", "sn", "mail")
        .where("objectClass").is("inetOrgPerson");
~~~

Projection reduces network transfer when directories store many or large attributes.

### 11.1. ODM Entities Need Enough Attributes for Mapping

If an entity defines:

- `uid`
- `cn`
- `sn`
- `mail`

but the query requests only `uid` and `cn`, the remaining fields may not be populated on the returned entity. The DN in `@Id` comes from the entry context, while `@Attribute` fields depend on returned attributes.

For repositories returning full entities:
- Request every attribute callers need.
- Include attributes ODM needs to identify/map the entry, such as `objectClass` when appropriate.
- Never pass a partially projected entity into an update service and save it back as if it were a complete entity.
- Use DTOs/projections at the application layer when displaying only a subset of fields.

### 11.2. Do Not Return All Sensitive Attributes

Directories may contain:
- Authentication attributes.
- HR records.
- Binary/certificate data.
- Internal administrative attributes.

Request only necessary attributes. Bind DN Search/Read permissions and API authorization must restrict data exposed to callers. Projection does not replace ACLs.

## 12. Count Limit and Time Limit

QueryBuilder provides two commonly used limits:

~~~java
LdapQuery query = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .countLimit(100)
        .timeLimit(2_000)
        .where("objectClass").is("inetOrgPerson")
        .and("departmentNumber").is("ENG");
~~~

- `countLimit(100)` requests at most 100 entries.
- `timeLimit(2_000)` sets a maximum Search time of 2,000 milliseconds in JNDI Search controls.

### 12.1. Count Limit Is Not Paging

`countLimit` caps entries returned for a single Search. It does not create page numbers, cursors, or an automatic next-page mechanism.

If the directory has 5,000 matching entries and the query limits to 100, the application only requests up to 100 entries. Never display results as if all 5,000 entries were retrieved.

### 12.2. The Server May Enforce Stricter Limits

The LDAP server may enforce search limits by bind identity, base, filter, or administrative configuration. Thus, a query's count limit does not guarantee the client always receives the requested number of entries.

Errors/symptoms to recognize:
- Size limit exceeded.
- Time limit exceeded.
- Partial result/referral.
- Communication failure.
- ACLs hiding certain entries/attributes.

If business logic requires complete results, configure strict limit handling and test against a real server. Some `LdapTemplate` configurations can ignore `SizeLimitExceededException` and return partial results; never treat a partial list as complete data.

### 12.3. Time Limit Does Not Replace Network Timeouts

`timeLimit` bounds the LDAP Search operation. It does not replace the JNDI provider's connect timeout or read timeout. Applications still need connection and socket read timeouts to handle network faults.

## 13. Paging and Sorting in Spring Data LDAP Repositories

Unlike SQL repositories, Spring Data LDAP repositories **do not support paging and sorting** via `Pageable`, `Page<T>`, or `Sort` like typical relational repositories.

The reason stems from LDAP Search semantics and capabilities; paging/sorting requires dedicated controls that this repository abstraction does not expose.

This means:
- `findAll(LdapQuery)` returns a `List<T>`.
- There is no `Pageable` parameter to request page 2.
- There is no `Sort` to sort by surname.
- `countLimit` only caps entries for a single query; it is not pagination.

When handling large directories:
1. Narrow the base DN and scope.
2. Use selective filters.
3. Request only required attributes.
4. Set reasonable count/time limits.
5. If paged results are needed, use lower-level Spring LDAP APIs with the proper control after checking server support for RFC 2696.
6. If sorting is needed, verify server sort control support and build a dedicated adapter.

Never load an entire directory into a List just to paginate in memory if the directory holds hundreds of thousands of entries.

## 14. Comparing Repository `findOne` with `LdapTemplate.findOne`

The method names look similar, yet their API contracts differ.

| API | Return Type | When No Results | When Multiple Results |
| --- | --- | --- | --- |
| `LdapRepository.findOne(LdapQuery)` | `Optional<T>` | Empty Optional | `IncorrectResultSizeDataAccessException` |
| `LdapRepository.findAll(LdapQuery)` | `List<T>` | Empty List | Returns all entries matching the query |
| `LdapTemplate.findOne(LdapQuery, Class<T>)` | `T` | `EmptyResultDataAccessException` | `IncorrectResultSizeDataAccessException` |
| `LdapTemplate.find(LdapQuery, Class<T>)` | `List<T>` | Empty List | Returns a list |

Do not migrate code from `LdapTemplate.findOne` to repository `findOne` while keeping `catch (EmptyResultDataAccessException)` without checking the new contract. The repository method returns `Optional<T>`, which should be handled via `isPresent`, `orElse`, or `orElseThrow`.

## 15. Organizing Queries in a Service

Do not place raw query builders directly in controllers. Create a service responsible for accepting business parameters, validating inputs, and building queries with fixed base/scope.

~~~java
package com.example.directory.service;

import java.util.List;
import java.util.Optional;

import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import com.example.directory.model.DirectoryPerson;
import com.example.directory.repository.DirectoryPersonRepository;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class PersonSearchService {

    private final DirectoryPersonRepository repository;

    public PersonSearchService(DirectoryPersonRepository repository) {
        this.repository = repository;
    }

    public Optional<DirectoryPerson> findByUid(String uid) {
        validateUid(uid);

        LdapQuery ldapQuery = query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return repository.findOne(ldapQuery);
    }

    public List<DirectoryPerson> findBySurname(String surname) {
        if (surname == null || surname.isBlank()) {
            throw new IllegalArgumentException("Surname is required");
        }

        LdapQuery ldapQuery = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .where("objectClass").is("inetOrgPerson")
                .and("sn").is(surname);

        return repository.findAll(ldapQuery);
    }

    public List<DirectoryPerson> searchByNamePrefix(String prefix) {
        if (prefix == null || prefix.isBlank()) {
            throw new IllegalArgumentException("Prefix is required");
        }

        LdapQuery ldapQuery = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .where("objectClass").is("inetOrgPerson")
                .and("cn").like(prefix + "*");

        return repository.findAll(ldapQuery);
    }

    private static void validateUid(String uid) {
        if (uid == null
                || !uid.matches("[a-z][a-z0-9._-]{2,31}")) {
            throw new IllegalArgumentException("Invalid UID");
        }
    }
}
~~~

The service enforces these rules:
- Base DN is controlled by the application.
- Scope is chosen per directory structure.
- Attribute names are controlled by code.
- Filter values go through the builder.
- UID is validated against the system's naming rules.
- Single vs. list results are expressed with distinct return types.

`validateUid` is business validation for the example, not a substitute for LDAP filter encoding. Values are still encoded by the builder in the filter.

## 16. Querying Groups by Member DN

Another use case is finding groups containing a given user DN. With an OpenLDAP schema using `groupOfNames`, the `member` attribute typically holds user DNs.

~~~java
public List<DirectoryGroup> findGroupsContaining(Name userDn) {
    LdapQuery ldapQuery = query()
            .base("ou=groups")
            .searchScope(SearchScope.SUBTREE)
            .where("objectClass").is("groupOfNames")
            .and("member").is(userDn.toString());

    return groupRepository.findAll(ldapQuery);
}
~~~

Example entity:

~~~java
@Entry(objectClasses = {"top", "groupOfNames"})
public class DirectoryGroup {

    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String name;

    @Attribute(name = "member")
    private Set<Name> members;

    // Getters/setters omitted.
}
~~~

Points to remember:
- A DN is the value of the `member` attribute, yet the entire value must still be properly encoded in the LDAP filter.
- `groupOfNames` and `member` are schema-specific; Active Directory commonly uses `objectClass=group` with attribute `member`.
- Finding direct membership differs from computing nested/transitive group membership.
- ACLs may allow finding groups while denying read access to the full member list.
- Never return sensitive group lists to callers lacking authorization.

## 17. Errors and Incomplete Result Cases

A query does not always terminate with a valid list. Distinguish empty business results from directory access errors.

| Situation | Symptom | Resolution |
| --- | --- | --- |
| No entry matches filter | Empty Optional or empty List | Handle as not-found per business logic. |
| Filter too broad, multiple matches for `findOne` | `IncorrectResultSizeDataAccessException` | Narrow filter or switch to `findAll`. |
| Wrong/non-existent search base | Possible `NameNotFound` or template/provider-dependent behavior | Check base DN and `ignore-name-not-found` settings. |
| Invalid filter syntax | `InvalidSearchFilterException` or matching Spring LDAP exception | Fix filter and test schema. |
| Search exceeds time limit | `TimeLimitExceededException` or matching error | Optimize base/filter and inspect server. |
| Search exceeds size limit | `SizeLimitExceededException` or partial results per config | Never treat partial results as complete. |
| Referral / partial result | `PartialResultException` or referral error | Verify topology and referral policy. |
| Insufficient read permissions | Missing entries/attributes or access denied | Check Bind identity and ACLs. |
| Directory unreachable | `CommunicationException`/`ServiceUnavailableException` | Handle infrastructure error; never treat as empty. |

Do not write:

~~~java
try {
    return repository.findAll(query);
} catch (Exception ex) {
    return List.of();
}
~~~

This turns network, ACL, schema, or partial-result errors into "no users found". Upstream systems cannot distinguish genuinely empty data from a directory failing to return data.

## 18. Testing `findOne` and `findAll`

Use an isolated test LDAP server or disposable container. Fixtures should contain:
- One entry with a unique UID.
- Multiple entries sharing a surname.
- One entry inside a child OU.
- Two entries sharing an email or another non-unique attribute to test cardinality.
- One group containing member DNs.

### 18.1. Testing `findOne` Returning Exactly One Entry

~~~java
@SpringBootTest
class DirectoryPersonRepositoryTest {

    @Autowired
    DirectoryPersonRepository repository;

    @Test
    void findOneReturnsPersonByUid() {
        LdapQuery query = query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is("lan");

        Optional<DirectoryPerson> result = repository.findOne(query);

        assertTrue(result.isPresent());
        assertEquals("lan", result.get().getUid());
    }
}
~~~

Fixtures must be loaded before the test and reside under the exact base DN used by the query.

### 18.2. Testing No Results

~~~java
@Test
void findOneReturnsEmptyWhenNoEntryMatches() {
    LdapQuery query = query()
            .base("ou=people")
            .searchScope(SearchScope.ONELEVEL)
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is("uid-does-not-exist");

    assertTrue(repository.findOne(query).isEmpty());
}
~~~

### 18.3. Testing Multiple Matches for `findOne`

Prepare two distinct entries sharing the same email within the Search scope. Never assume default schemas always enforce unique emails.

~~~java
@Test
void findOneRejectsMultipleMatchingEntries() {
    LdapQuery query = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .where("objectClass").is("inetOrgPerson")
            .and("mail").is("shared@example.org");

    assertThrows(
            IncorrectResultSizeDataAccessException.class,
            () -> repository.findOne(query)
    );
}
~~~

This test verifies that a filter matching multiple entries does not arbitrarily pick one. If a directory schema/overlay enforces uniqueness on email, seed test fixtures compatible with server policy or test another attribute that can repeat.

### 18.4. Testing `findAll`

~~~java
@Test
void findAllReturnsAllMatchingPeople() {
    LdapQuery query = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .where("objectClass").is("inetOrgPerson")
            .and("sn").is("Nguyen");

    List<DirectoryPerson> result = repository.findAll(query);

    assertEquals(2, result.size());
    assertTrue(result.stream()
            .allMatch(person -> "Nguyen".equals(person.getSurname())));
}
~~~

Do not assert list order if the query has no guaranteed sorting mechanism. Comparing sets of UIDs or identifying attributes is more appropriate.

### 18.5. Testing Filter Injection Protection

~~~java
@Test
void userInputIsTreatedAsFilterValue() {
    String suspiciousValue = "*)(objectClass=*)";

    LdapQuery query = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .where("uid").is(suspiciousValue);

    List<DirectoryPerson> result = repository.findAll(query);

    // Expects the filter to compare UID against the exact encoded literal,
    // not expand into another OR/AND filter.
    assertTrue(result.isEmpty());
}
~~~

Run this test with fixtures that do not contain that literal UID. Do not test only output; verify the encoded filter in a separate unit test if your project needs to validate exact filter representation.

### 18.6. Minimum Test Matrix

| Test Case | Expected Behavior |
| --- | --- |
| UID matches one entry | `findOne` returns populated Optional. |
| UID does not exist | `findOne` returns empty Optional. |
| Email matches multiple entries | `findOne` throws `IncorrectResultSizeDataAccessException`. |
| Surname matches multiple entries | `findAll` returns all matching entries. |
| Filter matches nothing | `findAll` returns empty list. |
| `ONELEVEL` scope | Excludes entries nested inside child OUs. |
| `SUBTREE` scope | Includes matching entries in child OUs. |
| Fixed base DN | Never searches outside allowed branch. |
| Attribute projection | Entity contains only requested/mapped fields. |
| Count limit | Results do not exceed client-requested limit. |
| Time limit | Search is bounded by Search controls time limit. |
| User input contains filter chars | Cannot alter filter structure. |
| Reader lacks ACL | Permission/error detected, not converted into fake empty list. |
| Directory unavailable | Reports infrastructure error, not treated as zero results. |
| Server returns partial result | Results are not reported as complete. |

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Repository extends only `CrudRepository` yet calls `findOne(LdapQuery)` | Lacks LDAP-specific overloads | Extend `LdapRepository<T>`. |
| Entity lacks `@Entry` or ODM `@Id` | ODM cannot map entries properly | Use annotations from `org.springframework.ldap.odm.annotations`. |
| Using Spring Data Commons `@Id` | Spring LDAP mapper misses expected metadata | Use Spring LDAP ODM `@Id`. |
| Omitting base DN | Search may span broadly from `ContextSource` root | Set base explicitly per use case. |
| Using `SUBTREE` for every query | Deep, unnecessarily expensive searches | Choose `OBJECT`/`ONELEVEL`/`SUBTREE` appropriately. |
| Using `findOne` for non-unique attribute | `IncorrectResultSizeDataAccessException` | Narrow filter or use `findAll`. |
| Using `countLimit(1)` to hide duplicates | Fails to catch multiple matching entries | Enforce uniqueness and never truncate when checking cardinality. |
| Assuming `findAll` auto-paginates | Loads entire List, risking memory issues | Use narrow base/filter or proper paging APIs. |
| Assuming results are ordered | Picks wrong first element | Never rely on order without a sort control. |
| Concatenating user input into filters | LDAP injection | Use `where/is` or parameterized filters. |
| Passing dynamic strings to `filter(String)` | Not auto-encoded | Use only trusted literals or parameterized overloads. |
| Accepting attribute names from HTTP into `where` | Can allow altering query structure | Allowlist attribute names. |
| Using `like` when wanting exact match | Wildcards can broaden matches | Use `is`. |
| Updating with a partially projected entity | Entity lacks complete data | Request all fields or use a DTO. |
| Treating size/time limits as paging | Truncated data with no next page | Use lower-level LDAP paging controls if needed. |
| Catching all exceptions and returning empty List | Masks ACL/network/partial-result errors | Handle each error category semantically. |
| Assuming UID/mail are always unique on every LDAP | Duplicate data breaks `findOne` | Check schema/policies and test on real servers. |

## 20. Checklist Before Using `LdapQuery` in a Service

| Question | Passing Criterion |
| --- | --- |
| Repository interface | Extends `LdapRepository<T>`. |
| ODM entity | Has `@Entry`, `@Id`, and required attribute mappings. |
| ID | `@Id` field has type `javax.naming.Name`. |
| Base DN | Explicitly specifies the target directory branch. |
| Search scope | Matches DIT structure and business requirements. |
| Filter | Includes `objectClass` condition and needed business criteria. |
| User input | Values encoded; attribute names allowlisted. |
| `findOne` | Filter matches at most one entry; duplicates handled. |
| `findAll` | Caller handles multi-entry lists and result sizes. |
| Attributes | Includes all fields needed for mapping/display; avoids returning excess sensitive data. |
| Count/time limit | Reasonable limits set; partial results handled properly. |
| Paging/sorting | Never assume repository supports `Pageable`/`Sort`. |
| ACLs | Bind DN has appropriate Search/Read permissions. |
| Testing | Covers zero/one/multiple, scope, injection, and server errors. |

## 21. Hands-On Exercises

**Exercise 1 — First Repository.** Create `DirectoryPerson` with `@Entry`, `@Id Name`, and fields `uid`, `cn`, `sn`, `mail`. Create `DirectoryPersonRepository extends LdapRepository<DirectoryPerson>` and enable `@EnableLdapRepositories`.

**Exercise 2 — Finding One Person.** Write a query with base `ou=people`, scope `ONELEVEL`, filter `objectClass=inetOrgPerson` and `uid=lan`. Call `findOne`, handling both empty and populated Optionals.

**Exercise 3 — Finding Multiple People.** Write a query searching by `sn` and call `findAll`. Seed at least three entries sharing a surname and verify the list contains all of them.

**Exercise 4 — Cardinality.** Create two entries sharing the same `mail` under two child OUs. Call `findOne` with the mail filter and verify `IncorrectResultSizeDataAccessException`. Then switch to `findAll`.

**Exercise 5 — Search Scope.** Create one user directly under `ou=people` and one under `ou=engineering,ou=people`. Compare `ONELEVEL` vs. `SUBTREE` results.

**Exercise 6 — OR Filter.** Find users with UID `lan` or `minh`. Write an OR-structured filter and inspect the generated LDAP filter.

**Exercise 7 — Filter Injection.** Test an input containing `*)(objectClass=*)`. Compare `where("uid").is(value)` against raw string concatenation. Prove the input cannot expand the filter.

**Exercise 8 — Projection.** Request only `uid`, `cn`, and `mail`. Observe other entity fields and explain why projection is unsuitable when code needs the complete entity.

**Exercise 9 — Limits.** Set `countLimit(2)` and `timeLimit(1000)`. Verify behavior when many entries match or the directory responds slowly; do not treat either limit as pagination.

**Exercise 10 — Different Directories.** Run equivalent queries against OpenLDAP and Active Directory. Compare `objectClass`, username attributes, base DNs, ACLs, and supported filters.

## 22. Self-Assessment Questions

1. Which components of an LDAP Search does `LdapQuery` describe?
2. Why must a repository extend `LdapRepository<T>` to accept `LdapQuery`?
3. What is the default ID type of `LdapRepository`?
4. Why must the entity have Spring LDAP ODM's `@Entry` and `@Id`?
5. Does `LdapQueryBuilder.query()` require a filter?
6. How does a query's base DN relate to `ContextSource.base`?
7. How do `OBJECT`, `ONELEVEL`, and `SUBTREE` differ?
8. When should `findOne` be used?
9. How does `findOne` handle 0, 1, and multiple results?
10. Why can `countLimit(1)` mask duplicate data?
11. What does `findAll` return when no entry matches?
12. Why should you not rely on List order without a sort control?
13. How does `where("uid").is(value)` protect the filter?
14. Why is `filter(String)` unsuitable for user input?
15. How does the `filter(String, Object...)` overload encode parameters?
16. How does `like` differ from `is`?
17. How does `attributes` affect entity mapping?
18. How does `countLimit` differ from pagination?
19. Why do Spring Data LDAP repositories not support `Pageable`/`Sort`?
20. Why should you never catch every exception and return an empty List?
21. Do LDAP schemas always guarantee UID or mail uniqueness?
22. How does `LdapTemplate.findOne` differ from `LdapRepository.findOne`?
23. When can Search results be partial?
24. Which scenarios should be tested before using dynamic queries in production?

**Remember:** `LdapQuery` describes the base, scope, filter, attributes, and limits of an LDAP Search. `LdapRepository.findOne(query)` is for queries expecting at most one result and catches multiple-match cases; `findAll(query)` returns a list. Always scope base/search depth, use the filter builder to encode values, never treat count limits as paging or duplicate suppression, and always distinguish empty results from directory/partial-result errors.

### References

- [Spring Data LDAP — LdapRepository API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/LdapRepository.html): signatures of `findOne(LdapQuery)` and `findAll(LdapQuery)`, return types, and multiple-result errors.
- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): `@EnableLdapRepositories`, `ContextSource`, `LdapTemplate`, and ODM requirements.
- [Spring LDAP — LdapQueryBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html): base, scope, filter, attributes, count/time limits, and encoding rules.
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): filter criteria, AND/OR, wildcards, and hardcoded filters.
- [Spring LDAP — SearchScope API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/SearchScope.html): `OBJECT`, `ONELEVEL`, and `SUBTREE`.
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@Attribute`, `@DnAttribute`, and objectClass mapping.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): Search controls and handling size limits/partial results.
- [Spring LDAP — LdapEncoder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapEncoder.html): value encoding for LDAP filters and DNs.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): SearchRequest, SearchResultEntry, scope, sizeLimit, and timeLimit.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html): syntax and escaping of LDAP search filters.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html): DN, entry, attribute, and objectClass schemas.
