# What Is LDAP Injection? Causes, Impact, and Prevention

## 1. Overview

**LDAP injection** is an injection vulnerability that occurs when an application inserts untrusted data into **LDAP query syntax or object names** without preserving the boundary between *data values* and *control expressions*. An attacker can cause the application to look up the wrong object, alter the meaning of a filter, return more records than intended, or operate on an unintended directory object.

LDAP stands for **Lightweight Directory Access Protocol**, a protocol commonly used to access directory services such as user lists, groups, organizational units, account attributes, and administrative entities. Many enterprise applications use LDAP or LDAP-enabled products for account lookup, group search, profile synchronization, and participation in the login workflow.

In the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module, the overarching theme is **preventing external data from being interpreted as commands, queries, or executable syntax**. Principles such as type validation, keeping query structure server-controlled, using safe APIs, context-appropriate escaping, and authorization checks apply across SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection. Specifically, this lesson on **what LDAP injection is** focuses on LDAP filter syntax, DN/RDN names, data flow paths, and common mistakes in directory search and authentication.

For example, suppose a service receives a username and wants to find a single user with `uid=alice`:

~~~text
Expected input:
  alice

Expected LDAP filter:
  (&(objectClass=person)(uid=alice))
~~~

If the developer concatenates the raw string from the request directly into the filter, the sender can influence how the LDAP server **parses the filter**, especially if the input contains characters that carry special meaning in the filter language. For instance, the `*` character in a filter acts as a wildcard or presence filter depending on its position; therefore, `(uid=*)` does not have the same meaning as searching for a user whose `uid` value is the literal `*` character.

**Two claims must be distinguished:**

- Allowing a user-controlled string to alter a filter simply because it is concatenated into the query text is a **design vulnerability**.
- Whether that vulnerability actually allows authentication bypass or unauthorized data access depends on the **filter structure, service account privileges, how the application handles results, and independent controls**.

### Learning Objectives

1. Understand LDAP, entries, attributes, DN, RDN, search base, scope, and filters.
2. Explain why concatenating input into a filter or DN can create LDAP injection.
3. Distinguish **escaping values in an LDAP search filter** from **escaping DN components**.
4. Use appropriate libraries/APIs instead of manually assembling LDAP syntax.
5. Know how to enforce authorization, handle results, and design login flows without confusing LDAP lookup with identity authentication.
6. Build a test matrix for special characters, tenant permissions, Unicode, parsers, and cases where stored data is reused.

## 2. Essential LDAP Concepts

An LDAP directory typically stores data in a tree structure. Each object is an **entry**, identified by a **Distinguished Name (DN)** and containing a set of **attributes**.

Example of an illustrative entry:

~~~ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
~~~

| Term | Meaning | Security Relevance |
| --- | --- | --- |
| **Entry** | An object in the directory | Must verify that the returned entry matches the expected account/resource |
| **Attribute** | A data field such as `uid`, `mail`, `member` | Do not let clients arbitrarily choose attribute names or query structure |
| **DN** | The full distinguished name of an entry | Has its own syntax; **do not use filter escaping** to construct a DN |
| **RDN** | A component of a DN, e.g. `uid=alice` | RDN values must be escaped/composed according to DN rules |
| **Search base** | The root DN of the search area | Must be chosen by the server and restricted by permissions |
| **Search scope** | Search within the base, one level, or subtree | An overly broad scope can expose more entries than intended |
| **Filter** | An expression determining which entries match | Untrusted data must remain in the role of an **assertion value** |
| **Bind** | The operation establishing identity for an LDAP connection | Finding an entry does not mean the user is logged in |
| **ACL** | Read/write permissions on entries and attributes | A layer limiting impact even if a filter is manipulated |

An LDAP search operation typically has at least three key components:

~~~text
search_base:  ou=people,dc=example,dc=org
search_scope: SUBTREE
search_filter: (&(objectClass=person)(uid=alice))
~~~

Results also depend on connection privileges, directory schema matching rules, how the server handles aliases/referrals, and configured resource limits.

### 2.1. LDAP Filters Differ from SQL and from DNs

An LDAP filter is not SQL. It has its own grammar, typically written in *prefix notation*:

~~~text
(uid=alice)                                      Equality
(uid=*)                                          Presence: has the uid attribute
(cn=Ali*)                                        Substring: starts with "Ali"
(&(objectClass=person)(uid=alice))               AND
(|(uid=alice)(mail=alice@example.org))           OR
(!(accountStatus=disabled))                      NOT
~~~

These examples only illustrate syntax; actual **attributes and matching rules** depend on the schema and LDAP server. Not every attribute supports the same comparison operators or matching rules.

At the same time, a DN such as `uid=alice,ou=people,dc=example,dc=org` is not a filter expression. Commas, plus signs, equals signs, or spaces can carry meaning in LDAP name representation. **These two contexts use two different sets of escaping rules**.

## 3. Where Does LDAP Injection Occur?

