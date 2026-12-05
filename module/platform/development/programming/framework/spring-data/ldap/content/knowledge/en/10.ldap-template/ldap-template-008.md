# Comparing Single-Result and Multi-Result Methods

> **Chapter:** LdapTemplate  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directory services via Spring Data LDAP repositories and Spring LDAP `LdapTemplate`, mapping hierarchical entries to Java; understanding DNs, `objectClass`, schemas, repository/`LdapTemplate` queries, CRUD, safe filters, connection security, and directory testing.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **`lookup` by DN**, **`searchForObject`**, and **`search`** by LDAP filter.
2. Choose the right method when business logic expects **exactly one entry**, **at most one entry**, or **many entries**.
3. Understand the cardinality contract of `searchForObject(LdapQuery, ContextMapper)`: requires exactly one result and throws an error when zero or more than one match.
4. Understand that `search(LdapQuery, mapper)` returns `List<T>`, including when empty; never pick the first element blindly to hide duplicate data.
5. Use `LdapQueryBuilder` to specify base, scope, filter, and attribute list; prevent LDAP filter injection.
6. Distinguish "not found" from ACL, timeout, referral, size-limit, and mapping errors.
7. Design queries with explicit cardinality, verify uniqueness, and avoid race conditions when using read results to drive writes.
8. Write integration tests for 0, 1, and multiple results against a test directory.

## 1. Why Distinguish Single-Result and Multi-Result Queries?

Suppose an employee management application needs to find the person with `uid=linh` in the `ou=people` branch. Three outcomes exist:

- Zero entries match: the UID does not exist within the search scope.
- Exactly one entry matches: one profile can be returned.
- Two or more entries match: the data or query scope violates the assumption that "one UID belongs to one person".

A method returning a single object does not automatically mean "pick any one match". You must define the contract:

- **Exactly one:** strictly one entry is required; 0 or more than 1 is an error.
- **Zero or one:** 0 is valid; 1 returns a result; more than 1 indicates ambiguous data.
- **Zero or many:** 0 returns an empty list; 1 or more returns a populated list.

```mermaid
flowchart TD
    A["LDAP query"] --> B{"Matching entries"}
    B -->|"0"| C["Not found"]
    B -->|"1"| D["One entry"]
    B -->|"2 or more"| E["Multiple entries / ambiguous"]
    C --> F["Exactly one: error"]
    C --> G["Zero or one: Optional.empty"]
    C --> H["Zero or many: empty List"]
    D --> I["All three contracts can accept"]
    E --> J["Exactly one: error"]
    E --> K["Zero or one: data error"]
    E --> L["Zero or many: List with multiple items"]
```

Spring LDAP offers multiple APIs because different business flows have different cardinality expectations. Choosing the right API surfaces duplicate data rather than silently hiding bugs.

## 2. Three Easily Confused Operations

### 2.1. `lookup(Name dn, mapper)` — Reading One Entry by Known DN

When you already have the exact Distinguished Name (DN), `lookup` reads the entry directly by name:

```java
Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "linh")
        .build();

PersonSummary person = ldapTemplate.lookup(
    dn,
    (AttributesMapper<PersonSummary>) attrs ->
        new PersonSummary(
            (String) attrs.get("uid").get(),
            (String) attrs.get("cn").get()
        )
);
```

This operation **reads one entry at a specific DN**, not a filter-based search over a subtree.

- The relative DN must align with `ContextSource.base`.
- If the DN does not exist, JNDI/Spring LDAP typically throws `NameNotFoundException`; this is not an `Optional.empty()` contract.
- If ACLs disallow reading, a permission error may occur instead of an empty result.
- If you only know `uid` without knowing the full OU/RDN, `lookup` does not have enough information to determine the DN.

For instance, with `spring.ldap.base=dc=example,dc=org`, the full DN in the directory is `uid=linh,ou=people,dc=example,dc=org`, while the relative DN passed to the template is typically `uid=linh,ou=people`.

### 2.2. `searchForObject(LdapQuery, ContextMapper<T>)` — Requiring Exactly One Result

Use this when the query is a search by base/filter but business logic asserts there must be **exactly one entry**:

```java
PersonSummary person = ldapTemplate.searchForObject(
    query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("linh"),
    personContextMapper
);
```

Current Spring LDAP contract:

- Exactly one entry: returns the object produced by the mapper.
- Zero entries: throws `IncorrectResultSizeDataAccessException`.
- More than one entry: also throws `IncorrectResultSizeDataAccessException`.

Thus, `searchForObject` **does not return null when not found** under the current documented contract. Handle exceptions according to the API contract and version your project uses.

### 2.3. `search(LdapQuery, mapper)` — Returning All Results

Use this when business logic accepts 0, 1, or many entries:

```java
List<PersonSummary> people = ldapTemplate.search(
    query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("sn").is("Nguyen"),
    personAttributesMapper
);
```

The result is `List<PersonSummary>`:

- Zero entries: empty list.
- One entry: single-element list.
- Multiple entries: list containing all matches returned by the server within query limits.

`search` is the natural choice for directories, department rosters, group members, or any filter that may match multiple people.

### Quick Comparison

| API | Input | Cardinality | When No Results | When Multiple Results |
| --- | --- | --- | --- | --- |
| `lookup(Name, mapper)` | Specific DN | One entry at DN | Typically `NameNotFoundException` | Not applicable to a single DN |
| `searchForObject(LdapQuery, ContextMapper)` | Base + scope + filter | **Exactly one** | `IncorrectResultSizeDataAccessException` | `IncorrectResultSizeDataAccessException` |
| `search(LdapQuery, ContextMapper)` | Base + scope + filter | Zero or many | Empty `List` | `List` with multiple elements |
| `search(LdapQuery, AttributesMapper)` | Base + scope + filter | Zero or many | Empty `List` | `List` with multiple elements |
| `findOne(LdapQuery, Class)` ODM | Query + entity class | **Exactly one** | `EmptyResultDataAccessException` | `IncorrectResultSizeDataAccessException` |
| `find(LdapQuery, Class)` ODM | Query + entity class | Zero or many | Empty `List` | `List` with multiple entities |

Both `lookup` and `searchForObject` return a single object, yet they **do not mean the same thing**: one reads by known DN, while the other executes a search and requires exactly one match.

API references: [Spring LDAP — LdapOperations](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html), [Spring LDAP — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html).

## 3. Building an Entity and Mapper for the Examples

Suppose the test directory has base `dc=example,dc=org` and entries:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org

dn: uid=mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Mai Tran
sn: Tran
mail: mai@example.org

dn: uid=nam,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: nam
cn: Nam Nguyen
sn: Nguyen
mail: nam@example.org
```

`inetOrgPerson` inherits from `person` and `organizationalPerson`. Per the standard schema, `cn` and `sn` are required attributes of `person`. The entries above have distinct UIDs within the sample branch.

Application DTO:

```java
package com.example.directory.api;

public record PersonSummary(
    String uid,
    String commonName,
    String surname,
    String email
) {}
```

### Mapper Using `AttributesMapper`

`AttributesMapper` receives an entry's `Attributes`:

```java
import javax.naming.NamingException;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;

public final class PersonAttributesMapper
        implements AttributesMapper<PersonSummary> {

    @Override
    public PersonSummary mapFromAttributes(Attributes attrs)
            throws NamingException {

        return new PersonSummary(
            value(attrs, "uid"),
            value(attrs, "cn"),
            value(attrs, "sn"),
            value(attrs, "mail")
        );
    }

    private static String value(Attributes attrs, String id)
            throws NamingException {
        var attribute = attrs.get(id);
        return attribute == null ? null : (String) attribute.get();
    }
}
```

The mapper treats `mail` as an optional attribute. Never assume every attribute is present: ACLs may restrict returned data, the schema may allow optional attributes, or legacy data may be incomplete.

### Mapper Using `ContextMapper`

`searchForObject` requires a `ContextMapper`. This mapper receives the entry's context object:

```java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

