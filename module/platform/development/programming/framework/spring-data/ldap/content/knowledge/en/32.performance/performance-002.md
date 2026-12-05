# Narrowing Search Base, Scope, and Returning Attributes in Spring Data LDAP

In **Spring Data LDAP**, each search can cause the directory to examine a portion of the LDAP tree, apply a search filter, and send back matching entries. If an application always searches from the highest root, scans the entire tree, and fetches every attribute, even a screen that only needs a user ID and display name can generate unnecessary load. Three key client-side choices are **search base**, **search scope**, and **returning attributes**.

This lesson shows how to tune these three options using **Spring LDAP `LdapTemplate`**, relates them to Spring Data LDAP repositories/ODM, and explains how to measure actual performance improvements.

## 1. Objectives

After this lesson, you will be able to:

- Distinguish a search operation's search base from the base DN configured in `ContextSource`.
- Choose the right `OBJECT`, `ONELEVEL`, or `SUBTREE` scope for each business requirement.
- Limit returned attributes using `LdapQueryBuilder.attributes(...)` and `SearchControls.setReturningAttributes(...)`.
- Use `LdapTemplate` to return a DTO containing only needed fields instead of mapping the entire entry.
- Identify impacts on result completeness, filters, indexes, ACLs, and directory limits.
- Design before/after measurements, scope tests, and missing-attribute test cases.

## 2. What Do Base, Scope, and Attributes Affect?

Suppose the directory tree is:

```text
dc=example,dc=com
├── ou=people
│   ├── uid=alice
│   ├── uid=bob
│   └── ou=contractors
│       └── uid=carol
├── ou=groups
│   └── cn=engineering
└── ou=systems
    └── cn=service-a
```

Alice's full DN is `uid=alice,ou=people,dc=example,dc=com`. Suppose the application needs to list **users that are direct children under `ou=people`**, and the UI only displays `uid` and `cn`.

| Parameter | Question | Appropriate Example |
| --- | --- | --- |
| **Search base** | At which entry does the search start? | `ou=people,dc=example,dc=com` |
| **Search scope** | Search the base only, direct children, or all descendants? | `ONELEVEL` |
| **Returning attributes** | Which fields should each result return? | `uid`, `cn` |
| **Search filter** | Which entries match the condition? | `(objectClass=inetOrgPerson)` |

The filter determines the matching condition; the three parameters above determine the search domain and returned data. Changing them can alter the **result set**, so ensure correctness before measuring performance.

## 3. Narrowing the Search Base

The **search base** is the starting DN of the search operation. In the example above, searching from `dc=example,dc=com` may include the `groups` and `systems` branches; if the application only cares about users, choosing `ou=people` purposefully limits the search domain.

Suppose the Spring Boot configuration is:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.com:636
    base: dc=example,dc=com
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

`spring.ldap.base` defines the **base of the LDAP context**. In `LdapTemplate` calls using that `ContextSource`, a search base of `ou=people` is a **relative name** with respect to `dc=example,dc=com`:

```text
Search base passed to LdapTemplate: ou=people
ContextSource base:                dc=example,dc=com
Effective base on the directory:   ou=people,dc=example,dc=com
```

Do not append `dc=example,dc=com` again to a relative search base, as that can create a duplicated name or point to a non-existent branch.

### 3.1. Same Filter, Two Search Bases

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery broadQuery = query()
        .base("")                       // ContextSource base
        .searchScope(SearchScope.SUBTREE)
        .where("uid").is("alice");

LdapQuery narrowQuery = query()
        .base("ou=people")              // relevant branch
        .searchScope(SearchScope.SUBTREE)
        .where("uid").is("alice");
```

Both queries can find Alice, but `narrowQuery` restricts the search to the people branch. **There is no guarantee** that runtime will drop proportionally to the number of entries outside that branch: the directory may use indexes, caches, and different optimizers.

If business data resides across multiple branches (for example, users also exist under `ou=alumni`), do not arbitrarily narrow the base and miss results. Determine the valid data domain before optimizing.

### 3.2. When the Exact DN Is Known: Consider `lookup`

If the application already knows the entry's DN, it can read by DN without performing a subtree search by attribute value:

```java
import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance()
        .add("ou", "people")
        .add("uid", "alice")
        .build();

