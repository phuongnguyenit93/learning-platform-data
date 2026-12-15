# Parameterized LDAP API: Safely Passing Values in LDAP Queries

> **Chapter:** LDAP injection  
> **Lesson:** Parameterized LDAP API  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — exploring injection vulnerabilities where untrusted data is interpreted as commands, queries, or execution syntax. The module covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection alongside parameterization, output encoding, testing, and context-specific defense.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Explain **LDAP injection** and accurately identify where input is interpreted as LDAP search filter or distinguished name syntax.
2. Distinguish **parameterized LDAP APIs**, RFC 4515 filter value escaping, and RFC 4514 DN/RDN handling.
3. Use `DirContext.search` with `filterExpr`/`filterArgs` in Java JNDI to avoid concatenating user data into filters.
4. Apply equivalent approaches using **query/filter builders** or grammar-accurate escape functions when a library lacks binding support.
5. Understand why **attribute names, operators, base DNs, search scopes**, and access permissions must be decided by the application and never piggyback on an escaped filter value.
6. Design tests for special data, nested queries, authentication/group lookup, second-order injection, and LDAP service account privileges.

## 1. Why Are Parameterized LDAP APIs Needed?

**LDAP (Lightweight Directory Access Protocol)** is a protocol for accessing directory services, commonly used to look up users, groups, devices, identity attributes, and organizational objects.

An LDAP search operation typically includes:

- **Search base:** root DN where searching begins, e.g., `ou=people,dc=example,dc=org`.
- **Search scope:** base object only, one child level, or the entire subtree.
- **Search filter:** a filter expression such as `(&(objectClass=person)(uid=alice))`.
- **Requested attributes:** set of attributes to retrieve, e.g., `cn`, `mail`.
- **Controls and limits:** size, time limit, paging, referral behavior, connection, and bind account permissions.

If an application receives `username` from a request and concatenates it directly into a **search filter string**, characters meaningful to filters can alter the query structure.

Example to avoid:

```java
String filter = "(&(objectClass=person)(uid=" + username + "))";
NamingEnumeration<SearchResult> results =
    ctx.search("ou=people,dc=example,dc=org", filter, controls);
```

This snippet gives the `username` string an opportunity to affect parentheses, wildcards, or other parts of the LDAP expression.

A **parameterized LDAP API** passes input data at the **value position** of a filter so the library substitutes and encodes it according to LDAP grammar, rather than having the developer manually assemble a complete filter string. Across the LDAP ecosystem, implementations are **not uniform** like SQL prepared statements: some APIs support placeholders/binding, while others only accept filter strings and require standard-compliant value escaping.

## 2. Source → Sink → Interpreter Model

```text
HTTP / form / CSV / queue / stored DB
                  |
                  v
        username, email, group
                  |
                  v
      Controller / service / DAO
                  |
         +--------+---------+
         |                  |
         v                  v
  Concatenate value      Query/filter builder
  into LDAP filter       or parameterized API
         |                  |
         v                  v
   LDAP filter parser    LDAP filter parser
         |                  |
         v                  v
   May interpret input   Input is treated as
   as filter syntax      an assertion value
```

Components:

- **Source:** user- or externally controlled data, including headers, queues, configurations stored in databases, or outputs from another service.
- **Sink:** calls that build/execute search filters, construct DNs, perform modify/add/delete, or let external data control search base/scope.
- **Interpreter:** the LDAP server parsing filter expressions, DNs, and other operation components; partial parsing can also occur in the client library.
- **Trust boundary:** the point where data intended solely as a value is placed into a syntactic position, selector, or privileged configuration.

This vulnerability belongs to the **injection** family—similar in principle to SQLi, yet **different in grammar**. SQL parameter placeholders, HTML encoding, or SQL escape routines cannot protect LDAP filters.

## 3. Basic LDAP Search Filter Syntax

LDAP filter expressions can be nested across multiple levels, such as:

```text
(uid=alice)
(mail=alice@example.org)
(&(objectClass=person)(uid=alice))
(|(uid=alice)(mail=alice@example.org))
(!(accountStatus=disabled))
```

Where:

| Syntax | Meaning |
|---|---|
| `(attr=value)` | Comparison per specific attribute and matching rule |
| `&` | AND across sub-filters |
| `&#124;` | OR across sub-filters |
| `!` | NOT of a sub-filter |
| `*` | Wildcard or presence marker, depending on position in the filter |
| `>=`, `<=`, `~=` | Comparison operators supported by LDAP filter grammar |
| `(attr:matchingRule:=value)` | Extensible matching in LDAP syntax when supported |

For example, `(&(objectClass=person)(uid=alice))` means the application searches for an entry that is a `person` and has the matching `uid`.

A filter is a **structured query language**. If `alice` is data, it must stay in the **assertion value** position, never determining an `(|(...)(...))` filter or choosing attribute names.

