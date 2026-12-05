# Searching for users with safe filters in Spring LDAP

When a user enters a username or email, the application often has to **locate the exact LDAP entry** for that person before verifying their password with a bind. This seemingly simple search step can cause authentication bugs and data exposure if the application concatenates user input directly into an **LDAP search filter** string.

For example, an HR application allows login using `uid`. Given input `lan`, the application wants to find the exact entry with `uid=lan`. But if the filter is built by string concatenation and a user enters `*`, the condition `(uid=*)` becomes an existence check ("has a `uid` attribute"), potentially returning **many accounts** instead of one specific user.

This lesson focuses on **building safe LDAP filters when searching for users in an Authentication flow using Spring LDAP**, along with choosing the search base, search scope, handling results, and connecting search to user bind. The examples apply to LDAP directories in general; attribute names and schemas must be adjusted to match your actual server.

## Learning Objectives

After this lesson, you will be able to:

- Understand LDAP filter structure and why string concatenation with untrusted input leads to **LDAP filter injection**.
- Distinguish **exact match**, wildcard search, and character escaping according to **RFC 4515**.
- Write user lookup queries using `LdapQueryBuilder` or `EqualsFilter` in Spring LDAP.
- Restrict the search area using base DN, scope, returned attributes, and service account permissions.
- Safely handle **not found**, **multiple matching entries**, and **directory service errors**.
- Understand why finding an entry is only an identification step and **not yet user authentication**.

## 1. What is an LDAP Search Filter?

An LDAP search command consists of these core parts:

| Component | Role | Example |
|---|---|---|
| **Base DN** | Root of the search area | `ou=people,dc=example,dc=org` |
| **Search scope** | Which levels in the directory tree are traversed | One level or entire subtree |
| **Filter** | Condition for an entry to be considered a match | `(&(objectClass=inetOrgPerson)(uid=lan))` |
| **Requested attributes** | Attributes to read from matching entries | `uid`, `cn` |
| **Bind identity** | LDAP identity executing the search | Service account granted read permissions |

An LDAP filter per RFC 4515 takes the form of parenthesized expressions:

~~~text
(uid=lan)
(mail=lan@example.org)
(&(objectClass=inetOrgPerson)(uid=lan))
(|(uid=lan)(mail=lan@example.org))
(!(accountStatus=disabled))
~~~

Common operators:

| Symbol | Meaning | Example |
|---|---|---|
| `=` | Matches according to LDAP schema matching rules | `(uid=lan)` |
| `*` | Wildcard in substring expressions or presence check | `(cn=Lan*)`, `(uid=*)` |
| `&` | AND: all sub-conditions must hold | `(&(objectClass=person)(uid=lan))` |
| \| | OR: at least one sub-condition must hold | `(&(objectClass=person)(\|(uid=lan)(mail=lan@example.org)))` |
| `!` | NOT: negates the condition | `(!(uid=lan))` |
| `>=`, `<=` | Ordering comparison if attribute supports a suitable matching rule | `(employeeNumber>=1000)` |

Here, **exact match** means matching attribute values according to the LDAP matching rule, which does not necessarily mean byte-for-byte or case-sensitive comparison. For example, `uid` in a schema may use case-insensitive matching. The application must understand the directory's matching rules instead of assuming two usernames differing only in case are independent accounts.

## 2. Risks of Building Filters via String Concatenation

### 2.1. Unsafe Example

The following code **must not be used** when `username` receives data from a request:

~~~java
// UNSAFE: username comes from user input.
String filter = "(&(objectClass=inetOrgPerson)(uid="
        + username + "))";

List<String> results = ldapTemplate.search(
        "ou=people",
        filter,
        (AttributesMapper<String>) attrs ->
                attrs.get("uid").get().toString()
);
~~~

With `username = "lan"`, the generated filter is:

~~~text
(&(objectClass=inetOrgPerson)(uid=lan))
~~~

But with `username = "*"`, the generated filter is:

~~~text
(&(objectClass=inetOrgPerson)(uid=*))
~~~

The condition `uid=*` means the `uid` attribute **exists**, not that `uid` literally equals an asterisk. A query intended to locate one user has been broadened into finding every entry carrying `uid` and matching `objectClass`. This is a clear example of allowing input data to alter filter syntax semantics.

