# Searching Domain Objects with LdapQuery

In Spring LDAP, **Object-Directory Mapping (ODM)** maps LDAP directory entries to Java objects annotated with `@Entry`, `@Id`, and `@Attribute`. When searching for these objects based on business criteria, an application can build an `LdapQuery` using `LdapQueryBuilder` and pass it to `LdapTemplate.find(...)` or `LdapTemplate.findOne(...)`. Results are converted directly into domain objects, allowing the business layer to work with Java types instead of manually reading `Attributes` or `DirContext` in every query.

This lesson covers how to **search domain objects with `LdapQuery`**: defining an ODM entity, constructing safe LDAP queries, choosing between `find`/`findOne`, restricting base and search scope, handling results/exceptions, and controlling search cost. The examples assume `ContextSource` and `LdapTemplate` are already connected to LDAP; authentication, TLS, pooling, and access permission configurations should be handled in application configuration.

## 1. Flow from LdapQuery to Domain Objects

Suppose the directory contains the following users, where `dc=example,dc=org` is the connection's base DN:

```text
dc=example,dc=org
└── ou=people
    ├── uid=an
    │   ├── objectClass: inetOrgPerson
    │   ├── uid: an
    │   ├── cn: An Nguyen
    │   └── sn: Nguyen
    └── ou=engineering
        └── uid=linh
            ├── objectClass: inetOrgPerson
            ├── uid: linh
            ├── cn: Linh Tran
            └── sn: Tran
```

When the application calls `ldapTemplate.find(query, PersonEntry.class)`, the high-level steps are:

```text
LdapQueryBuilder                       @Entry/@Id/@Attribute
    │                                     │
    ▼                                     ▼
LdapQuery (base, scope, filter, ...)    ODM metadata for PersonEntry
    └─────────────────┬───────────────────┘
                      ▼
             LdapTemplate.find(...)
                      │
                      ▼
         LDAP server finds matching entries
                      │
                      ▼
            ObjectDirectoryMapper
                      │
                      ▼
                List<PersonEntry>
```

Two distinct constraints work together:

- **`LdapQuery`** specifies *where and under what conditions to search*: base DN, scope, filter, count limit, time limit.
- **`PersonEntry.class`** specifies *what object type the entry belongs to and how to map it*. Spring LDAP uses `@Entry` metadata to restrict results by entity type, then maps LDAP attributes into Java fields.

An `LdapQuery` contains no Java mapping logic of its own; the conversion is handled by ODM. Conversely, declaring `@Entry` does not replace setting an appropriate base or filter for the business query.

## 2. Declaring Domain Objects with ODM

Sample LDAP entry:

```ldif
dn: uid=linh,ou=engineering,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Tran
sn: Tran
mail: linh@example.org
```

Corresponding entity:

```java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    },
    base = "ou=people"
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

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getFullName() { return fullName; }
    public void setFullName(String fullName) { this.fullName = fullName; }

    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

In this example:

- `@Entry` declares the matching `objectClass` values and a `base` used for calculating the DN of this entity type. For searches, explicitly **set the base on `LdapQuery`** to choose the directory branch to traverse.
- `@Id` marks the `Name` field holding the entry's distinguished name (DN). The DN is not an attribute like `uid` or `mail`.
- `@Attribute(name = "...")` links the Java field name to the LDAP attribute name; because `fullName` differs from `cn`, this annotation is required.
- ODM entry mapping also depends on actual data, the LDAP schema, attribute read permissions, and type conversion rules. Fields not returned may remain unpopulated.

**Note on base:** Here, `ContextSource` already has base `dc=example,dc=org`, so the query `query().base("ou=people")` searches under `ou=people,dc=example,dc=org`. Avoid repeating `dc=example,dc=org` in the query if it is already part of `ContextSource`'s base DN.

## 3. Querying Multiple Domain Objects with `find`

Task: retrieve people with surname `Nguyen` across the entire `ou=people` branch.

```java
import java.util.List;

