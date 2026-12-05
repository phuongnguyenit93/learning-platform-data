# Relative DN vs. Base Context in Spring LDAP

In LDAP, every **entry** has a **Distinguished Name (DN)** identifying its location in the directory tree. When working with Spring LDAP, a common source of confusion is that the full DN seen in the directory and the **DN passed into `LdapTemplate`** can differ, because `ContextSource` is already configured with a **base context**. Understanding this relationship accurately helps avoid searching the wrong branch, duplicating DN suffixes, and acting on the wrong entry.

After this lesson, you will be able to:

- Distinguish **full DN**, **relative DN**, **Relative Distinguished Name (RDN)**, and **base context**.
- Given a full DN and a base context, derive the DN portion to pass into Spring LDAP operations.
- Understand the difference between `ContextSource.base` and the **search base** of an individual query.
- Build relative DNs with `LdapNameBuilder`, avoiding manual DN string concatenation from input data.
- Diagnose common errors when `lookup` or `search` fails to find an entry due to choosing the wrong base.

## 1. DNs in the Directory Tree: Written from Leaf to Root

Suppose an organization stores accounts and groups in the structure:

```text
dc=org
└── dc=example
    ├── ou=people
    │   ├── uid=lan
    │   └── uid=minh
    └── ou=groups
        └── cn=developers
```

The full DN of user entry `lan` is:

```text
uid=lan,ou=people,dc=example,dc=org
```

A DN consists of **Relative Distinguished Names (RDNs)** separated by commas. The standard LDAP representation writes the most specific RDN first, followed by parent RDNs:

| Component | Role |
| --- | --- |
| `uid=lan` | RDN of the user entry in the example |
| `ou=people` | Branch containing users |
| `dc=example,dc=org` | Domain suffix in the example directory tree |
| `uid=lan,ou=people,dc=example,dc=org` | Full DN used to locate the entry in the tree |

**RDN is not synonymous with relative DN.** The RDN `uid=lan` is just one name component; a relative DN can comprise **one or more RDNs**, depending on the base context the application selects. In special cases, an RDN can contain multiple attribute–value pairs, such as `cn=Lan+uid=lan`; therefore, do not try to parse DNs by splitting manually on commas or plus signs.

## 2. What Is a Base Context?

A **base context**, or base DN in Spring LDAP's `ContextSource` configuration, is the position the application uses as the **relative root for LDAP operations**.

For example, the application configures:

```text
base context = dc=example,dc=org
```

When calling `LdapTemplate.lookup` with:

```text
uid=lan,ou=people
```

Spring LDAP performs the operation on the entry with the full DN:

```text
uid=lan,ou=people,dc=example,dc=org
```

You can picture it as:

```text
Relative DN:    uid=lan,ou=people
Base context:   dc=example,dc=org
                ─────────────────────────────────────
Full DN:        uid=lan,ou=people,dc=example,dc=org
```

This is a **name-composition model to understand addressing**, not a recommendation to concatenate user strings into DNs. For dynamic values, use an LDAP Name API to handle escaping and RDN structure properly.

The base context is a **client** configuration choice. It does not change the DN stored on the server, nor does it have to match the root or suffix of the entire directory server. One application may choose `dc=example,dc=org`; another application may be configured solely at the branch `ou=people,dc=example,dc=org`.

### Same Entry, Multiple Relative DN Spellings

| Base context in the application | Entry's full DN | Relative DN passed to `LdapTemplate` |
| --- | --- | --- |
| `dc=example,dc=org` | `uid=lan,ou=people,dc=example,dc=org` | `uid=lan,ou=people` |
| `ou=people,dc=example,dc=org` | `uid=lan,ou=people,dc=example,dc=org` | `uid=lan` |
| No base configured (empty base) | `uid=lan,ou=people,dc=example,dc=org` | `uid=lan,ou=people,dc=example,dc=org` |

Therefore, **there is no single string "Lan's relative DN" that holds for every application**. That string only has meaning once you know which base it is relative to.

## 3. Configuring the Base Context in Spring LDAP

In a Spring Boot application integrating Spring LDAP, you can configure it in `application.yml`:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=service-account,ou=system,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

The URL, service user, and DN values in the example are hypothetical; in deployment, replace them with real details, supply the `LDAP_BIND_PASSWORD` environment variable, and configure trusted TLS certificates appropriate for your infrastructure.

- `spring.ldap.urls` specifies the LDAP server address. The example uses LDAPS; environments using StartTLS have their own connection configuration.
- `spring.ldap.base` is the **base context for entry operations**.
- `spring.ldap.username` is the **DN used to bind (authenticate)** to the server; in the example it is supplied in full form. Do not mistake this for a relative DN to pass into `LdapTemplate.lookup`.
- `spring.ldap.password` should come from a secrets source; never commit real passwords to a repository.

If creating `LdapContextSource` in Java instead of Boot properties, `setBase("dc=example,dc=org")` has the same meaning: DNs passed to `LdapTemplate` operation methods are interpreted relative to the configured base context.