**Note:** Depending on attribute schema, matching rules, case sensitivity, normalization, and the directory server, comparison outcomes may differ. Context-appropriate escaping protects syntax, yet **does not confirm that an identity or object is authorized for access**.

## 4. Example of LDAP Filter Injection Mechanics

Suppose an API looks up an entry by `uid`:

```java
String filter =
    "(&(objectClass=person)(uid=" + input + "))";
```

With `input = "alice"`, the result is:

```ldap
(&(objectClass=person)(uid=alice))
```

However, if `input` contains a sequence closing the expression and appending other logic, the concatenated text can alter the **filter expression tree**.

Key points:

1. **Parentheses** in filters are syntax, not decorative characters.
2. `*` can carry wildcard meaning, not always just a character inside a username.
3. String concatenation produces **a new filter text** for the LDAP parser to analyze.
4. When data is properly escaped or bound, those characters remain **the content of a single value**.

LDAP filter injection can lead to matching unintended extra entries, faulty group lookup logic, attribute disclosure, or broken authentication flows **if** the application also has related design flaws. Do not claim that filter injection alone automatically bypasses passwords: LDAP bind/authentication, service account privileges, and how code handles search results determine real-world impact.

Examples in this lesson are intended for authorized test environments with sample data; never apply them against third-party directory systems.

## 5. RFC 4515: Escaping Values in LDAP Filters

RFC 4515 specifies the string representation of LDAP search filters, including characters that must be escaped inside **assertion values**. Important characters include:

| Character in Value | Escaped Filter Form | Reason |
|---|---|---|
| `*` | `\2a` | Does not become a wildcard |
| `(` | `\28` | Does not open a sub-filter |
| `)` | `\29` | Does not close a sub-filter |
| `\` | `\5c` | Does not start another escape sequence |
| NUL (byte 0) | `\00` | Does not become a disallowed control character |

For a data username:

```text
a*b(c)\d
```

When placed into the **value** of a filter, the escaped representation can be:

```ldap
(uid=a\2ab\28c\29\5cd)
```

If the directory holds a `uid` with the exact string `a*b(c)\d`, the comparison can match that entry per the matching rule. Escaping prevents data from turning into a new OR/AND structure.

Things to watch:

- Escaping applies only to **assertion values**, not the entire assembled filter string.
- Never try to escape attribute names, operators, or structural parentheses with the same function and expect the filter meaning to hold.
- RFC 4515 also specifies octet and UTF-8 representation requirements; for Unicode strings or invalid bytes, use a library function that obeys the specification rather than ad-hoc handling.
- Escaping **does not replace business validation** (length, ID format, identity, permissions).
- Once escaped once, avoid escaping again across other layers; double escaping causes data and comparison mismatches.

A custom function that only replaces `*` and `(` while forgetting `)`, `\`, or NUL is insufficient. Prefer **APIs supporting filter arguments or dedicated libraries** over re-implementing the RFC yourself.

## 6. Java JNDI: `DirContext.search` with Filter Arguments

JNDI provides the overload:

```java
DirContext.search(
    String name,
    String filterExpr,
    Object[] filterArgs,
    SearchControls cons
)
```

In this overload:

- `name` is the **search base**.
- `filterExpr` is the filter template, defined by trusted code.
- `filterArgs` contains the **values** substituted into markers such as `{0}`.
- `SearchControls` specifies scope, attributes, count/time limits, and related options.

This JNDI mechanism encodes/escapes filter argument values per filter expression rules, avoiding manual insertion of input strings into grammar.

### 6.1. Complete Java Example

Suppose an application only looks up people by `uid` within `ou=people`:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public final class DirectoryLookup {
    private static final String BASE_DN =
        "ou=people,dc=example,dc=org";

    private static final String FILTER =
        "(&(objectClass=person)(uid={0}))";

    public static List<String> findUids(
            DirContext ctx, String uid) throws NamingException {

        if (uid == null || uid.isEmpty() || uid.length() > 80) {
            throw new IllegalArgumentException("Invalid uid");
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
        controls.setReturningAttributes(new String[] {"uid"});
        controls.setCountLimit(2);
        controls.setTimeLimit(3000);

        NamingEnumeration<SearchResult> results = ctx.search(
            BASE_DN,
            FILTER,
            new Object[] {uid},
            controls
        );

        List<String> matches = new ArrayList<>();
        try {
            while (results.hasMore()) {
                SearchResult result = results.next();
                Attributes attrs = result.getAttributes();
                Attribute value = attrs.get("uid");
                if (value != null) {
                    matches.add((String) value.get());
                }
            }
        } finally {
            results.close();
        }
        return matches;
    }
}
```

Key points:

1. `FILTER` and `BASE_DN` are server-controlled constants; the client **cannot change attribute names or filter parentheses**.
2. `uid` resides in `filterArgs`, never concatenated into the filter text.
3. `ONELEVEL_SCOPE`, returned attributes, and result limits are configured server-side.
4. `setTimeLimit(3000)` is an API-side limit request, not a replacement for network timeout management, server-side limits, and total operation budgets.
5. `NamingEnumeration` is closed in `finally`. Connections/contexts managed by the caller must also be closed per their lifecycle.
6. The example returns a list of UIDs solely to illustrate lookup; user authentication requires **dedicated authentication and authorization workflows**.

Depending on the Java/JNDI LDAP provider, details around binary data representation, referrals, and parsing may vary. Test against your actual provider and LDAP server version; never assume all third-party JNDI implementations behave identically.

### 6.2. Misuses Despite Knowing Placeholders

Do not do this:

```java
// Wrong: manually replacing the marker with string input.
String filter = "(&(objectClass=person)(uid={0}))"
    .replace("{0}", uidFromRequest);

ctx.search(BASE_DN, filter, controls);
```

`String.replace` or `MessageFormat` performs **text substitution**, not filter argument binding. They do not guarantee escaping per LDAP grammar.

Do not do this:

```java
// Wrong: filterExpr contains structure controlled by the request.
String filterExpr = request.getParameter("ldapFilter");
ctx.search(BASE_DN, filterExpr, new Object[0], controls);
```

In the second example, an empty `filterArgs` array does not make an **untrusted `filterExpr`** safe. Parameterization only protects **value positions** actually accepted through the binding mechanism.

## 7. Spring LDAP: Filter Builders and Query Objects

In the Spring LDAP ecosystem, you can use filter builders or `LdapQueryBuilder` to build filters from **code-defined nodes/conditions**.

Example:

```java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

AndFilter filter = new AndFilter();
filter.and(new EqualsFilter("objectClass", "person"));
filter.and(new EqualsFilter("uid", usernameFromRequest));

String encodedFilter = filter.encode();
```

`EqualsFilter` provides a mechanism to encode filter values according to LDAP grammar. Here, attribute names `objectClass` and `uid` are server-defined constants, while `usernameFromRequest` is supplied as a **value**.

Example using `LdapQueryBuilder`:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery ldapQuery = query()
    .base("ou=people")
    .where("objectClass").is("person")
    .and("uid").is(usernameFromRequest);
```

With `LdapTemplate`, queries can be executed via a search overload accepting `LdapQuery` and an appropriate mapper; this example focuses on **constructing queries safely**. Verify exact APIs and imports for your Spring LDAP version.

**Warning:** filter builders may also support raw expressions. Never let clients choose the full filter, attribute names, or search base just because the builder outputs a valid string. **Valid syntax does not equal authorization to use that structure.**

### 7.1. Building OR from Server-Defined Choices

A feature allowing lookup by UID or email can have a filter tree like:

```text
AND
├─ objectClass = person
└─ OR
   ├─ uid  = value
   └─ mail = value
```

The `objectClass`, `uid`, and `mail` conditions are chosen by the server; `value` must be encoded/bound. Never take `(|(...)(...))` directly from a request and pass it to a parser as a complete query.

If the user can choose `field="email"`, map `"email"` to the `"mail"` attribute name via an allowlist; **never** use raw `field` as an attribute name.

## 8. Python ldap3: `escape_filter_chars` When APIs Accept Filter Strings

Some popular Python LDAP clients take `search_filter` as a **filter string**, without a placeholder API equivalent to JNDI's `filterArgs` overload. With `ldap3`, the `escape_filter_chars` utility encodes assertion values before inserting them into a **trusted filter template**.

```python
from ldap3 import SUBTREE
from ldap3.utils.conv import escape_filter_chars

BASE_DN = "ou=people,dc=example,dc=org"

def search_uid(connection, uid: str):
    if not isinstance(uid, str) or not (1 <= len(uid) <= 80):
        raise ValueError("Invalid uid")

    safe_uid = escape_filter_chars(uid)
    search_filter = (
        f"(&(objectClass=person)(uid={safe_uid}))"
    )

    connection.search(
        search_base=BASE_DN,
        search_filter=search_filter,
        search_scope=SUBTREE,
        attributes=["uid", "cn"],
        size_limit=2,
        time_limit=5,
    )
    return connection.entries
