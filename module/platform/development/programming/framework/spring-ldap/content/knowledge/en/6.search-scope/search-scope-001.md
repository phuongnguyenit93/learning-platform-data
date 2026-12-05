# Base object search and searching the base entry itself

In the **Search scope** chapter of the **SPRING_LDAP** module, we learn how to restrict which entries the LDAP server considers when searching. A **base object search** is a search type that examines **only the entry whose Distinguished Name (DN) equals the search base**. It is useful when the application already knows the DN and wants to check whether that entry satisfies an LDAP filter, without querying child or sibling entries.

Spring LDAP supports executing queries via `LdapTemplate`, the fluent `LdapClient` API, and the ODM model. Regardless of which API is used, LDAP behavior still relies on the **base DN – search scope – filter** triplet. This lesson clarifies base object search, compares it with `lookup()` and the remaining scopes, illustrates it with Java, and covers `ContextSource` configuration, access permissions, TLS, and error handling for interacting with directory services safely.

**Expected outcomes**

After this lesson, you will be able to:

1. Identify which entry is evaluated when using the `OBJECT_SCOPE` scope.
2. Distinguish `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, and `SUBTREE_SCOPE` using a concrete LDAP tree.
3. Understand why a filter may not match even though a child entry satisfies the condition.
4. Write a base object search using `LdapQueryBuilder` or `SearchControls`.
5. Distinguish `lookup` without a filter from `search` at a DN with a filter.
6. Handle relative DNs, returned data, a nonexistent base, missing permissions, and secure queries.

## 1. The search base is the anchor entry, not the result set

LDAP stores data as a *Directory Information Tree* (DIT). Each entry has a DN representing its position in the tree, along with attributes and `objectClass` values defined by the schema.

Consider the test tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   ├── uid=minh
│   └── ou=contractors
│       └── uid=an
└── ou=groups
    └── cn=developers
```

The DNs of the entries in the users branch:

```text
ou=people,dc=example,dc=org
uid=lan,ou=people,dc=example,dc=org
uid=minh,ou=people,dc=example,dc=org
ou=contractors,ou=people,dc=example,dc=org
uid=an,ou=contractors,ou=people,dc=example,dc=org
```

Suppose a search request has the **search base**:

```text
ou=people,dc=example,dc=org
```

The search base is the **DN of the anchor entry**. It does not by itself decide whether we read this entry, read its child entries, or read the entire subtree. That responsibility belongs to the **scope**.

The entry at the base itself can be described in LDIF:

```ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people
description: Branch for managing employee accounts
```

Meanwhile, the child entry Lan is a **different** entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
```

Therefore, `ou=people` does not automatically have the `uid=lan` attribute just because it contains the user entry `uid=lan` beneath it.

## 2. The base object search concept

In an LDAP SearchRequest, **baseObject** is the name of the anchor entry. When `scope` has the value **baseObject (0)**, the server evaluates the filter on **only that exact anchor entry**. JNDI represents this scope with:

```java
SearchControls.OBJECT_SCOPE
```

Example query:

```text
baseObject: ou=people,dc=example,dc=org
scope:      baseObject
filter:     (objectClass=organizationalUnit)
attributes: ou, description
```

Meaning: access the entry at `ou=people,dc=example,dc=org`, check whether it belongs to `organizationalUnit`, and if it matches, request `ou` and `description` to be returned. The entries `uid=lan` or `uid=minh` **are not evaluated**, even though they sit directly under the OU.

```mermaid
flowchart TB
    Root["dc=example,dc=org"] --> People["ou=people — SEARCH BASE"]
    Root --> Groups["ou=groups"]
    People --> Lan["uid=lan"]
    People --> Minh["uid=minh"]
    People --> Contractors["ou=contractors"]
    Contractors --> An["uid=an"]
    Groups --> Dev["cn=developers"]
