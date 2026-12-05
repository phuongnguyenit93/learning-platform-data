# Distinguishing Intentional Wildcards from Regular User Input in Repository Queries

## 1. The Problem: One `*` Symbol, Two Completely Different Meanings

In **Spring Data LDAP**, repositories generate LDAP directory queries from method names or from `@Query`; `LdapTemplate` also lets you build filters with `LdapQueryBuilder`. Directory data is stored as entries, each having a **DN** (Distinguished Name), `objectClass`, and schema-defined attributes such as `uid`, `cn`, `sn`, and `mail`. Searching by attributes must follow LDAP filter syntax rather than SQL `LIKE` syntax.

Consider two requirements:

1. A user enters **`A*B`** as a display name and wants to find **exact** entries whose `cn` equals the three characters `A`, `*`, `B`.
2. A user chooses the **find names starting with `A` and ending with `B`** feature, so the application **intentionally** builds a filter with a wildcard in the middle.

Both might look similar if someone writes the filter `(cn=A*B)`, yet they are **not equivalent**. In an LDAP filter:

- An unescaped `*` in the appropriate position acts as a **wildcard** for a substring filter.
- `\2a` represents the `*` character **as ordinary data** inside an assertion value.

Therefore:

~~~text
(cn=A*B)       => string starting with A and ending with B
(cn=A\2aB)     => value containing a literal * character: A*B (equality assertion)
(cn=*\2a*)     => string containing a literal * character somewhere
(cn=*)         => attribute cn is present, NOT cn containing a * character
~~~

**Lesson goal:** cleanly separate **application-controlled query syntax** from **user data values**, choose the right Spring Data LDAP / Spring LDAP APIs, understand when `Like`, `Containing`, and `@LdapEncode` permit wildcards, and write tests that prevent LDAP injection.

> **Foundational rule:** A `*` character may remain a wildcard only when **business logic intentionally designates that position as search syntax**. Any `*` entering as part of an **untrusted value** must be encoded as data, unless an explicit pattern policy allows it and is strictly enforced and tested.

## 2. Reviewing LDAP Filter Syntax Under RFC 4515

Common filter forms:

| Filter | Interpretation |
| --- | --- |
| `(uid=alice)` | Equality: `uid` matches `alice` per the schema's matching rule |
| `(cn=Alice*)` | Substring: `cn` starts with `Alice` |
| `(cn=*Nguyen)` | Substring: `cn` ends with `Nguyen` |
| `(cn=*Ali*)` | Substring: `cn` contains `Ali` |
| `(cn=A*B)` | Substring: starts with `A`, ends with `B` |
| `(cn=*)` | Presence: the `cn` attribute exists |
| `(cn=\2a)` | Equality with a **literal** `*` character |
| `(cn=*\2a*)` | Substring containing a **literal** `*` character |
| `(&(objectClass=inetOrgPerson)(uid=alice))` | AND: matching person class and matching `uid` |
| `(|(uid=alice)(uid=bob))` | OR: `uid` matches Alice or Bob |
| `(!(mail=*))` | Absence of the `mail` attribute per server filter/ACL semantics |

`*` in LDAP is not the SQL `%` operator; LDAP filters do not treat SQL `?` or `_` as default wildcards. Actual equality/substring matching depends on the schema's **equality matching rule / substring matching rule**. Do not assume matching is always case-sensitive or always case-insensitive.

### 2.1. Characters Requiring Escaping in Filter Values

Under RFC 4515, when a special character appears as **data** inside an assertion value, it must be represented as a backslash followed by **two hex digits**:

| Data Character | Filter Representation | Why It Matters |
| --- | --- | --- |
| `*` | `\2a` | Not interpreted as a wildcard or presence check |
| `(` | `\28` | Does not open a filter component |
| `)` | `\29` | Does not close a filter component |
| `\` | `\5c` | Not interpreted as the start of an escape sequence |
| NUL (`0x00`) | `\00` | Does not break the filter string or syntax |

For example, input `A*(B)` must be treated as **one single value**. In an equality filter, the encoded value looks like `A\2a\28B\29`; parentheses and asterisks lose their control meaning.

LDAP filter syntax differs from **DN escaping**. For user-supplied DNs, use `LdapName` or `LdapNameBuilder`; for assertion values in filters, use Spring LDAP's query builder, parameter binding, or filter encoders. Never substitute DN escaping for LDAP filter escaping.

### 2.2. Wildcards Are Syntax, Not Data

If a developer intentionally builds a pattern:

~~~text
(cn=Al*)
~~~

then the trailing `*` is **query syntax** defined by the application. But when an API receives `name = "Al*"` and the business logic searches for the **exact** string `Al*`, the proper filter is equivalent to:

~~~text
(cn=Al\2a)
~~~

A search field labeled "Name contains" should place two asterisks **outside** the encoded data:

~~~text
Application provides:  (cn=* [encoded input] *)
User enters:           Al*
Resulting filter:      (cn=*Al\2a*)
~~~

The two outer `*` characters are permitted wildcards; `\2a` in the middle is the asterisk entered by the user and treated as data. That distinction is the core of this entire lesson.

## 3. Data Model and Sample Repository

Suppose the application's `LdapContextSource` has base DN `dc=example,dc=org`, and user entries live under `ou=people`. Sample data:

~~~text
uid=alice,ou=people,dc=example,dc=org
  cn: Alice Nguyen

uid=an,ou=people,dc=example,dc=org
  cn: An Tran

uid=literal-star,ou=people,dc=example,dc=org
  cn: A*B

uid=substring-test,ou=people,dc=example,dc=org
  cn: AxxB

uid=ops,ou=people,dc=example,dc=org
  cn: Ops (Test)
~~~

Spring LDAP ODM entity definition:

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
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() { return surname; }
    public void setSurname(String surname) {
        this.surname = surname;
    }
}
~~~

Here the Java property is `commonName`, while the LDAP attribute is `cn` via `@Attribute(name = "cn")`. Derived query methods must reference the **Java property name** (`CommonName`), not arbitrarily use `Cn` when the class has no such property.

Note the `@Id` import is `org.springframework.ldap.odm.annotations.Id`, not `jakarta.persistence.Id`. The repository ID is `javax.naming.Name` representing the **DN**, not a UID string.

## 4. Derived Queries: Choosing Clearly Between Equality and Substring

Spring Data LDAP supports generating filters from repository method names. A basic declaration:

~~~java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {

    // Searches attribute value by equality, NO intentional wildcard.
    List<PersonEntry> findByCommonName(String commonName);

    // Business requirement chooses prefix search.
    List<PersonEntry> findByCommonNameStartingWith(String prefix);

    // Business requirement chooses suffix search.
    List<PersonEntry> findByCommonNameEndingWith(String suffix);

    // Business requirement chooses substring search.
    List<PersonEntry> findByCommonNameContaining(String fragment);
}
~~~

Intended semantics:

| Method | Intent | Filter Shape |
| --- | --- | --- |
| `findByCommonName("Alice Nguyen")` | Equality search | `(cn=Alice Nguyen)` |
| `findByCommonNameStartingWith("Ali")` | Starts with | `(cn=Ali*)` |
| `findByCommonNameEndingWith("Nguyen")` | Ends with | `(cn=*Nguyen)` |
| `findByCommonNameContaining("ice")` | Contains substring | `(cn=*ice*)` |

*Filter shapes are illustrative*: Spring Data LDAP may add `objectClass`, base DN, and constraints from `@Entry`. The keywords `StartingWith`, `EndingWith`, and `Containing` represent **substring intent**, whereas a method name with no keyword expresses equality.

**Distinguishing the two layers:** keywords like `Containing` may place wildcards **before/after the value**, yet that **does not allow** treating asterisks *inside user input* as wildcards automatically. When "search for literal `*`" is security- or business-critical, verify the actual generated filter and results in your **Spring Data LDAP version**, or use `@Query` with fixed wildcards and default parameter binding as shown next.

`Like` is a different keyword from `Containing`/`StartingWith`/`EndingWith`. Never assume `findByCommonNameLike(...)` always behaves like SQL `LIKE '%...%'`: check its exact semantics and pattern encoding in the docs for your version. For untrusted inputs, prefer methods with unambiguous semantics and test special characters.

### 4.1. Values Are Strings, Not Filters

An API controller might receive:

~~~text
GET /people?name=A*B&mode=exact
~~~

Even though the HTTP query contains `*`, if `mode=exact`, the service must call:

~~~java
repository.findByCommonName("A*B");
~~~

intending to **find the literal value `A*B`**, rather than switching to `Like`.

If `mode=startsWith`, the service may call `findByCommonNameStartingWith(...)` while still enforcing input rules and scope limits. The **search mode** is dictated by the business feature, never inferred from the presence of `*` in the input string.

## 5. `@Query`: Fixed Wildcards in Filters, Safely Bound Values

For complex queries not easily derived from method names, Spring Data LDAP supports `org.springframework.data.ldap.repository.Query`.

### 5.1. Wildcard Syntax Owned by Source Code

Example:

~~~java
import java.util.List;

import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;

public interface AdvancedPersonRepository
        extends LdapRepository<PersonEntry> {

    // Equality: escapes special characters in ?0 by default.
    @Query("(&(objectClass=inetOrgPerson)(cn=?0))")
    List<PersonEntry> findExactName(String literalName);

    // "Contains": 2 wildcards live inside the annotation, not from user input.
    @Query("(&(objectClass=inetOrgPerson)(cn=*?0*))")
    List<PersonEntry> findNameContainingLiteral(String fragment);

    // "Starts with": wildcard placed only at the end by the application.
    @Query("(&(objectClass=inetOrgPerson)(cn=?0*))")
    List<PersonEntry> findNameStartingWithLiteral(String prefix);

    // Presence: * here checks attribute existence.
    @Query("(&(objectClass=inetOrgPerson)(mail=*))")
    List<PersonEntry> findPeopleWithMail();
}
~~~

According to Spring Data LDAP documentation, **String parameters bound directly** to `@Query` queries are encoded by default (the docs cite RFC 2254; modern LDAP filter syntax is standardized in RFC 4515). Thus, in the example:

- Calling `findExactName("A*B")` means **literal** `(cn=A\2aB)`.
- Calling `findNameContainingLiteral("A*B")` means **contains literal** `(cn=*A\2aB*)`.
- Calling `findNameStartingWithLiteral("A*")` means **prefix containing literal asterisk** `(cn=A\2a*)`.
- `findPeopleWithMail()` uses a **fixed** `(mail=*)` to check attribute existence, with no input to escape.

Attribute names, `objectClass`, and wildcard positions inside the annotation are **defined by the developer**, while `?0` represents a **data value**.

`@Query` also supports named parameters, such as `:name` (with matching parameter configuration/annotations); positional `?0` in the example clarifies the boundary between syntax and data regardless of parameter compilation names.

### 5.2. Never Replace Bind Parameters with String Concatenation

**Wrong** to build filters directly from input:

~~~java
// DO NOT USE in applications accepting untrusted input.
String unsafeFilter =
    "(&(objectClass=inetOrgPerson)(cn=*" + userText + "*))";
~~~

If `userText="*"`, the filter becomes `(cn=***)`, potentially expanding the match scope to **huge numbers of entries** instead of names containing a literal asterisk. If it contains parentheses or other filter syntax, string concatenation can corrupt syntax or cause **LDAP injection**.

**Right:** use bound placeholders handled by the encoder:

~~~java
@Query("(&(objectClass=inetOrgPerson)(cn=*?0*))")
List<PersonEntry> findNameContainingLiteral(String userText);
~~~

Do not manually call an escape helper and then pass the result into an API that already auto-encodes, unless you understand the mechanism—doing so can cause **double escaping** and turn backslashes into unintended literal characters. Assign **one single layer responsible for encoding** and verify the generated filter in tests.

### 5.3. SpEL and Property Placeholders Have Dangerous Exceptions

The Spring Data LDAP documentation explicitly states: **values resolved from SpEL expressions or property placeholders in `@Query` are not automatically escaped like directly bound parameters**.

~~~java
// Avoid using this pattern with untrusted input:
@Query("(cn=?#{[0]})")
List<PersonEntry> unsafeSpel(String name);

// Prefer direct binding:
@Query("(cn=?0)")
List<PersonEntry> safeBinding(String name);
~~~

A SpEL expression is not equivalent in safety to `?0`. If you genuinely need SpEL, ensure **the resulting value is properly LDAP-filter encoded** and test it. Similarly, property placeholders are only suitable for controlled configuration and require separate escaping review; never feed HTTP input straight into a filter template.

## 6. `@LdapEncode`: When Is Keeping `*` Allowed?

In Spring Data LDAP versions supporting `@LdapEncode`, a `@Query` parameter can specify a custom encoder.

The **default** escapes special characters, including `*`, so the value is treated as data. However, `LdapEncoder.LikeEncoder` intentionally **preserves `*` characters in the input** so they act as wildcards.

Example for a mode restricted to **patterns constructed by trusted application logic**:

~~~java
import java.util.List;

import org.springframework.data.ldap.repository.LdapEncode;
import org.springframework.data.ldap.repository.LdapEncoder;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;

public interface TrustedPatternRepository
        extends LdapRepository<PersonEntry> {

    @Query("(&(objectClass=inetOrgPerson)(cn=?0))")
    List<PersonEntry> findByApprovedPattern(
        @LdapEncode(LdapEncoder.LikeEncoder.class) String approvedPattern
    );
}
~~~

Example call:

~~~java
// Approved internal pattern: trailing wildcard gives prefix semantics.
repository.findByApprovedPattern("Alice*");
~~~

When using `LikeEncoder`, `*` characters in the parameter are preserved. This grants **query-semantics expansion power**. If you take `request.getParameter("name")` straight into `findByApprovedPattern`, users can alter match scope by typing `*` anywhere.

**Never use `LikeEncoder` as the default for end-user input.** Use it only when a business workflow has a strict pattern contract limiting wildcard positions, length, wildcard count, and query permissions.

A pattern policy might specify:

- Users can only pick one of three modes: `EXACT`, `PREFIX`, `CONTAINS`; **they cannot submit raw LDAP filters**.
- In `PREFIX` mode, the system receives the prefix as **literal data**, then appends exactly one trailing wildcard itself.
- If a feature truly requires user-authored patterns, a parser/validator must separate literal segments from allowed wildcards without permitting arbitrary LDAP filter syntax.
- Searchable attribute names must come from an application-defined **allowlist**.
- Searches must enforce base, scope, time, and entry count limits.

`@LdapEncode` applies only to **directly bound parameters in `@Query` queries**, not to derived queries or value expressions like SpEL/property placeholders. Do not assume simply placing this annotation everywhere safely handles all expressions.

## 7. `LdapTemplate` and Filter Classes: `is` vs. `like`

When you need dynamic queries or direct control over base DN, search scope, attribute selection, and count/time limits, `LdapTemplate` with `LdapQueryBuilder` provides an alternative approach.

### 7.1. Safe Equality with `.is(...)`

~~~java
import java.util.List;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class PeopleSearchService {

    private final LdapTemplate ldapTemplate;

    public PeopleSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findExactName(String literalName) {
        LdapQuery ldapQuery = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn")
            .countLimit(100)
            .timeLimit(3000)
            .where("objectClass").is("inetOrgPerson")
            .and("cn").is(literalName);

        return ldapTemplate.search(
            ldapQuery,
            attrs -> String.valueOf(attrs.get("uid").get())
        );
    }
}
~~~

With `literalName="A*B"`, `.is(...)` treats the value as equality data and applies proper escaping. `objectClass` and `cn` are **static attribute names** in source code, not user-chosen freeform parameters.

`countLimit` and `timeLimit` help bound queries; the server still enforces its own limits. A successful query does not mean the application can read the entire directory or bypass ACLs.

### 7.2. `.like(...)` Is for Intentional Wildcard Patterns

Spring LDAP supports:

~~~java
LdapQuery patternQuery = query()
    .base("ou=people")
    .where("cn").like("A*B");
~~~

According to Spring LDAP documentation, `.like("A*B")` intentionally generates a substring filter equivalent to `(cn=A*B)`. The `*` in the string passed to `.like(...)` is **not escaped as in equality**. Therefore, `.like(userInput)` is **not** a safe implementation for an arbitrary literal search field.

The `.whitespaceWildcardsLike(...)` API even deliberately turns whitespace into wildcards when building the filter. That is also an **intentional semantic transformation**, unsuitable if the user expects exact matching including spaces.

### 7.3. `EqualsFilter` and `LikeFilter`

Two filter classes clearly illustrate the difference:

~~~java
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.LikeFilter;

String literal = "A*B";

// Literal data: * is escaped.
String exact = new EqualsFilter("cn", literal).encode();

// Intentional pattern: * keeps wildcard semantics.
String pattern = new LikeFilter("cn", "A*B").encode();
~~~

Resulting filter semantics:

~~~text
exact   = (cn=A\2aB)
pattern = (cn=A*B)
~~~

According to Spring LDAP Javadoc, `LikeFilter` permits specifying wildcards by **not escaping `*`**. Therefore, never use `LikeFilter("cn", requestValue)` when the request is meant as plain data. When you need substring operators, place wildcards under application control and encode the literal parts.

### 7.4. Using `filter(format, params)` When Static Wildcards Are Needed

One way to avoid confusion is fixing wildcards in a **filter template** while passing values as parameters:

~~~java
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

// {0} syntax belongs to Spring LDAP templates, not raw user filters.
LdapQuery containsLiteral = query()
    .base("ou=people")
    .attributes("uid", "cn")
    .countLimit(100)
    .timeLimit(3000)
    .filter(
        "(&(objectClass=inetOrgPerson)(cn=*{0}*))",
        userFragment
    );
~~~

According to Spring LDAP documentation, the `filter(String filterFormat, String... params)` overload encodes parameters before substituting them into the filter template. With `userFragment="*"`, the intended result searches for a **literal asterisk** inside `cn` without turning that input into a wildcard. Verify against your exact library version.

**Watch out for overloads:** `filter(String hardcodedFilter)` accepts a **raw filter string**, leaves it unaltered, and is **unsuitable** for building filters by concatenating user input. The builder also does not allow freely mixing `.filter(...)` with `.where(...)` on the same query; pick one filter-building style and use it consistently.

## 8. Designing an API That Separates Three Search Modes

Instead of letting users enter LDAP filters, an API can accept an explicit **mode**:

~~~text
GET /directory/people?mode=EXACT&q=A%2AB
GET /directory/people?mode=PREFIX&q=Ali
GET /directory/people?mode=CONTAINS&q=ice
~~~

`%2A` is the **URL-layer** encoding for `*`, not LDAP filter escaping `\2a`. The HTTP layer decodes the query parameter first, and only then does the Java service **perform LDAP filter encoding**. The two encoding layers are completely separate.

Example of a service offering only three modes and accepting no raw filters:

~~~java
import java.util.List;

public enum SearchMode {
    EXACT, PREFIX, CONTAINS
}

public class SafePersonSearch {

    private final AdvancedPersonRepository repository;

    public SafePersonSearch(AdvancedPersonRepository repository) {
        this.repository = repository;
    }

    public List<PersonEntry> search(SearchMode mode, String rawInput) {
        if (mode == null || rawInput == null) {
            throw new IllegalArgumentException("Missing mode or search term");
        }

        String term = rawInput.strip();

        if (term.isBlank() || term.length() > 80) {
            throw new IllegalArgumentException("Invalid search term");
        }

        return switch (mode) {
            case EXACT -> repository.findExactName(term);
            case PREFIX -> repository.findNameStartingWithLiteral(term);
            case CONTAINS -> repository.findNameContainingLiteral(term);
        };
    }
}
~~~

**This is a business rule**, not an escaping step: `.strip()` alters the input data. If your system allows meaningful leading/trailing spaces in names, do not automatically call `.strip()` in `EXACT` mode; define an appropriate canonicalization contract instead. Furthermore, the 80-character limit is illustrative and does not replace real policy.

Security highlights:

1. The `SearchMode` enum allows only designed operations; **no filter syntax or attribute name** is accepted from the caller.
2. Input is passed via **standard bound parameters**, without `LikeEncoder` or unencoded SpEL.
3. User-supplied `*`, `(`, `)` characters remain **data** in all three modes.
4. `PREFIX` and `CONTAINS` are **application-chosen semantics**, never an automatic "privilege escalation" triggered when a user enters a wildcard.
5. LDAP server authorization, count/time limits, base DN, and rate limiting are still necessary for broad searches.

### 8.1. Broad-Query Risks Even When Escaping Is Correct

Escaping against LDAP injection does not automatically prevent a **valid yet overly broad** query. For example, `CONTAINS` with a single letter like `"a"` can return huge numbers of entries. An empty string in `(cn=*{0}*)` can produce `(cn=**)`, leaving the filter practically unconstrained.

Therefore, you should:

- Reject empty or overly short inputs in substring modes unless business logic requires them.
- Scope searches to `ou=people` rather than `dc=example,dc=org` when the whole directory is unnecessary.
- Limit result counts, timeouts, and per-user request rates.
- Fetch only `uid` and `cn` when list views do not need `jpegPhoto` or sensitive attributes.
- Surface truncated/limited results clearly; never present a partial result set as complete data.
- Use the Paged Results Control when processing large datasets on supporting servers, without treating pagination as a security substitute for ACLs.

## 9. Example Matrix: Literal Input vs. Intentional Wildcard

Suppose the data contains two entries:

~~~text
cn: A*B
cn: AxxB
~~~

| Goal | Input Parameter | Semantically Valid Filter | Expected Matching Entries |
| --- | --- | --- | --- |
| Find exact name `A*B` | Literal `A*B` | `(cn=A\2aB)` | `A*B` |
| Find names matching A ... B | Application-approved pattern `A*B` | `(cn=A*B)` | `A*B`, `AxxB` |
| Find names containing `*` | Literal `*` in CONTAINS mode | `(cn=*\2a*)` | `A*B` |
| Find entries where `cn` exists | No parameter | `(cn=*)` | Both |
| Find literal prefix `A*` | Literal `A*` in PREFIX mode | `(cn=A\2a*)` | `A*B` |
| Find prefix `A` | Literal `A` in PREFIX mode | `(cn=A*)` | Both |
| Find names containing parentheses | Literal `(Test)` | `(cn=*\28Test\29*)` | Names containing `(Test)` |
| Find a literal `\` | Literal backslash | `(cn=*\5c*)` | Names containing backslash |

These represent **filter semantics**, not a guarantee of exact record counts across every server. LDAP matching rules, normalization, ACLs, and other entries can affect real results; the table uses a simple tree to highlight escaping.

## 10. Regression Testing Against Wildcard Injection

A unit test asserting only that "the method was called" does not prove LDAP filters were encoded properly. You need **integration tests against an embedded or containerized LDAP server** with matching fixtures and schemas.

### 10.1. Test Fixtures

Example LDIF (in an isolated test environment):

~~~ldif
dn: uid=literal-star,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: literal-star
cn: A*B
sn: Literal

dn: uid=substring-test,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: substring-test
cn: AxxB
sn: Substring

dn: uid=ops,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: ops
cn: Ops (Test)
sn: Test
~~~

Assume `dc=example,dc=org` and `ou=people` already exist. The LDIF above includes only **child entries**, avoiding duplicate-root/OU import failures if the server/bootstrap already created them.

### 10.2. Repository Tests Using Proper Parameter Binding

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@ActiveProfiles("ldap-test")
class WildcardRepositoryIT {

    @Autowired
    AdvancedPersonRepository repository;

    @Test
    void exactNameTreatsAsteriskAsLiteral() {
        var people = repository.findExactName("A*B");

        assertThat(people)
            .extracting(PersonEntry::getUid)
            .containsExactlyInAnyOrder("literal-star");
    }

    @Test
    void containsTreatsInputAsteriskAsLiteral() {
        var people = repository.findNameContainingLiteral("*");

        assertThat(people)
            .extracting(PersonEntry::getUid)
            .containsExactlyInAnyOrder("literal-star");
    }

    @Test
    void prefixAddsOnlyIntentionalWildcard() {
        var people = repository.findNameStartingWithLiteral("A*");

        assertThat(people)
            .extracting(PersonEntry::getUid)
            .containsExactlyInAnyOrder("literal-star");
    }

    @Test
    void encodedParenthesesDoNotChangeFilterTree() {
        var people = repository.findNameContainingLiteral("(Test)");

        assertThat(people)
            .extracting(PersonEntry::getUid)
            .containsExactlyInAnyOrder("ops");
    }
}
~~~

For tests to run, the `ldap-test` profile must configure `ContextSource`, schema, fixture data, and repository scanning. Assertions use `containsExactlyInAnyOrder` because LDAP search order is **not guaranteed** without explicit sorting.

If a test unexpectedly returns `substring-test` for exact input `A*B` or when searching for a literal `*`, the filter is likely treating the user's asterisk as a wildcard. That signals you must fix the binding/encoder setup rather than relaxing assertions to make tests pass.

### 10.3. Attack Cases and Unusual Inputs

A solid test suite should categorize cases:

| Input | Mode | Safe Expectation |
| --- | --- | --- |
| `*` | EXACT | Matches only a single literal asterisk, does not become presence |
| `*` | CONTAINS | Finds attributes containing a **literal asterisk** |
| `A*B` | EXACT | Matches only literal `A*B`, not `AxxB` |
| `A*` | PREFIX | Prefix with literal asterisk, followed by application wildcard |
| `(` and `)` | EXACT/CONTAINS | Treated as character content, does not alter filter structure |
| `\` | EXACT | Escaped as `\5c`, does not let input forge `\2a` |
| String with NUL | EXACT | Properly encoded or rejected by input policy |
| Empty string | CONTAINS | Rejected by business rules, does not run directory-wide query |
| Very long string | All modes | Bounded prior to querying to protect the server |
| Filter-shaped input `*)(|(uid=*))` | EXACT | Does not alter filter structure or broaden results |

Beyond asserting entry counts, LDAP integration tests should verify results **by DN/UID** using data that distinguishes literal matches from substrings. Testing only plain names without special characters will miss escaping bugs.

When inspecting filter logs/debug output, never expose user data or full DN lists publicly; log only safe metadata under a proper retention policy. Never use admin accounts to execute production searches.

## 11. Common Mistakes

| Mistake | Consequence | Alternative |
| --- | --- | --- |
| Calling `.like(input)` for literal search fields | User `*` is treated as a wildcard | Use `.is(input)` or default parameter binding |
| Concatenating `"(cn=*" + input + "*)"` | LDAP injection, broken filter, or broadened results | Static wildcards in `@Query` + bound `?0`/`:name` |
| Using `LikeFilter` for all values | Fails to escape `*` as literal data | Use `EqualsFilter` for equality |
| Using `@LdapEncode(LikeEncoder.class)` with HTTP input | Input `*` controls matching scope | Apply only to controlled/approved patterns |
| Assuming `Like` equals SQL `LIKE` | Wrong syntax and wildcard expectations | Read LDAP keywords and test actual filters |
| Using SpEL `?#{[0]}` instead of `?0` | SpEL values are not auto-escaped | Prefer direct bound parameters |
| Confusing URL encoding `%2A` with LDAP escaping `\2a` | Characters decoded at the wrong layer | Handle URL and LDAP filter layers separately |
| Pre-escaping manually before calling a binder | Double escaping, literal searches fail to match | Use a single encoding layer and integration tests |
| Letting callers pick arbitrary LDAP attributes | Queries unintended or restricted attributes | Allowlist attributes in code |
| Using `(cn=*)` to search for literal `*` | Returns every entry having `cn` | Use `(cn=\2a)` or `(cn=*\2a*)` |
| Using DN escaping for filter values | Wrong escaping semantics | Use `LdapNameBuilder` for DNs; binder/filter encoders for filters |
| Unbounded broad `CONTAINS` searches | Overloads directory and risks exposing excessive data | Narrow base, ACLs, count/time limits, rate limits, and testing |

