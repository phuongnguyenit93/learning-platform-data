# LDAP Search Base: Restricting Directory Query Scope to Prevent Injection

LDAP (Lightweight Directory Access Protocol) is used to query and manage hierarchical data such as employee accounts, groups, organizations, devices, or policies. An application may query LDAP when a user logs in, when looking up a colleague, or when determining groups and permissions. To search in the right place, an LDAP search request requires a **search base**: the distinguished name (DN) of the root node where the search begins.

**LDAP search base** is not merely a technical configuration string. It defines the **directory tree region** the search command can traverse, combined with the **search scope** and **search filter**. If an application lets untrusted data choose the search base, users can make queries run on an overly broad branch or a branch outside the business purpose. If a DN string is concatenated arbitrarily from input, the LDAP path structure can also be altered unexpectedly.

This lesson belongs to the **LDAP injection** chapter of the injection-prevention module. The focus is on distinguishing **base DN**, **filter**, and **scope**; designing search-region allowlists; using LDAP APIs properly; handling DN and filter escaping according to their distinct rules; and controlling permissions, referrals, aliases, and query load. This is a specific instance of the overarching principle: **never allow untrusted data to become control syntax or access privilege**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain search base DN, relative distinguished name (RDN), search scope, and filter in an LDAP search request.
- Distinguish **baseObject**, **singleLevel**, and **wholeSubtree**, along with the effect of each option on the searched data region.
- Recognize risks when clients pick a base DN directly, concatenate DNs from parameters, expand scope, or follow referrals outside policy.
- Distinguish escaping for **LDAP DN/RDN** per RFC 4514 from escaping for **LDAP filter assertion values** per RFC 4515.
- Design a **server-owned** enum → base DN mapping tied to user/tenant permissions instead of trusting input.
- Use Java JNDI to search with a trusted base DN, filter argument binding, fixed scope, attribute list, and result limits.
- Design tests for values containing special characters, DN structure, selecting unauthorized branches, expanded scope, referrals, and cross-tenant data.

## 2. The LDAP Tree and Distinguished Names

Data in LDAP is organized into **entries** linked in a hierarchical structure. Each entry has a **DN** identifying its position in the tree. DN components are typically represented by **RDNs** such as **dc=example**, **ou=people**, **uid=alice**.

Suppose a directory has the structure:

~~~text
dc=example,dc=org
└── ou=people
    ├── ou=staff
    │   ├── uid=alice
    │   └── uid=bob
    └── ou=contractors
        └── uid=carol
~~~

Alice's full DN might be:

~~~text
uid=alice,ou=staff,ou=people,dc=example,dc=org
~~~

Key concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| **RDN** | Component identifying an entry relative to its parent entry | **uid=alice** |
| **DN** | Path identifier of an entry in the LDAP tree | **uid=alice,ou=staff,ou=people,dc=example,dc=org** |
| **Search base** | DN of the node used as the root for the search operation | **ou=staff,ou=people,dc=example,dc=org** |
| **Search scope** | Which levels in the tree are examined | baseObject, singleLevel, wholeSubtree |
| **Search filter** | Condition selecting entries within the scope | **(&(objectClass=person)(uid=alice))** |
| **Requested attributes** | Which attributes the application wants to receive | uid, cn, mail |
| **Directory ACL** | LDAP server permissions enforced when searching/reading entries and attributes | Role allowed to read mail but not sensitive fields |

**Search base is not search filter.** A filter may be very strict, yet if the base DN points to an unauthorized region or the scope is expanded, the application can still execute unintended searches. Conversely, a valid base DN is insufficient when the filter comes from untrusted input or LDAP privileges are overly broad.

### 2.1. Example of a Search Request

Suppose a system wants to look up employee account Alice:

~~~text
Base DN:
  ou=staff,ou=people,dc=example,dc=org

Scope:
  wholeSubtree (SUBTREE)

Filter:
  (&(objectClass=person)(uid=alice))

Attributes:
  uid, cn, mail
~~~

The LDAP server examines entries within the search base and scope, then applies the filter under the privileges of the connected identity. Actual behavior also depends on directory configuration, access rights, referrals, aliases, size/time limits, and per-attribute handling.

## 3. Search Scope Determines How Broad the Reach Is

According to the RFC 4511 LDAP search model, common scope choices are:

| LDAP Scope | Meaning | When Base Is **ou=staff,...** |
| --- | --- | --- |
| **baseObject** | Examines only the entry whose DN equals the search base | Examines only the **ou=staff** entry |
| **singleLevel** | Examines direct child entries of the search base, excluding the base itself | Examines Alice, Bob if direct children |
| **wholeSubtree** | Examines the search base and every entry beneath it | Examines staff and child entries, including deeply nested OUs |

In Java JNDI, the corresponding constants are:

~~~java
SearchControls.OBJECT_SCOPE
SearchControls.ONELEVEL_SCOPE
SearchControls.SUBTREE_SCOPE
~~~

