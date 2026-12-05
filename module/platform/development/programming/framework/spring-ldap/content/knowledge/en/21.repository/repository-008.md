# Never Hide Search Scope in Spring LDAP Repository Abstractions

## Objectives

After this lesson, you will be able to:

1. Precisely describe an LDAP search by its **base DN, search scope, and filter**, instead of merely saying "search by username".
2. Explain why a Repository method that looks like a relational database query can search the wrong LDAP branch, return multiple entries, or miss data.
3. Design Repository/service contracts so **callers know the search scope** and only approved directory regions are permitted.
4. Use `@Query`, `LdapQueryBuilder`, `LdapRepository`, and `LdapTemplate` in their proper roles to express base, scope, filter, and query limits.
5. Write tests proving that search scope, duplicate results, resource limits, and access controls behave correctly.

> **Key message:** Repositories hide LDAP execution mechanics, yet **must never hide the data scope that a search operation can access**. Base DN and search scope are part of the business semantics; a method simply named `findByUid` does not answer "where is this uid searched?".

## 1. Scenario: Same `uid`, Different Results by Scope

Suppose a directory has the following structure. `ContextSource` is configured with base DN `dc=example,dc=org`; all DNs passed by the application in the example are **relative** to that base.

```text
dc=example,dc=org                     <-- ContextSource base
├── ou=people
│   ├── uid=lan                       <-- Person directly under ou=people
│   └── ou=engineering
│       └── uid=lan                   <-- Person with same uid in child branch
└── ou=service-accounts
    └── uid=lan                       <-- Service account with same uid
```

Suppose all three entries have `uid: lan` and belong to object class `inetOrgPerson`. The filter `(uid=lan)` only expresses an **attribute condition**, not where in the tree to search.

| Base DN (Relative) | Scope | Expected Result for `(uid=lan)` |
| --- | --- | --- |
| `ou=people` | `OBJECT` | No matching entries (the OU entry itself lacks this uid) |
| `ou=people` | `ONELEVEL` | `uid=lan,ou=people` |
| `ou=people` | `SUBTREE` | `uid=lan,ou=people` **and** `uid=lan,ou=engineering,ou=people` |
| `ou=engineering,ou=people` | `ONELEVEL` | `uid=lan,ou=engineering,ou=people` |
| `ou=service-accounts` | `SUBTREE` | `uid=lan,ou=service-accounts` |
| Empty DN (the root configured in `ContextSource`) | `SUBTREE` | All three entries under `dc=example,dc=org` |

The last row illustrates the risk of searching too broadly: **when `ContextSource` already has a base**, never repeat the `dc=example,dc=org` suffix in a relative search base. To search the entire tree in that context, the relative search base is an empty DN.

Conclusion from the example: the exact same filter can return 0, 1, or many entries. Therefore, a query's meaning **cannot be separated from its base DN and search scope**.

## 2. What Makes Up an LDAP Search?

Treat a search as a **contract** made up of the following components:

| Component | Question to Answer | Example |
| --- | --- | --- |
| `ContextSource` base | Which directory root are relative DNs anchored to? | `dc=example,dc=org` |
| Search base | Which branch under that root does the search start from? | `ou=people` |
| Search scope | Base entry only, direct children, or entire subtree? | `ONELEVEL` |
| Search filter | Which attributes/values must matching entries have? | `(&(objectClass=inetOrgPerson)(uid=lan))` |
| Limits | At most how many entries and for how long? | `countLimit=50`, `timeLimit=2000` |
| Returning attributes | Which fields are needed to avoid over-fetching? | `uid`, `cn`, `mail` |
| Access identity | Which account binds and what do ACLs expose? | Service account with read access only to people branch |

Spring LDAP's **search scope** is defined in `org.springframework.ldap.query.SearchScope`:

- `OBJECT`: examines only the entry at the search base.
- `ONELEVEL`: examines only **direct children** of the search base; does not inspect the base itself or deeper grandchildren.
- `SUBTREE`: examines both the base and all entries below it at any depth.

Do not confuse scope with filters: `(objectClass=inetOrgPerson)` filters *entry types*, whereas `ONELEVEL` bounds *depth*. A filter containing `ou=engineering` does not automatically narrow the search base; an attribute-only filter cannot replace a structural tree-position constraint.

