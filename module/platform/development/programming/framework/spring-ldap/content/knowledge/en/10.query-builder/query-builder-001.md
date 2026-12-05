# LdapQuery and How to Describe a Query in Spring LDAP

## 1. From a Business Question to an LDAP Search Request

Suppose an HR administration application needs to find the account with `uid=alice` across all departments under `ou=people`. We need to determine **where to search from**, **how many levels deep to traverse**, **which entries match the condition**, **which attributes to retrieve**, and **whether to limit the results**.

In **Spring LDAP**, `LdapQuery` describes the components of an LDAP search request. `LdapQueryBuilder` provides an API to build that description in a readable way, instead of concatenating raw filters and managing scattered parameters.

An illustrative query:

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery ldapQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("alice");
~~~

The snippet above **only creates a query description**. It does not connect to the server, search for entries, or return data yet. An execution component such as `LdapTemplate.search(ldapQuery, mapper)` sends the request through `ContextSource`.

This lesson belongs to the **Query builder** chapter of the **Spring LDAP** module. The topics of DN, schema, filter, and search scope are connected into a complete query; at the same time, we will examine how to build queries safely, limit results, handle errors, and test against an LDAP directory.

**After this lesson, you will be able to:**

- Distinguish between `LdapQuery`, `LdapQueryBuilder`, `LdapTemplate`, and `ContextSource`.
- Describe an LDAP Search using **base DN, search scope, filter, attribute list, and limits**.
- Write safe queries with `where(...).is(...)`, combine conditions, and map results.
- Explain why a query returns empty or fails even when the filter is valid.
- Verify queries using `ldapsearch`, TLS, ACLs, and test data.

## 2. Five Components That Determine LDAP Search Results

An LDAP search request can be visualized as follows:

~~~text
Search request
├── Base DN           : Which entry to start searching from?
├── Search scope      : Check base, one child level, or the whole subtree?
├── Search filter     : Which entries match the condition?
├── Returning attrs   : Which attributes to return?
└── Size/time limits  : Stop after how many results or how long?

           LdapQuery
               |
               v
        LdapTemplate.search(...)
               |
          ContextSource
               |
            LDAP server
               |
       ACL + schema + matching
               |
          Search results
~~~

| Component | Example | Role |
| --- | --- | --- |
| **Base DN** | `ou=people` (relative) | Root for tree traversal |
| **Scope** | `SearchScope.SUBTREE` | Includes the base and all descendant entries |
| **Filter** | `(&(objectClass=inetOrgPerson)(uid=alice))` | Condition for an entry to be selected |
| **Attributes** | `uid`, `cn`, `mail` | Attributes requested in the result |
| **Limits** | 100 entries; 5,000 ms | Client-side limits, which may be restricted more tightly by the server |

Two points to remember:

1. **A filter does not replace base/scope.** Even with a correct filter, a query will not automatically search across OUs outside the selected scope.
2. **Attributes are not filter conditions.** Requesting only `cn` does not mean LDAP only searches for entries that have `cn`; if you need a condition, it must go into the filter.

An `LdapQuery` describes **a single search operation**, not a transaction, not a statement to create/modify entries; it does not change the bind DN and does not decide which server is connected.

## 3. LDAP Tree Example: How Do Base, Scope, and Filter Combine?

Consider a test directory:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=alice
│   ├── ou=engineering
│   │   ├── uid=bob
│   │   └── ou=platform
│   │       └── uid=carol
│   └── ou=sales
│       └── uid=david
└── ou=groups
    └── cn=developers
~~~

Assume the entries `alice`, `bob`, `carol`, and `david` have object class `inetOrgPerson`, while the OUs have `organizationalUnit`.

### 3.1. How Is Base Computed from ContextSource?

If `LdapContextSource` is configured with:

~~~text
ContextSource base = dc=example,dc=org
~~~

then the query:

~~~java
LdapQuery q = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson");
~~~

usually searches from the **effective DN**:

~~~text
ou=people,dc=example,dc=org
~~~

You should not repeat `dc=example,dc=org` in a relative query base if it is already configured on the ContextSource. Meanwhile, the `ldapsearch` tool typically requires the **full DN** via the `-b` option.

### 3.2. Three Search Scopes

