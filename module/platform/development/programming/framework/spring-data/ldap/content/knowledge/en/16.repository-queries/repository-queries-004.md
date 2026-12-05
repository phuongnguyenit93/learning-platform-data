# Supported Presence, String Matching, and Comparison Keywords in Spring Data LDAP Repositories

When using **Spring Data LDAP**, you can declare methods on a repository interface instead of manually writing every LDAP search filter. Spring Data reads the method name, parses the **Java property names** and **query keywords**, and converts valid criteria into directory search conditions. This mechanism is called *derived query methods*.

This lesson focuses on three important groups when writing repository queries: checking **attribute presence/absence**; searching by **equality, negation, prefix, suffix, and substring**; and comparing **less than or equal / greater than or equal**. In particular, **not every keyword in Spring Data Commons is supported by Spring Data LDAP**: LDAP has its own filter syntax, schema, and matching rules, which differ from relational databases.

## 1. Learning Objectives

After this lesson, you will be able to:

- Write `findBy...` method names properly using **Java properties** mapped with `@Attribute`.
- Use `IsNull`/`IsNotNull` to check whether an LDAP attribute is absent or present.
- Use `StartingWith`, `EndingWith`, `Containing`, and `Like` properly without confusing them with SQL `LIKE` or regex.
- Understand `LessThanEqual`/`GreaterThanEqual` comparison keywords and the schema/matching rule conditions required for them to work meaningfully.
- Distinguish the **LDAP-specific** keyword table from the **generic** appendix in Spring Data Commons.
- Combine `And`/`Or`, evaluate query breadth, and use `@Query` or `LdapTemplate` when derived methods are unsuitable.
- Design tests against a real directory to verify results, escaping, and schema constraints.

## 2. Context: Entity and Repository

Suppose the directory has `inetOrgPerson` entries under `ou=people,dc=example,dc=com`, for example:

```ldif
dn: uid=alice,ou=people,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.com

dn: uid=bob,ou=people,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: bob
cn: Bob Tran
sn: Tran
```

Bob **does not have a `mail` attribute**. This illustrates the difference between an **absent** attribute and an attribute with a value.

Spring LDAP ODM maps entries to Java:

```java
package com.example.directory;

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
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    protected DirectoryPerson() {
        // For ODM mapping.
    }

    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
    public String getSurname() { return surname; }
    public String getEmail() { return email; }

    // Other getters/setters and constructors as needed by business logic.
}
```

Assuming `spring.ldap.base=dc=example,dc=com`, `@Entry(base="ou=people")` places the entity's entries under `ou=people` relative to the context. The attributes `cn`, `sn`, `uid`, and `mail` must all be permitted by the LDAP schema; `objectClass` and its parent classes determine validity, while access rights depend on the server.

Base repository:

```java
package com.example.directory;

import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
}
```

**Note:** `LdapRepository` for LDAP ODM takes **one** entity type parameter and uses `javax.naming.Name` as its ID. Do not declare `LdapRepository<DirectoryPerson, Long>` as seen in generic examples for other datastores.

## 3. How Does Spring Parse Method Names?

Example:

```java
List<DirectoryPerson> findByCommonNameStartingWith(String prefix);
```

Spring interprets it as:

1. `find...By` indicates this is a query method.
2. `CommonName` is the Java property `commonName` on `DirectoryPerson`.
3. `StartingWith` is the keyword requesting values that start with a given prefix.
4. `prefix` is the **data parameter**, not an attribute name or LDAP filter fragment.
5. ODM maps the `commonName` property to the LDAP attribute `cn`.

The filter semantics can be pictured as `(cn=Ali*)` when called with `"Ali"`. This is an **illustrative** expression: the actual executed query may include `objectClass`/base conditions and other parts added by the framework. Do not assert exact filter string equality in unit tests without pinning the library version and repository configuration.

**Important:** a method named `findByCnStartingWith` only makes sense if the entity **actually has a `cn` property**. In the entity above, the property name is `commonName`, while `cn` is the LDAP attribute name. Spring Data parses method names against the **Java model**, and does not automatically treat LDAP attribute names as Java properties.

## 4. Keyword Table Documented for Spring Data LDAP

The *Spring Data LDAP — Query Methods* documentation lists the following LDAP-specific keyword groups. The table below uses `commonName`/`email` from the sample entity and a hypothetical example attribute for the comparison group:

| Group | Keyword | Example Method | LDAP Semantics |
| --- | --- | --- | --- |
| Equality | No keyword (`Is`/`Equals` should be checked by version) | `findByUid(String uid)` | `(uid=alice)` |
| Value negation | `Not` | `findBySurnameNot(String sn)` | `(!(sn=Tran))` |
| Attribute present | `IsNotNull`, `NotNull` | `findByEmailIsNotNull()` | `(mail=*)` |
| Attribute absent | `IsNull`, `Null` | `findByEmailIsNull()` | `(!(mail=*))` |
| String pattern | `Like` | `findByCommonNameLike(String pattern)` | Matches LDAP pattern generated by the method/version. |
| Negated pattern | `NotLike`, `IsNotLike` | `findByCommonNameNotLike(String pattern)` | Negates the pattern condition. |
| Prefix | `StartingWith` | `findByCommonNameStartingWith(String prefix)` | `(cn=Ali*)` |
| Suffix | `EndingWith` | `findByCommonNameEndingWith(String suffix)` | `(cn=*Nguyen)` |
| Substring | `Containing` | `findByCommonNameContaining(String fragment)` | `(cn=*lic*)` |
| Less than or equal | `LessThanEqual` | `findByRankCodeLessThanEqual(String value)` | `(rankCode<=...)` if schema supports ordering. |
| Greater than or equal | `GreaterThanEqual` | `findByRankCodeGreaterThanEqual(String value)` | `(rankCode>=...)` if schema supports ordering. |

**Important note on comparison examples:** `rankCode` is only a **hypothetical custom attribute** with an ordering matching rule; it is **not present** on `DirectoryPerson` in section 2 and is not a standard default LDAP attribute. The two methods in the last rows can only be used after the directory defines the corresponding attribute type/ordering rule and the entity maps that property. Do not copy these two methods into the sample repository expecting the application to compile and run immediately.

The LDAP-specific documentation also describes combining conditions with `And` and `Or`. Conversely, Spring Data's general **Repository query keywords** appendix lists many keywords like `Between`, `In`, `Regex`, `Near`, `GreaterThan`, and `LessThan`. That general list is **not a guarantee** that LDAP supports all of them. For Spring Data LDAP, prioritize the LDAP-specific documentation and verify behavior in your project's version.

### 4.1. Why Are Examples in the Reference Table Sometimes Confusing?

Some rows in the LDAP reference documentation use placeholder names like `Firstname`, and illustrative method names do not always match cleanly across rows (for instance, `EndingWith`/`Containing` examples show the name `Like`). When applying them in your application, use the **keyword** matching your intent and the **real entity property**, such as `findByCommonNameEndingWith` and `findByCommonNameContaining`. Do not copy an apparently mismatched method name from the table if it contradicts your query intent.

## 5. Checking Presence: `IsNull` and `IsNotNull`

LDAP uses a **presence filter** to check whether an entry has an attribute:

```ldap
(mail=*)
```

Negating a presence filter indicates that the attribute is **absent** from the entry:

```ldap
(!(mail=*))
```

