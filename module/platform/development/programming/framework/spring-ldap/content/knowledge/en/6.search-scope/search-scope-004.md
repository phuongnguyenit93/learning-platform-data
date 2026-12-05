# Search base relative to ContextSource in Spring LDAP

When searching LDAP with Spring LDAP, a very common mistake is **having the right filter but setting the wrong search base**. The reason lies in the fact that an application can configure a **base DN on `ContextSource`**, and then pass a **separate search base for each query**. In standard `LdapTemplate` usage, the search base is interpreted **relative to the base DN configured on `ContextSource`**.

This lesson belongs to the **Search scope** chapter of SPRING_LDAP. Its goal is to pinpoint the exact namespace a query targets, distinguish base from filter and scope, avoid DN duplication, and apply that mindset when working with `LdapTemplate`, `LdapClient`, or ODM. The examples use an HR LDAP directory; TLS configuration, authentication, pooling, authorization, and testing are also placed in their proper spots in the access flow.

## 1. Three easily confused kinds of "base" or "root"

Suppose the LDAP server serves the following directory tree:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   ├── uid=binh
│   └── ou=contractors
│       └── uid=chi
├── ou=groups
│   ├── cn=engineering
│   └── cn=operations
└── ou=services
    └── cn=ldap-reader
~~~

Components to distinguish:

| Concept | Example | What is it used for? |
| --- | --- | --- |
| **Naming context** | `dc=example,dc=org` | The namespace served by the LDAP server, administered on the server |
| **`ContextSource` base DN** | `dc=example,dc=org` | The working root Spring LDAP uses when resolving operation DNs |
| **Query search base** | `ou=people` | The entry where the search starts, relative to the `ContextSource` base |
| **Search scope** | `SUBTREE_SCOPE` | Search depth: base, direct children, or whole subtree |
| **Search filter** | `(objectClass=inetOrgPerson)` | Condition selecting matching entries within the search scope |

**The naming context published by the server and the base configured on the client do not always match.** For example, an application that only needs personnel can configure the base `ou=people,dc=example,dc=org`, even though the server also hosts groups and service accounts.

A DN (*Distinguished Name*) consists of RDNs (*Relative Distinguished Names*) from a specific entry up to the root. Entry An has the full DN:

~~~text
uid=an,ou=people,dc=example,dc=org
~~~

If a DN is written **relative to** `dc=example,dc=org`, it can be represented as `uid=an,ou=people`. The word "relative" here refers to **the DN suffix treated as a known root**; it does not mean the LDAP server will automatically infer every remaining part of the name.

## 2. Search base resolution rule

In search operations via `LdapTemplate`, resolution can be visualized as follows:

~~~text
ContextSource base:       dc=example,dc=org
Search base sent by code: ou=people

Actual base on the server:
ou=people,dc=example,dc=org
~~~

Mental rule:

> **Effective base DN = relative search base + ContextSource base DN**.

This is name interpretation within the application's scope, **not arbitrary string concatenation**. A DN is a structured format with escaping syntax and RDN ordering, so when building names dynamically, use a DN-aware API like `LdapNameBuilder` instead of manual string concatenation.

The following table illustrates this when `ContextSource` has base `dc=example,dc=org`:

| Search base passed to `LdapTemplate` | Effective base on the LDAP server | Meaning |
| --- | --- | --- |
| `""` (empty) | `dc=example,dc=org` | Search from the configured root |
| `ou=people` | `ou=people,dc=example,dc=org` | Search the personnel branch |
| `ou=contractors,ou=people` | `ou=contractors,ou=people,dc=example,dc=org` | Search the contractors branch |
| `ou=groups` | `ou=groups,dc=example,dc=org` | Search groups |
| `uid=an,ou=people` | `uid=an,ou=people,dc=example,dc=org` | Start from entry An if the entry exists |
| `ou=people,dc=example,dc=org` | May be interpreted as `ou=people,dc=example,dc=org,dc=example,dc=org` | **Wrong**: duplicated base suffix |