```

In the diagram, the `ou=people` node is the only candidate of a base object search. The nodes below it appear only to illustrate the tree.

**Important consequences:**

- If the base entry exists, is permitted to be searched, and matches the filter, the query returns **one matching entry**.
- If the base entry exists but **does not match the filter**, the query has no matching entry, even if its children might match.
- If the base DN does not exist, the server typically returns a `noSuchObject` error (LDAP code 32), depending on how the server and client library handle it.
- If permissions are missing, the result may be an error or hidden information according to the server's ACL policy.

**A base object search has at most one matching entry** because a DN identifies only one entry location at a time. A search can still fail due to network, TLS, filter errors, or access permissions; "at most one" does not guarantee the request will always succeed.

## 3. Three search scopes to distinguish

| LDAP scope | JNDI constant | Evaluates base entry? | Evaluates direct children? | Evaluates deeper levels? |
| --- | --- | --- | --- | --- |
| `baseObject (0)` | `SearchControls.OBJECT_SCOPE` | Yes | No | No |
| `singleLevel (1)` | `SearchControls.ONELEVEL_SCOPE` | No | Yes | No |
| `wholeSubtree (2)` | `SearchControls.SUBTREE_SCOPE` | Yes | Yes | Yes |

Keeping the base as `ou=people,dc=example,dc=org` and assuming every entry has `objectClass` and the account has permission to read them. With the filter `(objectClass=*)`:

| Scope | Entries that can appear in the result |
| --- | --- |
| `OBJECT_SCOPE` | Only `ou=people,dc=example,dc=org`. |
| `ONELEVEL_SCOPE` | `uid=lan`, `uid=minh`, and `ou=contractors` located directly under `ou=people`. |
| `SUBTREE_SCOPE` | The `ou=people` entry, its three direct children, and `uid=an` located under `ou=contractors`. |

Now keep the base but change the filter to `(objectClass=inetOrgPerson)`:

- `OBJECT_SCOPE` yields an empty result if the `ou=people` entry does not belong to the `inetOrgPerson` class.
- `ONELEVEL_SCOPE` can return `uid=lan` and `uid=minh`.
- `SUBTREE_SCOPE` can return `uid=lan`, `uid=minh`, and `uid=an`.

**The scope determines the set of entries inspected; the filter determines which entries in that set are selected.** The requested return attributes only specify which data the client wants from matching entries; they do not expand the candidate set.

To predict results, always ask in order: **where is the base → which entries does the scope examine → which entries match the filter → what permissions allow reading the result**.

## 4. Searching the base entry itself: three examples

### Example A: checking whether an OU has the expected object class

```text
Base:   ou=people,dc=example,dc=org
Scope:  baseObject
Filter: (objectClass=organizationalUnit)
```

If the OU entry has `objectClass=organizationalUnit`, the query returns the OU itself. This is how to verify an entry's type when you already know its DN.

If you change the filter to `(uid=lan)`, the result is empty. The Lan entry lies **below** `ou=people` and is not evaluated.

### Example B: checking a user whose DN is already known

```text
Base:   uid=lan,ou=people,dc=example,dc=org
Scope:  baseObject
Filter: (&(objectClass=inetOrgPerson)(uid=lan))
```

If the Lan entry has the matching attributes and object class, it can be returned. If you change the filter to `(uid=minh)`, the query **does not move over to the Minh entry** because the Minh entry has a different DN.

### Example C: checking an attribute on the base entry

```text
Base:   ou=people,dc=example,dc=org
Scope:  baseObject
Filter: (ou=people)
```

The query checks the `ou` value of **the OU itself**. It does not perform a "list all OUs named people" across the entire directory.

A base object search can have a complex filter, for example:

```text
(&(objectClass=inetOrgPerson)(uid=lan)(mail=*))
```

However, no matter how many AND/OR/NOT conditions the filter contains, it is still evaluated only on **the entry at the base DN** when the scope is `baseObject`.

## 5. How does a base object search differ from `lookup()`?

Both can access a specific DN, but they express two different intents:

| Question | `LdapTemplate.lookup()` | Search with `OBJECT_SCOPE` |
| --- | --- | --- |
| Need to know the DN? | Yes | Yes, as the search base. |
| Can an LDAP filter be applied? | No under normal `lookup` behavior. | Yes, the filter is evaluated by the server. |
| Can entry attributes be fetched? | Yes | Yes, when the entry matches the filter. |
| Entry exists but does not match filter | Not a lookup scenario. | No matching search entry. |
| Number of returned entries | One entry by DN or an error. | 0 or 1 matching entry, or an error. |
| Preferred purpose | Reading an entry when the DN is known. | Confirming whether an entry with a known DN satisfies a condition. |

If you want to read Lan's name from a known DN, `lookup(dn, mapper)` is usually the clearest choice. If you want to check whether Lan has `objectClass=inetOrgPerson` **and** has `mail`, a base object search expresses the condition within the same SearchRequest.

However, a filter does not replace authorization. A write request after searching must still verify that the account is allowed to modify, check current data, and handle the possibility that the entry changed between the search step and the update step.

## 6. Relative DNs and `ContextSource` base DN

A Spring Boot application can configure its LDAP connection source as follows:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

The password should be supplied via an environment variable or secret manager. With LDAPS/StartTLS, certificates must be verified and the trust store configuration checked; do not disable certificate validation just to let connections pass.

When `ContextSource` uses `base=dc=example,dc=org`, `LdapTemplate` operations usually accept DNs **relative to this base**:

| Full DN on the server | Relative DN when calling `LdapTemplate` |
| --- | --- |
| `ou=people,dc=example,dc=org` | `ou=people` |
| `uid=lan,ou=people,dc=example,dc=org` | `uid=lan,ou=people` |
| `cn=developers,ou=groups,dc=example,dc=org` | `cn=developers,ou=groups` |

Therefore, to inspect **`ou=people` itself**, set the query's search base to `ou=people` and the scope to `OBJECT_SCOPE`. Do not append `dc=example,dc=org` again when the API already applies the `ContextSource` base; otherwise the DN may be duplicated and target the wrong location.

**Two base concepts:**

- **`ContextSource` base DN:** the logical root for relative operations in the application.
- **A query's search base:** the specific anchor entry chosen for the SearchRequest.

`OBJECT_SCOPE` searches **the query's search base** itself, not necessarily the entry at the `ContextSource` root.

## 7. Writing a base object search with `LdapQueryBuilder`

Spring LDAP provides `LdapQueryBuilder` to construct search components clearly. Assume Spring has provided an `LdapTemplate` bean and the `ou=people` entry exists:

```java
import java.util.List;