```

`escape_filter_chars` is suitable for **filter values**, not a generic "sanitize LDAP" function. This is **context-accurate escaping**, not server-side parameter binding like SQL.

For production code:

- Manage connection lifecycle, TLS, bind principal, and timeouts.
- Check search results/status and LDAP errors; do not assume every search succeeded simply because the client did not throw an exception.
- Do not return all attributes or detailed search status directly to callers.
- When authenticating users, never treat non-empty `connection.entries` as proof of password verification.
- Test Unicode, escape characters, matching rules, and the behavior of your specific directory.

If an application needs multiple query options, prefer a **small filter DSL**, escaping each value properly during compilation, rather than accepting raw filter strings.

## 9. Filter Values and DNs/RDNs Are Different

This is one of the most important distinctions in LDAP injection.

**LDAP search filters** and **Distinguished Names (DNs)** are two different languages/syntaxes:

- A filter is an expression like `(uid=alice)`, with boolean operators, matching, and escaping per RFC 4515.
- A DN locates an entry, e.g., `uid=alice,ou=people,dc=example,dc=org`; it consists of chained **Relative Distinguished Names (RDNs)**, escaped per RFC 4514.
- A string safe in a filter assertion position **is not necessarily safe to concatenate into a DN**.
- Conversely, an escaped/quoted DN does not automatically become a safe filter value.

Comparison example:

| Context | Data | Required Handling |
|---|---|---|
| `(uid=VALUE)` | `alice*(test)` | Escape assertion value per **RFC 4515** |
| `uid=VALUE,ou=people,...` | `Doe, John` | Build RDN/DN per **RFC 4514** or `Rdn`/`LdapName` API |
| Search base | `ou=people,dc=example,dc=org` | Select from config/allowlist; never take arbitrary DNs |
| Attribute name | `uid` or `mail` | Select from allowlist; never use a value-escaping function |
| Search scope | base/one-level/subtree | Select by feature and permissions; never take a free-form option directly |

DNs have different special characters and escaping rules than filters, such as commas separating RDNs, plus signs in multi-valued RDNs, equals signs, backslashes, leading/trailing spaces, or leading `#` depending on position.

**Do not manually assemble DNs** like this:

```java
String dn = "uid=" + username + ",ou=people,dc=example,dc=org";
```

When `username` contains characters meaningful to DNs, that statement can alter how the parser splits RDNs or cause errors. Use a DN-building API.

## 10. Java: Constructing DNs with `LdapName` and `Rdn`

`javax.naming.ldap.LdapName` and `javax.naming.ldap.Rdn` support operating on DN structures and encoding RDN values appropriately.

```java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

public static LdapName userDn(String username)
        throws InvalidNameException {

    if (username == null || username.isEmpty() ||
        username.length() > 80) {
        throw new IllegalArgumentException("Invalid username");
    }

    LdapName dn = new LdapName(
        "ou=people,dc=example,dc=org"
    );

    // Add a new RDN; username is a value, not a DN fragment.
    dn.add(new Rdn("uid", username));
    return dn;
}
```

If `username` contains commas or special characters, `Rdn` represents them as the **RDN value**, preventing them from creating additional structural RDNs.

What still must be controlled:

1. `"uid"` is an attribute name **chosen by code**, not free-form input.
2. The base DN comes from trusted configuration, not the request.
3. Constructing a valid DN **does not prove the entry exists**, that the caller has access rights, or that the username belongs to the right tenant.
4. For multi-valued RDNs or special schemas, use the corresponding builder and test with a real directory.
5. Do not "filter-escape" a value and then pass it into `Rdn`; that can cause **double escaping or corrupted data**.

**DN parsing/escaping and LDAP filter binding are two separate controls.** An API often needs both if it looks up an entry via filter and then binds to that entry's DN.

## 11. Auth Flow: Looking Up Users and Verifying Passwords Are Two Separate Tasks

An authentication workflow using LDAP often consists of:

1. A service account with **least-privilege search** permissions looks up the entry by username.
2. The application identifies **uniquely one** matching entry within the proper base/scope.
3. Performing an LDAP bind or authenticating via the designed mechanism to verify the user's credentials.
4. Issuing an application session per policy only after **bind success / identity validation**.

Flow example:

```text
Username + password from form
           |
           v
Validate username per contract
           |
           v
Fixed search filter (uid={0})
           |
           v
0 / 1 / multiple entries?
           |
           +-- not exactly 1 -> reject
           |
           v
Build/obtain trusted entry DN
           |
           v
LDAP bind verifies credentials
           |
           +-- failure -> reject
           |
           v
Map user / role / tenant + issue session
```

Key protections:

- Do not allow `username` to alter the filter to find an **unintended entry**.
- Do not treat **a search finding an entry** as a successful login.
- Do not use an admin-privileged search service account to perform binds on behalf of users.
- Do not treat null, empty, or missing passwords as a successful authentication bind; check the contract upfront and use library-supported authentication mechanisms.
- Do not infer admin privileges solely from a user-modifiable attribute or an unverified group lookup.
- Configure LDAPS/StartTLS, verify certificates, never disable hostname validation "just to make it work," and protect credentials.
- Limit attempt counts, enforce rate limits, and avoid user enumeration through unnecessary response differences.

**LDAP injection does not automatically mean "login without a password."** That also depends on auth flow code, how bind results are checked, and application authorization. A parameterized search filter is a necessary link, not the entirety of authentication security.

