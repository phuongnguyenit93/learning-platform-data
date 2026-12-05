# Reading DN, Base DN, and Search Scope When an LDAP Query Fails

When a Spring LDAP query returns an empty list, returns the wrong directory branch, or throws `NameNotFoundException`, the root cause may lie in the **DN**, **base DN**, or **search scope** before even considering the filter or result-mapping code. This lesson explains how to read LDAP paths, compute the effective search location, and test each hypothesis using command-line tools together with `LdapTemplate`.

## 1. Distinguishing DN, RDN, Base DN, and Bind DN

In LDAP, a **Distinguished Name (DN)** identifies the position of an entry in the directory tree. A DN consists of **Relative Distinguished Names (RDNs)** separated by commas; the RDN on the **left** is the entry being referred to, and subsequent RDNs move progressively up toward the root.

Suppose the server contains the tree:

```text
dc=example,dc=com
├── ou=people
│   ├── uid=lan
│   └── ou=contractors
│       └── uid=minh
└── ou=service
    └── uid=reader
```

Lan's full DN is:

```text
uid=lan,ou=people,dc=example,dc=com
│       │         └──────────────┘
│       │              tree suffix (naming context)
│       └── organizational unit containing the entry
└── RDN of the target entry
```

| Concept | Example | Role |
|---|---|---|
| **RDN** | `uid=lan` | Relative name of the entry compared to its parent entry. |
| **Full DN** | `uid=lan,ou=people,dc=example,dc=com` | Address of a specific entry in the LDAP tree. |
| **Query Base DN** | `ou=people,dc=example,dc=com` | Starting entry of the search operation; whether it can be matched depends on `scope` and the filter. |
| **Bind DN** | `uid=reader,ou=service,dc=example,dc=com` | Identity used to authenticate the connection session; does not determine the search location. |

`cn`, `ou`, `uid`, and `dc` are common **attribute names** in RDNs, not fixed levels that every directory must have. DNs have their own escaping rules: a comma belonging to a value must be escaped, such as `cn=Nguyen\, Van A,ou=people,dc=example,dc=com`. Therefore, do not split a DN naively using `String.split(",")` when debugging or processing real data; you can use `javax.naming.ldap.LdapName` or `org.springframework.ldap.support.LdapNameBuilder` to parse and construct valid names.

> **Rule of thumb:** The DN indicates **where** an entry is located; the LDAP filter (for example, `(uid=lan)`) selects **which** entry within the search area; the bind DN indicates **under whose permissions** the query is executed.

## 2. Computing the Effective Base DN in Spring LDAP

In Spring LDAP, `ContextSource` can be configured with a base so that all operations from `LdapTemplate` use paths relative to that base:

```java
// Configuration example: LdapContextSource has been created, afterPropertiesSet() not yet called.
contextSource.setUrl("ldaps://ldap.example.com:636");
contextSource.setBase("dc=example,dc=com");
// User DN and password should be provided via secure configuration, not hardcoded.
```

With the configuration above, the search call:

```java
ldapTemplate.search(
    "ou=people",                  // Base relative to ContextSource
    "(uid=lan)",                 // Filter
    SearchControls.ONELEVEL_SCOPE,
    (Attributes attrs) -> attrs.get("cn").get().toString()
);
```

will search starting from **`ou=people,dc=example,dc=com`**. To run the example, import `javax.naming.directory.Attributes` and `javax.naming.directory.SearchControls`, and have a configured `LdapTemplate`. The example assumes the matching entry has a `cn` attribute; in a real application, check `attrs.get("cn") != null` before reading it.

| `ContextSource` base | Base passed to `search(...)` | Effective Base DN |
|---|---|---|
| `dc=example,dc=com` | `ou=people` | `ou=people,dc=example,dc=com` |
| `dc=example,dc=com` | `ou=contractors,ou=people` | `ou=contractors,ou=people,dc=example,dc=com` |
| `dc=example,dc=com` | `""` (empty string) | `dc=example,dc=com` |
| No base set | `ou=people,dc=example,dc=com` | `ou=people,dc=example,dc=com` |

**Common mistake:** `ContextSource` already has base `dc=example,dc=com`, yet the code passes the **full DN** `ou=people,dc=example,dc=com` as the relative base parameter. The resulting path may be wrong or duplicate the suffix. Check the configured base before modifying the filter; use relative DNs consistently in operations based on a `ContextSource` that has a base configured.