Key point: APIs working relative to `ContextSource` **do not automatically detect that a DN string looks full and strip the duplicate suffix**. Once a base is configured, do not include that same suffix again in the search base of regular operations.

### When `ContextSource` has no base configured

If the `ContextSource` base DN is empty, a search base like `ou=people,dc=example,dc=org` can be used to specify the full branch within a naming context served by the server. However, this is a **different configuration**, so do not copy a search base verbatim from one system to another without checking the `ContextSource` base.

Also, do not equate an empty search base under a `ContextSource` that has a base configured with the LDAP **Root DSE**. With a configured base, `""` points to that root; the Root DSE is a special entry at the server's empty DN, accessed through its own dedicated context/operation.

## 3. Configuring `ContextSource`: one shared root

`ContextSource` is the layer that supplies JNDI contexts for accessing LDAP. `LdapContextSource` is a commonly used implementation. It holds the server URL, base DN, bind credentials, and related environment settings.

In a Spring Boot application with Spring LDAP auto-configuration support, you can use:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=ldap-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

This is an illustrative configuration. The password is read from an environment variable or secret store; do not place real passwords in source code. For secure connections, the server must have a valid certificate and the client must trust the appropriate CA. If using StartTLS instead of LDAPS, configure and verify the TLS session according to the mechanism supported by the LDAP stack.

Two values in the configuration are very different:

- `base` is **the root used to resolve names for the application's LDAP operations**.
- `username` is **the account DN used to bind**, usually declared as a full DN, e.g., `cn=ldap-reader,ou=services,dc=example,dc=org`.

Do not apply the relative search base rule to automatically strip the suffix of the bind DN. How Spring LDAP configures the bind identity and how `LdapTemplate` resolves search DNs are **two separate concerns**.

If configuring in Java instead of Spring Boot:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfiguration {

    @Bean
    LdapContextSource contextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn("cn=ldap-reader,ou=services,dc=example,dc=org");
        // Pass password from Secret Manager/environment in a real system.
        // source.setPassword(...);
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
~~~

The Java example clarifies where `setBase(...)` goes; it is **not yet a complete connection configuration for production** because the password must be loaded securely. In a Spring Boot project, consistently choose either auto-configuration or a custom bean to avoid two `ContextSource` beans duplicating the same role.

A fixed base DN reduces repeated DN strings across services and repositories, but it is **not an absolute security boundary**. The server still enforces actual permissions using ACLs and the bind identity.

## 4. A complete query consists of base, scope, and filter

To find all employees under `ou=people` including the contractors branch, the three components work together as follows:

~~~text
ContextSource base: dc=example,dc=org
Query search base:  ou=people
Scope:              subtree
Filter:             (objectClass=inetOrgPerson)

Server searches from:
ou=people,dc=example,dc=org

Then filters by objectClass over the entries in that subtree.
~~~

**Base determines location**, **scope determines depth**, and **filter determines condition**. You cannot fix a wrong base merely by changing the filter. If the base points to a nonexistent branch, a completely valid filter still returns no data.

### Three scope values

| Search scope (JNDI) | Entry region evaluated from search base | With search base `ou=people` |
| --- | --- | --- |
| `OBJECT_SCOPE` | Only the entry right at the base | Only `ou=people` |
| `ONELEVEL_SCOPE` | Direct child entries, **excluding** the base | `uid=an`, `uid=binh`, `ou=contractors` |
| `SUBTREE_SCOPE` | The base and all descendants at every depth | `ou=people`, An, Binh, `ou=contractors`, Chi |

A query using the filter `(objectClass=inetOrgPerson)` also excludes OUs that do not carry this class. Therefore:

| Scope | Result with user filter from `ou=people` |
| --- | --- |
| Object | 0 users |
| One level | An and Binh |
| Subtree | An, Binh, and Chi |

Thus, **not seeing Chi at one-level is expected behavior**, because Chi is two levels beneath `ou=people`. This case is unrelated to filter escaping or a `ContextSource` error.

## 5. Spring LDAP example with `LdapQueryBuilder`

Suppose the application needs to search for a `uid` across the entire user tree, including nested OUs. `LdapQueryBuilder` lets you express base, scope, and filter independently:

~~~java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

record PersonView(String uid, String fullName, String email) {}

@Service
public class PeopleDirectory {

    private final LdapTemplate ldapTemplate;

    public PeopleDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonView> findByUid(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 128) {
            throw new IllegalArgumentException("Invalid uid");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchControls.SUBTREE_SCOPE)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(
                query,
                (AttributesMapper<PersonView>) attrs -> new PersonView(
                        (String) attrs.get("uid").get(),
                        (String) attrs.get("cn").get(),
                        attrs.get("mail") == null
                                ? null
                                : (String) attrs.get("mail").get()));
    }
}
~~~

