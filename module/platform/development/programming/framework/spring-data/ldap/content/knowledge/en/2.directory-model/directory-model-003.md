# Naming context, suffix, and the root of a directory domain

In **Spring Data LDAP**, an `LdapRepository` or `LdapTemplate` call only returns the right results when the application knows **which branch of the directory tree it is searching**. Two systems that both contain the entry `uid=u1001` can return different results because they use different **naming contexts**, **suffixes**, or **base DNs**. Misconfiguring the search root is one of the most common reasons an application reports "account not found" even though the entry actually exists.

This lesson in the **Directory Model** chapter explains naming contexts, suffixes, and the root of a directory domain in LDAP, and distinguishes them from RootDSE, DNS domain names, OUs, and search bases. From there, you can choose the appropriate DN when mapping hierarchical entries to Java objects, querying with repositories/`LdapTemplate`, performing scoped CRUD operations, applying safe LDAP filters, configuring secure connections, and testing against a real directory.

## 1. Viewing a directory as a tree of distinguished names

LDAP organizes entries into a **Directory Information Tree (DIT)**. Each entry is identified by a **Distinguished Name (DN)**, built from **Relative Distinguished Names (RDNs)** along the path toward the naming root.

Example of an organization's directory tree:

```text
             (logical root of the DIT)
                     │
          dc=example,dc=org               ← naming context root / suffix
              ├── ou=people
              │     ├── uid=u1001
              │     └── uid=u1002
              └── ou=groups
                    └── cn=developers
```

The DN of user `u1001` is:

```text
uid=u1001,ou=people,dc=example,dc=org
```

Components to keep distinct:

- **RDN** `uid=u1001` names the entry relative to its parent entry.
- **Parent DN** `ou=people,dc=example,dc=org` identifies where the entry is contained.
- **Full DN** `uid=u1001,ou=people,dc=example,dc=org` identifies the entry at its current position in the tree.
- **The root of the data domain under consideration** `dc=example,dc=org` is the entry at the top of the subtree managed by the server for the naming context in this example.

A directory can serve **multiple independent subtrees**, so the diagram above does not imply that `dc=example,dc=org` is the sole root of all information provided by the LDAP server.

### Example entries at each level

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=u1001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: u1001
cn: An Nguyen
sn: Nguyen
mail: an.nguyen@example.org
```

The LDIF merely illustrates the related entries, assuming the directory schema includes those object classes. The fields `objectClass`, `dc`, `ou`, `cn`, `sn`, and `uid` have schema-defined required/allowed rules; you cannot create an entry just by having a valid DN while ignoring the schema or server write permissions.

## 2. What is a naming context?

A **Naming Context (NC)** is a **subtree with a defined root name** that a directory service manages, stores, or advertises as a naming unit. A naming context is often tied to storage boundaries, request routing, replication, or administrative boundaries, depending on the LDAP product.

For example, a server may serve:

```text
dc=example,dc=org            ← NC A
dc=partners,dc=example,dc=org ← NC B if configured as a separate NC
```

NC B has a DN that looks like it sits beneath NC A, but if it is an **independent administrative partition**, you should not assume a subtree search in NC A will cross into NC B. How referrals, subordinate databases, and query scopes are handled depends on the specific LDAP server and its configuration.

In another system, NCs may not share any suffix at all:

```text
dc=example,dc=org
o=contractors
```

Therefore, **a naming context does not have to start with `dc=`** and does not have to map one-to-one with a DNS domain name.

An NC answers the question: **"Under which root names is this server responsible for providing data?"** If a client sends a DN outside the regions the server can serve, the server may report no such object, return a referral, or reject the request depending on the implementation and policy.

### Is the root of a naming context a real entry?

In the common LDAP model, the DN of an NC root also represents a real entry (such as `dc=example,dc=org`) that clients can search or read if permitted. However, **advertising an NC** and **provisioning the entry data** according to the schema are two separate things. Some servers bootstrap the root automatically, while some environments require creating a valid root entry. Do not rely on seeing `namingContexts` to assume all attributes of the root entry already exist or are readable.

## 3. What is a suffix and how does it relate to a naming context?

A **suffix** in many LDAP servers is the **root DN configured for a database/backend or served directory region**. In many OpenLDAP operations guides, `suffix` is the DN suffix of entries stored under that database, and it usually corresponds to the root of a naming context.

Illustrative configuration description (for conceptual clarity only, not a complete config file):

```text
OpenLDAP backend X:
    suffix = dc=example,dc=org

