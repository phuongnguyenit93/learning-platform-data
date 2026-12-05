# Distinguishing LDAP URL from Search Base

In the **Connections** chapter of **SPRING_DATA_LDAP**, learners need to separate two questions that are often conflated:

1. **Which LDAP server does the application connect to, and how?** This is the primary role of the **LDAP URL/endpoint**, such as `ldaps://directory.example.org:636`.
2. **From which entry in the directory tree does the application search?** This is the role of the **search base DN**, such as `ou=people,dc=example,dc=org`.

A valid URL may connect successfully, yet a query still sees no data because the wrong base or search scope was chosen. Conversely, a correct base DN cannot help connect if the hostname, port, TLS, or credentials are wrong. Distinguishing these two concepts is fundamental to using Spring Data LDAP repositories, `LdapTemplate`, `@Entry` mapping, and hierarchical entry handling without confusing network configuration with data location.

> **Key idea:** The URL answers **"where to connect?"**; the search base answers **"which branch to start searching from?"**; the search scope answers **"how deep to search?"**.

## 1. LDAP Is an Entry Tree, Not a Flat List

LDAP stores **entries** in a Directory Information Tree (DIT). Each entry has a **Distinguished Name (DN)** to identify its position in the tree, attributes such as `uid`, `cn`, `mail`, and `objectClass` values that define its schema.

Sample directory example:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   ├── uid=mai
│   └── ou=engineering
│       └── uid=binh
└── ou=groups
    └── cn=developers
```

Full names of some entries:

- User An: `uid=an,ou=people,dc=example,dc=org`.
- User Binh: `uid=binh,ou=engineering,ou=people,dc=example,dc=org`.
- Developers group: `cn=developers,ou=groups,dc=example,dc=org`.

In a DN, each component is a **Relative Distinguished Name (RDN)**; for example, `uid=an` is the RDN of entry An. A DN progresses from the entry up through its parent levels. The string `dc=example,dc=org` is the root portion in this **example tree** and does not necessarily match the server's hostname.

An LDAP server can serve multiple naming contexts/suffixes, and a single naming context can be served by multiple servers. Therefore, **you cannot deduce the search base simply by taking the domain name from the LDAP URL and turning dots into `dc=...`**.

## 2. LDAP URL: Specifying the Endpoint and How to Establish the Connection

In typical client configuration, an LDAP URL mainly specifies:

- **Scheme:** `ldap://` or `ldaps://`.
- **Host:** server/service address, e.g., `directory.example.org`.
- **Port:** TCP port, usually **389** for LDAP/StartTLS or **636** for LDAPS; a server may still use a different port.

Examples:

```text
ldap://directory.example.org:389
ldaps://directory.example.org:636
ldap://ldap.internal.example.org:1389
```

| Component | Example | Meaning |
| --- | --- | --- |
| Scheme | `ldap://` | Initial LDAP connection; TLS is only present if the client actively uses StartTLS or another appropriate protection mechanism |
| Scheme | `ldaps://` | TLS handshake immediately upon connection before sending LDAP messages |
| Host | `directory.example.org` | DNS/IP of the LDAP endpoint, which may be a load balancer address |
| Port | `389`, `636` | Service port, not a directory level or search scope |
| Bind Credentials | Separately configured DN and password | Identity used by the application to access LDAP; **not the search base** |

**StartTLS** can still begin with `ldap://directory.example.org:389`, after which the client sends a StartTLS extended operation to upgrade the same connection to TLS. Thus `ldap://` does not mean "always unencrypted"; protection depends on the connection strategy and whether the upgrade succeeds. For a simple Bind carrying a password, TLS must be completed and verified before sending credentials.

Do not put passwords or secrets in the URL; store credentials in secure configuration/a secret manager. Using `ldaps://` also does not verify entry access permissions by itself: TLS, Bind, and ACLs are separate mechanisms.

## 3. Search Base DN: Choosing the Starting Branch for a Query

The **Search base** is the DN of the entry used as the starting point for an LDAP Search operation. The search base can be the root of a naming context, a specific OU, or even the DN of a user entry.

With the example tree:

| Search base DN | Subtree search area | Scenario |
| --- | --- | --- |
| `dc=example,dc=org` | Both people and groups branches, including child levels | Broad query within a naming context |
| `ou=people,dc=example,dc=org` | Users directly under people and child OUs | Searching for users |
| `ou=engineering,ou=people,dc=example,dc=org` | Only engineering and its child entries | Searching for accounts in a department |
| `ou=groups,dc=example,dc=org` | Groups branch | Searching for LDAP groups |
| `uid=an,ou=people,dc=example,dc=org` | Entry An when scope is base/object | Reading a single specific entry |

