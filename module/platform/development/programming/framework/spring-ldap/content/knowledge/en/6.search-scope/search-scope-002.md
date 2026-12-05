# One-level search and direct children in LDAP

When searching LDAP, choosing the right **search scope** determines which entries the server considers in the directory tree. A **one-level search** evaluates only the **direct child** entries of a search base: it does not evaluate the base entry itself and does not descend to grandchildren or deeper descendants. In Spring LDAP, this scope is typically configured with `SearchControls.ONELEVEL_SCOPE` when calling `LdapTemplate.search(...)`.

This lesson belongs to the **Search scope** chapter, with examples of LDAP structure, `ldapsearch` commands, and Java/Spring LDAP. After this lesson, you will be able to:

- Explain accurately what "one level" means based on entry DNs/RDNs.
- Distinguish `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, and `SUBTREE_SCOPE` using the same data tree.
- Combine **search base**, **scope**, and **filter** to predict results.
- Specify a one-level search in `LdapTemplate` with `SearchControls`.
- Understand why an existing entry is not returned if it is deeper than one level or is the base itself.
- Design scope-bounded queries, test them, and diagnose missing or overly broad results.

## 1. Directory tree example: what is a "direct child"?

Suppose the directory server contains the following entries:

```text
dc=example,dc=org
├── ou=people                         ← search base
│   ├── uid=lan                       ← direct child (level 1)
│   ├── uid=minh                      ← direct child (level 1)
│   └── ou=contractors                ← direct child (level 1)
│       └── uid=an                    ← grandchild (level 2)
└── ou=groups
    └── cn=developers
```

In this example, the full DNs are:

| Entry | Distinguished Name (DN) |
| --- | --- |
| People branch | `ou=people,dc=example,dc=org` |
| Lan | `uid=lan,ou=people,dc=example,dc=org` |
| Minh | `uid=minh,ou=people,dc=example,dc=org` |
| Contractors branch | `ou=contractors,ou=people,dc=example,dc=org` |
| An | `uid=an,ou=contractors,ou=people,dc=example,dc=org` |
| Groups branch | `ou=groups,dc=example,dc=org` |

Take `ou=people,dc=example,dc=org` as the **search base**. Then:

1. **The base** is at level 0: `ou=people,dc=example,dc=org`.
2. **Direct children** are entries whose DN has **one RDN prepended to the base's DN**: `uid=lan`, `uid=minh`, and `ou=contractors`.
3. **Grandchildren** such as `uid=an,ou=contractors,...` have **two RDNs** prepended to the base's DN, so they fall outside a one-level search.
4. `ou=groups,...` is a different branch and does not lie under the `ou=people,...` base.

"One level" is a **tree-structural** distance; it does not depend on the number of commas inside a string value, the object class name, or how many attributes an entry has. A single RDN can contain multiple attribute–value pairs, yet it still represents only **one naming level**.

## 2. Three search scopes in LDAP

LDAP has three standard search scopes. In JNDI (used by Spring LDAP), they correspond to constants in `javax.naming.directory.SearchControls`:

| Scope | JNDI constant | Evaluates base entry? | Evaluates direct children? | Evaluates deeper descendants? |
| --- | --- | --- | --- | --- |
| **Base-object** | `OBJECT_SCOPE` | Yes | No | No |
| **One-level** | `ONELEVEL_SCOPE` | No | Yes | No |
| **Whole-subtree** | `SUBTREE_SCOPE` | Yes | Yes | Yes |

At the LDAP protocol level (RFC 4511), the three scope values are `baseObject (0)`, `singleLevel (1)`, and `wholeSubtree (2)`. In practice, the terms **one-level**, **single-level**, or **singleLevel** refer to the same scope type: searching **immediately beneath the base**.

Assume all entries in the sample tree exist and we use a general filter `(objectClass=*)`:

| Scope with base `ou=people,...` | Entries evaluated and potentially returned |
| --- | --- |
| `OBJECT_SCOPE` | Only `ou=people` |
| `ONELEVEL_SCOPE` | `uid=lan`, `uid=minh`, `ou=contractors` |
| `SUBTREE_SCOPE` | `ou=people`, `uid=lan`, `uid=minh`, `ou=contractors`, `uid=an` |

The example above assumes all entries match the filter, read permissions are granted, and no result limits interfere. **Search scope only defines the set of entries considered**; filters and access permissions further decide which entries are returned.

### Why doesn't one-level return the base itself?

If you want to retrieve information about `ou=people` (for example `description`), use a **base-object search** with that entry as the base. One-level searches only **the children of the base**, so even if `ou=people` matches the filter, it will not appear in the results.

If you want to search both the people branch itself and all entries beneath it, use a **subtree search**. There is no one-level option that automatically "includes the base" merely by changing the filter.

## 3. Search base, search scope, and filter are three distinct concepts

An LDAP search typically includes:

- **Search base:** the starting DN, e.g., `ou=people,dc=example,dc=org`.
- **Search scope:** the range relative to the base, e.g., `singleLevel`.
- **Search filter:** the condition selecting entries, e.g., `(objectClass=inetOrgPerson)`.

Example query:

```text
Base:   ou=people,dc=example,dc=org
Scope:  one-level
Filter: (objectClass=inetOrgPerson)
```

Suppose:

- `uid=lan` and `uid=minh` are user entries with `objectClass: inetOrgPerson`.
- `ou=contractors` is an `organizationalUnit` entry.
- `uid=an` is an `inetOrgPerson` but resides inside `ou=contractors`.

**Result:** Lan and Minh are returned; `ou=contractors` is excluded by the filter even though it is within scope; An is excluded by **scope** even though it matches the filter. Broadening the filter cannot make one-level descend deeper.

If you change the filter to `(objectClass=organizationalUnit)`, the `ou=contractors` entry can be returned, but `ou=people` is still excluded because it is the **base**, not a direct child.

Point to remember: **one-level does not mean "search users only."** It examines every type of entry at the level directly under the search base; the filter is what narrows down the object type you need.

## 4. Using `ldapsearch` to observe one-level behavior

With the `ldapsearch` command-line tool (OpenLDAP client), the `-s one` option specifies single-level scope. An illustrative command:

```bash
ldapsearch -x -H ldaps://ldap.example.org:636 \
  -D "cn=readonly,ou=system,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  -s one \
  "(objectClass=inetOrgPerson)" dn uid cn