Entries in backend X:
    uid=u1001,ou=people,dc=example,dc=org
    cn=developers,ou=groups,dc=example,dc=org
```

To tell which suffix an entry belongs to, look at the **trailing end of the DN**, not just the first component:

| DN | Belongs to suffix `dc=example,dc=org`? | Explanation |
|---|---|---|
| `dc=example,dc=org` | Yes | The root entry itself |
| `ou=people,dc=example,dc=org` | Yes | Located under the root |
| `uid=u1001,ou=people,dc=example,dc=org` | Yes | Has a matching DN suffix at RDN boundaries |
| `dc=another,dc=org` | No | Different name tree |
| `dc=notexample,dc=org` | No | Not the same `dc=example` RDN |

Determining whether an entry is "under" a suffix must compare **DN components according to LDAP syntax**, not simply call `String.endsWith(...)`. DNs have escaping, multiple string representations, and specific normalization rules; use `javax.naming.ldap.LdapName`/`Name` objects when manipulating DNs in Java.

### Are naming context and suffix always synonymous?

In an introductory lesson, you can think of **suffix as the configured root DN name** and **NC as the corresponding directory scope**, which is why the two terms often appear side by side. However, terminology depends on the product:

- **OpenLDAP** often refers to `olcSuffix` or database suffix.
- **389 Directory Server** uses the term suffix tied to a backend/database.
- **Active Directory Domain Services (AD DS)** commonly uses the term **naming context/partition** (domain, configuration, schema, application) rather than describing the whole system with a single suffix.

Thus, you should not mechanically apply one server's naming conventions to another LDAP product. When working with Spring Data LDAP, the most direct things to verify are **which NCs the server serves, what each entry's DN is, and what base DN the client is using**.

## 4. How does a directory domain root differ from RootDSE?

The word "root" easily causes confusion because there are **at least three concepts**:

| Concept | Example | Role |
|---|---|---|
| Logical root of the DIT | Empty DN `""` | Starting point of the entire LDAP namespace |
| **RootDSE** | Special entry accessed at the empty DN | Advertises metadata and capabilities of the directory server |
| Naming context root / suffix | `dc=example,dc=org` | Data root of a specific domain/partition |

**RootDSE is not the `dc=example,dc=org` entry**. RootDSE is a special object at the empty DN that typically reports which naming contexts the server advertises. It is not an OU, not a user, and not an application-created domain schema root.

Distinguish these two operations clearly:

```text
Base DN = ""                         → read RootDSE (base-object scope)
Base DN = "dc=example,dc=org"        → read/search under that naming context
```

RootDSE does not necessarily list every piece of data a client is allowed to view; the output also depends on the product, target server, policies, and connection state. In some systems, RootDSE can be queried before authentication, though you should not rely on that across all directories.

## 5. Discovering naming contexts from RootDSE

Before configuring Spring Data LDAP for an unfamiliar directory, query the server for its advertised naming contexts and confirm them with the administration team.

Example using the `ldapsearch` CLI over LDAPS (host and account values are illustrative):

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=readonly,ou=service-accounts,dc=example,dc=org" -W \
  -b "" -s base "(objectClass=*)" \
  namingContexts supportedLDAPVersion supportedControl
```

Key parts:

- `-b ""`: sets an empty base DN to read RootDSE.
- `-s base`: reads only the entry at that exact DN rather than searching the tree.
- `namingContexts`: RootDSE attribute advertising the naming contexts provided by the server.
- `-H ldaps://...`: connects over TLS; requires configuring client trust for a valid CA certificate.

**Illustrative** output, which varies by product and configuration:

```ldif
dn:
namingContexts: dc=example,dc=org
namingContexts: o=partners
supportedLDAPVersion: 3
```

Some attributes may not appear if the server does not support them, does not advertise them, or restricts them by access policy. To confirm a suffix actually holds the data your application needs, run a **scoped search** under that suffix using the intended bind account.

### The Active Directory case

AD DS commonly advertises additional RootDSE attributes such as:

```text
defaultNamingContext
rootDomainNamingContext
configurationNamingContext
schemaNamingContext
```

For example, an AD domain `corp.example.com` might have:

```text
defaultNamingContext: DC=corp,DC=example,DC=com
configurationNamingContext: CN=Configuration,DC=corp,DC=example,DC=com
schemaNamingContext: CN=Schema,CN=Configuration,DC=corp,DC=example,DC=com
```

Those are **distinct NCs**, not arbitrary OUs inside the domain NC. AD can have multiple domain NCs in a forest, application NCs, and a **Global Catalog** service whose behavior and served attributes differ from a regular domain controller. When data in another domain is needed, verify the right DC/GC, base, and search scope; a subtree search in the current domain NC does not automatically traverse other domains' NCs.

**Note when using Spring LDAP:** if `LdapContextSource` already sets the base to `dc=example,dc=org`, calling `ldapTemplate.lookup("")` on that context usually refers to **the entry at the configured base**, not RootDSE. Use a client/context **without a base DN** when you want to access the true empty DN to retrieve RootDSE.

## 6. Comparing suffix, LDAP base, search base, and OU

In a Java application, these four values serve distinct purposes:

| Component | Defined by? | Example | Effect |
|---|---|---|---|
| Suffix / NC root | LDAP server config/service | `dc=example,dc=org` | Boundary of the data tree served by the server |
| LDAP context base | `LdapContextSource` client config | `dc=example,dc=org` | Default base for Spring LDAP operations |
| Search base | Individual query | `ou=people` (relative to context base) | Branch where a search starts |
| OU | Entry in the DIT | `ou=people,dc=example,dc=org` | A container entry type in the tree |

Both application configurations below are reasonable when used consistently:

**Configuration A: context base at the suffix**

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=readonly,ou=service-accounts,dc=example,dc=org
    password: "${LDAP_BIND_PASSWORD}"
```

In configuration A:

```text
Context base:             dc=example,dc=org
Search base passed in:    ou=people
Lookup DN passed in:      uid=u1001,ou=people
Full DN on the server:    uid=u1001,ou=people,dc=example,dc=org
```

**Configuration B: context base directly at the users branch**

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: ou=people,dc=example,dc=org
    username: cn=readonly,ou=service-accounts,dc=example,dc=org
    password: "${LDAP_BIND_PASSWORD}"
```

In configuration B, the relative DN to look up the same user is `uid=u1001`; searching directly under the base can use an empty search base. The `ou=groups` branch is no longer in the subtree of this context base, so if you also need to read groups, you must redesign the access scope or use an appropriate context/path.

**Common mistake:** the context already specifies `dc=example,dc=org`, yet every query passes full DNs ending with that same suffix, producing a duplicated suffix or wrong location. Conversely, passing only `uid=u1001` under configuration A is also wrong because `ou=people` is missing.

## 7. Querying the right tree with Spring Data LDAP and LdapTemplate

The following example uses `LdapTemplate` to search for a person by `uid` in the `people` OU. Assume the context base is configured as `dc=example,dc=org` as in configuration A.

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

record DirectoryUser(String uid, String commonName) {}

@Service
public class DirectoryUserReader {
    private final LdapTemplate ldapTemplate;