import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public class BaseOuSearch {

    private final LdapTemplate ldapTemplate;

    public BaseOuSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findOuAtBase() {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchControls.OBJECT_SCOPE)
                .attributes("ou")
                .where("objectClass").is("organizationalUnit");

        return ldapTemplate.search(
                query,
                (AttributesMapper<String>) attrs -> {
                    if (attrs.get("ou") == null) {
                        throw new IllegalStateException(
                                "OU entry is missing the ou attribute");
                    }
                    return (String) attrs.get("ou").get();
                });
    }
}
```

How to read the snippet:

1. `base("ou=people")` specifies the anchor entry under the `ContextSource` base.
2. `searchScope(SearchControls.OBJECT_SCOPE)` allows evaluating only the OU entry itself.
3. `attributes("ou")` limits the set of returned attributes.
4. `where("objectClass").is("organizationalUnit")` builds an equality filter.
5. `ldapTemplate.search()` returns `List<String>`, even though the actual result of `OBJECT_SCOPE` has at most one entry.

If the entry does not match the filter, the list can be empty. If the DN does not exist or the server rejects the request, the application must handle the specific error; do not treat every error as an empty result.

In the application, a 0/1-element list can be converted into an `Optional` after distinguishing LDAP errors from a non-matching filter. Do not call `get(0)` without checking the size first.

## 8. Using `SearchControls` with `LdapTemplate`

JNDI provides `SearchControls` to configure scope, attributes, result count, and time limit. Spring LDAP has search overloads that accept a controls object:

```java
import java.util.List;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public class BaseOuDescriptionSearch {

    private final LdapTemplate ldapTemplate;

    public BaseOuDescriptionSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> descriptions() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.OBJECT_SCOPE);
        controls.setReturningAttributes(new String[] {"description"});
        controls.setCountLimit(1);
        controls.setTimeLimit(3000);

        return ldapTemplate.search(
                "ou=people",
                "(objectClass=organizationalUnit)",
                controls,
                (AttributesMapper<String>) (Attributes attrs) ->
                        attrs.get("description") == null
                                ? null
                                : (String) attrs.get("description").get());
    }
}
```

In this example:

- `setSearchScope(OBJECT_SCOPE)` is what ensures the query evaluates only the base entry.
- `setReturningAttributes(...)` requests only `description`. If an optional attribute is absent, the mapper needs to handle it according to business requirements.
- `setCountLimit(1)` is the result limit; for a base object search, the candidate count is already at most one.
- `setTimeLimit(3000)` sets the search time limit in milliseconds per the JNDI API. It does not replace connection, socket, or server timeout policies.

Specifying `OBJECT_SCOPE` explicitly helps avoid confusion with API defaults or a `SearchControls` instance reused from another query.

### Using `ContextMapper` when entry context information is needed

If you need `DirContextOperations` (for example, to read multi-valued attributes or process context information), Spring LDAP provides a `search` overload accepting `ContextMapper`:

```java
import java.util.List;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

