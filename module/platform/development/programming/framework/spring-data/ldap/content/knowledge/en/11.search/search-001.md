# Three LDAP Search Scopes: OBJECT, ONELEVEL, and SUBTREE

## 1. Why Define a Search Scope?

In **Spring Data LDAP**, data is organized as *entries* in a directory tree. Each entry has a **Distinguished Name (DN)** to identify its location, attributes such as `uid`, `cn`, and `mail`, and `objectClass` values describing the types of data allowed to be stored. When using a repository or `LdapTemplate`, we often want to retrieve a single entry, the entries directly under a branch, or every entry nested beneath that branch.

An LDAP search needs to distinguish three components:

1. **Base DN**: the starting point in the directory tree, such as `ou=people,dc=example,dc=org`.
2. **Search scope**: the scope relative to the base DN, consisting of `OBJECT`, `ONELEVEL`, and `SUBTREE`.
3. **Search filter**: the condition an entry must satisfy to be returned, such as `(objectClass=inetOrgPerson)` or `(&(objectClass=inetOrgPerson)(uid=alice))`.

The scope determines **which entries are evaluated**; the filter determines **which of those entries match the condition**. A valid filter cannot return an entry outside the scope. Similarly, widening the scope does not mean every entry will be returned: they must still match the filter and be readable under LDAP access permissions.

## 2. Example Directory Tree

Suppose the directory has the following structure:

```text
dc=example,dc=org
└── ou=people                      [organizationalUnit]
    ├── uid=alice                  [inetOrgPerson]
    ├── uid=bob                    [inetOrgPerson]
    └── ou=interns                 [organizationalUnit]
        └── uid=carol              [inetOrgPerson]
```

Carol's full DN is `uid=carol,ou=interns,ou=people,dc=example,dc=org`. Choosing a common **base DN** of `ou=people,dc=example,dc=org` and the filter `(objectClass=*)` (matching entries that have an `objectClass` attribute), we get three different scopes:

| Scope | Evaluates `ou=people` itself? | Evaluates direct children? | Evaluates deeper levels? | Result in the example tree |
| --- | :---: | :---: | :---: | --- |
| **OBJECT** | Yes | No | No | `ou=people` |
| **ONELEVEL** | No | Yes | No | `uid=alice`, `uid=bob`, `ou=interns` |
| **SUBTREE** | Yes | Yes | Yes | `ou=people`, `uid=alice`, `uid=bob`, `ou=interns`, `uid=carol` |

The short names in the table are understood relative to the tree above. In the LDAPv3 protocol, the three corresponding names are `baseObject`, `singleLevel`, and `wholeSubtree`.

### 2.1. OBJECT: only the entry itself at the base DN

**OBJECT** (also called *base scope*) only checks the entry whose DN **equals the exact base DN**; it does not automatically traverse child entries. This scope is suitable when you already know the target entry's DN and want to read its attributes or verify whether it satisfies a filter.

With base `ou=people,...`:

- The filter `(objectClass=organizationalUnit)` returns `ou=people`.
- The filter `(objectClass=inetOrgPerson)` returns **no entries** because `ou=people` itself is not of class `inetOrgPerson`, even though there are many users underneath it.

If you need to read Alice by a known DN, you can set the base directly to `uid=alice,ou=people,dc=example,dc=org` and choose OBJECT. OBJECT scope does not mean searching by the `uid` attribute across the entire tree; it is always restricted to **one specific DN**.

### 2.2. ONELEVEL: only direct child entries

**ONELEVEL** checks entries located **exactly one level below** the base DN. The base entry itself is not included in this scope; any grandchildren or deeper descendants below are also excluded.

With base `ou=people,...`:

- The filter `(objectClass=*)` matches Alice, Bob, and the `ou=interns` branch.
- The filter `(objectClass=inetOrgPerson)` matches only **Alice and Bob**.
- Carol cannot appear with ONELEVEL because Carol's DN lies one level deeper under `ou=interns`.

ONELEVEL is useful when displaying a list of direct members of a unit or listing child branches before allowing users to browse further.

### 2.3. SUBTREE: the base DN and all descendants

**SUBTREE** searches starting from **the base DN itself**, including direct children and deeper levels. With the same base `ou=people,...`:

- The filter `(objectClass=*)` matches all five entries in the `people` branch.
- The filter `(objectClass=inetOrgPerson)` matches **Alice, Bob, and Carol**; the two `organizationalUnit` entries are excluded by the filter.

