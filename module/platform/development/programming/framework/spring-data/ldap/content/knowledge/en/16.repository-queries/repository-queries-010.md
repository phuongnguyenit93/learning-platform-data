# Choosing Single vs. Collection Return Types and Handling Result Size Errors

In the **Repository Queries** chapter of **SPRING_DATA_LDAP**, a repository method does more than specify search criteria—it also declares a **contract on how many entries may be returned**. When looking up an employee by UID, an application typically expects zero or exactly one entry. When listing people in a department, it expects zero, one, or many entries. Choosing **Optional<Person>** vs. **List<Person>** is therefore a business-correctness decision, not a matter of Java syntax preference.

For example, **uid** may be designated unique under **ou=people**. If a UID lookup returns two entries, it signals a data or search-scope defect. If the repository returns **List<Person>** and code grabs the first element, the application can silently pick the wrong person. Conversely, if a query by **departmentNumber** uses **Optional<Person>**, a department with multiple employees triggers a result-size error.

Spring Data LDAP provides familiar Spring Data return types alongside LDAP-specific methods like **LdapRepository.findOne(LdapQuery)** and **findAll(LdapQuery)**. Single-result return types express at most one entry; collection types express zero or more entries. When a single-result query matches multiple entries, Spring Data throws **IncorrectResultSizeDataAccessException** instead of arbitrarily choosing one.

**Goal:** understand LDAP query cardinality; pick **Optional<T>**, **T**, or **List<T>** to match business contracts; distinguish not-found from duplicates and directory errors; handle **IncorrectResultSizeDataAccessException**; use **findOne**/**findAll** with **LdapQuery**; scope uniqueness by base DN and search scope; avoid masking duplicates with **First**/**Top**; and test 0, 1, and many-entry cases as well as search errors.

## 1. Cardinality Is the Count of Entries Matching a Query

Cardinality describes how many entries an LDAP Search matches within the **selected base DN, scope, and filter**:

| Cardinality | Meaning | Example |
| --- | --- | --- |
| **0** | No matching entry within the query scope | UID `lan` does not exist under `ou=people` |
| **1** | Exactly one matching entry | Only one employee has UID `lan` in the people branch |
| **More than 1** | Two or more matching entries | Two child OUs contain entries sharing UID `lan` |

This counts **entries**, not attribute values. One entry can hold multiple **mail**, **telephoneNumber**, or **member** values without increasing the Search's entry count. Conversely, two entries with different DNs both matching **(mail=shared@example.org)** have cardinality two even if each holds only one mail value.

### 1.1. The Same Filter Can Have Different Cardinality by Base/Scope

Suppose the directory contains:

~~~ldif
dn: uid=lan,ou=engineering,ou=people,dc=example,dc=org
objectClass: top
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen

dn: uid=lan,ou=contractors,ou=people,dc=example,dc=org
objectClass: top
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen (Contractor)
~~~

The filter **(uid=lan)** does not inherently guarantee uniqueness:

- Search base **ou=engineering,ou=people,...** with subtree scope returns one entry.
- Search base **ou=people,...** with subtree scope returns two entries.
- Search base **dc=example,dc=org** with subtree scope could return additional entries from other branches.

Therefore, whenever stating "UID is unique," specify **within which naming context / base DN and under what rules**.

### 1.2. Repositories Do Not Enforce Uniqueness Constraints on Attributes

Returning **Optional<Person>** does not turn an LDAP attribute into a unique constraint. It states that code expects at most one entry and Spring Data should throw an error if the query actually returns more.

Uniqueness must be enforced by directory/provisioning design or business rules, such as:

- Issuing unique UIDs across all of `ou=people`.
- Isolating tenants in separate naming contexts.
- Searching by both UID and tenant/OU.
- Using DNs or stable identifiers when business logic must target one exact entry.
- Running processes to detect and remediate duplicate data.

Never assume uniqueness is guaranteed merely because "searches have only returned one result so far."

## 2. Choosing Return Types to Match Business Contracts

Three common choices:

| Return Type | When 0 Entries Match | When 1 Entry Matches | When Multiple Entries Match |
| --- | --- | --- | --- |
| **T** | Returns `null` | Returns entity | Throws `IncorrectResultSizeDataAccessException` |
| **Optional<T>** | `Optional.empty()` | `Optional.of(entity)` | Throws `IncorrectResultSizeDataAccessException` |
| **List<T>** | Empty list | Single-element list | Multi-element list |