String commonName = ldapTemplate.lookup(
        dn,
        (AttributesMapper<String>) attrs ->
                attrs.get("cn").get().toString()
);
```

`lookup` fits cases where the DN is already known; `search` fits conditional queries that may return multiple entries. When using `lookup`, the application still needs to control the DN, ACLs, and which attributes it wants to read; the API version in use may provide overloads to specify returning attributes.

## 4. Search Scope: How Deep to Search?

LDAP has three scope levels:

| Scope | Entries Examined | With Base `ou=people` in the Example |
| --- | --- | --- |
| **OBJECT** | Only the base entry itself. | `ou=people`. |
| **ONELEVEL** | Direct children, excluding the base itself. | `uid=alice`, `uid=bob`, `ou=contractors`. |
| **SUBTREE** | The base entry and all descendants. | Also includes `uid=carol` in the child OU. |

A common point of confusion: `ou=contractors` is a direct child of `ou=people`, so it is within `ONELEVEL`; `uid=carol` is a child of `ou=contractors`, so it is only within `SUBTREE` starting from `ou=people`. The filter `(objectClass=inetOrgPerson)` can then exclude `ou=contractors` because it is not a person entry.

### 4.1. Configuring Scope with the Query Builder

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery directPeople = query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .where("objectClass").is("inetOrgPerson");

LdapQuery nestedPeople = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson");
```

In the sample tree, `directPeople` finds Alice and Bob; `nestedPeople` can also find Carol. The difference is **business behavior**. If users can be stored in multiple sub-OUs, `SUBTREE` may be required.

Specify the scope explicitly on queries where depth determines the results. Do not assume every overload of `LdapTemplate.search` or every repository type shares the same default scope.

## 5. Reducing Returning Attributes

An `inetOrgPerson` entry can contain many attributes such as `uid`, `cn`, `sn`, `mail`, `telephoneNumber`, many group values, descriptions, and other metadata. If the UI only displays two fields, requesting everything can increase network transfer and object-creation overhead.

`LdapQueryBuilder` supports specifying the attributes to return:

```java
LdapQuery compactQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .attributes("uid", "cn")
        .where("objectClass").is("inetOrgPerson");
```

**Attributes used in the filter do not have to be returned.** In this example, the directory can match using `objectClass` even though `objectClass` is not in `attributes("uid", "cn")`. The set of returned attributes is also affected by server ACLs.

### 5.1. Mapping to a Small DTO

Instead of creating an ODM entity with many fields, a listing screen can use a record:

```java
package com.example.directory;

public record PersonSummary(String uid, String commonName) {}
```

Example service requesting and mapping only two attributes:

```java
package com.example.directory;

import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class PersonSummarySearch {
    private final LdapTemplate ldapTemplate;

    public PersonSummarySearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> directPeople() {
        LdapQuery q = query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .attributes("uid", "cn")
                .where("objectClass").is("inetOrgPerson");

        return ldapTemplate.search(
                q,
                (AttributesMapper<PersonSummary>) attrs ->
                        new PersonSummary(
                                valueOrNull(attrs, "uid"),
                                valueOrNull(attrs, "cn")
                        )
        );
    }

    private static String valueOrNull(Attributes attrs, String id)
            throws NamingException {
        Attribute attr = attrs.get(id);
        return attr == null || attr.size() == 0
                ? null : String.valueOf(attr.get());
    }
}
```

This code returns `null` when an attribute is absent due to ACLs or unexpected data. A real application needs a policy for missing `uid`/`cn`: report invalid data, skip the entry, or use an intentional fallback value.

**Warning for ODM:** Do not fetch an entity with only a subset of attributes loaded and then call `save(...)` as if it were a full entity. Depending on the write mechanism, unloaded fields may be handled incorrectly. A **read-only DTO** makes the actually needed fields explicit and avoids reusing incomplete data for writes.

### 5.2. Operational Attributes and Multi-Valued Data

Not all operational attributes are returned by default like user attributes. If the application needs `modifyTimestamp` or a server identifier like `entryUUID`, verify directory support, read permissions, and how to request them. Do not broaden the attribute list "just in case".

Reducing returning attributes **does not reduce the number of entries matched by the filter**. It typically reduces payload size and mapping work, while the server still needs to evaluate the filter (potentially using indexes) to determine matching entries.

## 6. Combining Base, Scope, and Attributes with a Safe Filter

An API looking up one `uid`, only directly under `ou=people`, fetching two fields:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

// Method placed in PersonSummarySearch above.
public List<PersonSummary> findDirectPerson(String requestedUid) {
    if (requestedUid == null || requestedUid.isBlank()) {
        throw new IllegalArgumentException("uid must not be blank");
    }

    LdapQuery q = query()
            .base("ou=people")
            .searchScope(SearchScope.ONELEVEL)
            .attributes("uid", "cn")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(requestedUid);

    return ldapTemplate.search(
            q,
            (AttributesMapper<PersonSummary>) attrs ->
                    new PersonSummary(
                            valueOrNull(attrs, "uid"),
                            valueOrNull(attrs, "cn")
                    )
    );
}
```

`base`, scope, and attribute names are controlled by the application; `requestedUid` is the **value** passed to the query builder. `.is(requestedUid)` handles filter escaping so inputs like `*` are not interpreted as wildcards. Narrowing base/scope does not replace input validation or access control.

If business logic allows searching entries across all child OUs, intentionally switch `ONELEVEL` to `SUBTREE` while keeping the small projection and selective filter.

## 7. Alternative Option: JNDI `SearchControls`

`LdapTemplate` supports `javax.naming.directory.SearchControls`. This is useful when code builds filters separately and wants to specify scope, returning attributes, count limits, and time limits:

```java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn"});
controls.setCountLimit(100);
controls.setTimeLimit(2_000);  // milliseconds

