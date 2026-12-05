# Active Directory: Domains, Organizational Units, and Naming Contexts

In **Spring Data LDAP**, Java applications typically use `LdapRepository` or `LdapTemplate` to read and write entries in an LDAP tree. When the backing directory is **Microsoft Active Directory Domain Services (AD DS)**, three concepts are easily confused: **domain**, **organizational unit (OU)**, and **naming context (NC)**. They are related, yet have distinct meanings: a domain is AD's administrative identity boundary, an OU is a container type within a domain, and a naming context is a directory partition stored and replicated according to a defined scope.

Understanding these three concepts correctly helps you determine the **base DN**, select the **search scope**, identify which domain an entry belongs to, distinguish AD schemas from other LDAP directories, and troubleshoot cases where an LDAP search fails to find a user even though the account exists. This lesson is part of the **Server Differences** chapter and focuses on key design decisions when Spring Data LDAP accesses AD, including DNs, `objectClass`, repositories, `LdapTemplate`, connection security, and testing.

## 1. Starting from an Active Directory Tree

Suppose an organization has an AD domain with the DNS name **`corp.example.com`**. Some entries are arranged as follows:

```text
DC=corp,DC=example,DC=com              ← domain naming context (domain NC)
├── OU=Engineering                     ← organizational unit
│   ├── CN=An Nguyen                   ← user
│   └── CN=Developers                  ← group
├── OU=Operations
│   └── CN=Lan Tran                    ← user
└── CN=Users                           ← default container, not an OU
    └── CN=Guest                       ← an example account
```

For example, An Nguyen's full DN is:

```text
CN=An Nguyen,OU=Engineering,DC=corp,DC=example,DC=com
```

Reading the DN from left to right:

- **`CN=An Nguyen`** is the **Relative Distinguished Name (RDN)** of the user entry within its parent container.
- **`OU=Engineering`** is the OU containing that entry.
- **`DC=corp,DC=example,DC=com`** is the root DN of the **domain naming context** corresponding to the DNS domain `corp.example.com`.

Each entry has its own DN and other attributes defined by the AD schema, such as `objectClass`, `cn`, `distinguishedName`, `sAMAccountName`, `userPrincipalName`, `objectGUID`, and `memberOf` where applicable. **A DN is an address in the tree, not an immutable business identifier:** if the RDN is renamed or the entry is moved to another OU, the DN changes.

## 2. What Is a Domain in Active Directory?

In **AD DS**, a **domain** is an organizational boundary for objects such as users, groups, and computers, along with security policies and administrative rules. A domain has a DNS name, such as `corp.example.com`, and is typically served by multiple **domain controllers (DCs)**.

| Aspect | Meaning |
|---|---|
| DNS domain name | For example `corp.example.com`; used for service location and namespace organization |
| Domain root DN | Typically `DC=corp,DC=example,DC=com` |
| Domain controller | AD DS server handling authentication, LDAP, and role-based data replication |
| Domain naming context | Partition containing the objects belonging to the domain |
| OUs inside the domain | Sub-branches used to organize objects, delegate administration, and apply policies |
| Forest | A collection of one or more AD domains sharing a forest-wide configuration and schema |

**A domain is not an OU.** If there is a child domain `branch.corp.example.com`, it has its own domain NC:

```text
DC=branch,DC=corp,DC=example,DC=com
```

This is **a separate domain** inside the forest, not `OU=branch,DC=corp,DC=example,DC=com`. Hierarchical DNS naming does not mean child domain entries will automatically appear in a subtree search rooted at the parent domain's NC.

Each domain has DCs serving that domain; a forest can contain multiple domains. Which requests a DC can satisfy depends on the naming contexts it hosts, whether it has the Global Catalog role, and access policies. Connecting to a DC for `corp.example.com` and searching under `DC=corp,DC=example,DC=com` **does not guarantee** automatically finding users in other domains within the forest.

## 3. What Is an Organizational Unit (OU)?

An **OU** is an AD object/container type used to **organize entries within a domain**, typically by department, region, or administrative purpose. For example:

```text
OU=Engineering,DC=corp,DC=example,DC=com
OU=Backend,OU=Engineering,DC=corp,DC=example,DC=com
```

