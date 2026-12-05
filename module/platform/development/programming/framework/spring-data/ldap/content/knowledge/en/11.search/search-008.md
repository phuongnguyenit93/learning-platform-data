# Handling Single Results, Multiple Results, and Unexpected Outcomes

An internal API that looks up employees by `uid` may return exactly one person in a test environment. Yet when real data is synchronized from multiple departments, the same `uid` can appear in two OU branches, an entry might lack `mail`, or a query might return nothing because the bind account lacks read permission. If the service blindly calls `findFirst()` or grabs the first list element, the application can attach the wrong profile, hide duplicate records, and report "does not exist" when the directory actually encountered an error.

In the **Search** chapter of the **SPRING_DATA_LDAP** module, this lesson explains how to handle **0 results, exactly 1 result, multiple results, and unexpected results** when searching a directory with Spring Data LDAP. We use DNs, `objectClass`, schemas, `LdapRepository`, `LdapTemplate`, query builders, mappers, and Spring LDAP exceptions. The focus is on choosing APIs suited to expected result cardinality, preserving signals when data is anomalous, and distinguishing a valid empty search from a failed or partial query.

**Core rule:** If business logic requires exactly one entry, enforce the "exactly one" contract and let multi-result errors surface clearly. If business logic accepts multiple entries, use a collection and process all results under defined rules. Never silently pick an arbitrary entry.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **zero entries**, **one entry**, **multiple entries**, and **incomplete/failed results**.
2. Choose among `LdapTemplate.search(...)`, `searchForObject(...)`, `searchForContext(...)`, `LdapRepository.findOne(...)`, and query methods returning `Optional`/`List`.
3. Understand the exact behavior of `Optional<T>` when zero or multiple results are found.
4. Use `countLimit(2)` to detect a non-unique identifier without loading all duplicate entries.
5. Construct DNs/bases/filters/scopes properly and use filter builders to escape values safely.
6. Map missing attributes, multi-valued attributes, schema-mismatched data, and optional properties.
7. Handle LDAP errors, referrals, timeouts, ACLs, replicas, and partial results without pretending the search succeeded.
8. Write unit tests and integration tests covering every cardinality, duplicate-data, and unexpected-error scenario.

## 2. What Outcomes Can a Single Search Produce?

Suppose an application needs to find an employee by `uid=lan.nguyen` in the tree:

~~~text
dc=corp,dc=example
├── ou=employees
│   ├── uid=lan.nguyen
│   └── uid=minh.tran
├── ou=contractors
│   └── uid=lan.nguyen
└── ou=services
    └── cn=app-reader
~~~

If the base is `dc=corp,dc=example` and the scope is `SUBTREE`, filter `(uid=lan.nguyen)` may return **two entries**. If the base is `ou=employees` and the scope is `ONELEVEL`, the query may return one entry. Outcomes depend on base DN, scope, filter, schema/matching rules, ACLs, and directory topology.

| Status | Meaning | Example |
| --- | --- | --- |
| **0 — NOT_FOUND** | Search completed normally with no matching entries in current scope/permissions. | No matching `uid` under `ou=employees`. |
| **1 — FOUND** | Exactly one matching entry exists. | One employee with `uid=lan.nguyen` in the chosen OU. |
| **N — MULTIPLE / AMBIGUOUS** | Two or more entries match simultaneously. | Two OUs contain the same `uid`. |
| **INVALID_DATA** | Entry exists but lacks a required field, has wrong type, or violates business rules. | Missing required `sn`, blank `uid`, or unexpected attribute value. |
| **PARTIAL** | Some entries received, but search hit referrals, server limits, or mid-stream errors. | Read only one partition, or encountered `PartialResultException`. |
| **FAILED** | Operation could not complete due to bind, TLS, timeout, connection, filter, or server error. | `invalidCredentials`, `insufficientAccessRights`, `timeLimitExceeded`. |

Crucially, **NOT_FOUND is valid only when the search operation completed normally**. An exception or partial result must never be converted into an empty list so that the service proceeds as though the user does not exist.

### 2.1. Decision flow

~~~mermaid
flowchart TD
    A["Receive lookup request by UID"] --> B["Validate input + determine base/scope"]
    B --> C["Search LDAP with safe filter"]
    C --> D{"Did search complete normally?"}
    D -- "No" --> E["FAILED or PARTIAL<br/>classify exception"]
    D -- "Yes" --> F{"Observed entry count"}
    F -- "0" --> G["NOT_FOUND"]
    F -- "1" --> H["Map + validate entry"]
    F -- ">= 2" --> I["MULTIPLE / AMBIGUOUS"]
    H --> J{"Is data valid?"}
    J -- "Yes" --> K["FOUND"]
    J -- "No" --> L["INVALID_DATA"]
~~~

Never route branch `E` into `G` simply to make returning HTTP 404 easier. Nor should you route branch `I` into `H` by taking the first element when business rules require a unique identity.

