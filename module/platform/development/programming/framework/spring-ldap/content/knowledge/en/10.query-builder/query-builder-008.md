# Comparing Query Builder with String Filters in Spring LDAP

## 1. One Question, Two Ways to Write an LDAP Search

Suppose an HR management application needs to **find the user with `uid=alice` across all child OUs of `ou=people`**, returning only name and email. With Spring LDAP, we can write an **LDAP filter string** and pass it to `LdapTemplate`, or use **`LdapQueryBuilder`** to describe the entire query.

**Approach A — fixed filter string:**

~~~java
List<String> names = ldapTemplate.search(
        "ou=people",
        "(&(objectClass=inetOrgPerson)(uid=alice))",
        (AttributesMapper<String>) attrs ->
                String.valueOf(attrs.get("cn").get())
);
~~~

**Approach B — query builder:**

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("cn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("alice");

List<String> names = ldapTemplate.search(
        query,
        (AttributesMapper<String>) attrs ->
                String.valueOf(attrs.get("cn").get())
);
~~~

Both examples express the idea of **filtering `inetOrgPerson` entries with a specific UID**, yet they should not be treated as identical across *every parameter*: Approach A uses a simple overload relying on that overload's default scope and attribute set; Approach B explicitly sets scope and requested attributes. For a fair comparison of results, you must align **base, scope, filter, attributes, limits, bind identity, and data**.

This lesson sits in the **Query builder** chapter of the **Spring LDAP** module. The focus is when to use the builder, when string filters remain reasonable, how to prevent LDAP injection, how filters differ from DNs, how to express AND/OR logic, and how to test and operate over authorized TLS connections.

**After this lesson, you will be able to:**

- Compare readability, safety, and maintainability between the two approaches.
- Build queries using `LdapQueryBuilder` or RFC 4515-compliant filter strings.
- Use `Filter` classes to assemble complex filters without concatenating user data into strings.
- Distinguish **filter value** escaping from **DN/RDN** escaping.
- Verify whether two queries are genuinely equivalent against an LDAP server.

## 2. Separating Three Layers: Query Description, Filter Expression, and Execution

An LDAP Search query contains more than just a filter:

~~~text
Application
    |
    +-- Base DN                  (which entry to search from?)
    +-- Search scope             (base / one-level / subtree?)
    +-- Filter                   (which entries match the condition?)
    +-- Returning attributes     (which attributes to retrieve?)
    +-- Size / time limits       (resource bounds?)
    |
    v
 LdapQuery or LdapTemplate overload
    |
    v
 LdapTemplate.search(...)
    |
    v
 ContextSource -> DirContext/JNDI -> LDAP server
    |
    v
 ACL + schema + data + matching rules
    |
    v
 Mapper -> Java results
~~~

| Component | Example | Role |
| --- | --- | --- |
| **String filter** | `(&(objectClass=inetOrgPerson)(uid=alice))` | Condition expression only |
| **`Filter` object** | `new EqualsFilter("uid", uid)` | Builds a structured condition expression, then `encode()` |
| **`LdapQueryBuilder`** | `query().base(...).where(...).is(...)` | Builds base/scope/attributes/filter/limits description |
| **`LdapQuery`** | Resulting `query` object | Describes an LDAP Search; not yet executed |
| **`LdapTemplate`** | `search(query, mapper)` | Sends the query and manages context/results |
| **`ContextSource`** | `LdapContextSource` | Connects to LDAP, binds, configures base DN |

**A filter string does not connect to LDAP on its own**, nor does a builder access the server by itself. Both must ultimately be sent through a client and evaluated by the LDAP server.

### 2.1. Base DN Is Not Inside the Filter Expression

Suppose the LDAP tree is:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=alice
│   ├── ou=engineering
│   │   └── uid=bob
│   └── ou=sales
│       └── uid=carol
└── ou=groups
    └── cn=developers
~~~

When `ContextSource` has base `dc=example,dc=org`, the relative search base `ou=people` becomes `ou=people,dc=example,dc=org`. Even with `(uid=alice)` in the filter, it will not search in `ou=groups` if the chosen search base is `ou=people`.

Similarly, **ONELEVEL** inspects only direct children; **SUBTREE** inspects the base entry and all descendants. A valid string filter can still miss users in deep OUs if the scope is inappropriate.

## 3. LDAP String Filters: Powerful, Common, Yet Easy to Misuse

LDAP search filters follow standard syntax, typically written as parenthesized expressions.

~~~ldap
(uid=alice)
(&(objectClass=inetOrgPerson)(uid=alice))
(|(uid=alice)(uid=bob))
(&(objectClass=inetOrgPerson)(mail=*))
~~~

Symbols to remember:

| Symbol | Meaning | Example |
| --- | --- | --- |
| `=` | Equality filter | `(uid=alice)` |
| `&` | AND | `(&(objectClass=person)(uid=alice))` |
| `|` | OR | `(|(uid=alice)(uid=bob))` |
| `!` | NOT | `(!(uid=alice))` |
| `*` | Presence or substring wildcard by position | `(mail=*)`, `(cn=Ali*)` |
| `>=` / `<=` | Comparison via ordering matching rule | `(createTimestamp>=20260101000000Z)` |

**Advantages of string filters** are brevity, easy comparison with RFC/LDAP logs, and easy replay via `ldapsearch`. When a filter is a code-reviewed constant, holds no dynamic values, and is simple, this style can fit very well.

**Disadvantages** arise once applications concatenate dynamic fragments: mismatched parentheses, AND/OR logic bugs, unintended wildcards, broken escaping, and poor maintainability as optional conditions grow.

### 3.1. Fixed Filters Differ from Filters with Dynamic Input

**Trusted constant:**

~~~java
String filter = "(&(objectClass=inetOrgPerson)(mail=*))";
~~~

**Avoid when `uid` comes from HTTP/forms:**

~~~java
String unsafeFilter =
        "(&(objectClass=inetOrgPerson)(uid=" + uid + "))";
~~~

The second string puts untrusted data into **filter grammar**. Even if a developer only intended equality, users can inject special characters that broaden the filter or break syntax.

## 4. Query Builder: Expressing Conditions Instead of Gluing Text

`LdapQueryBuilder` is an API that constructs `LdapQuery` piece by piece. Example:

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery query = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(uid);
~~~

Meaning of each call:

1. `query()`: starts building the query description.
2. `base("ou=people")`: chooses the search root relative to `ContextSource`'s base.
3. `searchScope(SearchScope.SUBTREE)`: searches all descendants in the branch, including the base.
4. `attributes(...)`: requests only the attributes the application needs to read.
5. `where(...).is(...)` and `and(...).is(...)`: builds equality and AND conditions.
6. Variable `query`: the resulting description, **has not called the LDAP server yet**.

Compared to manual string filtering, the builder makes base/scope/attributes and conditions immediately visible during code review. More importantly, values passed to methods like `is(uid)` are encoded per filter syntax instead of being spliced straight into LDAP grammar.

> **Limitation:** the builder helps produce valid expressions from values, but it does not check whether the UID exists, whether the account has permission to search, whether the attribute is defined in the schema, or whether the filter performs well on the server.

### 4.1. Running Queries with LdapTemplate

A repository can directly execute the query and map results:

~~~java
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Repository;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Repository
public class DirectorySearchRepository {

    private final LdapTemplate ldapTemplate;

    public DirectorySearchRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findDisplayNamesByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery q = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("cn")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(
                q,
                (AttributesMapper<String>) attrs -> {
                    Attribute cn = attrs.get("cn");
                    return cn == null ? null : String.valueOf(cn.get());
                }
        );
    }
}
~~~