## 12. Attribute Names, Base DNs, and Search Scopes Are Not Filter Values

`filterArgs` or `escape_filter_chars` protects **values**. The following components carry **structural** meaning and must be selected from trusted code:

- Attribute names: `uid`, `mail`, `memberOf`, `cn`, etc.
- Operators, AND/OR/NOT structure of the filter.
- Search base such as `ou=people,dc=example,dc=org`.
- Scope: `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, `SUBTREE_SCOPE`.
- Returned attribute list and group/role filters.
- Referral mode, alias dereferencing, pagination, and limits.

Example API allowing search field selection:

```java
Map<String, String> SEARCH_ATTRIBUTES = Map.of(
    "username", "uid",
    "email", "mail"
);

String attribute = SEARCH_ATTRIBUTES.get(requestedField);
if (attribute == null) {
    throw new IllegalArgumentException("Unsupported search field");
}

String filterExpr =
    "(&(objectClass=person)(" + attribute + "={0}))";

ctx.search(
    "ou=people,dc=example,dc=org",
    filterExpr,
    new Object[] {inputValue},
    controls
);
```

In this example, `attribute` comes from a **server-defined constant**, so interpolation at the attribute position uses **trusted structure**, while `inputValue` passes through parameter binding.

Do not use:

```java
String filterExpr =
    "(" + requestedField + "={0})"; // Structurally unsafe.
```

A syntactically valid attribute name can still be a sensitive or out-of-scope field; allowlist by business function rather than merely regex-checking attribute names.

## 13. AST-Style Filter Builders and Combining Conditions

When queries grow more complex, manually concatenating filter string fragments easily breaks parentheses, escaping, and precedence. A **filter builder** represents the condition tree cleanly:

```text
AND
├── objectClass = person
├── accountStatus = active
└── OR
    ├── uid = searchValue
    └── mail = searchValue
```

There are two implementation options:

- **Fixed filter template + multiple `filterArgs`**: e.g., `(&(objectClass=person)(|(uid={0})(mail={0})))`.
- **Explicit node builder**: `AndFilter`, `OrFilter`, `EqualsFilter`, or an LDAP framework's query DSL.

JNDI example:

```java
String filterExpr =
    "(&(objectClass=person)(accountStatus=active)" +
    "(|(uid={0})(mail={0})))";