Choosing the scope is part of the **query structure**, not an ordinary search string. If a screen should only list accounts directly under **ou=staff**, arbitrarily switching to subtree can expose entries in nested OUs outside the feature's scope.

Example illustrating the difference:

~~~text
ou=staff,ou=people,dc=example,dc=org
├── uid=alice
├── uid=bob
└── ou=archived
    └── uid=former-user
~~~

- **ONELEVEL_SCOPE** on **ou=staff** examines only direct children such as Alice, Bob, and the **ou=archived** entry (if the filter matches).
- **SUBTREE_SCOPE** can additionally examine **uid=former-user** under the archived OU.
- **OBJECT_SCOPE** examines only the **ou=staff** entry itself.

**A broader scope is not inherently wrong**, yet it must match the use case and permissions. Never let clients arbitrarily switch from OBJECT/ONELEVEL to SUBTREE when the feature does not support it.

### 3.1. Is a Broad Base + Proper Filter Always Safe?

Do not rely on that assumption. A filter might be modified in another code version, might use an OR branch, aliases, or referrals, and a query could return sensitive attributes even when matching the right person. **Base** and **scope** are independent scope bounds that reduce impact if a filter or business logic has flaws.

However, search base/scope **do not replace authorization**. The LDAP server must still enforce proper ACLs; the application must check which branches, entries, and attributes the user is authorized to access.

## 4. How Can LDAP Search Base Be Manipulated?

### 4.1. Client Sends the Base DN Directly

A search endpoint might be written as:

~~~javascript
// Flawed permission design: user decides where in the directory to search.
const searchBase = req.body.baseDn;
const searchFilter = "(uid=" + req.body.uid + ")";

ldapClient.search(searchBase, {
  scope: "sub",
  filter: searchFilter
});
~~~

There are **two separate flaws**:

1. **`baseDn` controlled by client:** the user can choose a broader branch or a different branch than allowed.
2. **`uid` concatenated into LDAP filter:** characters belonging to filter grammar can alter the condition's meaning.

Even if you fix the filter bug with filter escaping or parameter binding, **`searchBase` still must not come directly from the request**.

### 4.2. Concatenating an RDN from Input Without Controlling Structure

A program might build a search base:

~~~text
"ou=" + userChosenDepartment + ",ou=people,dc=example,dc=org"
~~~

If **`userChosenDepartment`** is interpreted as part of a DN without applying proper RDN/DN rules, special characters like commas or plus signs can alter how the DN is parsed or cause errors.

The issue is not only escaping. Suppose the application constructs a valid DN for **ou=finance**; if the user is not authorized to search the finance branch, the request must still be rejected.

**Preferred design:** the client sends a business key such as **`directoryArea = staff`**, the application verifies permissions, and then maps that key to a fixed DN in server configuration.

### 4.3. Altering Scope or Broad Fallback Queries

Some applications, when failing to find a person in the intended branch, automatically retry at **dc=example,dc=org** with **SUBTREE_SCOPE**. A fallback mechanism can inadvertently bypass functional boundaries.

Never treat "not found" as a reason to automatically broaden base and scope. If a directory-wide search is needed, design a **separate use case**, grant it strictly to the appropriate role, and apply corresponding limits.

### 4.4. User-Controlled LDAP URLs

An LDAP URL can carry a DN, attribute list, scope, and filter. If an application accepts an arbitrary LDAP URL and lets the library determine the endpoint and search contents, the risk is not just LDAP injection—it can also involve network connections, credential exposure, or SSRF depending on context.

Applications should generally select the **LDAP server endpoint, search base, scope, attributes, and filter template** from trusted configuration. Clients supply only typed business values.

## 5. LDAP Filter Escaping Differs from DN Escaping

LDAP has multiple grammars. The two most commonly confused contexts are **filter assertion values** and **distinguished names/RDNs**.

### 5.1. Escaping for LDAP Filters: RFC 4515

When data sits inside an LDAP search filter, special assertion value characters must be encoded per filter rules. Common examples:

| Character in Data | Filter Value Escaped Representation |
| --- | --- |
| **\*** | **\2a** |
| **(** | **\28** |
| **)** | **\29** |
| **\\** | **\5c** |
| NUL byte | **\00** |

Example searching for a UID containing a literal asterisk:

~~~text
Data value:
  ali*ce

Context-correctly built filter:
  (uid=ali\2ace)
~~~

If **`*`** is placed directly into the assertion value in a filter, it may be interpreted as a wildcard/substring filter rather than a literal asterisk.

**Prefer LDAP library APIs that bind filter arguments** when available. Do not write a single sanitizer for every context.

### 5.2. Escaping for Distinguished Names: RFC 4514

DNs use commas to separate RDNs, equals signs to separate attribute types and values, and several other special characters. Example of a CN value containing a comma:

~~~text
Desired display name:
  Doe, Jane

Properly represented RDN:
  cn=Doe\, Jane