| Spring LDAP Scope | Meaning with base `ou=people` | Candidate entries evaluated |
| --- | --- | --- |
| `SearchScope.OBJECT` | Only the entry at the base | `ou=people` |
| `SearchScope.ONELEVEL` | Direct child entries only, excluding base | `uid=alice`, `ou=engineering`, `ou=sales` |
| `SearchScope.SUBTREE` | Base and all descendants | `alice`, `bob`, `carol`, `david`, plus OUs in the branch |

The entries in the last column are only **candidates under evaluation**; the filter and access permissions determine whether they actually appear in the results.

With the filter `(objectClass=inetOrgPerson)` and full read permissions on the sample data:

- OBJECT returns no users because the `ou=people` entry is not an `inetOrgPerson`.
- ONELEVEL returns `alice`.
- SUBTREE returns `alice`, `bob`, `carol`, `david`.

No scope automatically expands into `ou=groups` when the base is `ou=people`.

### 3.3. A Filter Is a Logical Expression, Not a Path

Example:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=alice))
~~~

The `&` sign means **AND**: an entry must both be a user matching the object class and have `uid=alice`. If you omit the object class condition, the query might match other types of entries that also happen to have a `uid` attribute.

However, a syntactically valid filter does not guarantee results: `uid` must be properly defined in the schema, the account must have search permissions, and the entry must reside within the chosen base/scope.

## 4. Setting Up ContextSource and LdapTemplate

To run an `LdapQuery`, the application needs an `LdapTemplate` configured with a `ContextSource`. Java Config example:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
~~~

~~~yaml
# application.yml: illustrative settings for a test LDAP server
app:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

`app.ldap.*` is a group of properties **defined by the example application**. If using Spring Boot auto-configuration, the project can use `spring.ldap.urls`, `spring.ldap.base`, `spring.ldap.username`, and `spring.ldap.password` with the appropriate dependency. Do not create two beans with the same role without knowing which bean gets injected into the repository.

The distinct roles:

- **URL** `ldaps://ldap.example.org:636`: connection endpoint and protocol.
- **Base DN** `dc=example,dc=org`: suffix/root for resolving relative DNs.
- **Bind DN**: identity of the account accessing the server.
- **Query base** `ou=people`: specific branch for each query.

TLS certificates must be trusted and hostnames verified. A lookup-only account should not have permissions to modify/delete entries or alter the schema. Never put passwords in source code, logs, or API responses.

## 5. Writing Your First Query: Finding a UID Across an Entire Branch

The following example implements a repository that looks up a user's display name from a UID. Assume users may reside under multiple child OUs inside `ou=people`.

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Repository;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Repository
public class UserDirectoryRepository {

    private final LdapTemplate ldapTemplate;

    public UserDirectoryRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNamesByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery ldapQuery = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("cn")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(
                ldapQuery,
                (AttributesMapper<String>) attributes -> {
                    if (attributes.get("cn") == null) {
                        return "";
                    }
                    return String.valueOf(attributes.get("cn").get());
                }
        );
    }
}
~~~

### 5.1. Reading the Code in Order

1. `query()` creates the builder.
2. `.base("ou=people")` selects the search DN **relative to the ContextSource base**.
3. `.searchScope(SearchScope.SUBTREE)` searches across all child OUs.
4. `.attributes("cn")` requests only the needed display field.
5. `.where("objectClass").is("inetOrgPerson").and("uid").is(uid)` builds an AND filter; the `uid` value is encoded according to filter grammar.
6. `ldapTemplate.search(ldapQuery, mapper)` **executes** the request and maps the entries into `List<String>`.

**Key takeaway:** the builder describes the question; the template asks that question to the LDAP server and processes the results. Do not call `query()` and assume data has already been read.

### 5.2. Why Does the Example Return a List Instead of a Single User?

An LDAP search can match multiple entries. You should not assume `uid` is a unique key across the **entire subtree** in every deployment; two child OUs can have the same UID if the server does not enforce a dedicated uniqueness constraint.

If the business logic requires uniqueness, you must check `0`, `1`, and `>1` results with explicit messages and policies. Do not blindly pick the first element and treat it as the right account. Nor should you rely on result ordering, as a standard LDAP search does not guarantee stable sorting on its own.

