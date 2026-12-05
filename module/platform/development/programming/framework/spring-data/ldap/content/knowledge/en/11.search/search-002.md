# Choosing a Search Base Aligned with Data Boundaries

> **Chapter:** Search  
> **Scope:** Spring Data LDAP — navigating a directory by DN tree, mapping LDAP entries to Java objects, and searching via repositories or `LdapTemplate`.

In LDAP, a **search base** is the Distinguished Name (DN) that identifies **the starting point of a search** in the directory tree. Choosing a search base that is too broad can scan unrelated branches, return data outside the business scope, and make authorization policies harder to enforce. Choosing one that is too narrow or specifying the wrong relative DN prevents the application from finding entries even though the data exists.

For example, an HR application only needs to search for employees in `ou=staff,ou=people,dc=example,dc=org`. Running the same filter `(uid=lan)` at the root `dc=example,dc=org` might also return service accounts or partner accounts if they share the same `uid`. **The filter determines which entries match the condition; the search base and search scope determine which region of the tree the server inspects.**

In Spring Data LDAP, three layers must work together properly:

1. The `ContextSource` base DN (typically from `spring.ldap.base`).
2. The query's search base and search scope, or the entity/repository scope.
3. The actual access permissions enforced by the directory server (ACLs and other policies).

This lesson explains how to select and test these layers when data is partitioned by OU, account type, organization, or tenant.

## 1. What Is a Search Base?

Consider a simple directory tree:

~~~text
dc=example,dc=org
├── ou=people
│   ├── ou=staff
│   │   ├── uid=lan
│   │   └── uid=binh
│   └── ou=partners
│       └── uid=lan
├── ou=service-accounts
│   └── uid=sync
├── ou=groups
│   └── cn=developers
└── ou=archive
    └── uid=former
~~~

From this tree, various searches can be performed:

| Goal | Appropriate absolute search base | Reason |
|---|---|---|
| Find employees | `ou=staff,ou=people,dc=example,dc=org` | Only interested in the staff branch |
| Find partners | `ou=partners,ou=people,dc=example,dc=org` | Avoid mixing in internal users |
| Find service accounts | `ou=service-accounts,dc=example,dc=org` | Different model and permissions from personal accounts |
| Find groups | `ou=groups,dc=example,dc=org` | No need to scan the user branch |
| Find all active users across both branches | `ou=people,dc=example,dc=org` | Covers staff and partners; filter further if selecting only one type |
| Query by exact DN | `uid=lan,ou=staff,ou=people,dc=example,dc=org` | Can use `OBJECT` scope for exactly one entry |

An **entry** is identified by its full DN. An **RDN** is the name component relative to its parent, such as `uid=lan`. Multiple entries can share the same RDN while residing under different parents; therefore, `uid=lan,ou=staff,...` and `uid=lan,ou=partners,...` are two distinct DNs.

**A search base is not a filter.** `(uid=lan)` is an attribute filter condition; `ou=staff,ou=people,...` is a search location. Both affect the result, but neither substitutes for the other.

## 2. How Do Base DN, Search Base, and Search Scope Differ?

The word "base" appears at several layers, making it easy to confuse:

| Concept | Where configured | Effect |
|---|---|---|
| **ContextSource base DN** | `spring.ldap.base` or `LdapContextSource` configuration | Relative root for DNs that Spring LDAP sends to the directory |
| **Query search base** | `query().base(...)`, `LdapTemplate.search(...)` overloads, or query metadata | Entry where searching begins within the connection's scope |
| **Search scope** | `SearchScope.OBJECT`, `ONELEVEL`, `SUBTREE` | Determines whether to inspect only the root entry, direct children, or the entire subtree |
| **Search filter** | E.g., `(objectClass=inetOrgPerson)` | Selects entries matching the condition within the defined scope |
| **ACL/server policy** | Directory server configuration | Determines whether the client is actually allowed to search or read the data |

Suppose the connection configuration is:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

With `spring.ldap.base=dc=example,dc=org`, the Spring LDAP call:

~~~java
query().base("ou=staff,ou=people")
~~~