An OU can contain users, groups, computers, and nested OUs depending on the directory structure. OUs allow applying **Group Policy** and delegating branch-level administration. However, an OU **is not a security group**: placing a user in `OU=Engineering` does not automatically make the account a member of the `CN=Developers` group.

### How Do OUs and `CN=...` Containers Differ?

AD has several container types. Specifically:

```text
OU=Engineering,DC=corp,DC=example,DC=com
CN=Users,DC=corp,DC=example,DC=com
CN=Computers,DC=corp,DC=example,DC=com
```

`CN=Users` and `CN=Computers` are **default containers** in many AD domains—they are not OUs just because they hold users or computers. You cannot replace `CN=Users` with `OU=Users` when writing a DN and expect the same result.

| Characteristic | OU | Standard Container |
|---|---|---|
| Common RDN | `OU=Engineering` | `CN=Users` |
| Role | Organization, administrative delegation, GPO linking | Holds objects according to the container's purpose |
| Can contain users/groups | Yes, depending on organization and schema | Yes, depending on container type |
| Can be treated as a permission group? | No | No |
| Searching in LDAP | Use the exact DN as search base | Use the exact DN as search base |

**Practical impact:** an application that only searches inside `OU=Employees` will miss users located in `CN=Users`, even though both belong to the same domain. When a user moves to a different OU, a lookup using the old DN will also fail to reach the entry. Choose search bases based on the actual AD structure rather than assuming every user lives under a standard OU.

## 4. What Is a Naming Context (NC)?

A **naming context** is a **directory partition** with a defined root DN, stored and served by directory servers according to a replication scope. In AD DS, the key NCs include:

| Naming Context | Example DN When Forest Root Is `corp.example.com` | Main Contents | Typical Scope |
|---|---|---|---|
| **Domain NC** | `DC=corp,DC=example,DC=com` | Users, groups, computers, OUs, and domain data | DCs belonging to that domain |
| **Configuration NC** | `CN=Configuration,DC=corp,DC=example,DC=com` | Forest configuration, sites, services, topology | DCs across the forest |
| **Schema NC** | `CN=Schema,CN=Configuration,DC=corp,DC=example,DC=com` | Class, attribute, and AD schema definitions | DCs across the forest |
| **Application NC** | E.g., `DC=DomainDnsZones,DC=corp,DC=example,DC=com` | Application data such as certain AD-integrated DNS partitions | Depends on partition and replication scope |

A forest has **one shared configuration NC and one shared schema NC**, whereas **each domain has its own domain NC**. An Application NC is not necessarily present on every DC; it is replicated according to the partition's configuration.

Diagram distinguishing the NCs in a forest:

```text
Forest: corp.example.com
├── Domain NC: DC=corp,DC=example,DC=com
│   └── OU=Engineering → CN=An Nguyen
├── Other Domain NC: DC=branch,DC=corp,DC=example,DC=com
│   └── OU=Employees → CN=Minh Le
├── Configuration NC: CN=Configuration,DC=corp,DC=example,DC=com
├── Schema NC: CN=Schema,CN=Configuration,DC=corp,DC=example,DC=com
└── Application NC: e.g., DC=DomainDnsZones,DC=corp,DC=example,DC=com
```

This diagram is a **logical partition breakdown**—it does not imply that all NCs are simply sub-branches searchable via one subtree search from the domain NC. Even when DNs share a common suffix, they may be **separate partitions**.

### How Does an NC Differ from an LDAP Base?

- An **NC** is a server-managed data partition; it exists on the directory side.
- A **Base DN** in `LdapContextSource` or a search is the starting point the application chooses to locate entries.
- A **Search base** can point to an OU smaller than the domain NC, such as `OU=Engineering,DC=corp,DC=example,DC=com`.
- A Base DN does not create a new partition and does not let an application query arbitrarily across all NCs.

Therefore, you need to know **which NCs the connected DC serves** before selecting an appropriate base.

## 5. Using RootDSE to Discover Naming Contexts

LDAP provides a special entry called **RootDSE** at the empty DN (`""`). With AD DS, RootDSE typically exposes the metadata needed to determine the directory scope served by a DC.