ctx.search(
    "ou=people,dc=example,dc=org",
    filterExpr,
    new Object[] {searchValue},
    controls
);
```

Parentheses and attributes in the filter are **constants**, while `searchValue` serves as an **assertion value** in both positions.

If business logic allows users to combine rules, define a bounded DSL:

```json
{
  "field": "email",
  "operator": "equals",
  "value": "alice@example.org"
}
```

When compiling the DSL:

1. `field` maps from a public key to an allowed attribute.
2. `operator` belongs to a defined enum, not the full LDAP filter grammar.
3. `value` is validated and bound/escaped in the assertion position.
4. The server decides AND/OR, base, scope, returned attributes, and limits.
5. Cap node count, nesting depth, branch count, and input length.

Never let clients pass a raw `"(|(...)(...))"` string and treat it as a safe DSL simply because the filter parser accepts it.

## 14. Wildcard Search and Presence Conditions

LDAP filters often use `*` for substring matching or presence filters. Decide explicitly whether **the API supports wildcards**.

### 14.1. Exact Value Lookup

If a user enters username `a*b` and the business logic needs to match the **exact string `a*b`**, `*` must be treated as a data character, e.g., escaped to `\2a`.

### 14.2. Prefix Search by Design

If business logic intentionally requires prefix search, the wildcard structure can be **added by the server**:

```text
Search input: ali
Filter template: (uid={0}*)
```

In this design, ensure the binding API handles markers inside a substring filter assertion properly, and that only the **server-added `*`** acts as a wildcard. Test against the real JNDI provider; if uncertain about placeholder support in this position, use a dedicated substring builder or escape the value and append a **constant** server-controlled wildcard.

The key point is **never allowing a user to silently turn an exact search into a match-all search via `*`**. If multiple search modes are needed, define two explicit endpoints/modes:

- `mode="exact"` → filter compares exact values.
- `mode="prefix"` → server constructs a substring filter, enforcing minimum length and result limits.

Substring searches can be expensive, and index support varies across directories. Enforce prefix length limits, result caps, call rates, and access permissions.

## 15. Never Use Escaping in the Wrong Context

All injection classes in this module involve data being interpreted as syntax, yet each parser has its own rules.

| Context | Input Interpreted By | Primary Control |
|---|---|---|
| **LDAP filter** | LDAP search filter grammar | Filter arguments or assertion value escaping per RFC 4515 |
| **LDAP DN/RDN** | Distinguished Name grammar | `LdapName`/`Rdn` or RFC 4514-compliant builder |
| **SQL** | DBMS SQL parser | Prepared statements/bind values; identifier allowlists |
| **NoSQL** | Query selector/operator/aggregation DSL | Schema/DSL allowlist; server constructs query |
| **XPath** | XPath expression parser | Bind XPath variables or structured expression APIs |
| **OS shell** | Shell command grammar | Avoid shell; structured argv, control options |
| **Template** | Template engine | Trusted templates, pass data via variables |
| **XSS** | HTML/DOM/JavaScript parser | Context-specific output encoding, DOM text APIs |
| **Prompt injection** | LLM/agent interpreting text as instructions | Separate content, control tools and server-side permissions |

Examples:

- A username HTML-encoded to `&amp;` is not automatically safe to concatenate into an LDAP filter.
- A DN escaped with backslashes for commas cannot necessarily be used verbatim as an LDAP filter assertion value.
- A properly escaped filter assertion value still requires re-encoding if later rendered into HTML.
- There is no universal `sanitize(input)` function that replaces **per-sink** controls.

**Always identify the final parser that will consume the data** before choosing an escaping/binding approach.

## 16. `SearchControls` and Resource Limits

Parameterized filters prevent input from altering structure, yet do not by themselves guarantee fast searches or that only permitted data is returned.

In JNDI, `SearchControls` can be configured:

```java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn"});
controls.setCountLimit(25);
controls.setTimeLimit(3000);
```

Consider:

- **Scope:** avoid defaulting to searching the entire directory when only one organization/branch is needed.
- **Base:** sourced from trusted configuration, potentially varying by authenticated tenant.
- **Attributes:** request only necessary fields; avoid pulling password hashes, tokens, or unneeded personal data.
- **Count limit:** prevents returning excessive entries; test behavior when the server/client truncates results.
- **Time limit:** add connection/network-level timeouts; do not treat one setting as an absolute guarantee that every request finishes on time.
- **Paging:** if many entries must be read, use appropriate controls and cap total pages/results.
- **Referral:** following referrals can send requests to other servers; control per architecture and permissions.
- **Alias dereference:** understand how aliases affect lookup scope per provider/server.
- **Rate limit:** throttle costly searches, especially wildcard/subtree queries and unindexed fields.

Resource limits are a supplementary defense against **denial of service and data exposure**, not a replacement for filter parameterization.

## 17. LDAP Service Account Privileges and Tenant Boundaries

Applications typically connect to LDAP via a service account. If this account can read multiple organizations/OUs, a filter injection or authorization bug can let searches reach too far.

Principles:

1. Grant **minimal** LDAP ACLs to the service account: read only required OUs and attributes.
2. Separate accounts for login, directory search, group provisioning, or administration when functions require different privileges.
3. Never use an account with modify/delete rights for a read-only user lookup endpoint.
4. In multi-tenant setups, determine the **base DN and group domain** from the authenticated/authorized tenant; never accept arbitrary client-specified DNs.
5. Verify search results against actual permission scope; never assume every returned entry is accessible to the caller.
6. Protect credentials, use encrypted connections, verify certificates, and never log passwords.
7. When using LDAP group membership to grant application permissions, trust only attributes/groups managed and verified per policy.

**A properly escaped filter can still return unauthorized data** if scope/ACLs are overly broad. That is an **authorization** issue, distinct from filter syntax injection.

## 18. Second-Order LDAP Injection

Not all LDAP injection originates in the current request. Input stored in a database or queue can enter a filter at a later stage.

```text
User stores searchPreference in DB
                    |
                    v
              Valid record
                    |
                    v
         Scheduled job reads record
                    |
                    v
     Concatenates searchPreference into LDAP filter
                    |
                    v
               LDAP parser
```

Saving a record via prepared SQL does not make the string inside it **trusted for concatenation into an LDAP filter**.

Risk example:

```java
String filter =
    "(uid=" + savedReport.getSearchValue() + ")";

ctx.search(BASE_DN, filter, controls);
```

Fix with:

```java
ctx.search(
    BASE_DN,
    "(uid={0})",
    new Object[] {savedReport.getSearchValue()},
    controls
);
```

Validate types/lengths when **writing data** to protect the contract, and re-protect at the **point of use** to handle legacy data or other sources. For stored custom filter configs, persist a **schema-defined DSL** rather than user-authored LDAP filter fragments.

## 19. LDAP Search Injection vs. LDAP DN Injection

Two branches are easily confused:

### 19.1. Filter Injection

The sink is the **search filter**: `(&(uid=VALUE)(objectClass=person))`. Parentheses, wildcards, and boolean operators can be manipulated if raw text is concatenated. Primary defense: **RFC 4515 `filterArgs`/builder/escaping** for values.

### 19.2. DN Injection

The sink is the **object name**: `uid=VALUE,ou=people,...`. Commas, plus signs, equals signs, and RDN syntax can alter how the name is parsed. Primary defense: **DN/RDN builders** and operation permissions on the specific DN.

Both can appear together in a single workflow:

```text
Search username via filter
           |
           v