is interpreted relative to the `ContextSource` base. The actual search region starts at:

~~~text
ou=staff,ou=people,dc=example,dc=org
~~~

Do not append `dc=example,dc=org` again inside `query().base(...)` when `ContextSource` already configures the corresponding base; in many cases that produces an invalid DN or a nonexistent path.

If `ContextSource` has no base DN, query paths must be designed for the directory's full scope (full DNs may be required). An organization should adopt a consistent convention to avoid confusing **absolute** DNs with DNs **relative to `ContextSource`**.

### Three search scope values

Consider the base `ou=people,dc=example,dc=org`:

| Scope | Entries included in scope |
|---|---|
| `OBJECT` | Only the entry `ou=people,dc=example,dc=org` |
| `ONELEVEL` | Only direct children, e.g., `ou=staff` and `ou=partners` |
| `SUBTREE` | The `ou=people` entry itself and all children/descendants, including users in `staff` and `partners` |

Choosing `ONELEVEL` with base `ou=people` will **not** return `uid=lan,ou=staff,ou=people,...` because this entry is at the grandchild level. If you want employees directly under `ou=staff`, you can set the base to `ou=staff,ou=people` and the scope to `ONELEVEL`.

Conversely, `SUBTREE` includes the base entry itself. If the filter matches the OU's object class, the OU entry itself can be returned; do not assume a subtree contains only leaf entries.

## 3. Choosing a Search Base by Business Boundaries

**Data boundaries** are the set of entries a feature has a legitimate reason to access: staff, partners, service accounts, departments, tenant customers, or archived data.

A practical process for choosing a base:

1. **Clarify the business question.** Does the feature need to find "active employees" or "every identity in the directory"?
2. **Identify the branch containing the required entries.** Read the DIT design and sample DNs; do not guess branches from Java class names.
3. **Choose the smallest branch covering all valid results.** For example, `ou=staff,ou=people` instead of `dc=example,dc=org`.
4. **Choose the smallest scope that remains accurate.** If employees are direct children, use `ONELEVEL`; if there are nested department OUs, use `SUBTREE` when you need to cover them.
5. **Add filters for objectClass and business attributes.** Do not rely on the base alone to exclude all other entry types in the same branch.
6. **Verify ACLs and server policies.** The search base limits the query scope sent by the application; it is not an independent authorization control.
7. **Test both valid results and out-of-scope data.** A correct query must find entries in the allowed branch and return none from excluded branches.

### Example: employees and partners with the same uid

The directory tree contains two DNs:

~~~text
uid=lan,ou=staff,ou=people,dc=example,dc=org
uid=lan,ou=partners,ou=people,dc=example,dc=org
~~~

A filter `(uid=lan)` run from `ou=people` with `SUBTREE` can return **two** entries. The application must not assume `uid` is globally unique across the directory. If an admin feature manages only employees, the base must be `ou=staff,ou=people`; if both types are needed, the API design must explicitly handle multiple results.

### When no single common smallest branch fits

Some directories distribute employees across separate naming contexts or backends. Choosing a higher ancestor base does not guarantee the server can search across all naming contexts. In that case, query each allowed base individually or use a cross-domain search mechanism genuinely supported by the LDAP system (such as referrals or a global catalog depending on the directory), then merge the results according to business rules.

Do not set an overly broad base just to combine multiple sources; the effective search scope is also constrained by topology, naming contexts, access permissions, and referrals.

## 4. Illustrating Results with a Diagram

~~~mermaid
flowchart TD
    ROOT["dc=example,dc=org"]
    ROOT --> PEOPLE["ou=people"]
    ROOT --> SERVICES["ou=service-accounts"]
    ROOT --> GROUPS["ou=groups"]
    PEOPLE --> STAFF["ou=staff"]
    PEOPLE --> PARTNERS["ou=partners"]
    STAFF --> LAN1["uid=lan · staff"]
    PARTNERS --> LAN2["uid=lan · partner"]
    STAFF --> BINH["uid=binh"]

    classDef focus fill:#e2f3e8,stroke:#2a8053,color:#17402b
    class STAFF,LAN1,BINH focus
