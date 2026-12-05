# Custom Filters Using Hardcoded Filters

## Learning Objectives

After this lesson, you will be able to:

- Explain what a **hardcoded filter** is and when to use it instead of `LdapQueryBuilder`'s `where(...).is(...)` conditions.
- Accurately distinguish the three overloads: `filter(String hardcodedFilter)`, `filter(String filterFormat, Object... params)`, and `filter(Filter filter)`.
- Write composite LDAP filters with `&`, `|`, `!`, equality, presence, and substring per RFC 4515.
- Recognize that **`filter(String)` neither validates syntax nor escapes input**, whereas the parameterized overload and appropriate filter builders handle input data according to filter rules.
- Avoid mixing `filter(...)` with `where(...)`, avoid configuring search base/scope after filter criteria have been defined, and avoid confusing DN escaping with LDAP filter escaping.
- Evaluate the impact of hardcoded filters on access permissions, indexes, query cost, TLS, logging, and testing in **Spring LDAP**.

This lesson belongs to the **Query builder** chapter in the **SPRING_LDAP** module. Learners are already familiar with DNs, schemas, LDAP filters, and searches; here, you will learn how to pass **a well-defined filter** to `LdapTemplate` or `LdapClient`, while preserving the boundary between developer-controlled syntax and user-supplied data.

## 1. Why Are Hardcoded Filters Needed?

Suppose an application has an LDAP directory containing employees:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Lan
sn: Nguyen
mail: lan@example.org
~~~

A simple query can be built from the DSL:

~~~java
LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .where("uid").is("lan");
~~~

The query above needs a single equality assertion. However, some business rules have filter criteria already expressed as composite RFC 4515 filters, for example:

~~~ldap
(&(objectClass=inetOrgPerson)(mail=*)(!(uid=svc*)))
~~~

Meaning:

1. Entry belongs to object class `inetOrgPerson`.
2. Entry **has** the `mail` attribute.
3. Entry has a `uid` that does **not** start with `svc` per the applicable substring matching rule.

If this fixed filter is a reviewed system rule, the raw string can be passed directly to the query builder. That approach is called a **hardcoded filter**: application code or trusted configuration holds the **complete LDAP filter syntax**, instead of constructing every condition via `where(...)`.

**Hardcoded does not necessarily mean "written literally in Java source".** A filter may be read from administrator-controlled configuration. What matters is the **source and permission to modify the filter**: a string taken verbatim from an HTTP request, form, query parameter, or external system does not become safe merely by being assigned to a variable named `hardcodedFilter`.

## 2. Distinguishing Three Ways to Pass a Filter to LdapQueryBuilder

Spring LDAP exposes three key overloads:

| API | How It Works | When to Use? | Risks to Remember |
| --- | --- | --- | --- |
| `filter(String hardcodedFilter)` | Uses the string **as-is**, no escaping/validation | Complete, fixed, and controlled filter | Untrusted input can cause LDAP filter injection |
| `filter(String filterFormat, Object... params)` | Uses a `MessageFormat` pattern and **encodes parameters** for LDAP filters | Fixed filter syntax, dynamically supplied values | Never let users control the pattern or attribute names |
| `filter(Filter filter)` | Uses a constructed `Filter` object | Combining `AndFilter`, `OrFilter`, `EqualsFilter`, and hardcoded parts | Protection depends on each component; `HardcodedFilter` remains raw |

All three approaches produce an `LdapQuery` that can be passed to `LdapTemplate.search(query, mapper)`.

~~~mermaid
flowchart TD
    Need["Need to express an LDAP filter"]
    Dynamic{"Is there dynamic user data?"}
    Need --> Dynamic
    Dynamic -->|"No: fixed, reviewed condition"| Raw["filter(String hardcodedFilter)<br/>String is kept verbatim"]
    Dynamic -->|"Yes"| Choice{"Condition form"}
    Choice -->|"Simple equality/and/or"| Where["where(...).is(...)<br/>or EqualsFilter"]
    Choice -->|"Fixed RFC 4515 template"| Params["filter(String format, Object... params)<br/>Escapes each parameter"]
    Choice -->|"Assembled from multiple Filters"| Typed["filter(Filter)<br/>AndFilter/EqualsFilter/..."]
    Raw --> Server["LdapQuery -> LDAP server"]
    Where --> Server
    Params --> Server
    Typed --> Server
~~~