For optional lookups by an expected unique identifier, **Optional<T>** is usually the clearest choice. For list queries, use **List<T>**. Avoid nullable **T** unless needed for legacy compatibility, since callers must remember to check for `null`.

### 2.1. Optional<T>: Zero or at Most One Entry

Example:

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    Optional<PersonEntry> findByLoginName(String loginName);
}
~~~

Method contract:

- No entry found: **Optional.empty()**.
- Exactly one entry found: `Optional` containing the entity.
- Multiple entries match: **IncorrectResultSizeDataAccessException**.

This fits well when `loginName` must identify at most one person within the repository's scope. `Optional` expresses the "absent" case explicitly and prevents callers from accidentally dereferencing `null`.

### 2.2. T: One Entity or Null

Example:

~~~java
public interface LegacyPersonRepository
        extends LdapRepository<PersonEntry> {

    PersonEntry findByLoginName(String loginName);
}
~~~

Type `T` assumes the same at-most-one cardinality:

- No entry: returns `null`.
- One entry: returns the entity.
- Multiple entries: throws **IncorrectResultSizeDataAccessException**.

Callers must check:

~~~java
PersonEntry person = repository.findByLoginName(loginName);
if (person == null) {
    // Not found.
}
~~~

For new code, prefer `Optional<T>` to make absence visible directly in the method signature. Never use numeric/boolean primitives or wrappers to represent a single entity lookup when the goal is actually finding an entry.

### 2.3. List<T>: Zero or Many Entries

Example:

~~~java
import java.util.List;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByDepartmentNumber(String departmentNumber);
}
~~~

Contract:

- No entry: empty list.
- One entry: list with one element.
- Multiple entries: list containing the matching entries.

This is the right choice for queries by department, group, status, or any non-unique attribute.

Never return `null` to indicate "no results" from a collection method. Callers should receive an empty list and check with **isEmpty()**.

## 3. Complete Entity and Repository Example

A straightforward entity:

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
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String loginName;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    @Attribute(name = "departmentNumber")
    private String departmentNumber;

    public PersonEntry() {}

    public Name getDn() {
        return dn;
    }

    public String getLoginName() {
        return loginName;
    }

    public String getCommonName() {
        return commonName;
    }

    public String getEmail() {
        return email;
    }

    public String getDepartmentNumber() {
        return departmentNumber;
    }
}
~~~

Repository declaring two distinct contracts:

~~~java
import java.util.List;
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    // loginName is designated unique within the people scope.
    Optional<PersonEntry> findByLoginName(String loginName);

    // A department can have multiple employees.
    List<PersonEntry> findByDepartmentNumber(String departmentNumber);

    // Emails may be shared in legacy imported data.
    List<PersonEntry> findByEmail(String email);
}
~~~

Property names in derived methods are the entity's Java property names. **@Attribute(name = "uid")** maps **loginName** to LDAP attribute **uid**; `findByLoginName` does not require an LDAP attribute named `loginName` in the schema.

This is an illustrative design contract. If a real system enforces unique emails, `Optional<PersonEntry>` can be chosen for email lookups once uniqueness rules and data hygiene are in place. Never deduce cardinality from an attribute name alone.

## 4. LdapRepository.findOne and findAll

Beyond derived query methods, **LdapRepository** offers LDAP-specific methods accepting **LdapQuery**:

- **findOne(LdapQuery)**: returns **Optional<T>**, expecting at most one entry; if multiple match, throws **IncorrectResultSizeDataAccessException**.
- **findAll(LdapQuery)**: returns **List<T>** containing matching entries.

Example:

~~~java
import java.util.List;
import java.util.Optional;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is("lan");

Optional<PersonEntry> one = personRepository.findOne(query);
List<PersonEntry> all = personRepository.findAll(query);
~~~

These two calls illustrate two different contracts. You do not need to run both for the same production request; pick the one matching business intent.

### 4.1. Using findOne When Multiple Results Signal a Data Error

If the application requires one person by login name:

~~~java
public PersonEntry requireUniquePerson(String loginName) {
    LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(loginName);

    return personRepository.findOne(query)
        .orElseThrow(() ->
            new PersonNotFoundException(loginName)
        );
}
~~~

Outcomes:

- Zero entries: `orElseThrow` raises the business not-found error.
- One entry: returns the entity.
- Multiple entries: `findOne` throws `IncorrectResultSizeDataAccessException`; `orElseThrow` is never reached.