## 3. Distinguishing Lookup by DN from Search by Attribute

Two operations are often loosely called "find user," yet they mean different things.

| Operation | API | When to use | Missing result |
| --- | --- | --- | --- |
| **Lookup** | `ldapTemplate.lookup(dn, mapper)` | Specific DN is already known; read the entry at that location. | Typically receives a Spring LDAP-translated naming exception, such as `NameNotFoundException`. |
| **Search** | `ldapTemplate.search(query, mapper)` | Search by attributes/filter within a base/scope. | Empty list if search completed with no matching entries. |
| **Repository ID lookup** | `repository.findById(dn)` | Find by entity ID; in Spring Data LDAP the ID is the DN. | `Optional.empty()` if ID is not found. |
| **Repository query** | `repository.findByUid(uid)` or `findOne(query)` | Search by mapped attributes on the entity. | Depends on return type: `List` or `Optional`. |

Example:

~~~java
// Known DN: read one exact location in the tree.
Person person = ldapTemplate.lookup(
        "uid=lan.nguyen,ou=employees",
        personMapper);

// Known UID only: search within the selected scope.
List<Person> people = ldapTemplate.search(
        LdapQueryBuilder.query()
                .base("ou=employees")
                .searchScope(SearchScope.SUBTREE)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is("lan.nguyen"),
        personMapper);
~~~

A DN can change when an entry is renamed or moved. If a system stores only an old DN and calls `lookup` after the entry moved to another OU, that lookup no longer points to the new location. Searching by a stable attribute/identifier can relocate the entry, provided uniqueness and ACLs are controlled.

**A successful lookup does not prove the entire directory holds only one entry with that UID.** It only proves the entry at that specific DN exists and the caller can read it.

## 4. Using `LdapTemplate.search` When Handling 0, 1, or Multiple Results

`LdapTemplate.search(...)` collects entries received by the search and returns a `List<T>`. Therefore:

- `list.isEmpty()`: no entries received.
- `list.size() == 1`: exactly one entry received.
- `list.size() > 1`: multiple entries received.

Example query by UID:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

record PersonSummary(String uid, String commonName, String email) {}

public class PersonSearchService {

    private final LdapTemplate ldapTemplate;

    public PersonSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findAllByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=employees")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        AttributesMapper<PersonSummary> mapper = attrs ->
                new PersonSummary(
                        textOrNull(attrs, "uid"),
                        textOrNull(attrs, "cn"),
                        textOrNull(attrs, "mail"));

        return ldapTemplate.search(query, mapper);
    }
}
~~~

In this example, `textOrNull(...)` is a helper defined in section 8.1; in a real project, place the helper in a class or utility accessible to the service. `LdapQueryBuilder` constructs a structured filter, ensuring `uid` is escaped according to LDAP filter rules. Base and scope are decided by code rather than accepting an arbitrary DN from the HTTP client.

### 4.1. Handling cardinality at the service layer

If business logic wants explicit classification:

~~~java
public PersonLookupResult findUniqueByUid(String uid) {
    List<PersonSummary> matches = findAllByUid(uid);

    if (matches.isEmpty()) {
        return new PersonLookupResult.NotFound();
    }
    if (matches.size() == 1) {
        return new PersonLookupResult.Found(matches.get(0));
    }
    return new PersonLookupResult.Ambiguous(matches.size());
}
~~~

The result type can be declared as:

~~~java
public sealed interface PersonLookupResult {
    record Found(PersonSummary person) implements PersonLookupResult {}
    record NotFound() implements PersonLookupResult {}
    record Ambiguous(int observedMatches) implements PersonLookupResult {}
}
~~~

This example uses Java 17+ sealed interfaces. In older Java projects, use corresponding classes/enums and DTOs.

**Limitation of this approach:** `search` builds a list containing every returned entry. If a filter might match thousands of entries, do not download all of them just to learn there are more than one. For an "is there exactly one?" check, use an exact-one API or set `countLimit(2)` to stop as soon as duplicates are detected.

## 5. When Business Logic Requires Exactly One Entry

Spring LDAP provides APIs designed to require **exactly one result**:

- `LdapTemplate.searchForObject(query, mapper)`.
- `LdapTemplate.searchForContext(query)`.
- `LdapRepository.findOne(query)`.

The first two throw `IncorrectResultSizeDataAccessException` if zero or more than one entry is found. `LdapRepository.findOne(query)` returns `Optional<T>`: `Optional.empty()` if none, and `IncorrectResultSizeDataAccessException` if more than one.

### 5.1. Example with `LdapTemplate.searchForContext`