Untrusted data sources can include:

- Login forms, employee self-lookup, or account recovery.
- APIs taking email, employee ID, department, or group name from an HTTP query.
- Webhooks, CSV files, event queues, or synchronized data from an HR system.
- Values already stored in a database and then reused to build another LDAP query.
- Outputs from an AI assistant or search tool if passed into an LDAP client.

The dangerous point lies at the **boundary from data to LDAP syntax**:

~~~mermaid
flowchart TD
    A["Untrusted input<br/>HTTP, file, webhook, AI"] --> B["Parse and type-check"]
    B --> C{"How is the LDAP query built?"}
    C --> D["Concatenate raw input into<br/>filter or DN text"]
    C --> E["Context-specific escape/bind<br/>+ server-controlled structure"]
    D --> F["LDAP parser<br/>may alter filter/DN meaning"]
    E --> G["LDAP parser<br/>value remains data"]
    F --> H["Directory search/bind/modify"]
    G --> H
    I["ACL, search base, scope,<br/>least privilege"] -. "limits scope" .-> H
~~~

Example of a dangerous operation in Python:

~~~python
# ANTI-PATTERN example; do not use for external input.
username = request_data["username"]

search_filter = "(&(objectClass=person)(uid=" + username + "))"
connection.search(
    search_base="ou=people,dc=example,dc=org",
    search_filter=search_filter,
)
~~~

The `username` string is placed directly into the **LDAP filter grammar**. If the user sends a value containing special characters, the application may match the wrong object type or produce an expression that no longer corresponds to a literal string lookup.

Several outcomes may occur:

1. The query suffers a syntax error, potentially causing business-level denial of service or leaking information through error messages.
2. The filter may return **more entries** than intended.
3. If the application "takes the first record" and treats it as the authenticated account, incorrect results can lead to **identity confusion**.
4. If the query is used for groups/permissions, the application may assign the wrong membership or make incorrect access control decisions.
5. If an update operation uses a user-controlled DN, it may affect the **wrong entry**.

Not every special input produces a valid filter. Evaluate the **actual data path and parser**, rather than inferring impact from a single character alone.

## 4. Why Do Special Characters in Filters Matter?

LDAP search filter syntax is specified in **RFC 4515**. When a string is used as a **comparison value** in a filter, certain characters have syntactic roles and must be escaped.

| Original Character in Value | Escaped Form in LDAP Filter | Explanation |
| --- | --- | --- |
| `*` | `\2a` | Prevents the asterisk from being interpreted as a wildcard/presence |
| `(` | `\28` | Prevents the opening parenthesis from being interpreted as filter structure |
| `)` | `\29` | Prevents the closing parenthesis from ending a filter structure |
| `\` | `\5c` | Prevents the backslash from triggering an unintended escape sequence |
| NUL (byte `0x00`) | `\00` | Encodes the NUL byte according to assertion value syntax |

The sequences `\2a`, `\28`, `\29`, `\5c`, and `\00` are **LDAP filter escape sequences**, not HTML entities, URL encoding, or SQL escapes.

Example of searching for a user with a `*` character in the `uid` value:

~~~text
Input to be treated as a literal value:
  team*

Unsafe if concatenated directly:
  (uid=team*)

After escaping the filter value:
  (uid=team\2a)
~~~

- `(uid=team*)` is a substring filter in LDAP syntax.
- `(uid=team\2a)` represents a **literal asterisk character** in the assertion value, not a wildcard.

**Representation note:** RFC 4515 uses octet/UTF-8 escaping when necessary. For Unicode, do not invent character escaping via regex or character-by-character manipulation under ASCII assumptions. Use an LDAP library that supports Unicode strings and version-appropriate filter escaping.

### 4.1. Why "Blocking Asterisks" Is Not Enough

A denylist that only forbids `*` does not address other special characters and does not solve flaws in **DN construction**, **search scope**, or **authorization**. It can also mistakenly block valid data if an attribute allows that character.

The right approach is:

- Validate the **business contract**: which characters does the username field allow, what length is permitted, and must the attribute be unique?
- Encode/escape the value **for the LDAP filter context** when building the query.
- Never use raw input to determine the overall filter expression.
- Restrict the search base, scope, returned attributes, and privileges of the LDAP service account.

### 4.2. Never Decode After Escaping

Suppose the API layer URL-decodes input, the application layer validates it, and then a helper decodes or applies a different Unicode normalization **after the escaping step**. The value reaching the LDAP sink may differ from the value that was checked.

Define a clear pipeline: **transport parsing → validate/normalize per contract → build context-correct LDAP filter value → invoke LDAP API**. Once escaped, do not treat the escaped string as a "raw user value" to transform further and concatenate into another filter.

## 5. Distinguishing LDAP Filter Escaping from DN Escaping

This is one of the most error-prone areas. There are two separate concerns:

1. **LDAP search filter:** interprets expressions such as `(&(objectClass=person)(uid=...))`. Values inside a filter must use **RFC 4515** escaping.
2. **DN/RDN:** interprets object names such as `cn=Alice,ou=people,dc=example,dc=org`. RDN values must use **RFC 4514** escaping/quoting or the library's DN construction API.

Example of a display name containing a comma:

~~~text
Value to store as RDN:
  Smith, Alice

RDN constructed according to DN rules:
  cn=Smith\, Alice

DN:
  cn=Smith\, Alice,ou=people,dc=example,dc=org
~~~

The comma in `Smith\, Alice` is **part of the `cn` value**, not a delimiter between two RDNs. If an application concatenates `"cn=" + user_input + ",ou=people,..."` without using a DN-aware API, a name containing a comma or other special characters can alter how the name is parsed.

DN rules cover cases such as commas, plus signs, quotes, backslashes, `<`, `>`, semicolons, equals signs in various contexts, and how leading/trailing spaces or `#` in special positions are represented. You should not apply a **filter-escaping function** to a DN and assume it is safe.