AndFilter filter = new AndFilter();
filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
filter.and(new EqualsFilter("uid", requestedUid));

List<PersonSummary> rows = ldapTemplate.search(
        "ou=people",
        filter.encode(),
        controls,
        (AttributesMapper<PersonSummary>) attrs ->
                new PersonSummary(
                        valueOrNull(attrs, "uid"),
                        valueOrNull(attrs, "cn")
                )
);
```

Meaning:

- `ONELEVEL_SCOPE`: direct child entries only.
- `setReturningAttributes(...)`: request only the fields used by the DTO.
- `setCountLimit(100)`: limits the number of entries the client wishes to receive; the application must handle incomplete results.
- `setTimeLimit(2_000)`: search time limit in `SearchControls`, in milliseconds; actual enforcement depends on the LDAP provider/server and does not replace socket/connection timeouts.
- `EqualsFilter` and `AndFilter` construct structured filters, avoiding concatenation of untrusted input.

Count/time limits protect the system against oversized queries, but they **do not** fix choosing the wrong base or scope for the requirement. Use `LdapQueryBuilder` or `SearchControls` consistently per query path to avoid scattered configurations.

## 8. Relationship to Spring Data LDAP Repositories and ODM

An LDAP entity can declare:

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
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    // Constructors/getters/setters for ODM.
}
```

`@Entry(base = "ou=people")` specifies the entity's branch relative to `ContextSource`, but it **does not mean** every repository query is always a `ONELEVEL` search or only loads a few fields. Repositories fit CRUD and domain queries such as `findByUid(String uid)`; when a lookup endpoint's performance matters, verify the repository's actual behavior and the queries it generates.

If a list API only needs a few fields, an `LdapTemplate` service returning a DTO provides direct control over base/scope/returning attributes. Both access styles can coexist: repositories for domain operations and `LdapTemplate` for specialized read queries.

## 9. Controlled Performance Measurement

Do not assume a narrower query will be faster by a fixed amount. Results depend on directory indexes, entry density, filters, caches, ACLs, server load, and network. Measure before/after **against the same result set required by the business logic**.

| Option | Search base | Scope | Returning attributes | Entry count | p95 latency | Bytes received |
| --- | --- | --- | --- | --- | --- | --- |
| A – baseline | `""` | `SUBTREE` | Default/many | Measure | Measure | Measure |
| B – narrow base | `ou=people` | `SUBTREE` | Same as A | Measure | Measure | Measure |
| C – change scope | `ou=people` | `ONELEVEL` | Same as A | Measure | Measure | Measure |
| D – add projection | `ou=people` | `ONELEVEL` | `uid`, `cn` | Measure | Measure | Measure |

In the example tree, C/D **omit Carol**. If the business logic needs Carol, reducing the result count is not a valid optimization; keep `SUBTREE` and only optimize base/attributes or improve filters/indexes.

Evaluation process:

1. Define the valid entry set and the attributes the UI actually uses. Include fixtures with entries at both single-level and multi-level OUs.
2. Keep filters, LDAP account, network environment, and load characteristics constant; change only **one parameter** at a time.
3. Run warm-up and multiple measurement iterations; record `p50`/`p95`/`p99`, entry count, response bytes if measurable, timeouts/errors, and client CPU/memory.
4. Compare result sets by DN or stable identifier. Verify the mapper does not depend on fields excluded from the projection.
5. Check server-side metrics/logs if available: entries examined, index hits, CPU/IO, caches, and directory limits.
6. Also measure at concurrency near expected load, since single-request gains do not always reflect overall load behavior.

Reducing returning attributes mainly helps **network/payload and mapping**, without necessarily reducing the entries the server must examine. Narrowing base/scope can shrink the search domain, though good indexes may already optimize much of the work. Use measurements instead of guesses.

## 10. Common Pitfalls and Trade-offs