### 5.3. What Happens When an Attribute Is Not Returned?

In the standard schema, `inetOrgPerson` inherits from `person`, which requires `cn`, but ACLs can prevent the client from seeing an attribute. The example mapper returns an empty string when `cn` is missing from the result; a real application should explicitly decide whether to skip the entry, use a fallback value, or report missing data.

Some multi-valued attributes require iterating over all values rather than calling `Attribute.get()` once.

## 6. Describing Queries with Multiple Conditions

A query often combines business conditions. For example, finding only users with the matching object class, belonging to the right OU, and having a known UID:

~~~java
LdapQuery q = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(uid);
~~~

Logically equivalent filter:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=alice))
~~~

In the example filter, `alice` is an **illustrative value**. If `uid` comes from a client, do not concatenate raw filter strings. The builder accepts the value and escapes special characters according to LDAP filter syntax.

### 6.1. Common Filter Operators to Know

| LDAP Syntax | Meaning | Example |
| --- | --- | --- |
| `(uid=alice)` | Equality match | Exact UID |
| `(mail=*)` | Presence check | Has at least one mail value |
| `(cn=A*)` | Substring match if supported by schema | Name starting with A |
| `(&(a=x)(b=y))` | AND | Both conditions |
| `(|(a=x)(a=y))` | OR | At least one condition |
| `(!(a=x))` | NOT | Negates condition |
| `(score>=10)` | Lower-bound comparison | Requires ordering matching rule |
| `(score<=20)` | Upper-bound comparison | Requires ordering matching rule |

Here `score` is a **hypothetical** attribute, not a standard attribute built into `inetOrgPerson`. Greater-than/less-than filters are only meaningful when the server's attribute type has an appropriate **ordering matching rule**.

Do not manually implement every comparison via string concatenation. When complex filters are needed, use `LdapQueryBuilder` methods or `Filter` objects appropriate for your Spring LDAP version; avoid building filter structure from untrusted input.

### 6.2. Base, Scope, Filter, and Attributes Are Not Interchangeable

A common design mistake is choosing a very broad base `dc=example,dc=org`, subtree scope, and an overly simple filter `(objectClass=*)`, then filtering most of the data in Java. This query can scan many entries, read unrelated data, and hit server limits.

A better approach is choosing a sufficiently narrow base (e.g., `ou=people`), a selective filter (`uid` or appropriate business criteria), and requesting only needed attributes. If the LDAP server does not index the searched attribute, optimized Java code still cannot make the server search faster.

## 7. Limiting Results and Search Time

Besides base, scope, filter, and attributes, `LdapQueryBuilder` can express **count limit** and **time limit** via the Spring LDAP API.

~~~java
LdapQuery q = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn")
        .countLimit(100)
        .timeLimit(5000)
        .where("objectClass").is("inetOrgPerson");
~~~

The numbers above are **illustrative only**: a maximum of 100 results as the client-side limit passed along, and a deadline of 5,000 milliseconds. Server-side limits, authorization policies, and LDAP controls may apply additional constraints; **reaching a limit does not mean the entire directory has been scanned**.

These APIs are not equivalent to paging. A request with a count limit of 100 does not automatically fetch page 2 when the server holds thousands of entries.

### 7.1. When Is Paging Needed?

If an admin screen only needs at most a few dozen results, a size limit may be appropriate. However, if the goal is to synchronize tens of thousands of entries, the application must design pagination (such as the LDAP Simple Paged Results control if supported by the server), manage cookies/session state, and check whether results were truncated. You should not rely on `countLimit` to report that "all data has been loaded".

### 7.2. Search Timeout Differs from Network Timeout

The query `timeLimit` is a search-level limit; connection open timeouts and network read timeouts are configured separately on the `ContextSource`/JNDI provider. A timeout should not be caught and turned into an empty list, because the application would mistake an infrastructure failure for "user does not exist".

## 8. Result Mapping: LdapQuery Does Not Decide the Returned Java Type

`LdapQuery` specifies which entries are queried; the **mapper** specifies how to convert an entry into a Java object. Suppose we also need to return UID and email:

~~~java
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.NamingException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

// Java 17: illustrative record for presentation data.
record PersonSummary(String uid, String name, String mail) {}