Receive entry and DN
           |
           v
Bind or modify exact DN
```

The first flaw can match the wrong entry; the second can act on the wrong object. However, **properly handling the filter** does not automatically protect another piece of code that constructs a DN by concatenating raw usernames.

DNs returned from the LDAP server must also be treated as untrusted data if subsequently passed to another sink (HTML logs, SQL queries, shell, URLs, etc.). Validity and permissions must be verified according to actual usage.

## 20. Testing Parameterized LDAP APIs

Tests must prove **data cannot alter the filter tree**, while verifying the system finds the right object and preserves scope and permissions.

### 20.1. Testing Matrix

| Case | Expectation |
|---|---|
| Simple UID `alice` | Matches exact entry within permitted base/scope |
| UID with `*` such as `a*b` | Asterisk is treated as data in exact search, not a wildcard |
| UID with `(` and `)` | Does not corrupt filter structure |
| UID containing backslash | Does not produce unintended escape sequences |
| UID containing NUL | Escaped properly if allowed by business logic; typically rejected per contract |
| Valid Unicode UID | Encoding not corrupted; compared per schema/matching rule |
| Oversized value | Rejected before search |
| Valid filter key `field=mail` | Maps to published attribute |
| Filter key `field=userPassword` | Rejected even if the attribute exists |
| Caller sends raw `ldapFilter` | Cannot replace `filterExpr` |
| Request-supplied search base | Never used directly; selected solely via policy |
| Out-of-enum search scope | Rejected |
| Search finds no entry | Does not authenticate |
| Search finds multiple entries in auth flow | Never picks an entry arbitrarily |
| Entry found but password bind fails | Does not issue session |
| Valid user outside tenant | No access / no cross-scope privilege granted |
| Previously stored data with filter chars | Bound at the job's search point |
| DN with commas/special spaces | RDN builder represents the value properly |
| Slow directory search or many results | Size/time/paging limits and load controls apply |
| LDAP server error or unusual referral | No secrets/stack traces leaked; handled per policy |

### 20.2. Unit Tests for Query Shape

With JNDI, you can write tests for the query-building adapter layer to verify:

- `filterExpr` is a **fixed** string provided by code.
- `filterArgs[0]` contains the **raw input value**, never interpolated into filter text.
- Base DN, scope, returning attributes, and limits do not vary by request outside policy.
- The mapper reads only allowed fields.
- There is no fallback to `search(base, rawFilter, controls)` when queries contain special characters.

Design check example:

```java
String username = "a*b(c)\\d";
String filterExpr = "(&(objectClass=person)(uid={0}))";
Object[] filterArgs = new Object[] {username};