`search` normally returns an empty list if no entry matches. It can throw exceptions when the base DN does not exist, the server is unavailable, bind fails, or access policy rejects the request. **Never turn all errors into an empty list**.

If multiple OUs contain the same UID, an LDAP search can return multiple entries. Do not blindly pick the first result when business logic requires a unique identifier.

## 5. Direct Comparison of Both Approaches with Identical Parameters

To compare both styles fairly, align **base**, **scope**, **returning attributes**, **filter**, **credentials**, and **mapper**.

### 5.1. String Filter Combined with SearchControls

~~~java
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"cn"});
controls.setCountLimit(100L);
controls.setTimeLimit(5000);

String fixedFilter =
        "(&(objectClass=inetOrgPerson)(uid=alice))";

List<String> fromString = ldapTemplate.search(
        "ou=people",
        fixedFilter,
        controls,
        (AttributesMapper<String>) attrs -> {
            Attribute cn = attrs.get("cn");
            return cn == null ? null : String.valueOf(cn.get());
        }
);
~~~

The snippet assumes `ldapTemplate` is already available. It uses JNDI's `SearchControls` to set scope, attribute list, and limits. The `fixedFilter` is a known **constant**, with no user values concatenated.

### 5.2. Same Query with LdapQueryBuilder

~~~java
import java.util.List;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery q = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("cn")
        .countLimit(100)
        .timeLimit(5000)
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("alice");