```

Explanation:

| Parameter | Effect |
| --- | --- |
| `-H ldaps://...` | Connect to LDAP over TLS at the hypothetical address |
| `-D ... -W` | Bind using the specified DN; prompt for password at runtime |
| `-b "ou=people,dc=example,dc=org"` | Specify the **full** search base on the server |
| `-s one` | Evaluate only direct children of the search base |
| `"(objectClass=inetOrgPerson)"` | Return only entries matching the filter |
| `dn uid cn` | Request the fields to observe |

In the hypothetical dataset, the results can include the DNs of Lan and Minh, but not the DN of An in the contractors branch.

For comparison, re-run the same command with `-s base` or `-s sub`. `base` evaluates only `ou=people` itself; `sub` evaluates both the base and every child level, so An can appear when the filter matches.

The hostname, account, and DN values here are for illustration only. Real systems require the proper URL, bind DN, and truststore/certificates; results also depend on server ACLs.

## 5. One-level search with `LdapTemplate` in Spring LDAP

Suppose the Spring LDAP application configures `ContextSource` with base `dc=example,dc=org`. Paths such as `ou=people` passed to `LdapTemplate` are then interpreted as **relative to the base context**.

Example configuration in Spring Boot:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=readonly,ou=system,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

In Java, use `SearchControls.ONELEVEL_SCOPE`:

```java
import java.util.List;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

record PersonSummary(String uid, String commonName) {}

public class PeopleDirectory {
    private final LdapTemplate ldapTemplate;

    public PeopleDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findDirectUsers() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
        controls.setReturningAttributes(new String[] {"uid", "cn"});
        controls.setCountLimit(100); // Limit on result entries requested by the client.

        String filter = "(&(objectClass=inetOrgPerson)(uid=*))";

        return ldapTemplate.search(
            "ou=people", // Relative to the ContextSource base.
            filter,
            controls,
            (AttributesMapper<PersonSummary>) attrs ->
                new PersonSummary(
                    (String) attrs.get("uid").get(),
                    attrs.get("cn") == null
                        ? null
                        : (String) attrs.get("cn").get()
                )
        );
    }
}
```

This is a Java 17+ example using `record`. If the project runs an older Java version, `PersonSummary` can be replaced with a DTO class.

How to read each parameter:

1. `"ou=people"` is the **relative search base**, corresponding to the full DN `ou=people,dc=example,dc=org`.
2. `controls.setSearchScope(SearchControls.ONELEVEL_SCOPE)` enforces searching entries **immediately beneath** the people branch.
3. `(&(objectClass=inetOrgPerson)(uid=*))` allows only user entries that have `uid`; the `ou=contractors` branch does not satisfy this condition.
4. `setReturningAttributes` requests only the attributes needed to map to the DTO; searches do not need every attribute by default.
5. `setCountLimit(100)` is the result count limit requested from the client side; the server may enforce its own limits. Limiting returned entries does not change **one-level semantics**.