### Three easily confused base levels

**Connection level**: `ContextSource` can configure `base=dc=example,dc=org`. Once configured, Spring LDAP operations typically accept DNs relative to this root.

**Entity mapping level**: `@Entry(base = "ou=people", objectClasses = ...)` describes the location and entry types managed by ODM. This is mapping metadata; do not infer from the class name alone that every custom method shares that exact scope.

**Per-query level**: `@Query(base = "...", searchScope = ...)` or `LdapQueryBuilder.query().base(...).searchScope(...)` explicitly sets the location and depth for that search.

When combining an entity with `@Entry(base=...)` and a query specifying its own base, verify how Spring Data LDAP and Spring LDAP ODM merge metadata **in your version**. To keep the query examples below transparent, the entity declares only `objectClasses`, while the **search base is specified explicitly on the query**.

If scope is omitted in `LdapQuery`, `LdapTemplate` uses its configured default (typically `SUBTREE`). If a project changes that default, the exact same calling code can return a different result set. That is why scope-sensitive business queries should state their scope explicitly in the contract.

## 3. What Should a Repository Abstraction Hide?

Spring Data LDAP lets you declare interfaces instead of writing repetitive JNDI calls. Example:

```java
public interface PersonRepository extends LdapRepository<DirectoryPerson> {
    List<DirectoryPerson> findByUid(String uid);
}
```

This signature describes an **attribute condition** but tells the caller nothing about:

- Does it search under `ou=people`, `ou=service-accounts`, or the entire tree?
- Does it inspect only direct children (`ONELEVEL`) or descend into child OUs (`SUBTREE`)?
- If multiple entries share the same uid across OUs, does the API return a list or demand a single result?
- Are query volume limits enforced? How are server rejections or truncated results handled?
- In a multi-organization application, who is permitted to choose the search base?

A `findByUid` interface does not automatically break, yet it becomes **dangerous when the business layer assumes it always searches one fixed branch**. Repositories also inherit operations like `findAll()`; inadvertently exposing a broad Repository to controllers can allow access to far more entries than intended.

A good abstraction shields callers from JNDI plumbing, LDAP filter escaping, and ODM mapping **while still keeping data boundaries visible** through method names, parameter types, and contract documentation.

## 4. Approach 1: Fix Scope in `@Query` and State It in the Method Name

Assume `ContextSource` already uses root `dc=example,dc=org`, with an entity mapping person entries:

```java
package example.directory;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(objectClasses = {
    "top", "person", "organizationalPerson", "inetOrgPerson"
})
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    public DirectoryPerson() {}

    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
}
```

This is a Spring LDAP ODM entity; `@Id` is imported from `org.springframework.ldap.odm.annotations` with type `javax.naming.Name`. `LdapRepository` takes **one** type parameter for the entity. Bind credentials, TLS certificates, and `ContextSource`/`LdapTemplate` configuration live at the infrastructure layer.

```java
package example.directory;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;
import org.springframework.ldap.query.SearchScope;

public interface PersonRepository extends LdapRepository<DirectoryPerson> {

    // Only entries directly under ou=people.
    @Query(
        value = "(&(objectClass=inetOrgPerson)(uid=?0))",
        base = "ou=people",
        searchScope = SearchScope.ONELEVEL,
        countLimit = 20,
        timeLimit = 2000
    )
    List<DirectoryPerson> findDirectPeopleByUid(String uid);

    // Includes child OUs of ou=people.
    @Query(
        value = "(&(objectClass=inetOrgPerson)(uid=?0))",
        base = "ou=people",
        searchScope = SearchScope.SUBTREE,
        countLimit = 100,
        timeLimit = 2000
    )
    List<DirectoryPerson> findPeopleTreeByUid(String uid);
}
```

The semantics of both methods can be verified by inspection and by tests:

| Method | Search Base | Search Scope | With Section 1 Data |
| --- | --- | --- | --- |
| `findDirectPeopleByUid("lan")` | `ou=people` | `ONELEVEL` | Only direct child person |
| `findPeopleTreeByUid("lan")` | `ou=people` | `SUBTREE` | People in direct branch and child OUs |