List<String> fromBuilder = ldapTemplate.search(
        q,
        (AttributesMapper<String>) attrs -> {
            Attribute cn = attrs.get("cn");
            return cn == null ? null : String.valueOf(cn.get());
        }
);
~~~

Without hitting special limits or ACL differences, both queries **are expected to select the same set of entries and attributes**. LDAP results do not guarantee stable ordering by default: when testing, compare **sets of DNs or identifier values**, not just list positions.

Both snippets show: **a string filter does not inherently lack scope or limit controls**, because those parameters can be configured via `SearchControls`. The benefit of the query builder here is **consolidating the query description** into a clean fluent expression, rather than unlocking an entirely new search capability.

### 5.3. Pros and Cons Comparison Table

| Criterion | String Filter | Query Builder |
| --- | --- | --- |
| Simple constants | Short, readable, maps directly to LDAP filter | Longer, yet consistent API |
| Dynamic values | Must handle safety manually if concatenating strings | Operations like `is(value)` encode values properly |
| Multi-condition logic | Easy to misplace parentheses and operators when concatenating | Easier to express with builder/filter objects |
| Base, scope, attributes | Set separately in overload/`SearchControls` | Bundled together in `LdapQuery` |
| Limits | Uses `SearchControls` or equivalent API | Can declare count/time limits |
| Flexibility | Can express any standard filter syntax if written right | Depends on operators supported by builder; can combine `Filter` objects |
| Debugging | Filter string is explicit, easy to run with `ldapsearch` | Generated expression inspectable via appropriate APIs/tools |
| Schema, ACLs, performance | Still decided by server | **Still decided by server** |
| Injection risk | High if concatenating input directly | Significantly reduced via expression-building/value-escaping API |

**Rule of thumb:** prefer the builder or `Filter` objects for dynamic input; reviewed constant string filters remain reasonable when simple and free of injection surface.

## 6. Core Difference: Escaping Filter Values

LDAP filters have their own escaping syntax. Per string filter representation, the following characters must be encoded when they appear **as literal data** inside a value:

| Literal Character | Encoding in LDAP Filter Value |
| --- | --- |
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| Backslash `\` | `\5c` |
| NUL | `\00` |

This is escaping for **LDAP filters**, **not** DNs/RDNs. Beyond these characters, invalid bytes in UTF-8 representation must be handled per filter standards and library rules—do not replace a few characters with simple string operations and assume you have a complete encoder.

### 6.1. Unintended Wildcard Example

Suppose an interface allows searching for a literal UID. A user enters `*`.

**If concatenated directly:**

~~~java
String unsafeFilter = "(uid=" + userProvidedUid + ")";
// userProvidedUid = "*" produces (uid=*).
~~~

In LDAP, `(uid=*)` is a **presence filter**, which can match a huge number of entries having a UID attribute—completely different from "UID equals the literal asterisk character".

**If using the builder:**

~~~java
LdapQuery q = query()
        .base("ou=people")
        .where("uid").is(userProvidedUid);
~~~

The builder treats `*` as a **data character in an equality value**, avoiding turning it into a wildcard/presence filter. This does not mean a UID containing an asterisk is necessarily valid by business policy; validation must still check it.

### 6.2. A Small Example with EqualsFilter

Spring LDAP provides `EqualsFilter` to encode equality filters without manually escaping each character:

~~~java
import org.springframework.ldap.filter.EqualsFilter;

String encoded = new EqualsFilter("uid", "a*b").encode();
// The '*' inside the value gets escaped instead of acting as a wildcard.
~~~

The library's filter encoder keeps handling consistent. **Never manually escape and then pass the escaped string into the builder**, as this can cause double escaping and search for the wrong data.

### 6.3. Comma Differs Between Filter and DN

In the equality filter `(cn=Nguyen, Alice)`, the comma does not split the filter structure. In a DN, however, a comma is the RDN separator and must be escaped when it appears inside an RDN's **value**.

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("cn", "Nguyen, Alice")
        .build();
~~~

`LdapNameBuilder` constructs/escapes DNs per name structure. **Never use LDAP filter escaping in place of DN escaping**, and never build DNs with unchecked string concatenation.

## 7. AND, OR, and Nested Conditions

For simple filters, both styles are easy to read:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=alice))
~~~

Equivalent builder:

~~~java
LdapQuery q = query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("alice");
~~~

When business rules get more complex—for example, **user is `inetOrgPerson` and UID is `alice` or `bob`**—the filter has two levels of grouping:

~~~ldap
(&(objectClass=inetOrgPerson)(|(uid=alice)(uid=bob)))
~~~

Do not assemble nested groups via unreadable string concatenation. Spring LDAP's **filter objects** express nested logic clearly:

~~~java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.OrFilter;
import org.springframework.ldap.filter.EqualsFilter;

OrFilter acceptedUids = new OrFilter();
acceptedUids.or(new EqualsFilter("uid", "alice"));
acceptedUids.or(new EqualsFilter("uid", "bob"));

AndFilter combined = new AndFilter();
combined.and(new EqualsFilter("objectClass", "inetOrgPerson"));
combined.and(acceptedUids);

String encodedFilter = combined.encode();
~~~

We can pass the encoded expression to the overload accepting a filter string, along with suitable attributes and scope:

~~~java
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn"});

List<String> names = ldapTemplate.search(
        "ou=people",
        encodedFilter,
        controls,
        (AttributesMapper<String>) attrs ->
                String.valueOf(attrs.get("cn").get())
);
~~~

**Distinguish three things:**

- **Handwritten string filter:** an expression assembled directly by the developer.
- **`Filter.encode()`:** also returns a filter string, but generated from structured objects.
- **`LdapQueryBuilder`:** describes the entire search request; some conditions can be created via its fluent API, while very complex conditions can be built using appropriate `Filter` objects.

Pick the API based on practical requirements and your Spring LDAP version. You do not have to force every deeply nested expression into either a hand-concatenated string or an unreadable fluent method chain.

### 7.1. Understanding Grouping Matters, Not Just Escaping

Escaping data will not fix a logic bug. Consider two different expressions:

~~~ldap
(&(objectClass=inetOrgPerson)(|(uid=alice)(uid=bob)))
(|(&(objectClass=inetOrgPerson)(uid=alice))(uid=bob))
~~~

The second expression **can** select `uid=bob` even if that entry does not have `objectClass=inetOrgPerson`, because the right-hand OR branch checks only UID. Using builder/filter objects expresses grouping more cleanly, yet the author must still understand business rules and test the results.

## 8. When Should String Filters Still Be Used?

Using a builder **does not mean every string filter is wrong**. Valid strings remain a good tool in several scenarios:

1. **Constant, small, easy-to-verify queries:** such as `(objectClass=organizationalUnit)` in an internal admin tool.
2. **Cross-checking with LDAP tools:** copying a fixed string into `ldapsearch` for diagnostics.
3. **Certain advanced filter forms:** convenient for expressing specialized syntax or extensible matching when your library version's builder API lacks ergonomic support.

However, if a filter expression includes **data from HTTP, CLI, files, or external sources**, never splice it directly into a string. Use appropriate encoding/filter builder APIs or safe parameterization mechanisms supported by that JNDI/LDAP client version. Do not assume `String.format(...)` or `replace(...)` is an auto-escaping binding mechanism.

**Reasonable fixed filter example:**

~~~java
String staticFilter = "(&(objectClass=inetOrgPerson)(mail=*))";
~~~

**Example not to use with user data:**

~~~java
String unsafeFilter =
        "(&(objectClass=inetOrgPerson)(uid=" + inputUid + "))";
~~~

Even for highly specialized filters, using strings still requires RFC 4515 review, schema/matching-rule verification, and protecting dynamic value slots with a grammar-aware encoder.

## 9. Attributes, Limits, and Search Scope: Where the Builder Is Easier to Inspect

A filter only determines **which entries match**; it cannot determine which attributes are returned or how pagination works.

With the query builder:

~~~java
LdapQuery limited = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn")
        .countLimit(100)
        .timeLimit(5000)
        .where("objectClass").is("inetOrgPerson");
~~~

With a string filter and `SearchControls`, you can still configure the exact equivalent:

~~~java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn"});
controls.setCountLimit(100L);
controls.setTimeLimit(5000);

String filter = "(objectClass=inetOrgPerson)";
~~~

**Notes on limits:**

- `countLimit(100)` and `setCountLimit(100L)` do not guarantee the system received the **entire** result set.
- `timeLimit(5000)` is a limit at the search operation layer; connection open / TCP read timeouts are separate concerns.
- The LDAP server may enforce tighter limits, returning `sizeLimitExceeded` or `timeLimitExceeded`.
- Very large queries may need **paging** using an appropriate LDAP control if supported by the server. A count limit does not automatically become paging.
- Request only required attributes to reduce network payload. Operational attributes like `createTimestamp` may need to be requested explicitly.

The advantage of the builder is concentrating many decisions into **a single easy-to-review query description**, though the builder itself does not build indexes, fix ACL mistakes, or automatically optimize every query.

## 10. Configuring ContextSource and Bind Identity

To run examples in a Spring application, declare `LdapContextSource` and `LdapTemplate`. Simple example:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfiguration {
    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
~~~

~~~yaml
# application.yml: illustration with a test LDAP server
app:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

A `ContextSource` configured with base DN `dc=example,dc=org` typically interprets `search("ou=people", ...)` as searching from `ou=people,dc=example,dc=org`. Do not repeat that suffix in a relative DN position without checking.

When using Spring Boot's LDAP auto-configuration, you can set `spring.ldap.*` properties instead of defining beans manually; avoid declaring two beans with the same responsibility without knowing which one the repository receives.

A search-only account should have **minimum read permissions** on the needed OUs; the Spring LDAP builder does not grant permissions. Nor should building a query successfully be mistaken as proof the LDAP server is healthy: actual connection and bind are usually verified only when executing an operation.

## 11. Cross-Checking Results with ldapsearch

Use a test server and dummy data. A query equivalent in base/scope/filter/attributes:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-reader,ou=system,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=alice))" \
  cn mail
~~~

In this tool:

- `-H` chooses the LDAP/LDAPS URL.
- `-D` and `-W` specify the bind DN and prompt for the password.
- `-b` is the **full base DN**.
- `-s sub` selects subtree scope.
- The filter string is double-quoted so the shell does not interpret special characters.
- `cn mail` are the attributes requested to return.

If `ldapsearch` succeeds while Java returns different results, compare bind identity, effective base DN, scope, filter, returning attributes, server endpoint, and limits. Two queries looking alike in their filter alone is not enough to claim they are equivalent.

### 11.1. Do Not Confuse a DN with a Filter

The LDAP filter `(uid=alice)` is a condition **selecting entries**. The DN `uid=alice,ou=people,dc=example,dc=org` is an **entry's location**. When the exact DN is known, `LdapTemplate.lookup(...)` may be more appropriate than a subtree search. When a UID resides in an unknown OU, a query with subtree scope and the right filter locates that DN.

## 12. Security and Operational Errors: Both Styles Require Defense

No way of building filters replaces TLS, ACLs, schemas, and resource controls.

### 12.1. TLS and Credentials

- Use `ldaps://` with certificate and hostname verification, or StartTLS configured properly **before** simple bind on channels requiring protection.
- Simply using an `ldap://` URL does **not** automatically enable StartTLS.
- Load bind passwords from a secure secrets source; never hard-code or log them.
- If using pooling, verify connection state, bind identity, and TLS/StartTLS compatibility; never mistakenly reuse a context bound as a different user.