When `ContextSource` has base `dc=example,dc=org`, this method searches starting from **`ou=people,dc=example,dc=org`**. It does not search inside `ou=groups` or `ou=services` because those two branches lie outside the subtree rooted at `ou=people`.

Some implementation details:

1. `.base("ou=people")` declares only the **part relative** to the `ContextSource` base; there is no need to append `dc=example,dc=org`.
2. `.searchScope(SearchControls.SUBTREE_SCOPE)` allows searching inside `ou=contractors` and deeper levels.
3. `.where(...).is(uid)` lets the filter builder handle escaping of user-supplied values; do not concatenate filter strings manually.
4. `AttributesMapper` receives only attributes. `mail` is handled as an attribute that may be absent.
5. The result list may contain 0, 1, or multiple entries; `uid` uniqueness across multiple OUs must be determined by directory policy, not assumed from the attribute name.

If the business layer also needs the entry's DN, use `ContextMapper` or ODM as appropriate. Understand which context the returned name is relative to before storing it or passing it to another API.

### Searching only direct children of an OU

If business logic only manages employees directly under `ou=people`, change the query configuration:

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchControls.ONELEVEL_SCOPE)
        .where("objectClass").is("inetOrgPerson");
~~~

In the example tree, An and Binh will be evaluated, while Chi under `ou=contractors` will not. **You do not need to change `ContextSource`** to change the search scope or search base for a feature.

## 6. What does an empty search base mean?

An empty search base is typically used when you want to search from the exact root declared in `ContextSource`. For example:

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("")
        .searchScope(SearchControls.ONELEVEL_SCOPE)
        .where("objectClass").is("organizationalUnit");
~~~

With `ContextSource.base = dc=example,dc=org`, the query searches for OUs **directly** beneath `dc=example,dc=org`: `ou=people`, `ou=groups`, and `ou=services`, assuming the server allows reading these entries.

Still using `.base("")` but switching to `SUBTREE_SCOPE` searches across the entire `dc=example,dc=org` branch, which can be very large. An empty base does not automatically mean "search nothing"; its meaning depends on the configured base and scope.