Here, the method names state not only *what to filter*, but also *where to search*. The annotation locks the contract at the technical layer. `?0` refers to the first parameter; Spring Data LDAP handles value binding/escaping so special characters in inputs cannot become filter syntax.

However, a method name alone is **not** an authorization mechanism. Other methods, such as `findAll()` inherited from the repository, still carry their own scope contracts. Therefore, at the API boundary exposed to controllers or use cases, expose only tightly scoped operations rather than the full CRUD infrastructure.

### Writing a business-facing interface

```java
package example.directory;

import java.util.List;

// Port that the business layer is allowed to call.
public interface PeopleDirectory {
    /**
     * Searches for uid among direct child entries of ou=people,
     * relative to ContextSource base dc=example,dc=org.
     * Does not search inside ou=engineering or ou=service-accounts.
     */
    List<DirectoryPerson> findDirectPeopleByUid(String uid);
}
```

An implementation can delegate to `PersonRepository.findDirectPeopleByUid`. The key design point is that callers **depend only on `PeopleDirectory`** and never infer scope from hidden internal LDAP configuration. Placing the technical repository in an infrastructure package and avoiding direct injection into controllers reduces the risk of accidentally calling overly broad searches.

## 5. Approach 2: Put Scope into Parameter Types When Multiple Branches Exist

If users choose a directory area, never pass an arbitrary DN straight from a request like `base=ou=...,dc=...`. Instead, model **allowed search regions** and map them to server-managed DNs.

```java
package example.directory;

public enum PeopleArea {
    STAFF,
    CONTRACTORS
}
```

Example server-side service using `LdapTemplate` and `LdapQueryBuilder`:

```java
package example.directory;

import java.util.List;
import java.util.Map;
import java.util.Objects;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

@Service
public class ScopedPeopleDirectory {
    // These DNs are relative to ContextSource base dc=example,dc=org.
    private static final Map<PeopleArea, String> BASE_BY_AREA = Map.of(
        PeopleArea.STAFF, "ou=staff,ou=people",
        PeopleArea.CONTRACTORS, "ou=contractors,ou=people"
    );

    private final LdapTemplate ldapTemplate;

    public ScopedPeopleDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryPerson> findDirectPeople(PeopleArea area, String uid) {
        String base = BASE_BY_AREA.get(Objects.requireNonNull(area));
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery query = LdapQueryBuilder.query()
            .base(base)
            .searchScope(SearchScope.ONELEVEL)
            .countLimit(50)
            .timeLimit(2000)
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

        return ldapTemplate.find(query, DirectoryPerson.class);
    }
}
```

With this design:

1. **Area is a controlled selection**, not a user-supplied DN string. The system must still verify the caller is authorized to select `STAFF` or `CONTRACTORS` before running the query.
2. `base` comes from a fixed map; `ONELEVEL` ensures it never descends into child OUs.
3. `uid` passes through the builder's `.is(uid)`, handled as a **filter value** rather than filter string concatenation.
4. `countLimit` and `timeLimit` bound resources for a single search. They do not create pagination or stable ordering.
5. `ldapTemplate.find(query, DirectoryPerson.class)` uses ODM to map matching entries; this is appropriate when the search base varies with business inputs.

If you prefer calling through `LdapRepository`, the same `LdapQuery` object can be passed to `repository.findAll(query)` since `LdapRepository<T>` exposes that API. The core design principle remains unchanged: **the application layer must know the scope policy**, whether the query runs through a Repository or a Template.

Note on real enforcement: a fixed base map only restricts branch selection at the application tier; the LDAP server still governs read rights via bind identity and ACLs. Never treat Java input validation as a substitute for server-side authorization. In multi-tenant systems, each tenant must also be **authorized** for the chosen area.

## 6. Comparing Ways to Define Search Contracts

| Design | Impact on Search Scope | When to Use |
| --- | --- | --- |
| Derived `findByUid(uid)` | Base and scope depend on metadata/config outside the signature | Only when fixed scope is well established and tested |
| `@Query(base=..., searchScope=...)` | Fixed policy attached directly to the method | Searching within one well-defined business branch |
| `LdapQueryBuilder` inside a service | Policy constructed from controlled choices | Multiple valid branches, dynamic filters, and limits |
| `LdapTemplate` / `LdapClient` | Lower-level control over searches and directory operations | Custom searches, mappings, LDAP controls, or specialized handling |
| Letting controller accept arbitrary `baseDn` string | Allows callers to widen or shift the search root unexpectedly | **Avoid**; replace with enum/allowlist and authorization checks |

