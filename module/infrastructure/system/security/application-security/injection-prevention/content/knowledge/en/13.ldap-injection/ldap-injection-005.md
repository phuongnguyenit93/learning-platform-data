# LDAP Attribute Allowlisting: Controlling Attribute Names to Prevent LDAP Injection

## 1. Overview

**LDAP attribute allowlisting** is the technique of permitting an application to use **only predefined and approved LDAP attributes** when constructing search filters, selecting returned fields, sorting, or updating entries. Rather than taking a raw attribute name sent by a user and placing it into the LDAP query language, the application lets the user choose a **business key** and maps that key to a fixed, server-owned attribute name.

In LDAP, user information is stored as **entries** having a **distinguished name (DN)** and a set of **attributes** such as `uid`, `cn`, `mail`, or `sn`. An LDAP search filter may use syntax like `(uid=alice)`; to the left of `=` is the **attribute description**, while to the right is the **assertion value**. These two parts occupy **two different syntactic positions** and require two different protections.

This lesson belongs to the **LDAP injection** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module, which examines injection when untrusted data is interpreted as commands, queries, or executable syntax. The module also covers SQL/NoSQL, OS command, XPath, template, XSS, and prompt injection alongside parameterization, output encoding, testing, and context-specific defense. Here, the focus is on **LDAP attribute allowlisting**, combined with **filter value escaping**, DN protection, authorization, query scope restriction, and testing.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish **attribute names**, **filter values**, **DNs/RDNs**, and **API field names**.
- Explain why **escaping filter values does not make dynamic attribute names safe**.
- Use **allowlist mapping** to constrain attributes across filters, projections, sorting, comparisons, and modifications.
- Build safe LDAP queries with Python `ldap3` and Java JNDI examples.
- Distinguish **LDAP injection** from **unauthorized attribute reads/writes caused by missing authorization**, even when filter syntax is valid.
- Test unknown attributes, sensitive attributes, option/OID syntax, and values containing special characters.

## 2. Background: Where Do LDAP Attributes Sit in a Filter?

An LDAP search filter in text representation can look like:

~~~text
(uid=alice)
(mail=alice@example.test)
(&(objectClass=inetOrgPerson)(uid=alice))
(|(uid=alice)(mail=alice@example.test))
~~~

In the third example:

- `&` is the **AND** combinator.
- `objectClass` and `uid` are **attribute names**.
- `inetOrgPerson` and `alice` are **comparison values**.
- Parentheses `(`, `)` and `=` are **filter syntax**.

Depending on filter type, LDAP also supports equality, presence, substring, approximate, greater-or-equal, and less-or-equal expressions. Detailed grammar is specified in LDAP search filter string representation (RFC 4515). Attribute descriptions and schemas are specified in related LDAP documents, including RFC 4512.

**Security point:** If an application intends to look up an email, the user should only specify the **email to find**, never arbitrarily turn `mail` into a different attribute, a syntax fragment, or an out-of-contract sensitive field.

### 2.1. Simple Data Model

Suppose an LDAP directory contains an entry:

~~~ldif
dn: uid=alice,ou=people,dc=example,dc=test
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.test
~~~

A directory search API might support these choices:

| Public API Key | Server-Selected LDAP Attribute | Purpose |
| --- | --- | --- |
| `login` | `uid` | Search by login identifier. |
| `email` | `mail` | Search by email address. |
| `name` | `cn` | Search by display name. |

An API key like `email` **does not have to match** the real attribute name `mail`. Separating the two layers prevents clients from knowing or arbitrarily controlling the internal LDAP schema.

## 3. Why Are Dynamic Attribute Names a Trust Boundary?

A flexible API might accept:

~~~json
{
  "field": "email",
  "value": "alice@example.test"
}
~~~

The dangerous design is letting `field` become a **verbatim attribute description**:

~~~python
# UNSAFE: client directly controls the attribute position in the filter.
attribute_from_client = payload["field"]
value_from_client = payload["value"]

ldap_filter = (
    f"({attribute_from_client}={value_from_client})"
)
~~~

There are two independent problems:

1. **Injection into LDAP syntax:** raw data placed into the attribute or value position can break or alter the filter structure if it contains grammatical characters.
2. **Abuse of valid fields:** even a syntactically valid attribute name may fall outside what the API permits—for instance, a configuration, privilege, or sensitive identity attribute.

Not every unusual attribute string is parsed by the filter parser into a valid expression. A malformed value may simply cause the search to fail. However, never rely on parser error behavior as a security mechanism: the application must **never grant the client control over constructing query syntax**.

~~~mermaid
flowchart TD
    A["Client sends field and value"] --> B{"Does server control field?"}
    B -->|"No: insert raw field"| C["Attribute name or filter structure from input"]
    C --> D["LDAP parser / directory search"]
    D --> E["Syntax error, wrong scope, or injection"]
    B -->|"Yes: allowlist mapping"| F["Fixed attribute name defined by server"]
    F --> G["Escape assertion value per RFC 4515"]
    G --> H["Assemble filter with fixed schema"]
    H --> I["Search within permitted base/scope/permissions"]
~~~

## 4. Attribute Allowlisting Differs from Filter Value Escaping

This is the most important takeaway of the lesson.