| If data goes into... | Use | Do not use |
| --- | --- | --- |
| `(uid=VALUE)` | LDAP **filter assertion-value escaping** or filter parameter API | Raw interpolation, URL encoding, HTML escaping |
| `cn=VALUE,ou=...` | **DN/RDN escaping** or DN builder | Filter escaping instead of DN escaping |
| Attribute name | Fixed attribute name or allowlist | Arbitrary input escaped as if it were a value |
| Search base | Fixed/controlled DN; context-appropriate DN builder | Raw `baseDn` from the request |
| Search scope | Server-determined enum | Letting clients choose unrestricted subtree/global search |
| Group membership | Verified DN and server-side membership check | Trusting a client-supplied `memberOf` string |

**There is no universal `escapeLDAP()` function for all contexts.** Function names and library contracts matter.

## 6. Defensive Example with Python ldap3

The `ldap3` library provides `escape_filter_chars` for values placed into a search filter. Below is an example of an **account lookup**, not a complete login function.

~~~python
from ldap3 import SUBTREE
from ldap3.utils.conv import escape_filter_chars

PEOPLE_BASE = "ou=people,dc=example,dc=org"

def find_user_by_uid(connection, raw_uid: object):
    # Application contract: accept only a single uid string.
    if type(raw_uid) is not str:
        raise ValueError("uid must be a string")
    if not 1 <= len(raw_uid) <= 64:
        raise ValueError("uid length out of range")
    if "\x00" in raw_uid:
        raise ValueError("NUL not allowed")

    escaped_uid = escape_filter_chars(raw_uid)

    # Only the assertion value is dynamic; filter structure is literal.
    search_filter = (
        "(&(objectClass=inetOrgPerson)(uid="
        + escaped_uid
        + "))"
    )

    connection.search(
        search_base=PEOPLE_BASE,
        search_filter=search_filter,
        search_scope=SUBTREE,
        attributes=["uid", "mail"],
        size_limit=2,
    )

    # Handle connection and search result errors as needed.
    entries = list(connection.entries)
    if len(entries) == 0:
        return None
    if len(entries) != 1:
        raise ValueError("Ambiguous uid")
    return entries[0]
~~~

Defensive points in this code:

- `raw_uid` is type-checked and length-bounded; for example, NUL is disallowed.
- `escape_filter_chars` keeps special characters as **values** rather than filter syntax.
- `objectClass`, `uid`, the `AND` structure, search base, and scope do not come from the client.
- Only required attributes are requested.
- Two or more returned entries are not treated as equivalent to a single user.
- Limiting the number of returned entries helps control cardinality, though real environments still require time limits, paging, and ACLs.

**Limitation:** `size_limit=2` in this example is a request sent to the LDAP server, not a substitute for system-wide load controls. Do not rely on a server-enforced limit to infer that all search results were returned completely. Server statuses such as `sizeLimitExceeded`, timeouts, referrals, or connection errors must be handled **distinctly from "not found"**. For searches requiring a single entry, proper result/metadata inspection is needed instead of silently accepting the first record.

### 6.1. Why Not Just Use an Alphanumeric Regex?

A schema might restrict `uid` to letters, digits, and hyphens; in that case, an allowlist is useful as an **input policy**. However:

- It does not mean the value has been "escaped for LDAP."
- Other systems may support Unicode characters or different identifiers.
- A field such as `displayName` or `mail` requires a broader character set.
- When code is reused with another field, concatenating into a filter without escaping still introduces a vulnerability.

**Validation and context-specific escaping are two complementary layers**, not substitutes for each other.

## 7. Safe Example with Java JNDI: Filter Arguments

JNDI provides an overload of `DirContext.search` that accepts a **filter expression with placeholders** and an **array of values**. With an LDAP provider that properly supports this contract, the API performs the necessary processing/escaping for filter arguments instead of manual raw string concatenation.

