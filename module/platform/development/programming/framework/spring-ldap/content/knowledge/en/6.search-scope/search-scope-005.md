# SearchControls and choosing the right scope

## Learning objectives

After this lesson, you will be able to:

- Distinguish the three LDAP search scopes: **base object**, **single level**, and **whole subtree**; map them to JNDI `SearchControls` constants.
- Determine exactly which entries can be evaluated when changing the **search base**, **search scope**, and **LDAP filter**.
- Use `javax.naming.directory.SearchControls` with `LdapTemplate` in Spring LDAP to control scope, result count, search time limit, and returning attributes.
- Recognize bugs such as missing users in nested OUs, overly broad searches, duplicated base DNs, and misusing scope in authentication or group lookups.
- Understand the limits of `countLimit`, `timeLimit`, and paging; accurately evaluate performance, access permissions, TLS/pooling, and test outcomes.

This lesson belongs to the **Search scope** chapter in the **SPRING_LDAP** module. The module uses components such as `ContextSource`, `LdapTemplate`, `LdapClient`, and ODM to work with a directory. Among them, **`SearchControls` is the standard JNDI class** used to describe how a search operation should be executed, especially the scope that the LDAP server must evaluate.

## 1. An LDAP search always involves three independent decisions

An LDAP search request is not just a filter. Conceptually, you must define:

1. **Search base**: the DN of the entry acting as the search root, such as `ou=people,dc=example,dc=org`.
2. **Search scope**: only the base entry, only direct children, or the entire subtree starting from the base.
3. **Search filter**: which conditions entries within that scope must satisfy, e.g., `(objectClass=inetOrgPerson)`.

The search base locates **where to start**; scope picks **the depth evaluated**; filter picks **qualifying entries**. Beyond these three factors, there are also time/count limits and the list of returning attributes.

~~~mermaid
flowchart LR
    Base["Search base<br/>ou=people,dc=example,dc=org"]
    Scope["Search scope<br/>OBJECT / ONELEVEL / SUBTREE"]
    Filter["LDAP filter<br/>(objectClass=inetOrgPerson)"]
    Results["Search results"]
    Base --> Scope --> Filter --> Results
~~~

Using a selective filter cannot compensate for choosing the wrong scope. If an entry falls outside the scope, the server will not evaluate that entry even if every one of its attributes matches the filter.

## 2. Example directory tree

Consider an illustrative LDAP directory:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   ├── uid=binh
│   └── ou=engineering
│       └── uid=chi
└── ou=groups
    └── cn=developers
~~~

The corresponding full DNs of the entries are:

~~~text
dc=example,dc=org
ou=people,dc=example,dc=org
uid=an,ou=people,dc=example,dc=org
uid=binh,ou=people,dc=example,dc=org
ou=engineering,ou=people,dc=example,dc=org
uid=chi,ou=engineering,ou=people,dc=example,dc=org
ou=groups,dc=example,dc=org
cn=developers,ou=groups,dc=example,dc=org
~~~

Assume:

- `ou=people` and `ou=engineering` have `objectClass=organizationalUnit`.
- `uid=an`, `uid=binh`, and `uid=chi` have `objectClass=inetOrgPerson`.
- `ou=groups` contains the group entry `cn=developers`.

Set the **search base** to:

~~~text
ou=people,dc=example,dc=org
~~~

With the same filter `(objectClass=*)`, the three scopes create the following candidate ranges:

| Scope | Entries eligible for evaluation under base `ou=people` | Evaluates base itself? | Evaluates multi-level child OUs? |
| --- | --- | --- | --- |
| **OBJECT** | `ou=people` | Yes | No |
| **ONELEVEL** | `uid=an`, `uid=binh`, `ou=engineering` | No | No; direct children only |
| **SUBTREE** | `ou=people`, `uid=an`, `uid=binh`, `ou=engineering`, `uid=chi` | Yes | Yes |

The entry `cn=developers,ou=groups,...` **does not lie under the search base**, so it is not evaluated under any scope in the table.

If we change the filter to `(objectClass=inetOrgPerson)` while **keeping the same base** as above:

| Scope | Result on the sample data | Explanation |
| --- | --- | --- |
| OBJECT | No entries | `ou=people` is an organizational unit, not a person |
| ONELEVEL | `uid=an`, `uid=binh` | Both users are direct children |
| SUBTREE | `uid=an`, `uid=binh`, `uid=chi` | Includes the employee inside `ou=engineering` |

This is the most important example: **ONELEVEL misses `uid=chi` even though the filter is right**. Not because the filter handled `uid=chi` incorrectly, but because this entry lies more than one level deeper than the base.

## 3. Three search scopes in LDAP and JNDI

### 3.1. OBJECT_SCOPE: only the entry at the search base

In the LDAP protocol (RFC 4511), the `baseObject` scope requests inspecting only the entry designated by the search base. In Java JNDI:

~~~java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.OBJECT_SCOPE);
~~~

For example, with search base `uid=an,ou=people,dc=example,dc=org` and filter `(objectClass=inetOrgPerson)`: the server evaluates only entry `uid=an`.

**Use when:**

- You already know a specific DN and want to check a condition on that entry itself.
- You want to fetch some attributes of an identified entry via an LDAP search rather than a different lookup call.
- You are verifying whether the entry at the base satisfies a filter.

For tasks that **only need to read an entry with a known DN**, `LdapTemplate.lookup(...)` is usually more direct and readable. `OBJECT_SCOPE` is useful when you still need to apply an LDAP filter to that entry.

OBJECT does not mean "always returns one result" regardless of the filter: if the entry at the base does not match the filter, the result is **0 entries**. If the base DN does not exist or the user lacks proper access permissions, the server may return an error or an ACL-affected response; do not automatically treat every situation as "no match."

### 3.2. ONELEVEL_SCOPE: only direct child entries

The LDAP protocol calls this scope `singleLevel`. In JNDI:

~~~java
controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
~~~

With base `ou=people`, ONELEVEL evaluates `uid=an`, `uid=binh`, and `ou=engineering`. It **does not evaluate** `ou=people` itself or `uid=chi` inside `ou=engineering`.

**Use when:**

- Data is organized **flat**, such as all employees placed directly inside `ou=people`.
- You only need to list child OUs, child groups, or direct child entries.
- You want to keep the scope small and have verified the directory structure.

Do not assume ONELEVEL means "find all employees." Many directories split users into `ou=engineering`, `ou=finance`, `ou=hr`, or location-based branches; ONELEVEL at the `ou=people` level can return **missing users**.

### 3.3. SUBTREE_SCOPE: the base and all descendant entries

The LDAP protocol calls this `wholeSubtree`. In JNDI:

~~~java
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
~~~

With base `ou=people`, SUBTREE evaluates `ou=people`, its direct children, and every level beneath. It includes `uid=chi` inside `ou=engineering`.

**Use when:**

- Users/groups are organized across multiple child OUs.
- The business requirement is to search across an entire subtree.
- You cannot guarantee data stays at one fixed level and need to cover the entire valid branch.

SUBTREE on a base that is too high (e.g., all of `dc=example,dc=org`) can touch very many entries, incurring index, CPU, I/O, ACL, bandwidth, and object allocation costs. However, **SUBTREE does not automatically mean a full scan**: the server can use indexes to narrow candidate entries according to the filter.

## 4. SearchControls: the object holding search options

`SearchControls` resides in the Java package:

~~~java
import javax.naming.directory.SearchControls;
~~~

This is a **standard JNDI** class, not a Spring LDAP-only class. Important methods include:

| Option | JNDI API | Meaning |
| --- | --- | --- |
| Scope | `setSearchScope(int)` | `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, or `SUBTREE_SCOPE` |
| Entry limit | `setCountLimit(long)` | Maximum number of returned entries requested by the client |
| Time limit | `setTimeLimit(int)` | Maximum time for the search operation per JNDI, in milliseconds |
| Returning attributes | `setReturningAttributes(String[])` | Requests only the attributes the application needs |
| Returning object flag | `setReturningObjFlag(boolean)` | Relates to how JNDI returns objects bound to entries; not schema/filter control |
| Dereference JNDI link | `setDerefLinkFlag(boolean)` | How JNDI links are handled; should not be confused with all LDAP alias/referral mechanisms |

### 4.1. Explicit configuration example

~~~java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setCountLimit(100);
controls.setTimeLimit(2_000); // milliseconds
controls.setReturningAttributes(new String[] {
    "uid", "cn", "mail"
});
~~~

Meaning:

- Search from the base and across child OUs.
- Request at most 100 entries for this search.
- Request a search time limit of 2,000 ms.
- Fetch only `uid`, `cn`, and `mail`, instead of all default attributes of the results.

When a query returns thousands of entries, reducing the attribute list can significantly cut network transfer size and Java mapping overhead.

### 4.2. Defaults to know, though explicit setting is better

With the default constructor `new SearchControls()`, JNDI sets **ONELEVEL_SCOPE**, `countLimit = 0`, and `timeLimit = 0`; zero values for both limits indicate no corresponding client-side limit is requested. `returningAttributes = null` requests the default attribute set (typically user attributes under LDAP semantics); operational attributes (*operational attributes*) are not necessarily returned automatically.

Therefore, do not infer from identical filters that searches cover the same tree if one place uses `new SearchControls()` while another sets `SUBTREE_SCOPE`.

**Good practice:** write the scope explicitly in code when business semantics depend on it, rather than relying on defaults.

### 4.3. `null` and an empty array in returningAttributes are not the same

~~~java
controls.setReturningAttributes(null);
~~~

Usually indicates requesting the server/provider's default attribute set.

~~~java
controls.setReturningAttributes(new String[0]);
~~~

Requests **returning no attributes** in the results (per the JNDI contract), even though entries can still be returned if they match the filter.

~~~java
controls.setReturningAttributes(new String[] {"uid", "cn"});
~~~

Requests only these two attribute descriptions. If your mapper reads `mail` without requesting `mail`, `attrs.get("mail")` may be `null`. The returning attribute list must match the data the mapper actually uses.

Note: some LDAP servers have specific rules regarding operational attributes, ACLs, and attribute options. `returningAttributes` does not bypass read ACLs; requesting an attribute does not guarantee the server will return it.

### 4.4. Limits do not guarantee "complete" results

`setCountLimit(100)` does not mean **the whole directory has at most 100 matching entries**. It is only a return limit requested for the search. Server-side limits or ACL policies may cause fewer results. When limits are exceeded, JNDI/Spring LDAP may throw a corresponding exception or return partial responses depending on the server/provider.

`setTimeLimit(2_000)` also does not turn an expensive filter into a fast one: upon expiration, the operation may be aborted or throw `TimeLimitExceededException`. TCP connect timeout, TLS handshake, socket read timeout, server-side time limit, and JNDI search time limit are **different kinds of limits**.

Never interpret an "empty returned array" or "only 100 results returned" as proof that the server holds no further matching entries.

## 5. Spring LDAP: applying SearchControls via LdapTemplate

Spring LDAP wraps JNDI operations to manage contexts, result mapping, and error handling. Common API:

~~~java
ldapTemplate.search(
    "ou=people",             // Relative search base
    "(objectClass=inetOrgPerson)",
    controls,
    mapper
);
~~~

To illustrate fully, suppose the application configures `ContextSource` with base `dc=example,dc=org` and has directory lookup permissions:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=directory-reader,ou=services,dc=example,dc=org
    # spring.ldap.password is supplied from the secret management system.
~~~

With this base, `"ou=people"` in `LdapTemplate.search(...)` is a DN **relative to** `dc=example,dc=org`; the effective operation targets `ou=people,dc=example,dc=org`.

### 5.1. Lookup service with explicit scope

~~~java
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.stereotype.Service;

@Service
public class DirectorySearchService {
    private final LdapTemplate ldapTemplate;

    public DirectorySearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record PersonView(String uid, String commonName) {}

    public List<PersonView> findPeopleByUidInSubtree(String uid) {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setCountLimit(50);
        controls.setTimeLimit(2_000);
        controls.setReturningAttributes(new String[] {"uid", "cn"});

        String filter = new EqualsFilter("uid", uid).encode();

        return ldapTemplate.search(
            "ou=people",
            filter,
            controls,
            (AttributesMapper<PersonView>) attributes -> {
                Attribute uidAttr = attributes.get("uid");
                Attribute cnAttr = attributes.get("cn");
                if (uidAttr == null || cnAttr == null) {
                    throw new IllegalStateException(
                        "LDAP entry is missing the uid or cn attribute"
                    );
                }
                return new PersonView(
                    (String) uidAttr.get(),
                    (String) cnAttr.get()
                );
            }
        );
    }
}
~~~

In the example:

- `SUBTREE_SCOPE` covers users inside `ou=engineering` beneath `ou=people` as well.
- `EqualsFilter` encodes the input `uid` value according to LDAP filter syntax. This is an **equality** match, so `*` characters inside `uid` are not turned into wildcards.
- `setReturningAttributes` provides the exact two attributes used by the mapper.
- `setCountLimit` and `setTimeLimit` are resource-protection bounds, not guarantees of uniqueness or completeness.
- If the server does not return `uid` or `cn` due to schema/ACL, the mapper throws a clear error; in a real application you can design a result type that permits missing attributes per business requirements.

In a standard directory, searching by `uid` can yield duplicates if no uniqueness constraint exists; the code returns a list because it **does not assume** exactly one person is found.

### 5.2. Changing scope without changing the filter

Keep the method above and change:

~~~java
controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
~~~

Now `uid=chi` in the nested OU will no longer be found when the base is `ou=people`, even though the filter `(uid=chi)` is exact and the service account has permission to read that entry. This is a very common bug when the LDAP structure expands with child OUs while the code still assumes users live at a single level.

If you truly only need to inspect a single known DN, you can use:

~~~java
controls.setSearchScope(SearchControls.OBJECT_SCOPE);
~~~

and change the search base to the specific entry's DN, relative to the `ContextSource` base. When the DN is already known and no filter is needed, consider `ldapTemplate.lookup(...)` to express intent more clearly.

### 5.3. Configuring with LdapQueryBuilder: do not confuse with SearchControls

Spring LDAP also provides query APIs such as `LdapQueryBuilder` to build search criteria and query options. Depending on the version, the builder offers ways to set the search base, search scope, limits, and attributes. If you choose that API, keep **search scope management in one consistent place** to avoid divergence across call sites.

`SearchControls` remains the core concept to understand because it appears in JNDI and in `LdapTemplate.search(...)` overloads. `LdapClient` uses a fluent style; check the API of the version in use to set scope/attributes/controls rather than assuming every search call shares the same default scope as JNDI.

## 6. Search base and scope are two orthogonal axes

A common question: "If I already use SUBTREE, do I still need to set the base accurately?" **Yes**. SUBTREE only traverses the tree **beneath the chosen base**.

With `ContextSource.base = dc=example,dc=org`:

| Base passed to Spring LDAP | Scope | Intended scope coverage |
| --- | --- | --- |
| `ou=people` | OBJECT | Only the `ou=people` entry |
| `ou=people` | ONELEVEL | Direct children of `ou=people` |
| `ou=people` | SUBTREE | `ou=people` and all descendants |
| `ou=engineering,ou=people` | SUBTREE | Only the engineering subtree |
| `ou=groups` | SUBTREE | The groups branch, excluding `ou=people` |
| `""` | SUBTREE | Subtree of the **configured base** `dc=example,dc=org`; can be very broad |

If you pass `ou=people,dc=example,dc=org` into an API expecting a name relative to `dc=example,dc=org`, the application may build a path with a **duplicated base**. Distinguish full DNs from relative DNs, especially when multiple `ContextSource` beans exist.

**Never blindly use `""` as the base to "find everything"** in all cases. That can shift the scope from a few hundred entries to hundreds of thousands, increasing latency and the exposed data surface.

## 7. Choosing scope by business requirement

| Requirement | Suggested search base | Suggested scope | Notes |
| --- | --- | --- | --- |
| Check an entry with a known DN | Entry DN | OBJECT | Can use `lookup` if no filter is needed |
| List direct child OUs | Parent OU DN | ONELEVEL | Combine with filter `(objectClass=organizationalUnit)` |
| List employees in a flat OU | `ou=people` | ONELEVEL | Accurate only when every user is a direct child |
| Find employees across nested OUs | `ou=people` | SUBTREE | Use selective filters and appropriate limits |
| Search within one department | `ou=engineering,ou=people` | ONELEVEL or SUBTREE | Choose based on actual department structure |
| Look up application groups | `ou=groups` | ONELEVEL or SUBTREE | Do not mistakenly set base to `ou=people` |
| Search all entries in the organization | `dc=example,dc=org` | SUBTREE | Must control load, permissions, filters, and paging |

**Selection principle:** start from the **smallest branch that covers the required dataset**, then pick the shallowest scope that faithfully reflects the structure. If users can sit deep inside child OUs, SUBTREE is the functionally correct choice; in that case, optimize filters, indexes, and limits instead of forcing ONELEVEL to "run fast."

### 7.1. Is ONELEVEL faster than SUBTREE?

You cannot conclude that from scope alone. ONELEVEL typically touches a smaller area when everything else is equal, yet it can:

- **Miss** entries nested deeper.
- Still be slow if an OU has a huge number of direct children and the filter lacks a helpful index.
- Return incomplete results due to ACLs or server limits.

SUBTREE can perform efficiently when the search base is already narrow, the filter is highly selective, and the server has proper indexes. Real server indexes, caching, backend layout, and limits substantially affect query latency.

### 7.2. Filters apply after scope bounds the candidates

Logically, the server returns only entries that both **lie within scope**, **match the filter**, and are permitted to be seen by ACLs. Some servers optimize processing order with indexes; that is an implementation detail and does not change the protocol-mandated result set.

For example:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=chi))
~~~

With base `ou=people` and scope ONELEVEL, this filter cannot find `uid=chi,ou=engineering,ou=people,...`. With SUBTREE and appropriate account permissions, the entry can be found.

Adding `(uid=chi)` to the filter does not make the server automatically "descend one more level."

## 8. SearchControls and access permissions: boundaries to preserve

Search scope determines **the region requested to traverse**, while LDAP Access Control Lists (ACLs) determine **which entries and attributes are permitted to be read/searched**. One does not replace the other.

For example:

- A `ContextSource` uses a service account permitted to read only `ou=people`.
- A SUBTREE filter spans `ou=engineering` as well.
- The server may withhold certain entries or attributes inside `ou=engineering`.

Fewer results than expected can be caused by ACLs, filters, schema, base/scope, or actual data. Never conclude a user does not exist simply because a search returned an empty list.

For authentication, Spring Security LDAP may use different **user search base** and **group search base** values. For example, users are searched under `ou=people`, while groups live in `ou=groups`. Running SUBTREE on `ou=people` cannot find groups in the `ou=groups` branch because groups are not descendants of that base.

**Entry existence does not prove the password is correct.** Bind authentication and group/authority mapping belong to the Spring Security LDAP flow; do not use search results on display attributes like `cn` to grant privileges yourself.

## 9. Time limits, size limits, and returned data

### 9.1. A wide search scope can increase cost

Search cost is affected by:

- The number of entries within scope.
- Selectivity of the LDAP filter and indexes (equality, substring, presence...) used by the server.
- Number of returned entries/attributes, payload size, and bandwidth.
- Concurrent load, cache, storage engine, and ACL evaluation on the server.
- Network connection, LDAPS/StartTLS, connection pooling, and Java object creation/mapping.

Therefore, raising `countLimit` or switching from ONELEVEL to SUBTREE must be evaluated in real context. The server may enforce a maximum limit smaller than what the client requests.

### 9.2. Count limit is not pagination

~~~java
controls.setCountLimit(100);
~~~

This limit does not provide a "next page." If users need to browse an entire large directory, look into **LDAP Simple Paged Results** (RFC 2696) or an appropriate pagination API, depending on server/provider support. Do not assume raising `countLimit` indefinitely is a safe solution.

Paging primarily manages how results are fetched; it does not fix an unselective filter, an overly high search base, or missing indexes.

### 9.3. Handling limit-hit cases

Spring LDAP translates many JNDI exceptions into Spring LDAP's exception hierarchy. When a time/size limit or network error occurs, the code must enforce a clear business contract:

- For autocomplete/suggestion screens: may report "results truncated," return a useful subset within designed bounds, or ask to narrow criteria.
- For synchronization jobs: must not record "sync succeeded" when only partial data was received.
- For authentication/authorization: must not ignore errors to automatically grant broader permissions.

Never use `catch (Exception e) { return List.of(); }` for all errors, as that turns timeouts, ACL failures, and configuration mistakes into "no users found," corrupting application behavior and hiding incidents.

## 10. Common SearchControls mistakes

| Mistake | Symptom | Resolution |
| --- | --- | --- |
| Using default ONELEVEL to find users spread across OUs | Some employees disappear from results | Configure SUBTREE on the appropriate base |
| Using SUBTREE from too high a base | Higher latency, many unrelated entries returned | Narrow search base and filter |
| Thinking OBJECT_SCOPE checks direct children | Returns 0 entries despite many children | Switch to ONELEVEL or change the base |
| Thinking ONELEVEL includes the base itself | Root OU entry is missing | Use OBJECT for the base or SUBTREE when both are needed |
| Passing full DN into an API expecting relative DN | May produce paths with duplicated base | Check `ContextSource.base` and how the API resolves DNs |
| Setting only the filter and forgetting scope | Depends on JNDI or API default scope | Set scope explicitly |
| `setReturningAttributes` missing fields needed by mapper | `attrs.get(...) == null` | List all required attributes and handle missing ones |
| Thinking `countLimit(50)` means "only 50 matching entries exist" | Wrong conclusion about data | Distinguish output cap from actual entry count |
| Using `timeLimit` as a connect/TLS timeout | Network errors remain improperly handled | Configure network/provider timeouts separately and monitor errors |
| Building filters via string concatenation with input | Risk of LDAP filter injection | `EqualsFilter`, `LdapQueryBuilder`, or proper escaping |
| Assuming SUBTREE reads sibling branches too | Cannot find groups in `ou=groups` when base is `ou=people` | Set the proper group search base |
| Swallowing all exceptions as an empty list | Fails to distinguish "no data" from "query failed" | Categorize errors, log safely, respond per contract |

### Note on LDAP aliases and referrals

Search scope is not the same as how **aliases** or **referrals** are handled. A directory may contain alias entries or return referrals to other servers. These are handled according to server/provider policies and context configuration. `setDerefLinkFlag` on `SearchControls` describes **JNDI link** handling; do not assume it replaces all LDAP alias/referral dereferencing options.

If the system uses aliases or multi-directory referrals, test them specifically with the active JNDI/Spring LDAP configuration.

## 11. Lab: changing scope while keeping data and filter fixed

### 11.1. Test dataset

Set up a test LDAP server (e.g., UnboundID) with base `dc=example,dc=org` and the tree from section 2. Employee entries must conform to the server schema and include mandatory attributes such as `sn` when using `inetOrgPerson`.

Use a fixed filter:

~~~ldap
(objectClass=inetOrgPerson)
~~~

And a fixed search base:

~~~text
ou=people,dc=example,dc=org
~~~

Test three configurations in turn:

~~~java
controls.setSearchScope(SearchControls.OBJECT_SCOPE);
controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
~~~

Before testing, create **a separate `SearchControls` each time or update it once per separate search call** to compare clearly. Expected results for the sample dataset:

| Scope | User count | UIDs |
| --- | ---: | --- |
| OBJECT | 0 | — |
| ONELEVEL | 2 | `an`, `binh` |
| SUBTREE | 3 | `an`, `binh`, `chi` |

Numbers in the table are **expectations for the illustrative dataset**, not a benchmark or guarantee for every directory.

### 11.2. Integration tests to add

1. **Nonexistent base DN:** verify the error propagates and is surfaced properly instead of silently being treated as "0 valid results."
2. **Two- or three-level nested OUs:** verify ONELEVEL does not descend deeper and SUBTREE covers the right branch.
3. **Entries in a sibling branch:** verify searching under `ou=people` does not accidentally read `ou=groups`.
4. **Restricted ACLs:** use an account with partial permissions to observe actual visibility behavior.
5. **Result/time limits:** intentionally set a small `countLimit` and an appropriate `timeLimit`; observe provider/server behavior and exceptions.
6. **Returning attributes:** request `uid`, `cn`; test the mapper when `mail` is absent or when an attribute is hidden by ACLs.
7. **Filter with special characters:** test a `uid` containing `*`, `(`, `)`, `\` to ensure the filter builder escapes properly.
8. **TLS/pooling:** with LDAPS or StartTLS, verify certificates, bind privileges, and that pooling does not reuse contexts under the wrong identity.
9. **High load:** compare latency, inspected entry count, server resources, and result count across scopes with equivalent filters.

Unit tests on code constructing `SearchControls` only prove you called the right setters. To verify how scope **actually affects the result set**, you must run searches against a test LDAP server with an appropriate tree structure.

## 12. Self-check questions

1. With base `ou=people`, why can ONELEVEL return `uid=an` while missing `uid=chi` under `ou=engineering`?
2. If you use `OBJECT_SCOPE` with base `ou=people` and filter `(objectClass=inetOrgPerson)`, why is the result empty?
3. Can search base `ou=people` with scope SUBTREE read `cn=developers,ou=groups`? Why?
4. Does `setCountLimit(50)` guarantee the server only had to inspect 50 entries? Does it prove the directory only has 50 matching entries?
5. What is the difference between `setReturningAttributes(null)` and `setReturningAttributes(new String[0])`?
6. To handle users being moved from `ou=people` to `ou=hr,ou=people`, which part of the search configuration do you need to check?
7. An API returns an empty list when the LDAP server times out. Why should this not be treated as proof that the user account does not exist?
8. When the application only needs to read an entry with a known DN, why might `lookup` be a better fit than a search using `OBJECT_SCOPE`?

**Suggested answers:** (1) ONELEVEL evaluates only direct children; (2) the base is an OU that does not match the employee `objectClass`; (3) no, `groups` is a sibling branch; (4) no, it is an output limit; (5) `null` requests the default attribute set, whereas an empty array requests no attributes; (6) base/scope, so SUBTREE may be needed; (7) operational errors do not mean missing data; (8) `lookup` directly expresses reading an entry by DN with no filter needed.

## 13. Implementation checklist

- [ ] Identify the exact DN of the business branch and the search base.
- [ ] Decide whether **only the base itself**, **direct children**, or **all descendants** are needed.
- [ ] Set `setSearchScope(...)` explicitly in critical `SearchControls` calls.
- [ ] Ensure filters are valid and input values are safely escaped.
- [ ] Request the exact attributes used by the mapper.
- [ ] Set reasonable size/time limits, and handle limit and timeout errors properly.
- [ ] Distinguish relative DNs from the base configured in `ContextSource`.
- [ ] Check user search base and group search base separately if using Spring Security LDAP.
- [ ] Verify bind account permissions, TLS, and pooling policies.
- [ ] Write integration tests with nested OUs and sibling branches.
- [ ] Measure performance on a representative server/entry count/index setup before deciding on a broad scope change.

## 14. Key takeaways

**`SearchControls` is not just a setting for "finding more or fewer results"; it defines the exact region of the directory tree that a search request is allowed to examine.** OBJECT evaluates only the entry at the base; ONELEVEL evaluates direct children; SUBTREE evaluates the base and all descendants. The filter decides which entries match **within that scope**, while ACLs and schema continue to govern actual results.

In Spring LDAP, configure `ContextSource` with a clear base, pass relative DNs in the right places, set scope explicitly in `LdapTemplate.search(...)`, request only the needed attributes, and handle limits and exceptions. The best choice is the scope that **sufficiently covers the business data**, combined with proper filters, indexes, and limits.

### References

- [RFC 4511 — LDAP: The Protocol (SearchRequest, baseObject/singleLevel/wholeSubtree)](https://www.rfc-editor.org/rfc/rfc4511)
- [Java SE 17 — javax.naming.directory.SearchControls](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/SearchControls.html)
- [Java SE 17 — javax.naming.directory.DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html)
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [RFC 2696 — LDAP Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696)
- [RFC 4515 — LDAP Filter String Syntax](https://www.rfc-editor.org/rfc/rfc4515)