public final class PersonContextMapper
        implements ContextMapper<PersonSummary> {

    @Override
    public PersonSummary mapFromContext(Object context) {
        DirContextOperations entry = (DirContextOperations) context;

        return new PersonSummary(
            entry.getStringAttribute("uid"),
            entry.getStringAttribute("cn"),
            entry.getStringAttribute("sn"),
            entry.getStringAttribute("mail")
        );
    }
}
```

Choose the mapper based on the data needed:

- `AttributesMapper` fits when you only need LDAP attributes.
- `ContextMapper` can access context operations, the DN, and entry data via Spring LDAP's abstraction.
- ODM mappers/repositories fit when the application already defines `@Entry` entities.

Never write a mapper assuming an attribute is always present if the schema does not require it or ACLs may hide it.

## 4. Using `searchForObject` When Business Logic Requires Exactly One Entry

Consider an endpoint looking up a profile by UID **in the employees OU**. Business rules state that UID must be unique in this branch:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import org.springframework.ldap.core.LdapOperations;
import org.springframework.stereotype.Service;

@Service
public class UniquePersonLookup {

    private final LdapOperations ldap;
    private final PersonContextMapper mapper = new PersonContextMapper();

    public UniquePersonLookup(LdapOperations ldap) {
        this.ldap = ldap;
    }

    public PersonSummary requireOneByUid(String uid) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid UID");
        }

        return ldap.searchForObject(
            query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid),
            mapper
        );
    }
}
```

Here:

- `base("ou=people")` restricts the searched directory branch.
- `objectClass` narrows the entry type.
- `uid` is the attribute searched on.
- `searchForObject` asserts exactly one result exists.

**Never catch `IncorrectResultSizeDataAccessException` and take the first element.** If two employees share the same UID in scope, that is a data issue to investigate, not an excuse to pick one arbitrarily.

### Distinguishing "Missing" from "Duplicate"

`IncorrectResultSizeDataAccessException` is a cardinality error. You can inspect the actual count when the exception provides it:

```java
import org.springframework.dao.IncorrectResultSizeDataAccessException;

try {
    return uniquePersonLookup.requireOneByUid(uid);
} catch (IncorrectResultSizeDataAccessException ex) {
    int actual = ex.getActualSize();

    if (actual == 0) {
        throw new PersonNotFoundException(uid);
    }
    if (actual > 1) {
        throw new AmbiguousPersonException(uid, actual);
    }
    throw ex;
}
```

The snippet above illustrates differentiating cases when the implementation supplies actual size. Do not assume every LDAP error is a cardinality exception: network, ACL, referral, timeout, and mapping failures throw their own exceptions.

If the system does not need to distinguish 0 vs. many at the API layer, a central exception handler can process it. However, **never turn both into "not found"** if duplicates represent a data error requiring alerts.

## 5. Using `search` When 0 or Many Results Are Valid

Example finding all employees with surname `Nguyen`:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.LdapOperations;

public class PeopleSearchService {

    private final LdapOperations ldap;
    private final PersonAttributesMapper mapper =
            new PersonAttributesMapper();

    public PeopleSearchService(LdapOperations ldap) {
        this.ldap = ldap;
    }

    public List<PersonSummary> findBySurname(String surname) {
        if (surname == null || surname.isBlank()) {
            throw new IllegalArgumentException("Surname must not be blank");
        }

        return ldap.search(
            query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("sn").is(surname)
                .attributes("uid", "cn", "sn", "mail"),
            mapper
        );
    }
}
```

Result:

```text
findBySurname("Nguyen")
→ [
    PersonSummary("linh", "Linh Nguyen", "Nguyen", "linh@example.org"),
    PersonSummary("nam", "Nam Nguyen", "Nguyen", "nam@example.org")
  ]
