# Query Builder and Value Escaping

## Lesson Objectives

In **SPRING_LDAP**, applications frequently receive an account ID, full name, or department code from users and turn it into an **LDAP search filter**. A seemingly ordinary value, such as `lan*` or `lan)(uid=*)`, can give a query a completely different meaning if a developer concatenates it directly into a filter string.

**`LdapQueryBuilder`** separates *query structure* from *comparison values*. When using the right API, special characters in values are represented according to LDAP filter rules instead of becoming unintended operators. This lesson belongs to the **Query builder** chapter and connects directly to other parts of the module: DNs, schemas, `LdapTemplate`, `LdapClient`, ODM, `ContextSource`, authentication, TLS, error handling, and testing secure directory access.

After this lesson, you will be able to:

1. Analyze LDAP filter structure per RFC 4515 and explain why **value escaping** differs from **DN escaping**.
2. Build equality filters from dynamic data via `LdapQueryBuilder.where(...).is(...)` without manual string concatenation.
3. Distinguish **values containing a literal `*` character** from **wildcards in substring filters**.
4. Build multiple AND/OR conditions with clean structure and allowlist only permitted attribute names, base DNs, and scopes.
5. Integrate the query builder with `LdapTemplate.search`, map results, and limit returned data.
6. Test values containing asterisks, parentheses, backslashes, NUL, and Unicode, and distinguish filter errors from permission/connection errors.

## 1. Three Things Not to Confuse: Filter, DN, and Value

LDAP (*Lightweight Directory Access Protocol*) stores entries in a **Directory Information Tree (DIT)**. Each entry has a **DN** (*Distinguished Name*) and a set of schema-compliant attributes. When searching, the client specifies:

| Component | Example | Meaning |
| --- | --- | --- |
| **Base DN** | `ou=People,dc=example,dc=org` | Which branch to start searching from |
| **Scope** | `SUBTREE` | How many levels from the base to inspect |
| **Filter** | `(&(objectClass=inetOrgPerson)(uid=lan))` | Which entries satisfy the condition |
| **Returned attributes** | `uid`, `cn`, `mail` | Which attributes are returned |
| **Limits** | 100 entries, appropriate timeout | Controls blast radius and load |

In the filter `(uid=lan)`, `uid` is the **attribute name**, and `lan` is the **assertion value**. The parentheses and `=` sign are part of the **syntax**. If a user-supplied value is inserted straight into the syntax, that boundary can be broken.

A DN like `uid=lan,ou=People,dc=example,dc=org` has its **own representation rules** (RFC 4514). LDAP filters use RFC 4515. Therefore:

- Use **`LdapNameBuilder`** or JNDI `Rdn` to construct DNs/RDNs.
- Use **`LdapQueryBuilder`**, structured filters, or appropriate parameterized mechanisms to build search filters.
- Never use a DN escaping function as a filter escaping function or vice versa.
- Never assume a syntactically valid value implies permission to access the data it describes.

## 2. Why Is Manual Filter String Concatenation Dangerous?

Consider a UID lookup service:

```java
// DO NOT DO THIS: uidFromRequest is untrusted data.
String filter = "(uid=" + uidFromRequest + ")";
```

If `uidFromRequest = "lan"`, the filter is `(uid=lan)`, which looks right. However, if the input is **a single asterisk** (`*`), the string becomes:

```ldap
(uid=*)
```

In LDAP syntax, `(uid=*)` is a **presence filter**: it selects every entry that has a `uid` attribute, rather than finding a UID whose value equals an asterisk. From a single-person lookup, the application can inadvertently turn into a broad query returning many users.

Inputs containing parentheses or backslashes can make the filter syntactically invalid; in some complex condition combinations, they can even alter the expression structure. This is a form of **LDAP filter injection**.

```mermaid
flowchart LR
    A["Input: Raw UID"] --> B{"Filter construction"}
    B -->|"String concatenation"| C["Data may be interpreted as syntax"]
    B -->|"Builder + value"| D["Value is escaped per RFC 4515"]
    C --> E["Overly broad, broken, or unintended filter"]
    D --> F["LDAP server receives structured condition"]
```

**Point to remember:** It is not only attackers who enter special characters. UIDs, names, search strings, or integration values can legitimately contain those characters. Writing safe code means preserving the **exact original value** in the comparison condition.

## 3. RFC 4515: Special Characters in Assertion Values

For **LDAP filters**, the following bytes/characters must be encoded when used as **value data** rather than syntax:

| Character/byte in value | Representation in filter | Why |
| --- | --- | --- |
| `*` (asterisk) | `\2a` | Without escaping, may become a wildcard/presence |
| `(` (open parenthesis) | `\28` | Prevents being parsed as opening a subfilter |
| `)` (close parenthesis) | `\29` | Prevents being parsed as closing a filter |
| Backslash `\` | `\5c` | Because backslash introduces escapes in filters |
| NUL byte (0x00) | `\00` | Prevents unescaped NUL from entering syntax |

Notations like `\2a` are **hex escape sequences** in the filter string transmitted over the protocol; they are **not** something users are supposed to type into an input box.

Example of a UID value that is literally `lan*`:

```text
Original value   : lan*
Unintended filter: (uid=lan*)      # substring starting with lan
Equality filter  : (uid=lan\2a)    # UID equals literal string lan*
```

In Java source code, a string literal containing a filter backslash must also escape the backslash per Java syntax. **Therefore, do not write `\\2a` strings manually.** Pass the original value to the builder and let the library generate the filter string.

### 3.1. Does Unicode Require Escaping Every Character?

No. RFC 4515 represents filters in UTF-8; many valid Unicode characters can appear directly. For invalid bytes in UTF-8 sequences or special encoding situations, the standard's octet-escaping rules must be followed. Applications should use library encoders instead of manually turning every Java character into an inappropriate hex escape.

For instance, the name `Nguyễn Văn An` is not automatically "dangerous" just because it has Vietnamese diacritics. What matters is that the filter builder preserves the **value's meaning**, including both Unicode and special characters.

### 3.2. Escaping Is Not Validation

A properly escaped value can still be **disallowed by business rules**:

- Empty or excessively long UID.
- Department code in an invalid format.
- Search value that makes a query overly broad or resource-intensive.
- Attribute name, DN branch, or scope that a caller tries to choose outside allowed bounds.

**Escaping** prevents data from breaking filter structure. **Validation and authorization** decide whether the request is valid and permitted. You must use both—never substitute one for the other.

## 4. LdapQueryBuilder: Separating Structure and Data

Spring LDAP's `LdapQueryBuilder` provides a DSL for constructing search queries. For equality conditions, use `.where("uid").is(rawUid)`, passing the **raw value**; do not pre-escape it yourself.

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

String rawUid = "lan*";   // Real input data containing an asterisk.

LdapQuery ldapQuery = query()
        .base("ou=People")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(rawUid);

// Condition parts are constructed structurally.
// rawUid is an equality value, not a fragment of filter syntax.
```

In this example:

1. `base("ou=People")` scopes the search branch, **relative** to the `ContextSource`'s base DN.
2. `searchScope(SUBTREE)` allows searching entries inside child OUs as well.
3. `attributes("uid", "cn", "mail")` requests only the attributes to return.
4. `where("objectClass").is(...).and("uid").is(rawUid)` expresses two AND-ed equality assertions; the dynamic value is not interpreted as filter syntax.

If `rawUid = "lan*"`, the builder must produce an **equality assertion where the asterisk is data**, not a substring assertion `(uid=lan*)`. This is verified in integration tests with a fixture containing a special UID.

### 4.1. Connecting with LdapTemplate

Suppose a Spring Boot application has configured Spring LDAP and an appropriate `ContextSource`. Illustrative configuration:

```properties
spring.ldap.urls=ldaps://ldap.example.org:636
spring.ldap.base=dc=example,dc=org
spring.ldap.username=cn=svc-reader,ou=Services,dc=example,dc=org
spring.ldap.password=${LDAP_BIND_PASSWORD}
```

When `spring.ldap.base` is `dc=example,dc=org`, a query using `base("ou=People")` resolves to:

```text
ou=People,dc=example,dc=org
```

Do not repeat the `dc=example,dc=org` suffix in a relative base; constructing the base incorrectly can result in entries not being found.

Example of safe querying and mapping with a potentially missing attribute:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

record UserPreview(String uid, String displayName, String email) {}

class DirectorySearchService {
    private final LdapTemplate ldapTemplate;

    DirectorySearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    List<UserPreview> findByUid(String rawUid) {
        if (rawUid == null || rawUid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery q = query()
                .base("ou=People")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(rawUid);

        return ldapTemplate.search(q, (Attributes attrs) ->
                new UserPreview(
                        firstString(attrs, "uid"),
                        firstString(attrs, "cn"),
                        firstString(attrs, "mail")
                ));
    }

    static String firstString(Attributes attrs, String id)
            throws NamingException {
        Attribute attr = attrs.get(id);
        if (attr == null || attr.size() == 0) {
            return null;
        }
        Object first = attr.get();
        return first instanceof String ? (String) first : null;
    }
}
```

Explanation:

- This is a **server-side filter**: the LDAP server selects entries before transmitting data.
- `AttributesMapper` converts returned values into `UserPreview`; it is not a defense against filter injection.
- An attribute can be absent because the entry lacks data, the query did not request it, or ACLs forbid reading it. The mapper must handle this explicitly rather than calling `get()` unconditionally.
- If the business logic requires a unique UID, handle **0, 1, or multiple entries** explicitly instead of taking the first element arbitrarily.
- Client-side TLS configuration and service account permissions still need separate verification; the query builder does not authenticate or authorize.

### 4.2. Building AND and OR

An LDAP filter can combine conditions:

```ldap
(&(objectClass=inetOrgPerson)(departmentNumber=42))
(|(uid=lan)(uid=mai))
```

With the query builder, e.g., finding people in department `42`:

```java
LdapQuery departmentQuery = query()
        .base("ou=People")
        .attributes("uid", "cn")
        .where("objectClass").is("inetOrgPerson")
        .and("departmentNumber").is("42");
```

When complex ORs or nested expression groups are needed, you can use `AndFilter`, `OrFilter`, and `EqualsFilter`, then pass the encoded filter to the appropriate `LdapTemplate.search` overload. Never manually concatenate parentheses around input.

```java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.OrFilter;

String firstUid = "lan";
String secondUid = "mai";

OrFilter alternatives = new OrFilter();
alternatives.or(new EqualsFilter("uid", firstUid));
alternatives.or(new EqualsFilter("uid", secondUid));

AndFilter all = new AndFilter();
all.and(new EqualsFilter("objectClass", "inetOrgPerson"));
all.and(alternatives);

String filter = all.encode();
// Result corresponds to an AND expression of objectClass and OR over UIDs.
```

The values `firstUid` and `secondUid` are passed to `EqualsFilter` as **values**, not filter structure. Build OR conditions only when business logic genuinely requires them; avoid creating thousands of unbounded OR branches, which cause expensive queries on the server.

## 5. Equality and Substring: The Asterisk Has Two Different Meanings

The most easily confused case is when an "exact account ID lookup" feature and a "name starts with string" feature both accept text input, yet their **matching contracts** are not the same.

| Need | Desired Filter | Meaning |
| --- | --- | --- |
| UID equals `lan` | `(uid=lan)` | Equality |
| UID equals **string `lan*`** | `(uid=lan\2a)` | Asterisk is data |
| Name starts with `Lan` | `(cn=Lan*)` | Asterisk is a wildcard intentionally placed by code |
| Has email | `(mail=*)` | Presence |
| Name ends with `Nguyen` | `(cn=*Nguyen)` | Substring, depends on matching rule |

### 5.1. Equality: Use `.is(rawValue)`

```java
String rawUid = "lan*";
var q = query().base("ou=People")
        .where("uid").is(rawUid);
```

The builder represents the asterisk in `rawUid` as literal data. Do not replace `.is(...)` by concatenating `(uid=...)` directly from a request.

### 5.2. Substring: Wildcards Are an Application Decision

For a **fixed pattern defined by the developer**, the query builder can use `like`:

```java
// Wildcard here is intentional: find names starting with "Lan".
var q = query().base("ou=People")
        .where("cn").like("Lan*");
```

**Do not do the following with untrusted input:**

```java
// Do not consider this safe: input may contain unintended '*'.
String rawPrefix = inputFromRequest;
var q = query().base("ou=People")
        .where("cn").like(rawPrefix + "*");
```

`like` accepts a **substring pattern**, where wildcards are active. If `rawPrefix` already contains an asterisk, the final condition can become broader than intended. Even when an API has a builder, **choosing the wrong operator** can still create business logic bugs.

To build a **prefix search with a literal value from a user**, you must:

1. Define the contract as finding *names starting with the user-entered value*.
2. Encode **the entire literal value** per RFC 4515.
3. Then append **only the intentional wildcard** in code.
4. Limit input length, scope, result count, and search rate.

An illustration using the Spring LDAP encoder (verify against your library version's API):

```java
import org.springframework.ldap.support.LdapEncoder;

String rawPrefix = inputFromRequest;
if (rawPrefix == null || rawPrefix.isBlank()
        || rawPrefix.length() > 64) {
    throw new IllegalArgumentException("Invalid name prefix");
}

String encodedLiteral = LdapEncoder.filterEncode(rawPrefix);
String filter = "(cn=" + encodedLiteral + "*)";
// Only the trailing '*' added by code is a wildcard.
// Attribute name "cn" is a trusted constant.
```

Here the code builds only **one intentional substring pattern**, without concatenating an arbitrary filter string from the user. The literal value is encoded first; the attribute name and syntax remain developer-controlled. If substring matching is not needed, **prefer the equality builder** because it is simpler and avoids wildcard assumptions.

**Performance note:** Substring filters like `(cn=*abc*)` can be expensive, especially with a leading wildcard. The directory server may or may not have a suitable index, depending on the product and configuration. Limit pattern length, result counts, and server load; never assume a filter is cheap enough to expose on a public API just because it is properly escaped.

## 6. DN Escaping and Filter Escaping Are Two Different Tasks

A DN can contain a comma inside an **RDN value**. For example, a literal UID `lan,admin`:

```text
Raw value        : lan,admin
DN representation: uid=lan\,admin,ou=People,dc=example,dc=org
Equality filter  : (uid=lan,admin)
```

A **comma** separates RDNs in a DN, but it **does not need to be escaped solely because it is a comma** in an LDAP filter. For certain other characters, escaping representations also differ between the two contexts.

Building a DN with `LdapNameBuilder`:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String rawUid = "lan,admin";
Name relativeDn = LdapNameBuilder.newInstance()
        .add("ou", "People")
        .add("uid", rawUid)
        .build();

// Effective DN has 2 relative RDNs:
// uid=lan\,admin,ou=People
```

Searching for an entry by UID with the query builder:

```java
var queryByUid = query().base("ou=People")
        .where("uid").is(rawUid);
```

Do not pass `relativeDn.toString()` directly as the `uid` value: a full DN and a UID value are **two different things**.

### 6.1. When an Attribute in a Filter Holds a DN

A `groupOfNames` group may have a `member` attribute storing **user DNs**. To find groups containing that member, first build the exact DN, then pass its DN string representation as the **filter's equality value**:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name memberDn = LdapNameBuilder
        .newInstance("dc=example,dc=org")
        .add("ou", "People")
        .add("uid", rawUid)
        .build();

var groupQuery = query()
        .base("ou=Groups")
        .where("objectClass").is("groupOfNames")
        .and("member").is(memberDn.toString());
```

In these two steps:

1. `LdapNameBuilder` formats the **DN** with valid syntax, even when the UID contains special characters.
2. `.is(memberDn.toString())` handles the **DN string as an LDAP filter value**, escaping it for the filter context.

**Do not RFC 4515-escape a DN before passing it to the DN builder**, and do not use the DN builder itself to create filters. Those are two separate encoding layers.

The snippet assumes `member` stores full DNs and the server supports DN matching rules. Some group schemas use `uniqueMember`, `memberUid`, or custom rules, so check your target server. DNs and DN comparisons also follow schema normalization rules, not plain Java string comparison.

## 7. Query Builder Does Not Validate Every Part of a Query

Builders can escape **assertion values**, but requests must never freely dictate:

- Attribute name to filter on: `uid`, `cn`, `mail`, or `userPassword`.
- Base DN: `ou=People`, `ou=Groups`, or another branch.
- Search scope: `BASE`, `ONELEVEL`, `SUBTREE`.
- List of attributes requested to return.
- Count limit, time limit, pagination, and operation type (read/write).

Example API allowing search over a few approved fields:

```java
import java.util.Set;

final class SearchFieldPolicy {
    private static final Set<String> SEARCHABLE_FIELDS =
            Set.of("uid", "cn", "mail");