**None of the options in the table replace LDAP server schema, matching rules, ACLs, or TLS.** The query builder helps represent and encode queries; it does not grant permission to read data.

## 3. filter(String hardcodedFilter): Preserving Complete Syntax

Example of a filter **with no input data**:

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "cn", "mail")
    .countLimit(100)
    .timeLimit(2_000)
    .filter("(&(objectClass=inetOrgPerson)(mail=*)(!(uid=svc*)))");
~~~

Different parts of the query carry distinct responsibilities:

- `base("ou=people")`: specifies the starting search branch, typically **relative** to `ContextSource.base`.
- `searchScope(SearchScope.SUBTREE)`: inspects the base and all its descendants.
- `attributes(...)`: requests attributes to map.
- `countLimit(100)` and `timeLimit(2_000)`: bounds results/time; does **not** guarantee the server inspects only 100 entries.
- `filter(String)`: sets the complete filter at the end of the builder chain.

Specifically, `filter(String)` does **not** automatically check parentheses, attribute names, matching rules, or character escaping. If the string is malformed, the query builder will not necessarily catch it before sending the request; errors may surface only when the LDAP server or provider layer parses the filter.

### 3.1. Passing the Filter to LdapTemplate

~~~java
import java.util.List;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public List<String> listCommonNames(LdapTemplate ldapTemplate) {
    LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("cn")
        .countLimit(50)
        .filter("(&(objectClass=inetOrgPerson)(mail=*))");

    return ldapTemplate.search(
        query,
        (AttributesMapper<String>) attrs -> {
            Attribute cn = attrs.get("cn");
            return cn == null ? null : (String) cn.get();
        }
    );
}
~~~

The mapper above illustrates extracting an attribute from an entry. A real application must decide how to behave if `cn` is missing/hidden by ACLs or if an attribute is multi-valued. The example does not claim `mail` or `cn` are always present on every LDAP server.

### 3.2. Hardcoded Filters Can Live in Configuration Files

A filter managed by an operations team might be:

~~~properties
directory.people.filter=(&(objectClass=inetOrgPerson)(mail=*)(!(uid=svc*)))
~~~

The application reads this property and passes it to `filter(String)` as a **trusted configuration** filter. Controls to verify:

- Who has permission to modify configuration?
- Is there configuration review/testing prior to deployment?
- Is placing raw request data directly into properties/filters prohibited?
- Are base/scope and returned attributes restricted?
- In a multi-tenant environment, could the filter bypass tenant boundaries?

**Never let end users submit a "complete filter" as a string and pass it to `filter(userInput)`.** That exposes an API that controls the LDAP query directly, potentially breaking business constraints or enabling overly broad reads depending on ACLs.

## 4. Why Is filter(String) Unsafe for Dynamic Input?

Consider this broken code:

~~~java
String filter = "(uid=" + usernameFromHttpRequest + ")";

LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .filter(filter); // DANGEROUS: filter(String) does not escape!
~~~

If `usernameFromHttpRequest` is `lan*`, the final expression becomes:

~~~ldap
(uid=lan*)
~~~

This syntax is no longer an equality search for literal `lan*`, but a **prefix substring** search matching values starting with `lan`. Other special characters like `(`, `)`, and backslash can alter the structure or render the filter invalid.

A more severe case is LDAP filter injection: an attacker injects operators into a manually concatenated filter string. The same flaw can cause the application to return unintended entries or evaluate distorted query logic.

### 4.1. Characters That Must Be Escaped in Assertion Values

RFC 4515 requires representing the following characters using filter escape syntax when they are **literal data**:

| Data Character | Escaped Form in Filter | If Unescaped |
| --- | --- | --- |
| `*` | `\2a` | May become a wildcard |
| `(` | `\28` | May break filter structure |
| `)` | `\29` | May break filter structure |
| `\` | `\5c` | May affect escape sequence interpretation |
| NUL byte | `\00` | Must not appear raw in a filter string |

When input contains Unicode characters requiring encoding, RFC 4515 octet-representation rules must also be respected. Do not rely on manual `replace("*", "\\2a")` as your sole safeguard: it is easy to miss remaining characters or mis-escape when mixing intentional wildcards with literal data.

In Java string literals, write backslashes according to Java syntax:

~~~java
String expected = "(uid=lan\\2a)";
// Runtime string: (uid=lan\2a)
~~~

In practice, you do not need to construct expected strings manually to run queries when you can use Spring LDAP APIs responsible for encoding values.

## 5. filter(String filterFormat, Object... params): Fixed Syntax, Dynamic Values

When the format is controlled by the application while values come from requests, use the parameterized overload:

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public LdapQuery queryByUsername(String username) {
    return LdapQueryBuilder.query()
        .base("ou=people")
        .attributes("uid", "cn")
        .filter(
            "(&(objectClass=inetOrgPerson)(uid={0}))",
            username
        );
}
~~~

In this example:

1. The format string holds a **fixed filter structure**.
2. `{0}` marks where the parameter is inserted.
3. Spring LDAP applies `MessageFormat` and **`LdapEncoder.filterEncode(...)`** to the parameter value before insertion.
4. The value `lan*` is treated as a literal string containing an asterisk, **not** turned into a prefix wildcard.

**Safety rests on the "fixed format — dynamic value" boundary.** This overload cannot guarantee safety if you concatenate user data into the format string before calling it.

### 5.1. Two Parameters in an OR Filter

~~~java
public LdapQuery queryByUidOrMail(
        String uid, String email) {

    return LdapQueryBuilder.query()
        .base("ou=people")
        .attributes("uid", "cn", "mail")
        .countLimit(25)
        .filter(
            "(&(objectClass=inetOrgPerson)(|(uid={0})(mail={1})))",
            uid,
            email
        );
}
~~~

This is a composite filter:

~~~ldap
(&(objectClass=inetOrgPerson)(|(uid=...)(mail=...)))
~~~

Even when both parameters come from a request, they are encoded as **values**; `|`, `&`, and parentheses belong to the **trusted template**. The filter prevents dynamic input from altering attribute names `uid`, `mail`, or the OR structure.

An OR condition can return multiple entries when the two search values belong to two different people. Never rely on the first result as proof of identity. If business logic requires a single unique user, design appropriate identifiers/uniqueness rules.

### 5.2. Notes on MessageFormat Syntax

The format overload uses `java.text.MessageFormat`. Keep in mind:

- Placeholders like `{0}`, `{1}` have meaning inside the **format string**.
- Single quotes and curly braces in formats follow `MessageFormat` quoting/escaping rules; never construct formats containing such characters by concatenating input.
- Never put `{0}` inside user data expecting it to be interpreted as a placeholder: user values are data, not formats.
- Never accept dynamic formats chosen by users. If different search modes are needed, select from **allowlisted fixed templates**.

In Spring LDAP, this overload escapes **assertion values inside filters**. It does **not** escape arbitrary attribute names or DNs/search bases: those two have separate syntax and control mechanisms.

## 6. filter(Filter filter): Composing Structured Components

Spring LDAP core provides Filter classes such as:

- `EqualsFilter` for equality.
- `AndFilter` for AND conditions.
- `OrFilter` for OR conditions.
- `PresentFilter` for presence.
- `HardcodedFilter` to insert a **trusted** filter fragment.

Using `Filter` objects lets you build composite conditions without manually balancing parentheses.

### 6.1. Combining Fixed Parts with Safe Input

~~~java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.HardcodedFilter;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public LdapQuery employeesByUid(String username) {
    AndFilter filter = new AndFilter();

    // Fixed and application-controlled.
    filter.and(
        new HardcodedFilter("(objectClass=inetOrgPerson)")
    );

    // Dynamic data: EqualsFilter encodes the value.
    filter.and(new EqualsFilter("uid", username));

    return LdapQueryBuilder.query()
        .base("ou=people")
        .attributes("uid", "cn")
        .filter(filter);
}
~~~

Advantages:

- The hardcoded fragment does not need manual `&` wrapping across multiple conditions.
- `username` passes through `EqualsFilter` instead of being inserted directly into a raw string.
- As conditions grow, `AndFilter` helps keep the structure clean.

**Warning:** `HardcodedFilter` does **not validate or escape** what is passed to its constructor. Use it only with **controlled** fragments, such as `"(objectClass=inetOrgPerson)"`, and never `new HardcodedFilter("(uid=" + input + ")")`.

### 6.2. Combining AND/OR with Two Dynamic Values

~~~java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.OrFilter;
import org.springframework.ldap.filter.PresentFilter;

public LdapQuery findMatchingProfiles(
        String username, String email) {

    OrFilter identity = new OrFilter();
    identity.or(new EqualsFilter("uid", username));
    identity.or(new EqualsFilter("mail", email));

    AndFilter all = new AndFilter();
    all.and(new PresentFilter("cn"));
    all.and(identity);

    return LdapQueryBuilder.query()
        .base("ou=people")
        .attributes("uid", "cn", "mail")
        .filter(all);
}
~~~

This filter is structurally equivalent to:

~~~ldap
(&(cn=*)(|(uid=<escaped_value>)(mail=<escaped_value>)))
~~~

The `<escaped_value>` placeholders in this explanation are **not literal LDAP syntax to copy into a server**; at runtime, the filter builder classes generate the encoded values.

Using `Filter` objects is usually better than hardcoded strings when the application must support many AND/OR combinations. Conversely, for a standard parameterless filter, `filter(String)` can be concise and easy to read.

## 7. Do Not Mix filter(...) and where(...)

**This is an important constraint of `LdapQueryBuilder`.** Per Spring LDAP documentation, choose **one** of the two ways to define a filter:

1. **Criteria DSL:** start with `where("attribute")` and chain `is`, `and`, `or`…
2. **Complete filter:** start with one of the three `filter(...)` overloads.

Do not combine them:

~~~java
// Wrong approach: attempting to declare the filter twice.
LdapQueryBuilder builder = LdapQueryBuilder.query();
builder.filter("(objectClass=inetOrgPerson)");
builder.where("uid").is("lan");
// IllegalStateException: filter already specified.
~~~

With fluent chaining, there is also a return-type aspect: `filter(...)` returns `LdapQuery`, so you should not expect to keep calling builder configuration methods afterward.

### 7.1. Configure base, scope, and limits **Before the Filter**

Correct approach:

~~~java
LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "cn")
    .timeLimit(1_500)
    .countLimit(30)
    .filter("(&(objectClass=inetOrgPerson)(mail=*))");
~~~

Do not place configuration calls like `base(...)` or `countLimit(...)` **after** `where(...)` or `filter(...)`: the builder requires search properties to be configured before filter construction begins, and steps after the filter is finalized may be rejected per contract.

### 7.2. If Dynamic Conditions Are Needed, Rebuild the Filter

Instead of starting `where(...)` and trying to tack on a hardcoded filter:

- Build the **entire filter using the DSL** if it is expressive enough; or
- Build **an `AndFilter`** combining the trusted raw part and dynamic `EqualsFilter`s; or
- Use **a `filter(format, params)` pattern** containing the complete AND/OR logic and placeholders.

These are three alternative strategies, **not three mandatory steps in the same query**.

## 8. Hardcoded Filters in LdapTemplate and LdapClient

An `LdapQuery` created by `LdapQueryBuilder` can be used with `LdapTemplate`:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

public List<String> searchUids(
        LdapTemplate ldapTemplate, LdapQuery query) {

    return ldapTemplate.search(
        query,
        (AttributesMapper<String>) attrs ->
            (String) attrs.get("uid").get()
    );
}
~~~

With `LdapClient` (depending on the Spring LDAP version your application uses), the idea is identical: `LdapQuery` describes base/scope/filter, and the client executes and maps results via the fluent API. Do not mutate filters inside the mapping step.

~~~java
// Illustrating the idea with LdapClient's fluent search API.
List<String> uids = ldapClient.search()
    .query(query)
    .map((AttributesMapper<String>) attrs ->
        (String) attrs.get("uid").get())
    .list();
~~~

In real implementations, verify your exact Spring LDAP version and available mapping overloads; fluent methods may vary between versions. The key point is that **the query is built separately with the same safety mechanisms**—switching from `LdapTemplate` to `LdapClient` does not automatically fix injection flaws.

### 8.1. Where Do Spring Data LDAP and ODM Fit?

Repositories in Spring Data LDAP use entity mapping and different access methods than passing a raw `LdapQuery` to a template. Hardcoded filters fit specialized directory queries or complex predicates; ODM/repositories fit working with entries that have a consistent object structure.

An `@Attribute(name = "uid")` in ODM does not change the syntax or matching rule of `uid`. Every query remains subject to server schema and ACLs.

## 9. Base DN, Scope, and Filter Must Work Together Properly

Suppose `ContextSource` is configured as:

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=directory-reader,ou=services,dc=example,dc=org
    # password: provided via secret manager / environment.
~~~

When the query builder sets `base("ou=people")`, many Spring LDAP APIs interpret this as a DN **relative** to `dc=example,dc=org`. Do not append the full base again when the API expects a relative DN.

| Component | Example | Common Mistake |
| --- | --- | --- |
| `ContextSource.base` | `dc=example,dc=org` | Forgetting that the base is already configured |
| Query base | `ou=people` | Passing `ou=people,dc=example,dc=org` again where a relative DN is expected |
| Scope | `SearchScope.ONELEVEL` | Missing users sitting deeper in child OUs |
| Scope | `SearchScope.SUBTREE` | Picking too high a base, scanning too broadly |
| Filter | `(&(objectClass=inetOrgPerson)(uid={0}))` | Concatenating input into a raw string instead of binding parameters |
| Attributes | `"uid", "cn"` | Mapper reads `mail` too without requesting `mail` |
| Count/time limits | `countLimit(50)`, `timeLimit(2000)` | Assuming output limits equal the entire result set |

### 9.1. A Filter Cannot Find Entries Outside Scope

Directory example:

~~~text
dc=example,dc=org
└── ou=people
    ├── uid=lan
    └── ou=engineering
        └── uid=minh
~~~

If base is `ou=people` and scope is `ONELEVEL`, the filter `(uid=minh)` cannot find the entry under `ou=engineering`, even though the filter itself is exact. Choose `SUBTREE` if business logic needs to cover child OUs.

### 9.2. A Hardcoded Filter Does Not Guarantee Fast Queries

A filter like:

~~~ldap
(cn=*a*)
~~~

can have a huge match count or high evaluation cost. The query builder does not add indexes, enforce prefix length limits, or know backend speed. When using hardcoded filters:

- Choose the smallest base and scope that satisfy business requirements.
- Prefer equality on reliable identifiers when looking up a single person.
- Check whether the schema defines suitable `EQUALITY`/`SUBSTR` rules.
- Verify actual LDAP server indexing.
- Limit returned attributes and result counts; if paging is needed, use appropriate server/client mechanisms.
- Measure latency, limit errors, server resources, and concurrent load.

**Do not assume leading wildcards always trigger a full scan**: many LDAP backends support substring indexes. Conversely, having an index does not guarantee an overly broad filter will be fast.

## 10. Security: What Does "Trusted Filter" Mean?

A raw filter should be treated as a **structurally privileged query fragment**. It gets to decide which attributes are queried, how AND/OR are combined, and what negations or wildcards apply.

### 10.1. Classifying Filter Sources

| Source | Pass Directly to `filter(String)`? | Reason |
| --- | --- | --- |
| Java constant reviewed by dev team | Yes, once syntax is verified | Application controls the entire structure |
| Version-controlled config with review | Yes, with tests and strict edit permissions | Easy to change; configuration must be protected |
| Fixed template set selected by enum | Yes, if each template is a safe constant | Users only pick a template, never edit syntax |
| Username/email from HTTP request | **No** | Contains special characters; must be encoded as a value |
| Text from search box/autocomplete | **No** | Could introduce wildcards or unintended structure |
| Complete LDAP filter sent via REST API | **No by default** | Can bypass business rules and cause injection |
| Config editable by untrusted tenant | **No by default** | Tenant/ACL boundaries cannot rely solely on strings |

If an API needs "advanced search", accept a **constrained condition structure** (field, operator, value), allowlist attributes and operations, and build `Filter` objects yourself or use fixed templates. Never expose raw LDAP filters to arbitrary clients.

### 10.2. Do Not Confuse Filter Escaping with Access Control

Suppose `username` is properly encoded, yet the fixed filter selects the entire directory and the bind account has overly broad read permissions. The query can still return data inappropriate for the business context.

Safety comprises multiple layers:

1. **Query structure** controlled by the application.
2. **Values** encoded per RFC 4515.
3. **DNs and bases** constructed/validated per DN syntax.
4. **ACLs** restricting permissions of the `ContextSource` account.
5. **Application authorization** deciding who may invoke the feature.
6. **TLS**, resource limits, and operational logging protection.

**Never treat "no injection" as sufficient authorization to access every attribute.**

### 10.3. Filters Used for Authentication Require Extra Care

If a filter looks up a DN for bind authentication, never use an overly broad hardcoded filter like `(cn=*)` and pick the first entry. The filter must identify the exact account being verified and return **a single unique entry** per directory policy.

Finding an entry via search does **not** prove the password is valid. Spring Security LDAP should handle converting bind success into an `Authentication`, mapping authorities, and securing endpoints.

### 10.4. Do Not Log Secrets or Queries Containing Sensitive Data

Never log passwords, `userPassword`, service account credentials, or the full JNDI environment. For email/DN lookups, filters may contain identifying information; log only as needed and per data policy. For performance observability, prefer logging query templates/operation types, duration, result count, and error codes instead of always logging raw values.

## 11. Common Mistakes When Using Hardcoded Filters

### 11.1. Do Not Use "SQL Escaping" for LDAP

~~~java
// Wrong mindset: quoting like SQL does not make LDAP safe.
String filter = "(uid='" + username + "')";
~~~

LDAP filters do not use SQL parameter quoting or SQL quotes. Single quotes inside an LDAP assertion value do not escape characters like `*`, `(`, `)`, or `\`. Use the `filter(format, params)` overload or `Filter` classes.

### 11.2. Do Not Use DN Escaping for Filters

~~~text
DN with a value containing a comma:
cn=Nguyen\, Lan,ou=people,dc=example,dc=org

LDAP filter searching for cn value:
(cn=Nguyen, Lan)
~~~

DN escaping handles RDN boundaries; filter escaping handles syntax characters inside assertion values. When encoding filter inputs, use Spring LDAP's APIs; never mangle DN strings and drop them into a filter without understanding their purpose.

### 11.3. Do Not Add Wildcards to "Fix" Every Query

A user enters `lan` wanting an exact UID lookup. If the application turns it into `(uid=*lan*)`, results may include many usernames and create a huge candidate set. `(uid=lan)` is right when business logic calls for equality.

### 11.4. Do Not Concatenate Filters from Two Raw Sources

~~~java
String filter = "(&" + configFilter + userFilter + ")";
~~~

This pattern is hard to control when `userFilter` comes from a request or `configFilter` has syntax errors. Use `AndFilter` with each component coming from a trusted source and encoded values, or a fully controlled `filter(format, params)` template.

### 11.5. Do Not Ignore Unsupported Schema Conditions

A filter can be valid RFC 4515 syntax yet fail to produce expected results if the attribute type lacks an appropriate equality/substring matching rule. LDAP attribute names are case-insensitive, but whether **values** are case-sensitive depends on schema and matching rules.

## 12. Real-World Application Pattern: Multi-Criteria Employee Search

Suppose a REST API allows looking up employees by **either of two keys**: UID or email. The system wants to restrict results to `inetOrgPerson` and read only `uid`, `cn`, and `mail`.

### 12.1. Service Using a Parameterized Hardcoded Filter

~~~java
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

@Service
public class EmployeeDirectorySearchService {

    public record EmployeeView(
        String uid,
        String commonName,
        String email
    ) {}

    private final LdapTemplate ldapTemplate;

    public EmployeeDirectorySearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<EmployeeView> search(String uid, String email) {
        if (uid == null || uid.isBlank()
                || email == null || email.isBlank()) {
            throw new IllegalArgumentException(
                "UID and email must have values"
            );
        }

        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn", "mail")
            .countLimit(50)
            .timeLimit(2_000)
            .filter(
                "(&(objectClass=inetOrgPerson)(|(uid={0})(mail={1})))",
                uid,
                email
            );

        return ldapTemplate.search(
            query,
            (AttributesMapper<EmployeeView>) attrs ->
                new EmployeeView(
                    required(attrs, "uid"),
                    required(attrs, "cn"),
                    optional(attrs, "mail")
                )
        );
    }

    private static String required(Attributes attrs, String name)
            throws javax.naming.NamingException {
        Attribute a = attrs.get(name);
        if (a == null || a.size() == 0) {
            throw new IllegalArgumentException(
                "LDAP entry is missing attribute " + name
            );
        }
        return (String) a.get();
    }

    private static String optional(Attributes attrs, String name)
            throws javax.naming.NamingException {
        Attribute a = attrs.get(name);
        return a == null || a.size() == 0
            ? null : (String) a.get();
    }
}
~~~

This example explicitly states its boundaries:

- Filter structure is managed by the application; `uid` and `email` are encoded as values.
- Only display fields are needed; the method returns a list and **does not assume UID/email are directory-wide unique**.
- The code rejects blank parameters to avoid meaningless queries; real APIs may search by one field or two under a different contract.
- `SearchScope.SUBTREE` covers child OUs under `ou=people`, provided the service account has permissions.
- `countLimit` and `timeLimit` are load guardrails, not substitutes for schema/indexes or a measured SLA.
- Attributes `uid`, `cn`, and `mail` are assumed to be strings. For binary/multi-valued attributes, verify types against the schema before mapping.

### 12.2. Adversarial Filter Test Cases

Try these values in tests:

~~~text
lan
lan*
la(n)
lan\test
(uid=*)
Lan Nguyen
Nguyễn Lan
~~~

With `filter(format, params)` or `EqualsFilter`, these values must be handled as **literal data** inside equality assertions, never turning into attribute names, wildcards, or new logic branches. Checking encoded filter strings is one part; verifying the server returns the right entries still requires LDAP integration tests.

### 12.3. When Combining Hardcoded Config with Different Dynamic Fields

Example of a fixed base filter:

~~~ldap
(&(objectClass=inetOrgPerson)(mail=*))
~~~

You can combine a `HardcodedFilter` with `EqualsFilter("uid", uid)` using `AndFilter`. This fits well when the base filter comes from reviewed configuration. Use a single `filter(Filter)` call on the query builder to avoid mixing `filter` and `where`.

## 13. Testing and Diagnostics

### 13.1. Unit Testing Query Conditions

Use unit tests to verify:

1. Constant filters remain verbatim, parentheses match, and no dynamic input leaks in.
2. With `filter(format, params)`, username `lan*` produces an **escaped literal `*`**.
3. `(`, `)`, `\`, and Unicode characters cannot create unintended filter branches.
4. `filter(...)` is never mixed with `where(...)`; expect `IllegalStateException` per contract.
5. `base/scope/attributes/countLimit/timeLimit` are configured before the filter.
6. The mapper handles required/missing attributes and unexpected value types.
7. Enum/allowlist-based filter selection does not allow clients to pass raw filters.

Illustrative example checking query output:

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

LdapQuery query = LdapQueryBuilder.query()
    .filter("(uid={0})", "lan*");

String encoded = query.filter().encode();

if (!"(uid=lan\\2a)".equalsIgnoreCase(encoded)) {
    throw new AssertionError(
        "Input '*' must be literal in an equality filter"
    );
}
~~~

This checks **the generated filter syntax** (hex may be uppercase or lowercase); it does not verify schema or search results on an LDAP server. In production tests, use a proper assertion framework and avoid brittle canonical formatting dependencies when comparing long/complex expressions.

### 13.2. Integration Testing Against an LDAP Server

Set up a test LDAP server (embedded or isolated environment) containing schema-compliant entries and a bind account with appropriate permissions.

| Scenario | What to Verify |
| --- | --- |
| Valid fixed filter | Query returns the right entry set within base/scope |
| Fixed filter with mismatched parentheses | Query reports an error properly, not swallowed |
| Attribute missing from schema | Do not assume a syntactically valid filter matches data |
| Input containing literal `*` | Does not become a substring search |
| Input containing parens/backslash | Does not alter filter structure |
| Two-field OR | Never picks an arbitrary entry blindly |
| `ONELEVEL` vs `SUBTREE` scope | Nested OUs included/excluded as expected |
| Account with restricted read ACLs | Filter cannot bypass ACL constraints |
| Different substring/equality indexes | Measure cost and latency on a representative directory |
| Size/time limits | Do not treat a truncated result set as the full list |
| TLS/bind failure | Errors classified properly, not reported as "user not found" |

**Never treat filter unit tests alone as proof that an application is secure.** A filter may encode properly while the query still has an overly broad scope, excessive bind privileges, or authorization flaws relying on unverified results.

### 13.3. Error Scenarios to Distinguish

| Error | Possible Cause | Resolution |
| --- | --- | --- |
| `IllegalStateException` when building query | Mixing `filter(...)` and `where(...)` or re-declaring the filter | Pick one way to specify the filter |
| Invalid filter | Hardcoded string violates RFC 4515 | Review syntax, test before deploying config to production |
| Query returns multiple people | Overly broad OR/substring filter | Increase selectivity; never pick the first entry for identity |
| Query returns empty | Base/scope/filter/schema/ACLs or data | Check each factor individually; do not guess from an empty list |
| `NameNotFoundException` or DN error | Wrong base DN or relative DN | Inspect `ContextSource.base` and DN |
| Timeout/connection loss | Overloaded server, network, TLS, DNS, or pool | Classify operational errors, bound retries cleanly |
| `AuthenticationException` on bind | Invalid credentials or server policy | Handle authentication through proper mechanisms |
| Schema/permission error | Restricted attribute or inapplicable matching rule | Check schema and ACLs; never swap filters for broad wildcards |

## 14. Self-Check Questions

1. What does `filter(String hardcodedFilter)` do with special characters inside the string?
2. Why is `filter("(uid=" + userInput + ")")` unsafe?
3. If `userInput = "lan*"`, how do you search for **literal** `lan*` instead of prefix `lan`?
4. What is the difference between `filter("(uid={0})", userInput)` and `filter("(uid={0})")`?
5. When is `filter(Filter filter)` preferable to `filter(String)`?
6. Does `HardcodedFilter` automatically validate and escape dynamic input?
7. Why cannot you chain `where(...)` after calling `filter(...)` on the same builder?
8. Why must `base(...)`, `attributes(...)`, and `countLimit(...)` be set before specifying the filter?
9. With filter `(&(objectClass=inetOrgPerson)(mail=*)(!(uid=svc*)))`, which entries can match?
10. With the same filter, how do search bases `ou=people` and `ou=groups` differ?
11. If a safe parameterized filter is already used, are ACLs/TLS/authorization still needed?
12. When both username and email are supplied, why can an OR filter return more than one entry?
13. Why is `(cn=*)` presence while `(cn=*Lan*)` is substring?
14. If a filter is stored in a configuration file deployed with the app, who should have permission to edit that file?
15. How can you tell whether slow filter performance comes from a hardcoded string, schema/indexes, or search scope?

**Suggested Answers:** (1) Keeps it verbatim without escaping or validation; (2) input can alter structure or introduce wildcards; (3) parameterized overload or `EqualsFilter`; (4) the first encodes data and inserts it at the placeholder, while the second is just a raw string containing literal `{0}`; (5) when composing structured conditions; (6) no; (7) the builder accepts only one filter-definition strategy; (8) search configuration must be established before finalizing the filter; (9) `inetOrgPerson` entries with `mail` whose `uid` does not start with `svc` per rule; (10) different tree scopes; (11) yes; (12) conditions may match two separate entries; (13) standalone `*` vs. fragments; (14) administrators/developers authorized to control configuration; (15) measure in practice, inspect base/scope/schema/indexes/ACLs and server logs.

## 15. Project Usage Checklist

- [ ] Hardcoded filters **contain no** raw data from requests or untrusted sources.
- [ ] For dynamic values, use `filter(format, params)`, `where(...).is(...)`, or appropriate `Filter` classes.
- [ ] Never use `HardcodedFilter` with untrusted input.
- [ ] Never mix `filter(...)` and `where(...)` on the same query builder.
- [ ] Set base, scope, returning attributes, and count/time limits **before** the filter.
- [ ] Distinguish LDAP filter escaping from DN escaping.
- [ ] Verify `&`/`|`/`!` structure and schema matching rules.
- [ ] Verify search base relative to `ContextSource.base`.
- [ ] Avoid broad filters, excessive wildcards, and uncontrolled OR branches.
- [ ] Use LDAPS/StartTLS with certificate verification, and never log credentials.
- [ ] Bind account has least-privilege ACLs; application authorization is checked separately.
- [ ] Unit test special-character inputs and integration test against a directory with a real schema.
- [ ] Measure real performance before deciding to change indexes or pooling.
- [ ] If config allows editing filters, enforce strict access control, reviews, and clear rollback procedures.

## 16. Key Takeaways

**`LdapQueryBuilder.filter(String)` is a useful escape hatch when you already have a complete, fixed, and controlled LDAP filter.** In return, this API **neither escapes nor validates** the string, so never turn raw user input directly into a filter.

When you want to keep a fixed filter structure while supplying dynamic values, use **`filter(String format, Object... params)`**, which applies `LdapEncoder.filterEncode` to parameters; or use **`filter(Filter)`** with `AndFilter`, `OrFilter`, `EqualsFilter`, and a trusted hardcoded fragment when needed. `filter(...)` and `where(...)` are **two mutually exclusive alternatives**, never combined on the same query.

In **Spring LDAP**, a proper filter must work alongside search base/scope, schema/matching rules, ACLs, TLS, and error/limit handling. Only when all those layers coordinate properly do you get a secure, accurate, and production-ready query.

### References

- [Spring LDAP — Advanced LDAP Queries: Hardcoded Filters](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring LDAP Javadoc — LdapQueryBuilder](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html)
- [Spring LDAP Javadoc — HardcodedFilter](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/filter/HardcodedFilter.html)
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
- [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517)