Full DN:
  cn=Doe\, Jane,ou=people,dc=example,dc=org
~~~

Inside DNs/RDNs you must also account for backslashes, plus signs, double quotes, less-than/greater-than signs, semicolons, leading/trailing spaces, leading **`#`**, and control characters. Encoding depends on the DN standard and library API.

**Do not apply the filter-escaping table directly to RDNs.** For instance, **\2a** is a filter value representation, whereas DNs/RDNs have their own grammar and semantics.

### 5.3. Comparison Table

| Aspect | LDAP Filter | LDAP DN/RDN |
| --- | --- | --- |
| Purpose | Select entries by attributes | Identify entry / position in tree |
| Syntactic context | **(&(uid=...)(objectClass=person))** | **uid=alice,ou=staff,dc=example,dc=org** |
| Sensitive characters | **\***, **(**, **)**, **\\**, NUL | Commas, plus signs, equals signs, backslashes, and certain positional cases |
| Reference standard | RFC 4515 | RFC 4514 |
| Recommended API | Filter template with argument binding or dedicated filter value escaping | Trusted DN parser / RDN builder |
| Does it determine authorization? | No | No |

**Escaping is syntax protection, not authorization.** A properly escaped DN can still point to a secret branch. A properly escaped filter can still match too many entries if base/scope is too broad.

### 5.4. An LDAP DN Is Not a Filesystem Path

A DN has delimiters and tree structure, yet it is not an OS path. Do not use **`path.normalize()`**, URL decoding, SQL quoting, or HTML escaping as DN normalization. When parsing/canonicalizing DNs is necessary, use LDAP DN APIs and check against server semantics.

Directories may compare DNs based on matching/normalization rules; simple **substring** or **`startsWith()`** checks on DN strings are not reliable ways to prove an entry lies under an authorized base.

## 6. Preferred Design: Server-Owned Search Base Allowlist

Suppose an application has two search features:

- **STAFF**: searches employees under **ou=staff,ou=people,dc=example,dc=org**.
- **CONTRACTORS**: searches contractors under **ou=contractors,ou=people,dc=example,dc=org**.

The request carries only a typed choice:

~~~json
{
  "area": "STAFF",
  "uid": "alice"
}
~~~

The server decides:

| Client Selection | Server-Configured Base DN | Control |
| --- | --- | --- |
| STAFF | **ou=staff,ou=people,dc=example,dc=org** | Only roles permitted to search staff |
| CONTRACTORS | **ou=contractors,ou=people,dc=example,dc=org** | Only roles permitted to search contractors |
| Any arbitrary DN | No mapping | Reject |

The mapping must be **owned by trusted code/configuration**, not taken from a client-sent object map. Choosing the **STAFF** enum does not prove the user is permitted to search STAFF; verify permissions against the real identity.

### 6.1. An Explicit API Contract

~~~text
Request:
  area = STAFF | CONTRACTORS
  uid  = technical string 1..64 chars,
         per published ASCII pattern

Server:
  identity obtained from authentication middleware
  verify identity has permission to search area
  select base DN from fixed map
  scope = SUBTREE (reviewed and approved for use case)
  filter = (&(objectClass=person)(uid=<bound value>))
  attributes = uid, cn, mail
  limit = 50 results
  time budget = 2 seconds per LDAP/JNDI mechanism
~~~

This is an illustrative contract. For an application searching only direct members of an OU, **ONELEVEL_SCOPE** may fit better than **SUBTREE_SCOPE**. When looking up one specific DN, **OBJECT_SCOPE** can narrow scope further.

### 6.2. Search Base Is Configuration, Not Identity Data

Do not pick a base automatically by extracting an OU from a username, email address, or an unverified **department** field. Per-tenant configuration may live in a database, yet it should come only from an administrative configuration flow; never treat it like ordinary business input.

When multi-tenancy is partitioned by OU, tenant permissions must specify which OUs are permitted, rather than merely checking whether a DN shares the suffix **dc=example,dc=org**.

## 7. Java JNDI Example: Trusted Base, Parameterized Filter

This example uses Java 17 and **`javax.naming.directory`** APIs to look up a UID inside a server-mapped branch. **`DirectoryAccess`** represents an authorization decision provided by the application layer after authentication; it is not a request field.

~~~java
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.regex.Pattern;

public final class DirectorySearchService {

    public enum DirectoryArea {
        STAFF, CONTRACTORS
    }

    public interface DirectoryAccess {
        boolean maySearch(DirectoryArea area);
    }

    public record DirectoryUser(
        String uid,
        String commonName,
        String mail
    ) {}

    private static final Map<DirectoryArea, String> BASE_DNS = Map.of(
        DirectoryArea.STAFF,
        "ou=staff,ou=people,dc=example,dc=org",
        DirectoryArea.CONTRACTORS,
        "ou=contractors,ou=people,dc=example,dc=org"
    );