    private SearchFieldPolicy() {}

    static String validateSearchField(String field) {
        if (!SEARCHABLE_FIELDS.contains(field)) {
            throw new IllegalArgumentException("Unsupported search field");
        }
        return field;
    }
}
```

Then use only the validated attribute name:

```java
String field = SearchFieldPolicy.validateSearchField(fieldFromRequest);

var q = query()
        .base("ou=People")
        .attributes("uid", "cn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and(field).is(valueFromRequest);
```

In this example, `field` is **allowlisted**, while `valueFromRequest` is handled as a value by the query builder. These are two distinct control layers. Add data type validation, length limits, and application authorization if business rules require them.

### 7.1. Never Let Callers Choose Raw Filters

An endpoint like `GET /directory?filter=<arbitrary string>` can let clients query sensitive attributes or trigger huge scans, even if all parentheses are balanced. Accepting **complete filter syntax** from callers requires dedicated policy and strict parsers/allowlists; by default, expose explicit business parameters (`uid`, `namePrefix`, `department`) and have the application server construct the filter itself.

Escaping only keeps structure intact for **values**. It does not turn a **user-supplied complete filter** into a safe, authorized request.

### 7.2. Structured Search Does Not Replace ACLs

A filter only selects entries. If a service account has overly broad read permissions and the application does:

```java
List<Profile> all = readEverythingFromDirectory();
return all.stream().filter(this::mayCurrentUserSee).toList();
```

then unnecessary data has already been transmitted to the application before Java filtering. To reduce risk:

1. Use a **least-privilege** LDAP identity with ACLs restricting branches and attributes.
2. Push expressible conditions into the LDAP filter to narrow what the server returns.
3. Request only required attributes; do not dump full `Attributes` into API responses/logs.
4. Perform application authorization separately; the query builder does not authenticate callers.
5. Use TLS with certificate/hostname verification to protect credentials and data.

An `ldapTemplate.search` result containing an entry **does not prove the user has authenticated successfully**. Authentication may use Bind or an appropriate SSO mechanism. An empty password must never count as valid authentication merely because a server supports unauthenticated simple bind.

## 8. JNDI Has Parameterization Mechanisms—Concatenating Filters Is Not Required

If a project still uses JNDI directly, you still have safer ways to pass data into filters than string concatenation. Several `DirContext.search` overloads support **filter expressions with placeholders**:

```java
import javax.naming.directory.SearchControls;
import javax.naming.directory.DirContext;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn", "mail"});
controls.setCountLimit(100);
controls.setTimeLimit(3000);

String filterExpr = "(&(objectClass=inetOrgPerson)(uid={0}))";
Object[] args = {rawUid};

// ctx is an initialized DirContext with proper lifecycle management.
var rows = ctx.search(
        "ou=People,dc=example,dc=org",
        filterExpr,
        args,
        controls
);
```

The JNDI provider substitutes `{0}` with a **filter-encoded value**, rather than appending filter structure from input. When using JNDI directly, you must still close `NamingEnumeration` and `DirContext` properly, handle `NamingException`, and verify TLS configuration.

In standard Spring LDAP applications, `LdapQueryBuilder` + `LdapTemplate` eliminate repetitive infrastructure boilerplate. **The shared principle across both approaches is parameterizing/encoding values in the right context.**

## 9. Value Forms and Matching Rules

The builder handles filter syntax representation, but the **directory server decides how comparisons work** based on the attribute type and schema matching rules.

| Case | What to Understand |
| --- | --- |
| Letter case | Some attributes use case-insensitive matching; Java `String.equals` is case-sensitive |
| Whitespace | A matching rule may normalize whitespace differently than Java |
| Unicode | UTF-8 representation and server-side normalization can affect results |
| Numeric/time attributes | Do not coerce to strings and assume identical ordering to native types |
| DN-valued attributes | Filters may apply LDAP DN normalization per matching rule |
| Multi-valued attributes | Equality can match if any value in the set matches |
| Missing attributes | Results differ from syntax errors or missing read permissions |

Example of a group:

```ldif
dn: cn=Developers,ou=Groups,dc=example,dc=org
objectClass: groupOfNames
cn: Developers
member: uid=lan,ou=People,dc=example,dc=org
member: uid=mai,ou=People,dc=example,dc=org
```

The filter `(member=uid=mai,ou=People,dc=example,dc=org)` can match if at least one `member` value satisfies the schema's equality rule. If you bring the data back to Java and only call `attrs.get("member").get()`, the application can **miss the remaining values**. When all entries are needed, process every value of the attribute.

### 9.1. An Empty Result Does Not Prove Escaping Is Right or Wrong

For example, `uid=lan*` was properly escaped by the builder, yet the LDAP server has no entry with literal UID `lan*`, so an **empty result is correct**. That is not an escaping bug.

Conversely, an unescaped filter might return many entries if the asterisk is treated as a wildcard. Therefore, test both:

- **Encoded filter structure** in unit tests.
- **Actual entry sets returned by the server** in integration tests, including fixtures with literal values containing special characters.

Never conclude input is protected solely by checking "no exception thrown".

## 10. Query Scale and Error Handling

A syntactically safe filter can still be far too broad, such as searching `(objectClass=person)` across the whole DIT. For public or high-traffic search features, control multiple dimensions:

| Measure | Responsibility |
| --- | --- |
| **Narrow Base DN** | Search only in the required business branch |
| **Appropriate Scope** | `ONELEVEL` if only direct children are needed; `SUBTREE` only when descendants are genuinely needed |
| **Specific Filter** | Prefer equality on indexed/supported attributes; avoid overly broad substrings |
| **Attributes Projection** | Request only `uid`, `cn`, `mail` when displaying a directory |
| **Count/time limits** | Cap entry count and search duration |
| **Connection timeouts** | Configure connect/read timeouts separately from search time limit |
| **Paged results** | For large volumes when supported by server; do not use `List.subList` as a substitute |
| **Rate limit/observability** | Throttle repeated expensive queries and monitor abnormal errors |

Example of searching using a filter built with `EqualsFilter` and `SearchControls`:

```java
import javax.naming.directory.SearchControls;
import org.springframework.ldap.filter.EqualsFilter;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn", "mail"});
controls.setCountLimit(50);
controls.setTimeLimit(3000); // milliseconds

String safeFilter = new EqualsFilter("uid", rawUid).encode();

List<UserPreview> users = ldapTemplate.search(
        "ou=People",
        safeFilter,
        controls,
        (Attributes attrs) -> new UserPreview(
                DirectorySearchService.firstString(attrs, "uid"),
                DirectorySearchService.firstString(attrs, "cn"),
                DirectorySearchService.firstString(attrs, "mail")
        )
);
```

This snippet assumes a class/method scope with `ldapTemplate` and `rawUid` available, in the same package as the helper in Section 4.1. It helps compare **Filter builder + SearchControls** with `LdapQueryBuilder`. In production code, avoid duplicating query-building and mapping logic across multiple services.

### 10.1. Do Not Hide Errors Behind Empty Results

An empty result set can be valid, yet LDAP can fail in other ways:

| Scenario | Application Expectation |
| --- | --- |
| Search succeeded, no matching entry | Intentional empty list |
| Value properly escaped but does not exist | Empty list; **never fall back automatically to wildcard** |
| Invalid filter syntax | Report query/programming error; do not treat as not-found |
| Account lacks search permission | Handle permission error or server visibility properly |
| Search exceeded size/time limit | Never silently treat incomplete results as complete |
| TLS handshake or connect timeout error | Report connection error; never disable TLS |
| Mapper encounters missing attribute | Handle nullable/validation per contract |

**Do not do this:**

```java
try {
    return directorySearchService.findByUid(uid);
} catch (Exception ignored) {
    return List.of();  // Wrong: makes infrastructure errors look like no user exists.
}
```

Spring LDAP translates many JNDI exceptions into runtime exceptions, though exact mappings depend on the library/server. Catch errors by root cause, retain safe context (operation type, timestamp, correlation ID), and never log passwords or full entry data.

## 11. Intentional Escaping Tests

A good test does not only test `uid="lan"`—it must also verify **inputs that carry LDAP syntactic significance**.

### 11.1. Input Matrix

| Real Input | What to Verify | Risk with String Concatenation |
| --- | --- | --- |
| `lan` | Normal equality | Usually hides bugs |
| `lan*` | Literal asterisk | Interpreted as substring |
| `*` | Literal single asterisk value | Turns into presence filter |
| `a(b)` | Parentheses inside data | Breaks filter structure |
| `north\south` | Literal backslash | Treated as escape prefix |
| String with NUL byte | NUL is encoded or rejected cleanly by validation | Invalid syntax / data corruption |
| `Nguyễn Văn An` | Unicode and whitespace | Data loss from broken custom encoding |
| Empty string | UID validation rules | Meaningless or overly broad query |
| Overly long string | Input/resource bounds | Heavy query, violates business rules |

If the directory server/schema prohibits creating an entry with a particular special value, **separate escaping tests at the unit level** and run integration tests against server-accepted values. Never alter production schemas just to create an injection test fixture.

### 11.2. Filter Builder Unit Tests

Example with JUnit 5, requiring no LDAP connection:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.Locale;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.query.LdapQuery;

class LdapQueryEscapingTest {
    @Test
    void asteriskInEqualityValueIsNotWildcard() {
        LdapQuery q = query().where("uid").is("lan*");
        String encoded = q.filter().toLowerCase(Locale.ROOT);

        assertTrue(encoded.contains("\\2a"));
        assertFalse(encoded.contains("(uid=lan*)"));
    }

    @Test
    void parenthesesAreEscapedAsData() {
        String encoded = query()
                .where("uid").is("a(b)")
                .filter().toLowerCase(Locale.ROOT);

        assertTrue(encoded.contains("\\28"));
        assertTrue(encoded.contains("\\29"));
    }
}
```

This **verifies the filter representation**; escaping behavior and hex codes in the test follow RFC 4515. Different versions/libraries may use uppercase/lowercase hex or equivalent representations; when upgrading libraries, consult the API and verify semantics rather than assuming one rigid string format.

In particular, unit tests only prove the builder emits **escape markers**. They do not prove the LDAP server applies matching rules, ACLs, or data limits properly.

### 11.3. Integration Testing on a Test Directory

With fixtures `uid=lan`, `uid=mai`, and—if schema permits—a literal UID containing an asterisk, run:

1. Equality search `uid=lan`; confirm only Lan's entry matches.
2. Equality search from input `*`; confirm it does not turn into a query fetching every entry with `uid`.
3. Equality search from `lan*`; confirm it does not accidentally return every UID starting with `lan`.
4. Searches with parentheses, backslashes, and Unicode; confirm filter structure stays intact.
5. Compare responses with `ldapsearch` using the corresponding encoded filter.
6. Verify a read-only account cannot read ACL-restricted entries/attributes, even with a valid filter.
7. Verify base DN/scope prevents queries from spilling into out-of-scope branches.
8. Test untrusted TLS certificates and server disconnects; keep infrastructure errors distinct from empty results.
9. Test size/time limits; never treat truncated results as complete.

### An Equivalent ldapsearch Example

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" -W \
  -b "ou=People,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan))" \
  uid cn mail