| RootDSE Attribute | Meaning in AD DS |
|---|---|
| `defaultNamingContext` | Default Domain NC of the connected DC; usually the starting point for that domain's users/groups |
| `rootDomainNamingContext` | Domain NC of the forest root domain |
| `configurationNamingContext` | Root DN of the configuration NC |
| `schemaNamingContext` | Root DN of the schema NC |
| `namingContexts` | Naming contexts published/served by the server |
| `supportedCapabilities` and `supportedControl` | Server capabilities and LDAP controls advertised by the server |

Example querying RootDSE using `ldapsearch` from a machine with access to the DC (assuming a service account using simple bind over TLS):

```bash
ldapsearch -LLL -x \
  -H ldaps://dc01.corp.example.com:636 \
  -D 'svc-reader@corp.example.com' -W \
  -b '' -s base \
  defaultNamingContext rootDomainNamingContext \
  configurationNamingContext schemaNamingContext namingContexts
```

An illustrative portion of the output might look like:

```ldif
dn:
defaultNamingContext: DC=corp,DC=example,DC=com
rootDomainNamingContext: DC=corp,DC=example,DC=com
configurationNamingContext: CN=Configuration,DC=corp,DC=example,DC=com
schemaNamingContext: CN=Schema,CN=Configuration,DC=corp,DC=example,DC=com
namingContexts: DC=corp,DC=example,DC=com
namingContexts: CN=Configuration,DC=corp,DC=example,DC=com
namingContexts: CN=Schema,CN=Configuration,DC=corp,DC=example,DC=com
```

This is an **illustrative example**, not mandatory output for every DC. Certain values vary by domain, forest, and hosted partitions; some attributes must be explicitly requested when reading RootDSE.

**Important warning when using Spring LDAP:** if `LdapContextSource` is configured with a base of `DC=corp,DC=example,DC=com`, then `LdapTemplate.lookup("")` usually points to **the entry at that base**, rather than automatically falling back to **the server's RootDSE**. To read RootDSE, use a separate `ContextSource` **with no base DN configured** or a direct connection API that supports querying RootDSE. Do not call `lookup("")` on a context with a base and treat the result as RootDSE.

RootDSE can vary by **target DC**. If an application uses DNS or a load balancer that routes to different DCs, record which DC the connection actually reached when inspecting `defaultNamingContext` and available partitions.

## 6. Domain NC and Search Base in Spring Data LDAP

Suppose the application only needs to find users in the `corp.example.com` domain, and the LDAP endpoint is a DC serving that domain. An illustrative Spring Boot configuration:

```yaml
spring:
  ldap:
    urls: ldaps://dc01.corp.example.com:636
    base: DC=corp,DC=example,DC=com
    username: svc-reader@corp.example.com
    password: ${LDAP_BIND_PASSWORD}
```

With this configuration, **DNs passed to `LdapTemplate` APIs are normally relative to `spring.ldap.base`**:

| Entry or Branch to Access | DN Relative to Base |
|---|---|
| Engineering OU | `OU=Engineering` |
| User An Nguyen in Engineering OU | `CN=An Nguyen,OU=Engineering` |
| Developers group in Engineering OU | `CN=Developers,OU=Engineering` |
| Default Users container | `CN=Users` |

Do not pass the full DN `CN=An Nguyen,OU=Engineering,DC=corp,DC=example,DC=com` into a context that already has the same base suffix when the API expects a relative DN: you may end up duplicating the suffix and getting not-found errors.

### Example Querying AD with `LdapTemplate`

Suppose the application needs to find actual user accounts under `OU=Engineering` by `sAMAccountName`. Use `LdapQueryBuilder` to construct a safe LDAP filter:

```java
import java.util.List;
import javax.naming.Name;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class ActiveDirectoryReader {
    private final LdapTemplate ldapTemplate;

    public ActiveDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNamesByAccountName(String accountName) {
        LdapQuery ldapQuery = query()
                .base("OU=Engineering")
                .where("objectCategory").is("person")
                .and("objectClass").is("user")
                .and("sAMAccountName").is(accountName);

        AttributesMapper<String> mapper = attributes ->
                (String) attributes.get("cn").get();

        return ldapTemplate.search(ldapQuery, mapper);
    }

    public String lookupNameAtKnownDn(String cn) {
        Name dn = LdapNameBuilder.newInstance("OU=Engineering")
                .add("CN", cn)
                .build();

        AttributesMapper<String> mapper = attributes ->
                (String) attributes.get("cn").get();

        return ldapTemplate.lookup(dn, mapper);
    }
}
```

