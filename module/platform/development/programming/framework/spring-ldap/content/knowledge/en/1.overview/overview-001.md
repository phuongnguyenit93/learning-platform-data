# What Is LDAP and Why Does It Fit Hierarchical Data

## Lesson Objectives

After this lesson, you will be able to:

- Explain what LDAP is and distinguish between the **LDAP protocol**, a **directory server**, and **Spring LDAP**.
- Read a directory tree structure, an **entry**, **attributes**, **DN/RDN**, and a basic **schema**.
- Understand how to select a branch for searching using **base DN**, **search scope**, and an **LDAP filter**.
- Explain why LDAP is effective for directories, accounts, and groups with hierarchical structures; recognize use cases where another database should be used.
- Visualize the path of a request from a Java application through `ContextSource`, `LdapTemplate`, or `LdapClient` to an LDAP server, along with initial security considerations.

## 1. Problem Statement: Finding a Person in an Organizational System

Suppose a company has thousands of employees, multiple departments, and many internal applications. Each application needs to know: whether the account `lan` exists, what that person's display name and email are, which groups they belong to, and whether the account can be authenticated.

If each application maintains its own separate user table, the data easily becomes out of sync. A **directory service** centralizes identity information and provides a consistent way to look it up. Instead of querying each application individually, applications can query the same directory data source according to the permissions granted.

LDAP (*Lightweight Directory Access Protocol*) is the standard protocol for **accessing and manipulating data in a directory service**. It defines how a client connects, authenticates (binds), searches, reads, adds, modifies, renames/moves, and deletes entries. LDAP also has a directory naming and data model: each entry has a distinguished name (DN) and a set of attributes.

Three commonly confused concepts:

| Concept | Role | Example |
| --- | --- | --- |
| **LDAP** | Protocol and data access model for directories | A search command with a base DN and filter |
| **LDAP server / directory server** | Software that stores, indexes, authenticates, and executes LDAP operations | OpenLDAP, 389 Directory Server, Microsoft Active Directory Domain Services (AD DS) |
| **Spring LDAP** | Java/Spring library that makes it more convenient for applications to work with LDAP | `ContextSource`, `LdapTemplate`, `LdapClient`, LDAP ODM |

**LDAP is not the name of a specific database.** AD DS supports LDAP, but it also includes many Active Directory-specific features; these two concepts are not synonymous. Spring LDAP is an application-side library, not an LDAP server.

## 2. Directory Tree: How Is Data Organized?

LDAP organizes entries in a **Directory Information Tree (DIT)**. Every entry has a parent in the namespace (except root entries matching the server configuration). The full name of an entry contains the path from that entry to the relevant naming root.

For example, an organization using the `dc=example,dc=org` namespace:

```text
dc=example,dc=org
├── ou=People
│   ├── uid=lan
│   └── uid=mai
└── ou=Groups
    └── cn=Engineering
```

This is a **naming tree**. It does not have to mirror the entire corporate organizational chart. A directory can be divided by users, groups, services, or organizational units depending on administrative needs.

### 2.1. Entry, Attribute, and objectClass

An **entry** is similar to a uniquely named record; each entry contains **attributes**. An attribute can have one or more values, depending on schema rules.

Example entry for employee Lan:

```ldif
dn: uid=lan,ou=People,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
givenName: Lan
mail: lan@example.org
```

- `dn`: the unique name of the entry in the directory tree.
- `uid`: user identifier; in this example, chosen as the naming part of the entry.
- `cn`, `sn`, `givenName`, `mail`: attributes describing the person.
- `objectClass: inetOrgPerson`: object class defining the allowed and required set of attributes. For example, `inetOrgPerson` inherits requirements for `cn` and `sn`.

A **schema** is the set of rules defining attribute types, syntax, matching rules, and object classes. You should not treat an LDAP entry as an arbitrary map where any field can be added: the server may reject values or attributes that do not conform to the schema.

The text format in the example is **LDIF** (*LDAP Data Interchange Format*), commonly used to export, import, or display entries. LDIF is a data format; it is not the LDAP connection protocol.