Never catch the result-size exception and return `Optional.empty()`. Doing so turns a duplicate-data bug into "not found," hiding the root cause.

### 4.2. Using findAll When Multiple Results Are Expected

~~~java
public List<PersonEntry> findPeopleInDepartment(String departmentNumber) {
    LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson")
        .and("departmentNumber").is(departmentNumber);

    return personRepository.findAll(query);
}
~~~

No employees in the department returns an empty list. One or more employees are valid results.

## 5. Handling All Three Cases: 0, 1, and Multiple Entries

Some use cases must clearly distinguish:

- Does not exist.
- Exists uniquely.
- Duplicated data requiring investigation.

For identity lookups, **findOne** is the direct approach:

~~~java
import org.springframework.dao.IncorrectResultSizeDataAccessException;

public PersonEntry lookupUniqueLogin(String loginName) {
    try {
        return personRepository.findOne(buildLoginQuery(loginName))
            .orElse(null);
    } catch (IncorrectResultSizeDataAccessException ex) {
        throw new DuplicateDirectoryIdentityException(
            "Login name is not unique in the configured search scope",
            ex
        );
    }
}
~~~

In this example:

- `null` is returned only when the Search succeeded with zero matching entries.
- One entry is returned when unique.
- Multiple entries map to the domain exception **DuplicateDirectoryIdentityException**.
- Connection, TLS, Bind, ACL, or timeout errors continue propagating as dependency failures rather than turning into not-found.

The domain exception name is illustrative; you can also let `IncorrectResultSizeDataAccessException` propagate at the service layer if no custom abstraction is needed.

### 5.1. When You Need to Classify Counts Yourself

If you need the full list to display or audit match counts, use `findAll`:

~~~java
List<PersonEntry> matches =
    personRepository.findAll(buildLoginQuery(loginName));

if (matches.isEmpty()) {
    // 0 entries
} else if (matches.size() == 1) {
    // Exactly 1 entry
    PersonEntry person = matches.get(0);
} else {
    // Multiple entries: ambiguous data
}
~~~

This is straightforward, though it may load all results if the search scope is too broad. For large datasets, narrow base/scope/filter and use search limits verified against your server/provider. If the server reports a size limit or partial results, never treat the received list as the complete cardinality.

### 5.2. Limiting to Two Results to Detect Duplicates

Logically, if the goal is merely distinguishing 0, 1, or "at least 2," at most two entries are needed:

~~~java
LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .countLimit(2)
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is(loginName);
~~~

**countLimit(2)** asks the server to cap returned entries. Verify how **SizeLimitExceededException** / partial results behave in your Spring LDAP, JNDI provider, and LDAP server. When the limit is reached and the provider throws an error with partial results, handle that contract explicitly rather than catching it and assuming a complete list.

For most single-entry lookups, **findOne(LdapQuery)** already expresses the intent cleanly and fails on duplicates. Use `countLimit` manually only when tuning search cost and after verifying server semantics.

## 6. Not Found Differs from Query Errors

**Optional.empty()** or an empty list is meaningful only when the Search completed successfully with no matching entries in scope.

| Situation | Is It "Not Found"? | How to Handle |
| --- | --- | --- |
| Search succeeds, 0 entries | Yes | Return empty / NotFound per contract |
| Search succeeds, 1 entry | No | Return the entity |
| Search succeeds, multiple entries for single-result type | No | Handle duplicate / cardinality violation |
| Service Bind fails | No | Handle credential / dependency error |
| TLS handshake fails | No | Handle certificate / transport error |
| Search times out | No | Dependency timeout |
| Base DN does not exist | Not necessarily | Misconfigured base or directory topology |
| ACL denies Search | No | Service account lacks permissions |
| Server returns size limit / partial result | Inconclusive | Handle partial / limit explicitly |
| Unresolved referral | Inconclusive across whole tree | Define referral policy / topology |

An empty Search does not prove an entry exists nowhere in the directory. It might sit outside the base DN, outside the scope, in another naming context, or hidden behind ACLs.

### 6.1. Never Catch All Exceptions and Return Empty

Avoid:

~~~java
public Optional<PersonEntry> findSafely(String uid) {
    try {
        return repository.findByLoginName(uid);
    } catch (Exception ex) {
        return Optional.empty();
    }
}
~~~

This code turns timeouts, TLS failures, Bind failures, ACL denials, and duplicate results into "not found." Callers cannot distinguish a non-existent user from a broken directory.