    private static final Pattern UID_PATTERN =
        Pattern.compile("[A-Za-z0-9._-]{1,64}");

    public List<DirectoryUser> searchByUid(
        DirContext directory,
        DirectoryAccess access,
        DirectoryArea area,
        String uid
    ) throws NamingException {
        Objects.requireNonNull(directory);
        Objects.requireNonNull(access);
        Objects.requireNonNull(area);

        if (!access.maySearch(area)) {
            throw new SecurityException("Directory area not permitted");
        }

        if (uid == null || !UID_PATTERN.matcher(uid).matches()) {
            throw new IllegalArgumentException("Invalid uid");
        }

        String baseDn = BASE_DNS.get(area);
        if (baseDn == null) {
            throw new IllegalArgumentException("Unsupported directory area");
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(
            new String[] { "uid", "cn", "mail" }
        );
        controls.setCountLimit(50);
        controls.setTimeLimit(2000);

        // {0} is a JNDI search filter API parameter, not an
        // SQL placeholder. The provider handles filter arguments.
        String filter = "(&(objectClass=person)(uid={0}))";

        NamingEnumeration<SearchResult> results =
            directory.search(
                baseDn,
                filter,
                new Object[] { uid },
                controls
            );

        List<DirectoryUser> users = new ArrayList<>();
        try {
            while (results.hasMore()) {
                SearchResult entry = results.next();
                Attributes attributes = entry.getAttributes();

                users.add(new DirectoryUser(
                    readText(attributes, "uid"),
                    readText(attributes, "cn"),
                    readText(attributes, "mail")
                ));
            }
        } finally {
            results.close();
        }

        return users;
    }

    private static String readText(
        Attributes attributes,
        String attributeName
    ) throws NamingException {
        Attribute attribute = attributes.get(attributeName);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }

        Object value = attribute.get();
        return value instanceof String ? (String) value : null;
    }
}
~~~

### 7.1. Layer-by-Layer Defense Analysis

**Base DN:** No **`baseDn`** parameter from the HTTP request. **`area`** is a defined enum, and the mapping selects the DN from fixed configuration.

**Authorization:** **`access.maySearch(area)`** runs before the search command. In a real application, implementers must use an authenticated identity/scope. If a user may view STAFF but not CONTRACTORS, the same UID search filter still cannot grant permission to search contractors.

**Filter:** The filter string is hardcoded. The **`{0}`** placeholder is JNDI's filter argument mechanism in **`DirContext.search(filterExpr, filterArgs, controls)`**. This API is designed to handle argument values in the LDAP filter context rather than forcing developers to concatenate strings.

**UID:** A narrow ASCII pattern fits examples like **technical account IDs**. For human names or directories supporting Unicode, policy may be broader; even when UID allows special characters, filter binding must be preserved. Never treat a UID regex as the primary anti-injection control.

**Scope:** **`SUBTREE_SCOPE`** is fixed per use case. Switch to **`ONELEVEL_SCOPE`** or **`OBJECT_SCOPE`** only when business logic warrants it and impact is verified.

**Attributes:** Only **`uid`**, **`cn`**, **`mail`** are requested. The LDAP account must also have ACLs blocking sensitive attributes; a returning-attributes list does not replace server permissions.

**Resource limits:** **`setCountLimit(50)`** and **`setTimeLimit(2000)`** request limits at the JNDI search level per provider. This is a load-reduction layer, not a guarantee that every operation on every LDAP server always stops at exactly 50 entries or 2 seconds. Configure appropriate server-side limits, rate limits, and connection timeouts.

**Resource management:** **`NamingEnumeration`** is closed in `finally`. The **`DirContext`** connection is managed by the caller and must be closed or returned to the pool properly; this example does not model connection lifecycle.

**Lesson scope:** TLS connections, bind credentials, referral policy, logging, and error translation are not included here. Those parts must be designed separately for production environments.

### 7.2. Note on Placeholders in JNDI

**`{0}`** is syntax specific to the search API taking **`filterExpr + filterArgs`**. Do not assume every LDAP library supports the same placeholder. If a library lacks filter argument binding, use a structured filter-building API or a verified RFC 4515 filter-value escape function.

Just like **SQL parameterization**, never use placeholders to substitute an entire **filter grammar** fragment or an arbitrary attribute name. Those structural parts must be decided by the server.

## 8. When Dynamic RDNs Must Be Built, Use Context-Appropriate Builders

Some systems genuinely need to build a base under a trusted suffix for dynamically registered organizations. In that case, distinguish:

1. **The RDN value encoded into a DN component**;
2. **Whether this organization/branch belongs to the user's permissions**.

Java has **`javax.naming.ldap.Rdn`** and **`LdapName`** for working with distinguished names. Example:

~~~java
import javax.naming.ldap.Rdn;

String departmentName = validatedDepartmentName;

// Converts the OU value into an RDN without manually concatenating
// DN metacharacters from raw input.
String departmentRdn = new Rdn(
    "ou",
    departmentName
).toString();