record OuInfo(String organizationalUnit, String description) {}

public class OuInfoService {
    private final LdapTemplate ldapTemplate;

    public OuInfoService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<OuInfo> findOuInfo() {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchControls.OBJECT_SCOPE)
                .attributes("ou", "description")
                .where("objectClass").is("organizationalUnit");

        return ldapTemplate.search(query,
                (ContextMapper<OuInfo>) context -> {
                    DirContextOperations entry = (DirContextOperations) context;
                    return new OuInfo(
                            entry.getStringAttribute("ou"),
                            entry.getStringAttribute("description"));
                });
    }
}
```

To use an example in a real project, verify the overload signatures against your Spring LDAP version. The `LdapClient` API can express searches in a fluent style, but still requires setting the proper base, scope, and filter; ODM does not turn a base-scoped query into a whole-tree search.

## 9. Building dynamic DNs properly

If you want to search **the user entry itself** by a DN built from a UID, you should not directly concatenate strings from input:

```java
// Do not concatenate a DN like this with request data:
String unsafeDn = "uid=" + userInput + ",ou=people";
```

A DN may contain characters that require escaping (`,`, `+`, `\`, ...). Spring LDAP provides `LdapNameBuilder` to build each RDN:

```java
import java.util.List;
import javax.naming.Name;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class ExactPersonSearch {

    private final LdapTemplate ldapTemplate;

    public ExactPersonSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findName(String userInput) {
        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", userInput)
                .build();

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.OBJECT_SCOPE);
        controls.setReturningAttributes(new String[] {"cn"});
        controls.setCountLimit(1);

        return ldapTemplate.search(
                relativeDn,
                "(objectClass=inetOrgPerson)",
                controls,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get());
    }
}
```

If `userInput` is `lan`, the anchor entry is `uid=lan,ou=people` relative to the configured base. If `uid=lan` has the `inetOrgPerson` class, the result can contain Lan's name. The query **does not** search for another user when this DN does not match.

**DN escaping and filter escaping follow two different rules.** If the filter also contains dynamic input, use `LdapQueryBuilder` or an API supporting proper parameters/escaping; do not manually interpolate input into a string like `"(uid=" + userInput + ")"`. Beyond escaping, you must also validate allowed UIDs, permitted OUs, and the permissions of the bind account.

## 10. Filter mismatch vs. nonexistent entry

Suppose the following two queries both use `OBJECT_SCOPE`:

```text
Query 1:
Base:   uid=lan,ou=people,dc=example,dc=org
Filter: (uid=minh)