import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class PersonDirectory {
    private final LdapOperations ldap;

    public PersonDirectory(LdapOperations ldap) {
        this.ldap = ldap;
    }

    public List<PersonEntry> findBySurname(String surname) {
        if (surname == null || surname.isBlank()) {
            throw new IllegalArgumentException("Surname must not be blank");
        }

        LdapQuery q = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .countLimit(100)
            .timeLimit(5_000)
            .where("sn").is(surname);

        return ldap.find(q, PersonEntry.class);
    }
}
```

`ldap.find(q, PersonEntry.class)` returns `List<PersonEntry>`: if no entries match, it normally returns an empty list. ODM returns only entries that both match the LDAP filter and conform to `PersonEntry` metadata. On the server side, the core business filter is `(sn=Nguyen)` (Spring LDAP may add entity object class conditions).

Because `SearchScope.SUBTREE` covers child folders as well, the query above also checks `uid=linh,ou=engineering,ou=people,...`. Using `SearchScope.ONELEVEL` inspects only direct child entries of `ou=people`. Thus results can differ even when the filter stays the same.

### Comparing ODM Operations

| Method | When to Use | Expected Result |
| --- | --- | --- |
| `find(LdapQuery, Class<T>)` | Searching by filter, possibly multiple results | `List<T>`, possibly empty |
| `findOne(LdapQuery, Class<T>)` | Filter must match exactly one entity | `T`, or throws exception if 0/multiple results |
| `findAll(Class<T>)` | Need all entries matching an ODM type | `List<T>`; use caution on large directories |
| `findByDn(Name, Class<T>)` | Exact DN of the entry is already known | Direct retrieval by DN |
| `search(LdapQuery, AttributesMapper<T>)` | Want custom mapping of LDAP attributes | Uses a callback mapper; does not require an ODM entity |

The `search(...)` method can also accept a `ContextMapper<T>` when working with the LDAP context is needed. It fits simple mappings or return structures that do not align with a fixed entity. In this lesson, `find(...)` is the primary focus because objects are managed via ODM.

## 4. Finding Exactly One Domain Object with `findOne`

Sometimes the business layer expects `uid` to be unique within the search scope. In that case:

```java
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

// Variable ldap has type LdapOperations, injected via the constructor.
public PersonEntry findExactlyOneByUid(String uid) {
    if (uid == null || uid.isBlank()) {
        throw new IllegalArgumentException("Invalid UID");
    }

    LdapQuery q = query()
        .base("ou=people")
        .where("uid").is(uid);

    return ldap.findOne(q, PersonEntry.class);
}
```

`findOne` clearly distinguishes 3 cases:

| Matching ODM Entries | `findOne` Result |
| --- | --- |
| Exactly 1 | Returns `PersonEntry` |
| None | Throws `EmptyResultDataAccessException` |
| More than 1 | Throws `IncorrectResultSizeDataAccessException` |

`EmptyResultDataAccessException` is a specific subclass of `IncorrectResultSizeDataAccessException`. If treating an absent user as a normal condition, you can convert only this specific exception into `Optional.empty()`, while **propagating the multiple-results error** because it indicates the uniqueness assumption was violated:

```java
import java.util.Optional;
import org.springframework.dao.EmptyResultDataAccessException;

public Optional<PersonEntry> findOptionalByUid(String uid) {
    try {
        return Optional.of(findExactlyOneByUid(uid));
    } catch (EmptyResultDataAccessException ex) {
        return Optional.empty();
    }
}
```

Do not arbitrarily set `countLimit(1)` to force `findOne` to succeed: limiting to one result can mask duplicate `uid` values across different branches. Uniqueness must come from directory structure, business constraints, or a sufficiently narrow filter (for instance, searching within a specific OU).

## 5. Writing Filters with LdapQueryBuilder

`LdapQueryBuilder.query()` provides a DSL for combining conditions without manually concatenating LDAP filter strings.

**Find people with surname Nguyen who have an email:**

```java
LdapQuery q = query()
    .base("ou=people")
    .where("sn").is("Nguyen")
    .and("mail").isPresent();

List<PersonEntry> users = ldap.find(q, PersonEntry.class);
```

The corresponding condition semantically is `(&(sn=Nguyen)(mail=*))`. `@Entry` metadata may also contribute an additional object class filter clause.

**Find people with either of two surnames:**

```java
LdapQuery q = query()
    .base("ou=people")
    .where("sn").is("Nguyen")
    .or("sn").is("Tran");