### 2.2. DN and RDN: The Address of an Entry

Consider the string:

```text
uid=lan,ou=People,dc=example,dc=org
```

| Component | Meaning |
| --- | --- |
| `uid=lan` | **RDN** (*Relative Distinguished Name*) of Lan's entry relative to its immediate parent |
| `ou=People` | Branch containing user entries |
| `dc=example,dc=org` | Directory naming suffix (often used as the **base DN**) |
| Entire string | **DN** (*Distinguished Name*) identifying the entry's location in the tree |

**Read a DN from left to right: the specific entry first, then its parent levels.** Commas join RDN components, rather than acting as arbitrary delimiters inside a value. An RDN can also be multi-valued; the examples in this lesson use single-valued RDNs for readability.

A DN is an **address**, while attributes are **data**. If a person is moved from `ou=People` to another branch, their DN changes even though attributes such as name and email may remain the same. Therefore, you should not design DNs around frequently changing information such as job titles, project team names, or temporary departments.

> Note: DNs have their own escaping rules (RFC 4514). For example, a comma *inside the value* of an RDN must be escaped; never construct a DN by concatenating raw, unvalidated user input.

### 2.3. A Tree Can Contain Both People and Groups

The entries below illustrate a small dataset sufficient to understand the relationship between tree names and group membership:

```ldif
dn: dc=example,dc=org
objectClass: domain
dc: example

dn: ou=People,dc=example,dc=org
objectClass: organizationalUnit
ou: People

dn: uid=lan,ou=People,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org

dn: uid=mai,ou=People,dc=example,dc=org
objectClass: inetOrgPerson
uid: mai
cn: Mai Tran
sn: Tran
mail: mai@example.org

dn: ou=Groups,dc=example,dc=org
objectClass: organizationalUnit
ou: Groups

dn: cn=Engineering,ou=Groups,dc=example,dc=org
objectClass: groupOfNames
cn: Engineering
member: uid=lan,ou=People,dc=example,dc=org
member: uid=mai,ou=People,dc=example,dc=org
```

The `Engineering` group resides under `ou=Groups`, while its members reside under `ou=People`. The `member` values reference user DNs: **membership does not require member entries to be located under the group entry**. This allows combining a hierarchical namespace with cross-cutting groups based on roles or projects.

You should not assume every server automatically updates all `member` values when a user DN is renamed or moved to another branch. How references are handled during rename/move depends on the directory server's capabilities and configuration; the application must verify actual behavior.

## 3. Searching in LDAP: Narrow the Scope First, Filter Second

An LDAP query typically has three parts:

1. **Base DN**: the starting point for the search, e.g. `ou=People,dc=example,dc=org`.
2. **Scope**: the traversal range from the starting point.
3. **Filter**: the condition for selecting entries based on attributes.

Common scopes:

| Scope | Entries Examined | Use Case |
| --- | --- | --- |
| `BASE` | Only the entry at the base DN itself | Reading information of an entry whose DN is already known |
| `ONELEVEL` | Direct children of the base DN, excluding the base itself | Listing users placed directly under `ou=People` |
| `SUBTREE` | The base DN and all of its descendants | Searching across all sub-branches under `ou=People` |

For example, with **base DN** `ou=People,dc=example,dc=org`, **scope** `SUBTREE`, and **filter**:

```ldap
(&(objectClass=inetOrgPerson)(uid=lan))
```

The LDAP server inspects the selected tree scope, then returns entries satisfying **both** conditions simultaneously. Some important filter patterns:

```ldap
(uid=lan)                                     # uid equals lan
(mail=*)                                      # has mail attribute
(&(objectClass=inetOrgPerson)(sn=Nguyen))     # AND
(|(sn=Nguyen)(sn=Tran))                       # OR
(!(uid=lan))                                  # NOT
```

The `# ...` parts above are explanatory comments and **are not part of the actual LDAP filter string**. For example, the actual filter is just `(uid=lan)`.

Expressions use `&` (AND), `|` (OR), and `!` (NOT). Combining base DN and scope limits **where to search**, while the filter determines **which entries match**. Choosing an appropriate branch is often more important than always searching from the directory's top-level root.