**Attribute allowlisting** answers: *which attribute names is the application allowed to place in a structural position?*

**Filter value escaping** answers: *how do we keep search data in the role of a value instead of letting the parser interpret it as filter syntax?*

The two steps must be **combined**, never substituted for one another.

| Component | Example | Primary Control | What Not to Do |
| --- | --- | --- | --- |
| Attribute name | `mail`, `uid`, `cn` | Map API choices to a fixed set of names. | Insert `req.body.field` directly into filter. |
| Equality value | `alice@example.test` | Escape per LDAP filter syntax or value-aware builder API. | Concatenate raw value into filter. |
| Substring value | Search string with `*` | Escape text for literal semantics; server decides wildcards. | Let user's `*` accidentally act as a wildcard. |
| Search base DN | `ou=people,dc=example,dc=test` | Fix base or pick from a DN allowlist; check permissions. | Let client send arbitrary base DNs. |
| RDN component | `uid=alice` | Use RFC 4514 DN/RDN escaping or DN builder API. | Use filter escaping to build DNs. |
| Projection | `mail`, `cn` | Allowlist fields permitted in output. | Pass raw attribute list from client. |
| Sort attribute | `cn` | Allowlist sort fields/controls; cap cost. | Use client's raw sort key. |
| Modify attribute | `telephoneNumber` | Separate write allowlist + authorization. | Let client update any attribute name in request. |

### 4.1. RFC 4515 Escaping for Assertion Values

The following characters must be escaped in the filter value context when using string representations:

| Character | Common Escaped Form | Why? |
| --- | --- | --- |
| `*` | `\2a` | Acts as wildcard/presence in filters. |
| `(` | `\28` | Opens an expression group. |
| `)` | `\29` | Closes an expression group. |
| `\` | `\5c` | Is the escape character. |
| NUL | `\00` | Must not appear raw in string representations. |

Libraries may choose equivalent standard-compliant escaped forms, especially for octets and UTF-8 handling. Use functions provided by your LDAP library rather than implementing escaping with a few string replacements.

Illustrative example:

~~~text
Literal input:   Alice (QA)*
Filter value:    Alice \28QA\29\2a
Equality filter: (cn=Alice \28QA\29\2a)
~~~

Here the user's asterisk must remain a **literal asterisk**, not a substring search marker. Single quotes `'` do not play the same role as in SQL; **do not use SQL escaping for LDAP**.

### 4.2. Why Not Apply `escape_filter_chars` to Attribute Names?

The attribute description position obeys **attribute name** grammar, not **filter value** grammar. Escaping characters in a name with a value-escaping mechanism can yield invalid names or fail to restrict which attributes may be queried.

Even when an attribute name is syntactically valid, it **may still be forbidden by the API contract**. Hence the preferred solution is **exact mapping**:

~~~python
SEARCH_ATTRIBUTES = {
    "login": "uid",
    "email": "mail",
    "name": "cn",
}

attribute = SEARCH_ATTRIBUTES.get(requested_field)
if attribute is None:
    raise ValueError("Unsupported search field")
~~~

When only these three choices are permitted, clients cannot introduce other attributes into the filter, regardless of whether a name matches an "alphanumeric-only" regex.

## 5. Python `ldap3` Example: Searching with Allowlist and Context-Appropriate Escaping

`ldap3` is an LDAP client library for Python that includes `escape_filter_chars` for filter values.

### 5.1. Safe Service Function

~~~python
from ldap3 import SUBTREE
from ldap3.utils.conv import escape_filter_chars

SEARCH_ATTRIBUTES = {
    "login": "uid",
    "email": "mail",
    "name": "cn",
}

# Output attributes explicitly permitted.
RETURN_ATTRIBUTES = ["uid", "cn", "mail"]

# Search base must lie within the region the service is authorized to query.
PEOPLE_BASE_DN = "ou=people,dc=example,dc=test"

def search_people(connection, requested_field, requested_value):
    if type(requested_field) is not str:
        raise ValueError("Field must be a string")
    attribute = SEARCH_ATTRIBUTES.get(requested_field)
    if attribute is None:
        raise ValueError("Unsupported search field")

    if type(requested_value) is not str:
        raise ValueError("Search value must be a string")
    if not (1 <= len(requested_value) <= 128):
        raise ValueError("Invalid value length")

    escaped_value = escape_filter_chars(requested_value)

    # attribute comes from a fixed map; escaped_value is the value.
    ldap_filter = (
        f"(&(objectClass=inetOrgPerson)"
        f"({attribute}={escaped_value}))"
    )

    ok = connection.search(
        search_base=PEOPLE_BASE_DN,
        search_filter=ldap_filter,
        search_scope=SUBTREE,
        attributes=RETURN_ATTRIBUTES,
        size_limit=50,
        time_limit=5,
    )
    if not ok:
        # Distinguish empty results, timeouts, and LDAP errors
        # per the library version's API response/result.
        raise RuntimeError("LDAP search failed")

    return connection.entries
~~~

**Analysis:**