Catch the specific exception at the appropriate layer. Convert only cardinality errors to duplicate-data errors, and only successful empty Searches to not-found.

## 7. Choosing Return Types by Use Case

| Use Case | Suggested Return Type | Reason |
| --- | --- | --- |
| Look up a person by unique login name | **Optional<PersonEntry>** | 0 or 1; duplicates must be caught |
| Require an entry that must exist | **Optional<PersonEntry>** on repository | Separates data access from use-case requirement checks |
| List employees by department | **List<PersonEntry>** | 0..N is normal |
| Find groups containing a member | **List<GroupEntry>** | A user may belong to many groups |
| Look up emails that may be shared | **List<PersonEntry>** | Does not assume unique email |
| Check whether at least one entry exists | **boolean/exists query** if supported by store | Avoids loading entities |
| Count entries | **numeric/count query** if supported by store | Avoids mapping full entities |
| Fetch one ordered result per business rule | **single type with explicit limit/order** | Only when "first" has business meaning |

Never pick `Optional` merely because an API controller expects one object. First verify how many LDAP entries can legitimately match.

## 8. First/Top Is Not a Uniqueness Check

Spring Data supports limiting keywords like **First** and **Top** in query method names. Example:

~~~java
List<PersonEntry> findTop2ByDepartmentNumber(
    String departmentNumber
);
~~~

These keywords cap how many results are returned. They are useful when business logic wants a bounded subset, but they **do not prove data uniqueness**.

### 8.1. Why findFirstByUid Can Mask Duplicate Data

Suppose two entries exist:

~~~text
uid=lan,ou=engineering,ou=people,dc=example,dc=org
uid=lan,ou=contractors,ou=people,dc=example,dc=org
~~~

With **findFirstByLoginName("lan")**, the application receives only whichever entry happens to come first from the query/provider. Without explicit ordering, never assume which entry appears first. Even with ordering, the method still hides the fact that multiple entries share the same UID.

For login identities, the right approach is usually:

- Use `Optional<PersonEntry>` or `findOne(query)`.
- Let duplicates trigger `IncorrectResultSizeDataAccessException`.
- Fix the duplicate data or narrow the scope via valid tenant/base DNs.

### 8.2. When Are First/Top Reasonable?

For example, when business logic wants at most the three newest employees in a department:

~~~java
List<PersonEntry> findTop3ByDepartmentNumberOrderByCreateTimestampDesc(
    String departmentNumber
);
~~~

The intent here is taking a capped subset, not proving the department only has three people. Verify `createTimestamp` property mapping, sorting support, and derived query syntax in your Spring Data LDAP version. Never rely on default LDAP search order; if order matters, declare it explicitly and verify store support.

## 9. exists/count Do Not Replace Single Queries When You Need the Entity

Some repository infrastructures support subjects like **exists…By** and **count…By**. Conceptual example:

~~~java
boolean existsByLoginName(String loginName);
long countByDepartmentNumber(String departmentNumber);
~~~

Meaning:

- `exists` answers whether at least one entry matches.
- `count` answers how many entries match.

Neither returns the entity, nor does a `true` boolean prove "exactly one entry." If `existsByLoginName` returns `true`, there may be one or many entries.

Never write two separate calls `existsByUid(uid)` followed by `findByUid(uid)` when your goal is fetching the entity. Between the two queries, the directory can change, and the extra round trip adds latency. Use a single query with the right cardinality contract.

Store-specific support for subject keywords varies by version. Check the Spring Data LDAP docs for your exact version before using `exists`, `count`, `Top`, `First`, `Distinct`, or other wrapper types.

## 10. @Query Must Also Declare the Right Cardinality

When derived queries are not expressive enough, **@Query** lets you write an LDAP filter:

~~~java
import java.util.List;
import java.util.Optional;
import org.springframework.data.ldap.repository.Query;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    @Query("(&(objectClass=inetOrgPerson)(uid=:uid))")
    Optional<PersonEntry> findUniqueByUid(String uid);

    @Query("(&(objectClass=inetOrgPerson)(departmentNumber=:department))")
    List<PersonEntry> findPeopleByDepartment(String department);
}
~~~

The same filter can still match 0, 1, or many entries. The return type governs how the framework enforces cardinality:

- `Optional<PersonEntry>`: at most one; more than one throws an error.
- `List<PersonEntry>`: 0..N.