String baseDn = departmentRdn
    + ",ou=departments,dc=example,dc=org";
~~~

This example builds the RDN via API and attaches it to a **server-owned** suffix. It **does not** prove the user is permitted to search that department. **`validatedDepartmentName`** must still be checked against a valid list of departments authorized for the user, not merely validated for format.

In real applications, DN construction can use **`LdapName`** or a provider-appropriate DN builder to avoid canonicalization/escaping bugs when joining multiple RDNs. Never use filesystem path libraries or filter escaping to assemble a DN.

### 8.1. Why Not Check Using `startsWith`/`endsWith` Strings?

DNs have their own structure and representation rules: components can be escaped, some attributes/values have custom matching rules, and string representations of two equivalent DNs may not match byte-for-byte.

A check like:

~~~java
// DO NOT use as proof of authorization.
boolean isAllowed = requestedBaseDn.endsWith(
    "dc=example,dc=org"
);
~~~

does not confirm the right tenant branch, RDN relationship, or user permissions. If evaluating relationships between DNs is unavoidable, parse using a DN API and enforce an explicit **directory tree + authorization** policy; for features with a finite set of areas, mapping enum → fixed DN remains easier to verify.

## 9. Search Scope, Aliases, and Referrals: Real Scope Can Be More Complex Than a DN

LDAP servers and client libraries may support **alias entries** and **referrals**. These mechanisms can affect which entries or servers a search touches.

### 9.1. Alias Dereferencing

An alias can point to another entry. When the client/server is configured to dereference aliases, a search can carry different semantics than simply looking at the DN path visible in the tree. Explicitly define whether aliases are dereferenced, in which operations, and whether out-of-scope targets are accepted.

Do not assume **`SUBTREE_SCOPE`** with an allowed base always guarantees all returned data lies directly inside that subtree from a string perspective. Result verification and authorization must follow directory server/provider semantics.

### 9.2. Referral Chasing

An LDAP server can return a **referral** pointing the client elsewhere in the directory system. If a client automatically chases referrals to untrusted endpoints, risks arise:

- Searches exceeding the original administrative boundary;
- Sending query data or credentials unexpectedly;
- Increased connection count, network load, latency, or hard-to-control errors;
- Altering the data boundary the API is permitted to see.

Define an explicit **referral policy**: do not chase referrals if unnecessary, or allow only endpoints on an allowlist using TLS and appropriate credentials/authorization. Actual behavior depends on the LDAP server and client library.

### 9.3. Naming Contexts and Directory Federation

An organization may have multiple naming contexts such as **dc=example,dc=org**, **dc=partner,dc=example,dc=org**, or separate per-tenant LDAP servers. The search base does not automatically choose the endpoint or credentials: the application must select the right connection and data policy.

With federated directories, each branch/endpoint must be explicitly authorized rather than letting clients send an arbitrary DN or LDAP URL and automatically search across the whole system.

## 10. Access Rights, Bind Accounts, and Tenant Isolation

An LDAP search can be syntactically safe and still leak information if the connection account holds overly broad permissions or the API omits authorization checks.

### 10.1. LDAP Read Accounts Need Least Privilege

A user-lookup application typically needs read access only to certain entries and attributes. Never default to directory administrator for every request.

Design for:

- A dedicated search account with ACLs limiting branches and attributes;
- Connections protected by LDAPS or StartTLS appropriate to the server, with certificate verification;
- Never logging bind passwords, tokens, or sensitive information;
- Safely managed timeouts, connections, and connection pools;
- Separating read operations from directory write/modify/delete operations.

In particular, a directory lookup API should never hold permissions to alter group membership or read credential material.

### 10.2. Searching Does Not Authenticate Identity

A result **`uid=alice`** found in LDAP **does not prove the API caller is Alice**. A search filter only selects entries; authentication may involve a bind or another trusted identity mechanism. Never accept a client-supplied **`uid`**, **`mail`**, or **`memberOf`** field as proof of privilege.

Even when LDAP is used for authentication, application authorization must still check roles/groups/scope from trusted sources, validity windows, and product-specific policies.

### 10.3. OU-Based Multi-Tenancy

Suppose two tenants have separate OUs:

~~~text
ou=tenant-a,ou=customers,dc=example,dc=org
ou=tenant-b,ou=customers,dc=example,dc=org
~~~

A Tenant A user must not be allowed to select Tenant B's base simply because both sit under the **`dc=example,dc=org`** suffix. The mapping must be looked up from the **authenticated tenant**, never taken verbatim from a JSON body.

One design pattern:

~~~text
authenticatedPrincipal
  -> authorizedTenantIds
  -> verified tenantId
  -> server-managed LDAP connection/base DN
  -> fixed scope and filter
~~~

If a single LDAP account serves multiple tenants, application-level privilege boundaries are especially critical; add directory-side ACLs as well when architecture permits.