**Base DN is not a filter expression.** To find "the person with `uid=an`", you usually also need an **LDAP filter** such as `(uid=an)`. With the same filter but a different base, the result set can differ because the search only examines the chosen scope.

**Base DN is also not the Bind account.** An account `uid=service-reader,ou=services,dc=example,dc=org` can be authorized to search under `ou=people,dc=example,dc=org`. The DN used for authentication and the DN used as the search base do not need to be the same.

## 4. Search Scope: Base, One-Level, and Subtree

The search base defines the **starting point**; the **scope** defines the traversal depth in the LDAP tree.

Suppose the base is `ou=people,dc=example,dc=org`:

| Scope | Name in tools/libraries | Entries that can be considered |
| --- | --- | --- |
| **Base/Object** | `ldapsearch -s base`; `SearchScope.OBJECT` | Only the `ou=people` entry itself |
| **One level** | `ldapsearch -s one`; `SearchScope.ONELEVEL` | **Direct** child entries: `uid=an`, `uid=mai`, `ou=engineering` |
| **Subtree** | `ldapsearch -s sub`; `SearchScope.SUBTREE` | The base entry and all descendants: including `uid=binh` nested inside `ou=engineering` |

Only entries that are **both within the scope and match the filter** appear in the results. For example:

- Base `ou=people,dc=example,dc=org`, scope `ONELEVEL`, filter `(uid=binh)` → **does not find** Binh because the entry is one level deeper.
- Same base and filter, scope `SUBTREE` → **can find** Binh if ACLs allow and the server has the corresponding entry.
- Base `ou=groups,dc=example,dc=org`, scope `SUBTREE`, filter `(uid=an)` → **does not find** An even though the server connection is correct.

```mermaid
flowchart TD
    A["Search base:\nou=people,dc=example,dc=org"]
    A --> B["uid=an"]
    A --> C["uid=mai"]
    A --> D["ou=engineering"]
    D --> E["uid=binh"]
    A -. "OBJECT: the base itself" .-> A
    A -. "ONELEVEL: direct child" .-> B
    A -. "ONELEVEL: direct child" .-> C
    A -. "ONELEVEL: direct child" .-> D
    D -. "SUBTREE: goes deeper" .-> E
```

In this example, using the filter `(objectClass=inetOrgPerson)` further restricts the result set to entries with the matching objectClass. **Scope and filter are two different dimensions**: scope limits location, while filter limits entry characteristics.

## 5. Important Note: A Full LDAP URL Can Also Contain a DN

In Spring Boot configuration, we often call `ldap://host:port` the "LDAP URL". However, according to the LDAP URL syntax used to represent queries (RFC 4516), a full URL can contain **a DN, attribute list, scope, filter, and extensions**:

```text
ldap[s]://host:port/dn?attributes?scope?filter?extensions
```

Illustrative example:

```text
ldap://directory.example.org:389/ou=people,dc=example,dc=org?cn,mail?sub?(uid=an)
```

Reading the parts of this URL:

| Component | Value | Meaning |
| --- | --- | --- |
| Scheme/host/port | `ldap://directory.example.org:389` | LDAP endpoint |
| Path segment `/dn` | `ou=people,dc=example,dc=org` | **Search base** represented directly in the full LDAP URL |
| Attributes | `cn,mail` | Attributes to retrieve |
| Scope | `sub` | Subtree search |
| Filter | `(uid=an)` | Entry matching condition |

The `?` characters act as component delimiters in LDAP URL syntax; data must be **percent-encoded** according to URL rules as needed, while values placed into an LDAP filter must follow filter escaping rules (RFC 4515). Never concatenate URLs/filters directly from user strings.

This leads to a subtle distinction:

- **A protocol-level LDAP URL** can carry the search base directly inside the DN part of the URL.
- **The `spring.ldap.urls` property used to declare the endpoint in Spring Boot configuration** is usually set to only scheme, host, and port; **`spring.ldap.base` is configured separately**.
- **The search base of a specific search operation** can further select an OU relative to the `ContextSource` base.

Therefore, saying "the LDAP URL and the search base are always in two completely separate strings" is **oversimplified**. What needs to be understood accurately is that they fulfill **two different roles**; the same standard URL format can encode multiple pieces of information, though Spring application code usually separates them for easier management.

## 6. Spring Boot Configuration: URL and Base Are Two Properties

Example `application.yml` for a Spring Data LDAP application reading users:

```yaml
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=service-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

Explained by their exact roles:

| Property | What is it used for? | Should not be mistaken for |
| --- | --- | --- |
| `spring.ldap.urls` | Selecting the LDAP endpoint/connection | The base of every search operation |
| `spring.ldap.base` | Common base DN for `ContextSource`; DNs passed to Spring LDAP are generally interpreted relative to this | URL, hostname, port, or Bind account |
| `spring.ldap.username` | DN/identifier used to Bind | Search OU |
| `spring.ldap.password` | Credential of the Bind account | Part of a search filter |

In this configuration, a query with relative base `ou=people` is executed under the effective DN **`ou=people,dc=example,dc=org`**. Users do not need to repeat `dc=example,dc=org` in every query; repeating it can produce an invalid path, such as `ou=people,dc=example,dc=org,dc=example,dc=org`.

Depending on the Spring Boot version and how a project defines a custom `LdapContextSource`, auto-configured beans may be replaced by manual beans. Always verify **which `ContextSource` the repository/`LdapTemplate` is using** and where the base DN is configured.

### 6.1. Equivalent Manual Configuration with Spring LDAP

```java
import org.springframework.ldap.core.support.LdapContextSource;

LdapContextSource contextSource = new LdapContextSource();
contextSource.setUrl("ldaps://directory.example.org:636");
contextSource.setBase("dc=example,dc=org");
contextSource.setUserDn("uid=service-reader,ou=services,dc=example,dc=org");
contextSource.setPassword(bindPasswordFromSecretManager);
contextSource.afterPropertiesSet();
```

This snippet illustrates the `LdapContextSource` API, not a complete standalone application. In Spring Boot, you should normally configure via properties and beans rather than calling `afterPropertiesSet()` manually; Spring manages the bean lifecycle. With LDAPS, you must verify the certificate chain, hostname, and JVM truststore. Changing `setBase(...)` does **not** change the host/port, nor does it create the OU on the server.

## 7. Search Base When Using LdapTemplate and Repositories

### 7.1. Relative Search Base in LdapTemplate

With a `ContextSource` having base `dc=example,dc=org`, the following code searches in the `ou=people,dc=example,dc=org` branch:

```java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public class PersonDirectorySearch {
    private final LdapTemplate ldapTemplate;

    public PersonDirectorySearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNamesByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")                 // relative to ContextSource base
            .searchScope(SearchScope.SUBTREE)
            .where("uid").is(uid);             // do not concatenate filter strings

        return ldapTemplate.search(query,
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get());
    }
}
```

This snippet assumes matched entries have `cn` and the application wants to extract a single `cn` value. For directories with missing or multi-valued attributes, the mapper must handle them explicitly. The result is a list because the filter may match multiple entries.

Three factors determine the result set:

1. **`ContextSource.base`:** `dc=example,dc=org`, common across LDAP operations.
2. **`LdapQueryBuilder.base("ou=people")`:** relative branch for *this query*.
3. **`SearchScope.SUBTREE` and `(uid=...)`:** depth and filter condition.

If you want to search in `ou=groups`, change the query base to `ou=groups` **without changing the LDAP endpoint**. If the application switches to a standby LDAP server serving the same naming context, you can change the endpoint while keeping the search base unchanged.

### 7.2. Entity Base in Spring Data LDAP Repository

With Spring Data LDAP, `@Entry(base=...)` specifies where entries mapped to the Java type live:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.data.ldap.repository.LdapRepository;
import java.util.List;

@Entry(base = "ou=people", objectClasses = {"inetOrgPerson"})
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    public PersonEntry() {}
    public Name getDn() { return dn; }
    public String getUid() { return uid; }
}

interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
}
```

In a common setup with `ContextSource` base `dc=example,dc=org`, `ou=people` on `@Entry` scopes user entries. `@Id` maps the DN; `objectClasses` assists in mapping the LDAP schema to the Java model. **Do not use `@Entry(base=...)` as a substitute for the server URL**, and do not mistake `base` for an `objectClass` attribute.

When combining annotations, repositories, and `LdapTemplate`, check the exact **base each API is using**. APIs may interpret DNs as relative to `ContextSource`; if you mix an absolute DN with automatic base appending, the query may get the suffix appended twice.

### 7.3. Do Not Confuse Search Base with Entry DN

The search base can be `ou=people,dc=example,dc=org`, while a user's DN is `uid=an,ou=people,dc=example,dc=org`. A repository searches for multiple entries under a base; an operation that reads or updates a specific entry usually needs that entry's **actual DN**.