~~~java
import org.springframework.dao.IncorrectResultSizeDataAccessException;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public PersonSummary requireExactlyOne(String uid) {
    LdapQuery query = LdapQueryBuilder.query()
            .base("ou=employees")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn", "mail")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

    try {
        DirContextOperations context = ldapTemplate.searchForContext(query);
        return new PersonSummary(
                context.getStringAttribute("uid"),
                context.getStringAttribute("cn"),
                context.getStringAttribute("mail"));
    } catch (IncorrectResultSizeDataAccessException ex) {
        // Zero or more than one entry.
        // If you need to distinguish the two cases, use List/countLimit(2)
        // or repository.findOne(query) as shown in the next sections.
        throw ex;
    }
}
~~~

This API fits when the contract strictly requires one entry and the caller wants any cardinality mismatch to fail loudly. To distinguish **nonexistent** from **duplicate identifier**, use one of the approaches below.

### 5.2. Using `LdapRepository.findOne(LdapQuery)`

Repository declaration:

~~~java
import java.util.List;
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<Person> {

    List<Person> findByUid(String uid);

    Optional<Person> findByEmployeeNumber(String employeeNumber);
}
~~~

`LdapRepository` uses `Name` as the ID type, i.e., **the entity's DN**. `findByUid` returns multiple results; `findByEmployeeNumber` returns `Optional` and implies the query expects at most one entry.

When you have an explicitly built `LdapQuery`:

~~~java
import java.util.Optional;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=employees")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson")
        .and("employeeNumber").is(employeeNumber);

Optional<Person> person = personRepository.findOne(query);
~~~

Behavior:

| Matching entries | Result of `findOne(query)` |
| --- | --- |
| 0 | `Optional.empty()`. |
| 1 | `Optional.of(person)`. |
| 2 or more | `IncorrectResultSizeDataAccessException`. |

### 5.3. `Optional<T>` is not a way to hide duplicates

In a Spring Data query method, `Optional<Person> findByEmployeeNumber(...)` has an **at-most-one result** contract. If none is found, the `Optional` is empty; if more than one matches, Spring Data throws `IncorrectResultSizeDataAccessException`. Avoid writing:

~~~java
// AVOID: forcing a multi-result set down to an arbitrary single element.
Optional<Person> findFirstByUid(String uid);
~~~

unless business logic truly defines an explicit ordering/selection rule. `First`/`Top` is a result-count cap, **not proof of unique data**.

## 6. Detecting Duplicates Without Downloading All Results

Suppose `uid` must be unique within the employee OU. We need to know:

- No UID exists.
- Exactly one UID exists.
- Two or more UIDs exist.

You do not need to load hundreds of entries to distinguish those three states. Set `countLimit(2)`:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=employees")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn", "mail")
        .countLimit(2)
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(uid);

List<PersonSummary> matches = ldapTemplate.search(
        query,
        (AttributesMapper<PersonSummary>) attrs ->
                new PersonSummary(
                        textOrNull(attrs, "uid"),
                        textOrNull(attrs, "cn"),
                        textOrNull(attrs, "mail")));

if (matches.isEmpty()) {
    // Not found within the current scope and permissions.
} else if (matches.size() == 1) {
    // Exactly one observed entry if the search completed normally.
} else {
    // At least two entries: sufficient evidence that UID is not unique.
}
~~~

`countLimit(2)` means **stop as soon as more than one is detected**, not retrieve the exact total number of duplicates. If 12 entries exist, the application may receive at most 2. That is ideal when you only need to classify cardinality.

### 6.1. Do not use count limit to fake uniqueness

Comparing approaches:

| Approach | What it proves | Risk |
| --- | --- | --- |
| `countLimit(1)` then take first item. | At least one entry exists if search returns one. | Cannot detect duplicates. |
| `countLimit(2)` and check 0/1/2. | 0, 1, or **at least 2** entries in observed results. | Does not know exact total duplicates when 2 or more exist. |
| Unbounded search and count all. | Number of entries received in a completed search. | Expensive; server may still impose limits or data may change. |
| Unique constraint/policy at directory source. | Enforces prevention of duplicates for defined scope/attribute. | Enforcement depends on server, schema/overlays, and provisioning workflow. |

If uniqueness is critical for login, authorization, or identity linking, enforce it in **directory provisioning/update workflows** with reconciliation checks. Simply capping a search at 1 result never fixes duplicate data.

## 7. Repository Query Methods: Choosing a Return Type Matching the Contract

Spring Data LDAP supports derived query methods by method name. Example:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=employees", objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
})
public class Person {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "employeeNumber")
    private String employeeNumber;

    @Attribute(name = "departmentCode")
    private String departmentCode;

    // No-arg constructor, getters, and setters per ODM.
}

public interface PersonRepository extends LdapRepository<Person> {

    // May return 0, 1, or many results.
    List<Person> findByDepartmentCode(String departmentCode);

    // At-most-one result contract.
    Optional<Person> findByEmployeeNumber(String employeeNumber);

    // At most two entries to detect duplicates.
    List<Person> findTop2ByUid(String uid);