### 12.2. Errors to Distinguish

| Symptom / Code | Root-Cause Group | Resolution |
| --- | --- | --- |
| Empty result | No matching entry or base/scope/ACL excludes it | Check DN, filter, permissions, and data |
| LDAP **87 / filterError** | Invalid filter syntax | Verify parentheses, structure, and escaping |
| LDAP **18 / inappropriateMatching** | Attribute does not support that matching rule | Check schema |
| LDAP **32 / noSuchObject** | Base DN does not exist or is invisible | Check relative/absolute DN |
| LDAP **50 / insufficientAccessRights** | Bind account lacks permissions | Inspect ACLs; do not escalate privileges arbitrarily |
| LDAP **3 / timeLimitExceeded** | Search time limit exceeded | Narrow base/filter, check indexes and limits |
| LDAP **4 / sizeLimitExceeded** | Result limit exceeded | Consider paging / appropriate limits |
| TLS/bind/connection failure | Invalid endpoint, credentials, certificate, or network | Check infrastructure; never classify as "not found" |

Specific messages and how servers redact details may vary. Never expose raw sensitive diagnostic messages from an LDAP server on public APIs; log minimal context such as operation type, error code, and correlation ID.

### 12.3. Performance and Overly Broad Query Risks

Even a properly used query builder can generate `(objectClass=*)` over a huge base, causing heavy load. Pick a narrow base, appropriate scope, indexed attributes where possible, size/timeout limits, and paging when reading large sets is required.