### 10.1. Named and Positional Parameters

Spring Data LDAP supports **:**-prefixed named parameters and positional parameters like **?0**, **?1**, … in **@Query**. Named parameters are usually easier to read when a method takes multiple arguments:

~~~java
@Query("(&(objectClass=inetOrgPerson)(uid=:uid)(mail=:email))")
Optional<PersonEntry> findByUidAndEmail(
    String uid,
    String email
);
~~~

Ensure parameter names are preserved by your build/runtime configuration. When explicit parameter naming is needed, use **@Param** according to your Spring Data Commons version.

### 10.2. Parameter Encoding and SpEL

Per Spring Data LDAP documentation:

- Parameters in string-based `@Query` are encoded per RFC 2254.
- A custom encoder can be specified via `@LdapEncode` for parameters needing custom encoding.
- `@LdapEncode` does not apply to derived queries or Value Expressions.
- Values injected via SpEL/property placeholders are not automatically RFC 2254-encoded; ensure proper escaping explicitly, e.g., using an appropriate `LdapEncoder`.

Never concatenate raw usernames or emails into filter strings. LDAP filter syntax and DNs have separate escaping rules; filter encoding is not DN escaping.

## 11. Search Scope Determines Uniqueness

To assess whether a single-result method makes sense, check:

1. `@Entry.base` or configured search base.
2. Search scope: `OBJECT`, `ONELEVEL`, or `SUBTREE`.
3. `objectClass` conditions and filter criteria.
4. Naming context / tenant accessed by the repository.
5. Uniqueness rules enforced by directory/provisioning.

Example:

~~~text
Base:  ou=people,dc=example,dc=org
Scope: SUBTREE
Filter: (&(objectClass=inetOrgPerson)(uid=lan))
~~~

`Optional<PersonEntry>` is valid only if at most one entry across that entire subtree has UID `lan`. If UIDs are unique only within each OU, this query can match multiple entries. In that case, add an OU/tenant criterion or set the base DN from the authenticated context.

### 11.1. Never Use Filters to Paper Over Wrong Namespaces

If an application searches by UID across multiple tenants without supplying tenant/base context, switching to `findFirstByUid` does not fix the data model—it only hides the ambiguity.

Choose one of these strategies:

- Dedicated repository / `ContextSource` per naming context.
- Base DN derived from the authenticated tenant context.
- Filter adding a namespace/tenant attribute if supported by schema.
- Directory-wide unique identifiers enforced by provisioning.

Never allow clients to supply arbitrary base DNs or raw filters to pick directory scope.

### 11.2. Matching Rules and Duplicate Values

Two values that look different visually may match identically on the server; the attribute schema's matching rule decides semantics (such as case-ignore equality, case-exact equality, or specialized rules).

Never lowercase or trim values yourself to "guarantee uniqueness" without knowing the matching rule. Query cardinality is governed by what the server returns, not by Java string comparisons.

## 12. Cardinality and Multi-Valued Data

LDAP can store multiple values in a single attribute:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
mail: lan@example.org
mail: lan.nguyen@example.org
~~~

This is still **one entry**. If Search `(uid=lan)` returns this entry, cardinality is one even though `mail` has two values.

Conversely:

~~~ldif
dn: uid=lan,ou=engineering,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan

dn: uid=lan,ou=contractors,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
~~~

These are two distinct entries matching the same UID. A single-result return type catches this cardinality error.

When mapping a multi-valued attribute to a collection on an entity, check field types and Spring LDAP ODM capabilities in your version. Do not assume having a collection field means the repository method must return `List<Entity>`.

## 13. Handling IncorrectResultSizeDataAccessException

**IncorrectResultSizeDataAccessException** signals that an operation expected a specific result count that was not met. For single-result query methods, the usual cause is more than one matching entry.

### 13.1. Handling at the Service Boundary

~~~java
import org.springframework.dao.IncorrectResultSizeDataAccessException;
import org.springframework.stereotype.Service;

@Service
public class PersonLookupService {
    private final PersonRepository repository;

    public PersonLookupService(PersonRepository repository) {
        this.repository = repository;
    }

    public PersonEntry getByLoginName(String loginName) {
        try {
            return repository.findByLoginName(loginName)
                .orElseThrow(() ->
                    new PersonNotFoundException(loginName)
                );
        } catch (IncorrectResultSizeDataAccessException ex) {
            throw new DuplicateDirectoryIdentityException(
                "Login name resolves to multiple LDAP entries",
                ex
            );
        }
    }
}
~~~