~~~

In the example, when the target is employees, the highlighted branch is `ou=staff` and the entries under it. Java code should express this branch selection clearly so readers can immediately verify the query's boundary.

## 5. LdapTemplate: Explicitly Specifying Base, Scope, and Filter

`LdapQueryBuilder` in Spring LDAP provides `base(...)`, `searchScope(...)`, `attributes(...)`, `countLimit(...)`, and `timeLimit(...)`. The following example finds the common name of employees located directly under `ou=staff,ou=people`:

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class StaffDirectorySearch {

    private final LdapTemplate ldapTemplate;

    public StaffDirectorySearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNamesByUid(String uid) {
        LdapQuery ldapQuery = query()
                .base("ou=staff,ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .attributes("cn")
                .countLimit(100)
                .timeLimit(2000)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(
                ldapQuery,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get()
        );
    }
}
~~~

Example assumptions: context base `dc=example,dc=org`; employees are direct children of `ou=staff,ou=people`; `inetOrgPerson` entries have `cn` under the applied schema. For an entry with multiple `cn` values, the mapper above takes only the first value; if business logic requires all values, map them into a collection.

Explanation of parameters:

| Line of code | Meaning |
|---|---|
| `base("ou=staff,ou=people")` | Start searching under the staff branch |
| `searchScope(SearchScope.ONELEVEL)` | Search only direct child entries |
| `attributes("cn")` | Request only the attribute that needs to be read |
| `countLimit(100)` | Set the limit on the number of entries the client asks the server to return |
| `timeLimit(2000)` | Set the search time limit, in milliseconds |
| `where("objectClass").is("inetOrgPerson")` | Select only entries of the appropriate user object class |
| `and("uid").is(uid)` | Filter by a `uid` value encoded via the builder API |

Some limits may be enforced more strictly by the directory server (size limit, time limit), and `countLimit` is not a pagination mechanism to guarantee reading all results. The search `timeLimit` is also distinct from the network connection timeout.

**Filter safety:** never concatenate strings like `"(uid=" + uid + ")"` from external input. The builder API constructs proper filters and escapes values. Restricting boundaries via search base and escaping filters are **two independent requirements**.

### Searching across multiple levels within the same branch

If employees are further divided into `ou=engineering,ou=staff,...` and `ou=finance,ou=staff,...`, you can change the scope to:

~~~java
LdapQuery ldapQuery = query()
        .base("ou=staff,ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("cn")
        .where("objectClass").is("inetOrgPerson");
~~~

`SUBTREE` covers employees in child OUs as well, without extending into `ou=partners`, because the `ou=partners` branch lies outside the search base.

### Finding an entry at an exact DN

When the application already knows an entry's exact DN, a subtree search is unnecessary. You can use `lookup` by DN or `OBJECT` scope:

~~~java
LdapQuery ldapQuery = query()
        .base("uid=lan,ou=staff,ou=people")
        .searchScope(SearchScope.OBJECT)
        .attributes("cn")
        .where("objectClass").is("inetOrgPerson");
~~~

In this case, the search scope consists solely of the entry at the target DN. If you only need to read an entry by DN without filtering, `ldapTemplate.lookup(...)` usually expresses the intent more directly.

## 6. Repositories and Entity Scope

In **Spring Data LDAP**, repositories typically query entities defined with ODM annotations. For example:

~~~java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=staff,ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class StaffPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    // Constructors and accessors omitted.
}
~~~

Repository:

~~~java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface StaffPersonRepository
        extends LdapRepository<StaffPerson> {

    List<StaffPerson> findByUid(String uid);
}
~~~

Here, `@Entry(base = "ou=staff,ou=people")` declares the mapping base for the internal user entity type; `findByUid(...)` builds a filter condition based on the Java `uid` property. The context base configuration, entity annotations, schema, and actual OU tree must stay consistent.

Do not treat `@Entry(base)` as a **tenant protection** mechanism in place of access control checks. Another service can still use `LdapTemplate` or a different configuration to query a broader scope if the credentials and server allow it. When multiple features have different data boundaries, clearly define which repository is used for each branch and audit every LDAP access path.

### When you need to choose a different base per query

A repository bound to a fixed entity keeps code readable in a single-branch model, but an application with many dynamic OUs (such as per-tenant branches) often needs an explicit search service using `LdapTemplate` or repository methods with controlled custom queries.

Spring Data LDAP provides `@Query` with attributes such as `base`, `searchScope`, `countLimit`, `timeLimit`, and a declared filter. However, when the base is chosen per request based on permissions, design a service layer that controls DN selection before executing the query to avoid scattering authorization logic across multiple methods.

**Note:** repositories may apply query derivation and ODM scoping rules depending on the version in use. If you use a custom `@Query(base = ...)`, test the actual behavior alongside `@Entry(base = ...)` and the context base to confirm the intended scope rather than guessing how the base layers combine.

## 7. Choosing a Safe Base in Multi-Tenant Systems

Suppose the directory contains:

~~~text
dc=example,dc=org
└── ou=tenants
    ├── ou=tenant-a
    │   ├── ou=people
    │   │   └── uid=lan
    │   └── ou=groups
    └── ou=tenant-b
        ├── ou=people
        │   └── uid=lan
        └── ou=groups
~~~

The application may only view users belonging to the tenant authorized for the logged-in session. The exact same `uid=lan` can legitimately appear in both tenants.

**What to avoid:** accepting a raw DN string from the client such as:

~~~text
ou=people,ou=tenant-b,ou=tenants
~~~

and passing it directly to `query().base(requestDn)`. If the bind account has read access to both tenants, a tenant A user could query tenant B's data.

Instead, the application must **authorize the tenant first**, look up that tenant in a trusted server-side list/registry, and then construct the DN from controlled RDN components.

Example service that searches for usernames within a tenant **already authorized by the authorization layer**:

~~~java
import java.util.List;
import javax.naming.Name;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class TenantPersonSearch {

    private final LdapTemplate ldapTemplate;

    public TenantPersonSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNames(String authorizedTenantOu) {
        // authorizedTenantOu comes from a trusted policy/registry,
        // already verified against the caller's identity; do not take
        // an arbitrary DN directly from the HTTP request.
        Name tenantPeopleBase = LdapNameBuilder
                .newInstance("ou=tenants")
                .add("ou", authorizedTenantOu)
                .add("ou", "people")
                .build();

        LdapQuery ldapQuery = query()
                .base(tenantPeopleBase)
                .searchScope(SearchScope.ONELEVEL)
                .attributes("cn")
                .countLimit(200)
                .timeLimit(2000)
                .where("objectClass").is("inetOrgPerson");

        return ldapTemplate.search(
                ldapQuery,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get()
        );
    }
}
~~~

With `authorizedTenantOu="tenant-a"` and context base `dc=example,dc=org`, the DN used for the search will be:

~~~text
ou=people,ou=tenant-a,ou=tenants,dc=example,dc=org
~~~

`LdapNameBuilder` handles RDN components according to DN syntax, avoiding bugs from unsafe DN string concatenation. **A properly escaped DN does not guarantee authorization to access it.** The decision of which tenant a caller may query must come from a trusted policy/registry; do not let the caller pick another tenant simply because the string is syntactically valid.

When strong tenant isolation is required, the directory server should enforce ACLs/service accounts or partitioning/separate instances suited to the requirement. A query's search base only helps the application restrict the search area during normal operation; it does not replace server-side authorization.

## 8. Search Base and the Authorization Model

Three layers of protection typically need to work together:

| Layer | Mechanism | What does it control? |
|---|---|---|
| **Application** | Derive base from policy, check tenant/role, limit scope | Which branch the feature sends queries to |
| **Directory server** | ACLs, bind account permission scope, search policies | Which data is actually returned and which operations are permitted |
| **Connection/infrastructure** | LDAPS/StartTLS, network policies, separate credentials | Who can connect and data security in transit |

For example, a service that only reads groups in `ou=groups` can use a dedicated credential permitted to read only that branch. Even if a code bug widens the search base to `ou=people`, ACLs limit the impact. Conversely, if the application uses a broad administrative account, setting an accurate search base in one method will not prevent mistakes in another method.

**Do not equate "no results" with "does not exist."** A directory server may hide entries or attributes via ACLs. A query with the wrong base may also return empty; some servers return an error when the base does not exist. Record and distinguish empty results, permissions, and `noSuchObject` errors during diagnosis.

### Search base does not restrict write operations

`query().base("ou=staff,ou=people")` applies only to **that specific search operation**. It does not prevent a service from calling `ldapTemplate.bind(...)`, `unbind(...)`, or `rename(...)` on another DN if the credentials have permission. When handling CRUD, each operation must determine and validate the target DN under its own rules, backed by server-side ACLs.

## 9. Optimizing Performance with Appropriate Base and Scope

Setting a narrow base usually helps the server limit how many entries it has to inspect and makes queries more predictable. However, actual efficiency also depends on indexes, the directory server's optimizer, filter complexity, the number of entries under the branch, and resource limits.

| Scenario | Reasonable choice |
|---|---|
| Finding a single entry by known DN | `lookup` or `OBJECT` scope |
| Listing employees directly under one OU | That OU as base + `ONELEVEL` |
| Finding all employees across multiple child department OUs | Appropriate parent OU as base + `SUBTREE` |
| Finding a user by UID within a tenant | Authorized tenant base + scope matching tenant structure |
| Finding groups in a dedicated OU | Base `ou=groups`, filter by group object class |
| Aggregated report across independent branches | Separate queries on each allowed base, merged in the application |

In addition to base/scope:

- Request only needed attributes with `attributes(...)`, avoiding fetching unnecessary sensitive values.
- Set reasonable result and time limits with `countLimit(...)` and `timeLimit(...)`; also check server size/time limits.
- For large result sets, look into **LDAP Simple Paged Results** or an appropriate paging mechanism supported by the server and Spring LDAP. Do not treat a count limit as complete pagination.
- Monitor latency, timeout rates, and result counts; avoid logging full personal DNs or secret attributes.
- If you frequently filter by `uid`, `mail`, or `member`, coordinate with directory administrators to evaluate actual indexes.

Even though `SUBTREE` may be the default scope in many `LdapTemplate` configurations, a method sensitive to data boundaries should **specify the scope explicitly** so reviewers clearly see the coverage.

## 10. Common Mistakes When Choosing a Search Base

### Mistake 1: Using an absolute DN when a context base is already configured

~~~yaml
spring:
  ldap:
    base: dc=example,dc=org
~~~

~~~java
// Wrong if you intend to search under the configured context base:
query().base("ou=staff,ou=people,dc=example,dc=org");
~~~

You should use:

~~~java
query().base("ou=staff,ou=people");
~~~

If results are unexpectedly empty, check the effective DN (context base + query base), how the library/provider resolves DNs, and whether the entry actually exists in the tree.

### Mistake 2: Searching from the root because "the filter is already specific enough"

~~~java
query()
    .base("")
    .searchScope(SearchScope.SUBTREE)
    .where("uid").is(uid);
~~~

In a tree with multiple branches, this approach can find multiple entries matching the UID or data outside the feature's scope. Choose the right base first, then add the filter.

### Mistake 3: Choosing ONELEVEL when entries live in child OUs

With `ou=staff` containing `ou=engineering` and `ou=finance`, `ONELEVEL` covers only the direct child OUs, not the users inside them. Switch to `SUBTREE` **when it matches the business boundary**, or search inside a more specific OU.

### Mistake 4: Taking the search base directly from a request

~~~java
// Do not accept an arbitrary DN from the client as the search boundary:
query().base(userSuppliedDn);
~~~

Solution: map the authenticated role/tenant to a base from an allowlist on the application server and enforce permissions on the directory server.

### Mistake 5: Confusing filter escaping with DN escaping

- **Filter:** characters such as `*`, `(`, `)`, and `\` must be escaped according to LDAP filter syntax; use `LdapQueryBuilder` or the corresponding filter API.
- **DN/RDN:** characters such as commas, equals signs, plus signs, or spaces in special positions must be escaped according to DN syntax; use `LdapNameBuilder` or `LdapName`.

These are two different kinds of escaping. Use the right API for each context and still verify the caller's permissions before choosing the base.

### Mistake 6: Ignoring naming contexts and referrals

An LDAP server may split data across multiple naming contexts or point to other servers via referrals. A subtree query from a DN that "looks like a parent" is not guaranteed to search across all data partitions. Understand the topology and referral policy; do not enable automatic referral following without verifying security and access permissions.

### Mistake 7: Using search boundaries as a substitute for authorization

Even if all normal queries use a narrow base, the server must still enforce ACLs. When credentials are overly broad, a single base-selection bug or a new API can expose sensitive data.

## 11. Diagnosing Search Base Issues with ldapsearch

When you do not know whether the problem is the base, scope, filter, or permissions, reproduce it using `ldapsearch` with **the same bind identity**, server, and corresponding scope. Example using LDAPS and an interactive password prompt:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=svc-app,ou=service-accounts,dc=example,dc=org" \
  -W \
  -b "ou=staff,ou=people,dc=example,dc=org" \
  -s one \
  "(objectClass=inetOrgPerson)" dn cn uid
~~~

In this command:

| Parameter | Purpose |
|---|---|
| `-H` | Select the LDAP URL |
| `-D` | Bind DN of the authorized account |
| `-W` | Prompt for password without placing it directly on the command line |
| `-b` | **Absolute** search base passed to `ldapsearch` |
| `-s one` | Single-level scope; `base` for OBJECT, `sub` for SUBTREE |
| `"(objectClass=inetOrgPerson)"` | Filter |
| `dn cn uid` | Attributes requested to be returned (DN is displayed separately) |

Unlike `LdapTemplate` when a context base is configured, `ldapsearch` in this example takes an absolute DN directly in `-b`. Convert the scope properly before comparing results.

You can run the same filter with `-s sub` to check whether users exist under child OUs, or switch `-b` to another authorized branch. If a query returns empty, check in order whether the root entry exists, read permissions, scope, and filter. Do not use an admin account to conclude that the application account necessarily has the same read permissions.

## 12. Integration Testing Search Boundaries

A useful test directory must contain **potentially confusing data**, not just one matching entry. Example fixture:

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=staff,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: staff

dn: ou=partners,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: partners

dn: uid=lan,ou=staff,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
cn: Lan Staff
sn: Lan
uid: lan

dn: uid=lan,ou=partners,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
cn: Lan Partner
sn: Lan
uid: lan
~~~

Note: the LDIF above is a fixture for an isolated test directory; the parent `dc=example,dc=org` must also be created beforehand if it does not yet exist. Use a test server schema that supports `organizationalUnit` and `inetOrgPerson`.

Meaningful test cases:

| Scenario | Input | Expected result |
|---|---|---|
| Search staff `lan` | Base `ou=staff,ou=people`, ONELEVEL, `uid=lan` | Only entry `Lan Staff` |
| Search partner `lan` | Base `ou=partners,ou=people`, ONELEVEL | Only entry `Lan Partner` |
| Search from `ou=people` | SUBTREE, `uid=lan` | May return both entries, showing UID is not tree-wide unique |
| Wrong scope | Base `ou=people`, ONELEVEL, `uid=lan` | Does not find either entry under the child OUs |
| Wrong base | Base `ou=missing,ou=people` | Server reports appropriate error or app handles per config; do not equate with 0 matches |
| Special filter input | UID containing `*` or parentheses | Builder API escapes it, does not expand into arbitrary filter |
| Unauthorized tenant | Tenant A requests to view tenant B | Rejected by application before calling LDAP; server ACL blocks if missed |
| Wrong bind permission | Staff-only read account searches partners | Receives no partner data; inspect server message and policy |

A solid test must **assert both the set of returned entries and their DNs**, because two different entries can share the same `uid` or `cn`. Asserting only "results are non-empty" can miss bugs that pull from the wrong branch.

### Example search feature test

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
@ActiveProfiles("test")
class StaffDirectorySearchIntegrationTest {

    @Autowired
    private StaffDirectorySearch search;

    @Test
    void doesNotReturnPartnerWithSameUid() {
        List<String> names = search.findNamesByUid("lan");

        assertEquals(List.of("Lan Staff"), names);
    }
}
~~~

The example assumes the fixture has been loaded, the `StaffDirectorySearch` service is registered as a Spring bean (via `@Service` or a `@Bean` configuration), and the test directory supports the corresponding schema and base DN. This integration test is **meaningful only when actually connected to a test LDAP server**, not just initializing `ApplicationContext`.

In production, never test write/delete operations using real accounts and live data. Use a dedicated test LDAP with an equivalent structure; you may add read-only smoke tests on a permitted, non-sensitive branch.

## 13. Checklist for Reviewing an LDAP Search

Before approving a code change or deploying a search endpoint, answer:

- **Data:** Which branch contains all valid entries? Are there any OUs/tenants that must never be scanned?
- **Context base:** What is `spring.ldap.base` currently set to? Does `query().base(...)` receive a relative DN or is it intentionally configured in full?
- **Scope:** OBJECT, ONELEVEL, or SUBTREE? Does the scope cover the exact depth of the DIT?
- **Filter:** Does it filter by the proper objectClass and attributes per schema? Are external values escaped?
- **Authorization:** Who chooses the base? Is a DN or tenant taken directly from unvalidated input?
- **ACLs:** Does the LDAP credential have the right permission scope; does the server block access to out-of-scope branches?
- **Performance:** Are attributes, count limits, time limits, and handling for large result sets in place?
- **Testing:** Is there a fixture with duplicate UIDs in two branches; are out-of-scope data and nonexistent search bases tested?
- **Deployment:** Have the base DN, naming contexts, and OU structures of dev/test/prod been verified?

When an incorrect result appears, inspect in order: **context base → search base → scope → filter → ACL → schema and data**. This order prevents tweaking the filter when the query is actually searching a different branch.

## 14. Hands-On Exercise

**Scenario:** a Spring Data LDAP application manages employees and partners. Both branches have duplicate `uid` values. The service must provide two methods: searching employees and searching partners. A senior admin screen may view both types if authorized.

Perform the following steps:

1. Set up a test LDAP with an `ou=people` tree containing `ou=staff` and `ou=partners`; load two entries with the same `uid` but different DNs.
2. Configure `spring.ldap.base=dc=example,dc=org` and connect via `LdapTemplate`.
3. Create two queries using the same `uid=lan` filter but with the search base corresponding to each branch.
4. Compare `ONELEVEL` and `SUBTREE` after adding an `ou=engineering` sub-branch under staff.
5. Run a search command from `ou=people` with SUBTREE; explain why both entries with the same UID appear.
6. Write a test proving a user authorized to view only staff cannot select the partners base via the API.
7. Restrict returned attributes to `cn` and `uid`; add count/time limits and compare logs/latency before and after on a large test dataset.
8. Document the corresponding ACL policy so the directory server also enforces the boundary if application code has a bug.

**Completion criteria:** queries return the right entries by branch and scope, out-of-boundary data never leaks into results, no filter or DN is concatenated directly from user strings, and error cases are handled clearly.

## 15. Takeaways and References

**Search base answers "which branch to start searching from"; search scope answers "how deep to search"; filter answers "which entries match"; ACL answers "what the client is allowed to see."** Designing a proper Spring Data LDAP query requires coordinating all four factors while clearly understanding the `ContextSource` base DN.

Technical references to consult according to the library version in use:

- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `base`, `searchScope`, `attributes`, `countLimit`, `timeLimit`, and filters.
- [Spring LDAP — LdapQueryBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html): `LdapQueryBuilder` methods.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource` base DN and `LdapTemplate` configuration.
- [Spring Data LDAP — Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html): repository queries, parameters, and escaping.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): SearchRequest, baseObject, scope, and search results.
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN representation and escaping.