Character escaping does not replace an **attribute allowlist**, input validation, caller authorization, or data length limits. Never let clients pick arbitrary base DNs or attribute names merely because the builder resists parenthesis injection.

## 13. Testing Equivalence and Filter Injection Resistance

A good test suite verifies **both query construction and execution results against an LDAP server**. Mocks can only confirm Java code called expected methods; they cannot prove server ACLs or matching rules take effect.

### 13.1. Testing Filter Boundary Data

| Input UID Value | Hand-Concatenated String Filter | Equality Builder |
| --- | --- | --- |
| `alice` | Usually works as expected | Searches literal `alice` |
| `*` | `(uid=*)` is a presence filter, can broaden results | Searches literal `*` after escaping |
| `a*b` | Can accidentally become a substring filter | Searches literal `a*b` |
| String containing `(` or `)` | Risk of broken syntax | Escapes data characters |
| String containing backslash | Easy to mis-escape | Builder encodes value properly |

Also test empty inputs, overly long inputs, valid Unicode, and values violating application naming rules. Use dummy data and never rely on real accounts to construct special-character examples.

### 13.2. Unit Test for Asterisk Encoding

A concise check requiring no LDAP connection:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.ldap.filter.EqualsFilter;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LdapFilterEncodingTest {

    @Test
    void literalAsteriskIsEscaped() {
        String filter = new EqualsFilter("uid", "a*b").encode();
        assertEquals("(uid=a\\2ab)", filter);
    }
}
~~~

In a Java string, `\\` represents one literal backslash. The assertion verifies that the asterisk is represented as a hex escape, **not** a wildcard character. If encoding output across library versions differs in escape style while staying standards-compliant, test semantics rather than coupling tests to every serialization detail.

### 13.3. Integration Testing Both Approaches

With a test directory having entries across multiple child OUs:

1. Configure identical URL, base DN, bind credentials, and ACLs for both queries.
2. Use a constant filter and `SearchControls.SUBTREE_SCOPE`; run `ldapTemplate.search(...)`.
3. Use `LdapQueryBuilder` with the same base, scope, filter, attributes, and limits; run again.
4. Compare sets of identifiers/DNs, without relying on LDAP return order.
5. Test a user in a deep child OU to demonstrate why `SUBTREE` scope is needed.
6. Test `*` and `a*b` as literal UIDs; the builder must not broaden the filter into presence/substring unintentionally.
7. Test an invalid base DN, an under-privileged account, and TLS failures to prove not every failure is a filter syntax error.
8. Set low count/time limits on an appropriate dataset and verify the application does not treat incomplete results as complete.

### 13.4. Reading Multi-Valued Attributes Properly

If a result contains multiple `telephoneNumber` or `description` values, a mapper calling only `Attribute.get()` reads just one value. To inspect the full result set, iterate `Attribute.getAll()` per the JNDI contract. This is a **mapping** concern, not a bug in string filters or the query builder.

## 14. Hands-On Exercise: Migrating from String Filters to the Builder

**Context:** A REST service looks up profiles by UID in `ou=people`. Initially the code used a string:

~~~java
String filter =
        "(&(objectClass=inetOrgPerson)(uid=" + inputUid + "))";
~~~

Follow these steps:

1. Write out the full search query: base DN, SUBTREE scope, filter, returning attributes, and limits.
2. Identify exactly why concatenating `inputUid` can alter filter meaning when input contains `*`.
3. Replace it with `LdapQueryBuilder.query()` using `.base("ou=people")`, `.searchScope(SearchScope.SUBTREE)`, and `.where("uid").is(inputUid)`.
4. Add the `objectClass=inetOrgPerson` condition and request only `uid`, `cn`, and `mail`.
5. Build the query with suitable count/time limits; if full data is needed, explain why paging is required rather than just raising limits.
6. Build a filter combining an OR of two UIDs AND-ed with object class using `OrFilter` / `AndFilter` / `EqualsFilter`; never concatenate parentheses manually.
7. Test both approaches on multi-level OU test data; compare returned entry sets for normal UIDs.
8. Test UIDs containing asterisks and parentheses to confirm the new code treats them as literals without broadening the condition.
9. Verify LDAPS, truststore, read-only account, and exception handling when the server rejects or cannot be reached.
10. Document why the builder or a constant filter is chosen for each use case, and never inject untrusted user data into manual filter strings.

**Self-Check Questions:**

1. Why is `LdapQuery` not just a filter string?
2. Can two `ldapTemplate.search(...)` overloads with the same condition string but different scopes return the same results?
3. Why does `(uid=*)` differ from equality against a UID whose literal value is `*`?
4. How does LDAP filter escaping differ from DN/RDN escaping?
5. When OR-ing two UIDs alongside an object class condition, what role does grouping play?
6. What is the main benefit of `LdapQueryBuilder`, and which problems does it **not** solve?
7. When is a fixed string filter an acceptable choice?
8. Why must you compare base, scope, returning attributes, ACLs, and limits to verify two queries are equivalent?
9. Why does a count limit not prove the client read the entire subtree?
10. Why is testing filter encoding alone insufficient to confirm a query works on a real LDAP server?

## 15. Summary

**String filters** describe LDAP **conditions** as text; **`LdapQueryBuilder`** describes the **entire query** including base, scope, filter, returning attributes, and limits. **`LdapTemplate`** executes it through `ContextSource`. **Fixed, trusted** string filters remain useful, whereas concatenating dynamic values directly risks broken syntax or LDAP injection. For external data, prefer the builder or `Filter` classes like `EqualsFilter`, `AndFilter`, and `OrFilter` to maintain controlled structure and escaping. Regardless of approach, final results still depend on DNs, search scope, schemas, matching rules, ACLs, and server data. Combining verified TLS, least privilege, search limits, and integration testing forms the foundation for safe, clear, and maintainable LDAP lookups.