    public DirectoryUserReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryUser> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid is required");
        }

        LdapQuery ldapQuery = query()
            .base("ou=people")
            .where("uid").is(uid);

        AttributesMapper<DirectoryUser> mapper = attrs ->
            new DirectoryUser(
                (String) attrs.get("uid").get(),
                (String) attrs.get("cn").get());

        return ldapTemplate.search(ldapQuery, mapper);
    }
}
```

Explanation:

1. `base("ou=people")` selects the branch **relative to the context's base DN**.
2. `.where("uid").is(uid)` builds the LDAP filter; this escapes filter values instead of concatenating `"(uid=" + uid + ")"` from external input.
3. The result is a list because `uid` is not guaranteed to be unique across all subtrees or multiple suffixes. When business logic expects a single person, handle the **0, 1, and many** entry cases.
4. `attrs.get(...).get()` is a minimal reader assuming those attributes are present and strings. In a real application, handle optional attributes, binary types, multi-valued attributes, and ACLs.

If you already know the entry's **current DN**, there is no need to search by attribute:

```java
import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "u1001")
    .build();

AttributesMapper<String> nameMapper = attrs ->
    (String) attrs.get("cn").get();

String cn = ldapTemplate.lookup(relativeDn, nameMapper);
```

`LdapNameBuilder` constructs syntactically valid RDNs and escapes special characters in values. **LDAP DN escaping is different from LDAP filter escaping**. Having a current DN for an entry does not guarantee that DN will stay unchanged if the entry is renamed or moved to another OU.

### How do repositories and ODM use the base?

Spring Data LDAP maps entries to Java objects through **Object–Directory Mapping (ODM)**. Example:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String cn;

    public DirectoryPerson() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getCn() { return cn; }
    public void setCn(String cn) { this.cn = cn; }
}
```

`@Entry(base = "ou=people")` specifies the entry region in ODM mapping; `@Id` holds the DN as `javax.naming.Name`. When mapping `DirectoryPerson` with `LdapRepository<DirectoryPerson>`, keep **context base**, **annotation base**, and the DN used by mappers or repositories aligned. `@Entry` does not create a new NC and does not grant read permission outside the suffix served by the server.

When creating/updating/deleting an LDAP entry, the new DN must belong to a valid naming context, and the entry must satisfy the **schema**, `objectClass`, required attributes, and ACLs. Do not assume `repository.save()` can move an entry across two suffixes or handle DN changes automatically.

## 8. Same UID in different naming contexts

Suppose a directory has two suffixes:

```text
dc=example,dc=org
    └── ou=people
          └── uid=u1001

o=partners
    └── ou=people
          └── uid=u1001
```

The two DNs:

```text
uid=u1001,ou=people,dc=example,dc=org
uid=u1001,ou=people,o=partners
```

both have `uid=u1001`, yet they are **two distinct entries**. Therefore:

- Do not treat `uid` or `cn` as a globally unique key unless enforced system-wide.
- Do not configure a single `spring.ldap.base` and assume every tenant or unit resides beneath it.
- With multiple suffixes, design how to **select the directory/context** from trusted application metadata rather than letting clients pass arbitrary base DNs to access any branch.
- If you need to aggregate data from multiple NCs, collect results per authorized scope and handle identifier collisions and schema differences.

In Active Directory, each domain can have its own **domain naming context**. The Global Catalog can support searching across domains in the same forest with a partial set of attributes; do not assume a search in the current domain NC automatically covers the entire forest.

## 9. Suffix, search scope, and result boundaries

**Base DN** determines where searching starts; **scope** determines how deep below the base the search may go. In LDAP:

| Scope | Meaning | Example when base is `ou=people,dc=example,dc=org` |
|---|---|---|
| **BASE / OBJECT** | Only the entry at the base | Reads the `ou=people` entry itself |
| **ONELEVEL** | Direct child entries of the base | Finds `uid=u1001` directly under `ou=people` |
| **SUBTREE** | The base and all entries in its subtree | Also finds entries in child OUs under `ou=people` |

A search can return **0 results** because `ONELEVEL` was used while the entry resides in a child OU, the base was too narrow, the filter did not match, ACLs restricted visibility, or the server capped results. **0 results alone do not prove the entry does not exist anywhere in the directory.**

Expanding the scope to `SUBTREE` does not guarantee traversing into **other naming contexts**. Some servers return referrals when querying another partition; following referrals and switching connections must be explicitly designed and verified, including hostnames, TLS, bind permissions, and timeouts. Do not enable referral following indiscriminately just to "find the data."