Control parameters such as result size limits, timeouts, and requested attributes also affect performance and operational safety. LDAP supports indexed searches provided by the server, but there is no guarantee that every query will be fast: efficiency depends on schema, indexes, scope, data volume, and server configuration.

### Example of Running `ldapsearch`

Suppose the server accepts TLS connections on port 636 and a service account has read-only permissions:

```bash
ldapsearch \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" \
  -W \
  -b "ou=People,dc=example,dc=org" \
  -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan))" \
  cn mail
```

`-b` selects the base DN, `-s sub` selects `SUBTREE`, the quoted expression is the filter, and `cn mail` are the attributes to return. `-W` prompts for the password interactively instead of embedding the password in the command. This is an illustrative example; running it requires a matching server, service entry, and access permissions.

**Escaping distinction:** filters have their own escaping rules (RFC 4515), where special characters such as `*`, `(`, `)`, backslash, and NUL must be properly escaped when supplied as input data. DNs follow different rules (RFC 4514). Do not use a single shared escape function for both DNs and filters, and do not build filters by directly concatenating unvalidated input.

## 4. Why Does a Hierarchical Model Fit Directory Services?

LDAP is especially well suited when data has a **stable namespace**, requires frequent lookups, and can be divided along clear administrative branches.

### 4.1. Names Reflect Location, Supporting Branch-Scoped Lookups

In a system with multiple organizations or administrative domains:

```text
dc=example,dc=org
├── ou=People
│   ├── ou=Hanoi
│   └── ou=Danang
└── ou=Groups
```

A request to find accounts under `ou=Hanoi,ou=People,...` can start at that branch instead of scanning the entire tree. The naming structure helps **scope down** queries when data partitioning is meaningful. However, you should not create overly deep branches just because a tree allows it: frequent organizational changes will change DNs and make administration harder.

### 4.2. Administrative Units Can Be Tied to Branches

Many directory servers allow defining access policies or delegating administrative permissions by tree scope—for example, allowing an operations team to edit entries only within one branch. Specific ACL configuration depends on the server product. **Merely placing an entry inside a branch does not automatically grant permissions to a user or application.**

### 4.3. The Attribute Model Suits Identity Profiles

User profiles, email addresses, phone numbers, and group lists are typically relatively stable structured data that is **read much more often than updated**. Entries with multi-valued attributes fit data like multiple contact numbers or multiple group member values. A shared schema also helps multiple systems interpret data consistently.

### 4.4. A Standard Protocol Enables Multiple Applications to Integrate

Java applications, administrative tools, and authentication systems can all use standard LDAP operations if the server supports them and permissions allow. When an organization already has a directory server, a Spring application can retrieve profiles and check account information without copying all user data into a separate database.

### 4.5. A Tree Structure Does Not Preclude Cross-Cutting Relationships

Groups such as `Engineering`, `OnCall`, and `ProjectA` do not necessarily correspond to branches in the DIT. One person can belong to multiple groups; such relationships are usually represented by reference attributes or another server group mechanism. **The tree solves naming and scoping**, while membership solves relationships between entries.

## 5. When Is LDAP Not the Best Choice?

LDAP is a directory-oriented protocol, not intended to replace every operational business database.

| Use Case | Is LDAP Suitable? | Reason |
| --- | --- | --- |
| Employee directories, accounts, group information | **Usually suitable** | Lookups by identity, attributes, and branch |
| Multiple systems reading from one identity source | **Usually suitable** | Unified access protocol, centralized permissions |
| Delegated administration by organizational units | **Potentially suitable** | Branch-based namespace partitioning, depending on server ACLs |
| Orders, payments, inventory management | **Usually not** | Complex relationships, business transactions, cross-table constraints |
| Data analytics with heavy JOINs and aggregations | **Usually not** | LDAP does not have an equivalent relational query model like SQL |
| High-frequency event logging | **Usually not** | Better served by storage designed for event streams and high write throughput |
| Constantly changing org structures with job-title-based DNs | **Requires caution** | Renames/moves destabilize reference names and integration flows |