In real configurations, the base value sometimes comes from environment variables or application properties. Therefore, when debugging, verify the **runtime loaded value**, not just the default value in the source code. Both `LdapTemplate` and APIs such as `LdapClient` require a valid starting point to search the tree; filter construction or ODM mapping cannot compensate for an incorrect base.

## 3. How Search Scope Changes Visible Entries

LDAP defines three basic search scopes, corresponding to constants in `javax.naming.directory.SearchControls`:

| Scope | Java Constant | Where does it search if the base is `ou=people`? |
|---|---|---|
| **BASE / OBJECT** | `OBJECT_SCOPE` | Only the `ou=people` entry itself (if it matches the filter). |
| **ONELEVEL** | `ONELEVEL_SCOPE` | Direct children: `uid=lan`, `ou=contractors`; does **not** include the base. |
| **SUBTREE** | `SUBTREE_SCOPE` | The base, direct children, and all descendants, including `uid=minh` under `ou=contractors`. |

Consider the example tree again, with base `ou=people,dc=example,dc=com`:

```text
ou=people                     [BASE, SUBTREE]
├── uid=lan                   [ONELEVEL, SUBTREE]
└── ou=contractors            [ONELEVEL, SUBTREE]
    └── uid=minh              [SUBTREE]
```

Scopes only limit the **candidate entries considered**. The server then applies the filter. For example:

- `BASE` with `(objectClass=*)` can return `ou=people`; with `(uid=lan)` it usually returns **0 entries** because the `ou=people` entry does not have `uid=lan`.
- `ONELEVEL` with `(uid=lan)` finds Lan, but `ONELEVEL` with `(uid=minh)` returns **0 entries** because Minh is one level deeper.
- `SUBTREE` with `(uid=minh)` can find Minh; however, if the filter is wrong or the account lacks read permission for the entry, the result can still be empty.

Do not mechanically switch every query to `SUBTREE`: a larger scan area can increase search cost and return entries outside the intended business branch. Choose the scope according to the actual directory structure.

## 4. Debugging Workflow When a Query Returns Wrong Results

### Step 1: Record All Four Pieces of Information

Before editing code, identify the **effective base DN**, **filter**, **scope**, and **bind identity/access rights**. For the example searching for Lan:

```text
ContextSource.base = dc=example,dc=com
search.base        = ou=people
effective base     = ou=people,dc=example,dc=com
filter             = (uid=lan)
scope              = ONELEVEL
bind DN            = uid=reader,ou=service,dc=example,dc=com
```

Checking in order is helpful because the same "0 results" symptom can stem from many different causes.

### Step 2: Verify the Base Exists

Use `ldapsearch` to rule out a wrong DN **before** changing the filter or scope. Unlike the relative base parameter of `LdapTemplate` above, `ldapsearch -b` in the example takes the **full DN**:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.com:636 \
  -D "uid=reader,ou=service,dc=example,dc=com" -W \
  -b "ou=people,dc=example,dc=com" \
  -s base "(objectClass=*)" dn
```

`-W` prompts for the password, avoiding putting the password into shell history; LDAPS connections require a valid CA/server certificate. If the query returns the DN of `ou=people`, the base exists and is visible to this account. If the server reports **`No such object` (LDAP result code 32)**, check the RDN names, level ordering, and naming context suffix. Some servers may hide entries that are not permitted to be viewed; therefore, error 32 does not always prove the entry does not exist at all.

### Step 3: Test Depth and Filter Separately

First search for direct children using a broad filter in a test environment or on a small branch:

```bash
ldapsearch -LLL -x -H ldaps://ldap.example.com:636 \
  -D "uid=reader,ou=service,dc=example,dc=com" -W \
  -b "ou=people,dc=example,dc=com" \
  -s one "(objectClass=*)" dn
```

Next, try two scopes with the **same base**, **same bind DN**, and **same target filter** to compare:

```bash
ldapsearch -LLL -x -H ldaps://ldap.example.com:636 \
  -D "uid=reader,ou=service,dc=example,dc=com" -W \
  -b "ou=people,dc=example,dc=com" \
  -s one "(uid=minh)" dn
```

```bash
ldapsearch -LLL -x -H ldaps://ldap.example.com:636 \
  -D "uid=reader,ou=service,dc=example,dc=com" -W \
  -b "ou=people,dc=example,dc=com" \
  -s sub "(uid=minh)" dn
