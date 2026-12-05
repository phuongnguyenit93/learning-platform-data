# Search Filters and LDAP Expression Syntax

In an LDAP directory service, a **search filter** is an expression that specifies what conditions an entry must satisfy to be considered a match for a query. When an application uses **Spring LDAP** to look up employees, groups, emails, or accounts, filters help narrow down the data to retrieve; if a filter is constructed improperly, the application can return incomplete results, query too broadly, or suffer from **LDAP injection**.

This lesson belongs to the **LDAP Filters** chapter of the **SPRING_LDAP** module. After completing this lesson, you will be able to read and write filter expressions using standard syntax, combine AND/OR/NOT conditions, choose appropriate matching operators, escape input values, and execute searches using `LdapTemplate` and `LdapQueryBuilder`. This also provides the foundation for working with `ContextSource`, `LdapClient`, LDAP ODM, authentication, and safe directory access testing.

## 1. Where does a filter fit in an LDAP query?

An LDAP search request does not consist solely of a filter. The client must simultaneously specify the **starting point**, **traversal scope**, **matching condition**, and **attributes to return**:

| Component | Role | Example value |
| --- | --- | --- |
| **Base DN** | Root entry of the subtree to search | `ou=people,dc=example,dc=org` |
| **Search scope** | Search only the base entry, immediate children, or the entire subtree | `BASE`, `ONELEVEL`, `SUBTREE` |
| **Search filter** | Condition that determines which entries match | `(&(objectClass=inetOrgPerson)(uid=linh))` |
| **Requested attributes** | Attributes requested from the server | `uid`, `cn`, `mail` |
| **Query limits** | Time limit, result count limit, and search policies | Size limit, time limit; depends on client/server |

Desired example: find the user with `uid=linh` in the employee branch and retrieve only `cn` and `mail`.

~~~text
Base DN:    ou=people,dc=example,dc=org
Scope:      SUBTREE
Filter:     (&(objectClass=inetOrgPerson)(uid=linh))
Attributes: cn, mail
~~~

To illustrate, here is a sample `ldapsearch` command (assuming the environment already has a configured truststore and a lookup account):

~~~bash
ldapsearch -H ldaps://directory.example.org:636 \
  -x -D "cn=app-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=linh))" cn mail
~~~

`-W` prompts for the password interactively; avoid writing passwords directly on the command line. `ldaps://` is only a sample address, and TLS certificates must be verified in production environments.

**A filter does not replace the base DN or search scope.** `(uid=linh)` under `ou=people` and the same filter under `ou=groups` can return different results. Even a syntactically valid filter may return no entries if the base DN, read permissions, search scope, or schema do not match.

## 2. Sample data for interpreting filters

Suppose the directory contains two employee entries:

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
ou: Engineering
employeeType: permanent

dn: uid=mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Mai Tran
sn: Tran
ou: Support
employeeType: contractor
~~~

The `linh` record has an email; the `mai` record does not yet have a `mail` attribute. Parent entries such as `dc=example,dc=org` and `ou=people,...` are assumed to already exist. This is sample data for learning purposes, not a complete LDIF ready to import into every server.

When evaluating a filter, LDAP uses the **attribute type** and **matching rule** defined by the schema. An attribute can have multiple values; for example, a telephone number attribute can hold multiple numbers. For equality matching (`=`), the result evaluates to true when **at least one value** of the attribute satisfies the corresponding matching rule.

This differs from arbitrary string comparisons in Java: you cannot assume that every attribute is case-sensitive, supports approximate matching, or compares numerically. The schema and server capabilities determine the behavior.

## 3. Basic structure of a filter expression

The string representation of an LDAP search filter is specified in **RFC 4515**. The simplest form is a single condition enclosed in parentheses:

~~~text
(attribute=assertionValue)
~~~

Examples:

~~~ldap
(uid=linh)
(cn=Linh Nguyen)
(mail=*)
~~~

Key components:

- **Attribute description:** the attribute name defined by the schema, such as `uid`, `cn`, `mail`, `objectClass`.
- **Operator/matching syntax:** specifies the condition type, such as `=`, `>=`, `<=`, `~=`.
- **Assertion value:** the value matched against the attribute; has its own escaping rules.
- **Parentheses:** every complete filter is enclosed in `(` and `)`.

A nested expression is also a complete filter:

~~~text
(&(objectClass=inetOrgPerson)(uid=linh))
~~~

Do not write SQL-style syntax such as `uid = 'linh' AND mail IS NOT NULL`; LDAP does not use that syntax. A string-form filter is also neither a DN nor an LDAP URL.