The service layer translates persistence exceptions into domain exceptions so APIs or jobs handle them consistently. Never pick an arbitrary entry when duplicates exist.

### 13.2. Never Expose Detailed Errors to End Users

In public APIs, avoid leaking full DNs of duplicate entries or personal info in exception messages. Instead:

- Return a generic error such as "Unable to uniquely identify account."
- Log internally under access controls with a correlation ID.
- Alert operations teams about data quality issues.
- Record detailed DNs/identifiers in an authorized audit channel if policy allows.

Never log passwords, Bind credentials, or full sensitive attributes while diagnosing duplicates.

### 13.3. Duplicate Identities in Authentication Flows

If a login UID matches multiple entries:

1. Do not pick the first entry.
2. Do not attempt sequential Binds with the user's password across all entries.
3. Do not choose an entry based on server return order.
4. Halt authentication and log a configuration/data error.
5. Fix uniqueness or naming contexts.

Trying Binds across multiple DNs can increment lockout counters, produce inconsistent account behavior, and leak information. Identities must resolve uniquely before authentication.

## 14. When to Use Optional vs. List?

Ask in order:

**Question 1: Does business logic allow multiple entries to match?**

- Yes: use `List<T>` or a store-supported collection type.
- No: move to question 2.

**Question 2: Is "not found" a normal outcome?**

- Yes: use `Optional<T>`.
- No: still use `Optional<T>` on the repository and translate empty into a not-found error in the service.

**Question 3: If multiple entries exist, is that an error or should one ordered entry be picked?**

- An error: use a single-result query so the framework flags duplicates.
- Picking the first ordered entry fits business intent: use explicit limits/ordering and verify store semantics.

### 14.1. Decision Table

| Need | Return Type | Rule |
| --- | --- | --- |
| May not exist, but if present must be unique | `Optional<T>` | Duplicates are errors |
| Must exist and must be unique | `Optional<T>` on repository | Service converts empty to not-found |
| May match multiple entries, including zero | `List<T>` | Empty list is valid |
| Only need to know if any exists | `boolean/exists` if supported | Do not use to fetch entities |
| Need a count | `long/count` if supported | Does not prove identity uniqueness |
| Need an ordered subset | `List<T>` with limit/order | Do not use to detect global duplicates |

## 15. Testing Cardinality Against an LDAP Directory

Unit tests mocking a repository can verify how a service handles `Optional.empty()` or exceptions. Only integration tests prove base DN, scope, schema, filters, and the server yield the expected cardinality.

### 15.1. Seeding Test Data

~~~ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
departmentNumber: D01

dn: uid=nam,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: nam
cn: Nam Tran
sn: Tran
mail: nam@example.org
departmentNumber: D01

dn: uid=mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Mai Pham
sn: Pham
mail: mai@example.org
departmentNumber: D02
~~~

To test duplicate UIDs across a subtree, add a child OU and a duplicate entry:

~~~ldif
dn: ou=contractors,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: contractors

dn: uid=lan,ou=contractors,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen Contractor
sn: Nguyen
mail: lan.contractor@example.org
departmentNumber: D03
~~~

This test data illustrates how a UID can be unique within a narrow branch yet duplicated across a broader subtree.

### 15.2. Test Matrix