Repository declarations:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findByEmailIsNotNull();
    List<DirectoryPerson> findByEmailIsNull();

    // Equivalent shorter names per the keyword list:
    List<DirectoryPerson> findByEmailNotNull();
    List<DirectoryPerson> findByEmailNull();
}
```

With the sample data:

- `findByEmailIsNotNull()` returns Alice because Alice has `mail`.
- `findByEmailIsNull()` returns Bob because Bob does not have `mail`.

**Do not confuse LDAP `IsNull` with comparing against a stored `null` value on the server.** In the LDAP model, an attribute is typically **absent** rather than holding a Java `null`. ODM mapping a missing `mail` to `null` in Java is a consequence of the entry's state, not a filter comparing against the literal string `"null"`.

### Presence Is Not Empty-Value Validation

`(mail=*)` means the attribute is present; it does **not** check whether the email has a valid format, is deliverable, or is non-whitespace. Whether the server allows empty string values depends on the schema and provider. If a form requires a valid email, perform separate business validation.

Likewise, search results also depend on read permissions and directory policies. Never use a presence filter as a substitute for deciding whether a caller is authorized to view an email address.

## 6. Equality and Negation

Exact matching by attribute value:

```java
List<DirectoryPerson> findByUid(String uid);
List<DirectoryPerson> findBySurname(String surname);
List<DirectoryPerson> findBySurnameNot(String surname);
```

For example, `findByUid("alice")` has the logical condition `(uid=alice)`. `findBySurnameNot("Tran")` has the logical condition `(!(sn=Tran))`.

**Negation** requires careful thought: in LDAP, `(!(sn=Tran))` is not necessarily equivalent to `(sn=*)` AND `sn != Tran` as intuition from SQL might suggest. How LDAP combines negation, matching rules, and missing attributes can produce unexpected result sets. For `inetOrgPerson`, `sn` is typically required via inheritance from `person`, but for optional attributes you must explicitly decide whether entries missing the attribute should be included.

If you only want entries that have `mail` and do not equal a specific value, require **both presence and negation** at the filter level instead of relying solely on `Not`:

```ldap
(&(mail=*)(!(mail=blocked@example.com)))
```

The snippet above is only an illustrative filter; when email values come from a request, let the framework encode parameters rather than concatenating external data directly into a filter string.

## 7. String Searches: `StartingWith`, `EndingWith`, and `Containing`

With the Java property `commonName` mapped to LDAP `cn`:

```java
List<DirectoryPerson> findByCommonNameStartingWith(String prefix);
List<DirectoryPerson> findByCommonNameEndingWith(String suffix);
List<DirectoryPerson> findByCommonNameContaining(String fragment);
```

With sample values, the corresponding filter semantics are:

| Call | Filter Semantics | Example Matching Values |
| --- | --- | --- |
| `findByCommonNameStartingWith("Ali")` | `(cn=Ali*)` | `Alice Nguyen`, `Alicia Tran` |
| `findByCommonNameEndingWith("Nguyen")` | `(cn=*Nguyen)` | `Alice Nguyen` |
| `findByCommonNameContaining("lic")` | `(cn=*lic*)` | `Alice Nguyen` |

These patterns represent **substring searches**, not SQL `LIKE` or Java regex. The `*` in an LDAP substring filter matches any sequence of characters; `%` and `_` have no wildcard meaning like SQL `LIKE`.

Results do **not necessarily** match Java's `String.startsWith`/`String.endsWith`/`String.contains`: LDAP relies on the attribute's schema **matching rules** and how the server normalizes case, Unicode, and diacritics.

### 7.1. Combining Conditions with `And` and `Or`

Example for users with surname `Nguyen` and `cn` containing `Ali`:

```java
List<DirectoryPerson> findBySurnameAndCommonNameContaining(
        String surname, String fragment);
```

Filter semantics:

```ldap
(&(sn=Nguyen)(cn=*Ali*))
```

Another example — either surname `Nguyen`, or name starting with `Ali`:

```java
List<DirectoryPerson> findBySurnameOrCommonNameStartingWith(
        String surname, String prefix);