List<PersonEntry> users = ldap.find(q, PersonEntry.class);
```

**Find attributes with an intentional prefix pattern:**

```java
LdapQuery q = query()
    .base("ou=people")
    .where("cn").like("Linh*");
```

Common condition operators:

| DSL | Purpose | Illustration |
| --- | --- | --- |
| `is(value)` | Equals the specified value | `where("uid").is("linh")` |
| `isPresent()` | Attribute is present | `where("mail").isPresent()` |
| `like(pattern)` | Pattern matching with wildcard | `where("cn").like("An*")` |
| `not().is(value)` | Not equal to value | `where("sn").not().is("Tran")` |
| `and(...)` / `or(...)` | Combine multiple conditions | `where("sn").is("Nguyen").and("mail").isPresent()` |

**Query building order:** options such as `base`, `searchScope`, `countLimit`, `timeLimit`, and `attributes` must be configured **before** `where(...)`. The builder prevents altering search parameters once filter construction begins.

### Safety When Receiving External Input

When a filter depends on user data, use methods that perform escaping such as `where("uid").is(uidInput)`. Never concatenate input directly into a filter:

```java
// Unsafe: userInput may contain LDAP filter syntax.
String unsafeFilter = "(uid=" + userInput + ")";
LdapQuery unsafe = query().filter(unsafeFilter);
```

If you must express a complex filter using string syntax, use the parameterized form:

```java
LdapQuery safe = query()
    .base("ou=people")
    .filter("(&(uid={0})(mail={1}))", userInput, mailInput);
```

The `filter(String, Object...)` form encodes LDAP filter arguments; `filter(String)` takes the raw string and does not auto-escape. Do not mix `filter(...)` with `where(...)` in the same builder. With `like(...)`, the `*` character acts as a wildcard; only use patterns controlled by the application, and do not allow user-supplied strings to unintentionally broaden search conditions.

Avoid logging full DNs, filters containing personal data, emails, or secrets in production environments. Properly formatted filters do not replace using a bind account with least-privilege read access and a properly configured LDAPS or StartTLS connection.

## 6. Tuning Base, Scope, and Result Limits

An LDAP query over too broad a scope can return thousands of entries or consume heavy server resources. `LdapQuery` provides several limits:

```java
LdapQuery q = query()
    .base("ou=engineering,ou=people")
    .searchScope(SearchScope.ONELEVEL)
    .countLimit(50)
    .timeLimit(3_000)
    .where("objectClass").is("inetOrgPerson");

List<PersonEntry> people = ldap.find(q, PersonEntry.class);
```

In this case, assuming `ContextSource` base `dc=example,dc=org`:

- `base("ou=engineering,ou=people")`: branch where the search starts.
- `SearchScope.OBJECT`: only the entry at the base DN.
- `SearchScope.ONELEVEL`: only direct child entries of the base.
- `SearchScope.SUBTREE`: the base and all its descendants.
- `countLimit(50)`: maximum number of returned results requested at the search level; **this is not pagination**.
- `timeLimit(3_000)`: time limit for the search operation at the LDAP/JNDI level, in milliseconds; **does not replace connection timeouts**.

Choose as narrow a base as possible and ensure LDAP indexes exist for frequently filtered attributes such as `uid` or `mail` (configured by the LDAP administrator for the specific server). A list truncated by `countLimit` cannot be used to conclude that the directory contains only that many entries. For large datasets, use the LDAP paged results mechanism and handle cookie/continuation tracking per server behavior instead of turning `countLimit` into a page size.

**Caution with `attributes(...)` in ODM:** by default, LDAP returns attributes suitable for the mapper. If you manually restrict to `attributes("cn")`, the domain object may lack `uid`, `sn`, `mail`, or metadata required by ODM. Only restrict attributes after verifying all fields and object types ODM needs to map. If the goal is merely fetching a couple of values, `AttributesMapper` is often a better fit than creating incomplete entities.

## 7. Encapsulating into a Repository and Error Handling

In real applications, centralizing query building and mapping inside a directory access layer is recommended. The snippet below illustrates this more completely:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.dao.EmptyResultDataAccessException;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class PersonRepository {
    private final LdapOperations ldap;

    public PersonRepository(LdapOperations ldap) {
        this.ldap = ldap;
    }

    public Optional<PersonEntry> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid is required");
        }

        LdapQuery q = query()
            .base("ou=people")
            .where("uid").is(uid);

        try {
            return Optional.of(ldap.findOne(q, PersonEntry.class));
        } catch (EmptyResultDataAccessException ex) {
            return Optional.empty();
        }
    }

    public List<PersonEntry> findBySurname(String surname) {
        if (surname == null || surname.isBlank()) {
            return List.of();
        }

        LdapQuery q = query()
            .base("ou=people")
            .countLimit(100)
            .where("sn").is(surname);

        return ldap.find(q, PersonEntry.class);
    }
}
```