| ID | Data / Query | Return Type | Expectation |
| --- | --- | --- | --- |
| C01 | Non-existent UID | `Optional<Person>` | `Optional.empty()` |
| C02 | UID with exactly one entry | `Optional<Person>` | Entity present |
| C03 | UID duplicated across two entries in scope | `Optional<Person>` | `IncorrectResultSizeDataAccessException` |
| C04 | Non-existent UID | `List<Person>` | Empty list |
| C05 | UID with one entry | `List<Person>` | Single-element list |
| C06 | UID duplicated across two entries | `List<Person>` | List of two entries |
| C07 | Department D01 | `List<Person>` | Two employees |
| C08 | Non-existent department | `List<Person>` | Empty list |
| C09 | Base DN is engineering OU | `Optional<Person>` | One entry if unique in branch |
| C10 | Base DN is people OU, subtree scope | `Optional<Person>` | Duplicate exception if UID collides |
| C11 | Narrow base DN, one-level scope | `Optional<Person>` | Does not find entries in deeper child OUs |
| C12 | Narrow base DN, subtree scope | `Optional<Person>` | Finds entries in child OUs too |
| C13 | Duplicate email | `List<Person>` | Returns all matching entries |
| C14 | Email designated unique, but duplicated in data | `Optional<Person>` | Duplicate exception |
| C15 | Multi-valued attribute on one entry | `Optional<Person>` | Still only one entry |
| C16 | Filter mismatching `objectClass` | `Optional<Person>` | Empty, if Search completes |
| C17 | Invalid Service Bind | Any | Dependency/authentication exception, not empty |
| C18 | ACL denies Search | Any | Access exception, not empty |
| C19 | Search timeout | Any | Timeout/dependency exception |
| C20 | Size limit / partial result | `List<Person>` | Do not treat partial as complete list |
| C21 | Unresolved referral | Any | Do not assume topology-wide uniqueness |
| C22 | Derived query on Java property | `Optional<Person>` | Maps property cleanly to LDAP attribute |
| C23 | `findOne(LdapQuery)` | `Optional<Person>` | 0/1; multiple entries throw duplicate exception |
| C24 | `findAll(LdapQuery)` | `List<Person>` | 0..N entries |
| C25 | Query with Top/First | Bounded collection | Do not use to prove uniqueness |
| C26 | Concurrent update/rename during Search | Any | Follow consistency/retry policy; never pick an arbitrary entry |

### 15.3. Repository Test Returning Optional

JUnit example:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.dao.IncorrectResultSizeDataAccessException;

class PersonRepositoryCardinalityTest {
    private PersonRepository repository;

    @Test
    void returnsEmptyWhenNoEntryMatches() {
        assertTrue(repository.findByLoginName("missing").isEmpty());
    }

    @Test
    void returnsEntityWhenExactlyOneEntryMatches() {
        var result = repository.findByLoginName("nam");

        assertTrue(result.isPresent());
        assertEquals("nam", result.get().getLoginName());
    }

    @Test
    void rejectsMultipleMatchingEntries() {
        assertThrows(
            IncorrectResultSizeDataAccessException.class,
            () -> repository.findByLoginName("lan")
        );
    }
}
~~~

This is an integration test skeleton. You must wire the Spring context, repository bean, test directory, and seed/cleanup data. The repository must be a real Spring bean—not a mock—to test Spring Data LDAP's cardinality enforcement.

### 15.4. Testing List Without Assuming Uniqueness

~~~java
@Test
void returnsAllEntriesForDepartment() {
    var people = repository.findByDepartmentNumber("D01");

    assertEquals(2, people.size());
    assertTrue(
        people.stream().allMatch(
            person -> "D01".equals(person.getDepartmentNumber())
        )
    );
}
~~~

Check both size and contents to confirm a collection method does not silently return just one entry.

## 16. Common Design Pitfalls

| Anti-pattern | Consequence | Resolution |
| --- | --- | --- |
| Using `Optional<T>` for department queries | Multiple employees throw an exception | Use `List<T>` |
| Using `List<T>` for unique UID lookup and taking index 0 | Hides duplicate data | Use `Optional<T>` / `findOne` |
| Using nullable `T` without null checks | NullPointerException or unclear absence handling | Prefer `Optional<T>` |
| Catching all exceptions and returning empty | Hides TLS/Bind/ACL/timeout/duplicates | Translate only valid business errors |
| Using `findFirstByUid` to dodge duplicates | Picks arbitrary entry, hides data-quality bugs | Enforce uniqueness and use single-result query |
| Treating `existsByUid` as a uniqueness guarantee | Boolean does not distinguish 1 from N | Use single-result query |
| Treating count + lookup as atomic | Directory can change between queries | Use a single suitable query and handle consistency |
| Failing to define base DN/scope | Same UID can collide in another branch | Lock down uniqueness scope |
| Confusing multiple `mail` values with multiple entries | Picks wrong return type | Separate attribute cardinality from entry cardinality |
| Treating empty Search as "does not exist anywhere in directory" | May sit outside base or be hidden by ACLs | Interpret not-found relative to query scope |
| Treating partial results as complete | Misses entries and misjudges uniqueness | Handle size/time limits and referrals |
| Using `Top1` during authentication | Can authenticate the wrong identity | Duplicates must fail closed |
| Skipping duplicate tests | Bugs surface only when real data collides | Seed two matching entries and assert the exception |

## 17. Checklist Before Declaring a Return Type

