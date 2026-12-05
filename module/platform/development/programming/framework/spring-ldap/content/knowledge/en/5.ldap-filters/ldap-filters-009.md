# Never Concatenate Filter Strings from Unencoded Input

A Java application can use **Spring LDAP** to look up accounts in an LDAP directory via `LdapTemplate`, `LdapClient`, or a DAO layer based on LDAP ODM. When searching by username, email, or group, developers frequently need to combine multiple conditions into an **LDAP search filter**. If data from an HTTP request, form, or external system is **concatenated directly into a filter string**, that input can be interpreted as **LDAP operators or syntactic structure**. This is the root cause of **LDAP filter injection**.

The central rule of this lesson in the **LDAP Filters** chapter is:

> **The query structure must be decided by the application; untrusted data must be handled strictly as values to match and never allowed to become filter syntax.**

This lesson explains why this rule is necessary, how to express filters safely using Spring LDAP APIs, which characters must be escaped under RFC 4515, how to handle intentional wildcards, and how to test queries to prevent wrong entry matches, data exposure, or overly broad searches.

## 1. Placing the filter properly in an LDAP operation

An LDAP search request typically specifies independent components:

| Component | Example | Meaning |
| --- | --- | --- |
| Base DN | `ou=people,dc=example,dc=org` | Which branch to start searching from |
| Search scope | `SUBTREE` | Search base and descendant entries |
| Filter | `(&(objectClass=inetOrgPerson)(uid=linh))` | Which entries qualify as matches |
| Requested attributes | `uid`, `cn`, `mail` | Which attributes to return |
| Limits | Result count, time limit | Control query cost and execution bounds |

A filter consists of parenthesized checks:

~~~ldap
(uid=linh)
(&(objectClass=inetOrgPerson)(uid=linh))
(|(uid=linh)(uid=mai))
(!(employeeType=contractor))
~~~

The logical operators `&`, `|`, and `!` represent AND, OR, and NOT respectively; each child filter must have its own parentheses. The `*` character can serve as a wildcard in substring matching or inside a presence check `(mail=*)`.

**Crucial distinction:** base DN tells the server **where** to search, the filter tells it which entries **match**, and the bind account plus ACLs decide which data is **permitted to be read**. Filter escaping does not replace access control, TLS, query limits, or user authentication.

## 2. Why direct string concatenation is dangerous

Consider an application exposing an endpoint to look up an employee by `uid`:

~~~java
// UNSAFE: uid is supplied by the HTTP caller.
public String unsafeFilter(String uid) {
    return "(&(objectClass=inetOrgPerson)(uid=" + uid + "))";
}
~~~

With valid input `linh`, the output looks right:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=linh))
~~~

However, if the input is:

~~~text
*)(uid=*
~~~

then the concatenated string becomes:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=*)(uid=*))
~~~

Before the alteration, the application intended to **match one exact `uid`**. Afterward, the filter matches entries of class `inetOrgPerson` that **simply have a `uid` attribute**, usually matching a huge set of accounts. `*` turned into a presence condition, while `)` and `(` altered the condition boundaries.

This example shows an attack that alters **search logic**. Actual impact depends on base DN, search scope, ACLs, schema, and server limits. The attack does not automatically bypass ACLs; nevertheless, a broadened query can still expose data the application's service account is permitted to read or consume excessive resources.

Diagram showing how the vulnerability occurs:

~~~mermaid
flowchart TD
    A["HTTP request: user-entered uid"] --> B{"Application builds LDAP filter"}
    B -->|"Direct string concatenation"| C["Input injects parentheses / wildcard"]
    C --> D["Filter structure is altered"]
    D --> E["Query becomes overly broad or unintended"]
    B -->|"Filter builder and value escaping"| F["Input stays literal data"]
    F --> G["Filter structure controlled by application"]
    G --> H["LDAP server applies matching rules and ACLs"]
~~~

**No malicious Java code is required for injection to happen.** The flaw lies in inserting user input into a query language with its own syntax without proper encoding.

## 3. RFC 4515 filter strings and characters that must be escaped

RFC 4515 specifies the string representation of LDAP search filters. Inside an **assertion value** (the value to match), certain characters carry syntactic meaning and must be represented as `\HH`, where `HH` are two hexadecimal digits for a byte.