Explanation:

1. `base("OU=Engineering")` selects the branch relative to the configured domain NC. By default, the query does not expand to OUs in other domains.
2. `(objectCategory=person)` combined with `(objectClass=user)` is a common AD filter pattern to select users while avoiding certain other object types that share an object class inheritance relationship with `user` (such as computers).
3. `sAMAccountName` is the account attribute by AD convention; do not assume AD has `uid` or that users always use `UID=...` as their RDN like in some other LDAP directories.
4. `LdapNameBuilder` escapes RDN values properly, which matters when `CN` contains commas or special characters. **LDAP DN escaping and LDAP filter escaping are two different rule sets.**
5. `lookup` requires **knowing the exact current CN and OU**; if only the login name is known, `search` by attribute is usually more appropriate. A search can return 0, 1, or multiple entries; verify uniqueness according to your business scope.

The code snippet assumes the base, OU, bind account permissions, and data are properly prepared in a test AD environment. For attributes that may be absent, check `attributes.get(...)` before reading the value. Search scope, requested attributes, size/time limits, and DC selection also affect results and performance.

## 7. Mapping AD Entries with ODM and Repositories

Spring Data LDAP supports the repository model built on Spring LDAP's **Object–Directory Mapping (ODM)**. For AD, you must map **actual AD attribute names** rather than carrying over assumptions from another LDAP server.

```java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "OU=Engineering",
    objectClasses = {"top", "person", "organizationalPerson", "user"}
)
public class AdPerson {

    @Id
    private Name dn;

    @Attribute(name = "sAMAccountName")
    private String accountName;

    @Attribute(name = "userPrincipalName")
    private String principalName;

    @Attribute(name = "cn")
    private String commonName;

    public AdPerson() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getAccountName() { return accountName; }
    public void setAccountName(String accountName) {
        this.accountName = accountName;
    }
    public String getPrincipalName() { return principalName; }
    public void setPrincipalName(String principalName) {
        this.principalName = principalName;
    }
    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }
}
```

The `AdPerson` class illustrates mapping to **read** AD entries inside a specific OU. `@Id` represents the DN as a `javax.naming.Name`, not a numeric primary key. `@Entry` lists the expected object classes, but **the AD schema and ACL permissions** still govern which entries can be read or written. Do not treat `userPrincipalName` and `sAMAccountName` as immutable keys or assume they share the same format as a DN.

If using `LdapRepository<AdPerson>`, inherited query operations and derived query methods still respect the **domain NC**, **base**, **OU**, context configuration, and search criteria. Moving an object to another OU changes its DN, affecting `findById` or stored references. Writing AD accounts is not just a single `save()` call: creating an account, setting passwords, enabling status, and setting permissions must follow AD's specific rules and workflows. Test against a writable directory before applying actual CRUD operations.

## 8. AD Identity Attributes: Avoid Inferring Identity from Names and DNs

An AD user might have:

```ldif
dn: CN=An Nguyen,OU=Engineering,DC=corp,DC=example,DC=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: user
cn: An Nguyen
sAMAccountName: an.nguyen
userPrincipalName: an.nguyen@corp.example.com
displayName: An Nguyen
mail: an.nguyen@example.com
```

This LDIF only illustrates commonly readable attributes; an AD entry also has many other attributes (including server-managed attributes), and this example should not be used as a complete record to create AD users directly.

| Attribute | Meaning and Notes |
|---|---|
| `distinguishedName` | Current DN of the entry; changes on rename/move |
| `cn` | Common name of the object; often used as the user RDN, though not guaranteed to be the login name |
| `sAMAccountName` | SAM-style login name, typically managed within the domain; can be changed |
| `userPrincipalName` | Principal name in `user@suffix` format; the UPN suffix can differ from the DNS domain and can be changed |
| `objectGUID` | Binary identifier assigned by AD, typically stable across the entry's lifetime; requires proper GUID decoding |
| `objectSid` | Security identifier (SID); has its own lifecycle/migration semantics, do not treat as a DN |
| `memberOf` | List of direct group memberships in many cases; insufficient alone to determine all effective groups |