## 4. Important condition types

| Type | Syntax | Meaning | Example |
| --- | --- | --- | --- |
| **Equality** | `(attr=value)` | Attribute value matches according to the equality matching rule | `(uid=linh)` |
| **Presence** | `(attr=*)` | Entry has that attribute | `(mail=*)` |
| **Substring** | `(attr=part*)`, `(attr=*part*)` | Matches prefix/suffix/substring according to the substring matching rule | `(cn=Li*)` |
| **Greater or equal** | `(attr>=value)` | Greater than or equal according to the ordering matching rule | `(employeeNumber>=1000)` |
| **Less or equal** | `(attr<=value)` | Less than or equal according to the ordering matching rule | `(employeeNumber<=2000)` |
| **Approximate** | `(attr~=value)` | Approximate match if supported by server/schema | `(cn~=Linh Nguyen)` |
| **Extensible match** | `(attr:rule:=value)` | Selects a matching rule supported by the server | `(cn:2.5.13.2:=linh nguyen)` |
| **AND** | `(&(f1)(f2))` | All sub-filters match | `(&(uid=linh)(mail=*))` |
| **OR** | `(|(f1)(f2))` | At least one sub-filter matches | `(|(uid=linh)(uid=mai))` |
| **NOT** | `(!(f))` | Negates the result of a sub-filter | `(!(uid=linh))` |

In the table, `f1` and `f2` represent properly parenthesized sub-filters. Ordering and approximate comparisons **are not guaranteed to be supported** for all attributes; using a comparison operator must be based on the schema/matching rules.

### 4.1. Equality and presence

~~~ldap
(uid=linh)
(mail=*)
(&(objectClass=inetOrgPerson)(mail=*))
~~~

With the sample data:

- `(uid=linh)` matches the Linh entry.
- `(mail=*)` matches Linh, and does not match Mai because Mai has no `mail` attribute.
- `(&(objectClass=inetOrgPerson)(mail=*))` selects entries of class `inetOrgPerson` that have `mail`.

**Presence does not mean a non-empty string value in the way application checks work**. It is a check for attribute presence according to LDAP semantics. In addition, ACLs can affect which data the client sees.

### 4.2. Substring: `*` acts as a wildcard when placed appropriately

~~~ldap
(cn=Li*)
(cn=*Nguyen)
(cn=*inh*)
(mail=*@example.org)
~~~

The four lines above illustrate **four separate filters**: name starting with `Li`, ending with `Nguyen`, containing `inh`, or email ending with `@example.org`. For `cn=Linh Nguyen`, all three `cn` examples can match if the attribute's substring matching rule allows it.

`*` is interpreted as a wildcard in a substring filter. Meanwhile, `(mail=*)` is a **presence** filter, not a query looking for the literal string `*` inside an email. To search for a **literal asterisk character**, you must escape it (`\2a`), for example `(uid=an\2ab)` matches a `uid` value containing the `*` character.

Substring searches with a leading wildcard such as `(cn=*inh*)` can be expensive on large directories depending on indexes and server configuration. Do not automatically broaden searches across the entire tree when the user only needs a specific OU.

### 4.3. Ordering, approximate matching, and matching rules

~~~ldap
(employeeNumber>=1000)
(employeeNumber<=2000)
(cn~=Linh Nguyen)
(cn:2.5.13.2:=linh nguyen)
~~~

**Important compatibility notes:**

- `>=` and `<=` use the attribute's **ordering matching rule**; this does not mean Java automatically casts the value to a number. Even for numeric-looking attributes, ordering behavior depends on the schema.
- `~=` is only meaningful when the server supports **approximate matching**; results and how "approximate" is evaluated can vary across implementations.
- `:2.5.13.2:=` illustrates **extensible matching** with the OID of `caseIgnoreMatch`. The server must support both the matching rule and applying that rule to the relevant attribute; otherwise, the request may not behave as expected.
- Case sensitivity, Unicode handling, whitespace, or character normalization are usually governed by the **matching rule**, not by the filter syntax by default.

The example `(cn:2.5.13.2:=linh nguyen)` uses extensible match syntax. With suitable attributes/modes, the `:dn` flag can also appear in the matching descriptor to indicate that attributes from the DN participate in the match. This is an advanced feature, so check server/schema documentation before using it.

### 4.4. AND, OR, NOT, and grouping expressions

The logical operator sits **immediately after the opening parenthesis**, and each sub-branch must also be enclosed in parentheses:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=linh))
(|(uid=linh)(uid=mai))
(!(employeeType=contractor))
~~~