For example, login accounts can live in LDAP, while orders for the same user should be stored in a business data store. They can be linked via a stable system-designed identifier; you should not treat a DN as a permanent business key if entries can be renamed or moved across branches.

Even though LDAP supports add, modify, and delete operations and some servers offer proprietary transaction extensions, applications should not assume **multi-record transactions, JOINs, or foreign-key constraints** like a relational database.

## 6. Flow of a Spring Application Working with LDAP

In the **SPRING_LDAP** module, we use Spring LDAP to perform operations on entries in a directory service: configuring connections, querying by DN/filter, authenticating, updating, and testing.

```mermaid
flowchart LR
    A[Spring Application] --> B[LdapTemplate / LdapClient / ODM]
    B --> C[ContextSource]
    C --> D[LDAP Server]
    D --> E[(DIT: People, Groups, ...)]
```

Main components:

- **`ContextSource`**: configures and provides LDAP contexts/connections for operations; declares URL, base DN, bind identity, and related settings.
- **`LdapTemplate`**: template-style API for searching, reading, adding, modifying, renaming, and deleting entries, while also supporting error handling via Spring's exception hierarchy.
- **`LdapClient`**: fluent API for LDAP operations in Spring LDAP versions that provide this API.
- **LDAP ODM** (*Object-Directory Mapping*): maps entries and attributes to Java classes when the data model and use case are a good fit.

### Example of Configuring `ContextSource` and Searching

The following code only illustrates the path of a query. Assume the application already has the Spring LDAP dependency, DNS to the server works, and the server's TLS certificate is trusted by the JVM:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.core.ContextSource;