1. `requested_field` may only be a key like `email`, never a direct LDAP attribute name.
2. `SEARCH_ATTRIBUTES` maps to `mail`/`uid`/`cn` strings **defined by application code**.
3. `requested_value` is type- and length-checked before escaping.
4. `escape_filter_chars` protects the value per filter grammar, not the attribute name.
5. `PEOPLE_BASE_DN` is fixed; the application never lets clients alter search scope.
6. `RETURN_ATTRIBUTES` is a fixed output list; clients cannot request secret fields.
7. `size_limit` and `time_limit` assist resource control, yet do not replace privilege restrictions.

Note on `ldap3`: boolean return values, `connection.result`, exceptions, and `connection.entries` can vary by client strategy, permissions, and server policy. This example illustrates filter construction; real applications must distinguish **no entry found** from **LDAP operation failure**, cap returned data, and manage connection lifecycles.

### 5.2. Anti-Pattern Comparison

~~~python
# WRONG: escaped_value may be safe, yet raw_attr still
# lets the client control the attribute position.
raw_attr = payload["field"]
safe_value = escape_filter_chars(payload["value"])
ldap_filter = f"({raw_attr}={safe_value})"
~~~

This snippet still lets the client choose **syntax or an unauthorized field**, because only `value` is escaped. Never deem a filter safe simply because `escape_filter_chars` appears somewhere in the code path.

### 5.3. Do Not Fix with a Single Syntax Regex

Example check:

~~~python
# Illustrates an INSUFFICIENT check:
# re.fullmatch(r"[A-Za-z][A-Za-z0-9-]*", raw_attr)
~~~

A name accepted by regex such as `userPassword` or `memberOf` may still be disallowed for search by the API. Moreover, LDAP schemas have **OIDs**, aliases, and options; a hand-rolled regex may fail to match real grammar while still failing to solve authorization. A **business allowlist** is the deciding criterion.

## 6. Java JNDI: Filter Arguments and Attribute Allowlisting

In Java JNDI, `DirContext.search` has an overload accepting a **filter expression with placeholders** and **filter arguments**:

~~~java
NamingEnumeration<SearchResult> search(
    String name,
    String filterExpr,
    Object[] filterArgs,
    SearchControls cons
)
~~~

Example with constrained choices:

~~~java
import java.util.Map;
import javax.naming.NamingEnumeration;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public class PeopleSearch {
    private static final Map<String, String> FIELDS = Map.of(
        "login", "uid",
        "email", "mail",
        "name", "cn"
    );

    public static NamingEnumeration<SearchResult> search(
            DirContext context,
            String selectedField,
            String value
    ) throws Exception {
        String ldapAttribute = FIELDS.get(selectedField);
        if (ldapAttribute == null) {
            throw new IllegalArgumentException("Invalid field");
        }
        if (value == null || value.isEmpty() || value.length() > 128) {
            throw new IllegalArgumentException("Invalid value");
        }

        String filter =
            "(&(objectClass=inetOrgPerson)(" +
            ldapAttribute + "={0}))";

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(
            new String[] {"uid", "cn", "mail"}
        );
        controls.setCountLimit(50);
        controls.setTimeLimit(5000);

        return context.search(
            "ou=people,dc=example,dc=test",
            filter,
            new Object[] {value},
            controls
        );
    }
}
~~~

In this JNDI search overload, `{0}` is a placeholder for a **filter argument value**; the library handles representing the value when constructing the filter. The attribute name must still be picked from `FIELDS`; **there is no reason to assume a filter argument placeholder can substitute an attribute name**.

### 6.1. What the Java Example Does Not Replace

- `DirContext` must be initialized with an appropriate connection and **authentication mechanism**, over TLS when transporting credentials or sensitive data.
- Callers must be authorized to query and view returned entries/attributes.
- `NamingEnumeration` must be processed and closed properly via its API after use.
- Handling of DNs, referrals, search scopes, and paged results must follow real LDAP system policy.
- Error handling must avoid exposing internal DNs or authentication details in HTTP responses.

## 7. One Allowlist for Every Operation Is Insufficient

**Permission to search by an attribute**, **permission to read its returned value**, and **permission to modify an attribute** can differ.

For example:

| Operation | May Be Permitted | Usually Must Be Restricted |
| --- | --- | --- |
| Search user by field | `uid`, `mail`, `cn` | Sensitive fields or fields unneeded for the API. |
| Return profile | `uid`, `cn`, `mail` | `userPassword`, secrets, internal configuration attributes. |
| Sort | `cn`, `uid` | Expensive computed attributes, internal fields, or unsortable attributes. |
| Update profile | `displayName`, `telephoneNumber` per role | `memberOf`, `userPassword`, `objectClass`, or ungranted account privileges. |
| Authorization conditions | Group/role attributes verified by policy engine | Raw data or client-self-declared groups. |

Do not create one global allowlist containing every attribute ever seen in the system and allow every endpoint to search, return, and update them. Design **allowlists per operation, role, and business flow**; enforce server-side authorization independently of whether an attribute name is valid.

### 7.1. Projection Is Also a Data Boundary

In LDAP search APIs, the `attributes` parameter or `SearchControls.setReturningAttributes(...)` governs **which attribute names are requested back**.

~~~python
# UNSAFE for data scope if a raw client list
# is forwarded unchecked.
requested_attrs = payload["attributes"]
connection.search(
    search_base=PEOPLE_BASE_DN,
    search_filter="(objectClass=inetOrgPerson)",
    attributes=requested_attrs,
)
~~~