Query 2:
Base:   uid=khongco,ou=people,dc=example,dc=org
Filter: (objectClass=*)
```

**Query 1:** the Lan entry may exist, but it does not match the filter `uid=minh`, so there is no matching result.

**Query 2:** the DN `uid=khongco` may not exist; the server typically reports `noSuchObject`, which Spring LDAP can translate into an appropriate exception.

In addition, the bind account might lack read/search permissions on the accessed branch. Depending on ACLs, the server may return an error or hide information about the entry. Do not rely on an empty list to conclude with certainty that an entry was deleted.

| Symptom | Possibility | Check and handling |
| --- | --- | --- |
| Empty search result | Filter does not match the entry at the base. | Check base, scope, and filter; do not automatically widen the scope if business logic only targets one DN. |
| LDAP `noSuchObject` (32) | Base DN does not exist, or DN/branch is incorrect. | Verify the DN relative to `ContextSource` and the data on the server. |
| LDAP `insufficientAccessRights` (50) | Bind account lacks sufficient permissions. | Check ACLs; do not escalate privileges beyond what is needed. |
| Filter error | Filter has invalid syntax or unescaped values. | Build with the query builder and validate input. |
| DN error | Invalid RDN, delimiter, or duplicated base. | Use `LdapNameBuilder` and check the tree structure. |
| Timeout/connection/TLS | Unable to reach server or complete the query. | Check certificates, timeouts, and connection/pooling. |

You can log the error type and DN at a permitted level, but do not log bind passwords, tokens, or sensitive attributes. For public APIs, error messages must also comply with requirements against leaking account existence.

## 11. Root DSE also uses base scope, but requires understanding empty DNs

LDAP has a special **Root DSE** entry that typically provides information about server capabilities, naming contexts, and supported controls. Querying the Root DSE at the protocol level uses an **empty base DN** and the `baseObject` scope:

```text
baseObject: ""
scope:      baseObject
filter:     (objectClass=*)
attributes: namingContexts, supportedLDAPVersion, supportedControl
```

Key distinctions:

- The server's Root DSE **is not** the business entry `dc=example,dc=org`.
- If `ContextSource` already sets `base=dc=example,dc=org`, a search base of `""` in an API that processes relative DNs **may point to the configured base entry**, not the server's Root DSE.
- To read the Root DSE, you must use a connection or API that permits accessing the server's actual empty DN per the API contract; do not assume `base("")` always means the Root DSE.
- Returned attributes of the Root DSE depend on the server and permissions. Do not run a subtree search at the server root just to read metadata.

The Root DSE case shows that **base scope always means evaluating the entry at the specified DN**, whether that entry is a regular OU, a user, or a special entry at the protocol root.

## 12. Performance and security implications

`OBJECT_SCOPE` has a candidate set of at most one entry, making it especially suitable when the DN is already known. However, it does not replace proper connection design and authorization:

1. **Narrow scope deliberately.** Do not use `SUBTREE_SCOPE` to verify a known DN when traversing children is unnecessary.
2. **Request only needed attributes.** Reading `ou` or `description` does not justify loading all sensitive data of the entry.
3. **Use a least-privilege bind account.** A narrow scope does not bypass ACLs. Write operations using `modifyAttributes`/`bind` require appropriate separate permissions.
4. **Secure connections.** Use LDAPS or StartTLS with certificate verification, a secret manager for service accounts, and appropriate timeouts.
5. **Validate filters and DNs.** Build DNs with the RDN API; build filters with the builder or standard escaping mechanisms. A small scope does not eliminate injection bugs.
6. **Understand `SearchControls` limits.** `countLimit(1)` does not change the meaning of `OBJECT_SCOPE`; `timeLimit` does not replace TCP/TLS timeouts.
7. **Do not use read results as state locks.** An entry can change after a search. If an update decision depends on a prior result, handle concurrent updates according to server capabilities.
8. **Measure in the right place.** Query latency also depends on network, TLS, connection pooling, permission checks, and the server; base scope does not guarantee consistently low latency.

If you do not yet know a user's DN and only know their UID, you usually need to search from the appropriate OU with `ONELEVEL_SCOPE` or `SUBTREE_SCOPE` and a filter like `(uid=lan)`. `OBJECT_SCOPE` cannot locate a UID anywhere in the tree on its own.

## 13. Testing the base entry itself

With a test LDAP containing the data from section 1, create a set of test cases to ensure behavior does not rely on guesswork:

| Test case | Base / Scope / Filter | Expectation |
| --- | --- | --- |
| Matches OU entry | `ou=people` / `OBJECT_SCOPE` / `(objectClass=organizationalUnit)` | One matching OU entry. |
| Does not scan children | `ou=people` / `OBJECT_SCOPE` / `(uid=lan)` | Does not return the Lan entry. |
| Matches user | `uid=lan,ou=people` / `OBJECT_SCOPE` / `(uid=lan)` | One matching Lan entry. |
| Correct DN but wrong filter | `uid=lan,ou=people` / `OBJECT_SCOPE` / `(uid=minh)` | No matching entry. |
| Direct children | `ou=people` / `ONELEVEL_SCOPE` / `(objectClass=inetOrgPerson)` | Lan, Minh; excludes An at deeper level. |
| Subtree | `ou=people` / `SUBTREE_SCOPE` / `(objectClass=inetOrgPerson)` | Lan, Minh, An. |
| Base does not exist | `uid=khongco,ou=people` / `OBJECT_SCOPE` / `(objectClass=*)` | Error/result per server, must be observed and handled. |
| Insufficient permissions | Restricted account / `OBJECT_SCOPE` / valid filter | Result or error per ACL, no privilege escalation. |

When testing, use an OU isolated from real data, a restricted-privilege account, and properly configured TLS certificates. To test the **does not scan children** case, ensure there is at least one child entry that actually matches the filter, then assert that the base object search still does not return that child entry.

### Example behavior assertion in Java

Here is an outline of an integration test snippet; `ldapTemplate` points to a test directory containing the described data:

```java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchControls.OBJECT_SCOPE)
        .where("uid").is("lan");