    // Limit results with a meaningful sort criterion.
    List<Person> findTop5ByDepartmentCodeOrderByUidAsc(
            String departmentCode);
}
~~~

Points to remember:

- `List<T>` fits when business logic accepts multiple results.
- `Optional<T>` fits when at most one result is valid; duplicates trigger a cardinality error.
- `Top`/`First` caps the number of returned results. It is **not a uniqueness check** and does not replace selection rules.
- `OrderBy` is meaningful only if the store/server supports sorting criteria and matching rules; test against a real directory.
- Query methods are parsed from entity property mappings. Java property names must map accurately to LDAP attributes/schema.

### 7.1. Do not use `findAll()` for a simple lookup

The following is usually unnecessary:

~~~java
// Resource-intensive: loads all entries before filtering in Java.
List<Person> all = personRepository.findAll();
return all.stream()
        .filter(p -> uid.equals(p.getUid()))
        .findFirst();
~~~

Replace with a targeted query:

~~~java
List<Person> matches = personRepository.findByUid(uid);
~~~

Or `findOne(query)`/`Optional<Person>` when a uniqueness contract applies. Searching with a specific base DN and filter lets the directory process the query efficiently, reduces payload, and avoids reading irrelevant entries.

## 8. An Entry May Map Incompletely or Differently Than Expected

An LDAP entry is a set of potentially multi-valued attributes governed by schema and ACLs. Not every attribute is guaranteed present on every entry.

Example:

~~~ldif
dn: uid=lan.nguyen,ou=employees,dc=corp,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan.nguyen
cn: Lan Nguyen
sn: Nguyen
mail: lan.nguyen@example.org
telephoneNumber: +84-28-5555-0100
telephoneNumber: +84-28-5555-0101
~~~

`telephoneNumber` has two values. If a mapper only calls `attribute.get()`, it reads only the first value and ignores the rest.

### 8.1. Distinguishing missing attributes from blank values

In JNDI, `Attributes.get("mail")` returns `null` if the attribute does not exist. If it exists, the `Attribute` may hold one or many values. Never call `get()` without checking:

~~~java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

static String textOrNull(Attributes attrs, String name)
        throws NamingException {
    Attribute attribute = attrs.get(name);
    if (attribute == null || attribute.size() == 0) {
        return null;
    }
    Object value = attribute.get();
    return value == null ? null : value.toString();
}

static List<String> allTextValues(Attributes attrs, String name)
        throws NamingException {
    Attribute attribute = attrs.get(name);
    if (attribute == null) {
        return List.of();
    }

    List<String> values = new ArrayList<>();
    NamingEnumeration<?> enumeration = attribute.getAll();
    try {
        while (enumeration.hasMore()) {
            Object value = enumeration.next();
            values.add(value.toString());
        }
    } finally {
        enumeration.close();
    }
    return List.copyOf(values);
}
~~~

Both helpers distinguish:

- **Attribute absent:** returns `null` / empty list.
- **Single value:** returns one value.
- **Multiple values:** returns all values in a list.
- **Attribute read error:** throws `NamingException` for upper layers to classify; never silently treats it as absent.

If an attribute is binary such as `jpegPhoto`, `objectGUID`, or a certificate, do not call `toString()` and treat it as text. Use `byte[]`/binary mapping and schema/provider-specific conversion rules.

### 8.2. Required vs. optional fields

A DTO can make the distinction explicit:

~~~java
import java.util.List;

public record PersonView(
        String uid,
        String commonName,
        String surname,
        String email,
        List<String> telephoneNumbers) {
}
~~~

Mapper:

~~~java
import org.springframework.ldap.core.AttributesMapper;

AttributesMapper<PersonView> personMapper = attrs -> {
    String uid = textOrNull(attrs, "uid");
    String cn = textOrNull(attrs, "cn");
    String sn = textOrNull(attrs, "sn");
    String mail = textOrNull(attrs, "mail");
    List<String> phones = allTextValues(attrs, "telephoneNumber");

    if (uid == null || uid.isBlank()) {
        throw new IllegalStateException(
                "LDAP entry missing required uid");
    }
    if (cn == null || cn.isBlank()) {
        throw new IllegalStateException(
                "LDAP entry missing required cn");
    }

    return new PersonView(uid, cn, sn, mail, phones);
};
~~~

When using this mapper, the query projection must request all of `uid`, `cn`, `sn`, `mail`, and `telephoneNumber`. If the query returns only `uid`/`cn`, the mapper will not see the remaining attributes even though they exist on the entry.

In this example, `uid` and `cn` are required by the application contract; `sn`, `mail`, and phone numbers may be optional depending on business/schema rules. If `sn` is required by the `objectClass` yet missing on the entry, treat it as **invalid data or a schema violation**, rather than substituting an empty string by default.

### 8.3. Unexpected `objectClass`

Search filters should specify the appropriate `objectClass`:

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=employees")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(uid);
~~~