## 12. Workflow for Implementing Safe Search

~~~mermaid
flowchart TD
    A["Receive request q + search mode"] --> B{"Valid mode?"}
    B -->|No| C["Reject request"]
    B -->|Yes| D["Check length, blank, business permissions"]
    D --> E{"EXACT / PREFIX / CONTAINS"}
    E -->|EXACT| F["Equality + bind literal"]
    E -->|PREFIX| G["Application trailing wildcard + bind literal"]
    E -->|CONTAINS| H["Application outer wildcards + bind literal"]
    F --> I["Execute query within base/ACL/limits"]
    G --> I
    H --> I
    I --> J["Receive and verify results"]
    J --> K["Log safe metadata, do not log sensitive filters"]
~~~

Implementation checklist:

1. Determine whether **input is literal or a pattern**; ordinary user text defaults to literal.
2. Define **search modes via API/enum**, never infer from an input `*`.
3. Choose repository query derivation or `@Query` with directly bound placeholders.
4. Place wildcards and attribute names in **static syntax controlled by the application**.
5. Avoid `.like(...)`, `LikeFilter`, and `LikeEncoder` on raw user input unless an explicit pattern contract exists.
6. Avoid passing unencoded input into SpEL, property placeholders, `filter(String)`, or string concatenation.
7. Restrict base DN, scope, result count, timeout, and read permissions.
8. Test `*`, `(`, `)`, `\`, NUL, empty strings, long strings, and filter-shaped payloads.
9. Verify against a real/embedded directory with equivalent schema and matching rules.
10. When dynamic DNs are needed, build DNs with `LdapName`/`LdapNameBuilder` separately from filters.

## 13. Self-Check Questions

1. Why is `(cn=*)` not a filter that searches for a literal asterisk?
2. A user enters `A*B` in EXACT mode. Should the semantically right filter be `(cn=A*B)` or `(cn=A\2aB)`? Why?
3. In `@Query("(cn=*?0*)")`, which asterisks belong to application-defined syntax, and which part is encoded data?
4. How does `findByCommonNameContaining(...)` differ from `findByCommonName(...)` in **query semantics**?
5. Why should you not call `String.replace("*", ...)` manually and concatenate into an LDAP filter?
6. What need does `@LdapEncode(LdapEncoder.LikeEncoder.class)` address? What happens if raw user input is passed directly to it?
7. Why is a SpEL value expression not equivalent in escaping safety to direct `?0` binding?
8. Explain why `*` in `@Query("(mail=*)")` is acceptable whereas `*` in HTTP input must be treated as data.
9. When a user enters `\2a` as four literal characters, what must the filter do with `\` so the input does not unintentionally become an asterisk?
10. Even with proper escaping, why can `CONTAINS` with `"a"` still cause performance problems?
11. Write a test proving that searching for a literal `*` does not return `AxxB`, while searching the pattern `A*B` can return both `A*B` and `AxxB`.
12. Why can query results differ between two directories for the exact same filter when schemas define different matching rules?
13. Which tool safely constructs the DN `uid=a*b,ou=people`, and why should filter escaping not be used to build DNs?
14. When an admin feature genuinely needs users to enter patterns, what safeguards are required beyond merely picking an encoder that preserves asterisks?

## 14. Conclusion

In Spring Data LDAP, **wildcards are LDAP filter syntax**, while **user data must be encoded as assertion values**. An asterisk `*` in source code or `@Query` can represent an **intentionally designed** substring or presence check; that same character, when appearing in ordinary input, must be represented as a literal (`\2a`).

For repositories, prefer **exact-match methods or static-wildcard `@Query` methods with directly bound parameters**. Use `StartingWith`/`EndingWith`/`Containing` when business logic genuinely calls for substring search, while still testing the distinction between application-generated wildcards and user-supplied asterisks. With `LdapTemplate`, `.is(...)` and `EqualsFilter` are for literal data, whereas `.like(...)`/`LikeFilter` or `LikeEncoder` are strictly for controlled wildcard patterns.

A solid search implementation does more than block LDAP injection: it bounds scope, resources, and permissions, and verifies special characters via integration tests against a real directory. **The boundary between syntax and data** is what keeps queries both functionally accurate and secure.

### References

- [RFC 4515 — LDAP String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515).
- [RFC 4511 — LDAPv3 Search and Controls](https://www.rfc-editor.org/rfc/rfc4511).
- [Spring Data LDAP — Query Methods and Parameter Encoding](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html).
- [Spring Data LDAP — Query Methods Details](https://docs.spring.io/spring-data/ldap/reference/repositories/query-methods-details.html).
- [Spring Data LDAP API — `@LdapEncode`](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/LdapEncode.html).
- [Spring Data LDAP API — `LdapEncoder.LikeEncoder`](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/LdapEncoder.LikeEncoder.html).
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html).
- [Spring LDAP API — `LikeFilter`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/filter/LikeFilter.html).