This example does not instantiate a new `LdapTemplate` on every call. The application configures an appropriate `ContextSource` and `LdapOperations`/`LdapTemplate` for injection; connection management, pooling, and authentication belong to the configuration layer. Avoid switching authentication credentials or LDAP configuration arbitrarily mid-request.

When encountering errors, distinguish between:

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| `find` returns empty list | Wrong base/scope/filter; object class does not match entity; entry not in branch | Verify DN relative to `ContextSource`, `@Entry(objectClasses)`, and business filter |
| `findOne` throws `EmptyResultDataAccessException` | No matching object after filtering | Handle as `Optional.empty()` if absence is valid |
| `findOne` throws `IncorrectResultSizeDataAccessException` (>1) | Multiple entries match the condition | Narrow search base/filter; do not use `countLimit(1)` to hide the issue |
| Mapping fails | Entity missing `@Entry`/`@Id`, attribute name/type mismatches schema, binary or multi-valued data | Review annotations, `Name` DN, and ODM type converters |
| Result missing fields | Manually restricted `attributes(...)` or bind account lacks read permissions | Inspect requested attribute set and directory ACLs |
| Slow search, limit exceeded | Broad base, unindexed filter, missing limits, or server-side size limit | Narrow base/scope, add sensible limits, and review LDAP indexes |
| Connection or permission error | TLS, certificates, bind, ACL, server disconnect | Check `ContextSource` config, connectivity, and server logs after redacting sensitive data |

Connection, permission, or mapping errors should be reported back to the application layer with appropriate status. Avoid catching every `DataAccessException` and returning an empty list, as doing so hides LDAP outages and can cause the system to misinterpret results.

## 8. Practice Exercises

1. With base `dc=example,dc=org` on `ContextSource`, which `base` and `scope` are needed to find users under `ou=people` (including child OUs)? **Answer:** `base("ou=people")` and `SearchScope.SUBTREE`.
2. How does `findOne(query, PersonEntry.class)` behave if there are 0 or 2 entries? **Answer:** 0 throws `EmptyResultDataAccessException`, 2 throws `IncorrectResultSizeDataAccessException`.
3. Why does `ldap.find(query, PersonEntry.class)` differ from `ldap.search(query, mapper)`? **Answer:** `find` uses the class's ODM metadata to filter by entity type and convert results; `search` delegates mapping to the supplied callback.
4. Why should you not write `query().filter("(uid=" + userInput + ")")`? **Answer:** Input may inject or alter filter syntax; use `where("uid").is(userInput)` or a parameterized filter instead.
5. If `countLimit(50)` returns exactly 50 entries, can you conclude there are only 50 people? **Answer:** No; this is a search limit, not an exact total count or a pagination mechanism.
6. Why should you not set `attributes("cn")` for an entity containing `uid`, `cn`, `sn`, and `mail`? **Answer:** ODM may lack data needed to populate the full object or match the entity's object class.

## References

- [Spring LDAP Reference — Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html).
- [Spring LDAP Reference — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html).
- [Spring LDAP API — LdapOperations](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html).
- [Spring LDAP API — LdapQueryBuilder](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html).
- [Spring LDAP API — SearchScope](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/SearchScope.html).