For instance, to look up only the entry at the `ContextSource` root, use `OBJECT_SCOPE`. When querying metadata on the **Root DSE** (the LDAP server's empty DN), do not mechanically apply this technique if `ContextSource` already has a non-empty base configured.

## 7. What happens when `ContextSource` base is set to an OU?

Suppose another project is only allowed to operate on personnel data and configures:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: ou=people,dc=example,dc=org
    username: cn=ldap-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

Search bases now have different meanings:

| Search base in service | Effective search base | Expected outcome |
| --- | --- | --- |
| `""` | `ou=people,dc=example,dc=org` | Starts at the people OU |
| `ou=contractors` | `ou=contractors,ou=people,dc=example,dc=org` | Contractors branch |
| `uid=an` | `uid=an,ou=people,dc=example,dc=org` | Entry An |
| `ou=people` | `ou=people,ou=people,dc=example,dc=org` | Wrong: duplicated people OU |
| `ou=groups` | `ou=groups,ou=people,dc=example,dc=org` | Wrong location: not the groups branch beside people |

A snippet `.base("ou=people")` might work properly in environment A (`ContextSource` base is `dc=example,dc=org`) yet fail in environment B (`ContextSource` base is already `ou=people,dc=example,dc=org`).

Therefore, **the search base is not a constant independent of connection source configuration**. When deploying across multiple environments, test the **ContextSource base + query base** pair together.

### Should `ContextSource` base be at the naming context or a functional OU?

Either can be appropriate:

- Base at `dc=example,dc=org`: flexible for querying `ou=people`, `ou=groups`, `ou=services`; services must choose specific search bases.
- Base at `ou=people,dc=example,dc=org`: operations within the personnel area are concise; accessing `ou=groups` outside this base requires another appropriate access configuration.

The choice depends on business scope and directory structure. Even if the base points to a single OU, **access permissions must still be enforced by LDAP ACLs**; do not treat the client's base as an authorization mechanism replacing ACLs.

## 8. A result entry's relative DN differs from the search base

The search base is the starting point of the query; **a result entry's DN** indicates where that entry resides in the DIT. For example:

~~~text
ContextSource base:
dc=example,dc=org

Query search base:
ou=people

Matching entry:
uid=chi,ou=contractors,ou=people,dc=example,dc=org
~~~

In Spring LDAP APIs, returned context data may provide the DN **relative to the ContextSource base**, whereas raw JNDI search results may represent the name **relative to the search base**. Therefore, never assume every API returns DNs anchored to the same root.

For example, `DirContextOperations.getDn()` inside an `LdapTemplate` mapping flow is commonly used to obtain an entry's DN in the `ContextSource` context, whereas the name represented by raw JNDI `SearchResult.getName()` must be interpreted relative to the active search scope.

To prevent bugs:

- When logging for investigation, explicitly note whether you are printing the **full DN**, **DN relative to ContextSource**, or **name relative to search base**.
- Do not blindly prepend or append `ou=people` to a result DN that already includes that suffix.
- Do not blindly append `dc=example,dc=org` to a full DN that already carries this suffix.
- Use `Name`/`LdapName` APIs when manipulating RDNs or combining DNs, instead of splitting and joining strings with `split(",")`.
- When passing a DN from one service to another service with a different `ContextSource` base, re-establish the naming reference frame; ideally pass the identifier and full context according to the API contract.

A relative name is not an "incomplete" name in the sense of an error: it is complete **within the context of a clearly defined base**. Mistakes usually happen when transferring names between contexts while ignoring the base.

## 9. Building a dynamic search base by OU

There are cases where an API lets users pick a department to search for employees. For example, the user selects `contractors` to search under `ou=contractors,ou=people`.

Do not construct a search base with arbitrary string concatenation:

~~~java
// Risk of invalid DN syntax when organizationUnit contains special characters.
String relativeSearchBase = "ou=" + organizationUnit + ",ou=people";
~~~

Use a DN-aware builder:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String organizationUnit = "contractors";

Name relativeSearchBase = LdapNameBuilder.newInstance("ou=people")
        .add("ou", organizationUnit)
        .build();

// ou=contractors,ou=people
~~~

`LdapNameBuilder` handles escaping special characters in RDN values according to DN syntax. Escaping does not replace **validating whether the OU belongs to an allowed set**: the application should check against an allowlist of branches permitted by business rules, rather than letting users specify an arbitrary DN.

If using `LdapTemplate` with an overload accepting `Name` for the search base, you can pass `relativeSearchBase` directly. If using an API that accepts only strings, convert the validly constructed `Name` to a string with `toString()`. Verify the exact overloads for the Spring LDAP version your project uses.

Example using an `LdapTemplate` overload with `SearchControls` and `AttributesMapper`:

~~~java
import java.util.List;
import javax.naming.Name;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public List<String> findDirectUserNames(
        LdapTemplate template, Name relativeSearchBase) {

    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);

    return template.search(
            relativeSearchBase,
            "(objectClass=inetOrgPerson)",
            controls,
            (AttributesMapper<String>) attributes ->
                    (String) attributes.get("cn").get());
}
~~~