```

Logical semantics:

```ldap
(|(sn=Nguyen)(cn=Ali*))
```

When combining multiple `And` and `Or` operators, name methods so the logical structure stays clear and verify the actual query. For complex expressions, use `@Query` or `LdapTemplate` with a filter builder to control parentheses/grouping explicitly.

### 7.2. How Is the `Like` Keyword Different?

Spring Data LDAP lists `Like` (and `NotLike`/`IsNotLike`). `Like` does not mean the repository handles arbitrary SQL pattern syntax:

```java
List<DirectoryPerson> findByCommonNameLike(String pattern);
List<DirectoryPerson> findByCommonNameNotLike(String pattern);
```

Read `Like` as an **LDAP pattern query** whose behavior depends on how your library version transforms parameters, not a regex function or SQL `%` operator. The LDAP-specific documentation illustrates `Like` with equality-like syntax, whereas `StartingWith`/`EndingWith`/`Containing` clearly specify wildcard positions. Therefore, **prefer those three explicit keywords** whenever you only need prefix, suffix, or substring matching.

Never pass a client-constructed pattern (containing arbitrary `*`/`(`/`)` characters) straight into `Like` assuming it is harmless. Each query needs an **input contract**: if users may only enter literals, choose an API that builds and escapes filters properly; if users can choose search modes, the client should send a search-mode enum rather than raw LDAP filter fragments.

### 7.3. Remember That Wildcard `*` and Literal `*` Are Different

```text
(cn=Ali*)      searches for prefix Ali
(cn=*lic*)     searches for substring lic
(cn=*)         checks whether cn is present
(cn=\2a)       searches for a cn value containing the literal * character (equality)
```

`\2a` is the escaped form of `*` in LDAP filter syntax (RFC 4515 and RFC 2254 as referenced in Spring docs). If the application is building an **equality value**, a user-supplied `*` must be treated as a literal rather than turning the query into a presence filter. `@Query` and SpEL expressions have specific encoding rules; see section 10.

## 8. Order Comparisons: `LessThanEqual` and `GreaterThanEqual`

LDAP supports **less than or equal** and **greater than or equal** comparisons in filters, typically written as:

```ldap
(rankCode<=100)
(rankCode>=100)
```

This is a **syntax example on a hypothetical attribute**; do not assume `rankCode` exists in standard schemas or that every directory supports numeric comparison. Spring Data LDAP lists the keywords:

- `LessThanEqual`: requests a less-than-or-equal comparison.
- `GreaterThanEqual`: requests a greater-than-or-equal comparison.

Example in a system with an extended schema defining attribute type `rankCode` and an appropriate **ordering matching rule**:

```java
// Only use once DirectoryPerson maps the rankCode field,
// and objectClass/schema allow the attribute and support an ordering rule.
List<DirectoryPerson> findByRankCodeLessThanEqual(String boundary);
List<DirectoryPerson> findByRankCodeGreaterThanEqual(String boundary);
```

For these examples to actually work, **all four conditions** must hold:

1. The directory defines attribute type `rankCode` with an appropriate syntax and **ORDERING matching rule** (such as numeric or lexicographic order, depending on design).
2. The effective `objectClass` permits storing `rankCode` on the entry.
3. The Java entity declares the corresponding property and `@Attribute(name = "rankCode")`.
4. The server contains data and ACLs permitting the query, with parameter values conforming to the ordering rule's syntax.

Without an ordering matching rule, the server may reject the query or return unexpected results depending on server capabilities and policies. **Do not** infer numeric comparison just because Java passes an `Integer`, and do not assume `String` compares according to JVM `String.compareTo`.

### 8.1. Why Aren't `LessThan` and `GreaterThan` Listed as Default LDAP Keywords?

Basic LDAP filters define `<=` and `>=` operators; the LDAP-specific keyword documentation lists `LessThanEqual`/`GreaterThanEqual`, without promising strict `LessThan`/`GreaterThan` here. Although the Spring Data Commons appendix includes `LessThan`, `GreaterThan`, and `Between`, that does not prove they work in Spring Data LDAP.

If business logic needs **strictly less than**, you can analyze combining negation with inclusive comparison on an attribute that has an ordering rule, while being very careful about entries missing the attribute, matching rules, and LDAP semantics. Do not invent `findByRankCodeLessThan` simply because Spring Data JPA supports it.

## 9. Complete Repository Interface for Common Keywords

Once you understand each group's semantics, you can organize common queries directly in the repository:

```java
package com.example.directory;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    // Equality and negation:
    List<DirectoryPerson> findByUid(String uid);
    List<DirectoryPerson> findBySurnameNot(String surname);

    // Presence checks:
    List<DirectoryPerson> findByEmailIsNotNull();
    List<DirectoryPerson> findByEmailIsNull();

    // Substring variants:
    List<DirectoryPerson> findByCommonNameStartingWith(String prefix);
    List<DirectoryPerson> findByCommonNameEndingWith(String suffix);
    List<DirectoryPerson> findByCommonNameContaining(String fragment);

    // AND and OR:
    List<DirectoryPerson> findBySurnameAndCommonNameContaining(
            String surname, String fragment);
    List<DirectoryPerson> findBySurnameOrCommonNameStartingWith(
            String surname, String prefix);
}
```

Do not add the two `rankCode` ordering comparison methods to this interface because the sample entity **does not yet have** that attribute. `@Entry` defines the entity's object classes and base; repository methods define criteria over **Java properties**, removing the need to declare LDAP filters as strings for standard cases.

### 9.1. Calling from the Service Layer

```java
package com.example.directory;