If you search only `(uid=...)`, a device/service/group entry carrying the same `uid` attribute (if schema/provider allows) might appear. `objectClass` restricts entry types, yet the mapper must still validate required fields. Never infer Java type solely from a DN string.

## 9. Unexpected Outcomes: Classify Before Responding

A search does not always return simply 0/1/N. The directory can return errors or partial data.

| Situation | Signal | How to handle |
| --- | --- | --- |
| Empty/malformed input | Validation error before querying. | Reject input; never send broad filters. |
| Nonexistent DN/base | Naming exception or result depending on overload/provider. | Check context base and relative DN; do not turn into system-wide "user not found." |
| No filter match | Search completes and returns empty list. | Return NOT_FOUND for the searched scope. |
| Multiple entries | List has 2+ entries or exact-one API reports cardinality error. | Return AMBIGUOUS; investigate duplicate data. |
| Missing attribute | Mapper observes `attrs.get(name) == null`. | Apply required/optional rules; report INVALID_DATA if needed. |
| Multi-valued attribute | `Attribute.size() > 1`. | Read all values or apply explicit selection rule. |
| Invalid credentials | LDAP result code 49. | Check bind DN/secret; do not treat as NOT_FOUND. |
| Insufficient access | LDAP result code 50 or hidden entry/attribute. | Check bind account ACLs and caller permissions. |
| Size limit | `sizeLimitExceeded` (code 4) or truncated results. | PARTIAL/FAILED; use paging if all data is required and supported. |
| Time limit | `timeLimitExceeded` (code 3). | Narrow query, inspect server; do not return empty list as success. |
| Admin limit | `adminLimitExceeded` (code 11). | Respect policy; adjust query/concurrency. |
| Referral/partial result | `ReferralException` or `PartialResultException` per provider. | Follow referral policy; skipping branches means incomplete results. |
| Connection/TLS | Communication/SSL exception. | Classify as infrastructure failure; do not turn into NOT_FOUND. |
| Mapper failure | `NamingException`, type mismatch, or validation exception. | Record mapping/data quality error and do not report complete success. |
| Stale replica | Results differ across endpoints. | Inspect replication lag and authoritative source. |

### 9.1. LDAP errors do not always throw the same exception type

Spring LDAP translates JNDI errors into exceptions in Spring's data-access hierarchy. Exact types depend on the underlying error, version, and provider. The service layer should classify by **root cause / LDAP result code**, not catch a generic exception and return HTTP 404.

Example API-layer mapping:

| Service state | Suggested HTTP response |
| --- | --- |
| NOT_FOUND | 404 if the resource truly does not exist within permitted scope. |
| FOUND | 200. |
| AMBIGUOUS | 409 or domain error with dedicated error code. |
| INVALID_DATA | 502/500 depending on fault source and API contract; log data quality issue. |
| PARTIAL | 503 or dependency error with retry guidance; never return as full success. |
| Infrastructure FAILED | 503/504 depending on error; never leak internal LDAP details to callers. |
| ACCESS_DENIED | 403 if caller lacks permission; service account ACL failure may be a dependency config error. |

These are design suggestions, not a mandatory HTTP mapping table. Never return bind DNs, raw filters, credentials, internal hostnames, or stack traces to clients.

## 10. Do Not Confuse "Not Found" with "Not Permitted to See"

LDAP ACLs can restrict searches or attribute reads. For example, a service account might be permitted to read `ou=employees`, while an API searches at root `dc=corp,dc=example`. Some servers return an error; other setups hide entries/attributes per policy.

Therefore:

- An empty list means **no entries were returned** within the current scope and permissions.
- It does not prove the user does not exist across all naming contexts or under another account.
- A missing attribute may mean the entry truly lacks it, projection omitted it, or read permission denied it; inspect ACLs and schema.
- If the service account holds broader rights than the HTTP caller, the application layer must verify tenant/ownership before returning entries.
- Never use an admin account to verify user existence and leak that information to an unauthorized caller.

### 10.1. Rules for search endpoints

A user-lookup endpoint should:

1. Authenticate the caller and check authorities.
2. Determine the tenant/OU the caller is authorized to query.
3. Validate UID/name and enforce input length limits.
4. Use `LdapQueryBuilder`/parameterized query methods; never concatenate raw filters.
5. Request only the attributes that need to be returned.
6. Distinguish 0/1/N and partial/error states.
7. Avoid logging full entries, sensitive DNs, or filters containing PII.

## 11. Safe Filters and Query Annotations

### 11.1. Derived query methods

Example:

~~~java
List<Person> findByUid(String uid);
Optional<Person> findByEmployeeNumber(String employeeNumber);
~~~

Derived query methods build predicates from mapped properties. Parameter values are processed by Spring Data LDAP's query mechanism; still test special characters for your version and never allow clients to pick arbitrary attribute names.

### 11.2. Using `LdapQueryBuilder`

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=employees")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(userInput);
~~~