**Security note:** the base context is a mechanism for locating and narrowing the application's operational scope, **not an authorization boundary**. The server must still enforce ACLs for the bind account; the application should use TLS connections and grant only necessary permissions.

## 4. Looking Up an Entry by Relative DN with `LdapTemplate.lookup`

Suppose `LdapTemplate` is configured with base `dc=example,dc=org`. We want to read `cn` from entry `uid=lan,ou=people,dc=example,dc=org`.

```java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

public class UserDirectory {
    private final LdapTemplate ldapTemplate;

    public UserDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String readCommonName() {
        return ldapTemplate.lookup(
            "uid=lan,ou=people",
            (ContextMapper<String>) context -> {
                DirContextOperations entry = (DirContextOperations) context;
                return entry.getStringAttribute("cn");
            }
        );
    }
}
```

Here, `lookup` receives the **relative DN** `uid=lan,ou=people`, while the actual entry on the server has a full DN including `dc=example,dc=org`. `lookup` is used when the **entry name is already known**; it differs from `search`, which uses a search base and filter to find entries.

A classic mistake is passing the full DN to the same `LdapTemplate`:

```java
// Wrong if ContextSource already sets base = "dc=example,dc=org"
ldapTemplate.lookup(
    "uid=lan,ou=people,dc=example,dc=org",
    (ContextMapper<String>) context ->
        ((DirContextOperations) context).getStringAttribute("cn")
);
```

In that case, the `dc=example,dc=org` suffix can be applied **twice**, causing the wrong name to be looked up and typically leading to an entry-not-found error. The fix is to follow one consistent rule: **DNs passed to `LdapTemplate` must be relative to the configured base context**.

## 5. Building Relative DNs Safely with `LdapNameBuilder`

When `uid` comes from a method parameter, avoid writing:

```java
String relativeDn = "uid=" + uid + ",ou=people"; // Avoid
```

Attribute values in a DN can contain commas, plus signs, special characters, spaces in sensitive positions, and more, and must be escaped per DN rules. Direct string concatenation easily builds broken names and can even let input alter how RDNs are interpreted.

Spring LDAP provides `LdapNameBuilder` to create structured names:

```java
import javax.naming.Name;

import org.springframework.ldap.support.LdapNameBuilder;

public Name relativeUserDn(String uid) {
    return LdapNameBuilder.newInstance()
        .add("ou", "people")
        .add("uid", uid)
        .build();
}
```

With `uid = "lan"`, the DN is represented as `uid=lan,ou=people`. The `add` calls in the example start from the parent branch RDN `ou=people` and then append the child RDN `uid=lan`. For a value like `"lan,qa"`, the builder represents the comma as part of the **`uid` value** rather than a new RDN delimiter.

That name can be passed directly into a lookup:

```java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

Name userDn = relativeUserDn(uid);

String commonName = ldapTemplate.lookup(
    userDn,
    (ContextMapper<String>) context ->
        ((DirContextOperations) context).getStringAttribute("cn")
);
```

Keep two distinct types of escaping in mind:

- **DN escaping** is used when building entry names under DN rules (RFC 4514); use `LdapNameBuilder` or the `LdapName` API.
- **LDAP filter escaping** is used when embedding values in search conditions; use `LdapQueryBuilder` or the corresponding filter builder.

Do not use filter-escaping functions to build DNs, or vice versa.

## 6. Distinguishing Base Context from Search Base

An application typically has **two base levels**:

1. **Base context** set once on `ContextSource`, such as `dc=example,dc=org`.
2. **Search base** for a single `search` call, such as `ou=people`, evaluated **relative to the base context**.

Example:

```text
ContextSource base:  dc=example,dc=org
Search base:         ou=people
Actual search root:  ou=people,dc=example,dc=org
Filter:              (uid=lan)
Found entry:         uid=lan,ou=people,dc=example,dc=org
```

Writing the query in Spring LDAP:

```java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

List<String> foundUids = ldapTemplate.search(
    query()
        .base("ou=people")
        .where("uid").is("lan"),
    (AttributesMapper<String>) attributes ->
        (String) attributes.get("uid").get()
);
```

In the example, `base("ou=people")` is not the **full DN** of the data region; it is a child path under the configured base context. The filter `(uid=lan)` checks attribute values of entries within the search scope.

Comparison:

| Operation | DN-related input | Interpretation |
| --- | --- | --- |
| `lookup("uid=lan,ou=people", mapper)` | Relative DN of **one entry** | Looks up that exact entry under the base context |
| `search(query().base("ou=people").where("uid").is("lan"), mapper)` | Search base + filter | Finds entries matching the filter within `ou=people` under the base context |
| `search(query().base("ou=groups")..., mapper)` | Different search base | Searches within the groups branch, still under the same base context |

The search base determines **where searching begins**, while the filter determines **which entries match the condition**. Search scope (base object, one level, or whole subtree) further governs search depth; do not confuse search scope with base context.

## 7. When Using `ldapsearch`, DNs Are Usually Given in Full Form