~~~java
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public final class UserLookup {
    public static SearchResult findOne(
            DirContext context, String uid) throws NamingException {

        if (uid == null || uid.isEmpty() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[]{"uid", "mail"});
        controls.setCountLimit(2);
        controls.setTimeLimit(3000);

        // Fixed filter structure; {0} represents the assertion value.
        String filter = "(&(objectClass=inetOrgPerson)(uid={0}))";

        NamingEnumeration<SearchResult> results =
            context.search(
                "ou=people,dc=example,dc=org",
                filter,
                new Object[]{uid},
                controls
            );

        try {
            if (!results.hasMore()) {
                return null;
            }
            SearchResult first = results.next();
            if (results.hasMore()) {
                throw new IllegalStateException("Ambiguous uid");
            }
            return first;
        } finally {
            results.close();
        }
    }
}
~~~

This function only illustrates **lookup**. Production implementations must handle size/time limit errors, referrals, unique-identity mapping, and connection resource cleanup; do not treat a `SearchResult` as proof that the sender has authenticated.

### 7.1. The Right API Matters More Than the Word "Prepared"

Some SDKs provide filter builder APIs, parameter binding, or object search criteria; others only accept a filter string. Always read the version-specific documentation:

1. Are placeholders used for **values** or for substituting an entire expression?
2. Does the API escape special characters according to **RFC 4515**?
3. Does it accept `String`, `byte[]`, or an attribute object type?
4. Do search base and DN use a separate parser?
5. Is there any code path still concatenating raw filters in another helper or library?

Do not assume SQL prepared statements translate directly to LDAP. **Filter grammar, DN grammar, and execution APIs are different**.

## 8. Building DNs/RDNs via API Instead of Text Concatenation

When constructing a DN for a new entry, use a **DN-aware API**. For example, with Java JNDI, you can escape RDN values:

~~~java
import javax.naming.ldap.Rdn;

// Illustrates constructing an entry name under a fixed base DN.
String userProvidedCn = "Smith, Alice";
String escapedCn = Rdn.escapeValue(userProvidedCn);

String dn = "cn=" + escapedCn
          + ",ou=people,dc=example,dc=org";
~~~

`Rdn.escapeValue` handles values in the RDN context, not the filter context. For more complex operations, use `LdapName`/`Rdn` to parse/compose names and avoid component ordering bugs or double-escaped components.

When performing **modify/delete/rename**, the application must also:

- Identify the target entry via a server-verified ID/DN within the right base/tenant.
- Check operation permissions by user, group, and tenant, rather than relying solely on syntactic validity of the DN.
- Never allow clients to arbitrarily specify sensitive attributes, object classes, or directory regions.
- Validate conflicts and invariants when changing an RDN, moving an OU, or editing membership.
- Use a connection with minimal write privileges rather than a full-privilege service account.

**Escaping prevents input from breaking name syntax; authorization prevents acting on unauthorized objects.** Both are required.

## 9. LDAP Injection in Authentication Flows

LDAP is often used as a component in login, but three steps must be distinguished:

- **User lookup:** finding the entry or DN corresponding to a user identifier.
- **Authentication/bind:** the LDAP server verifies credentials according to the configured mechanism.
- **Authorization:** the application decides what the account is allowed to do, based on verified groups/roles/tenants.

A **critical design flaw** is finding any matching entry and treating it as a successful login, or putting user ID/password into a filter and treating a returned record as password verification.

### 9.1. Recommended Conceptual Flow

~~~mermaid
flowchart TD
    A["Receive username + password"] --> B["Check types, bounds,<br/>and non-empty password"]
    B --> C["Low-privilege service connection<br/>lookup with escaped/bound filter"]
    C --> D{"Exactly one identity?"}
    D -->|No| E["Reject per policy<br/>without leaking account existence"]
    D -->|Yes| F["Obtain exact discovered DN"]
    F --> G["Perform LDAP bind/authentication<br/>over TLS with credentials"]
    G --> H{"Bind succeeded?"}
    H -->|No| E
    H -->|Yes| I["Map to internal user ID<br/>and check status/permissions"]
    I --> J["Create session per policy"]
~~~

This is a conceptual diagram, not a universal flow for every directory. Some products support SASL, Kerberos, OIDC, or identity federation architectures; use organization-approved authentication mechanisms and appropriate libraries.

### 9.2. Mistakes to Avoid

1. **Constructing a DN directly from username** without DN escaping and scope verification.
2. **Concatenating username/password into an LDAP search filter** as if a filter were where passwords are verified.
3. **Accepting anonymous bind or empty password** as proof of login. Depending on server configuration, binding with empty credentials may have a semantics other than account authentication; reject empty passwords per contract and verify genuine bind results.
4. **Picking the first entry** when multiple results are returned, instead of enforcing a unique identity.
5. **Allowing fallback** from a failed bind to a broader search or legacy privilege.
6. **Letting clients self-declare groups/roles**, instead of verifying membership through the directory and application policy.
7. **Sending credentials over an unprotected connection** or writing passwords/secrets to logs.
8. **Lacking rate limiting**, leaving the service open to brute force, enumeration, or overload.