class PeopleLookup {
    private final LdapTemplate template;

    PeopleLookup(LdapTemplate template) {
        this.template = template;
    }

    List<PersonSummary> findPeople() {
        LdapQuery q = query()
                .base("ou=people")
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson");

        return template.search(q,
                (AttributesMapper<PersonSummary>) attrs ->
                        new PersonSummary(
                                firstValue(attrs, "uid"),
                                firstValue(attrs, "cn"),
                                firstValue(attrs, "mail")
                        ));
    }

    private static String firstValue(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        return attr == null ? null : String.valueOf(attr.get());
    }
}
~~~

This example uses a `record`, available in modern Java versions; in older Java projects, it can be replaced with a regular POJO class. `mail` may be absent so the mapper returns `null` for that field; how this is represented at the API layer must be decided separately.

In this example, the query does not explicitly specify a search scope. **When scope is a business requirement, set it explicitly** via `.searchScope(SearchScope.SUBTREE)` or another scope rather than relying on the default behavior of an API or library version. This is important if users can live under multiple child OUs.

If you want to retrieve the **DN** alongside attributes, you can use a mapper that receives the corresponding LDAP context (such as `ContextMapper`/`DirContextOperations` depending on the supported API). A DN is not a regular attribute like `cn`; avoid assuming that listing `dn` in the attribute list always returns the same data across all servers.

### 8.1. Mapper for Multi-Valued Attributes

An entry may have multiple `telephoneNumber` or `description` values. `Attribute.get()` retrieves only one value; if you need all of them, iterate over `Attribute.getAll()` and close the enumeration per the JNDI contract. The query builder does not automatically flatten multi-valued attributes into an exact string.

### 8.2. Where Do LdapClient and ODM Fit?

`LdapClient` can provide a fluent API in Spring LDAP versions that support it; ODM maps entries to Java classes. Even though the call style differs from `LdapTemplate`, the server still processes **base, scope, filter, and ACLs** according to the LDAP protocol. The `LdapQuery` concept helps you understand query structure independently of how results are mapped.

## 9. Preventing LDAP Injection: Distinguish Filter Values and DNs

LDAP has multiple grammars requiring different escaping rules. Two grammars that especially need to be distinguished are **filter** and **DN/RDN**.

### 9.1. Avoid Manually Concatenating Filter Strings

**Do not do this:**

~~~java
String unsafeFilter = "(uid=" + suppliedUid + ")";
~~~

If `suppliedUid` contains `*` or parentheses, string concatenation can alter the meaning of the filter. For LDAP filters, characters in values that need escaping include `*`, `(`, `)`, backslash, and NUL.

**Use the builder instead:**

~~~java
LdapQuery safe = query()
        .base("ou=people")
        .where("uid").is(suppliedUid);
~~~

Values are encoded according to **filter** syntax. Do not double-escape manually and do not take user input as arbitrary **attribute names** or **logical expressions**.

### 9.2. Base DNs Also Need Control

A query base like `ou=people` should come from **trusted configuration or an allowlist of values**, not an arbitrary DN string sent by a client to scan every OU.

If you genuinely need to construct a DN from a user-supplied value, use a structured DN builder such as `LdapNameBuilder`:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name userDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", suppliedUid)
        .build();
~~~

`LdapNameBuilder` handles **DN** syntax, which is completely different from the escaping done by `where("uid").is(...)` for **filters**.

### 9.3. Validation and Resource Limits

The builder reduces injection risk through filter values, but it does not decide whether a UID tens of thousands of characters long is valid for the business domain. The API layer must validate input data, restrict allowed OU scopes, enforce query size and time limits, and control which attributes are searchable. A syntactically valid query can still cause excessive load.

## 10. Comparing LdapQuery with ldapsearch and JNDI

### 10.1. Equivalent Command-Line Invocation

With the sample data, you can test directly against a test LDAP server:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-reader,ou=system,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=alice))" \
  uid cn mail
~~~

Comparison:

| Spring LDAP | ldapsearch | Meaning |
| --- | --- | --- |
| ContextSource URL | `-H` | Server and protocol |
| ContextSource bind credentials | `-D` and `-W` | Authentication identity |
| Base `ou=people` + ContextSource base `dc=example,dc=org` | `-b ou=people,dc=example,dc=org` | Effective search DN |
| `SearchScope.SUBTREE` | `-s sub` | Search all levels in the branch |
| `where(...).is(...)` | Quoted filter string | Condition |
| `attributes("uid","cn","mail")` | `uid cn mail` | Attributes to return |

`-W` prompts for the password interactively, avoiding password exposure in shell command history. Hostnames, DNs, and accounts are all examples. If the certificate is untrusted, fix the truststore/CA and hostname; do not disable TLS verification just to run the command.

### 10.2. Direct JNDI Using SearchControls

In JNDI, a similar query can use `SearchControls` to set scope and attributes:

~~~java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn", "mail"});
controls.setCountLimit(100L);
controls.setTimeLimit(5000);

// DirContext.search(baseDn, filter, controls) executes the query.
~~~

When using JNDI directly, the application must also manage `DirContext`, `NamingEnumeration`, and exceptions manually. `LdapQueryBuilder` centralizes the search description; `LdapTemplate` executes it and manages resource lifecycle through the framework.

## 11. Diagnosing Empty Results or Errors from a Query

Do not treat "query returned empty" and "query failed to execute" as the same thing.

| Symptom | Possible Cause | Verification Step |
| --- | --- | --- |
| Returns an empty list | No matching entry, wrong base/scope/filter, or ACL hides data | Compare with `ldapsearch`, verify DN and permissions |
| Sees only users in the direct OU | Scope is `ONELEVEL` instead of `SUBTREE` | Check `searchScope` and tree structure |
| `mail` missing in mapper | Attribute not requested, entry lacks `mail`, or read permission restricted | Check `attributes(...)`, schema, ACLs |
| LDAP **32 / noSuchObject** | Base DN does not exist or is not visible | Verify relative/absolute DN |
| LDAP **50 / insufficientAccessRights** | Bind identity lacks permissions | Check ACLs; do not escalate privileges arbitrarily |
| LDAP **87 / filterError** | Invalid filter syntax | Inspect builder, values, and conditions |
| LDAP **18 / inappropriateMatching** | Incompatible matching rule | Check schema of the attribute type |
| LDAP **3 / timeLimitExceeded** | Time limit exceeded | Check scope, indexes, timeout, server load |
| LDAP **4 / sizeLimitExceeded** | Results exceed limit | Narrow the query or use paging if appropriate |
| TLS/bind/connection failure | Invalid certificate, credentials, endpoint, or server error | Check truststore, URL, network, and safe logs |

LDAP servers may return varying error details or mask data according to policy. Logs should capture query type, LDAP code, deadline/timeout, bean/context name, and correlation ID as needed; do not log passwords, full entries containing personal data, or filters containing secrets.

### 11.1. Search Is Not a Modification Operation

An `LdapQuery` and `LdapTemplate.search` only describe and perform **reads**. To add/modify/delete entries, use dedicated APIs such as `bind`, `modifyAttributes`, `rename`, and `unbind` according to granted permissions. Do not mistake the query builder for an LDAP update tool.

### 11.2. Security and Pooling

Pooling can reduce the cost of acquiring a context, but it does not make a broad filter efficient, does not grant extra permissions, and does not replace TLS. When using multiple bind identities or StartTLS, evaluate compatibility with the provider to avoid reusing a context with the wrong identity. A normal template call releases resources automatically; when interacting with `DirContext` directly, close it according to its lifecycle.

## 12. Testing LdapQuery on Multi-Level OU Data

Prepare a **test LDAP directory** with entries `alice`, `bob`, `carol`, and `david` matching the tree in Section 3. Data must conform to the schema (e.g., `inetOrgPerson` with `cn`, `sn`), the read account must have appropriate ACLs, and the connection must use LDAPS with a trusted certificate.

### 12.1. Test Matrix