import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class PeopleQueryService {
    private final DirectoryPersonRepository repository;

    public PeopleQueryService(DirectoryPersonRepository repository) {
        this.repository = repository;
    }

    public List<DirectoryPerson> findByPrefix(String prefix) {
        if (prefix == null || prefix.isBlank() || prefix.length() > 60) {
            throw new IllegalArgumentException("Invalid prefix");
        }
        return repository.findByCommonNameStartingWith(prefix);
    }

    public List<DirectoryPerson> findWithoutEmail() {
        return repository.findByEmailIsNull();
    }

    public List<DirectoryPerson> findExactUid(String uid) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
        return repository.findByUid(uid);
    }
}
```

`uid` is validated using an **illustrative** ASCII rule for the application; LDAP can support other values. Validation does not replace filter encoding, nor does it grant entry read permissions. For prefix searches on large directories, you may also need minimum length requirements and business result limits.

## 10. When Should You Use `@Query` or `LdapTemplate`?

Derived methods are convenient for short conditions. If you need to express a filter with special structure, mix presence with negation, or explicitly control base/scope/returned attributes, consider the two options below.

### 10.1. `@Query` for Application-Defined Filters

Example finding users who have an email that is not a blocked address:

```java
package com.example.directory;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;
import org.springframework.data.repository.query.Param;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    @Query("(&(mail=*)(!(mail=:blockedAddress)))")
    List<DirectoryPerson> findHasOtherEmail(
            @Param("blockedAddress") String blockedAddress);
}
```

**This is a standalone illustrative interface**—do not add a duplicate interface with the same name to a real project; add the new method to your existing repository interface.

With `@Query`, the Spring Data LDAP documentation states that string query parameters are encoded according to LDAP filter rules (citing RFC 2254). Therefore, use placeholders like `:blockedAddress` or `?0` rather than concatenating input strings into the filter. Filter syntax, attribute names, and operators are determined by **trusted code**.

**Important warning:** the documentation also notes that values inserted into filters via **SpEL expressions** or **property placeholders** are not automatically escaped by that mechanism. Never use SpEL for unvalidated input inside a filter assuming the framework protects you; encode values contextually with an appropriate mechanism, and never accept entire filter structures or attribute names from clients.

If custom encoding is needed for `@Query` parameters, Spring Data LDAP provides `@LdapEncode`, though it applies only to the corresponding query method **parameters**, not automatically to all derived queries or value expressions. Customize encoding only when you fully understand the encoding requirements and your library version.

### 10.2. `LdapTemplate` When Search Execution Needs Tuning

Spring LDAP's `LdapTemplate` lets you explicitly configure base, scope, returned attributes, and filter builders:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery ldapQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .attributes("uid", "cn")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("alice");

List<String> ids = ldapTemplate.search(
        ldapQuery,
        (AttributesMapper<String>) attrs ->
                attrs.get("uid").get().toString()
);
```

Here `ldapTemplate` is an `LdapTemplate` bean injected into the enclosing class, and the snippet illustrates the body of a search operation. `.is(...)` passes **values** through proper filter escaping instead of raw string concatenation. With `dc=example,dc=com` configured as the base, `base("ou=people")` is relative to `ContextSource`.

An ODM repository loads Java entities; `LdapTemplate` can also return lightweight DTOs fetching only `uid`/`cn`. Choose based on needs: derived queries for CRUD/domain access, `LdapTemplate` for read paths needing strict control over filters, scope, and projections.

## 11. Key Differences Between LDAP and JPA

| Aspect | Spring Data LDAP | Do Not Assume JPA Behavior |
| --- | --- | --- |
| Identity | Entries have a **DN**, typically mapped as `@Id Name dn`. | Do not assume an auto-incrementing `Long` key. |
| Property queries | Java property names map to LDAP attributes. | There are no SQL tables/columns in the JPA sense. |
| Presence | `(mail=*)` and negation for missing attributes. | There is no SQL `IS NULL` on rows/columns. |
| Substring | `*` is the wildcard in LDAP filters. | Do not use SQL `LIKE` symbols `%` or `_` directly. |
| Ordering | Requires an LDAP attribute type with an ordering matching rule. | Java `int`/`String` types do not guarantee valid comparisons on the directory. |
| Paging/sorting | Spring LDAP repositories do not support paging/sorting the way Spring Data JPA does. | Do not pass `Pageable`/`Sort` expecting SQL-equivalent behavior. |
| Authorization | Servers use LDAP ACLs; restrictions may apply to specific branches or attributes. | Not every repository query is allowed to read every entry. |

A keyword being recognized by the Spring Data parser does **not mean** the LDAP backend can execute it successfully for every attribute. For example, an ordering keyword that is valid at the API level still cannot produce valid semantics if the directory lacks an ordering matching rule for that attribute.