**Expected result for the example tree:** two entries `uid=lan` and `uid=minh`. The entry `uid=an,ou=contractors,ou=people,...` is not evaluated because it is deeper than one level.

### Changing scope while keeping base and filter unchanged

You can keep `ldapTemplate.search(...)` unchanged and alter only:

```java
controls.setSearchScope(SearchControls.OBJECT_SCOPE);
```

or:

```java
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
```

With `OBJECT_SCOPE`, the user query in the example returns no results because the `ou=people` entry itself is not an `inetOrgPerson`. With `SUBTREE_SCOPE`, Lan, Minh, **and An** can be found because An sits under a child branch yet still belongs to the people subtree.

That is an important verification method: **same base, same filter, changing only scope** reveals the isolated effect of the search scope.

## 6. How does search base change when the base context differs?

Do not confuse **`ContextSource` base** (the relative root used by the client) with **search base** (the starting point of a single search).

For example, to find the direct children of `ou=people,dc=example,dc=org`:

| `ContextSource` base | Search base in `LdapTemplate` | Scope |
| --- | --- | --- |
| `dc=example,dc=org` | `ou=people` | `ONELEVEL_SCOPE` |
| `ou=people,dc=example,dc=org` | `""` (empty DN, the base context itself) | `ONELEVEL_SCOPE` |
| No base configured | `ou=people,dc=example,dc=org` | `ONELEVEL_SCOPE` |

All three forms specify the same **full search base** on the directory server, provided server configuration and access permissions align.

For instance, if `ContextSource.base = "dc=example,dc=org"` is configured but you pass `"ou=people,dc=example,dc=org"` into `LdapTemplate.search`, the base suffix may be applied twice and cause a search against the wrong DN. Make sure the relative DN convention of `LdapTemplate` is clear.

### Choosing the branch containing the target direct children as the base

If you set the search base to `dc=example,dc=org` and run a one-level search, the evaluated results will include `ou=people` and `ou=groups`, **not** Lan and Minh. To find Lan and Minh with one-level, the search base must be `ou=people,dc=example,dc=org`.

This is a common pitfall when learners see the filter `(uid=lan)` and assume the server will descend into child branches automatically. **A filter cannot expand the search scope** beyond the search base and scope.

## 7. One-level search in a multi-tiered directory structure

An HR application may organize users into multiple OUs:

```text
ou=people
├── ou=employees
│   ├── uid=lan
│   └── uid=minh
└── ou=contractors
    └── uid=an
```

In this case, a one-level search with base `ou=people` **evaluates only** `ou=employees` and `ou=contractors`. If the filter is `(objectClass=inetOrgPerson)`, the result can be empty even though all three accounts exist.

To retrieve the users, there are two approaches:

1. Search with `SUBTREE_SCOPE` under `ou=people` if policy and requirements allow searching all child levels.
2. Search with `ONELEVEL_SCOPE` **separately** under `ou=employees` and `ou=contractors` if the application intentionally manages these branches independently.

Using one-level is appropriate when every target entry is **a direct child** of a known branch. If organizational structure changes and users are moved into new OUs, a one-level query on the old branch may no longer find them. That is a change in **tree position**, not necessarily a filter error or connection error.

## 8. Common misconceptions and errors

| Symptom | Cause or correct understanding |
| --- | --- |
| Base entry is missing from one-level results | This is expected behavior; one-level searches only **direct children**. Use `OBJECT_SCOPE` if you need to read the base. |
| `uid=an` under `ou=contractors` is missing | An is more than one level deep from `ou=people`. Choose `SUBTREE_SCOPE` or change the search base. |
| Using `(objectClass=*)` still misses grandchildren/descendants | Even a very broad filter cannot override `ONELEVEL_SCOPE`. |
| One-level returns OUs instead of accounts | The OUs are the direct children; accounts sit under child OUs. Check the DN hierarchy. |
| Querying from `dc=example,dc=org` returns only `ou=people` and `ou=groups` | Those are the direct children of the selected root; switch the base to `ou=people` if you want users directly under it. |
| Passing full DN to `LdapTemplate.search` even when `ContextSource` has a base | May result in duplicated DN suffixes. Use a relative search base. |
| Scope is right yet results are empty | Check the filter, existence of the base, ACLs, schema, search limits, and connection health. |
| Using one-level as an authorization mechanism | Scope only bounds the query range. The LDAP server must enforce ACLs to control access. |

Several error cases to distinguish:

- **Base does not exist:** the server may return an error corresponding to `noSuchObject`; this does not mean "no matching child entries."
- **No children match the filter:** returning an empty list is normal, even when the base exists and has children of other types.
- **Insufficient permissions:** the bind account may not see the entries or attributes you need to read.
- **Server limits:** size limits, time limits, or paging can affect the actual number of returned results.

## 9. Security, performance, and testing

### Scope bounds search work, but does not replace ACLs

When only direct children are needed, one-level is usually a clearer, more deliberate choice than searching the entire subtree. However, **you cannot assume one-level is always faster** in every directory: actual performance also depends on the number of child entries, filters, indexes, server configuration, and system load.

When integrating Spring LDAP:

- Use **LDAPS or StartTLS** with properly verified certificates; do not hardcode real bind passwords in source code.
- Grant least-privilege permissions to the directory access account. Search base/scope are query parameters, not a security policy.
- Use `LdapQueryBuilder` or `EqualsFilter` classes when filters include dynamic input; avoid direct string concatenation to prevent **LDAP filter injection**.
- Limit returned attributes and set appropriate size/time limits. If you need to iterate over large numbers of entries, consider paging supported by the LDAP server.

### Testing one-level behavior

On a test directory you are authorized to use, create or prepare at least:

1. A base entry `ou=people`.
2. Two accounts directly beneath the base: `uid=lan`, `uid=minh`.
3. A child OU `ou=contractors` and an account `uid=an` beneath this OU.

Run three searches with the **same base and filter** `(objectClass=inetOrgPerson)`, changing only the scope. With the sample data:

| Scope | Expected result |
| --- | --- |
| `OBJECT_SCOPE` | No users (the base does not match the filter) |
| `ONELEVEL_SCOPE` | `lan` and `minh` |
| `SUBTREE_SCOPE` | `lan`, `minh`, and `an` |

Try one more `ONELEVEL_SCOPE` search with filter `(objectClass=organizationalUnit)`; this time `ou=contractors` is found, while `ou=people` is not returned.

When writing automated tests against a mock LDAP, embedded LDAP, or test server, assert on the **set of returned DNs**, without assuming the server returns entries in a specific order.

## 10. Self-check practice

Given the tree:

```text
dc=example,dc=org
└── ou=people
    ├── uid=mai                (inetOrgPerson)
    ├── ou=interns             (organizationalUnit)
    │   └── uid=bao           (inetOrgPerson)
    └── uid=long               (inetOrgPerson)
```

Assume the server permits reading all entries, every entry has `objectClass`, and `ContextSource.base = "dc=example,dc=org"`.

**Questions:**

1. With search base `ou=people` and filter `(objectClass=*)`, which entries can one-level return?
2. With the same base and filter `(objectClass=inetOrgPerson)`, which people does one-level return?
3. If `SUBTREE_SCOPE` is used in question 2, how does the result change?
4. To find `uid=bao` directly with one-level, which relative search base should be chosen?
5. Why doesn't `OBJECT_SCOPE` with base `ou=people` and filter `(uid=mai)` find Mai?
6. In the Java example, which line determines the **search depth**? Which line determines the **starting branch**?

**Answers:**

1. `uid=mai`, `ou=interns`, and `uid=long`: these are the three direct children. `ou=people` and `uid=bao` are excluded.
2. Mai and Long: `ou=interns` does not match the required object class, while Bao is two levels deep.
3. Bao is added because subtree includes all child levels, assuming Bao matches the filter.
4. `ou=interns,ou=people`, relative to `dc=example,dc=org`. Then Bao is a direct child of the search base.
5. Base-object checks only `ou=people` itself, not its children. The filter does not change the scope.
6. `setSearchScope(SearchControls.ONELEVEL_SCOPE)` determines the depth; the `"ou=people"` parameter of `LdapTemplate.search(...)` specifies the relative search base.

## 11. Takeaways and references

A **one-level search** evaluates **only the single level of direct children** of the search base and **excludes the base itself**. Final results must also match the filter and satisfy permissions and limits enforced by the LDAP server. Use `OBJECT_SCOPE` to inspect the base itself; use `SUBTREE_SCOPE` when you truly need to evaluate all child levels. With Spring LDAP, specify `ONELEVEL_SCOPE` via `SearchControls`, pair a search base relative to `ContextSource.base`, and always verify scope against the actual DN tree.

Further reading:

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): search request, scope values `baseObject`, `singleLevel`, `wholeSubtree`.
- [Java SearchControls API](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/SearchControls.html): `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, `SUBTREE_SCOPE`, size limit, and returning attribute list.
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, and LDAP search queries.