@Configuration
class LdapConfiguration {
    @Bean
    LdapContextSource contextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn("cn=svc-reader,ou=Services,dc=example,dc=org");
        source.setPassword(System.getenv("LDAP_BIND_PASSWORD"));
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

After injecting `LdapTemplate` into a service, you can search for users by `uid` using the query builder:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

// ldapTemplate is injected by Spring
var users = ldapTemplate.search(
    query().base("ou=People")
           .where("objectClass").is("inetOrgPerson")
           .and("uid").is(uidFromRequest),
    (javax.naming.directory.Attributes attrs) ->
        (String) attrs.get("cn").get()
);
```

Here, `ou=People` is a **relative base** to `dc=example,dc=org` configured in `ContextSource`. The `users` result is a list of display names for entries matching the query, not a password authentication check. The query builder constructs the filter expression through a structured API instead of directly concatenating input strings.

The code above intentionally focuses on concepts. In real deployments, you need to validate `LDAP_BIND_PASSWORD` at startup and handle missing attributes, timeouts, result limits, read permissions, and connection exceptions. Never hardcode passwords in source code or logs.

### Searching and Authentication Are Two Different Things

**Search** allows an application to read entries/attributes permitted by its access rights. **Bind** is the operation where a client sends an identity and credentials to the LDAP server for verification and to establish a security context. Finding an entry `uid=lan` does not prove the user logging in knows Lan's password.

In an application system:

1. Use a least-privilege service account to look up the account's DN, if the authentication flow requires it.
2. Authenticate using the appropriate mechanism for the directory server (typically binding as the user's identity, or integrating an existing identity mechanism).
3. Determine application access rights via a dedicated policy, possibly referencing groups/roles, while checking membership and specific mapping rules.

A group attribute does not automatically mean the application has granted full authorization. You must distinguish **authentication** (who is accessing) from **authorization** (what they are allowed to do).

## 7. Security and Operational Principles from the Start

| Concern | Practical Principle |
| --- | --- |
| **Connection security** | Use LDAPS or StartTLS with proper certificate and hostname verification. LDAPS commonly uses port 636; StartTLS upgrades an existing LDAP connection, typically on port 389. |
| **Passwords and service accounts** | Store secrets in a secret manager or protected environment variables; apply least privilege and never log credentials. |
| **LDAP injection** | Use filter/DN builder APIs and context-specific escaping rules; never concatenate user input directly into LDAP syntax. |
| **Limits and timeouts** | Limit result counts, timeouts, and scope; avoid `SUBTREE` queries on overly broad branches when unnecessary. |
| **Pooling** | Consider reusing contexts/connections via supported mechanisms; test interactions between pooling, TLS, and bind identities before enabling in production. |
| **Error handling** | Distinguish entry-not-found, invalid credentials, insufficient permissions, schema errors, and network errors; do not treat every error as "wrong password". |
| **Testing** | Use a dedicated test directory or controlled integration environment with sample entries/groups and test cases for access rights, TLS, and connection errors. |

**Important:** Connecting over `ldap://` and sending a password before establishing TLS can expose credentials in transit. TLS must actually be verified, including the certificate trust chain; do not disable certificate validation just to make an example "work".

## 8. Applied Scenario: Designing a Tree for an HR Portal

A development team needs to build an internal portal with the following requirements:

- Search profiles by `uid`, full name, or email.
- Display the groups an employee belongs to.
- Allow certain administrative groups to edit data within their assigned scope.
- Integrate account information from an existing directory server.

An initial design might use `ou=People` for profiles and `ou=Groups` for groups, choose `uid` or a relatively stable identifier as the RDN, and use `member` or an appropriate group schema to represent relationships. When the portal looks up users, it queries `ou=People`; when checking groups, it queries `ou=Groups` or uses server-supported membership mechanisms.

Before implementation, the team needs to answer several design questions:

- Are users moved across branches frequently? If so, where are DNs being referenced?
- Which directory server is in use, and what schema and group structures does it have?
- Which attributes are permitted to be read? Does the service account follow least privilege?
- Does the application authenticate users via LDAP bind, SSO, or another method?
- Is there a requirement to sync business data into other systems, and what linking identifier is chosen?

This example highlights LDAP's core strength: **a hierarchical namespace for managing and searching entries**, combined with attributes and group links to serve multiple applications. Business workflows like payroll calculation or order processing should still use data stores designed for those respective tasks.

## 9. Knowledge Check

**Question 1.** What is the DN of `uid=lan,ou=People,dc=example,dc=org`, and what is the immediate RDN of this entry?

**Answer:** The DN is the entire string; the immediate RDN is `uid=lan`.

**Question 2.** Starting from `ou=People,dc=example,dc=org`, should you choose `BASE` or `SUBTREE` to find all users in sub-branches?

**Answer:** `SUBTREE`. `BASE` only examines the `ou=People` entry itself.

**Question 3.** Why shouldn't you conclude a user is authenticated just because the query `(uid=lan)` finds an entry?

**Answer:** Search only confirms that an entry matches the condition and is readable under current permissions; authentication requires properly verifying identity/credentials.

**Question 4.** Can one person belong to two groups located in two different branches?

**Answer:** Yes. Group membership is represented through attributes such as `member` or another mechanism; an entry's position in the DIT does not restrict that person to a single group.

**Question 5.** Should order data requiring JOINs and frequent transactional updates be placed in LDAP by default?

**Answer:** No. LDAP is primarily optimized for the directory data access model; a business database is usually far better suited for such constraints and transactions.

## Summary

- **LDAP** provides a standard way for applications to access directory services, with data identified by **DN** in a **DIT** tree.
- Entries contain attributes and follow **schema** rules; searches combine **base DN**, **scope**, and **filter**.
- LDAP excels at identity and directory data with a relatively stable hierarchy, frequent lookups, and scoped permissions; group relationships can be represented across branches.
- **Spring LDAP** brings this model into Spring applications via `ContextSource`, `LdapTemplate`, `LdapClient`, or ODM. When deploying, pay attention to TLS, credential management, escaping, authorization, pooling, and testing.

### Standards for Further Study

- RFC 4510 — LDAP Technical Specification Road Map.
- RFC 4511 — LDAP Protocol.
- RFC 4512 — Directory Information Models.
- RFC 4514 — String Representation of Distinguished Names.
- RFC 4515 — String Representation of Search Filters.
- RFC 2849 — The LDAP Data Interchange Format (LDIF).