An attacker can also try parentheses, backslashes, and logical structures to distort the search condition or trigger parser errors. The impact depends on how the filter is built, the permissions of the account running the search, the search scope, and how the application handles results.

### 2.2. Consequences in the Login Flow

Incidents can manifest in several ways:

- Locating an account **different from the requested identity** because the search condition was broadened.
- Returning multiple entries, after which the application picks the first element without a uniqueness criterion.
- Exposing a list of accounts or unnecessary attributes if the application returns search results in an API response.
- Increasing load on the LDAP server due to overly broad filters.
- Causing faulty error handling: treating "at least one entry found" as a successful login even though **the password was never verified with a user bind**.

**Rule:** User-provided data should only serve as the **value** of a search condition. Never let input dictate filter structure, attribute names, operators, search base, or search scope, unless those choices are mapped through an explicit allowlist in the application layer.

## 3. Escaping LDAP Filters Properly per RFC 4515

Inside a filter value, certain characters carry special syntactic meaning. Per RFC 4515, they must be encoded using `\` followed by two hex digits when used as **literal data**:

| Literal character | Escape code in LDAP filter | Why escape? |
|---|---|---|
| `*` | `\2a` | Prevents becoming a wildcard / presence check |
| `(` | `\28` | Prevents altering condition grouping syntax |
| `)` | `\29` | Prevents unexpectedly closing condition groups |
| `\` | `\5c` | Prevents starting another escape sequence |
| NUL (byte `0x00`) | `\00` | Prevents sending raw NUL in filters |

Example of a user with literal username `lan*`:

~~~text
User input:        lan*
Unescaped filter:  (uid=lan*)
Escaped filter:    (uid=lan\2a)
~~~

The two filters **have completely different meanings**: `(uid=lan*)` searches for values starting with `lan`, whereas `(uid=lan\2a)` searches for a literal containing `*` according to the attribute's matching rule.

> **Note on encoding:** RFC 4515 specifies UTF-8 representation for LDAP filter strings and hex-byte escape syntax. Invalid UTF-8 byte sequences must be handled/escaped according to the standard. For regular Java applications, use Spring LDAP's filter-building library rather than writing custom character replacement or UTF-8 handling functions.

### Filter Escaping Differs from DN Escaping

Suppose the input is `lan,admin`:

- When searching for a user with `(uid=...)`, the value must be handled in a **filter context**, where `*` and parentheses are special.
- When building a DN like `uid=<username>,ou=people,dc=example,dc=org`, the RDN value must be escaped according to **DN rules** (RFC 4514), where commas, plus signs, and certain leading/trailing characters have special meaning.

Never take a filter-escaped string and concatenate it into a DN, and never use a DN-escaped string in place of a filter. In Spring LDAP, use `LdapQueryBuilder` / `EqualsFilter` for filters and `LdapNameBuilder` or the `javax.naming.ldap.Rdn` API for DNs.

## 4. Searching for Users Safely with `LdapQueryBuilder`

`LdapQueryBuilder` lets the application describe search conditions through an API instead of manual string concatenation. `where("uid").is(username)` creates an equality condition with a literal value and performs appropriate escaping, so user-supplied `*` does not become a wildcard.

### 4.1. Connection Configuration

Assume a Spring Boot application with Spring LDAP configured and a test server with this tree:

~~~text
dc=example,dc=org
└── ou=people
    ├── uid=lan
    └── uid=minh
~~~

Example `application.yml`:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=svc-reader,ou=system,dc=example,dc=org
    password: ${LDAP_READER_PASSWORD}
~~~

Here, `username` and `password` belong to the **service account** with the necessary directory read permissions. The password must come from environment variables or a secret manager; the LDAP address is illustrative, not a public server for testing. With LDAPS, the backend must trust the LDAP server's TLS certificate and verify the hostname properly.

### 4.2. Reusable Java Example

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

@Service
public class LdapUserDirectory {

    private final LdapTemplate ldapTemplate;

    public LdapUserDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // Exact match by uid, without building a wildcard from input.
    public List<String> findMatchingUids(String username) {
        if (!validUsername(username)) {
            return List.of();
        }

        return ldapTemplate.search(
                userQuery(username),
                (AttributesMapper<String>) attrs ->
                        attrs.get("uid").get().toString()
        );
    }

    // Only bind verifies the user's password.
    public boolean authenticate(String username, String password) {
        if (!validUsername(username)
                || password == null || password.isEmpty()) {
            return false;
        }

        return ldapTemplate.authenticate(
                userQuery(username), password
        );
    }

    private LdapQuery userQuery(String username) {
        return LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(username);
    }

    private boolean validUsername(String username) {
        return username != null
                && !username.isBlank()
                && username.length() <= 128;
    }
}
~~~

**Key points in the example:**

1. `userQuery(username)` defines a **search base** of `ou=people` relative to `spring.ldap.base`, meaning it searches under `ou=people,dc=example,dc=org`. Never accept a base DN from a request.
2. `SearchScope.SUBTREE` allows searching across the entire subtree below this area. If accounts always reside directly under `ou=people`, consider `SearchScope.ONELEVEL` to tighten the scope.
3. `where("objectClass").is("inetOrgPerson")` specifies the entry type to search. This is an illustrative choice; Active Directory or custom schemas may require a different attribute/`objectClass`.
4. `and("uid").is(username)` matches `uid` against the username **value**; special characters are handled in the filter-building layer.
5. `ldapTemplate.search(...)` only performs a lookup and reads `uid` from matching entries. The result is a list, **not proof of authentication**.
6. `ldapTemplate.authenticate(...)` looks up the identity using the query and then uses the password to execute an authentication bind. Empty passwords must be rejected before this step; never read `userPassword` to compare manually.
7. The `128`-character limit is only an **illustrative policy** to block abnormal input, not a limit imposed by the LDAP protocol. The application must define practical length and username normalization rules.

This code focuses on constructing filters properly. For production deployment, ensure `uid` is **unique within the search scope**, control access permissions, handle errors, and define rules for when multiple matching entries exist. Never rely on search result ordering to pick an arbitrary identity.

### 4.3. Alternative Using `EqualsFilter` / `AndFilter`

When using the `LdapTemplate.search(base, filter, mapper)` API that takes a string filter, you can still build safe filters using Spring LDAP's `Filter` classes:

~~~java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

AndFilter filter = new AndFilter();
filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
filter.and(new EqualsFilter("uid", username));

String safeFilter = filter.encode();

List<String> users = ldapTemplate.search(
        "ou=people",
        safeFilter,
        (AttributesMapper<String>) attrs ->
                attrs.get("uid").get().toString()
);
~~~

Here, `EqualsFilter` takes an **attribute value** and encodes it as an equality match value. `AndFilter` builds a valid AND structure without requiring manual parenthesis concatenation. Before executing, apply the same `username` validation check as in the earlier example.

**Do not confuse:** If the goal is prefix lookup, substring/wildcard filters designed for search features may be used. However, **a login form** needs to match a specific identifier, so use an equality condition (`is` / `EqualsFilter`) rather than a `like` condition with user-derived wildcards.

## 5. Safe Searching Also Depends on Scope and Data

Filter escaping only prevents input data from altering **filter syntax**. A query can still be unsafe from a business perspective if it searches too broadly or handles results improperly.

### 5.1. Search Base, Scope, and Access Permissions

Suppose the directory has:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── ou=contractors
│       └── uid=ngoc
└── ou=system
    └── cn=svc-reader
~~~

With base `ou=people,dc=example,dc=org`:

| Scope | Searches where? | Scenario |
|---|---|---|
| `OBJECT` / base | Only at the base entry | Checking attributes of an already known entry |
| `ONELEVEL` | Direct child entries | Users reside strictly directly under `ou=people` |
| `SUBTREE` | Base entry and all descendant levels | Users reside across multiple child OUs |

Constant names depend on the API; the Spring LDAP example uses `SearchScope.SUBTREE`.

Choosing a broader base/scope than needed can slow down searches, accidentally match entries from unrelated OUs, or read data outside the intended boundary. Choosing too narrow a scope prevents legitimate users from being found. Therefore, align the search scope with your **account management model** and directory ACLs.

The service account used for searching should only be granted read access to **the OUs and attributes truly required**. In an identity lookup API, usually only the identifier, DN, and a few public attributes need to be returned; never fetch entire entries and send them straight to the browser. Returned attribute selection can be configured through query/search controls depending on how `LdapTemplate` is invoked.

### 5.2. Identity Must Be Unique

When looking up a user by `uid` or email, the application must distinguish three cases:

| Matching entries | Meaning | Handling |
|---|---|---|
| `0` | Identity not found in the valid scope | Authentication failure; neutral external response |
| `1` | Exactly one candidate entry found | Allowed to proceed to the **user bind** step |
| `>1` | Ambiguous identity or overly broad search scope | Reject, log configuration/data error, do not pick the first entry |

For example, if an organization allows two OUs to each contain `uid=lan`, a `SUBTREE` query over both OUs can return two entries. This still happens even when the filter is escaped **completely correctly**. You must enforce uniqueness at the directory level or introduce a reliable identity context (such as a login domain), rather than relying on `results.get(0)`.

If you check result counts during search and then bind in a separate request, keep in mind that data can change between the two operations. A safer approach is ensuring uniqueness through directory management policies and having the authentication flow handle ambiguity using a **fail closed** rule.

### 5.3. Choosing Attributes Appropriate to the Schema

| Directory model | Common login attributes | Notes |
|---|---|---|
| OpenLDAP with `inetOrgPerson` | `uid`, sometimes `mail` | Do not assume `mail` is unique unless schema enforces it |
| Active Directory | `sAMAccountName`, `userPrincipalName` | `sAMAccountName` is domain-scoped; searching multiple domains requires clear identification |
| Custom-schema LDAP | Employee ID or specially managed attribute | Must confirm matching rule, uniqueness, search permissions, and mutability |

**Fixed attribute names** must be chosen by the application. If a form allows searching by "username or email," map the UI option to an attribute name from an allowlist; never pass an attribute name entered directly by the user into the query builder.

## 6. Connecting the Search Step to LDAP Bind Authentication

In Spring LDAP, user lookup is typically the **first stage** of the login flow:

~~~mermaid
sequenceDiagram
    actor User as User
    participant App as Spring Backend
    participant LDAP as LDAP server
    User->>App: Username + password over HTTPS
    App->>App: Validate input / build safe filter
    App->>LDAP: Service bind and search by uid equality
    LDAP-->>App: 0, 1, or multiple entries / LDAP error
    alt Exactly one valid entry
        App->>LDAP: User bind with DN + password
        LDAP-->>App: Success or failure
        App->>App: Apply authorization/session policies
        App-->>User: Login result
    else No entry or ambiguous identity
        App-->>User: Login failed
    else Connection, TLS, or ACL error
        App-->>User: Appropriate service error message
    end
~~~

When applying `LdapTemplate.authenticate(userQuery, password)`, Spring LDAP handles the search-then-bind sequence for the supplied query. Integrating with `Spring Security`, issuing sessions/JWTs, looking up groups, and deciding access permissions remain the responsibility of the application security layer; they **do not happen automatically** just because `search(...)` returned an entry.

Practical rules:

- **Do not use search as authentication:** `findMatchingUids("lan")` returning `lan` only proves an entry matches the filter and read permissions; the person logging in has not yet proved they possess the password.
- **Do not bind as the service account and treat the user as logged in:** the service account only supports lookup.
- **Do not accept raw filters sent from the client:** accept values like username/email and construct the filter on the backend.
- **Do not use anonymous bind or empty passwords as proof of authentication:** explicitly guard against anonymous/unauthenticated simple bind variants.
- **Do not grant application privileges before checking groups/roles:** binding authenticates identity; authorization is the next step.

## 7. Distinguishing Input Errors, Authentication Errors, and Infrastructure Errors

| Situation | Severity/Error Source | Handling Approach |
|---|---|---|
| `username` empty, too long, or violates policy | Invalid request data | Reject before calling LDAP |
| Username contains `*`, `(`, or `\` | Input characters needing escaping | Use safe equality filter; do not automatically assume an attack |
| No entry found | Identity does not exist in search scope | Return generic login error, do not disclose account existence |
| Wrong password | User bind failed | Return generic login error; do not log password |
| Multiple entries found | Uniqueness violation / search scope misconfiguration | Reject safely, alert operations |
| LDAP server unresponsive | Timeout or network disruption | Monitor service error, do not treat as wrong password by default |
| Invalid TLS/certificate | Cannot establish trusted channel | Abort connection and fix certificate/truststore |
| Service account denied search | Wrong ACL or bind configuration | Investigate config/permissions, do not switch to an admin account "just to make it work" |
| Search returns too many entries | Filter/scope too broad or misconfigured limits | Narrow scope, set limits/optimize indexes, fix app logic |

In external APIs, avoid responses like "this username exists" or "username does not exist" in ways that enable account enumeration. In internal logs, distinguish **search 0 results**, **bind invalid credentials**, **duplicate identity**, and **server unavailable** using event codes and correlation IDs, while avoiding logging passwords or unnecessary sensitive identity details.

## 8. Testing Safe Filters

### 8.1. Test Dataset

Create a test-environment LDAP directory containing:

- `uid=lan,ou=people,dc=example,dc=org`: valid account.
- `uid=minh,ou=people,dc=example,dc=org`: another valid account.
- An entry under an OU outside the search scope to verify the base DN.
- Depending on the scenario, two entries in different OUs sharing the same `uid` to verify ambiguous-result handling.

Do not test injection payloads against a real production directory without a controlled environment and test data.

### 8.2. Cases to Test

| Input / Condition | Expected Behavior |
|---|---|
| `username="lan"` | Finds only the `uid=lan` entry according to configured matching rules |
| `username="*"` | Asterisk treated as literal; does not become `(uid=*)` |
| `username="lan*"` | Does not create a substring search `(uid=lan*)` |
| `username="lan)(uid=*"` | Does not alter filter structure or break the parser |
| `username` containing `\` or valid Unicode characters | Escaped/encoded properly by library and schema |
| `username=null`, empty string, whitespace-only | Rejected or returns empty before calling LDAP |
| Valid username, wrong password | Search may find the entry, but authentication fails |
| Two entries share `uid` within search scope | Does not arbitrarily pick the first entry |
| Entry outside base DN | Excluded from results |
| Service account has read permission only on user OU | Search works within permitted subtree, cannot query forbidden subtrees |
| Invalid TLS or connection timeout | Returns safe infrastructure error, does not downgrade to unencrypted connection |

In integration tests, use a mock/embedded directory server supporting real queries and binds to verify end-to-end behavior. In unit tests, you can check the **encoded filter representation** of `EqualsFilter`—for instance, input `lan*` must keep the asterisk as literal data rather than a wildcard. Verifying behavior and filter semantics is more resilient than depending on uppercase/lowercase formatting of hex escapes.

### 8.3. Pre-Deployment Checklist

1. Filters are built with `LdapQueryBuilder` or escaping `Filter` objects; no direct string concatenation with request data exists.
2. Base DN, scope, entry type, and attribute names are fixed in configuration or mapped from an allowlist.
3. Identifying attributes have clear uniqueness rules; logins never proceed by picking the first entry when multiple match.
4. The service account has only the required read privileges; LDAP connections use LDAPS or StartTLS with verified certificates.
5. Search is never used in place of user bind; empty passwords are rejected.
6. Appropriate query limits are set: timeouts, size limits, paging for list views; favor equality filters and directory indexes for login lookups.
7. Responses and logs do not leak passwords, full LDAP filters containing sensitive data, or unnecessary account existence hints.

## 9. Self-Check Questions

1. Why doesn't `(uid=*)` mean searching for an account named as a single asterisk?
2. Why is `where("uid").is(username)` safer than concatenating `"(uid=" + username + ")"`?
3. If a properly escaped query returns two DNs with the same `uid`, where does the problem lie?
4. Why can't DN escaping rules be used as a substitute for filter escaping?
5. After a search finds exactly one entry, what must the application do before treating the user as logged in?
6. If a search fails with a timeout error, should the application treat it as a wrong password?

**Answer hints:** (1) `*` is a wildcard/presence operator in filters; (2) the query builder treats `username` as a literal value and escapes syntax characters; (3) uniqueness enforcement or data scope; (4) DNs and filters follow two different grammars; (5) perform user bind with the password and then apply application policies; (6) no, that is an infrastructure error that must be handled and monitored separately.

## Conclusion

Searching for users with safe filters is a foundational step in LDAP bind authentication with Spring LDAP. Construct filters with fixed structure using `LdapQueryBuilder` or `EqualsFilter`, let the library escape values per RFC 4515, constrain the base DN/scope properly, and never assume search results are automatically unique. **Finding the right entry does not replace bind authentication**; only after identity is verified with a password and authorization policies are satisfied should the application grant access.