The fix is mapping public names to permitted LDAP names:

~~~python
PUBLIC_PROFILE_FIELDS = {
    "login": "uid",
    "name": "cn",
    "email": "mail",
}

def make_projection(requested_keys):
    if type(requested_keys) is not list or len(requested_keys) > 10:
        raise ValueError("Invalid attribute selection")
    if any(type(key) is not str for key in requested_keys):
        raise ValueError("Invalid attribute type")

    unknown = set(requested_keys) - set(PUBLIC_PROFILE_FIELDS)
    if unknown:
        raise ValueError("Unsupported output field")

    # Never accept raw LDAP attribute names from clients.
    return [PUBLIC_PROFILE_FIELDS[key] for key in requested_keys]
~~~

Real APIs can simply return a fixed set, which is simpler than letting clients choose. If clients do not need to pick attributes, **not offering that option** is easier to control.

### 7.2. Do Not Blindly Request "All Attributes"

Some clients/servers support special syntax or values to request many attributes. While useful for admin tools, this is unsuitable as a default for public APIs. Manage both **user attributes** and **operational attributes** under server policy to avoid pulling more data than allowed for disclosure. Never assume "the LDAP server will block it so the app does not need projection limits."

## 8. Sort Keys and Advanced Search

If the UI lets users sort a directory by name or email, use a dedicated allowlist for sort keys:

~~~python
SORT_ATTRIBUTES = {
    "name": "cn",
    "email": "mail",
    "login": "uid",
}

sort_attribute = SORT_ATTRIBUTES.get(requested_sort)
if sort_attribute is None:
    raise ValueError("Unsupported sort")
~~~

Depending on the LDAP server and library, sorting may happen:

- Application-side after receiving a bounded result set.
- Via an LDAP **server-side sorting control**, if supported by the server and authorized for the caller.
- Through another search API with explicit indexing/pagination models.

In all cases, the **attribute used for sorting** must also come from an allowed set. Also bound result count, data types, and search cost. Fixing attribute names is insufficient if queries can traverse a massive subtree without size/time limits.

### 8.1. Intentional Substring Search

If a product needs a "name contains keyword" feature, the `*` wildcard can be **server-decided syntax**:

~~~python
def build_contains_cn_filter(text):
    if type(text) is not str or not (1 <= len(text) <= 64):
        raise ValueError("Invalid text")
    escaped = escape_filter_chars(text)
    return f"(cn=*{escaped}*)"
~~~

In this filter:

- The two outer `*` characters are **wildcards intentionally added by the server**.
- Any `*` inside the user's `text` is escaped to literal.
- The `cn` attribute is a server-written constant.
- Performance must be considered; unindexed substring searches can be resource-intensive.

If the product only permits exact matches, do not add wildcards. **Keep search semantics aligned with the contract**, preventing users from inadvertently controlling match modes.

## 9. Allowlisting When Updating LDAP Attributes

An LDAP `ModifyRequest` carries a set of **modification operations** on attributes. If an API accepts arbitrary attribute names and values, callers can attempt to edit unauthorized data even without changing filter syntax.

Anti-pattern example:

~~~python
# UNSAFE for update authorization:
# name/value passed verbatim from client into modify operation.
connection.modify(
    entry_dn,
    {payload["attribute"]: [(MODIFY_REPLACE, [payload["value"]])]},
)
~~~

A better design:

~~~python
from ldap3 import MODIFY_REPLACE

EDITABLE_ATTRIBUTES = {
    "display_name": "displayName",
    "phone": "telephoneNumber",
}

def modify_profile_field(connection, entry_dn, field, new_value,
                         authenticated_actor):
    ldap_attribute = EDITABLE_ATTRIBUTES.get(field)
    if ldap_attribute is None:
        raise ValueError("Unsupported editable field")
    if type(new_value) is not str or not (1 <= len(new_value) <= 100):
        raise ValueError("Invalid field value")

    # Illustrative authorization check: must be implemented in the service.
    if not actor_can_edit(authenticated_actor, entry_dn, field):
        raise PermissionError("Not authorized")

    return connection.modify(
        entry_dn,
        {ldap_attribute: [(MODIFY_REPLACE, [new_value])]},
    )
~~~

**You must verify that the target DN** belongs to a resource the actor is permitted to edit, not merely validate the field. `entry_dn` should be resolved from a trusted identity/database and checked against the actual entry; never trust a raw DN supplied by the client.

Attributes holding credentials, memberships, roles, or policies usually require **dedicated update flows** with matching permissions and controls. **Allowlists do not replace directory server permissions**: the LDAP service account should still carry least-privilege ACLs for allowed read/write operations.

## 10. LDAP Schemas, Aliases, OIDs, and Attribute Options

LDAP uses a schema system to describe attribute types. An **attribute description** can rely on a descriptive name or a **numeric OID**, and in some contexts include **options** (e.g., related to language or value transfer format). Many schemas support aliases for the same attribute type.

Points to watch:

1. **A syntactically valid attribute name does not mean business-valid.** An attribute can exist in the directory yet not be allowed by this API.
2. **OIDs and aliases** can be alternate ways to reference the same attribute type; letting clients supply raw names with only syntax matching can bypass policy intent.
3. **Case sensitivity** in LDAP attribute descriptions is generally case-insensitive, yet applications should not rely on ad-hoc normalization to legitimize raw names outside the contract.
4. **Attribute options** like `;lang-en` or `;binary` have meanings depending on attribute type/schema/server. Never let clients append arbitrary options after an allowed name.
5. **Schema drift** can cause attributes to differ across LDAP servers, Active Directory, or schema versions. Mappings must be verified against the active directory system.

For example, if a public API only exposes `email` and `name`, map them directly to **stable canonical strings**:

~~~python
SEARCH_ATTRIBUTES = {
    "email": "mail",
    "name": "cn",
}
~~~

There is no reason to let clients send `mail;lang-en` or an alternate OID just to search by email, unless explicitly defined and authorized as a business requirement. On servers where aliases or options must be supported, **explicitly enumerate each option** in the mapping rather than allowing arbitrary extensions.

### 10.1. Syntactically Valid Regex Does Not Replace an Allowlist

Code might use regex to validate attribute names against a seemingly safe character set. However:

- It may wrongly reject valid OIDs or options in a schema.
- It may accept an attribute name completely disallowed by the feature.
- It cannot determine whether an attribute is sensitive or restricted by role.
- It cannot verify whether the attribute supports filtering, sorting, or modifying with the expected semantics.

**Schema validation** answers "can LDAP use this?"; **application allowlists and authorization** answer "is this feature/caller permitted to use it?" Both are needed in complex APIs.

## 11. DN/RDN Escaping Differs from Filter Escaping

Beyond filter searches, LDAP uses **DNs** to identify entries. For example:

~~~text
uid=alice,ou=people,dc=example,dc=test
~~~

If an application must build an **RDN** from a value, it must use escaping matching **LDAP DN/RDN grammar (RFC 4514)** or the library's DN builder API. **Never use filter-value escaping functions to build a DN**.

| Context | Example | Handling |
| --- | --- | --- |
| LDAP filter assertion value | `(uid=...)` | Filter value escaping per RFC 4515. |
| LDAP filter attribute description | The `uid` portion in `(uid=alice)` | Application allowlist for attributes. |
| LDAP DN/RDN | `uid=alice,ou=people,...` | RFC 4514 DN/RDN escaping/builder; verify base and permissions. |
| SQL after reading LDAP data | LDAP field passed into SQL query | SQL parameter binding. |
| HTML rendering LDAP results | `cn` or `mail` displayed on a website | Contextual output encoding or DOM text APIs. |

Example of incorrect DN handling:

~~~python
# WRONG: filter escaping does not protect DN/RDN grammar.
unsafe_rdn = "uid=" + escape_filter_chars(user_supplied_uid)
~~~

Instead, prefer **finding entries via a parameterized/escaped filter** and using the **DN returned by the directory**, then verifying that DN falls within the permitted base and resource. When constructing a new DN is unavoidable, use the library-recommended DN/RDN builder and validate input against the contract.

## 12. Scope, Base DN, and LDAP ACLs Are Independent Protection Layers

Suppose an application should only search the employee directory under:

~~~text
ou=people,dc=example,dc=test
~~~

Someone might attempt to search inside `ou=admins`, `ou=serviceAccounts`, or the whole domain if the API accepts a raw base DN. Even when **both attributes and values are syntactically safe**, broadening the search base can expose data beyond the feature's scope.

Controls:

- Fix the **search base** or select from a server-defined set of base DNs.
- Choose `BASE`, `LEVEL`, or `SUBTREE` strictly per business need; use subtree only when required.
- Enforce directory server ACLs, application-level authorization, and caller identity checks.
- Cap result counts/query durations, and paginate when appropriate.
- Use TLS for connections carrying credentials or sensitive data, and protect bind account credentials.
- Never assume an entry readable by a service account is an entry the **HTTP user** is permitted to view.

**Least privilege** limits impact if an injection or business flaw remains. Yet even a read-only bind account can expose every entry/attribute visible to it. Restrict projections and enforce authorization in the service.

## 13. Authentication and Authorization: A Valid Search Filter Is Not Enough

LDAP is commonly used for authentication, account lookup, and membership checks. If a service constructs a filter by username:

~~~text
(&(objectClass=inetOrgPerson)(uid=<user-input>))
~~~

You should:

1. Keep `uid` as a **fixed, server-determined** attribute name.
2. Escape `user-input` per filter value grammar or use a dedicated builder API.
3. Limit base DN, scope, and allowed match count; handle not-found or duplicate names per policy.
4. Verify credentials via an appropriate authentication mechanism, never treating "entry found" as authenticated.
5. After authentication, enforce **authorization** independently by role/group/tenant and application policy.

**Never use raw attribute names or client-declared group names to grant privileges.** When querying memberships, interpretation of `memberOf` or nested groups depends on the directory; establish clear policies and test them rather than assembling a filter and deciding privileges from a single string.

### 13.1. A Context-Mismatched Example

~~~python
# Query may be syntactically valid yet violate business authorization:
attribute = "mail"
value = escape_filter_chars(requested_email)
ldap_filter = f"({attribute}={value})"

# Does not mean the HTTP user may view every entry matching that email.
~~~

Safe LDAP structure addresses only **one injection layer**. Restrict returned data and which actors are authorized to query that information.