| Literal character in value | Representation in filter | What can happen if left unescaped |
| --- | --- | --- |
| `*` | `\2a` | Interpreted as wildcard or presence |
| `(` | `\28` | Interpreted as filter opening parenthesis |
| `)` | `\29` | Interpreted as filter closing parenthesis |
| `\` | `\5c` | Interpreted as start of an escape sequence |
| NUL byte (`0x00`) | `\00` | Cannot appear literally in a valid filter string |

Examples of filters with literal values:

~~~ldap
(uid=an\2ab)
(cn=Ha \28Support\29)
(description=path\5cdev)
~~~

These three filters respectively search for `uid` equal to `an*b`, `cn` equal to `Ha (Support)`, and `description` containing a backslash between `path` and `dev`. The asterisk in `an\2ab` is **not a wildcard**.

An important detail when writing Java: Java string literal syntax and LDAP filter syntax are two distinct layers. To place a single `\` into a regular Java string, source code must escape it as `\\`. For example:

~~~java
// Java string holding LDAP text: (uid=an\2ab)
String literalStarFilter = "(uid=an\\2ab)";
~~~

Avoid writing ad-hoc dynamic escape logic using scattered `replace` calls. Missing a single character or applying replacements in the wrong order can still allow filter manipulation. **Prefer a filter-building library** rather than encoding every case manually.

### 3.1. Unicode, bytes, and binary values

RFC 4515 specifies `\HH` per **octet** (byte). When encountering Unicode characters, Java applications must use the proper encoding—typically UTF-8—to represent values accurately. Many valid Unicode characters can appear directly in a UTF-8 filter string; you do not need to manually turn every accented letter into `\HH` sequences.

If data contains bytes that do not form valid UTF-8, the representation must encode the individual bytes as needed. For that reason, never build an escaping algorithm by taking each Java `char` and treating its code unit directly as a single LDAP byte.

For instance, a person's name `Đỗ Linh` should be treated as a **Unicode value**, with actual matching behavior governed by the `cn` attribute's schema and matching rule. Safe escaping and case-insensitive matching are **two separate concerns**.

### 3.2. Filter escaping differs from DN escaping

Both filters and DNs use backslashes in string representations, yet each follows **its own rules**:

| Purpose | Example | Standard |
| --- | --- | --- |
| Filter value containing `*` | `(uid=an\2ab)` | RFC 4515 |
| RDN value in DN containing comma | `cn=Nguyen\, Linh,ou=people` | RFC 4514 |
| Filter value containing comma | `(cn=Nguyen, Linh)` | A plain comma is not a filter delimiter |

If the application takes `uid` and wants to **build a DN**, use `LdapNameBuilder`; if it wants to **build a search filter**, use the filter or query builder API. Never use DN escaping in place of filter escaping, or vice versa.

## 4. Preferred solution: `LdapQueryBuilder` with value parameters

Spring LDAP supports building structured queries without assembling parentheses and operators manually from input. Example searching for an employee by `uid`:

~~~java
import java.util.List;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public class EmployeeDirectoryService {
    private final LdapTemplate ldapTemplate;

    public EmployeeDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findEmailsByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(
                query,
                (AttributesMapper<String>) attrs -> {
                    Attribute mail = attrs.get("mail");
                    return mail == null ? null : (String) mail.get();
                });
    }
}
~~~

Assuming `LdapContextSource` has base `dc=example,dc=org`, `ou=people` is the query's **relative base DN**. The attribute name `uid` is fixed by the application; the user-supplied `uid` is passed to `.is(uid)` to form the equality assertion value.

This style offers clear benefits:

1. **Separating structure from data:** parentheses, AND operators, and attribute names are controlled by code.
2. **Value encoding:** the query builder API handles escaping when constructing the search expression.
3. **Testability:** you can verify that special characters do not turn into other operators.
4. **Scope control:** base and scope are declared independently of the filter.

This snippet focuses on the query itself: real applications must handle non-unique identifiers, missing attributes, read permissions, TLS/referral/timeout errors, and result count expectations. Never treat `null` caused by an absent attribute as proof that the LDAP server returned complete data.

**Distinguish `.is(value)` from APIs representing substrings or wildcards.** When business logic requires an exact `uid` match, use equality. Do not swap in a "like" operator for convenience if wildcard characters in the input are not controlled.

## 5. Building conditional filters with `EqualsFilter` and `AndFilter`

When an application has multiple dynamic conditions, use Spring LDAP's filter builders:

~~~java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

public final class EmployeeFilters {
    private EmployeeFilters() {}

    public static String exactUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("Invalid uid");
        }

        AndFilter filter = new AndFilter();
        filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
        filter.and(new EqualsFilter("uid", uid));

        return filter.encode();
    }
}
~~~

With the attack input `*)(uid=*`, the goal is a filter containing **two application-defined conditions** where the second value is a literal string:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=\2a\29\28uid=\2a))
~~~

This is an illustrative representation (hex digits may equivalently be uppercase or lowercase). The value containing the asterisk, closing parenthesis, and opening parenthesis has been escaped, so it cannot inject an extra `(uid=*)` condition.

Before deploying, verify your Spring LDAP version and test inputs containing special characters. What matters is **invariance of the filter structure and literal meaning of the value**, not matching exact uppercase/lowercase hex formatting.

### 5.1. Building OR over a dynamic list of values

Suppose the application searches for a user-selected list of `uid` values. Never concatenate strings in a loop:

~~~java
// Unsafe and hard to handle input containing parentheses.
String filter = "(|";
for (String uid : requestedUids) {
    filter += "(uid=" + uid + ")";
}
filter += ")";
~~~

Use `OrFilter` with individual `EqualsFilter` instances:

~~~java
import java.util.Collection;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.OrFilter;

public final class EmployeeBatchFilter {
    private EmployeeBatchFilter() {}

    public static String exactUids(Collection<String> uids) {
        if (uids == null || uids.isEmpty() || uids.size() > 20) {
            throw new IllegalArgumentException("Between 1 and 20 uids are required");
        }

        OrFilter anyUid = new OrFilter();
        for (String uid : uids) {
            if (uid == null || uid.isBlank() || uid.length() > 64) {
                throw new IllegalArgumentException("Invalid uid");
            }
            anyUid.or(new EqualsFilter("uid", uid));
        }

        AndFilter result = new AndFilter();
        result.and(new EqualsFilter("objectClass", "inetOrgPerson"));
        result.and(anyUid);
        return result.encode();
    }
}
~~~

The set of values still comes from the client, yet **branch count, value length, attribute name, and escaping** are controlled by code. The limits of 20 items and 64 characters are illustrative policy choices; adjust them to real requirements. Empty input must be decided explicitly by business logic; **never default "no uid provided" to a filter that matches every account**.

### 5.2. When the search field is also chosen by the user

An application may let users choose to search by `uid`, `mail`, or `cn`. Never allow clients to send **arbitrary LDAP attribute names** and concatenate them into the filter. Escaping **values** does not protect other syntax positions such as attribute names and matching rules.

Use a fixed allowlist:

~~~java
import org.springframework.ldap.filter.EqualsFilter;

public enum EmployeeSearchField {
    UID("uid"),
    EMAIL("mail"),
    NAME("cn");

    private final String ldapAttribute;

    EmployeeSearchField(String ldapAttribute) {
        this.ldapAttribute = ldapAttribute;
    }

    public String exactMatch(String userValue) {
        if (userValue == null || userValue.isBlank()) {
            throw new IllegalArgumentException("Invalid search value");
        }
        return new EqualsFilter(ldapAttribute, userValue).encode();
    }
}
~~~

The controller maps a valid business option to the enum. Users cannot decide to search on `userPassword`, inject an unusual matching rule, or alter filter structure merely by passing a field string.

## 6. Intentional wildcards: handled differently from equality

Not every asterisk is a bug. LDAP supports substring filter syntax, such as:

~~~ldap
(cn=Lin*)
(cn=*Nguyen)
(mail=*@example.org)
~~~

These three filters respectively express **starts with**, **ends with**, and **has suffix**. Here `*` is intentionally placed in the query structure by the application.

However, if a search page lets users enter a prefix `Lin`, never write:

~~~java
// Unsafe: unencoded input is placed before wildcard.
String filter = "(cn=" + userPrefix + "*)";
~~~

If `userPrefix` contains `*` or parentheses, the filter's meaning changes. A safe design separates:

- **The prefix value** from the request: escaped per RFC 4515 and treated as literal text.
- **One trailing wildcard**: decided by the application, never taken from the request.
- **The attribute name and remaining filter**: fixed structure or chosen from an allowlist.

Intended logical form:

~~~text
filter = "(cn=" + escapeFilterAssertionValue(userPrefix) + "*)"
~~~

The line above is **pseudocode illustrating the boundary**; `escapeFilterAssertionValue` represents an RFC 4515 value-encoding API, **not a built-in Java function to copy verbatim**. Prefer your library version's substring filter builder API and test how it handles `*` in input.

For example, when a user enters `Li*n` and the program wants names starting with the literal string `Li*n`, the semantically expected expression is:

~~~ldap
(cn=Li\2an*)
~~~

The asterisk **between** `Li` and `n` is literal (`\2a`); the **trailing** asterisk is a wildcard added by the application. The two asterisks must not receive the same treatment.

**A business rule to make explicit:** if an application allows users to enter raw wildcard or complete filter syntax (such as an LDAP admin tool), that feature carries completely different privileges from ordinary search. It requires separate authorization, base/scope restrictions, quotas, and review—never apply that design to end-user input.

## 7. Why "filtering out dangerous characters" is still not enough

Several seemingly convenient workarounds fail to guarantee safety:

| Workaround | Problem |
| --- | --- |
| Stripping all `*`, `(`, and `)` from input | Alters user data; misses `\`, NUL, and encoding edge cases |
| Manual `replace("*", "\\2a")` then concatenating | Easy to miss characters or double-escape; error-prone for Unicode/bytes |
| Checking `input.contains("uid=")` | Cannot prevent nested filter syntax manipulation |
| URL-encoding or HTML-escaping input | URL/HTML syntaxes differ from LDAP filter syntax |
| Using regex to assert "no parentheses" | Can reject valid values while leaving attributes/base/scope unprotected |
| Escaping the whole filter string after assembly | Can turn valid operators and parentheses into literals, breaking the query |
| Enabling TLS and continuing string concatenation | TLS protects transport, not application-level injection bugs |

**Validation and escaping complement each other but are not interchangeable.** Validation enforces length, business format, and resource limits. Escaping preserves the literal meaning of data inside filter syntax. Authorization and ACLs control who may see which data.

### 7.1. Avoiding double encoding

An input `an*b` searched via equality must be represented in the filter as `an\2ab`. If you **pre-escape** the value and then pass that encoded string into `EqualsFilter`, the builder may escape the `\` again into `\5c`. The server then receives a literal string containing a backslash and digits, rather than `an*b`.

Recommended habits:

1. Keep `uid` as the **original raw Java value** after checking business validation rules.
2. Pass that raw value directly to `new EqualsFilter("uid", uid)` or `.where("uid").is(uid)`.
3. Treat `encode()` strictly as the final filter string representation when an API requires a string.
4. Never run another encoder over values already processed by a filter builder.

If you are forced to use an API that only accepts a raw filter string, keep the template structure strictly fixed and invoke the library's proper escaping function on each **assertion value** exactly once; encapsulate that logic in a tested shared component. Avoid assembling raw filter strings in scattered places across the codebase.

## 8. Even a properly escaped filter needs other safety boundaries

Suppose a user provides a valid `uid` and the builder generates a completely valid filter. The application can still suffer from:

- **Overly broad base or scope:** querying all of `dc=example,dc=org` instead of `ou=people`.
- **Sensitive attributes:** requesting attributes the application does not need, or a service account with overly broad read privileges.
- **Unbounded result volume:** OR filters with many branches or broad substrings causing heavy load.
- **Unexpected schema/matching rules:** multi-valued attributes, case-insensitive matching, and normalization producing results different from Java string comparisons.
- **Aliases or referrals:** the server may redirect or return incomplete results; referral handling requires its own trust policy.
- **Authentication and authorization flaws:** finding an account in search does not mean the caller is authenticated or authorized to read/edit that account.

A sound request-processing flow typically looks like this:

~~~mermaid
flowchart TD
    A["Receive request from user"] --> B["Authenticate caller and check permissions"]
    B --> C["Validation: request type, length, value count"]
    C --> D["Select base/scope/field from allowed configuration"]
    D --> E["Build filter via builder, encode assertion value"]
    E --> F["Execute LDAP search over TLS with least-privilege account"]
    F --> G["Limit results, handle errors and partial results"]
    G --> H["Return only authorized attributes"]
~~~

In Spring LDAP, `ContextSource` typically configures endpoints, base DN, and connection identity; `LdapTemplate` or `LdapClient` runs queries. Adding LDAP ODM to map entries into objects **does not eliminate** the need to construct filters safely before searching.

Configure timeouts, result size limits, caps on OR conditions, and TLS with certificate verification. Connection pooling must respect connection contexts and bind identities; never reuse one user's connection or credentials arbitrarily for another user. Never log passwords or sensitive personal data.

## 9. Example employee search API design

**Requirement:** An API accepts a `uid` from an authenticated user authorized to query the internal directory, returning that account's email if present. LDAP data resides under `ou=people,dc=example,dc=org`.

**Recommended design:**

1. The controller verifies the caller has lookup permissions and never accepts raw filters from HTTP body or query parameters.
2. The service receives `uid`, checks length bounds, and rejects values violating application policy.
3. The service builds a query with base `ou=people`, appropriate scope, `objectClass=inetOrgPerson`, and `uid=...` via a builder.
4. `LdapTemplate` sends the request using a least-privilege lookup identity over a verified TLS channel.
5. The service handles **not found**, **unexpected multiple results**, **insufficient permissions**, **partial results**, and **infrastructure failures** as distinct states.
6. The API returns only `uid` and `mail` when permitted; it never returns all attributes or passwords/sensitive metadata.

Never let clients directly pass `filter`, `baseDn`, `scope`, or arbitrary attribute lists. If the product requires advanced search, define a structured **search specification**, such as:

~~~json
{
  "field": "EMAIL",
  "operator": "EXACT",
  "value": "linh@example.org"
}
~~~

From that specification, the backend resolves `mail`, the equality operator, and a fixed base; `value` is still encoded by the builder. A structured API enforces the exact supported search operations and prevents clients from injecting raw LDAP filter syntax.

## 10. Test actual behavior, not just string output

You can verify builders with unit tests, but integration tests are needed to confirm the LDAP server evaluates filters as expected. Sample test data should include entries like:

~~~ldif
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
~~~

Assume parent entries exist and the test LDAP server supports this schema. Execute queries with the same base, scope, bind account, and requested attributes so comparisons are meaningful.

| Input passed to `EqualsFilter("uid", input)` | Intended filter meaning | Result on sample data |
| --- | --- | --- |
| `linh` | Exact match for `linh` | Linh |
| `mai` | Exact match for `mai` | Mai |
| `an*b` | Asterisk is literal `\2a` | No entries |
| `a(b)` | Parentheses are literals `\28`, `\29` | No entries |
| `a\b` | Backslash is literal `\5c` | No entries |
| `*)(uid=*` | Entire string is **one value**, injects no conditions | No entries |
| `linh@example.org` | Equality on `uid`, does not turn into a `mail` filter | No entries |

Test cases must verify **whether query scope can be widened**: with attack payloads, results must never unexpectedly return both Linh and Mai. On a test server, you can also add an entry with a literal asterisk in an allowed attribute value to prove the builder still finds the real character when escaped.

### 10.1. Unit tests for filter construction

Example using JUnit 5 to check that the generated filter has two fixed conditions and special input does not act as parentheses or wildcards:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class EmployeeFiltersTest {
    @Test
    void ordinaryUidPreservesExpectedFilterStructure() {
        assertEquals(
                "(&(objectClass=inetOrgPerson)(uid=linh))",
                EmployeeFilters.exactUid("linh"));
    }

    @Test
    void specialCharactersAreEncodedAsData() {
        String filter = EmployeeFilters.exactUid("*)(uid=*");

        assertTrue(filter.contains("uid="));
        assertTrue(filter.contains("\\2a"));
        assertTrue(filter.contains("\\28"));
        assertTrue(filter.contains("\\29"));
    }
}
~~~

These assertions illustrate one verification style; check whether your actual library version outputs uppercase or lowercase hex digits. In real projects, verify semantics rather than coupling tests tightly to formatting when escaped forms are equivalent.

**Important:** a string-asserting unit test does not prove read permissions, result uniqueness, matching rules, or how the LDAP server processes the query. Integration testing against an appropriate server is essential, especially when authentication, referrals, and ACLs are involved.

### 10.2. Negative test scenarios to include

Beyond the table above, test:

- `null`, blank, or overly long input: service rejects per policy; never silently turns into `(uid=*)`.
- Oversized OR list: blocked at the API layer before generating an expensive query.
- Client-supplied base DN or attribute name: ignored or rejected if not on the allowlist.
- Substring search with wildcard: `*` inside user data remains literal; only application-created wildcards have structural meaning.
- Insufficient permissions, TLS failure, referral, or timeout: reported accurately, never disguised as "not found".
- Filter matching multiple entries when business rules expect uniqueness: handled explicitly rather than blindly picking the first element.
- Unicode input: encoded and matched properly per schema without corrupting accented strings.

Tests verifying server filter execution should run in an isolated environment with synthetic fixtures, avoiding broad queries against a production directory.

## 11. Common pitfalls when fixing LDAP injection

| Symptom | Likely cause | How to fix |
| --- | --- | --- |
| `*` in input returns too many entries | Input concatenated into filter or unintended substring used | Use equality builder; enable wildcards only when required |
| Value containing `\` is not found despite entry existing | Missing escape or double escaping | Pass raw value to builder; inspect final encoded filter |
| Switched to builder yet sensitive attributes can still be queried | Client allowed to pick arbitrary attributes | Use an enum or allowlist of searchable fields |
| Filter fails to parse | Unbalanced parentheses, mixed DN/filter syntax, manual OR assembly | Use `AndFilter`/`OrFilter`, verify encoded filter |
| All inputs return empty lists | Wrong base/scope, matching rule, or permissions | Check each SearchRequest component individually |
| `(&(uid=linh)(...))` still returns excessive personal data | Requested attributes or ACLs too broad | Narrow returned attributes; verify permissions before responding |
| Search is unusually slow | Broad substring, huge OR, missing index | Limit base/scope, branch count, and timeout; check server indexes |
| Code returns "not found" when server errors occur | Catching all exceptions and returning an empty list | Separate network, referral, permission, and data states |

A properly escaped filter **does not automatically mean** the application is completely secure. Evaluate it across the entire data path: input validation, field selection, authorization, connection security, and response handling.

## 12. Self-assessment questions

**Question 1.** Why is `"(uid=" + userInput + ")"` risky even though it only queries a single attribute?

**Answer:** Because characters such as `*`, `(`, and `)` inside `userInput` can become filter syntax. A caller can alter matching logic instead of merely supplying a lookup value.

**Question 2.** A user wants to match a `uid` whose literal value is `an*b`. Which filter expresses equality with a literal asterisk?

**Answer:** `(uid=an\2ab)`. Writing `(uid=an*b)` turns the asterisk into a substring wildcard.

**Question 3.** Before passing `uid` into `new EqualsFilter("uid", uid)`, should you manually replace `*` with `\2a`?

**Answer:** No. Pass the **raw value** to the builder; the builder is responsible for encoding. Pre-escaping and then encoding again via the builder turns the backslash into a literal character and breaks the query.

**Question 4.** Once you use a filter builder, is it safe to let clients freely choose `baseDn`, `scope`, `attribute`, and matching rules?

**Answer:** No. Builders protect assertion values, whereas attribute names, base, scope, and matching rules are structural/scoping controls that the application must constrain according to business logic and access permissions.

**Question 5.** To search for names starting with a user-supplied prefix, should you concatenate `prefix + "*"` directly?

**Answer:** Never concatenate an unencoded prefix into a filter. Escape the prefix as literal data and append only **an application-controlled fixed wildcard**, or use the library's appropriate substring filter builder API.

**Question 6.** Does a properly encoded filter verify that the user is signed in or permitted to view the profile?

**Answer:** No. A filter only determines search matching criteria. Authentication relies on mechanisms such as LDAP bind or an IdP; authorization, ACLs, TLS, and result limits are separate security layers.

---

**Rule to apply immediately:** In Spring LDAP queries, keep filter structure fixed with `LdapQueryBuilder` or `Filter` builders, and pass user input strictly as **literal values** for the API to escape. Whenever wildcards, dynamic search fields, or flexible scopes are required, enforce a bounded set of allowed options and test inputs containing asterisks, parentheses, backslashes, NUL, and Unicode.