| Situation | Consequence | Fix |
| --- | --- | --- |
| Using `ONELEVEL` when data lives in child OUs | Valid entries are missed. | Use `SUBTREE` if business logic needs all levels. |
| Re-appending context base to search base | Wrong branch queried or `noSuchObject`. | Use the relative DN matching `ContextSource`. |
| Requesting `uid`, `cn` then reading `attrs.get("mail").get()` | Attribute may be `null`. | Align mapper with returning attributes; handle missing values. |
| Saving an ODM entity loaded with partial fields | Risk of overwriting/updating data incorrectly. | Use a read-only DTO; use proper mapping/update flows for writes. |
| Fewer attributes yet query stays slow | Bottleneck is in indexes, filter, or server. | Measure server metrics and tune indexes/filters accordingly. |
| Results differ between test and production | ACLs, schema, indexes, and fixtures differ. | Test under equivalent conditions without granting overly broad permissions. |
| Hitting directory size/time limits | Results may be truncated or return limit errors. | Handle limits explicitly; consider LDAP paged results when needed. |

**Indexes:** attributes like `uid`, `mail`, and `objectClass` may be indexed depending on the directory and administrative policy. Index tuning usually belongs to server administration; clients should coordinate with administrators based on measured workloads.

**Limits and paging:** servers have their own size/time limits. When scanning large numbers of entries, look into the LDAP paged results control and directory support. Do not assume Spring Data LDAP repository pagination behaves identically to Spring Data JPA.

**Security:** maintain least-privilege ACLs, fix business branches, use TLS, and encode filter values. A narrow search restricts the scope of processed data but does not replace server-side authorization.

## 11. Testing Scope and Returning Attributes

An integration test needs a test directory with a known structure:

```text
dc=example,dc=com
└── ou=people
    ├── uid=direct
    └── ou=contractors
        └── uid=nested
```

Assuming both user entries have a valid `objectClass=inetOrgPerson`, a `ONELEVEL` test under `ou=people` must find only `direct`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

@SpringBootTest
class LdapSearchScopeIT {
    @Autowired LdapTemplate ldapTemplate;

    @Test
    void oneLevelDoesNotReturnNestedPerson() {
        var q = query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .attributes("uid")
                .where("objectClass").is("inetOrgPerson");

        List<String> ids = ldapTemplate.search(q,
                (AttributesMapper<String>) attrs ->
                        attrs.get("uid").get().toString());

        assertEquals(List.of("direct"), ids);
    }
}
```

This example holds only when the fixture **has exactly one direct-child user entry**; never assume an arbitrary directory contains only that entry. When there are multiple results, LDAP does not guarantee return order: compare **sets** instead of ordered lists. You can also write a `SUBTREE` query with the same filter/base to verify both `direct` and `nested`, and test that the mapper requests the expected attributes.

Run tests/benchmarks against a dedicated directory with matching schema and permissions to avoid writing/deleting production data.

## 12. Practice Exercises

**Exercise 1.** Configuration has `spring.ldap.base = dc=example,dc=com`. An API needs users that are direct children of `ou=people`. What should base and scope be?

**Answer:** `base("ou=people")` and `searchScope(SearchScope.ONELEVEL)`. The effective search base DN is `ou=people,dc=example,dc=com`.

**Exercise 2.** Carol lives under `ou=contractors,ou=people`. Why does `ONELEVEL` not find Carol? What should you do if business logic needs personnel in child OUs as well?

**Answer:** Carol is not a direct child of `ou=people`; use `SUBTREE` and keep selective filters and returning attributes to cover child levels.

**Exercise 3.** The UI only uses `uid` and `cn`, while the filter uses `objectClass`. Do you need to request `objectClass` to be returned?

**Answer:** Not required. The directory can evaluate `objectClass` even when it is not in returning attributes; only request it if the application needs to read its value.

**Exercise 4.** After adding `.attributes("uid", "cn")`, the mapper throws an error reading `attrs.get("mail").get()`. What is the cause?

**Answer:** `mail` was not requested, so it may be absent. Only read requested fields or add `mail` if truly needed; handle missing attributes.

**Exercise 5.** A benchmark shows switching from `SUBTREE` to `ONELEVEL` drops results from 800 to 100 entries while latency drops. Can you claim the optimization succeeded?

**Answer:** Only if those 100 direct-child entries are the **complete** result set required by business logic. If the 700 entries in child OUs are still valid, the new query is functionally wrong; keep the right scope and instead optimize base, filters/indexes, and returning attributes.

## 13. Key Takeaways

- **Search base** is the starting point; understand relative DNs with respect to `spring.ldap.base`.
- **OBJECT** examines the base, **ONELEVEL** examines direct children, **SUBTREE** examines the base and all descendants; choose scope based on business requirements.
- **Returning attributes** help reduce payload/mapping overhead but do not change the filter or matched entry set.
- Use `LdapQueryBuilder.base(...).searchScope(...).attributes(...)` or `SearchControls` for explicit configuration and safe input filtering.
- For APIs reading only a few fields, use a **small DTO** instead of reusing a partially loaded ODM entity for writes.
- Measure **latency, result count, payload, and server metrics**, while verifying no entries are missed, before concluding performance improved.