For example, if a user moves from `OU=Engineering` to `OU=Operations`, or `cn` changes due to a display name update, the old DN no longer points to the entry. When synchronizing identities, choose a linking key based on business contracts or an appropriate directory ID; understand the lifecycle of `objectGUID`, cross-domain/forest migrations, and actual identity reconciliation.

`memberOf` does not reflect **nested groups** or the **primary group** by default; authorization models on AD must evaluate group membership resolution mechanisms separately. Do not use an `OU` as a security group.

## 9. Multi-Domain Queries: Referrals, Global Catalog, and Limits

When multiple domains exist in the same forest, an application may need to find accounts across a broader scope than a single domain NC. There are three common architectural approaches:

1. **Connect to a DC of the right domain** and search within that domain NC: suitable when the owning domain of the entry is already known.
2. **Query the Global Catalog (GC)** when cross-domain identity lookup within the forest is needed: the GC stores a partial set of attributes for objects from different domains; typically accessed on port **3268 (LDAP)** or **3269 (LDAP over TLS)**, depending on configuration.
3. **Follow referrals or explicitly route to another domain's DC** when operations or queries require a domain NC outside the region served by the current DC.

### Global Catalog Does Not Contain Full Data for Every Domain

The GC provides a **partial attribute set** for replicas of objects belonging to other domains. Consequently, searching through the GC can locate an entry yet **not return every attribute** you would receive when querying a DC of the owning domain. Operations needing domain-specific data or entry writes should target an appropriate DC and partition with corresponding ACLs.

Do not assume `DC=corp,DC=example,DC=com` acts as a search base that automatically encompasses `DC=branch,DC=corp,DC=example,DC=com` when connecting to a regular DC. When using the GC, verify **which search bases and scopes the GC endpoint supports**, as well as which attributes are actually returned in results.

### Referrals and Multiple Connections

LDAP referrals can direct the client to another directory server. How JNDI/Spring LDAP handles referrals, credentials, TLS, and timeouts affects both security and performance. Do not enable referral following indiscriminately: verify the target hostname, certificate, bind identity, and corresponding access level. Referrals can also cause a single business operation to open more connections or issue more queries than expected.

## 10. Security When Spring Data LDAP Accesses AD

Knowing a DN and being able to find an entry **does not mean** the application is permitted to read or modify every attribute. AD enforces ACLs and dedicated security mechanisms on objects and attributes. When integrating:

- Use **LDAPS or StartTLS** according to infrastructure policy; DC certificates must be properly validated. An unprotected LDAP endpoint is unsuitable for transmitting sensitive data or simple bind credentials over the network.
- Use a service account with **least privilege** for lookup needs; a read-only account does not need domain administrator privileges. If account creation/modification is required, separate a dedicated provisioning flow with explicit permissions and auditing.
- Avoid placing bind passwords in source code or logs. In real applications, read secrets from a configuration system or secret store and protect access to them.
- Scope queries by OU or domain whenever possible, use `LdapQueryBuilder` for input-driven filters and `LdapNameBuilder` for DNs, preventing LDAP injection or access outside allowed branches.
- Do not equate **OU hierarchy** with **security authorization**. Being able to read an entry under a given OU does not prove the API end user is authorized to view sensitive data on that entry.
- Handle **authentication**, **authorization**, **not found**, **referral**, **timeout**, and **TLS** errors separately; do not collapse every error into "account does not exist."

In particular, changing user status, passwords, groups, or AD-specific attributes such as `userAccountControl` follows strict rules. Do not implement generic CRUD across all attributes without checking schema, administrative rights, and AD operational policies.

## 11. Testing Domains, OUs, and Naming Contexts

Test against a **test AD instance** or an equivalent directory environment suited to your requirements, because generic LDAP servers cannot fully emulate all AD-specific behaviors. A helpful test matrix:

| Scenario | Setup | Expectation |
|---|---|---|
| Read RootDSE | Connect to DC with a context without a base | Retrieve accurate `defaultNamingContext`, `namingContexts`, and server-advertised NCs |
| Read user under OU | Base is domain NC, query `OU=Engineering` | Users whose DNs belong to this branch are visible |
| User in `CN=Users` | Query only inside `OU=Engineering` | Does not appear automatically; must pick an appropriate base |
| Move OU | Rename/move entry between OUs in test | Old DN lookup fails; new DN is accessible if permitted |
| Confusing child domain and OU | Domain `branch.corp.example.com` | Do not treat the child domain as an OU inside the parent domain |
| Query via GC | Search on the configured GC endpoint | Observe cross-domain scope and the subset of provided attributes |
| AD attributes | User has `sAMAccountName`, `userPrincipalName`, `objectGUID` | Mapper handles text/binary types properly without confusing IDs |
| LDAP authorization | Read-only service account | Cannot read ACL-blocked attributes/branches; write operations rejected |
| Special characters | `CN` contains comma/escapable characters | DN builder produces valid RDN; filter builder remains safe |
| Network and TLS errors | DC unavailable or invalid certificate | Errors are properly categorized; security level is never silently downgraded |

During testing, record the **connected DC**, **forest/domain**, **port**, **base DN**, **search scope**, **objectClass/filter**, entry count, and returned attributes. Collecting application and directory logs/metrics helps distinguish DN-location errors from permission or performance issues.

## 12. Scenario Exercise

An organization has a forest root `corp.example.com`, a child domain `branch.corp.example.com`, and the following entries:

```text
CN=An Nguyen,OU=Engineering,DC=corp,DC=example,DC=com
CN=Binh Le,CN=Users,DC=corp,DC=example,DC=com
CN=Minh Tran,OU=Engineering,DC=branch,DC=corp,DC=example,DC=com
```

A Spring Boot application is configured with:

```yaml
spring:
  ldap:
    urls: ldaps://dc01.corp.example.com:636
    base: DC=corp,DC=example,DC=com
```

Try answering for yourself:

1. Which is the **domain NC** of `corp.example.com`? Is the child domain's DN an OU?
2. When `LdapTemplate.search` uses `base("OU=Engineering")`, is the application guaranteed to find both An and Minh? Why or why not?
3. What are the **relative** DNs to look up An and Binh? Why would using `OU=Users` for Binh fail?
4. If you only know `sAMAccountName`, should you choose **lookup** by DN or **search** by filter?
5. When searching for accounts across multiple domains, what advantage does GC provide and what attribute limitation must be verified?
6. Why is calling `ldapTemplate.lookup("")` on a context configured with a domain base not a reliable way to read RootDSE?

**Reference hints:** the primary domain NC is `DC=corp,DC=example,DC=com`. An's relative DN is `CN=An Nguyen,OU=Engineering`; Binh's relative DN is `CN=Binh Le,CN=Users`. The child domain has its own NC, so searching on a standard DC/domain base does not guarantee returning Minh. When you know a login name but are unsure of the CN/OU, use a search with a safe filter. The GC can support cross-domain lookups but has limitations regarding replicated attributes.

## 13. Takeaways When Using Spring Data LDAP with Active Directory

- A **Domain** is AD's administrative/identity boundary; the DNS domain `corp.example.com` typically corresponds to the domain NC `DC=corp,DC=example,DC=com`.
- An **OU** is an administrative branch within a domain with RDN `OU=...`. It is neither a domain nor a security group; `CN=Users` is a container, not an OU.
- A **Naming context** is a directory partition. The Domain NC holds a domain's users/groups/OUs; the configuration/schema NCs are shared across the forest, alongside optional application NCs.
- Read **RootDSE from the actual connected DC** to identify NCs and server capabilities; be careful not to confuse an empty DN on a base-configured context with RootDSE.
- In **`LdapTemplate`/`LdapRepository`**, choose the right base DN, OU, scope, and filter. AD attributes like `sAMAccountName`, `userPrincipalName`, and `objectGUID` carry different semantics than `uid`/DNs in other LDAP directories.
- When cross-domain access is needed, evaluate the **Global Catalog**, referral behavior, and attribute/write limitations. Use TLS, least privilege, and integration testing against AD.

Accurately identifying domains, organizational units, and naming contexts provides the foundation for mapping hierarchical LDAP entries to Java objects cleanly, querying safely, and avoiding hard-to-diagnose "not found" errors when running Spring Data LDAP against Active Directory.