SUBTREE is suitable when you need to find personnel across multiple sub-units without knowing in advance which OU they belong to. In return, the larger the branch, the more entries must be scanned and the larger the amount of data that may be returned.

> **Rule of thumb:** OBJECT = the exact root point; ONELEVEL = immediate children under the root point; SUBTREE = the root point plus the entire branch beneath it.

## 3. Separating Scope and Filter with a Concrete Example

Suppose an account lookup feature uses the filter `(objectClass=inetOrgPerson)` and the same base `ou=people,dc=example,dc=org`:

| Scope | Returned entries | Why? |
| --- | --- | --- |
| OBJECT | None | The base is an `organizationalUnit`, which does not match the user filter. |
| ONELEVEL | Alice, Bob | Both user entries are direct children; Carol is nested deeper. |
| SUBTREE | Alice, Bob, Carol | All three are within the branch and match the filter. |

If we change the filter to `(&(objectClass=inetOrgPerson)(uid=carol))`, ONELEVEL still cannot find Carol, whereas SUBTREE can. That is why when a query returns empty, you should check **the base DN, scope, and filter** before concluding that the data does not exist.

## 4. Implementing with `LdapTemplate` in Spring Data LDAP

Spring LDAP's `LdapTemplate` provides `search(...)` overloads that accept `SearchControls`, where `setSearchScope(...)` takes one of three constants from `javax.naming.directory.SearchControls`:

| Concept | Java constant | Protocol value |
| --- | --- | :---: |
| OBJECT | `SearchControls.OBJECT_SCOPE` | `0` |
| ONELEVEL | `SearchControls.ONELEVEL_SCOPE` | `1` |
| SUBTREE | `SearchControls.SUBTREE_SCOPE` | `2` |

The following example uses an `LdapTemplate` already configured to connect to an LDAP server. Suppose the `ContextSource` has base `dc=example,dc=org`, so the parameter `"ou=people"` is a DN **relative to the configured base**, corresponding to the full DN `ou=people,dc=example,dc=org`.

```java
import java.util.List;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public class PeopleDirectory {
    private final LdapTemplate ldapTemplate;

    public PeopleDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findUserIds(boolean includeNestedOus) {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(includeNestedOus
                ? SearchControls.SUBTREE_SCOPE
                : SearchControls.ONELEVEL_SCOPE);
        controls.setReturningAttributes(new String[] { "uid" });
        controls.setCountLimit(200);
        controls.setTimeLimit(3000); // milliseconds (client-side limit)

        AttributesMapper<String> uidMapper = attributes ->
                (String) attributes.get("uid").get();

        return ldapTemplate.search(
                "ou=people",                    // relative DN
                "(objectClass=inetOrgPerson)", // LDAP filter
                controls,
                uidMapper
        );
    }
}
```

Based on the example tree (assuming the server allows reading):

```java
directory.findUserIds(false); // ONELEVEL: [alice, bob]
directory.findUserIds(true);  // SUBTREE:  [alice, bob, carol]
```

The order of entries returned by the server is **not guaranteed**, so the lists above only illustrate the result sets. `uidMapper` reads only `uid` because the filter restricts results to `inetOrgPerson` entries that have `uid` in the sample data; when working with other schemas, check that the attribute exists before calling `get()`.

To inspect **the base entry itself** instead of the users underneath it, change the filter and scope as follows:

```java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.OBJECT_SCOPE);
controls.setReturningAttributes(new String[] { "ou" });

AttributesMapper<String> ouMapper = attributes ->
        (String) attributes.get("ou").get();

List<String> groups = ldapTemplate.search(
        "ou=people",
        "(objectClass=organizationalUnit)",
        controls,
        ouMapper
); // [people] if the base exists and the account has read permission
```

Specifying the scope **explicitly** avoids relying on defaults: a new `SearchControls` instance defaults to ONELEVEL, whereas `LdapTemplate.search(...)` overloads that do not pass a scope may use `LdapTemplate`'s default scope (typically SUBTREE). When you specifically need a single level, explicitly set `ONELEVEL_SCOPE`.

### When to use a repository, when to use `LdapTemplate`?