Scoping searches properly also affects performance: an overly broad base, deep search scope, unindexed filter, or querying multiple suffixes can increase directory load. Measure latency, LDAP operation counts, and actual entries returned before tuning configuration.

## 10. Diagnosing misconfigured directory roots or suffixes

| Symptom | Cause to check | How to verify |
|---|---|---|
| Lookup throws `NameNotFoundException` | Wrong relative DN; base appended twice; entry moved to another OU | Compare full DN against context base and current location |
| Search returns an empty list | Base/scope too narrow, wrong filter, account lacks permission | Run a test query with the same bind account and explicit scope |
| Search fails with `No such object` / LDAP result code 32 | Base DN does not exist, is not served, or has the wrong name | Read RootDSE, check base entry and matching suffix |
| Can read users but not groups | Context base points only to `ou=people` | Check whether groups live in a sibling branch or another NC |
| Only finds users from one domain | Application uses one DC's domain NC | Check the target domain and DC/GC/referral architecture |
| Entries with the same UID are merged incorrectly | Using `uid` instead of a stable scoped identifier | Pair identifier with its source/NC and audit duplicate records |
| Reading RootDSE returns the entry at `dc=example,dc=org` | Querying empty DN on a context with a base configured | Create a baseless client/context to access RootDSE |
| Writing an entry fails with schema or permission error | Root DN is valid, but missing `objectClass`/MUST attributes or bind lacks ACL | Inspect actual schema, permissions, and exact LDAP operation |

### An effective troubleshooting sequence

1. **Confirm the endpoint:** verify the hostname, port, TLS, and directory server the application actually connects to.
2. **Read RootDSE properly:** inspect `namingContexts` and server-specific attributes such as `defaultNamingContext` on AD.
3. **Confirm the target NC:** match real business data with the suffix/partition rather than inferring mechanically from DNS names.
4. **Inspect the context base:** note `spring.ldap.base` and how `LdapContextSource` is created.
5. **Inspect DNs/search bases:** compare relative portions against the context base; use `LdapNameBuilder` for DNs and filter builders for user input.
6. **Classify errors:** not-found errors, bind errors, ACLs, TLS, referrals, timeouts, and schema errors each have distinct causes.
7. **Verify with the real application account:** admin credentials may succeed where a restricted service account fails.

Never log bind passwords, secret values, or entire sensitive entries solely to debug a DN.

## 11. Security and scalability when managing multiple suffixes

**Setting the right base is part of secure design**, but it does not replace access control:

- Use LDAPS or StartTLS with **server certificate validation**, store secrets outside source code, and set appropriate timeouts.
- A read-only bind account should only have read access to the required regions and attributes. Separate write permissions from lookup permissions when updates are not needed.
- Constrain tenant/directory selection via trusted configuration; never pass raw client-supplied DNs directly into `lookup` or `search` outside the intended scope.
- Use filter builders when searching by `uid`, `mail`, or `cn`, and DN builders when constructing RDNs. Prevent both LDAP injection and accidental tree misreads from broken string concatenation.
- Track which LDAP server actually serves each suffix, especially when replicas, proxies, referrals, or topology changes exist.
- Define how identity synchronization and correlation work when a user undergoes a **rename/move**: the DN may change while the business identifier remains the same.

If an organization routes customer tenants to multiple suffixes, maintain a **mapping table from organization identifier → authorized context/base** and test that tenant A cannot read tenant B. The application layer must also enforce end-user authorization, even if the LDAP bind account can read multiple branches.

## 12. Integration testing with a directory

Mocking `LdapTemplate` can test Java branching logic, yet it **cannot prove** that your naming context, suffix, base DN, schema, or access permissions are correct. Maintain a test directory with at least one suffix and corresponding OUs/entries.