The builder suits keeping the filter structure fixed while passing values safely. For instance, input `lan*)(uid=*)` must be treated as a **literal value**, never expanding the filter into a new condition.

### 11.3. Caution with `@Query`, SpEL, and property placeholders

Spring Data LDAP supports `@Query` with named/positional parameter binding. String parameters in declared queries are encoded per RFC 2254 (predecessor to RFC 4515) according to Spring Data LDAP documentation. However, **SpEL expressions and property placeholders are not automatically escaped**; when using them, ensure values are contextually encoded, such as via the appropriate `LdapEncoder` helper.

Declared query example:

~~~java
@Query("(&(objectClass=inetOrgPerson)(mail=:email))")
Optional<Person> findByMail(String email);
~~~

Never inject a complete client-supplied filter into `@Query`, SpEL, or placeholders. Filters define query control structure; bind only values and verify encoding.

### 11.4. DN escaping differs from filter escaping

When querying by DN, use `LdapNameBuilder`/`LdapName` to construct structured names. When querying by attribute value, use filter builders/encoders. Never take a DN-escaped string and plug it straight into a filter assertion value without proper encoding, or vice versa. Two different standards apply:

- DN string: RFC 4514.
- Search filter: RFC 4515.

## 12. Picking One Result by Meaningful Order — When Is It Valid?

Some business workflows genuinely want a "preferred record" among multiple matches, such as an active profile over an archived one. In that case, define explicit selection criteria:

1. Filter only valid statuses if schema/data supports it.
2. Sort order must be supported by the server/store with a deterministic tie-breaker key.
3. If two entries still share equal priority, return AMBIGUOUS rather than choosing arbitrarily.
4. Record the selection rationale for auditing.

Query method example:

~~~java
List<Person> findTop5ByDepartmentCodeOrderByUidAsc(
        String departmentCode);
~~~

This method limits results and requests ordering by `uid` as supported by the store. It suits sorted suggestion lists, **not proving** that a UID is unique.

Avoid writing:

~~~java
Person selected = matches.get(0);
~~~

unless results are sorted by explicit business rules and picking the first is specified behavior. LDAP result ordering must not be assumed stable if the application neither requests nor controls sorting.

## 13. Testing Cardinality and Unexpected Outcomes

A strong test suite must verify both **return contracts** and **a real directory**.

### 13.1. Unit tests for 0/1/N handling

If the service isolates cardinality decisions into a pure function:

~~~java
import java.util.List;
import java.util.Objects;

public final class Cardinality {
    private Cardinality() {}

    public enum Kind { NOT_FOUND, ONE, MULTIPLE }

    public static Kind classify(List<?> values) {
        Objects.requireNonNull(values, "values");
        if (values.isEmpty()) {
            return Kind.NOT_FOUND;
        }
        if (values.size() == 1) {
            return Kind.ONE;
        }
        return Kind.MULTIPLE;
    }
}
~~~

JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class CardinalityTest {

    @Test
    void classifiesNoMatch() {
        assertEquals(Cardinality.Kind.NOT_FOUND,
                Cardinality.classify(List.of()));
    }

    @Test
    void classifiesSingleMatch() {
        assertEquals(Cardinality.Kind.ONE,
                Cardinality.classify(List.of("lan")));
    }

    @Test
    void classifiesMultipleMatches() {
        assertEquals(Cardinality.Kind.MULTIPLE,
                Cardinality.classify(List.of("lan-a", "lan-b")));
    }
}
~~~

This function only classifies an **already obtained** list. It does not verify search completion, ACLs, or server size limits; if the query throws an exception, never pass a partial list into this function and label it NOT_FOUND.

### 13.2. Testing repository methods

Suppose the repository is:

~~~java
public interface PersonRepository extends LdapRepository<Person> {
    List<Person> findByUid(String uid);
    Optional<Person> findByEmployeeNumber(String employeeNumber);
}
~~~

With a controlled test fixture:

| Data in test OU | Method call | Expectation |
| --- | --- | --- |
| No matching UID | `findByUid("unknown")` | Empty list. |
| One entry UID=lan | `findByUid("lan")` | Single-element list. |
| Two UID=lan entries in two OUs | `findByUid("lan")` with appropriate base | Two-element list if both lie within scope/ACLs. |
| No matching employeeNumber | `findByEmployeeNumber("E-404")` | `Optional.empty()`. |
| One unique employeeNumber | `findByEmployeeNumber("E-100")` | Present `Optional`. |
| Two entries with same employeeNumber | `findByEmployeeNumber("E-100")` | `IncorrectResultSizeDataAccessException`. |

Repository tests should run against a configured test directory or test container; do not assume a mocked repository proves server matching rules or ACLs.

Integration test example with fixtures loaded into a **dedicated test OU**:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.IncorrectResultSizeDataAccessException;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("ldap-test")
@EnabledIfEnvironmentVariable(
        named = "LDAP_INTEGRATION_TEST", matches = "true")