Do not equate `countLimit` with "fetch the first 50 records" like SQL `LIMIT 50`. LDAP does not return entries in a guaranteed stable order by default; the server may apply size/time limits and raise errors depending on results, driver, and server. Spring LDAP Repositories do not provide Spring Data JPA-style pagination and sorting; if LDAP paged-results or server-side sort controls are needed, design and test them explicitly against directory capabilities.

### How to write a testable contract

Before publishing a search API to the application, document it clearly:

```text
Use case: Find employees in the currently selected department
ContextSource base: dc=example,dc=org
Allowed search bases: ou=staff,ou=people | ou=contractors,ou=people
Scope: ONELEVEL
Filter: objectClass=inetOrgPerson AND uid=<escaped value>
Maximum results: 50
Search time limit: 2000 ms
Result type: list; may contain 0 or many entries
Authorization: area must be within the caller's permissions
Completeness: results may be incomplete if truncated by limits
```

A contract sheet like this is valuable for code reviews, testing, and operations. Even if the repository implementation changes later, the base/scope/authorization boundaries must remain intact.

## 7. Common Pitfalls When Abstracting Repositories

### Pitfall 1: treating `uid` as a global ID

`uid` can repeat across different LDAP branches. An ODM entity's ID is its **DN**, typically a `javax.naming.Name`; `findById` identifies an entry by DN, whereas `findByUid` searches by attribute. If login or user-lookup logic expects one result yet the filter matches several entries, never arbitrarily pick the first element. Narrow the base/scope or enforce uniqueness rules per schema, and explicitly handle 0, 1, and multiple results.

### Pitfall 2: fetching the whole tree to filter in Java

Code like `repository.findAll().stream().filter(...)` can read far too much data, hit server limits, and cause heavy load. Push conditions into the LDAP filter, restrict base/scope, and request only needed attributes. Note that `@Query` and `LdapQueryBuilder` control search parameters, while restricting returned attributes depends on the specific API (for example `LdapQueryBuilder.attributes("uid", "cn")`). With ODM, verify mapping behavior when partial attributes are fetched.

### Pitfall 3: using `SUBTREE` where one level suffices

`SUBTREE` under `ou=people` also hits branches like `ou=engineering` and `ou=external`. If you only want users placed directly under the OU, use `ONELEVEL`. If the application intentionally searches all levels, state that explicitly in the contract instead of relying on defaults.

### Pitfall 4: misconstructing DNs by confusing base

When `ContextSource` has base `dc=example,dc=org`, `.base("ou=people")` resolves to the actual branch `ou=people,dc=example,dc=org`. Passing a full DN where a relative DN is expected easily produces invalid paths or failing queries. Verify base configuration before shipping queries to production.

### Pitfall 5: letting input control filter structure or search location

Never write:

```java
// Avoid: input can alter the LDAP filter structure.
String filter = "(uid=" + userInput + ")";
// Avoid: caller can arbitrarily change the search root.
String base = requestedBaseDn;
```

Use `LdapQueryBuilder.where("uid").is(userInput)` or `@Query` with bound parameters to escape characters in filters (following LDAP filter rules). For base DNs, use a predefined selection list and explicit access checks; filter escaping **does not** solve base-selection authorization.

### Pitfall 6: assuming an empty search means no data exists

An empty list can result from a wrong base, scope, object class, read permission, referral, or genuinely absent entries. Truncated results, time limits, and size limits can throw exceptions or produce partial states; never silently turn every LDAP error into "not found". Log concise metadata about operation name, base, scope, limits, and error type, avoiding credentials or unnecessary personal information.

## 8. Testing Search Scope as Business Behavior

Create fixtures with a suitable test LDAP server or embedded test directory—never using production accounts. Minimal data:

```ldif
dn: ou=people,dc=example,dc=org
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Direct
sn: Direct

dn: ou=engineering,ou=people,dc=example,dc=org
objectClass: organizationalUnit
ou: engineering

dn: uid=lan,ou=engineering,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Engineering
sn: Engineering

dn: ou=service-accounts,dc=example,dc=org
objectClass: organizationalUnit
ou: service-accounts

dn: uid=lan,ou=service-accounts,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Service
sn: Service
```

> This is an illustrative fixture; depending on the LDAP server, you may need to include parent object classes `top`, `person`, `organizationalPerson`, a matching schema, and parent entries like `dc=example,dc=org` before importing.

Configure `ContextSource` with base `dc=example,dc=org` and bind a test account granted read access to these branches. Then verify:

| Test Case | Call | What to Confirm |
| --- | --- | --- |
| Distinguish direct children | `findDirectPeopleByUid("lan")` | Only DN `uid=lan,ou=people` |
| Deep search | `findPeopleTreeByUid("lan")` | Both DNs under `ou=people` |
| No leakage to sibling branches | Both methods above | No DN containing `ou=service-accounts` |
| No results | Search for non-existent uid | Empty list; not treated as a network error |
| Duplicate `uid` | Search in subtree | Does not arbitrarily pick one entry as "unique" |
| Filter injection | uid containing `*`, `(`, `)`, or escape chars | Condition treats input as a value without altering filter syntax |
| Limits | Create > 50 matching entries | Verify actual limit/error behavior; never assume list is complete |
| Authorization | Select an unauthorized area | Application layer rejects before searching; server ACLs also verified |
| Wrong base/scope | Change base or scope in tests | Results change matching the tree layout |

When testing via `LdapTemplate`, you can log queries in test environments to verify **relative base**, scope, and filter. When testing annotated repositories, prefer asserting on the **actual returned DNs**, because two entries with different DNs can share the same `uid` and `cn`. Use these test cases to prevent future refactors from accidentally widening scope into child OUs or unrelated branches.

## 9. API Design Practice Exercise

An application has an HR lookup screen. It must search only people directly under `ou=staff,ou=people`; a separate admin screen is allowed to search across all child OUs of `ou=people`. Both screens may receive the same `uid`.

**Tasks:**

1. Explain why sharing `List<Person> findByUid(String uid)` across both screens makes the contract hard to verify.
2. Propose two methods whose names express the search area, scope, and result limit.
3. Use `@Query` for the HR screen (base `ou=staff,ou=people`, scope `ONELEVEL`, max 30 entries, 2 seconds).
4. Use `LdapQueryBuilder` for the admin screen (base `ou=people`, scope `SUBTREE`, max 100 entries, 3 seconds) and explain the authorization requirements for this operation.
5. List at least three tests that distinguish the two contracts.

**Hints:**

```java
// Inside LdapRepository<DirectoryPerson>:
@Query(
    value = "(&(objectClass=inetOrgPerson)(uid=?0))",
    base = "ou=staff,ou=people",
    searchScope = SearchScope.ONELEVEL,
    countLimit = 30,
    timeLimit = 2000
)
List<DirectoryPerson> findDirectStaffByUid(String uid);

// Inside an admin service with appropriate permissions:
LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .countLimit(100)
    .timeLimit(3000)
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is(uid);

List<DirectoryPerson> matches = ldapTemplate.find(query, DirectoryPerson.class);
```

Tests should include at least: one duplicate `uid` at two different depths; an account under `service-accounts` being excluded; and an unprivileged request rejected before executing the search. Extend with cases triggering size/time limits and inputs containing LDAP special characters.

## References

- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `base`, `searchScope`, `countLimit`, `timeLimit`, filters.
- [Spring LDAP — LdapQueryBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html): defaults and builder usage.
- [Spring LDAP — SearchScope API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/SearchScope.html): `OBJECT`, `ONELEVEL`, `SUBTREE`.
- [Spring Data LDAP — @Query API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/Query.html): annotation fixing search base, scope, time/count limits.
- [Spring Data LDAP — LdapRepository API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/LdapRepository.html): `findAll(LdapQuery)` and `findOne(LdapQuery)`.
- [Spring LDAP — Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html): DN ID type, ODM, paging/sorting constraints.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource` base and `LdapTemplate` defaults.