## 12. Testing with a Directory: Recommended Cases

A unit test calling a mocked repository only proves the service invokes the right method. To test real *derived queries*, you need integration tests against a dedicated test LDAP directory with a stable schema and fixtures.

Setup:

```text
ou=people,dc=example,dc=com
├── uid=alice    cn="Alice Nguyen"  sn="Nguyen"  mail="alice@example.com"
├── uid=alicia   cn="Alicia Tran"   sn="Tran"    no mail
└── uid=bob      cn="Bob Alice"     sn="Alice"   no mail
```

Suggested test matrix:

| Method | Input Data | Result Against Fixtures |
| --- | --- | --- |
| `findByEmailIsNotNull()` | No parameters | Alice. |
| `findByEmailIsNull()` | No parameters | Alicia and Bob. |
| `findByCommonNameStartingWith(...)` | `"Ali"` | Alice and Alicia. |
| `findByCommonNameEndingWith(...)` | `"Alice"` | Bob. |
| `findByCommonNameContaining(...)` | `"lic"` | Alice, Alicia, and Bob (depending on matching rule). |
| `findBySurnameNot(...)` | `"Tran"` | Alice and Bob per sample data. |
| `findBySurnameAndCommonNameContaining(...)` | `"Nguyen"`, `"Ali"` | Alice. |

**Note on contains results:** `"Alice"` contains `lic`, `"Alicia"` also contains `lic`, and `"Bob Alice"` also contains `lic`. Case/Unicode matching depends on the `cn` matching rule on the actual server. Compare results as a **set of DNs/uids**, without assuming stable return ordering.