For comparison with a command-line tool connecting directly to the server, look at an example (DNs and hostname are hypothetical):

```bash
ldapsearch -H ldaps://ldap.example.org:636 \
  -D "cn=service-account,ou=system,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  "(uid=lan)" dn cn
```

With `ldapsearch`, the `-b` argument in the example is the **full search base** sent to the server. In a Spring LDAP application configured with `base: dc=example,dc=org`, the corresponding search base is simply `ou=people`. Both forms point to the same location in the directory tree because **the clients' starting points differ**.

When verifying with an external tool, compare the full DN in the `dn: ...` output against the actual base context and search base used by the application. Do not blindly copy the `dn: ...` string from `ldapsearch` and pass it into `LdapTemplate` when a base is already configured.

## 8. Common Errors and How to Diagnose Them

| Symptom or mistake | Possible cause | Resolution |
| --- | --- | --- |
| `lookup` reports entry not found even though `ldapsearch` finds it | Passing a full DN when `ContextSource` already has a base, causing the suffix to repeat | Check the base and pass only the DN portion beneath the base |
| `lookup("uid=lan")` does not find the entry | Base is set to `dc=example,dc=org`; missing `ou=people` | Use `uid=lan,ou=people` or adjust the base if appropriate |
| `search` returns empty | Search base is `ou=groups` while users live in `ou=people`, or filter does not match | Check search base, search scope, and filter |
| Names with commas or plus signs fail or hit the wrong entry | Manual DN string concatenation without escaping RDN values | Build the DN with `LdapNameBuilder` |
| App works in environment A but fails in B | The two environments use different base contexts, while code hardcodes a DN | Check the base per environment; compute appropriate relative DNs |
| Data is found but update is rejected | Insufficient permissions, schema/entry constraints, or server ACLs | Check bind account, ACLs, schema, and write permissions |

A short diagnostic procedure:

1. Identify the **full DN** of the target entry on the server, e.g. `uid=lan,ou=people,dc=example,dc=org`.
2. Read the **base context** of `ContextSource`, e.g. `dc=example,dc=org`.
3. Derive the **relative DN** by stripping the base suffix according to RDN structure, e.g. `uid=lan,ou=people`; do not use ad-hoc string slicing for complex names.
4. For `search`, also inspect the **search base**, **filter**, and **scope**. For `lookup`, verify the entry's exact relative DN.
5. If errors persist, verify entry existence, connection/TLS, access permissions, referrals, and directory server constraints.

A properly written DN can still be inaccessible due to ACLs; conversely, successfully reaching the server does not prove the code chose the right entry. When performing write operations, verify the target name before mutating data.

## 9. Practice Exercise

Suppose the server contains three entries:

```text
uid=lan,ou=people,dc=example,dc=org
uid=minh,ou=people,dc=example,dc=org
cn=developers,ou=groups,dc=example,dc=org
```

The application configures its base context as `dc=example,dc=org`.

**Questions:**

1. To `lookup` `minh`'s entry, which DN do you pass?
2. To find the `developers` group using filter `(cn=developers)`, what should the relative search base be?
3. If the base context changes to `ou=people,dc=example,dc=org`, what is `lan`'s relative DN? With this base, can you find the `developers` group using search base `ou=groups`?
4. A `uid` has the raw value `lan,qa`. Why can `"uid=" + uid + ",ou=people"` produce the wrong DN?
5. In the application, `lookup("uid=lan,ou=people,dc=example,dc=org")` fails to find the entry even though external tools find it. What do you check first?

**Reference Answers:**

1. `uid=minh,ou=people`, because the `dc=example,dc=org` suffix is already supplied by `ContextSource`.
2. `ou=groups`. Combined with the base context, the search base resolves to `ou=groups,dc=example,dc=org`.
3. The relative DN is `uid=lan`. The `ou=groups,dc=example,dc=org` branch lies **outside** the current base context; it cannot be addressed via a child search base such as `ou=groups`. To operate on that branch, choose an appropriate base or another `ContextSource` according to the application design.
4. The comma in the value must be escaped so it is not misinterpreted as an RDN delimiter; `LdapNameBuilder` handles this.
5. Check `ContextSource.base`. If the base is already `dc=example,dc=org`, call `lookup("uid=lan,ou=people", ...)`; then verify the DN, ACLs, and connectivity as needed.

## 10. Summary

A full DN specifies an entry's position in the LDAP tree. A **relative DN** is the path portion computed from a **specific base context**; this portion can contain multiple RDNs, unlike the concept of a single **RDN**.

In Spring LDAP, `ContextSource` establishes the base for operations; `LdapTemplate.lookup` uses the entry's relative DN; `LdapTemplate.search` takes a relative search base and a filter. Construct dynamic DNs with `LdapNameBuilder`, use a dedicated builder for filters, and protect connections with TLS while enforcing access controls on the LDAP server.

References:

- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN structure and escaping.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): DNs, search operations, and search scope.
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, query builders, and building DNs.