If you want to build a DN from known components, use `LdapNameBuilder` instead of string concatenation:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance()
    .add("ou", "people")
    .add("uid", "an")
    .build();
// uid=an,ou=people (relative to dc=example,dc=org)
```

Only build a DN like this if the application **knows for certain** the user's RDN is `uid` and the containing branch is `ou=people`. When reading/modifying existing entries, taking the DN from search results is usually more reliable than guessing the DN from `uid`, because the entry might live in another OU or use a different RDN.

## 8. Using ldapsearch to Observe the Three Concepts

`ldapsearch` lets you clearly distinguish:

- `-H`: **LDAP URL/endpoint**.
- `-b`: **search base**.
- `-s`: **search scope** (`base`, `one`, or `sub`).
- Expression `"(uid=an)"`: **search filter**.

With an LDAPS endpoint and a directory allowing queries with an appropriate account:

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=service-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(uid=an)" dn cn mail
```

Keep `-H` the same and change `-b` to search for a user in the engineering branch:

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=service-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=engineering,ou=people,dc=example,dc=org" -s sub \
  "(uid=binh)" dn cn
```

Keep `-H` and `-b` the same and change `-s` to test the scope difference:

```bash
# Only direct child entries under ou=people.
ldapsearch -x -H ldaps://directory.example.org:636 \
  -b "ou=people,dc=example,dc=org" -s one "(uid=binh)" dn

# Includes OUs nested deeply under ou=people.
ldapsearch -x -H ldaps://directory.example.org:636 \
  -b "ou=people,dc=example,dc=org" -s sub "(uid=binh)" dn
```

The last two commands are examples of **anonymous** queries; depending on ACLs, the server may reject them or return a different result set. When a Bind is required, use `-D ... -W` as in the commands above. Never place passwords directly on the command line or attempt a simple Bind over an unencrypted connection.

### 8.1. Discovering Naming Contexts Instead of Guessing Base DN

Many servers publish `namingContexts` in the **Root DSE**. Reading the Root DSE typically uses an **empty DN** search base and `base` scope:

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -b "" -s base "(objectClass=*)" namingContexts
```

An example response might include:

```text
dn:
namingContexts: dc=example,dc=org
namingContexts: dc=partners,dc=example,dc=org
```

The Root DSE's empty DN **does not mean every application's data base should be left empty**. The Root DSE is a special entry providing server information; `namingContexts` indicates the suffixes being served. Whether this attribute is readable depends on the directory type and access configuration; Active Directory or other LDAP servers may publish different attributes, naming contexts, and policies.

## 9. Common Errors and How to Pinpoint the Cause

| Symptom | Causes to Check | How to Fix |
| --- | --- | --- |
| Cannot connect, connection refused/timeout | Wrong URL host/port, firewall, DNS, listener not open | Check `spring.ldap.urls`, network, and listener; no need to change search base yet |
| TLS handshake or certificate error | Incompatible CA/truststore, hostname, TLS version | Configure truststore and endpoint properly, verify CA/hostname; do not disable certificate checks |
| Bind fails even though endpoint is correct | Wrong Bind DN, password, locked account, auth mechanism | Check `spring.ldap.username/password` and auth policy; search base will not fix a Bind error |
| Search returns 0 results | Base targets wrong OU, scope too narrow, filter mismatch, insufficient ACL | Try `ldapsearch -b ... -s ...`, verify actual DN, filter/schema, and permissions |
| `NoSuchObject` or LDAP result code 32 | Search base/entry DN does not exist in the active naming context | Identify the naming context, check each DN component and ContextSource base |
| User An is found but Binh is not | Binh is in a child OU with `ONELEVEL` scope | Switch to `SUBTREE` when the use case needs multi-level search |
| Duplicated `dc=...` in DN | Passed an absolute DN to an API that auto-appends `ContextSource.base` | Standardize relative vs. absolute DN conventions; do not append the suffix twice |
| Repository reads users but cannot read groups | `@Entry(base)` and `objectClass` target the people branch | Create a repository/entity or query with the appropriate groups base |
| Too many results or slow query | Base too broad, subtree scope, unindexed/unbounded filter | Choose a narrower OU, indexed filter, size/time limits, and pagination where supported |
| Entry found via CLI but not in Java | CLI used different `-b`/`-s` or credentials than the Java query | Compare URL, effective base, scope, filter, Bind DN, and ACL |

**Practical diagnostic order:** (1) TCP/TLS connection, (2) Bind, (3) naming context/base DN, (4) scope, (5) filter and objectClass, (6) ACL and data mapping. Classifying in order helps avoid editing the endpoint when the problem is only the query.