Operators can be nested:

~~~ldap
(&(objectClass=inetOrgPerson)
  (|(ou=Engineering)(ou=Support))
  (mail=*)
  (!(employeeType=contractor)))
~~~

Line breaks and indentation in the multi-line snippet above are for **readability only**; when sending a request, construct **one continuous filter** without extra whitespace or comments outside assertion values:

~~~ldap
(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=Support))(mail=*)(!(employeeType=contractor)))
~~~

This filter searches for `inetOrgPerson` entries belonging to either of the two business OUs, **having an email**, and **not having `employeeType=contractor`**. With the sample data, Linh matches while Mai does not.

**Note on NOT and missing attributes:** `(!(employeeType=contractor))` does not guarantee that the `employeeType` attribute exists and holds a value other than `contractor`. If business logic only applies to entries that have the attribute, add a presence condition:

~~~ldap
(&(employeeType=*)(!(employeeType=contractor)))
~~~

For multi-valued attributes, negating an equality filter also requires careful interpretation: `(!(memberOf=X))` means **none of the matched attribute's values equal X**; this condition does not require the attribute to be present. If business logic should only consider entries that have `memberOf`, combine it with `(memberOf=*)`.

## 5. Escaping and LDAP injection

This is the most critical section when a filter includes user-supplied input. **Never concatenate input values directly** into a filter:

~~~java
// UNSAFE: uid value from HTTP request is concatenated directly into the filter.
String filter = "(&(objectClass=inetOrgPerson)(uid=" + uid + "))";
~~~

If `uid` receives the value `*)(uid=*`, the generated filter becomes:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=*)(uid=*))
~~~

Instead of finding just one account, the query matches **every entry of the requested objectClass that has a `uid` attribute**. This is an example of **LDAP injection**, where untrusted data alters the **expression structure**.

### 5.1. Characters that must be escaped in an assertion value

In RFC 4515 filter string syntax, the following characters have special meaning and must be represented as `\HH` (two hex digits) when searching for a **literal character**:

| Character in value | Representation in filter | Explanation |
| --- | --- | --- |
| `*` | `\2a` | Not interpreted as a wildcard |
| `(` | `\28` | Does not open a condition group |
| `)` | `\29` | Does not close a condition group |
| `\` | `\5c` | Does not start an arbitrary escape sequence |
| NUL (byte `0x00`) | `\00` | NUL character cannot be written directly |

Examples:

~~~ldap
(uid=an\2ab)
(cn=Ha \28Support\29)
(description=path\5cdev)
~~~

These examples respectively represent a `uid` containing a literal asterisk (`an*b`), a `cn` with value `Ha (Support)`, and a `description` containing a backslash between `path` and `dev`. The `\HH` form represents **UTF-8 bytes**; for Unicode data, use an API that handles encoding properly rather than splitting strings by character and guessing hex codes.

**Do not confuse this with DN escaping.** For instance, a comma `,` must be escaped when it is part of an RDN value in a DN (for example `cn=Nguyen\, Linh,ou=people`), whereas a comma **has no condition-separating meaning in a search filter**. DN syntax belongs to RFC 4514, while filter syntax belongs to RFC 4515.

### 5.2. Using Spring LDAP's filter builder APIs

Spring LDAP provides filter classes such as `EqualsFilter`, `AndFilter`, and `OrFilter`. They represent the structure safely and escape values properly.

~~~java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

public final class SafeEmployeeFilter {
    private SafeEmployeeFilter() {}

    public static String byUid(String uid) {
        AndFilter filter = new AndFilter();
        filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
        filter.and(new EqualsFilter("uid", uid));
        return filter.encode();
    }
}
~~~

With a `uid` such as `*)(uid=*`, the value is encoded as a **literal value** and cannot turn into a new LDAP condition.

For filters with **dynamically selected attribute names**, only allow selection from a fixed allowlist of attribute names such as `uid`, `mail`, or `cn`. Escaping assertion values does not replace validating client-chosen **attribute descriptions**, **base DN**, **scope**, or matching rules.

If an intentional wildcard is needed (for example, a user searching for names starting with a prefix), distinguish **wildcards added by the application** from **`*` characters inside user data**. Use a filter builder that supports substrings with proper escaping rules; do not concatenate wildcards onto unescaped input.

## 6. Searching with `LdapTemplate` and `LdapQueryBuilder`

In Spring LDAP, `LdapContextSource` configures how connections to the directory and the base DN are created, `LdapTemplate` performs operations on entries, and `LdapQueryBuilder` lets you express structured query conditions. `LdapClient` offers a fluent API style in supported versions, while LDAP ODM maps entries to objects; **all three still follow LDAP filter semantics on the server**.

Example service searching for an employee by `uid`:

~~~java
import java.util.List;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public class EmployeeDirectoryReader {
    private final LdapTemplate ldapTemplate;

    public EmployeeDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findDisplayNames(String uid) {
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
                (AttributesMapper<String>) attributes -> {
                    Attribute cn = attributes.get("cn");
                    return cn == null ? null : (String) cn.get();
                });
    }
}
~~~

This example assumes `LdapContextSource` already configures the base DN `dc=example,dc=org`, so `ou=people` in the query is a **relative DN**. The `.is(uid)` condition uses the query API to encode the value to match; the code does not concatenate input into a raw filter. In a real application, you should define a DTO and handle missing or hidden attributes, non-unique results, connection/ACL errors, and query limits.

**Production code considerations:**

1. Use DN building APIs (`LdapNameBuilder` or `LdapName`) if the base or DN has dynamic values; building a filter and building a DN are two separate steps.
2. When the entire tree is not needed, narrow the base and scope; configure appropriate limits and timeouts for your traffic.
3. Grant the lookup account least-privilege permissions and use LDAPS or StartTLS with certificate verification.
4. Do not rely on filters in place of **authorization**. For example, a filter that only returns users in an OU does not prove that the API caller is authorized to read every profile in that OU.
5. Do not treat finding an entry as a successful login: authentication requires a mechanism such as LDAP bind or an IdP, followed by business authorization checks.

### 6.1. Using `LdapTemplate` with Filter objects

When you need to combine multiple condition groups explicitly, you can build a filter object and pass `encode()` into `LdapTemplate.search`:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

public class EmployeeLookup {
    private final LdapTemplate ldapTemplate;

    public EmployeeLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findUid(String uid) {
        AndFilter filter = new AndFilter();
        filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
        filter.and(new EqualsFilter("uid", uid));

        return ldapTemplate.search(
                "ou=people",
                filter.encode(),
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("uid").get());
    }
}
~~~

Here `filter.encode()` produces a structured expression and escapes assertion values. The example assumes the server returns the `uid` attribute. For missing data or access errors, the application should handle them explicitly rather than returning misleading results.

Some applications need raw filters directly, such as when interacting with a server-specific matching rule. In such cases, **keep only the verified structural template fixed** and encode every untrusted value with the appropriate API before assembling the expression.

## 7. Workflow for deriving a filter from business requirements

Suppose an admin page has a feature: "Find permanent employees in Engineering or Support who have an email". Instead of writing a long filter string immediately, break the requirement into individual conditions:

| Requirement | Filter condition |
| --- | --- |
| Is an employee | `(objectClass=inetOrgPerson)` |
| Employee type is permanent | `(employeeType=permanent)` |
| Belongs to Engineering or Support | `(|(ou=Engineering)(ou=Support))` |
| Has an email | `(mail=*)` |

Combine with AND:

~~~ldap
(&(objectClass=inetOrgPerson)(employeeType=permanent)(|(ou=Engineering)(ou=Support))(mail=*))
~~~

Processing flow:

~~~mermaid
flowchart TD
    A["Business requirement"] --> B["Choose base DN and search scope"]
    B --> C["Identify attributes according to schema"]
    C --> D["Choose equality, presence, substring, or supported match"]
    D --> E["Build filter via API, escape input"]
    E --> F["Execute search over TLS with least-privilege account"]
    F --> G["Handle entries, limits, partial results, and errors"]
~~~

Result limits, pagination, or sorting (if the server supports the corresponding controls) are separate decisions from filter syntax. A syntactically correct filter can still be resource-intensive if it searches too broadly or uses an unindexed substring match.

## 8. Common pitfalls

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| Filter rejected for invalid syntax | Missing parentheses, SQL-like AND syntax, wrong escaping | Build the filter via API and inspect the final expression |
| `(mail=*)` returns fewer results than expected | Some entries lack `mail`; ACLs/schema may affect visibility | Check presence, sample data, and read permissions |
| `(cn=li*)` behaves differently from Java string search | Matching rules, normalization, or server/index differ from expectations | Check schema and test against the same LDAP server type |
| `(uid=abc*)` returns unexpected accounts | `*` is a wildcard | Use equality for exact match; escape `*` if it is a literal character |
| Query returns too many entries | Base/scope too broad, missing filter conditions, injection | Narrow search area, use builder, limit result count |
| `(!(employeeType=contractor))` still matches entries without the attribute | Negation does not imply another value exists | Combine with `(employeeType=*)` when needed |
| `>=`, `<=`, `~=` do not behave as expected | Attribute lacks a suitable matching rule or server does not support it | Check schema and choose a supported matching operator |
| Empty results even though entry exists | Wrong base/scope, DN, read permission, alias/referral, or filter | Isolate each factor; test a simple filter first |
| Java receives connection errors or partial results | TLS issue, timeout, referral, or server limit | Classify errors properly; do not treat them as "not found" |
| Slow queries across many OUs | Filter too broad, many ORs, or leading-wildcard substring | Optimize base/scope/indexes based on real metrics |

Do not convert every exception into an empty list: doing so makes "not found" indistinguishable from "unable to access data". When debugging, log the encoded filter and query details at an appropriate level without writing credentials or sensitive personal data into logs.

## 9. Filter testing lab

Use a test LDAP server with the schema and sample entries from Section 2. You can start with an LDAP client tool or `ldapsearch`, then move to `LdapTemplate`. Do not run commands against a production server without authorization and appropriate query limits.

| Test case | Filter | Expected result with sample data |
| --- | --- | --- |
| Exact match for Linh | `(uid=linh)` | Linh only |
| Match either of two users | `(|(uid=linh)(uid=mai))` | Linh and Mai |
| Has email | `(mail=*)` | Linh |
| Permanent employee type | `(&(objectClass=inetOrgPerson)(employeeType=permanent))` | Linh |
| Belongs to Support | `(ou=Support)` | Mai |
| Not contractor and has employee type | `(&(employeeType=*)(!(employeeType=contractor)))` | Linh |
| Prefix match on uid | `(uid=li*)` | Linh |
| UID with literal asterisk | `(uid=an\2ab)` | Matches neither sample entry |
| Injection test input | Value `*)(uid=*` passed into `EqualsFilter` | Does not turn into a broad filter; searches for the literal value |

**Spring LDAP test scenario:**

1. Prepare test LDAP data and configure `ContextSource` using TLS or an isolated test endpoint.
2. For each filter, keep the **same base DN and scope**, avoiding changing multiple variables at once.
3. Run the query directly, inspect the returned DNs and attributes, and compare against the table above.
4. Test values containing `*`, `(`, `)`, `\`, and Unicode through `EqualsFilter`/`LdapQueryBuilder`; verify they do not alter the filter structure.
5. Test no-results cases, missing attributes, insufficient permissions, timeouts, and referrals to distinguish infrastructure errors from "no match".
6. Benchmark performance on a representative dataset before deploying broad substring or OR filters to production.

**Do not rely solely on mocks to verify matching rules.** Mocks can verify that application code passes the expected filter, but matching behavior, ACLs, indexes, and matching rule support must be verified against a real LDAP server of the target deployment type.

## 10. Self-assessment questions

**Question 1.** What is the difference between `(mail=*)` and `(mail=\2a)`?

**Answer:** `(mail=*)` checks whether the `mail` attribute is present; `(mail=\2a)` searches for the literal value `*`. An escaped `*` is no longer a wildcard.

**Question 2.** Which expression finds accounts whose `uid` is `linh` or `mai`?

**Answer:** `(|(uid=linh)(uid=mai))`.

**Question 3.** Why is `(!(employeeType=contractor))` not equivalent to the SQL condition "employeeType is not contractor and is not null"?

**Answer:** LDAP filters do not require an attribute to exist when negating a condition. If you also need to exclude entries missing the attribute, add `(employeeType=*)` and consider the schema's matching rule.

**Question 4.** Can `uid` from an HTTP request be concatenated into `"(&(objectClass=inetOrgPerson)(uid=" + uid + "))"`?

**Answer:** No. Input containing `*` or parentheses can alter the filter structure and broaden the results. Use `EqualsFilter` or `LdapQueryBuilder.where("uid").is(uid)` to encode the assertion value.

**Question 5.** Is an accurate filter alone sufficient for user authentication and authorization?

**Answer:** No. A filter only selects entries in a search. Authentication requires an identity verification mechanism (such as LDAP bind or an IdP), and authorization is a separate decision based on application/system policies.

**Key takeaway:** Always separate **base DN and scope** (where to search), **search filter** (which entries match), **requested attributes** (what to read), and **access permissions** (what is allowed to be returned). For all dynamic input values, use filter-building APIs with proper escaping instead of manual LDAP string concatenation.