## 14. Stored Data or Data Passing Across Systems Remains Untrusted by Default

An attribute value may originate from:

- HTTP requests, user profiles, or SSO claims;
- databases or caches;
- events/queues handling user synchronization;
- legacy logs or reports;
- LDAP/CSV imports;
- lookup results from another LDAP directory.

If a service reads a field name from external configuration or a database record and uses it as an **LDAP attribute name**, it still requires an allowlist. That can become **second-order injection or a query-scope bypass** depending on the sink.

~~~python
# UNSAFE: external config/record directly picks the attribute.
ldap_filter = f"({stored_record['lookup_attr']}={escaped_value})"
~~~

Safer: store a **business key** such as `email`, then re-map it through the current allowlist before use:

~~~python
lookup_key = stored_record["lookup_kind"]
attribute = SEARCH_ATTRIBUTES.get(lookup_key)
if attribute is None:
    raise ValueError("Unsupported stored lookup type")
~~~

Having a record in a database or receiving it from an internal service **does not turn it into trusted SQL/LDAP/HTML syntax**. Every place that re-interprets data requires context-specific controls.

## 15. Distinguishing LDAP Injection from Related Vulnerabilities

| Scenario | Root Nature | Defense |
| --- | --- | --- |
| Raw value alters the filter | **LDAP filter injection** | Escaping/filter builder for assertion values. |
| Raw attribute name/chunk concatenated into filter | **Filter structure injection** or out-of-contract query | Attribute allowlist; avoid raw fragments. |
| Valid yet sensitive attribute used for lookup | **Data-scope/authorization flaw**; not necessarily injection | Feature-specific allowlists and authorization. |
| Client picks out-of-scope base DN | **Broken access control / scope abuse** | Base allowlists, ACLs, DN verification. |
| Input used to build a DN improperly | **DN injection or DN parsing mismatch** | DN/RDN builders and base controls. |
| Updating an unauthorized field | **Broken field-level authorization** | Separate write allowlist + ACLs. |
| Values from LDAP rendered into HTML | **XSS** at output sink | Contextual output encoding / DOM text APIs. |
| LDAP values passed into dynamic SQL queries | **SQL injection** at SQL sink | Parameterized SQL APIs. |
| LDAP content read by an LLM as commands | **Prompt injection** in AI workflows | Instruction hierarchy and tool controls. |

**The same value can be safe in an LDAP filter yet unsafe when passed to another interpreter.** Never apply a single escaping function across the entire system.

## 16. Layered Defense for LDAP Search and Modify