```

If nobody has the requested surname, the method returns `List.of()` / an empty list rather than throwing an exception demanding exactly one person.

**Do not use `searchForObject` for a name query that can match multiple employees.** If the UI expects a list, use a list API. If business logic permits only one person, use a genuinely unique identifier or condition.

## 6. `searchForObject` Does Not Mean "Take the First Result"

A common misconception is reading "ForObject" as "I only need the first object". Current Spring LDAP's contract enforces a **unique entry**:

```text
0 match  → IncorrectResultSizeDataAccessException
1 match  → returns object
2+ match → IncorrectResultSizeDataAccessException
```

This fits "one unique account" workflows, not "find any employee in the department".

If you genuinely need one entry by priority criteria (such as the newest employee), design explicit sorting and selection rules. Ordinary LDAP searches **do not guarantee result order**; never rely on the first element of a `List` to mean "newest", "first", or "best".

RFC 4511 specifies that SearchResultEntry responses are returned as the server processes them, without imposing a default business sort order for clients. Server-side sort controls may exist, but require verifying server support, permissions, and semantics on your actual directory.

## 7. How Do ODM `findOne` and `find` Differ?

If you have already declared a Spring LDAP ODM entity, you can use APIs that map directly to the class:

```java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Attribute;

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

    public DirectoryPerson() {}

    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
    public String getSurname() { return surname; }
}
```

### Exactly One Entity: `findOne`

```java
DirectoryPerson person = ldapTemplate.findOne(
    query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("linh"),
    DirectoryPerson.class
);
```

Documented ODM contract:

- No results: `EmptyResultDataAccessException`.
- Exactly one: returns `DirectoryPerson`.
- More than one: `IncorrectResultSizeDataAccessException`.

### Multiple Entities: `find`

```java
List<DirectoryPerson> people = ldapTemplate.find(
    query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("sn").is("Nguyen"),
    DirectoryPerson.class
);
```

`find` returns a list of entries matching the query and class mapping. When there are no matches, the list is empty.

Direct ODM-level comparison:

| ODM method | Return Type | 0 matches | Multiple matches |
| --- | --- | --- | --- |
| `findOne(query, DirectoryPerson.class)` | `DirectoryPerson` | `EmptyResultDataAccessException` | `IncorrectResultSizeDataAccessException` |
| `find(query, DirectoryPerson.class)` | `List<DirectoryPerson>` | Empty list | List with multiple entities |

**Do not confuse `LdapTemplate.findOne` with Spring Data repository's `Optional<T>`.** Repository `findById(Name)` typically returns `Optional<T>` because the DN is the ID; ODM `findOne` requires exactly one search match.

## 8. When You Need "Zero or One": Expressing the Optional Contract Yourself

Some business cases need three clear outcomes:

- Not found → `Optional.empty()`.
- Found one → `Optional.of(person)`.
- More than one → data error.

You can call `search` and check the list size:

```java
import java.util.List;
import java.util.Optional;

public Optional<PersonSummary> findOptionalUniqueByUid(String uid) {
    List<PersonSummary> matches = ldap.search(
        query()
            .base("ou=people")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid),
        personAttributesMapper
    );

    if (matches.isEmpty()) {
        return Optional.empty();
    }

    if (matches.size() > 1) {
        throw new AmbiguousPersonException(uid, matches.size());
    }

    return Optional.of(matches.get(0));
}
```

This is readable and gives a clear contract. However, it collects results into a List; if the base/filter could return huge numbers of entries, avoid loading all of them just to check whether more than one exists.

If you only need to distinguish 0, 1, and many, configure sensible search limits and **handle size limits/partial results properly**. Never set a count limit of 1 and claim you proved uniqueness: that limit hides duplicate entries. A limit of 2 can help detect at least two matches, provided you check how the server/provider signals size-limit responses and never treat a truncated result set as complete.

For large datasets, `searchForObject` is purpose-built for unique lookups and can be a cleaner choice when the contract is **exactly one**.

## 9. Cardinality Depends on Base, Scope, and Filter

The exact same filter can return different counts if the base DN or search scope changes.

```mermaid
flowchart TD
    A["dc=example,dc=org"] --> B["ou=people"]
    A --> C["ou=contractors"]
    B --> D["uid=linh"]
    B --> E["uid=mai"]
    C --> F["uid=linh"]