class PersonRepositoryCardinalityIT {

    @Autowired
    PersonRepository repository;

    @Test
    void optionalIsEmptyWhenNoEntryMatches() {
        assertTrue(repository.findByEmployeeNumber("E-NOT-FOUND").isEmpty());
    }

    @Test
    void optionalRejectsDuplicateEmployeeNumber() {
        // Test fixture has two entries with different DNs sharing employeeNumber=E-DUP.
        assertThrows(IncorrectResultSizeDataAccessException.class,
                () -> repository.findByEmployeeNumber("E-DUP"));
    }
}
~~~

This test requires the `E-DUP` fixture to exist within the base/scope actually queried by the repository; the two entries must have distinct DNs yet share the same `employeeNumber`. Never run against a production directory or delete data outside the test OU. When a test returns empty unexpectedly, verify fixture, base DN, scope, and ACLs before blaming the query method.

### 13.3. Testing `LdapTemplate.searchForObject` and `search`

| Entry count in fixture | API | Expectation |
| --- | --- | --- |
| 0 | `search(query, mapper)` | Empty list if search completes normally. |
| 1 | `search(query, mapper)` | One-element list. |
| 2 | `search(query, mapper)` | Two-element list. |
| 0 | `searchForObject(query, mapper)` | `IncorrectResultSizeDataAccessException`. |
| 1 | `searchForObject(query, mapper)` | Returns single object. |
| 2 | `searchForObject(query, mapper)` | `IncorrectResultSizeDataAccessException`. |

### 13.4. Test matrix for unexpected data

| Scenario | Data/setup | Expected outcome |
| --- | --- | --- |
| Missing `mail` | Entry has no `mail`. | Mapper returns null if optional; if required, reports INVALID_DATA. |
| Missing `uid` | Entry has no `uid`. | Cannot build valid Person; reports data quality/mapping error. |
| Multiple `telephoneNumber`s | Attribute has two values. | Mapper keeps both if DTO supports collections. |
| Binary attribute | `objectGUID` or photo. | Do not coerce via `toString()`; handle `byte[]`. |
| Wrong `objectClass` | Entry is a group or device. | Filter excludes out-of-scope entries; mapper verifies schema/type. |
| Duplicate UID | Two OUs have the same UID. | Cardinality MULTIPLE; do not pick the first item. |
| Case/matching rule | UID differs by letter case. | Record behavior per server matching rule/schema. |
| Rename/move | Old DN gone, new DN exists. | Lookup of old DN fails; search by stable identifier can find new DN. |
| Wrong Base DN | Test OU does not exist. | Classify base/name error per API/provider, do not assume filter mismatch. |
| Missing ACL | Reader lacks search/read rights. | Distinguish access error/attribute visibility from NOT_FOUND. |
| Referral | Query crosses partition with referral. | Per policy; partial results must not report full success. |
| Size/time limit | Fixture/query exceeds test policy. | FAILED/PARTIAL; do not treat received count as total. |
| Server disconnected | Drops mid-search. | Infrastructure error; bounded retry if appropriate. |
| Mapper exception | Wrong entry type or missing required field. | Scan/search fails per contract; never ignore silently. |

### 13.5. Filter injection test

Test input:

~~~text
lan*)(|(uid=*))
~~~