1. **Identify the result unit:** one LDAP entry or a set of entries?
2. **Determine business cardinality:** 0..1, 1..1, or 0..N?
3. **Choose the Java type:** `Optional<T>` for 0..1; `List<T>` for 0..N.
4. **Define uniqueness scope:** base DN, scope, tenant, and naming context.
5. **Check schema/matching rules:** which equality semantics does the attribute use?
6. **Separate entries from multi-valued attributes:** multiple emails do not equal multiple persons.
7. **Specify duplicate behavior:** exception, logging/auditing, and remediation.
8. **Never swallow errors:** Search failure/partial is not not-found.
9. **Use First/Top properly:** cap subsets, never prove uniqueness.
10. **Verify store-specific support:** query keywords and wrapper return types per version.
11. **Test 0/1/N:** including duplicates across subtrees and narrow bases.
12. **Test dependency failures:** Bind, ACLs, TLS, timeouts, referrals, and size limits.

## 18. Self-Check Questions

1. **What is LDAP query cardinality?** The number of entries matching a filter within the chosen base DN and scope.
2. **If one entry has two `mail` values, what is the cardinality of a UID search?** One entry, assuming only that entry matches.
3. **What does `Optional<T>` express?** Zero or at most one entry; multiple entries violate cardinality.
4. **What does `List<T>` express?** Zero, one, or many entries; zero matches returns an empty list.
5. **What does plain `T` return when nothing matches?** `null`; more than one entry throws `IncorrectResultSizeDataAccessException`.
6. **What does `LdapRepository.findOne(LdapQuery)` return?** `Optional<T>`, throwing `IncorrectResultSizeDataAccessException` if multiple entries match.
7. **What does `LdapRepository.findAll(LdapQuery)` return?** `List<T>`.
8. **Does `Optional.empty()` prove the directory is healthy?** Only if the Search succeeded; dependency errors must be thrown separately.
9. **Why shouldn't you take the first element of a `List` when looking up a UID?** It hides duplicate data and risks picking the wrong identity.
10. **Does `findFirstByUid` prove UIDs are unique?** No; it merely limits results.
11. **Does `existsByUid` distinguish one entry from many?** No; it only tells you at least one exists.
12. **Why do base DN and scope affect cardinality?** A wider subtree search can pick up duplicate entries in other OUs.
13. **Which exception represents duplicates in a single-result query?** `IncorrectResultSizeDataAccessException`.
14. **Should a duplicate exception be converted to not-found?** No; it is a data/uniqueness error, not absence.
15. **When should you use `List` for email lookups?** When emails can be shared or uniqueness is not enforced.
16. **If business rules require exactly one entry, what should happen when `Optional` is empty?** The service converts it to a not-found/domain error; duplicates are handled separately.
17. **Can partial results prove uniqueness?** No; incomplete results cannot establish true entry counts.
18. **Are Spring Data `@Query` parameters encoded?** String-based parameters are RFC 2254-encoded; SpEL/property placeholders require explicit escaping.
19. **Can `Top2` be used to detect duplicates?** It can limit results to see at least two, though you must verify server/provider size-limit and partial-result semantics.
20. **What is the most important test for an `Optional` lookup?** Seed two matching entries in scope and confirm the query throws a duplicate exception.

## References

- [Spring Data LDAP — Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html)
- [Spring Data LDAP — LdapRepository API](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/LdapRepository.html)
- [Spring Data LDAP — Repository Query Return Types](https://docs.spring.io/spring-data/ldap/reference/repositories/query-return-types-reference.html)
- [Spring Data LDAP — Repository Query Keywords](https://docs.spring.io/spring-data/ldap/reference/repositories/query-keywords-reference.html)
- [Spring LDAP — LdapQueryBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html)
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring Data Commons — Null Handling of Repository Methods](https://docs.spring.io/spring-data/commons/reference/repositories/null-handling.html)

**Takeaway:** Choose return types according to the entry count business logic permits. `Optional<T>` and `T` express at most one entry; more than one must be caught as a cardinality error. `List<T>` expresses zero or many entries, returning an empty list when none match. `findOne(LdapQuery)` and `findAll(LdapQuery)` provide the matching contracts on `LdapRepository`. Define uniqueness within the right base DN and scope, distinguish entry counts from attribute-value counts, never use `First`/`Top` to hide duplicates, and never turn Search errors into not-found. Test 0, 1, and many entries alongside ACL, TLS, timeout, and partial-result errors so repositories uphold the exact guarantees your application needs.