```

Suppose `uid=linh` appears in both `ou=people` and `ou=contractors`:

| Base DN | Scope | Filter | Example Result Count |
| --- | --- | --- | ---: |
| `ou=people` | Subtree | `(uid=linh)` | 1 |
| `ou=contractors` | Subtree | `(uid=linh)` | 1 |
| `dc=example,dc=org` | Subtree | `(uid=linh)` | 2 |
| `uid=linh,ou=people` | Object | `(objectClass=*)` | 1 |

If the business rule states "UID is unique among employees", `base("ou=people")` must be in the query. Filtering only by `uid` across the entire naming context may inadvertently match multiple entries.

Common LDAP scopes:

- **OBJECT_SCOPE:** only the entry at the exact base DN.
- **ONELEVEL_SCOPE:** direct child entries.
- **SUBTREE_SCOPE:** the base and all descendants.

Understand the default search scope of your builder/version; specify base and scope explicitly on important queries.

## 10. Safe Filters and Minimal Attributes

Never concatenate input into a raw LDAP filter:

```java
// Do not do this with HTTP input:
String filter = "(uid=" + uid + ")";
```

If UID contains special characters such as `*`, `(`, `)`, or `\`, the filter's meaning can change. Use `LdapQueryBuilder`:

```java
LdapQuery query = query()
    .base("ou=people")
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is(uid)
    .attributes("uid", "cn", "mail");