### 9.3. Error Handling to Avoid Enumeration

"User does not exist" and "wrong password" errors can unintentionally provide enumeration signals via responses or processing timing. Applications should use appropriate error messages, rate limiting, monitoring, and a deliberate response policy. However, do not mask infrastructure errors like timeouts as if they were permanent login failures; internal logs must retain sufficient error codes/traces for operations while **exposing no sensitive data** to the client.

## 10. LDAP Injection in Group Lookup and Authorization

An application may query group membership to decide access to an admin screen. Risk increases when request input is allowed to alter:

- Group/OU search names.
- `member` or `memberOf` conditions.
- `SUBTREE` scope or search base.
- Attributes to retrieve.
- Logic converting membership into application permissions.

Example group search pattern:

~~~text
Valid goal:
  Determine which groups an authenticated user DN belongs to.

Illustrative filter:
  (&(objectClass=groupOfNames)(member=USER_DN_VALUE))
~~~

`USER_DN_VALUE` must be placed into the **filter as an assertion value** with appropriate escaping, even if it is itself a properly constructed DN. If a filter is built by directly concatenating a DN containing parentheses, backslashes, or asterisks, the fact that the DN was "DN-escaped" does not mean it is properly escaped for an **LDAP filter**.

A secure authorization flow requires:

1. Authenticating the user; obtaining the **identifier/DN from a verified source**.
2. Querying membership according to the directory's actual schema and safe query APIs.
3. Reading the proper attribute or nested-group mechanism supported by the directory; do not assume `memberOf` is always present or reflects all nested memberships.
4. Mapping permitted groups to **internal roles** via server-determined configuration.
5. Ensuring the account/tenant is authorized to use that group.
6. Enforcing authorization at the endpoint/service, not merely hiding UI elements.

**A properly escaped filter can still produce wrong permissions** if the application conflates two similarly named users, selects the wrong group, or grants roles based on a client-supplied group name.

## 11. Multi-Tenant, Search Base, and Scope

When multiple organizations share a single directory, the search base and ACLs become critical controls against **cross-tenant data exposure**.

For example:

~~~text
Tenant A:
  ou=people,ou=tenant-a,dc=example,dc=org

Tenant B:
  ou=people,ou=tenant-b,dc=example,dc=org
~~~

If a client can send a broader `base_dn` such as `dc=example,dc=org`, search results can spill outside the tenant, **even if the filter assertion value is correctly escaped**.

Design guidance:

- The backend maps the **authenticated tenant** to a fixed search base or a controlled configuration.
- Search scope is restricted as needed: `BASE`, `LEVEL`/one-level, or `SUBTREE` per the SDK.
- The service account only has read permissions on required subtrees/attributes; use a separate connection/role for write operations.
- Define handling for referrals, alias dereferencing, and results from other servers; avoid automatically expanding trust boundaries unexpectedly.
- Enforce time limits, result size limits, query counts, pagination, and rate limiting.
- Check authorization on internal user IDs/resources; do not treat the search base as sole proof of business authorization.

### 11.1. Escaping Does Not Solve IDOR

Suppose a user enters a valid employee ID and it is properly escaped. If the backend looks up and returns the profile **of anyone with that ID**, this can be a **Broken Object Level Authorization (BOLA/IDOR)** flaw rather than LDAP filter injection. The fix is to **check the actor's permission on the entry/attribute**, not to add characters to a denylist.

### 11.2. LDAP Service Account Privileges Affect Impact

If the application searches using an account with read access to the entire directory, a query flaw can expose much more data. If the service account only reads the necessary subtree and attributes, the blast radius is constrained. For write operations, minimal privileges are even more critical to prevent abuse of modify, move, delete, or group membership updates.

## 12. Canonicalization and Parser Differentials

LDAP data can pass through many layers: URL decoding, JSON parsing, Unicode normalization, application validation, filter escaping, directory schema matching, and access controls. Each layer may define "equivalence" differently.

Questions to consider:

- Has input from a URL query already been decoded by the framework? Does any helper **decode it again**?
- Under what rules are Unicode strings stored/compared? Is case folding or normalization applied at the application layer?
- What matching rules do `uid`, `cn`, and `mail` attributes follow in the schema?
- If usernames are case-insensitive in the directory, does the application verify this properly and handle account collisions?
- Are null bytes, invalid encodings, or control characters rejected by the input contract?
- Could an already-escaped value be treated as raw text by another layer and concatenated into a **DN context**?

Do not blindly apply `lower()`, NFKC, or "strip special characters" across all fields and assume they represent the same identity. Reconciling usernames, emails, display names, and DNs must follow the actual directory rules and account policies.

**Recommended unified pipeline:**