Here, the base is already built under `ou=people`, so there is no need (and you must not) append the base DN `dc=example,dc=org` again. The filter in the example is a **constant string defined by the application**; when putting user input into filter values, use `LdapQueryBuilder` or an escaping filter builder instead of string concatenation.

## 10. Errors when misconfiguring the search base

| Symptom | Possible cause | How to investigate |
| --- | --- | --- |
| No results even though entry exists | Base points to wrong OU or scope is not deep enough | Check the entry's full DN, `ContextSource` base, query base, and scope |
| `NameNotFoundException` / LDAP `noSuchObject (32)` | Effective search base does not exist, often due to duplicated suffix | Log both base components (without exposing secrets) and resolve the expected full DN |
| Works in environment A but not in B | Different `spring.ldap.base` configuration | Compare bases across environments before modifying the filter |
| Empty search base returns way too many results | Searching at the `ContextSource` root with `SUBTREE_SCOPE` | Restrict search base, scope, and size/time limits |
| Finds An/Binh but misses Chi | `ONELEVEL_SCOPE` does not descend into `ou=contractors` | Switch to `SUBTREE_SCOPE` if business requirements need it |
| Unexpected results appear | Search base is too high or filter is too broad | Narrow the OU, filter, returned attributes, and access permissions |
| DN syntax error | RDN concatenated with commas, equals signs, or special characters | Use `LdapNameBuilder` and clarify relative vs. full DN |
| Finds branch but cannot read all entries | ACLs, referrals, size/time limits, or server policy | Check bind identity and specific LDAP responses |
| Finds user but update fails | Write permissions or schema constraints, not necessarily the search base | Distinguish search operations from modify/bind operations |

Keep in mind that a syntactically valid search base may still not exist on the server. When a query fails, do not rush to change the filter or widen the search from the root. Verify the entry's location and permitted range first.

### Systematic diagnostic approach

For the question "why wasn't `uid=chi` found?", follow in order:

1. Confirm Chi's actual DN is `uid=chi,ou=contractors,ou=people,dc=example,dc=org`.
2. Read the actual `ContextSource.base` configuration in use (avoid guessing from another environment's config).
3. Read the search base in the query and resolve the effective DN.
4. Check whether `searchScope` covers the `ou=contractors` level.
5. Check whether the filters `(uid=chi)` and `(objectClass=inetOrgPerson)` match the schema/entry.
6. Check the bind identity's ACLs, referrals, and server limits.
7. If still wrong, use a test LDAP client with appropriate permissions to compare the same **base DN, scope, and filter** over a verified TLS connection.

This workflow isolates location errors, depth errors, filter syntax errors, permission issues, and connection failures.

## 11. Testing two ContextSource configurations

To ensure the service does not accidentally depend on a specific base DN, test the same LDAP tree with two configurations:

**Configuration A:**

~~~text
ContextSource base: dc=example,dc=org
Search base:        ou=people
Effective base:     ou=people,dc=example,dc=org
Scope:              SUBTREE
Filter:             (objectClass=inetOrgPerson)
Expected:           An, Binh, Chi
~~~

**Configuration B:**

~~~text
ContextSource base: ou=people,dc=example,dc=org
Search base:        ""
Effective base:     ou=people,dc=example,dc=org
Scope:              SUBTREE
Filter:             (objectClass=inetOrgPerson)
Expected:           An, Binh, Chi
~~~

Both configurations can target the same search region even though the **query base** value differs. This provides a direct visual verification of the relative relationship.

In integration tests, include the following cases:

| Case | Base/Scope | What to prove |
| --- | --- | --- |
| Right base, one level | `ou=people` + one level in config A | Only An/Binh, excludes Chi |
| Right base, subtree | `ou=people` + subtree in config A | Includes Chi |
| Base with duplicated suffix | `ou=people,dc=example,dc=org` in config A | Query does not target the intended people branch |
| Empty base | `""` + subtree in config B | Searches from `ou=people`, not Root DSE |
| Nonexistent branch base | `ou=unknown` in config B | Receives server-appropriate result/error; does not silently fall back to another branch |
| Filter with special characters | UID like `a*b` via filter builder | `*` character is treated as a literal value during exact match |

Never include real account details or passwords in test reports. Use a test directory with purposefully created data, and avoid running arbitrary broad searches on production systems.

## 12. Practice: tracing query resolution

Suppose the server has the DIT from section 1 and `ContextSource.base` equals `dc=example,dc=org`. For each configuration below, determine the **effective base** and **the set of candidate entries** before applying the filter.

| Exercise | Search base | Scope | Filter |
| --- | --- | --- | --- |
| A | `ou=people` | OBJECT | `(objectClass=*)` |
| B | `ou=people` | ONELEVEL | `(objectClass=inetOrgPerson)` |
| C | `ou=people` | SUBTREE | `(objectClass=inetOrgPerson)` |
| D | `ou=contractors,ou=people` | SUBTREE | `(uid=chi)` |
| E | `""` | ONELEVEL | `(objectClass=organizationalUnit)` |
| F | `ou=people,dc=example,dc=org` | SUBTREE | `(uid=an)` |

### Answers with explanations

| Exercise | Effective base | Expected result with illustrative DIT |
| --- | --- | --- |
| A | `ou=people,dc=example,dc=org` | The `ou=people` entry, because OBJECT evaluates only the base itself |
| B | `ou=people,dc=example,dc=org` | An and Binh; Chi lies deeper |
| C | `ou=people,dc=example,dc=org` | An, Binh, and Chi |
| D | `ou=contractors,ou=people,dc=example,dc=org` | Chi |
| E | `dc=example,dc=org` | OUs `people`, `groups`, `services` at the direct child level |
| F | May become `ou=people,dc=example,dc=org,dc=example,dc=org` | Wrong base due to duplicated suffix; not the intended `ou=people` branch |

Results assume entries exist, classes match, the server grants read access, and no result limits interfere. In exercise F, the exact error form is determined by the server; the key takeaway is that **the naming configuration is wrong**.

### Extension exercise

Suppose `ContextSource.base` changes to `ou=people,dc=example,dc=org`. Adjust exercises B, C, and D so they still search the same target areas as before. Answer: change the base of B and C to `""`, and the base of D to `ou=contractors`; keep scope and filter unchanged. This illustrates that the search base in code must be read in relation to `ContextSource`, not in isolation.

## 13. Key principles to remember

- **The search base of `LdapTemplate` is interpreted relative to the `ContextSource` base DN** in standard usage; avoid repeating the configured base suffix.
- **`ContextSource` base** is the root for operations; **search base** identifies the branch to search; **search scope** determines depth; **filter** determines which entries match.
- With base `dc=example,dc=org`, search base `ou=people` points to `ou=people,dc=example,dc=org`. With base `ou=people,dc=example,dc=org`, search base `""` also points to that entry.
- An empty search base on a `ContextSource` with a non-empty base **is not the Root DSE**.
- When building dynamic OUs/DNs, use `LdapNameBuilder`; when building filters containing input, use `LdapQueryBuilder` or an escaping filter API. The two kinds of escaping **are different**.
- Constrain base, scope, returning attributes, and result counts to avoid overly broad queries. Use an account with minimal ACLs and properly configured, tested LDAPS/StartTLS connections.
- Before changing code because "no data was returned," check the **`ContextSource` base + query base** pair together with scope and filter. That is the fastest way to separate location mistakes from query bugs.