List<String> names = ldapTemplate.search(
        query,
        (AttributesMapper<String>) attrs ->
                (String) attrs.get("uid").get());

org.junit.jupiter.api.Assertions.assertTrue(names.isEmpty());
// The OU does not have uid=lan; Lan is a child entry.
```

With a non-matching filter, this example is meant to verify the scope rule, not to assert that the server returned all attributes or that the user Lan exists. Alongside testing `AttributesMapper` mapping, integration tests need to verify actual scope behavior and how the server returns errors.

## 14. Self-assessment exercises

**Exercise 1 — Identify candidates**

Given the base `ou=people,dc=example,dc=org`, filter `(objectClass=*)`, and the tree in section 1. List which entries fall within the scope of `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, and `SUBTREE_SCOPE`.

**Exercise 2 — Keep filter, change base**

Keep the filter `(uid=lan)` and `OBJECT_SCOPE`. Predict the results when the base is respectively:

1. `ou=people,dc=example,dc=org`.
2. `uid=lan,ou=people,dc=example,dc=org`.
3. `uid=minh,ou=people,dc=example,dc=org`.

Explain why the results differ even though the filter is unchanged.

**Exercise 3 — Choose an API**

The application already knows the DN `uid=lan,ou=people`. Choose between `lookup` and a base object search for two requirements: (a) read `cn`; (b) process only when the entry has `objectClass=inetOrgPerson` and `mail` exists.

**Exercise 4 — Write code**

With `ContextSource.base=dc=example,dc=org`, write an `LdapQueryBuilder` to check whether the `ou=groups` entry has the object class `organizationalUnit`, using scope `OBJECT_SCOPE`, and retrieving only the `ou` attribute.

**Exercise 5 — Diagnose an error**

A user passes the full DN `uid=lan,ou=people,dc=example,dc=org` into an `LdapTemplate` configured with base `dc=example,dc=org`. The query reports that the entry was not found. Point out the possible cause and a safer way to build the DN from a UID.

### Suggested answers

1. `OBJECT_SCOPE` evaluates only `ou=people`. `ONELEVEL_SCOPE` evaluates Lan, Minh, and the contractors OU. `SUBTREE_SCOPE` evaluates the people OU, Lan, Minh, the contractors OU, and An.
2. The OU base does not match `uid=lan`; the base at Lan can match; the base at Minh does not match. `OBJECT_SCOPE` evaluates only the entry at the base itself.
3. (a) Use `lookup`. (b) Use an `OBJECT_SCOPE` search with filter `(&(objectClass=inetOrgPerson)(mail=*))` or an equivalent verification mechanism with proper authorization.
4. Example:
   ```java
   LdapQuery query = LdapQueryBuilder.query()
           .base("ou=groups")
           .searchScope(SearchControls.OBJECT_SCOPE)
           .attributes("ou")
           .where("objectClass").is("organizationalUnit");
   ```
5. `dc=example,dc=org` may have been duplicated in the relative path. Build `LdapNameBuilder.newInstance("ou=people").add("uid", "lan").build()` to obtain `uid=lan,ou=people`.

## 15. Key takeaways

- **A base object search evaluates only the entry at the search base**, not child entries.
- `OBJECT_SCOPE` differs from `ONELEVEL_SCOPE` (direct children only) and `SUBTREE_SCOPE` (the base plus all descendants).
- Scope determines **which entries are inspected**; filter determines **which of those entries are returned**.
- `lookup` is appropriate when you want to read an entry by DN. An `OBJECT_SCOPE` search is appropriate when you need the server to additionally evaluate a filter on an entry with a known DN.
- DNs used in `LdapTemplate` must align with the `ContextSource` base DN. Use `LdapNameBuilder` for dynamic DNs and a safe filter-building API when using input values.
- A filter mismatch, a nonexistent base, and insufficient permissions are distinct cases with different meanings; handle LDAP errors and access permissions properly.
- Restricting search scope makes queries explicit, but does not replace TLS, authorization, schema validation, timeouts, and integration testing.

**References:** RFC 4511 (*Lightweight Directory Access Protocol: The Protocol* — SearchRequest and search scope), RFC 4512 (*LDAP Directory Information Models*), `javax.naming.directory.SearchControls` Javadoc, and Spring LDAP documentation for `LdapTemplate`, `LdapQueryBuilder`, and `ContextSource`.