~~~text
Transport decoding
    -> Parse into the proper data type
    -> Validate against field contract
    -> Intentional normalization if needed
    -> Select search base/scope/filter structure on the server
    -> Escape/bind for the exact LDAP filter/DN context
    -> Execute LDAP operation
    -> Verify entry count, identity, and authorization
~~~

In this pipeline, do not reuse a string already escaped for an LDAP filter as a string "safe for every sink." When passing the same value to SQL, HTML, shell, templates, or AI tools, apply the controls of the **new sink**.

## 13. Defense in Depth

No single layer guarantees that all LDAP injection flaws and related risks disappear.

| Layer | Control | What It Prevents or Limits |
| --- | --- | --- |
| **Input contract** | Data type, length, valid fields | Unexpected objects/arrays, overload, malformed formats |
| **Filter construction** | Filter binding/RFC 4515 escaping API | Values turning into filter operators/structure |
| **DN construction** | RFC 4514 DN/RDN parser/builder | Values altering DN structure |
| **Server-controlled query** | Fixed base/scope/attributes and allowlist | Clients choosing search regions or sensitive attributes |
| **Directory ACL** | Least privilege for bind/service account | Limits read/write exposure when queries fail |
| **Authentication** | Standard bind/identity provider, empty-password handling | Confusing a query result with authentication |
| **Authorization** | Role, tenant, membership, and resource checks | BOLA/IDOR, group/role confusion |
| **Transport security** | LDAP over TLS with certificate verification | Credential/directory data exposure in transit |
| **Resource control** | Size/time limits, rate limiting | Enumeration/DoS and overly broad queries |
| **Observability** | Metadata logging, audit, error classification | Troubleshooting without leaking secrets/PII |

### 13.1. TLS Does Not Replace Escaping

Using LDAPS or StartTLS with certificate validation protects data in transit and reduces eavesdropping/spoofing risks. It does **not** prevent a malformed filter from being concatenated at the application layer. Conversely, proper escaping does not protect passwords sent over an insecure connection.

### 13.2. Do Not Automatically Follow All Referrals

LDAP referrals can direct the client to another server. Depending on the SDK, referral handling is configured differently. Define trusted endpoints, credential forwarding, TLS requirements, and policies governing traversal into other directory regions. This touches on **trust boundaries** and secret protection, not merely filter injection.

### 13.3. Logging and Error Messages

Do not log raw passwords, bind credentials, or full directory dumps in application logs. You may log metadata such as trace ID, lookup operation, outcome category, duration, and LDAP error code after stripping secrets. If a dashboard renders a value from LDAP, **HTML output encoding** or safe DOM APIs are still required to prevent stored XSS.

## 14. LDAP Injection Testing Matrix

Testing must verify **final outcomes and permissions**, not merely that "the filter parsed successfully."