When using `LdapQueryBuilder.where("uid").is(input)`, the value must be encoded as an assertion value without altering filter structure. Also test special RFC 4515 characters such as `*`, `(`, `)`, `\`, and NUL (if validation permits strings reaching the builder layer). Never write manual string-replace escaping.

## 14. Observing and Operating Search Outcomes

To spot duplicate data or anomalous errors in production, record cardinality metrics safely:

| Metric/log field | Meaning | Notes |
| --- | --- | --- |
| `ldap.search.duration` | Search latency. | Track p50/p95/p99. |
| `ldap.search.result_count` | Entries received in a completed search. | Never label as total if bounded/partial. |
| `ldap.search.outcome` | `NOT_FOUND`, `FOUND`, `MULTIPLE`, `PARTIAL`, `FAILED`. | Low-cardinality enum. |
| `ldap.search.duplicate_detected` | Count of occurrences matching two or more entries. | Tracks data quality bugs. |
| `ldap.search.mapping_failures` | Mapper/schema/data quality errors. | Never log full entries. |
| `ldap.search.access_denied` | ACL/authorization errors. | Separate HTTP caller from LDAP bind identity. |
| `ldap.search.referral_partial` | Search hit referral/partial state. | Records completeness status. |
| `ldap.search.limit_exceeded` | Server time/size/admin limit. | Never convert into NOT_FOUND. |

Never attach `uid`, email, DN, or raw filters as metric labels. They have high cardinality and expose personal data or directory structure. When investigating a specific request, use a correlation ID and access-restricted logs; mask or hash identifiers per organizational policy.

### 14.1. Safe result log example

~~~json
{
  "event": "ldap_search_completed",
  "operation": "find_person_by_uid",
  "base_alias": "employees",
  "scope": "SUBTREE",
  "result_count": 2,
  "outcome": "MULTIPLE",
  "elapsed_ms": 37,
  "correlation_id": "req-83ac"
}
~~~

This is an illustrative log sample. Omit full DNs/UIDs and entry payloads from default logs. When multiple results occur, log outcome MULTIPLE and emit a duplicate-data remediation event; never dump every attribute of both people just to report the error.

## 15. Case Study Exercise

An HR system uses Spring Data LDAP to look up employees by `employeeNumber`. The directory has base `dc=corp,dc=example`:

~~~text
dc=corp,dc=example
├── ou=employees
│   ├── uid=lan
│   │   ├── employeeNumber: E-100
│   │   └── mail: lan@example.org
│   └── uid=minh
│       └── employeeNumber: E-101
└── ou=contractors
    └── uid=lan-old
        └── employeeNumber: E-100
~~~

Current service:

~~~java
Person findEmployee(String employeeNumber) {
    return repository.findByEmployeeNumber(employeeNumber)
            .orElse(null);
}
~~~

The team discovers that some requests return the wrong person because `employeeNumber` `E-100` appears twice across two OUs. Other entries lack `mail`, and searches sometimes return partial results when the directory refers to the contractor partition.

**Questions:**

1. Why does `Optional<Person>` not automatically resolve duplicates?
2. With a repository query method returning `Optional`, what happens when two entries exist?
3. Which base DN and scope should be chosen if the use case searches only permanent employees? What if contractors are needed too?
4. Write a query returning `List<Person>` and show how to detect 0/1/N.
5. When you only need to know whether duplicates exist, why is `countLimit(2)` suitable?
6. If you want to require exactly one entry and treat both 0 and many as errors, which `LdapTemplate` API should you use?
7. If 0 results is normal while duplicates are an error, which `LdapRepository` API should you use?
8. `mail` is absent on an entry: when should the mapper return `null`, and when should it report `INVALID_DATA`?
9. The `telephoneNumber` attribute has multiple values: how should the mapper represent them?
10. The search encounters `PartialResultException` while following a referral: may it return an empty list and conclude the employee does not exist?
11. How do you distinguish an unauthorized caller from a bind account lacking read permission?
12. Propose how to detect, fix, and prevent duplicate `employeeNumber` values in the provisioning workflow.

**Answer hints:**

- `Optional` expresses only 0 or 1 result; when multiple exist, Spring Data LDAP throws `IncorrectResultSizeDataAccessException`.
- When searching only permanent employees, use base `ou=employees`. If contractors are needed, widen scope deliberately and handle duplicate identifiers across OUs.
- `List` lets you classify 0/1/N; `countLimit(2)` suffices to prove at least two exist without loading all duplicates.
- `LdapTemplate.searchForObject` requires exactly one and throws if 0 or many; `LdapRepository.findOne(query)` returns empty `Optional` on 0 and throws on many.
- If `mail` is optional, return `null`; if business rules/schema require it, report `INVALID_DATA`. Multiple phones should use `List`.
- Partial results do not prove nonexistence; mark `PARTIAL`/`FAILED` and investigate referrals.
- Spring Security validates caller/tenant; LDAP ACLs govern the service bind identity.
- Enforce uniqueness via constraints/overlays or provisioning checks across all managed naming contexts, backed by reconciliation using a stable ID.

## 16. Key Takeaways

**LDAP search results must be handled according to cardinality and completion status.** `LdapTemplate.search` returns a list for handling 0/1/N; `searchForObject`/`searchForContext` require exactly one and throw `IncorrectResultSizeDataAccessException` for 0 or many; `LdapRepository.findOne(query)` returns `Optional.empty()` for 0, the entry for 1, and throws a cardinality exception for many. Query methods returning `List` handle multiple results, whereas `Optional` implies at most one.

Never pick the first element to hide duplicates. Never treat ACL errors, referrals, timeouts, size limits, mapper failures, or partial results as `NOT_FOUND`. Define base/scope/filter/`objectClass` accurately, map missing and multi-valued attributes per schema, use stable identifiers for synchronization, and test against a real directory. When search contracts are explicitly encoded in return types and service states, applications avoid selecting the wrong identity and surface data anomalies clearly.

### References

- [Spring Data LDAP — Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html)
- [Spring Data LDAP — Defining Query Methods and Limiting Results](https://docs.spring.io/spring-data/ldap/reference/repositories/query-methods-details.html)
- [Spring Data LDAP API — LdapRepository](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/LdapRepository.html)
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP Reference — Query Builder](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/)
- [RFC 4511 — LDAPv3 Protocol and Search Operation](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4515 — LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515)