```

The builder escapes **filter values** according to LDAP rules. You still must:

- Allowlist attribute names and search bases; never let clients pick arbitrary attributes or raw filter syntax.
- Verify caller permissions and tenant/OU scope before querying.
- Bound search size and time when input could trigger heavy workloads.
- Avoid returning sensitive attributes just because the mapper can read them.
- Distinguish filter escaping (RFC 4515) from DN escaping (RFC 4514).

`attributes("uid", "cn", "mail")` reduces transferred data and unnecessary PII. If the mapper needs `sn`, request it; if `mail` is optional, handle null.

## 11. Ensuring Uniqueness: Single-Result Methods Do Not Replace Data Constraints

`searchForObject` only checks the result count of **the query at runtime**. It does not create a unique index, lock the directory, or prevent another client from creating a duplicate entry right afterward.

Questions to clarify:

1. Is `uid` unique across the entire directory or only within one OU?
2. Are there multiple naming contexts or replicas?
3. Does the server enforce a uniqueness overlay, constraint, or policy on the attribute?
4. Can multiple provisioning flows create accounts concurrently?
5. Can DNs change due to rename/move operations?
6. Is the attribute's matching rule case-sensitive or case-insensitive?

**LDAP schemas do not automatically enforce uniqueness on ordinary attributes.** Treating `uid` as a unique identifier may rely on naming conventions, directory server configuration, overlays, or provisioning workflows. Always verify in the real system.

### Do Not Use "Search Exactly One" as a Lock for Writes

For example:

```java
PersonSummary person = ldap.searchForObject(query, mapper);
// Then update group membership or modify the entry.
```

Between the search and the Modify, another client could rename, delete, edit, or replace the entry. An exactly-one result at time T1 **is not a lock** guaranteeing the same state at time T2.

If an update requires "only modify when the attribute still holds the old value", consider **LDAP Assertion Control (RFC 4528)** if supported by server/client, or an explicit coordination mechanism. Never assume JPA's `@Transactional` locks or rolls back an LDAP operation.

## 12. Handling Results and Exceptions Properly

### Classification Table

| Scenario | List API | Exactly-One API | Interpretation |
| --- | --- | --- | --- |
| No match | Empty list | Cardinality exception | No entry in current result set |
| One match | List of 1 | Returns object | Cardinality satisfied |
| Multiple matches | List with many | Cardinality exception | Non-unique condition or duplicate data |
| Bad bind credentials | Exception | Exception | Not "entry not found" |
| Insufficient ACLs | Exception or policy-filtered results | Exception or policy-filtered results | Do not infer global absence |
| Server timeout/unavailable | Exception | Exception | Do not convert to empty/null |
| Search size/time limit | Exception/partial behavior per provider | Exception/partial behavior per provider | Results may be incomplete |
| Referral/partial result | Exception or partial result per config | Cannot assume unique with incomplete scope | Review topology/referral policy |
| Mapping error | Exception | Exception | Incompatible data or mapper |

Common Spring LDAP exceptions include:

- `IncorrectResultSizeDataAccessException`: cardinality is not exactly one.
- `EmptyResultDataAccessException`: ODM `findOne` found no entry.
- `NameNotFoundException`: DN does not exist in a corresponding lookup operation.
- `AuthenticationException`: invalid bind credentials.
- `NoPermissionException`: insufficient privileges.
- `CommunicationException`/`ServiceUnavailableException`: connection/service failure.
- `SizeLimitExceededException`/`TimeLimitExceededException` or translated equivalents: search limits reached.
- `PartialResultException`/`ReferralException`: referral/partial result per provider and config.
- `DataRetrievalFailureException` or mapping errors: mapper failed to read/convert data.

Exact exception names and translation depend on the method, Spring LDAP version, and JNDI provider. When diagnosing, inspect the root cause and LDAP result code; never catch all `RuntimeException`s and return `Optional.empty()`.

### Example Handling an Exactly-One API

```java
public PersonSummary getRequiredPerson(String uid) {
    try {
        return ldap.searchForObject(
            query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid),
            personContextMapper
        );
    } catch (IncorrectResultSizeDataAccessException ex) {
        if (ex.getActualSize() == 0) {
            throw new PersonNotFoundException(uid);
        }
        if (ex.getActualSize() > 1) {
            throw new AmbiguousPersonException(uid, ex.getActualSize());
        }
        throw ex;
    }
}
```

The code above translates only **cardinality errors** into domain exceptions. It does not catch ACL/network/TLS failures or disguise them as "person not found".

## 13. Performance: One Result Does Not Mean the Server Scans One Entry

A query may return a single object yet still scan many entries to find it, depending on:

- Base DN and scope;
- Whether the filtered attribute is indexed;
- The attribute's matching rule;
- Subtree size;
- ACLs and requested attributes;
- Server load, replication, and network latency.

For instance, `searchForObject` with root base and filter `(mail=*example.org)` can be very expensive if the server lacks an appropriate index, whereas `lookup` by exact DN typically targets a single entry directly. Still, avoid absolute performance promises without benchmarking against the real server.

### Optimization Checklist

1. Narrowest base DN that satisfies business rules.
2. Appropriate scope: object/one-level/subtree.
3. Filters on suitably indexed attributes.
4. Request only the attributes the mapper needs.
5. Apply sensible size/time limits so ambiguous queries cannot run unbounded.
6. Measure P50/P95/P99 latency and server-side search metrics.
7. Avoid calling `existsById` followed by `findById` when you still need the entity.
8. For large lists, consider RFC 2696 paging instead of loading the entire List onto the heap.

### `searchForStream` for Large Result Sets

In supported versions, Spring LDAP provides `searchForStream(LdapQuery, mapper)`, returning a `Stream<T>` instead of collecting all results into a List eagerly inside the API.

Example:

```java
try (var stream = ldapTemplate.searchForStream(
        query()
            .base("ou=people")
            .where("objectClass").is("inetOrgPerson"),
        personAttributesMapper)) {

    stream.forEach(this::processPerson);
}
```

Close the stream after processing to release search/context resources. Check your Spring LDAP version (this API was introduced in the 3.0 line). Streaming does not replace all paging/connection-affinity requirements; if the server requires RFC 2696 controls or your workload needs checkpoints, design explicit paging.

## 14. Mapping to HTTP/APIs Without Exposing the Directory

An endpoint might define the contract:

```text
GET /api/people/{uid}
→ requires exactly one person in the people OU
GET /api/people?sn=Nguyen
→ returns list of matching people
```

Typical HTTP responses to consider:

| Internal Outcome | Possible API Response | Notes |
| --- | --- | --- |
| One person and caller authorized | `200 OK` + DTO | Return only permitted attributes |
| Not found within permitted scope | `404 Not Found` | Subject to anti-enumeration policy |
| Multiple results in a unique API | `409 Conflict` or internal data error | Alert/investigate duplicates |
| Caller unauthorized | `403 Forbidden` or intentional `404` | Never reveal out-of-scope entries |
| LDAP unavailable | `503 Service Unavailable` | Never translate to 404 |
| Search limited/incomplete | `503`/`422` or contract-appropriate error | Never return an incomplete list as complete |

Never expose full DNs, internal base DNs, raw filters, bind DNs, passwords, or stack traces. Service account read permissions do not mean every HTTP caller is allowed to read every entry; enforce authorization at the application layer.

## 15. Integration Tests for 0, 1, and Multiple Results

Mocks can verify which method a service calls, but cannot validate search filters, base, scope, schema, ACLs, or directory exception behavior. Run integration tests against a suitable test LDAP server or embedded LDAP.

Assume the fixture has:

- `uid=linh` under `ou=people`;
- `uid=mai` under `ou=people`;
- `uid=linh` under `ou=contractors` to test duplicates when broadening the base.

### Single-Result Search Test

```java
@Test
void searchForObjectReturnsOneUniqueEntry() {
    PersonSummary result = ldapTemplate.searchForObject(
        query()
            .base("ou=people")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is("linh"),
        personContextMapper
    );

    assertEquals("linh", result.uid());
    assertEquals("Linh Nguyen", result.commonName());
}
```

### Zero-Result Test

```java
@Test
void searchForObjectFailsWhenNoEntryMatches() {
    assertThrows(
        IncorrectResultSizeDataAccessException.class,
        () -> ldapTemplate.searchForObject(
            query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is("missing-user"),
            personContextMapper
        )
    );
}
```

### Multiple-Result Test

In a dedicated test directory, create two entries with the same `uid` under a broader base (or another schema-valid fixture):

```java
@Test
void searchForObjectFailsWhenMoreThanOneEntryMatches() {
    assertThrows(
        IncorrectResultSizeDataAccessException.class,
        () -> ldapTemplate.searchForObject(
            query()
                .base("dc=example,dc=org")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is("linh"),
            personContextMapper
        )
    );
}
```

### List Search Returning Multiple Results

```java
@Test
void searchReturnsAllMatchingPeople() {
    List<PersonSummary> results = ldapTemplate.search(
        query()
            .base("ou=people")
            .where("objectClass").is("inetOrgPerson")
            .and("sn").is("Nguyen"),
        personAttributesMapper
    );

    assertTrue(results.size() >= 1);
    assertTrue(results.stream()
        .allMatch(person -> "Nguyen".equals(person.surname())));
}
```

These tests assume the test profile has initialized the base/OUs, imported the LDIF, configured the `LdapTemplate` bean, and uses a bind account with read permissions. Never run duplicate-creation tests against a production directory.

### Essential Test Matrix

| Case | Data / Scenario | Expected Outcome |
| --- | --- | --- |
| **T1** | Filter matches 0 entries with `search` | Empty list |
| **T2** | Filter matches 1 entry with `search` | Single-element list |
| **T3** | Filter matches many entries with `search` | List with all results within limits |
| **T4** | `searchForObject` matches 0 | `IncorrectResultSizeDataAccessException` |
| **T5** | `searchForObject` matches 1 | Returns one object |
| **T6** | `searchForObject` matches many | `IncorrectResultSizeDataAccessException` |
| **T7** | `findOne(query, Class)` matches 0 | `EmptyResultDataAccessException` |
| **T8** | `findOne(query, Class)` matches many | `IncorrectResultSizeDataAccessException` |
| **T9** | `lookup` existing/missing DN | Object or `NameNotFoundException` |
| **T10** | Same UID in two OUs | Base/scope determines cardinality |
| **T11** | Optional attribute missing | Mapper does not throw NPE |
| **T12** | Bind account lacks ACL | Permission error is not turned into empty list |
| **T13** | Server timeout/size limit/referral | Error categorized; partial result not treated as complete |
| **T14** | Input has special filter chars | Builder escapes; filter does not broaden unexpectedly |
| **T15** | Two clients create/edit concurrently | Exactly-one search is not treated as a lock/unique constraint |

## 16. Common Pitfalls

| Symptom | Cause | How to Handle |
| --- | --- | --- |
| `searchForObject` throws IncorrectResultSize when nothing is found | API requires exactly one; 0 is also wrong cardinality | Use `search` or handle the exception per contract |
| `searchForObject` throws IncorrectResultSize despite seemingly unique filter | Duplicates exist or base/scope is too broad | Narrow base/scope; inspect data and uniqueness policy |
| `search` returns empty List | No match in current view/permissions | Check base/filter/ACL/replica |
| `lookup` throws NameNotFoundException | Wrong DN or entry absent at current endpoint | Check relative DN and `ContextSource.base` |
| `searchForObject` returns the "wrong" person | Filter/base does not uniquely identify entry; code picks first elsewhere | Identify exact DN/unique key; do not pick first arbitrarily |
| List API misses results | Size/time limit, referral, or partial result | Check LDAPResult/exceptions and policy |
| Mapper throws NullPointerException | Optional attribute missing or hidden by ACL | Check for null and verify schema |
| Query returns different duplicates across nodes | Replication lag or divergent data | Identify authoritative endpoint and check replicas |
| Slow search despite returning one result | Broad base, unindexed attribute, high server load | Narrow base/scope, add indexes, and benchmark |
| Exceptions turned into 404 | Overly broad `catch (RuntimeException)` | Map only cardinality/not-found per contract; return system error on availability failures |

## 17. Self-Assessment Questions

**Question 1.** Does `searchForObject(query, mapper)` return `null` when no entry exists?  
**Answer:** Not under the current contract; it throws `IncorrectResultSizeDataAccessException` whenever the result is not exactly one entry, including 0 and more than 1.

**Question 2.** What does `search(query, mapper)` return when no entry matches?  
**Answer:** An empty `List`.

**Question 3.** When the exact DN of an entry is known, should you use `lookup` or a search filter?  
**Answer:** `lookup(Name, mapper)` is the direct choice to read an entry by DN. A search filter is suitable when finding entries by attributes within a base/scope.

**Question 4.** Why should you not call `results.get(0)` when a query returns multiple results?  
**Answer:** LDAP searches do not guarantee business ordering. Picking the first element hides duplicates and returns an indeterminate person.

**Question 5.** Does `searchForObject` prove that `uid` has a unique constraint in the directory?  
**Answer:** No. It only checks the search cardinality at that moment. Uniqueness policies must be enforced separately in the server or provisioning layer.

**Question 6.** How does `findOne(query, DirectoryPerson.class)` differ from `searchForObject(query, mapper)` when nothing matches?  
**Answer:** ODM `findOne` throws `EmptyResultDataAccessException`; `searchForObject` under the current contract throws `IncorrectResultSizeDataAccessException` whenever matches do not equal one.

**Question 7.** If the service account lacks read permission, can an empty list be treated as proof that the user does not exist?  
**Answer:** No. Distinguish ACL/authentication/partial-result failures from a non-matching query.

**Question 8.** Can an exactly-one result guarantee the entry will not change before a Modify?  
**Answer:** No. A search does not lock the entry; use assertions/coordination if the update depends on current state.

## 18. API Selection Checklist

- [ ] Determined whether business logic needs **exactly one**, **zero or one**, or **zero or many** entries.
- [ ] Preferred `lookup(Name, mapper)` when the exact DN is known; avoided confusing it with filter searches.
- [ ] Used `searchForObject(LdapQuery, ContextMapper)` when exactly one match is required and exceptions for 0/many are expected.
- [ ] Used `search(LdapQuery, mapper)` when an empty list or multiple items are valid.
- [ ] Used ODM `findOne`/`find` when mapping directly to `@Entry` entities; understood their distinct exception semantics.
- [ ] Specified base DN and scope explicitly; clarified the scope within which UID is unique.
- [ ] Built filters using `LdapQueryBuilder`; avoided concatenating raw input into filters.
- [ ] Requested only needed attributes; handled optional attributes and ACL-hidden fields in mappers.
- [ ] Never picked the first item to mask multiple matches; never set count limit to 1 to assume uniqueness.
- [ ] Distinguished cardinality exceptions from authentication, ACL, referral, timeout, size-limit, and mapping errors.
- [ ] Never treated an exactly-one lookup as a unique constraint or write lock.
- [ ] Tested 0/1/many, DN lookup, duplicate UIDs, scopes, ACLs, and server errors against a test directory.
- [ ] Added metrics for latency, result counts, duplicate cardinality, and query errors; avoided logging PII or raw filters.

## References

- [Spring LDAP — LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html)
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — Query Builder](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring Data LDAP — Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring Framework — IncorrectResultSizeDataAccessException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/IncorrectResultSizeDataAccessException.html)
- [Spring Framework — EmptyResultDataAccessException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/EmptyResultDataAccessException.html)
- [RFC 4511 — LDAPv3 Protocol and Search Operation](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html)
- [RFC 4515 — LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515.html)
- [RFC 4514 — LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html)