| Case | Input or Condition | Expectation |
| --- | --- | --- |
| Normal account | `alice` | Returns only `alice`'s entry |
| Literal asterisk | `team*` | Does not become a wildcard matching multiple users |
| Parentheses | Value containing `(` or `)` | Does not alter filter structure |
| Backslash | Value containing `\` | Does not trigger unexpected escape behavior |
| NUL/control | String containing control characters | Handled per contract; no truncation or semantic change |
| Unicode | Internationalized names/attributes | Encoded/normalized per schema and library |
| LDAP-filter-like syntax | Input like `(uid=*)` | Treated as literal or rejected per contract |
| DN with comma | `Smith, Alice` | Produces a single RDN without adding a DN component |
| DN with leading/trailing space | Policy-valid name | Consistent RDN escaping/validation |
| Not found | Non-existent username | Not treated as successful authentication |
| Multiple results | Filter matches more than one entry | Rejects ambiguity; does not pick the first entry |
| Empty password | `""` or null | Anonymous/unauthenticated bind not accepted as login |
| Different tenant | Same `uid`/`mail` across two subtrees | Does not return or bind an out-of-tenant entry |
| Out-of-scope base/scope | Input tries to select global base | Rejected by server policy / cannot be controlled |
| Group lookup | DN containing filter special chars | Group membership verified accurately; no self-granted roles |
| Directory error | Timeout, referral, size limit | Fails closed on sensitive ops; not confused with "not found" |
| Search intensity | Repeated queries, broad filters | Rate/time/size limits take effect |
| Stored data reused | Email/uid from DB or webhook | Escaped/bound again at the new LDAP sink |
| HTML output | Display name from LDAP | Rendered as text or contextually encoded |

### 14.1. Testing Filter Structure Preservation

To unit-test a filter-escaping library in isolation, use mock inputs containing special characters:

~~~python
from ldap3.utils.conv import escape_filter_chars

assert escape_filter_chars("*") == r"\2a"
assert escape_filter_chars("(") == r"\28"
assert escape_filter_chars(")") == r"\29"
assert escape_filter_chars("\\") == r"\5c"

def make_uid_filter(uid: str) -> str:
    return "(&(objectClass=inetOrgPerson)(uid=" + escape_filter_chars(uid) + "))"

assert make_uid_filter("alice") == "(&(objectClass=inetOrgPerson)(uid=alice))"
assert make_uid_filter("*") == r"(&(objectClass=inetOrgPerson)(uid=\2a))"
~~~

This tests **escaping behavior for a specific library/version**, not proof that the entire application is immune to LDAP injection. To avoid depending on uppercase/lowercase hex formatting if a library changes equivalent representations, production tests should assert against parser contracts and actual lookup behavior rather than snapshots of a single string.

### 14.2. Integration Testing with a Directory Sandbox

An integration test suite should:

1. Stand up an **isolated** LDAP directory with two tenant subtrees and dummy entries.
2. Create an account containing special characters in an allowed attribute, if supported by the schema.
3. Query using the connection/service role matching production.
4. Compare the **exact DN/ID** and returned entry count.
5. Test failed/successful binds under the chosen authentication mechanism; reject empty passwords.
6. Test group membership and identical `uid`/`mail` across different tenants.
7. Verify search base, scope, size limit, time limit, and referral policy.
8. Confirm no passwords/secrets leak into responses or logs.

There is no need to query real corporate directories or use destructive payloads to learn these principles. Test environments must be configured so they cannot accidentally write to production directories.

## 15. Design Flaws Easily Confused with LDAP Injection

### 15.1. Finding an Entry Does Not Prove Authentication

A user-lookup endpoint may return a valid entry. That only proves **the entry exists and the service account is allowed to read it**. If the application marks the session as logged in on that basis, that is an authentication logic flaw. Injection can worsen it, but it is not the sole root cause.

### 15.2. An Escaped Filter Can Still Lack Authorization

A request querying another employee's ID can be completely valid syntactically and not an injection. Yet if the actor lacks permission to view that profile, returning the data is still an authorization flaw. Check permissions per actor/resource and return only required attributes.

### 15.3. A Validly Parsed Raw DN Can Still Be Out of Bounds

A DN can be syntactically valid while pointing outside the subtree the caller is allowed to operate on. DN escaping only guarantees **how the name is formed**, not access permission.

### 15.4. Case-Insensitive Matching and Account Collision

LDAP matching rules can be case-insensitive for certain attributes. If the application uses a different canonicalization algorithm to map `uid` to an internal user ID, it may link the wrong account. Use stable identifiers, issuer/directory bindings, and unique mapping rules.

### 15.5. Data from LDAP Is Not Automatically Safe for Display

`cn`, `displayName`, or description attributes may contain HTML characters or text masquerading as AI instructions. Web rendering requires output encoding; passing values into an agent requires source controls, tool ACLs, and action permissions. Never treat "already in the directory" as sufficient trust for every sink.

## 16. Case Study: Employee Lookup via LDAP

Suppose an internal portal exposes an endpoint:

~~~text
GET /api/people?uid=<user_input>
~~~

The system connects to the directory via a service account to look up a profile and return name, email, and work groups.

### 16.1. Initial Design

~~~python
# Anti-pattern: user input goes straight into the LDAP filter.
uid = request.args["uid"]

filter_text = "(uid=" + uid + ")"
ldap_connection.search(
    search_base="dc=example,dc=org",
    search_filter=filter_text,
)
return ldap_connection.entries[0]
~~~

Potential flaws:

- Input can alter the filter grammar.
- Search base is broader than necessary.
- Does not check result count or LDAP status.
- Does not enforce tenant/actor ACLs.
- Returning the whole entry can accidentally expose unauthorized attributes.
- Does not verify whether the returned result matches the requested user per identity policy.

### 16.2. Improved Design

~~~python
from ldap3 import SUBTREE
from ldap3.utils.conv import escape_filter_chars

ALLOWED_RETURN_ATTRIBUTES = ["uid", "cn", "mail"]

def search_visible_person(connection, authenticated_actor, uid):
    if type(uid) is not str or not 1 <= len(uid) <= 64:
        raise ValueError("Invalid uid")

    # Server derives base from verified tenant; never trusts request base.
    base = directory_base_for_actor(authenticated_actor)
    filter_text = (
        "(&(objectClass=inetOrgPerson)(uid="
        + escape_filter_chars(uid)
        + "))"
    )

    connection.search(
        search_base=base,
        search_filter=filter_text,
        search_scope=SUBTREE,
        attributes=ALLOWED_RETURN_ATTRIBUTES,
        size_limit=2,
    )

    # Pseudocode checking LDAP status and results:
    ensure_search_succeeded_without_truncation(connection)
    entries = list(connection.entries)
    if len(entries) != 1:
        return None  # Or ambiguous error per API contract.

    entry = entries[0]
    authorize_view_directory_entry(authenticated_actor, entry)
    return serialize_allowed_fields(entry, ALLOWED_RETURN_ATTRIBUTES)
~~~

The last three helpers are **business integration points to implement**, not built-in `ldap3` APIs. They serve as a reminder that escaping only addresses the **filter value**, while error handling, authorization, and response schemas must also be designed.

When returning JSON responses, the API must serialize data types safely; when the frontend displays `cn`, use `textContent` or appropriate autoescaping rather than concatenating LDAP attributes into `innerHTML`.

### 16.3. Outcomes to Prove with Tests

- Looking up `alice` returns Alice's exact ID within the actor's tenant.
- A value containing `*` does not turn into an unintended presence/substring search.
- An actor in Tenant A cannot view Tenant B entries even when knowing the `uid`.
- The first record is not returned when multiple entries match.
- Timeout/size-limit errors are not treated as a successful lookup.
- The response includes only published fields, without password hashes, secrets, or unnecessary directory structure.

## 17. LDAP Injection Review Checklist

1. **Untrusted sources:** Where do usernames, emails, group names, DNs, imported files, webhooks, or AI outputs originate?
2. **Exact context:** Is the string used as a filter assertion value, DN/RDN, attribute name, search base, or LDAP control?
3. **Filter escaping:** Is RFC 4515 or a filter parameter API used instead of raw input concatenation?
4. **DN escaping:** Is a separate RFC 4514/DN builder used, avoiding accidental use of filter escaping?
5. **Server-controlled structure:** Are attributes, operators, filter tree, base, scope, and returning attributes allowlisted?
6. **Validation:** Do types, lengths, NUL/control chars, Unicode, null, empty, and duplicate inputs have a clear contract?
7. **Canonicalization:** Do decoding and normalization occur before escaping, and consistently across layers?
8. **LDAP server semantics:** Are schema/matching rules, aliases/referrals, search result limits, and errors properly understood?
9. **Authentication:** Are search hits never treated as login, and are anonymous/empty-password binds rejected?
10. **Authorization:** Are identity mapping, tenant, role/group membership, and ACLs checked independently?
11. **Transport:** Are TLS, certificate validation, credential forwarding, and referral endpoints governed by policy?
12. **Least privilege:** Does the service account only hold permissions on required entries/attributes?
13. **Performance:** Are timeouts, size limits, rate limits, query counts, and logging bounded?
14. **Testing:** Are `*`, parentheses, backslashes, DN commas, Unicode, multi-tenant, and multiple-match cases covered?
15. **Downstream sinks:** Is LDAP data passed to SQL, HTML, shell, templates, or agents protected for each new context?

## 18. Practice Questions

**Question 1 — Difference between two filters.** Why do `(uid=team*)` and `(uid=team\2a)` mean different things? If a user enters `team*` wanting to match the literal `*` character, what must the application do?

*Hint:* The asterisk is a wildcard in filters, whereas `\2a` represents the literal value. Use filter-value escaping or appropriate API binding.

**Question 2 — DN with a comma.** A user is named `Smith, Alice` and the application wants to create a new entry under `ou=people,dc=example,dc=org`. Can it use `"cn=" + name + ",ou=people,..."` without escaping?

*Hint:* The comma serves as an RDN delimiter. Use a DN/RDN builder or DN-context escaping, not filter escaping.

**Question 3 — Search then login.** An endpoint runs an LDAP search by username and, if a result is found, creates a login session. Is this valid authentication?

*Hint:* A search hit only proves the entry exists. A bind/identity provider mechanism is needed to verify credentials, followed by identity mapping and authorization.

**Question 4 — Tenant boundary.** The search filter is escaped, yet the client is allowed to pass `base_dn=dc=example,dc=org`. What problem remains?

*Hint:* Search scope can be broadened; search base/scope and ACLs must be determined by the authenticated tenant, not just filter assertion values.

**Question 5 — Stored data.** A user's email was stored using SQL parameterization, and later a sync service reads it back and concatenates it into an LDAP filter. Can escaping be skipped because the data came from the database?

*Hint:* No. At the **LDAP sink**, the value is still untrusted data; SQL parameterization does not apply to LDAP syntax.

## 19. Summary

**LDAP injection occurs when an application allows untrusted data to alter how the LDAP server interprets a filter or object name**, instead of keeping the data in the role of a value. The two most important boundaries are **LDAP search filters (RFC 4515)** and **DNs/RDNs (RFC 4514)**, which follow different representation and escaping rules. Never use a single generic escape function or character denylist as a substitute for choosing the right context-specific API.

Durable defense combines a **strict input contract, filter parameters/escaping, DN builders, server-controlled filter structure, restricted search base/scope, least-privilege LDAP ACLs, TLS, proper identity authentication, and resource/tenant authorization**. Testing must check actual returned entries and permission boundaries, rather than stopping at whether a filter parses or testing a single asterisk string.

Finally, a value read from LDAP can still cause SQL injection, XSS, template injection, command injection, or prompt injection if passed to another sink without corresponding controls. **The overarching principle is never to allow data to become syntax or authoritative instructions at any trust boundary.**