## 11. Search Base and Search Filter Must Be Protected Independently

Many bugs stem from fixing one part properly and assuming the whole query is safe.

| Scenario | Search Base | Filter | Remaining Risk |
| --- | --- | --- | --- |
| Fixed base, concatenated filter | Trusted | Vulnerable to injection | Filter grammar can be manipulated |
| Client-supplied base, escaped filter | Untrusted | Safe for filter chars | Searches outside permitted region |
| Both base and filter fixed | Trusted | Trusted | Still must verify permissions, scope, attributes |
| Base mapped by enum, filter uses argument binding | Allowlisted | Values bound | Better design; still requires ACLs/authorization |
| Narrow base, arbitrary scope | Trusted | May be valid | Scope alters traversal region |
| Narrow base, unrestricted referrals | Trusted | May be valid | Can access out-of-policy endpoints/entries |

**There is no single "`sanitizeLDAP()`" function** that simultaneously secures DNs, filters, scopes, LDAP URLs, credentials, and permissions. Each field has its own grammar and security responsibility.

### 11.1. Filter Flaws Can Compound a Broad Base

Suppose an application searches under base **dc=example,dc=org** and lets clients influence the **`(uid=...)`** filter. If the filter is built via concatenation, a value with filter characters can broaden the result set. Using a narrower base shrinks the blast radius, yet **does not fix the injection root cause**.

Conversely, a server-built, parameter-bound filter still must not be executed under base **ou=executives,...** simply because the client sent that branch name.

## 12. Result Limits and Search Cost

LDAP searches can impose significant load when the base is too broad, scope is subtree, filters fail to use indexes, or attributes are large. Beyond data exposure, this is a performance and DoS issue.

| Component | Risk | Control |
| --- | --- | --- |
| Search base | Too broad or outside permitted region | Server allowlist, area/tenant authorization |
| Scope | Subtree instead of onelevel | Fixed scope per use case |
| Filter | Broad wildcards/ORs, unindexed attributes | Fixed filter template, value binding, verify indexes |
| Requested attributes | Returning excessive fields or large payloads | Fetch only needed attributes, directory ACLs |
| Result count | Returning thousands of entries | Count limit, quota-bounded paging |
| Search time | Slow queries, referral loops | Client/server time limits, referral restrictions |
| Connections | High concurrent request volume | Pooling, rate limits, concurrency limits |
| Client payload | Oversized UID/filter values | Byte/string length, schema, and parser limits |

The LDAP server may enforce **`sizeLimit`** and **`timeLimit`** independently. Clients also have their own limits. Never treat a JNDI count/time setting as a hard guarantee across all providers, referrals, or post-receipt processing.

### 12.1. Paging Does Not Make an Unauthorized Query Safe

When browsing a large directory is needed, LDAP paged results can be used via the appropriate API/provider. However, paging only splits results into chunks; it does not stop traversal of an entire directory region if base/scope is too broad. Permissions, quotas, time limits, and total fetched-entry caps are still needed.

### 12.2. Do Not Log DNs and Filters Arbitrarily

DNs, `uid`s, and attributes can contain HR info, organizational structure, or account names. Logs should include request ID, error code, authorized area, query duration, and returned entry count per policy. Never log bind passwords, credentials, full results, or filters containing sensitive data unnecessarily.

Error messages returned to clients must also avoid exposing sensitive base DN details, directory topology, credentials, or stack traces.

## 13. Handling Errors Without Expanding Privileges

In practice, LDAP searches can encounter:

- **No such object**: base DN does not exist or is inaccessible depending on server context;
- **Insufficient access rights**: credentials lack permission;
- **Size limit exceeded** or **time limit exceeded**;
- Referrals, dropped connections, TLS/certificate errors;
- Invalid filter or unsupported attributes;
- Resource not found within permitted region.

Never automatically switch to a broader base DN on error. If a search in **ou=staff** returns zero results, that is no reason to retry **dc=example,dc=org** with broader reach.

### 13.1. Distinguishing Input Errors from Infrastructure Errors

- **Invalid area or `uid` schema:** reject at the API before calling the directory.
- **No permission to search area:** return an appropriate authorization error without leaking DN config details.
- **Entry not found:** return empty results or a controlled business message.
- **Directory unavailable/time limit:** handle as an infrastructure error with bounded retry if appropriate; never fall back to an unauthorized server or base.
- **Out-of-allowlist referral:** block or handle per connection policy; never chase automatically.

An authentication application must never turn a **temporary LDAP error** into "login succeeded" or grant temporary privileges without an explicit safety policy.

## 14. Testing LDAP Search Base

Testing must cover **which tree region is actually searched**, not merely whether filters are properly escaped. Use an isolated test directory with sample OUs/entries and distinct permissions.

### 14.1. Sample Data Tree

~~~text
dc=example,dc=org
└── ou=people
    ├── ou=staff
    │   ├── uid=alice
    │   ├── uid=bob
    │   └── ou=archived
    │       └── uid=former-user
    └── ou=contractors
        └── uid=carol