assertEquals("(&(objectClass=person)(uid={0}))", filterExpr);
assertEquals(username, filterArgs[0]);
```

This test only demonstrates **separation at the application layer**. It does not prove the provider escapes properly at runtime, so integration testing with an appropriate LDAP server is required.

### 20.3. Integration Tests with a Test Directory

Set up a directory fixture:

- A normal UID entry.
- An entry with special characters in UID if schema/server permits.
- A similar entry belonging to a different OU/tenant.
- One permitted group and one unauthorized group.

Then execute through the **same code path** as production using test credentials:

1. Verify exact match returns the proper entry.
2. Inputs with wildcards/parentheses do not broaden the search.
3. Multi-condition filters preserve server-created AND/OR structure.
4. Auth flow does not treat search results as password validation.
5. Group lookup does not use client-authored filters.
6. Service account cannot read prohibited OUs/attributes.
7. Timeouts, size limits, and referral handling behave reasonably.

Never run unauthorized injection tests against real organizational or third-party LDAP directories; use an authorized staging environment and sample data.

## 21. Common Misconceptions

### "Parameterized LDAP APIs work just like SQL prepared statements in every library"

Incorrect. JNDI supports `filterArgs`, Spring LDAP provides builders, and other libraries may only accept filter strings. You must know **which API actually escapes/binds values**, not just the method name.

### "Once a filter value is escaped, it can be concatenated anywhere"

Incorrect. RFC 4515 applies to **assertion values**, not attribute names, search bases, DNs, or full filter expressions. DNs require builders/RFC 4514.

### "Simply forbidding parentheses is enough"

Insufficient: wildcards, backslashes, NUL, and UTF-8/encoding differences all matter. More importantly, clients might still be able to choose invalid attributes/bases/scopes. Use binding and structural allowlists.

### "`MessageFormat` or `String.replace` is parameterization"

Incorrect. They perform text substitution and provide no LDAP filter grammar boundary. Use the `filterArgs` overload or proper filter builders/escaping.

### "A non-empty LDAP search result means login succeeded"

Incorrect. Searching identifies an entry, whereas authentication requires corresponding bind/verification and account status checks. Guard against null/empty credentials and identity ambiguity.

### "Escaping already solves access control"

Incorrect. A safe filter can still read out-of-tenant OUs if base/scope/service credentials are too broad. Authorization and least privilege are separate boundaries.

### "Data read from LDAP or a DB is trustworthy"

Incorrect. Attributes may be user- or externally controlled; when passed to HTML/SQL/shell/another LDAP filter, protect them per sink. Second-order injection can occur through caches or jobs.

### "All special characters must be stripped"

Incorrect. Names, emails, or IDs may validly include asterisks, parentheses, or Unicode per schema. **Encode/escape to preserve data meaning**, rejecting only values that genuinely violate the business contract.

## 22. Implementation Checklist

- [ ] Inventoried all places constructing LDAP filters, DNs, search bases, search scopes, and modify/add/delete operations.
- [ ] External data is never concatenated directly into filter strings.
- [ ] Uses JNDI `search(filterExpr, filterArgs, controls)`, filter builders, or RFC 4515 escaping on **values**.
- [ ] Does not use `String.replace`, `MessageFormat`, or character blacklists as a parameter-binding solution.
- [ ] Attributes, operators, and AND/OR/NOT structure are selected from server constants/allowlists.
- [ ] DNs/RDNs are built via `LdapName`/`Rdn` or RFC 4514 builders; filter escaping is never used instead of DN escaping.
- [ ] Base DN and search scope come from verified config/role/tenant, never free-form input.
- [ ] `SearchControls` (or equivalent) restricts attributes, count, time, referrals, and paging.
- [ ] Service account has minimal search/modify rights; uses TLS with certificate verification.
- [ ] Auth flow verifies bind/passwords separately without treating search hits as authenticated.
- [ ] Group membership, tenant, and role mapping are checked against dedicated policies.
- [ ] Explicit handling exists for null, empty, duplicate/multiple matches, invalid encoding, and LDAP server errors.
- [ ] If dynamic filters exist, uses a bounded DSL/AST capping depth, node count, and attribute types.
- [ ] Stored jobs/queues/configs also apply parameterization at the **execution point**.
- [ ] Unit tests check template/value separation; integration tests verify against a real provider/server.
- [ ] Tests cover `*`, `(`, `)`, `\`, NUL, Unicode, special DNs, and out-of-scope objects.
- [ ] Directory errors/stack traces/secrets are never exposed to clients; logs are safe and display outputs are encoded.

## 23. Case Study: Employee Lookup and Group Authorization

### Context

An internal API accepts a username to look up an LDAP entry and check whether the user belongs to an authorized employee group. The legacy system used:

```java
String filter =
    "(&(objectClass=person)(uid=" + username + "))";
ctx.search(
    "dc=example,dc=org",
    filter,
    controls
);
```

### Problems

- `username` goes directly into **filter syntax**.
- Search base is overly broad compared to needing only `ou=people`.
- The service account can read too many attributes.
- If code only checks "entry returned" to grant access, that is also an independent **authorization/authentication** flaw.

### Improved Design

1. Clarify the requirement: `username` is a **value**, not a filter expression.
2. Replace concatenation with `ctx.search(BASE, "(&(objectClass=person)(uid={0}))", new Object[]{username}, controls)`.
3. Select base `ou=people,dc=example,dc=org` from trusted config and set an appropriate scope.
4. Request only necessary attributes such as `uid` and `memberOf`, avoiding returning full entries unnecessarily.
5. Limit result counts; require **exactly one identity** if authentication logic depends on it.
6. Verify passwords via proper bind/identity provider flows rather than mere entry lookup.
7. Check group membership using server-constructed query structure and **trusted group sources**, never letting clients supply group filters.
8. Restrict service account privileges to required OUs and attributes; use authenticated connections.
9. Add tests for usernames with wildcard/parenthesis characters, users in other OUs, and searches matching multiple entries.
10. Monitor search error logs without printing passwords, raw secrets, or sensitive filters into responses.

**Case study conclusion:** parameterization fixes the **data/syntax** boundary, while search base/scope, group membership, and service credentials protect the **privilege boundary**.

## 24. Conclusion

**Parameterized LDAP APIs** prevent untrusted data from being interpreted by the LDAP parser as filter expressions. With JNDI, use **filter templates + filter arguments**; with libraries lacking equivalent binding, use **builders or RFC 4515 assertion-value escaping**. Never replace either approach with string concatenation or wrong-context escaping.

Alongside filters, distinguish **DNs/RDNs per RFC 4514**, keep attribute names/bases/scopes in application allowlists, limit results, and run under a least-privilege LDAP service account. In authentication and authorization flows, a search result **never automatically equals a successful login or granted access**.

The core principle across the injection-prevention module is: **keep data in the value position, let trusted application code decide query structure, and enforce authorization where actions actually occur.**