```

If `-s one` does not see `uid=minh` but `-s sub` does, the issue is **search scope depth**. If neither sees it, try searching with a known-good filter such as `(objectClass=*)` in a narrow scope, then check the `uid` attribute, read permissions, or actual DN branch. Do not use a whole-tree query as the default debugging approach on a large directory.

### Step 4: Port the Verified Result Back to Spring LDAP

Keep the verified **relative base**, **filter**, and **scope**; change one variable at a time to know which factor resolves the issue:

```java
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;

// ContextSource.base has been set to dc=example,dc=com.
// ldapTemplate is injected from Spring LDAP configuration.
List<String> names = ldapTemplate.search(
    "ou=people",
    "(uid=minh)",
    SearchControls.SUBTREE_SCOPE,
    (Attributes attrs) -> {
        var cn = attrs.get("cn");
        return cn == null ? "(no cn)" : cn.get().toString();
    }
);
```

Here `SUBTREE_SCOPE` is required because `uid=minh` resides under `ou=contractors`. In production code, do not concatenate user values directly into an LDAP filter: use `LdapQueryBuilder`/Spring LDAP's filter escaping mechanism when building dynamic conditions. Escaping a **filter** and escaping a **DN** are two different problems.

## 5. Reading Symptoms to Narrow Down the Cause

| Symptom | Hypothesis to Test | Quick Check |
|---|---|---|
| `NameNotFoundException` or LDAP `No such object (32)` | Base does not exist, wrong RDN, `ContextSource` base and search base combined incorrectly | `ldapsearch -s base` with full DN; compare effective base. |
| Returns 0 entries, no error | Scope too narrow, filter does not match, entry in another branch, restricted read permission | Keep bind DN unchanged, switch `one` to `sub` in a small branch; verify attributes with an LDAP tool. |
| Finds direct entries but misses entries in child OU | `ONELEVEL` does not search deeper | Use `SUBTREE` if business requirements include descendants. |
| Returns extra entries in unwanted OUs | Base too high in the tree or `SUBTREE` too broad | Narrow base to the exact OU; consider `ONELEVEL`. |
| `InvalidNameException` / Invalid DN | Unescaped comma in DN value or wrong RDN order | Parse DN with `LdapName`, compare against canonical DN on server. |
| LDAP `Invalid credentials (49)` | Wrong bind DN/password | Verify connection identity; error occurs before search scope evaluation. |
| LDAP `Insufficient access rights (50)` | Bind account lacks permissions | Use appropriate permissions and check ACLs; do not "fix" by widening scope. |

Note: LDAP servers can return different results depending on ACLs, aliases, referrals, and size/time limits. If you have confirmed the DN, scope, and filter are correct yet results still differ between `ldapsearch` and the application, compare the **server URL**, bind identity, TLS configuration, referrals, and search limits on both sides. You can enable controlled `DEBUG` logging for `org.springframework.ldap` to inspect error context in the application, but avoid writing passwords, sensitive data, or filters containing personal information into production logs.

## 6. Self-Check Exercise

With the example tree and `ContextSource.base = dc=example,dc=com`, predict which queries will find results, then test them against an LDAP test server with corresponding data:

| Base passed to `LdapTemplate` | Filter | Scope | Expected Result |
|---|---|---|---|
| `ou=people` | `(uid=lan)` | `ONELEVEL_SCOPE` | Finds `uid=lan`. |
| `ou=people` | `(uid=minh)` | `ONELEVEL_SCOPE` | Not found because `uid=minh` is one level deeper. |
| `ou=people` | `(uid=minh)` | `SUBTREE_SCOPE` | Finds `uid=minh`. |
| `ou=contractors,ou=people` | `(uid=minh)` | `ONELEVEL_SCOPE` | Finds `uid=minh`. |
| `ou=people` | `(objectClass=*)` | `OBJECT_SCOPE` | Finds only the `ou=people` entry itself. |

The results above assume the entries exist, have matching attributes, and the bind account has permission to search/read. If the outcome differs from expectations, write down the **effective base DN** of each query and verify the scope; only after that analyze the filter and access permissions.

### Key Takeaway for Troubleshooting

A valid query requires three elements together: the **right tree branch (base DN)**, the **right depth (scope)**, and the **right condition (filter)**. In Spring LDAP, always compute the effective base DN from `ContextSource.base` plus the call's relative base; in `ldapsearch`, use the full DN to verify. Isolating each component while holding the bind identity constant helps uncover the root cause without guessing at query edits.