~~~

Prepare two principals:

- **StaffSearcher** may search the STAFF branch, not CONTRACTORS.
- **ContractorSearcher** may search the CONTRACTORS branch, not STAFF.

If the product allows an admin role to search both branches, test admin separately and verify that role actually holds the corresponding privilege, rather than letting any user choose any enum.

### 14.2. Testing Matrix

| Case | Input / Scenario | Expected Result |
| --- | --- | --- |
| Valid base | area=STAFF, uid=alice | Searches only inside staff OU with proper permissions |
| Invalid area enum | area=EXECUTIVES | Rejected before LDAP call |
| Cross-privilege area | ContractorSearcher selects STAFF | Rejected by authorization |
| Client-supplied DN | Out-of-schema **`baseDn`** field | Rejected / ignored |
| Broad search root | Client tries selecting **dc=example,dc=org** | Server-mapped base remains unchanged |
| Arbitrary scope | Client sends **`scope=SUBTREE`** when disallowed | Fixed scope remains unchanged |
| Filter special characters | `uid` with **\***, **(**, **)**, **\\** | Bound/escaped per filter context; never widens filter |
| DN special characters | OU value containing comma or plus sign | RDN handled accurately or rejected per policy |
| Nested entry | `uid=former-user` in archived | Included or excluded per designed ONELEVEL/SUBTREE |
| Sensitive attributes | Client requests unpublished attribute | Out-of-policy attributes never returned |
| Referral | Directory returns referral to another endpoint | Not chased outside allowlist/referral policy |
| Alias | Alias entry points outside intended region | No out-of-policy data leaked |
| Not found | UID absent in permitted base | Does not automatically fall back to broad base |
| Oversized data | UID exceeds limit / unknown field | Schema rejects before LDAP |
| Overly broad query | High volume or low-selectivity filter | Count/time/rate limits protect resources |
| Multi-tenant | Tenant A user tries searching Tenant B | Cannot access Region B |
| Saved DN/filter | Pre-saved config from partner/user | Revalidated per policy at consumer |

### 14.3. Testing Filter Arguments in JNDI

A worthwhile test is calling **`DirContext.search(baseDn, filterExpr, filterArgs, controls)`** with UIDs containing filter special characters in a test environment if the schema allows them. Results must match literal values without turning the search filter into an arbitrary wildcard/OR.

For technical UIDs using a narrow ASCII allowlist as in Section 7, those characters are rejected by the schema; test the library binding layer separately if the app has fields supporting Unicode names or special punctuation.

Never replace LDAP server testing with a pure string-based unit test when provider/referral/alias behavior affects actual scope.

### 14.4. Testing Permissions and Invariants

Invariants to assert:

1. **Every executed `searchBase` is in the configured map**, never verbatim from input.
2. **Scope** only uses published choices per feature.
3. **Filter attributes** and operators are defined by the application, while values are properly bound/escaped.
4. **Tenant/area authorization** executes before the LDAP search.
5. **No base expansion occurs on `noSuchObject`, zero results, or timeout**.
6. **No out-of-privilege data/attributes are returned** under either application or directory rules.
7. **Referrals/aliases** never route queries to unauthorized endpoints or data regions.
8. Time, entry-count, and connection limits hold under abnormal inputs.

## 15. Common Mistakes

### "Escaping the filter is enough to protect LDAP search"

Incorrect. Filter escaping addresses **filter value syntax**. Search base DN and scope are separate components of a search request; they must be chosen by application code and authorization.

### "A Base DN is path-like so just call `normalize()`"

Incorrect. LDAP DNs have dedicated RDN/escaping/matching rules; they are not filesystem paths. Use a dedicated DN API if DN structure manipulation is required.

### "The DN is escaped so the user has permission to search that branch"

Incorrect. Escaping makes a DN syntactically valid; authorization decides who may search which branch and which attributes are returned.

### "SUBTREE is always better because it finds everything easily"

Not necessarily. SUBTREE can include archived child entries and data outside the use case. Pick **ONELEVEL** or **OBJECT** when appropriate, and SUBTREE only when business logic truly needs it.

### "If search fails, retry at the broadest base"

Dangerous. Falling back from a permitted area to the whole directory can break authorization boundaries. Infrastructure errors should be handled as errors without altering query scope.

### "Returning fewer attributes removes the need for ACLs"

Incorrect. Requested attributes reduce returned data, yet the LDAP account might still hold broad read rights and other endpoints could be misconfigured. ACLs and least-privilege service accounts are required.

### "Any entry with a matching `uid` proves the user is authenticated"

Incorrect. Search only identifies records matching a filter. Authentication and authorization are separate processes and cannot be inferred from finding a DN.

### "`startsWith`/`endsWith` on DN strings suffices to prove containment"

Model-unsafe. DNs must be parsed by structure, matching rules, and server policy. For finite business choices, mapping an enum to a fixed base DN is easier to control.