| Layer | Control | Purpose |
| --- | --- | --- |
| API design | API accepts only business keys `email`, `login`, `name` | Prevents clients from supplying raw LDAP filters/attributes. |
| Schema/type validation | Field is an enum, value is a bounded string | Blocks out-of-contract inputs. |
| Attribute allowlist | Map business keys to fixed canonical attributes | Keeps structure under server control. |
| Filter value escaping/builder | Escape `*`, `(`, `)`, `\`, NUL | Keeps assertion values literal. |
| Search scope/limits | Reasonable base DN, scope, size/time limits | Limits data domain and resource usage. |
| LDAP ACL / least privilege | Bind account with minimal read/write privileges | Reduces impact if flaws remain. |
| Application authorization | Check actor, target, field, action | Prevents unauthorized entry disclosure or modification. |
| Audit/monitoring | Track broad searches, sensitive modifications, filter errors | Aids detection and investigation. |
| Tests | Test unknown attributes, special values, cross-scope access | Prevents regressions and verifies invariants. |

**A WAF or character blacklist is only a secondary layer.** An LDAP query may be constructed by an internal worker or consume stored data without passing through a WAF. The primary controls belong at **filter construction, projection, sorting, modification, and authorization checks**.

## 17. Case Study: Directory API with Search Field Selection

An endpoint allows looking up employees by email or login:

~~~http
GET /directory/search?field=email&value=alice%40example.test
~~~

Sensible steps:

1. The HTTP framework parses the query string, providing `field` and `value` as data.
2. Schema requires `field` to be in `email`/`login`/`name`; `value` is a bounded string.
3. Map `field=email` to `mail` via allowlist.
4. Escape `value` per filter assertion value grammar.
5. Build a filter with fixed `objectClass=inetOrgPerson` and the `mail` condition.
6. Search under `ou=people,dc=example,dc=test`, capping result count and duration.
7. Return only `uid`, `cn`, `mail` if the actor is authorized to view them.
8. Render into HTML using text APIs/contextual encoding; never treat LDAP data as safe HTML.

| Test Data | Desired Handling |
| --- | --- |
| `field=email` | Selects server-defined `mail`. |
| `field=name` | Selects server-defined `cn`. |
| `field=userPassword` | Rejected even if the attribute exists in the schema. |
| `field=mail;lang-en` | Rejected unless a dedicated business option exists for it. |
| `field=1.2.3.4` | Rejected if that OID is not allowlisted. |
| `value=Alice (QA)*` | Escaped as literal; never turns `*` into an unintended wildcard. |
| `value` is object/array | Rejected because the API expects a string. |
| Client chooses another base DN | Changing search base via raw input is disallowed. |

### 17.1. Correctness and Security Must Coexist

A valid name may contain parentheses or asterisks. Stripping all special characters corrupts data and degrades user experience. **Preserve valid data**, escape it when placing it into an LDAP filter, and clearly distinguish exact from substring searches. Conversely, a syntactically valid attribute name outside the API's purpose must be rejected.

## 18. Testing LDAP Attribute Allowlisting

Test in an authorized test directory environment with mock entries, a low-privilege bind account, and non-sensitive data. The goal is to prove **users cannot control attributes outside the allowlist**, values do not alter filter structure, and queries do not exceed permissions.

| Test Case | Input | Invariant to Verify |
| --- | --- | --- |
| Valid field | `email` | Filter uses fixed `mail` attribute. |
| Non-existent field | `unknown` | API rejects before calling directory. |
| Sensitive field | `userPassword` | Never appears in filter/projection/modify. |
| Field with filter syntax | String with parentheses/operators | Never concatenated into filter. |
| Field with different casing | `EMAIL` | Accepted/rejected per published API schema; never widens permissions. |
| Field as OID/alias/option | OID, `mail;lang-en` | Permitted only if explicitly defined in mapping. |
| Value containing `*` | `A*B` | In exact match, asterisk is escaped literally. |
| Value containing `(`, `)`, `\` | Valid string | Filter structure unchanged; parser does not break. |
| Empty/oversized value | Empty or over limit | Handled per contract, avoiding full-directory search. |
| Projection raw field | `memberOf` or sensitive field | Not exposed unless in output allowlist. |
| Unknown sort key | `password` or out-of-scope attribute | Rejected; no control sent with raw attribute. |
| Unknown modify field | `memberOf` from profile-edit endpoint | Not updated; write permission checked independently. |
| Out-of-scope search base | DN of admin branch | Search never expanded from raw input. |
| Stored data | Lookup key from queue/DB | Re-mapped via allowlist at the new LDAP sink. |
| Directory error | Bind failure, timeout | Safe response; bind credentials never leaked. |

### 18.1. Unit Tests Without a Real LDAP Connection

You can separate filter construction from the function executing network queries. For example:

~~~python
from ldap3.utils.conv import escape_filter_chars

FIELDS = {"email": "mail", "login": "uid"}

def build_safe_filter(field, value):
    if type(field) is not str or field not in FIELDS:
        raise ValueError("Unsupported field")
    if type(value) is not str or not (1 <= len(value) <= 128):
        raise ValueError("Invalid value")
    return f"({FIELDS[field]}={escape_filter_chars(value)})"
~~~

Illustrative assertions:

~~~python
def test_attribute_allowlist():
    assert build_safe_filter("email", "a@example.test") == (
        "(mail=a@example.test)"
    )

    # Input is a value string, not an LDAP wildcard.
    assert build_safe_filter("login", "a*b") == r"(uid=a\2ab)"

    for rejected in ("userPassword", "mail;binary", "unknown"):
        try:
            build_safe_filter(rejected, "alice")
            raise AssertionError("Invalid attribute was allowed")
        except ValueError:
            pass
~~~

In real tests, consider adding framework assertions and integration tests against a directory configured with the proper schema. String-level unit tests alone do not prove LDAP server permissions are configured properly.

### 18.2. Integration Tests and Side Effects

~~~text
Arrange:
  - Create ou=people and ou=admins in the test directory.
  - Create a normal user with mail, uid, cn and a separate admin entry.
  - Create a service bind identity with ACLs scoped strictly to API needs.
Act:
  - Search a valid email containing special characters.
  - Search a field outside the allowlist.
  - Attempt to read or edit a sensitive field via the standard endpoint.
  - Attempt to select a base DN outside the people branch.
Assert:
  - Mapped attribute is used accurately; filter preserves structure.
  - Rejected inputs trigger no unintended LDAP search/modify calls.
  - Admin entries cannot be read/written without authorization.
  - Valid values return accurately without being mangled by blacklists.
  - Audit logs and search results reflect the proper actor/target.
~~~

**Do not check only HTTP status.** An endpoint might return an error after already querying the directory or modifying an entry prior to rejection. Tests must measure **actual LDAP calls and post-request data state**.

## 19. Code Review: What to Look For?

Locate places where the application receives **attribute names or filter structure** from outside:

~~~text
HTTP field / report config / message / DB row
              |
              v
      parse + schema validate
              |
              v
       map allowlisted field
              |
              +------> filter attribute
              +------> output projection
              +------> sort attribute
              +------> modify attribute
              |
              v
       directory + ACL / scope
~~~

Key review questions:

1. Does the API accept raw **LDAP filter strings**, attribute names, search bases, or DNs from clients?
2. When dynamic fields exist, are they **mapped via server-side constants** per feature?
3. Are filter values escaped per RFC 4515 or passed cleanly into a builder?
4. Is **DN escaping** ever confused with **filter escaping**?
5. Do projection, sorting, and modification each have distinct, role-appropriate allowlists?
6. Does any code use raw attributes to look up groups/roles and directly grant authorization?
7. Does the LDAP bind account hold permissions exceeding this feature?
8. Do search base, scope, size limit, time limit, and paging have explicit contracts?
9. Could aliases, OIDs, options, or schema differences cause mappings to change meaning?
10. Is data from DBs/queues/configs reused as attribute names without passing through mapping?
11. Are sensitive values logged or rendered without safe encoding?
12. Are there regression tests for valid inputs with special characters and rejected sensitive attributes?

## 20. Common Misconceptions

**"The value is escaped so the whole filter is safe."** No. Attributes, base DNs, scopes, and other fragments may still be controlled by untrusted input.

**"An attribute name matching a regex can be allowed."** No. Regex only reflects partial syntax; it does not know which fields this feature may read/write.

**"LDAP ACLs are in place so API-level attribute checks aren't needed."** ACLs narrow read/write scope, yet the service account may still see more data than an HTTP user. Application-level policies and output allowlists are required.

**"Blocking all asterisks stops injection."** Asterisks can be valid data. Escape `*` in values during exact searches; use wildcards only when intentionally added by the application.

**"SQL escaping works for LDAP too."** No. SQL, LDAP filters, and LDAP DNs have distinct grammars and escaping rules.

**"Naming API fields identically to directory attributes makes the API more flexible."** It tightly couples clients to internal schemas and makes out-of-contract privilege expansion easier. Mapping business keys → attributes is safer.

**"Only filters need allowlists."** Projection, sorting, and modification also use attribute names and affect data/privileges.

**"A valid OID or alias definitely equals a public key."** No. Explicit mappings and policies are required; never accept raw OIDs/options unless defined.

**"Read-only bind accounts carry no risk."** Risks of reading sensitive data or running overly broad searches still remain; constrain scope, projection, and authorization.

**"Data from internal services can be used as LDAP filter syntax."** Never by default. Data from caches, events, queues, and DBs can originate from clients or mutable configs; always allowlist at the sink.

## 21. Implementation Checklist

1. **API contract:** Does field selection use business keys instead of raw attributes?
2. **Filter allowlist:** Are attribute names in search filters bounded constants/mappings?
3. **Value escaping:** Are assertion values escaped per LDAP filter grammar?
4. **Search semantics:** Are exact/substring/presence behaviors clearly defined?
5. **DN handling:** Is the search base fixed, and are RDNs built/escaped with the right API?
6. **Projection:** Are only permitted attributes requested and returned?
7. **Sort/controls:** Are dynamic sort keys, matching rules, and controls constrained?
8. **Modify:** Is there a separate write allowlist checking actor/entry/field/action?
9. **Schema:** Are OIDs, aliases, options, and directory schema changes explicitly handled?
10. **Authorization:** Is the caller authorized for the entries and attributes accessed?
11. **Least privilege:** Are LDAP bind identities, network transport, and secrets protected?
12. **Resources:** Are search scope, size/time limits, and pagination appropriate?
13. **Second-order:** Are config/DB/queue sources re-mapped before serving as attributes?
14. **Tests:** Are unknown/sensitive fields, special values, out-of-scope bases, and LDAP side effects tested?
15. **Monitoring:** Are search/modify errors audited with safe logs that never leak credentials?

## 22. Review Questions

**Question 1.** Why does `escape_filter_chars(value)` fail to protect an arbitrary client-supplied `attribute`?

**Answer:** That function targets **assertion values** in LDAP filter grammar; it does not restrict which attribute names are permitted in the **filter structure**. Attributes must be chosen from an application allowlist.

**Question 2.** If the input is `field=userPassword` and that name is valid LDAP syntax, how should an email-lookup API handle it?

**Answer:** Reject it because it is not in the feature's permitted mapping. A syntactically valid name or one present in the schema can still be an unauthorized sensitive field.

**Question 3.** How should `*` in `Alice*QA` be handled when the API specifies an exact match?

**Answer:** Escape it as a literal value per RFC 4515; never let it act as a wildcard. If the API supports substring matching, wildcards must be **intentionally added by the application**.

**Question 4.** Can filter escaping be used to concatenate `uid=<input>,ou=people,...` into a DN?

**Answer:** No. DN/RDN grammar under RFC 4514 differs from RFC 4515 filters. Use an appropriate DN builder/escaper or use the DN returned by the directory while enforcing authorization.

**Question 5.** Why are separate allowlists needed for search, projection, and modification?

**Answer:** Permission to filter by a field does not imply permission to read or edit that field. Each operation has a distinct business scope, privilege level, and impact.

**Question 6.** If attribute mapping is safe yet the client can pick a base DN outside the employee branch, is the system secure?

**Answer:** No. The query may be syntactically valid while expanding data scope. Fixed or allowlisted base DNs/scopes, directory ACLs, and application authorization are required.

## 23. Takeaway

**LDAP attribute allowlisting keeps attribute names on the application-controlled structural side.** Users choose only published business keys; the server maps them to fixed LDAP names. **Assertion values must be escaped or bound via appropriate LDAP APIs**, while DNs/RDNs require a different escaping mechanism. Escaping values properly while neglecting attributes, projections, sorting, or modifications leaves insufficient protection.

Effective LDAP injection prevention combines **feature-specific attribute allowlists**, input schemas, filter value escaping, DN/base/scope controls, LDAP ACLs, actor/entry/field/action authorization, least privilege, testing, and monitoring. The principle generalizes to other injection types in this module: **untrusted data must never choose the syntax or resources an interpreter is permitted to operate on**.