| Query | Expected Result |
| --- | --- |
| Base `ou=people`, scope OBJECT, filter `(objectClass=inetOrgPerson)` | No users |
| Base `ou=people`, scope ONELEVEL, same filter | `alice` |
| Base `ou=people`, scope SUBTREE, same filter | `alice, bob, carol, david` |
| SUBTREE with UID `bob` | Exact `bob` entry in child OU |
| SUBTREE with non-existent UID | Empty list if the request succeeds |
| Base `ou=groups`, filter `(uid=alice)` | Alice not found |
| Query returning only `cn` | All attributes are not automatically present in mapper |
| Count limit lower than entry count | Results must not be treated as a complete set |
| UID input containing `*`, `(`, `)` | Builder treats it as a filter value, does not turn it into another condition |
| Wrong bind credentials or invalid TLS cert | Connection/authentication error occurs, not "empty result" as a normal outcome |

Note: LDAP search order is not guaranteed, so compare **sets of DNs or UIDs** rather than element positions. If UIDs can collide across OUs, compare actual DNs to avoid misidentifying accounts.

### 12.2. Testing Query Construction vs. Execution

There are two distinct testing layers:

1. **Query construction tests:** Do base, scope, filter, attributes, and limits accurately reflect business requirements? Are safe value handling and input validation applied?
2. **Integration tests:** Does the LDAP server actually evaluate filters and matching rules as expected? Are ACLs, paging, TLS, schema, indexes, and real tree data compatible?

A unit test that only mocks `LdapTemplate` cannot prove LDAP permissions or that the filter is actually evaluated properly by the server. Never run write tests against real accounts and never elevate production privileges just to make a test case pass.

## 13. Step-by-Step Lab

**Context:** A login system needs to look up users by UID across different child OUs, retrieving only `uid`, `cn`, and `mail`, and must not scan into the groups OU.

1. **Identify data:** From the tree in Section 3, write the full DNs of Bob and Carol; explain why ONELEVEL can miss these two entries.
2. **Build query:** With ContextSource base `dc=example,dc=org`, use `query().base("ou=people")`, `SearchScope.SUBTREE`, and filter `where("uid").is(uid)`.
3. **Add object class:** Combine `objectClass=inetOrgPerson` with AND to select only user entries.
4. **Restrict attributes:** Request `uid`, `cn`, `mail`, then map to an appropriate DTO/record.
5. **Execute:** Call `LdapTemplate.search`, testing a real UID in a deep OU, a non-existent UID, and a UID containing special characters.
6. **Cross-check:** Run an `ldapsearch -s sub -b "ou=people,dc=example,dc=org"` command with the equivalent filter; compare returned DNs and values.
7. **Scope:** Switch to OBJECT/ONELEVEL and explain why the result count changes even when the filter stays the same.
8. **Limits:** Add count/time limits suitable for test data and describe how to detect incomplete results; if paging is needed, research the mechanism supported by the server.
9. **Permissions:** Use an authorized read-only account, then test an account with restricted permissions on another branch. Distinguish ACL issues from an incorrect query.
10. **Security:** Verify LDAPS certificate/hostname; verify that passwords or unnecessary personal data are not logged, and that user values are never turned into raw DNs/filters.

### Self-Check Questions

1. What does `LdapQuery` describe and what does `LdapTemplate` add?
2. Why can `.base("ou=people")` correspond to the full DN `ou=people,dc=example,dc=org`?
3. What is the difference between OBJECT, ONELEVEL, and SUBTREE?
4. Why is `.attributes("cn")` not equivalent to the condition `(cn=*)`?
5. When searching for a UID from API input, why is the builder better than concatenating `"(uid=" + uid + ")"`?
6. Does a count limit prove the client has read the entire directory?
7. Why should returning two entries with the same UID not be resolved automatically by taking the first element?
8. What can cause a query to return empty even when the filter is syntactically valid?
9. Why cannot a search query create or modify entries on its own?
10. When are integration tests against a real LDAP server needed instead of only testing the query object?

## 14. Summary

**`LdapQuery` is the description of an LDAP Search request**, while **`LdapQueryBuilder`** helps build that description with meaningful methods: **base**, **search scope**, **filter**, **returning attributes**, and **limits**. **`LdapTemplate.search(...)`** is what actually executes the query via `ContextSource` and maps the results. To write correct queries, you must understand relative/absolute DNs, schema and filter matching, ACL permissions, and entry placement in the directory tree. To query safely, use the builder instead of concatenating filters from input, constrain base/scope and resources, protect connections with verified TLS, handle errors distinctly from empty results, and test against a suitable LDAP server.