## 10. Choosing the Right Base, Safe Filters, and Access Control

### 10.1. Do Not Expand Scope Unnecessarily

If an API only searches for employees, use base `ou=people` instead of defaulting to querying from `dc=example,dc=org`. A narrow base prevents accidentally matching groups/service accounts and reduces server load. However, the base **is only a client-side query constraint**, not a substitute for **LDAP ACLs** on the server or authorization checks for the API caller.

Multi-unit/multi-organization applications should determine the permitted OU from trusted configuration and user permissions, rather than accepting an arbitrary base DN directly from an HTTP request.

### 10.2. Do Not Concatenate LDAP Filters or DNs from Input

Unsafe example:

```java
String filter = "(uid=" + userSuppliedUid + ")";  // Avoid
String dn = "uid=" + userSuppliedUid + ",ou=people,dc=example,dc=org";
```

Input containing special characters can alter filter or DN structure. Use Spring Data LDAP derived queries, `LdapQueryBuilder`/filter builders for filter values, and `LdapNameBuilder` for DNs. **LDAP filter escaping and DN escaping are two different things**; validation does not replace escaping.

### 10.3. Search Base Does Not Determine Data Visibility Permissions

A Bind account permitted to read users only in certain OUs may receive empty results or errors when searching other OUs. A broader-privileged account can read more data even with the same base. Therefore, when results differ between local and production environments, compare **credentials, ACLs, naming context, and search scope**, not just the URL.

## 11. Practical Scenario: One Endpoint, Multiple Searches

Suppose an HR application uses the same endpoint `ldaps://directory.example.org:636` with `ContextSource.base = dc=example,dc=org`:

| Use Case | Relative Query Base | Scope | Example Filter |
| --- | --- | --- | --- |
| Find user by UID | `ou=people` | `SUBTREE` | `(uid=an)` |
| Find accounts in engineering | `ou=engineering,ou=people` | `SUBTREE` | `(objectClass=inetOrgPerson)` |
| Find developers group | `ou=groups` | `ONELEVEL` or `SUBTREE` depending on group structure | `(cn=developers)` |
| Read a specific group entry with known DN | `cn=developers,ou=groups` | `OBJECT` | `(objectClass=*)` |

There is no need to create a connection to a different server for each OU. **The same LDAP URL can serve multiple search bases.** Conversely, two endpoints `ldaps://directory-a.example.org:636` and `ldaps://directory-b.example.org:636` may both serve the same naming context; during failover, the URL changes while the base structure can remain unchanged, provided directory data and policies are equivalent.

With Spring Data LDAP, you can design a repository for `ou=people` and an `LdapTemplate` adapter for `ou=groups` within the same application. The service layer receives business DTOs without needing to know endpoint, DN, or schema details. When performing CRUD operations, entries must be identified by an accurate DN matching the schema/`objectClass`; changing the base does not move entries in the tree.

## 12. Self-Check Questions

1. **Does `ldaps://directory.example.org:636` tell you which OU users are in?** No. It specifies the endpoint and how TLS is initiated; entry location is specified by DN/base.
2. **Does changing `spring.ldap.base` automatically change the connection address?** No. Host/port are still taken from `spring.ldap.urls`.
3. **Why is `uid=binh` not found under `ou=people` with `ONELEVEL` scope?** Because the entry belongs to `ou=engineering`, which is a grandchild level of `ou=people`; `SUBTREE` or a more specific base is needed.
4. **Are `spring.ldap.username` and search base the same DN?** No. Username is the Bind identity; search base is the starting point of the query.
5. **Can an LDAP URL contain a base DN?** Yes. Full LDAP URL syntax (RFC 4516) has a DN part in the path; however, Spring application configurations typically separate endpoint and base via distinct properties.
6. **Why does a query duplicate the `dc=example,dc=org` suffix?** Likely because an absolute DN was passed to an operation that expects a DN relative to `ContextSource.base`.
7. **Can a narrow base replace ACLs?** No. The base restricts query scope; data protection must still rely on Bind, ACLs, TLS, and application authorization.
8. **When the CLI returns results but the repository does not, what should you compare?** URL, credentials, effective base (including base from ContextSource and annotations/queries), scope, filter, objectClass, and ACLs.

**Key takeaway:** In SPRING_DATA_LDAP, clearly distinguish **LDAP URL/endpoint**, **`ContextSource` base DN**, **relative repository or query base**, **search scope**, and **filter**. A correct search simultaneously requires a valid connection, access permissions, an existing base, and an appropriate scope/filter; each element solves a different problem.