### Integration Test Example (Spring Boot + JUnit 5)

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class DirectoryPersonRepositoryIT {
    @Autowired DirectoryPersonRepository repository;

    @Test
    void queryByPresenceAndPrefix() {
        Set<String> withEmail = repository.findByEmailIsNotNull()
                .stream()
                .map(DirectoryPerson::getUid)
                .collect(Collectors.toSet());
        assertEquals(Set.of("alice"), withEmail);

        Set<String> withPrefix = repository
                .findByCommonNameStartingWith("Ali")
                .stream()
                .map(DirectoryPerson::getUid)
                .collect(Collectors.toSet());
        assertEquals(Set.of("alice", "alicia"), withPrefix);
    }
}
```

This test assumes the test directory contains only **the three fixture user entries** and no extra data in the same scope. If other data exists in the fixture, filter within a dedicated test branch or generate unique names per run and clean up afterward. Never write test data or run heavy queries against a production directory.

### Edge Cases to Cover

1. **Missing attributes:** test `IsNull`/`IsNotNull` with `mail` genuinely absent, without storing empty string values.
2. **Literal asterisks:** pass input containing `*` and verify it is not unintentionally treated as a wildcard.
3. **Parentheses/backslashes:** test `(`, `)`, `\`, and Unicode in inputs; verify encoding behavior in your version.
4. **Property mapping:** rename a Java property/`@Attribute(name=...)` and verify the method still works; do not conflate `commonName` with `cn`.
5. **Ordering rules:** use a test directory with an attribute supporting ordering to test `LessThanEqual` and `GreaterThanEqual` at equal and above/below boundaries; do not test on attributes lacking ordering rules.
6. **ACLs and scope:** restrict the account to reading only the target branch; verify entries outside the base do not leak into results.
7. **Query breadth:** verify that short keywords or `contains` searches cannot return excessive results and that the application enforces appropriate limits.

## 13. Common Errors and How to Fix Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `findByCnContaining` fails to map properly. | Entity has property `commonName`, not `cn`. | Name the method after the Java property: `findByCommonNameContaining`. |
| `findByEmailIsNull` assumed to compare with `"null"` string. | Confusing LDAP presence with SQL/Java null. | Understand it as `(!(mail=*))`. |
| `findByCommonNameContaining` returns too many results. | Substring wildcards can match broadly. | Enforce minimum input length, scope, result limits, indexing, and benchmark realistically. |
| Calling `Like` with SQL-style `%Ali%`. | LDAP does not use `%` as a wildcard symbol. | Use `Containing` or valid LDAP filter syntax. |
| Using `GreaterThan` causes repository initialization error. | Relying on generic keywords rather than LDAP-specific ones. | Prefer `GreaterThanEqual` if supported, or design queries/logic around LDAP capabilities. |
| `GreaterThanEqual` does not sort numerically. | Missing/wrong ordering rule or values do not conform to syntax. | Check schema `attributeTypes`, indexes, and actual values. |
| `Not` returns entries missing the attribute. | LDAP negation differs from SQL column intuition. | If the attribute must exist, combine presence with negation. |
| `@Query`/SpEL queries risk injection. | Values inserted without proper encoding. | Use standard parameter binding, control SpEL/property placeholders, and escape for filter context. |
| Repository pagination fails to work like JPA. | Limitation of Spring LDAP repositories. | Design queries and explicit LDAP paging controls for large datasets instead of assuming `Pageable`. |

## 14. Practice Exercises

**Exercise 1.** An entity declares `@Attribute(name="cn") String commonName`. You want to find names containing `"Anh"`. Declare the repository method.

**Answer:** `List<DirectoryPerson> findByCommonNameContaining(String fragment)`. Use the `commonName` property, not the LDAP name `cn`.

**Exercise 2.** Write two methods distinguishing users **with email** and **without email**. What are the corresponding logical LDAP filters?

**Answer:** `findByEmailIsNotNull()` → `(mail=*)`; `findByEmailIsNull()` → `(!(mail=*))`. They check attribute presence/absence.

**Exercise 3.** Define three methods finding `commonName` starting with, ending with, and containing a substring.

**Answer:** `findByCommonNameStartingWith(String prefix)`, `findByCommonNameEndingWith(String suffix)`, and `findByCommonNameContaining(String fragment)`. Illustrative filters correspond to `(cn=Ali*)`, `(cn=*Nguyen)`, `(cn=*lic*)`.

**Exercise 4.** Why does `findByRankCodeGreaterThanEqual("100")` not guarantee proper comparison even if Java compiles successfully?

**Answer:** `rankCode` must be an attribute type defined in the schema with an appropriate **ordering matching rule**, the entity must map it properly, entries must contain conforming data, and the account must have search permissions. Java compilation does not verify LDAP rules.

**Exercise 5.** You see `Between`, `Regex`, and `GreaterThan` in the generic keyword appendix. Can you assume they work in LDAP?

**Answer:** No. The generic appendix does not guarantee support across every datastore. Rely on the LDAP-specific documentation, check your version, and verify with integration tests.

**Exercise 6.** Write a condition finding users who have `mail` that is not equal to `blocked@example.com` without letting the client choose the filter structure.

**Answer:** Use a fixed filter `(&(mail=*)(!(mail=:blockedAddress)))` with `@Query` and a named parameter so the framework encodes the **value**. Or use `LdapTemplate` with `AndFilter`, `PresentFilter`, and `NotFilter`/`EqualsFilter` matching your library version; never concatenate raw input into filters.

## 15. Takeaways

- Derived queries in Spring Data LDAP are built from **Java property names** mapped via `@Attribute`, not LDAP field names when the two differ.
- `IsNotNull`/`NotNull` means **attribute present**; `IsNull`/`Null` means **attribute absent**, corresponding to presence filters and their negation.
- `StartingWith`, `EndingWith`, and `Containing` generate substring conditions in LDAP syntax; `Like`/`NotLike` require checking exact semantics and patterns.
- `LessThanEqual` and `GreaterThanEqual` only have proper semantics when the **schema provides an ordering matching rule** for the compared attribute.
- Do not treat the **Spring Data Commons** keyword list as the complete LDAP keyword set; avoid assuming `Between`/`Regex`/`GreaterThan` are supported.
- Use `@Query` or `LdapTemplate` for complex cases, always controlling parameter encoding, base/scope, attributes, ACLs, and query load.
- Verify against a **test directory** before shipping to production; test missing attributes, wildcards, matching rules, and DN-set results.

## References

- [Spring Data LDAP — Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html): LDAP-specific keyword table, `@Query`, and parameter encoding.
- [Spring Data LDAP — Repository query keywords](https://docs.spring.io/spring-data/ldap/reference/repositories/query-keywords-reference.html): generic list, with a warning to cross-check each datastore.
- [Spring LDAP — Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html): `LdapRepository`, DN ID type, and paging/sorting limitations.
- [Spring Data LDAP — Defining Query Methods](https://docs.spring.io/spring-data/ldap/reference/repositories/query-methods-details.html): method name parsing principles and query method structure.