A Spring Data LDAP repository is useful for working with entities mapped from entries, searching by attributes, and performing CRUD operations. When a requirement strictly distinguishes between **a single DN**, **direct children**, or **an entire branch**, `LdapTemplate` with `SearchControls` lets you express the scope right at the call site. Do not assume that a repository method name like `findByUid(...)` implies a specific search scope on its own; check the configuration and actual query behavior of that method.

## 5. Verifying with `ldapsearch`

You can verify the results directly with the `ldapsearch` command (adjust the URL and bind account for your environment):

```bash
ldapsearch -LLL -H ldaps://ldap.example.org:636 \
  -D "uid=reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  -s one "(objectClass=inetOrgPerson)" dn uid
```

The `-b` option specifies the base DN; `-s` specifies the search scope:

| `ldapsearch` option | Java equivalent | Description |
| --- | --- | --- |
| `-s base` | `OBJECT_SCOPE` | Search only the entry at the base DN. |
| `-s one` | `ONELEVEL_SCOPE` | Search only direct children. |
| `-s sub` | `SUBTREE_SCOPE` | Search the base and all descendant levels. |

Keep `-b`, the filter, and the remaining options unchanged, and switch `-s base`, `-s one`, and `-s sub` in turn to compare. The `-W` option prompts for a password instead of recording the password in shell history. The server must support TLS and the bind account must have read permission for the queried entries.

## 6. Choosing a Scope by Use Case and Operational Notes

| Use case | Usually appropriate scope | Notes |
| --- | --- | --- |
| Checking a known DN | OBJECT | The filter must still match the entry at that DN. |
| Listing employees directly under an OU | ONELEVEL | Does not retrieve employees in deeper child OUs. |
| Browsing child OUs of a department | ONELEVEL | Filter `objectClass=organizationalUnit` to exclude users. |
| Finding employees across all child OUs | SUBTREE | Limit the root branch, filter, and result size. |
| Searching the entire directory | SUBTREE with a sufficiently high base | Use only when business logic truly requires it and access permissions allow. |

Several situations that commonly cause confusion:

- **Data exists but is not returned:** The DN is nested more than one level deep while the query uses ONELEVEL; or the filter does not match the entry's `objectClass`/attributes.
- **Accidentally returning the parent OU as well:** SUBTREE includes the base DN itself if the base matches the filter; ONELEVEL does not.
- **No results is different from a nonexistent base:** If the base DN is wrong or does not exist, the server may return an LDAP error such as `noSuchObject`, not merely an empty list.
- **Wide scope still misses entries:** ACLs, server size/time limits, referrals, or alias handling rules can affect results. Scope does not bypass LDAP access permissions.
- **Resource-intensive queries:** SUBTREE from too high a DN can scan a very large number of entries; choose the smallest suitable branch, filter on indexed attributes when possible, request only needed attributes, and use limits/pagination if necessary.
- **Filters containing user input:** Do not concatenate strings directly into an LDAP filter. Use Spring LDAP's filter builders (for example `LdapQueryBuilder`, `EqualsFilter`) to escape values properly. A narrow search scope is no substitute for a safe filter.
- **Connection security:** For real directory data, use LDAPS or StartTLS with verified certificates, grant least-privilege read access to the bind account, and do not hardcode passwords in source code.

## 7. Self-Check Questions

1. With base `ou=people,dc=example,dc=org` and filter `(objectClass=inetOrgPerson)`, why does ONELEVEL not return Carol while SUBTREE can?
2. If you need to inspect a previously known `uid=alice,ou=people,dc=example,dc=org`, which base DN and scope do you choose so you do not search other entries?
3. Why can `SUBTREE` combined with filter `(objectClass=*)` return `ou=people`, whereas filter `(objectClass=inetOrgPerson)` does not return that OU?
4. A ONELEVEL query returns empty results. In what order would you check the base DN, filter, depth, and access permissions to determine the cause?

**Conclusion:** When querying LDAP via Spring Data LDAP, start with the right base DN, choose **OBJECT** for a single exact entry, **ONELEVEL** for direct child entries, and **SUBTREE** for an entire branch, then apply filters and result limits suited to your business needs.

### References

- [RFC 4511 – LDAPv3, Section 4.5.1.2: SearchRequest.scope](https://www.rfc-editor.org/rfc/rfc4511#section-4.5.1.2).
- [Java `SearchControls` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.naming/javax/naming/directory/SearchControls.html).
- [Spring LDAP `LdapTemplate` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html).