| Test case | Setup | Expected outcome |
|---|---|---|
| RootDSE | Context without base, query empty DN | Receives the naming contexts advertised by the server |
| Read NC root | Lookup `dc=example,dc=org` on baseless context, or lookup empty DN with context base set to suffix | Receives the root entry if it exists and account has permission |
| Lookup with right relative DN | Context base `dc=example,dc=org`; DN `uid=u1001,ou=people` | Reads the expected user entry |
| Base appended twice to DN | Pass full DN into an API expecting a relative DN | Test catches the addressing error |
| Search by UID | Search base `ou=people`, filter `uid=u1001` | Returns the matching entries |
| Different scopes | Entry in a child OU under `ou=people` | Not visible under ONELEVEL; visible under SUBTREE |
| Two independent suffixes | Two entries with the same `uid` in different NCs | Does not conflate the two entries into one account |
| Missing permissions | Bind with an ACL-restricted read-only account | Does not misinterpret permission denial as non-existence |
| DN special characters | Test UID/CN containing schema-valid characters requiring escaping | DN builder reads correctly; filter builder does not widen search |
| Rename/move | Move entry to another OU in the test directory | Old DN stops working; new DN resolves |
| Change context base | Switch from suffix to `ou=people` | Relative DNs/search bases adjust and return the same expected entry |

Depending on your goals, you can use an embedded LDAP server or a test-environment LDAP server; AD-specific partition/referral/Global Catalog behavior must be tested against **AD or an environment faithfully emulating those AD features**. When logging or benchmarking, record bind/search counts, query latency, entry counts, and errors per server/NC tested.

## 13. Practice exercise

An application using Spring Data LDAP has this configuration:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
```

The directory advertises two naming contexts: `dc=example,dc=org` and `o=partners`. It contains:

```text
uid=u1001,ou=people,dc=example,dc=org
uid=u1001,ou=people,o=partners
uid=u2001,ou=contractors,dc=example,dc=org
```

Answer these questions:

1. Which naming context root does `spring.ldap.base` point to? Is it RootDSE?
2. What relative DN should be passed to `ldapTemplate.lookup` to read `u1001` under `ou=people` in suffix `dc=example,dc=org`?
3. With the current context base, can you assume `ldapTemplate.lookup` on `uid=u1001,ou=people,o=partners` will work simply by passing the full DN? Why or why not?
4. To find `u2001`, what search base relative to the context base should you choose? Why would searching only `ou=people` return empty?
5. When querying the server for the NCs it serves, which DN/base and scope should you use?
6. If LDAP entries share the same `uid` across multiple NCs, what must the application add to its identity rules to avoid confusing accounts?

**Self-check hints:** the context base is `dc=example,dc=org`, which is distinct from RootDSE. The relative DN of the first `u1001` is `uid=u1001,ou=people`; `u2001` resides in `ou=contractors`. For `o=partners`, you need a matching context/endpoint and permissions for that NC; do not arbitrarily pass a full DN to a context already anchored to a different suffix. Reading RootDSE uses an empty DN and BASE scope on a connection without an imposed context base. Identity rules must include the source/NC alongside a business-stable key.

## 14. Takeaways

- A **naming context** describes a subtree/partition managed by a directory; a **suffix** is typically the root DN configured for that region, though exact terminology varies across LDAP products.
- A **naming context root** such as `dc=example,dc=org` is distinct from **RootDSE** at the empty DN. RootDSE exposes administrative attributes and can show which NCs the server serves.
- **LDAP context base** and **search base** are client choices. They must align with the naming context and the actual location of entries; an **OU** is simply a container entry inside the tree.
- In Spring Data LDAP, `LdapTemplate`, `LdapRepository`, and ODM do not eliminate the significance of DNs, `objectClass`, or schemas. A DN can change when an entry is renamed or moved.
- When searching, use proper LDAP filter builders and DN builders, protect connections with TLS, grant least privilege, and run integration tests directly against a directory to catch base/suffix/ACL issues.

**Conclusion:** identifying the naming context and suffix accurately lets you choose the right lookup root, design safe access boundaries, and explain why an LDAP entry can exist on the server yet fail to appear in your application's Spring Data LDAP results.