### "A `baseDN` saved in the database is definitely trustworthy"

Not necessarily. If the record originated from a user, partner, or uncontrolled configuration flow, consumers must still verify permissions and mappings. This is a **second-order injection/structure abuse** risk when data saved earlier as a value is later used to control searches.

## 16. Design and Code Review Checklist

- [ ] Clearly separated **search base**, **scope**, **filter**, **requested attributes**, and **LDAP endpoint**.
- [ ] Base DN comes solely from trusted code/config or controlled mappings; raw `baseDN` is never accepted from clients.
- [ ] Every area/tenant choice enforces authorization against a trusted identity.
- [ ] Search scope is chosen per use case; never defaults to expanding subtree or falling back to a broad base.
- [ ] Filter values use argument binding APIs or RFC 4515 escaping.
- [ ] When dynamic RDNs/DNs must be built, RFC 4514 DN/RDN builders are used with separate permission checks.
- [ ] A single sanitizer is never shared across filters, DNs, LDAP URLs, SQL, HTML, and shell.
- [ ] Attribute names, filter operators, attribute lists, and LDAP URLs are never taken arbitrarily from requests.
- [ ] Clear policies govern aliases, referrals, endpoints, and TLS.
- [ ] LDAP accounts have least privilege; directory admin is never used for routine searches.
- [ ] Entry count, duration, input size, concurrency, and rate are bounded; indexes/performance are checked.
- [ ] Searches never automatically retry on a broader base upon no result/`noSuchObject`/timeout.
- [ ] LDAP results are still encoded when displayed or passed to other sinks.
- [ ] Integration tests cover distinct OUs/tenants/roles and filter/DN special characters.
- [ ] Saved searches/configs and queue consumers are revalidated before executing LDAP queries.

## 17. Self-Assessment Questions

**Question 1.** How does a search base DN differ from an LDAP search filter?

**Answer:** The base DN defines the root node of the search region; scope defines depth; the filter selects entries matching conditions within that region. They are three distinct components of a search request.

**Question 2.** An application escapes UID per RFC 4515, yet still takes **`baseDn`** directly from the client. Is it fully protected against LDAP injection?

**Answer:** No. The filter value may be syntactically safe, yet the client still controls search placement and can pick unauthorized regions. The base must be determined server-side via mapping and authorization.

**Question 3.** When base is **ou=staff**, what is the difference between ONELEVEL and SUBTREE?

**Answer:** ONELEVEL examines only direct child entries, excluding the base. SUBTREE examines the base and all descendants, including entries nested inside child OUs like archived.

**Question 4.** Why can't an LDAP filter escape function be used for **`cn=Doe, Jane`** inside a DN?

**Answer:** LDAP filters and DNs/RDNs have different grammars. Commas in an RDN must be encoded per DN syntax such as **`cn=Doe\, Jane`**, rather than applying filter escaping as a generic rule.

**Question 5.** An application uses **`Rdn`** to build a DN from a user's department name. Can authorization be skipped?

**Answer:** No. `Rdn` builds proper DN structure, yet does not decide whether the user may search that department. Area/tenant permissions must still be verified.

**Question 6.** Why can automatically following LDAP referrals be a security risk?

**Answer:** Referrals can direct queries to another endpoint or naming context, changing where data and credentials go. An explicit policy is needed: block, or follow only trusted endpoints with connection protection and corresponding authorization.

**Question 7.** An LDAP query uses a narrow base and fixed filter, yet the connection account can read all sensitive attributes. Is that secure enough?

**Answer:** No. A least-privilege service account, appropriate requested attributes, directory ACLs, and application-level authorization are needed. Base/filter cannot replace those layers.

**Question 8.** Searching the staff OU finds no UID; the system automatically retries at **dc=example,dc=org**. What is the problem?

**Answer:** The fallback expands the search region without a fresh authorization decision. This can expose entries outside the permitted area and create heavy load. Return empty results or an error per contract instead of widening the base.

**Question 9.** Why should **`endsWith("dc=example,dc=org")`** not be used as proof that a DN belongs to Tenant A?

**Answer:** A shared suffix only shows the string representations share an ending, not that the entry sits inside Tenant A's OU or is authorized. DNs have distinct syntax/matching semantics; explicit tenant-to-base mapping and authorization are far more reliable.

## Conclusion

**The LDAP search base defines where searching happens, search scope determines breadth, and search filters decide which entries match.** Preventing LDAP injection goes beyond escaping filter characters: the application must control **base DN, scope, attribute lists, and endpoints** using server-owned structures tied to user/tenant authorization. When dynamic data must be handled, use context-appropriate APIs for **DNs/RDNs** and **filter assertion values**, never mixing RFC 4514 with RFC 4515. Combine least-privilege ACLs, referral policies, query limits, and integration tests so that even a syntactically valid search sees only the data the caller is genuinely authorized to access.