```

In the CLI tool, the filter here is a **practitioner-controlled constant**. If you need to supply dynamic values into a filter, generate an RFC 4515-encoded string; also never concatenate raw input into shell commands. `-W` prompts for the password interactively; never put passwords in commands or shell history.

## 12. Common Mistakes When Using Query Builder

| Mistake | Why It Is Dangerous or Wrong | Fix |
| --- | --- | --- |
| Concatenating `"(uid=" + raw + ")"` | Input with `*`, parens, or backslash alters filter meaning | `.where("uid").is(raw)` or `EqualsFilter` |
| Manually escaping then passing to `.is(...)` | Can **double-escape** and search for the wrong value | Pass the **raw** value to the builder |
| Using `.like(raw + "*")` with uncontrolled raw input | User's asterisk can act as a wildcard | Escape the literal part first; append only intentional wildcards |
| Letting callers specify arbitrary attribute names | Can query unintended or sensitive attributes | Allowlist attribute names and enforce permissions |
| Letting callers specify arbitrary base DNs | Search scope can escape business branches | Take base from configuration and approved branches |
| Using `LdapNameBuilder` to escape filters | DNs and filters follow different rules | DN builder for DNs; filter/query builder for filters |
| Fetching all and running `Stream.filter` in Java | Excess data already transferred; breaks pagination | Push appropriate conditions into the LDAP search |
| Using an equality filter while expecting substring | Wrong operator choice, not an escaping bug | Clarify equality/prefix/substring contract |
| Reading entire entries when only email is needed | Sensitive data may be fetched unnecessarily | Set appropriate `attributes(...)` |
| Treating empty search as invalid credentials | Search does not authenticate users | Separate authentication from search |
| Catching all exceptions and returning empty | Hides TLS, ACL, timeout, and schema failures | Classify errors and report proper status |
| Testing only ordinary inputs | Misses injection or broken escaping | Test asterisks, parens, backslashes, NUL, Unicode |

## 13. Comprehensive Exercise: Safe Employee Search by Filter

**Context:** An internal API uses `Spring LDAP` and `LdapTemplate` to look up employees under `ou=People,dc=example,dc=org`. Users can submit a UID or a name starting with a prefix; the application must return only `uid`, `cn`, and `mail`.

**Practice requirements:**

1. Configure `ContextSource` with base `dc=example,dc=org`, a read-only service account, and LDAPS with certificate verification.
2. Implement `findByUid(String rawUid)` using `LdapQueryBuilder` and the equality operator; reject blank UIDs and enforce length limits.
3. Implement `findByNamePrefix(String rawPrefix)`, ensuring only the code-added asterisk acts as a wildcard while any asterisk inside input remains literal.
4. Do not let clients pick attribute names or base DNs freely. If the API supports field selection, allow only allowlisted values.
5. Apply `attributes("uid", "cn", "mail")`; handle missing `mail`.
6. Implement the same equality query with `EqualsFilter` to compare filter generation and results with the query builder.
7. Add tests for `uid="*"`, `uid="lan*"`, `uid="a(b)"`, values with backslashes, and Unicode names.
8. Demonstrate that unit tests for filter structure and tests against a test directory server serve distinct purposes.
9. Restrict scope, entry count, and duration, and handle ACL/TLS/timeout errors distinctly; never turn directory errors into empty results.
10. Compare a safe equality query against a substring query with leading/trailing wildcards on the same fixture; record entry counts, latency, and actually returned attributes.

**Acceptance criteria:**

- Inputs containing asterisks do **not** turn equality comparisons into wildcards.
- Filter escaping and DN escaping are applied **in their proper contexts**, with no double-escaping.
- Searches touch only authorized branches and return only required business attributes.
- Nowhere is a raw filter concatenated from request data or is a client allowed to supply complete filter syntax.
- Tests cover filter structure, result integration tests, and real LDAP error scenarios.
- "Not found" cases are distinguished from connection, authentication, and permission errors.

### Self-Check Questions

**Question 1.** Why does `(uid=*)` not mean searching for a literal UID equal to an asterisk?

**Answer:** In LDAP filters, `(uid=*)` is a presence assertion. To search for a literal `*` value, use the equality builder or RFC 4515 representation such as `(uid=\2a)`.

**Question 2.** When using `query().where("uid").is(rawUid)`, should you call `LdapEncoder.filterEncode(rawUid)` beforehand?

**Answer:** No. Pass the **raw** value so the builder encodes it exactly once. Pre-encoding can cause the escape backslash itself to be encoded a second time.

**Question 3.** How do `.like("Lan*")` and `.is("Lan*")` differ?

**Answer:** `like` represents a substring pattern with wildcards; `is` represents equality against a literal value that includes an asterisk.

**Question 4.** Is using `LdapQueryBuilder` enough to stop an endpoint from reading entries outside an authorized branch?

**Answer:** No. The builder protects filter structure and values; the application must still fix/validate base DN, scope, returned attributes, caller authorization, and LDAP ACLs.

**Question 5.** When filtering by the `uid` attribute, do you need to request it in `attributes(...)` if you want to display the UID?

**Answer:** Yes. Attributes used in filters are not automatically returned unless included in the projection.

**Question 6.** Why can the same valid filter yield different results on two LDAP servers?

**Answer:** Schemas, matching rules, ACLs, DIT layout, stored data, limits, and implementations may differ. Proper escaping only guarantees syntactic representation of values—it does not define all comparison rules.

**Question 7.** If `uid=lan*` is properly escaped and the query returns empty, can you automatically fall back to `(uid=lan*)`?

**Answer:** You should not. Doing so changes the contract from equality to substring, potentially returning unintended entries. If the product wants approximate matching, implement it as a dedicated feature with clear boundaries.

**Question 8.** Can `LdapNameBuilder` be used to escape the value of `(member=...)`?

**Answer:** If the value is a DN, use the DN builder **first** to construct a valid name. Then pass the DN string as a **value** to the filter builder; do not skip the filter encoding step.

## Summary

**Query builder and value escaping** keep the boundary intact between **user-supplied data** and **LDAP filter syntax**. In Spring LDAP, prefer `LdapQueryBuilder.where(...).is(rawValue)` or `EqualsFilter`, `AndFilter`, and `OrFilter` when building dynamic criteria. Pass **raw values** to the builder; use wildcards only when business logic explicitly selects substring search, and escape all literal portions of the pattern.

For DNs/RDNs, use `LdapNameBuilder` instead of filter escaping. After building a sound query, the system still requires constrained base DNs/scopes, attribute projections, LDAP ACLs, application authorization, TLS, timeouts, paging, proper pooling, and integration testing against a real directory server. The builder helps prevent **filter injection**, yet it does **not** replace designing access control or operating the directory securely.

### References

- **RFC 4515 — LDAP: String Representation of Search Filters**: assertion value syntax and escaping.
- **RFC 4511 — LDAP: The Protocol**: SearchRequest, filters, and operation limits.
- **RFC 4512 — LDAP: Directory Information Models**: entries, schemas, attributes, and matching rules.
- **RFC 4514 — LDAP: String Representation of Distinguished Names**: DNs/RDNs and value representation in names.
- **RFC 4517 — LDAP: Syntaxes and Matching Rules**: value comparison rules.
- **Spring LDAP Reference Documentation**: `LdapQueryBuilder`, `LdapTemplate`, `LdapClient`, structured filters, ODM, and `ContextSource` usage.
- **Spring LDAP Javadoc**: `org.springframework.ldap.query.LdapQueryBuilder`, `org.springframework.ldap.filter.EqualsFilter`, `org.springframework.ldap.support.LdapEncoder`, and `LdapNameBuilder` (check your exact library version).
- **Java SE JNDI API**: `javax.naming.directory.DirContext`, `SearchControls`, and filter arguments.
