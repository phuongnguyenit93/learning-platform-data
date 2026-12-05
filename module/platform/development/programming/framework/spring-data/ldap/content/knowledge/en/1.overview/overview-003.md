# Distinguishing the LDAP Protocol, Directory Servers, and Relational Databases

> **Chapter:** Overview  
> **Module:** SPRING_DATA_LDAP — using Spring Data LDAP repositories and Spring LDAP to access directories, map hierarchical entries to Java objects, search, perform CRUD, and test safely.

## Learning Objectives

By the end of this lesson, you will be able to:

1. Explain why **LDAP is a protocol**, while a **directory server is a system implementing a directory service**; avoid confusing either with a relational database management system (RDBMS).
2. Read an LDAP tree consisting of **DN, RDN, entry, attribute, and objectClass**, and describe how it differs from SQL tables, rows, columns, and keys.
3. Compare LDAP operations (**bind, search, add, modify, delete, ModifyDN**) with authentication and SQL operations.
4. Understand how Spring Data LDAP repositories and Spring LDAP `LdapTemplate` use LDAP, including query limits, paging, filters, and transactions.
5. Choose between a directory and an RDBMS based on identity, authorization, organizational lookup, business transactions, and security requirements.

## 1. Three Different Concepts

An application that wants to find an employee with `uid=linh` can send an LDAP query to a directory server. The server executes that query against the entry data it manages and returns the result. With the same user data, if the application uses a `users` table in PostgreSQL, it executes SQL on an RDBMS.

| Concept | Nature | Role | Example |
| --- | --- | --- | --- |
| **LDAP (Lightweight Directory Access Protocol)** | **Protocol** for accessing and operating on a directory service | Defines messages and how clients request bind, search, add, modify, delete, etc. | LDAPv3 (RFC 4511), LDAP search filters (RFC 4515) |
| **Directory server / directory service** | **Software and service** managing entries, naming trees, schemas, and permissions | Receives LDAP requests, enforces permissions/schemas, searches, and stores data | OpenLDAP, 389 Directory Server, Microsoft Active Directory Domain Services |
| **RDBMS (Relational Database Management System)** | **Relational database management system** | Manages tables, keys, SQL queries, and transactions | PostgreSQL, MySQL, Oracle Database, Microsoft SQL Server |

**LDAP is not the name of a database management system.** An LDAP server may store data on its own backend and maintain indexes; the term "directory" is also a type of database in a broad sense. The key distinction here is the **LDAP protocol and hierarchical entry model** versus the **relational model and SQL**. LDAP RFCs do not mandate that a product use a specific physical storage technology.

A directory server can support multiple protocols: for example, **Active Directory Domain Services (AD DS)** serves directory lookups over LDAP while supporting Kerberos and other components for Windows authentication. **Active Directory is not synonymous with LDAP**; LDAP is just one of the protocols that service uses.

```mermaid
flowchart LR
    A["Java Application"] --> B["Spring Data LDAP / LdapTemplate"]
    B -->|"LDAPv3: bind, search, modify..."| C["Directory server"]
    C --> D["Entries + DIT + schema + ACL"]
    A --> E["JDBC / JPA / SQL"]
    E -->|"SQL"| F["RDBMS"]
    F --> G["Tables + rows + keys + transactions"]
```

The same application **can use both systems**: the directory serves accounts, groups, and organizational structures; the RDBMS serves orders, payments, and business data.

## 2. How Does LDAP Organize Data?

The fundamental unit of data in a directory is an **entry**, consisting of a **Distinguished Name (DN)** and a set of **attributes** with one or more values.

Example in a test directory:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
telephoneNumber: +84 28 0000 0001
```

Key concepts:

- **DN**: `uid=linh,ou=people,dc=example,dc=org` identifies the entry in the tree by concatenating **RDNs** along the path from the entry up to the root.
- **RDN (Relative Distinguished Name)**: `uid=linh` is the name of the entry relative to its parent entry. The DN determines the entry's position in the directory; if the entry is moved or renamed, its DN can change.
- **DIT (Directory Information Tree)**: the tree structure formed by parent/child DNs, distinct from relational tables joined by keys.
- **Attribute**: `cn`, `sn`, `uid`, `mail`, `telephoneNumber`. An attribute can be multi-valued if the schema permits (for example, multiple `telephoneNumber` values).
- **`objectClass` and schema**: specify what kind of entry it is, which attributes are required (`MUST`), which are allowed (`MAY`), value syntaxes, and matching rules. In the standard `inetOrgPerson` chain, `cn` and `sn` are mandatory due to inheritance from `person`.
- **ACL (Access Control List)/policy**: the server determines which bind identity can view, modify, or delete entries/attributes. Having a valid schema does not automatically mean you have write permissions.

Illustrative LDAP tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=linh
│   └── uid=mai
└── ou=groups
    └── cn=developers
```

The DN of `uid=linh`, read from leaf to root, is `uid=linh,ou=people,dc=example,dc=org`. A group entry may use a `member` attribute containing member DNs; that is a **reference by DN value**, not a foreign key enforced by an RDBMS with full SQL relational semantics.

### Is a DN a Primary Key?

A DN serves to **uniquely identify an entry within the directory's tree/namespace**, so it is somewhat similar to a primary key. However, a DN encodes location and **can change upon rename/move** via `ModifyDN`. If external systems need a long-lived key to link users, prefer a stable identifier supported by your directory (for example, an immutable employee ID attribute per organizational policy or a dedicated identifier), and do not assume `uid` or `mail` is inherently immutable and unique across every directory.

Foundational reference: [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html).

## 3. How Does an RDBMS Model the Same Data?

The same employee data could reside in an `employees` table:

```sql
CREATE TABLE employees (
    id          BIGINT PRIMARY KEY,
    username    VARCHAR(100) UNIQUE NOT NULL,
    full_name   VARCHAR(200) NOT NULL,
    surname     VARCHAR(100) NOT NULL,
    email       VARCHAR(255)
);

INSERT INTO employees (id, username, full_name, surname, email)
VALUES (101, 'linh', 'Linh Nguyen', 'Nguyen', 'linh@example.org');

SELECT id, username, full_name, email
FROM employees
WHERE username = 'linh';
```

This model has **tables, rows, columns, primary keys, unique constraints, foreign keys**, `JOIN` queries, and transactions. If an employee belongs to multiple departments, you can create a `departments` table and a join table to link them. An RDBMS processes data using keys and constraints declared by a relational schema, without requiring every object to live inside a DN tree.

### Comparison Table: LDAP vs. SQL

| Question | LDAP Directory | RDBMS |
| --- | --- | --- |
| How is a data object represented? | An **entry** with a DN and attributes | A **row** in a table |
| How is an object identified? | **DN** and identifying attributes | Primary key / unique key |
| Hierarchical relationships? | **DIT** with parent/child DNs | Foreign keys, self-references, tree tables, recursive queries |
| What does the schema check? | `objectClass`, `MUST`/`MAY`, attribute syntax, naming constraints | Column types, `NOT NULL`, `CHECK`, unique, foreign keys |
| How is it queried? | LDAP **search base + scope + filter** | SQL `SELECT`, `WHERE`, `JOIN`, `GROUP BY` |
| Multiple values in one attribute? | An attribute can be **multi-valued** | Usually normalized via join tables or specialized data types |
| Searching multiple tree levels? | `SUBTREE` scope | Recursive SQL / tree schemas / joins |
| Multi-object transactions? | Standard LDAP **does not guarantee ACID across multiple entries** | RDBMS typically supports ACID transactions across multiple rows/tables |
| Where does it excel? | Looking up accounts, groups, organizations, entry identities | Business transactions, complex relationships, reporting/aggregation |

These comparisons reflect **capabilities provided by the protocols and models**, not a claim that every directory is always faster than every RDBMS for every read. Actual performance depends on indexes, filters, directory size, networking, server configuration, and application design.

## 4. LDAP Queries: Base DN, Scope, and Filter Instead of SQL

In SQL, we typically write:

```sql
SELECT *
FROM employees
WHERE username = 'linh';
```

In LDAP, a query has at least three components:

1. **Base DN**: where to start searching, e.g., `ou=people,dc=example,dc=org`.
2. **Search scope**: how far to traverse the tree, consisting of `BASE` (only the base entry), `ONELEVEL` (immediate child entries), and `SUBTREE` (the base and all descendants).
3. **Filter**: matching condition, e.g., `(&(objectClass=inetOrgPerson)(uid=linh))`.

LDAP filter examples:

| Purpose | Filter |
| --- | --- |
| Account with `uid=linh` | `(uid=linh)` |
| User of class `inetOrgPerson` with `uid=linh` | `(&(objectClass=inetOrgPerson)(uid=linh))` |
| Entries having a `mail` attribute | `(mail=*)` |
| `sn=Nguyen` or `sn=Tran` | `(\|(sn=Nguyen)(sn=Tran))` |
| Not a `groupOfNames` group | `(!(objectClass=groupOfNames))` |

In LDAP filters, `&` is **AND**, `|` is **OR**, and `!` is **NOT**. Matching is not simply SQL's `=`: the schema defines **matching rules**, so case sensitivity, Unicode normalization, and value comparisons depend on the attribute type. LDAP filters do not have a `JOIN` syntax to return combined results across multiple entity sets like SQL.

Example command using `ldapsearch` for the OpenLDAP client (test environment):

```bash
ldapsearch -x \
  -H ldap://localhost:389 \
  -b "ou=people,dc=example,dc=org" \
  -s sub \
  "(&(objectClass=inetOrgPerson)(uid=linh))" \
  dn uid cn sn mail
```

If the server requires binding, add identity options and enter the password securely, such as `-D ... -W`; in production, use LDAPS/StartTLS and verify certificates. **Bind secrets do not belong in filters** and must never be hardcoded into shared commands/scripts.

### Search Scope vs. Result Limits

- `SUBTREE` expands search **depth**; it does not mean returning all entries without limits.
- `countLimit` caps the **number of results** returned by a single search, but does not provide a "next page" position.
- LDAP paging per **RFC 2696 Simple Paged Results Control** uses a server-issued cookie to continue in batches. You cannot treat that cookie as a SQL offset.
- Spring Data JPA-style paging/sorting **is not supported by Spring Data LDAP `LdapRepository` like `Pageable`**; when you need LDAP server paging control, use `LdapTemplate` with the appropriate control if supported by the server.

## 5. LDAP Can Write Data, but the Mechanism Differs from SQL

LDAPv3 defines multiple request types, not just search:

| LDAP Operation | Meaning | Closest SQL Operation by Purpose |
| --- | --- | --- |
| `Bind` | Establishes an authenticated identity for the LDAP connection | Similar to DB connection authentication, **not SQL DML** |
| `Search` | Finds entries using base DN, scope, filter, and attributes | `SELECT ... WHERE ...` |
| `Compare` | Asks the server whether an entry has a given attribute value | Row condition check |
| `Add` | Creates a new entry at a DN, subject to schema validation | `INSERT` |
| `Modify` | Adds/removes/replaces attribute values on a single entry | `UPDATE` |
| `Delete` | Deletes an entry at a DN (constrained by parent/child relationships and permissions) | `DELETE` |
| `ModifyDN` | Renames the RDN or moves an entry within the DIT | Changing identifier or moving a tree node; no single SQL statement equivalent |
| `Unbind` | Ends the protocol session | Closing the connection at the client level |

**Bind does not equate to read/write permission on accounts.** A client can bind successfully yet lack permission to read an attribute like `mail` or write `member`; authorization is enforced separately. `Bind` also has multiple mechanisms (such as simple bind and SASL) depending on server and client.

### Does LDAP Have Transactions?

LDAP `Modify` applies changes within **a single request on a single entry** atomically as required by the protocol: if any modification fails validation, the server does not apply partial changes. However, standard LDAP **does not provide multi-entry ACID transactions equivalent to** an RDBMS's `BEGIN; UPDATE...; UPDATE...; COMMIT;`.

Some directories offer product-specific transaction or batch-change mechanisms, but these should not be assumed as universal LDAP features. Therefore, if you need to create an account, an order, and an invoice simultaneously and guarantee **all succeed or all roll back**, an RDBMS is typically the better place for that business data.

**Example:** when an employee changes departments, updating group membership and updating the profile across different LDAP entries can partially succeed if one step fails. The application must inspect results and design retries/idempotency or an appropriate coordination strategy; do not assume a JPA `@Transactional` will automatically manage LDAP changes.

Reference: [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511.html).

## 6. Where Does Spring Data LDAP Fit?

In a Spring application, it is helpful to distinguish three layers clearly:

- **Spring Boot**: manages dependencies, bean configuration, and the runtime environment, and can auto-configure `ContextSource`/`LdapTemplate` when classpath and properties match.
- **Spring LDAP**: provides `LdapTemplate`, `ContextSource`, the query builder, DN handling, and LDAP controls.
- **Spring Data LDAP**: combines **Object-Directory Mapping (ODM)** with the **repository** model to work with entries as Java objects.

```mermaid
flowchart TD
  A["Java Service"] --> B["LdapRepository<Person>"]
  A --> C["LdapTemplate"]
  B --> D["Spring LDAP: ODM + LdapTemplate"]
  C --> D
  D --> E["ContextSource: connection/bind"]
  E --> F["Directory server"]
```

A common Maven dependency in a Spring Boot project using a parent/BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
```

Do not manually mix incompatible major versions of Spring Boot/Spring Data LDAP/Spring LDAP when Boot already manages dependencies. Obtain the actual versions from your project's BOM and dependency tree.

Example `application.yml` for a test directory:

```yaml
spring:
  ldap:
    urls: "ldap://localhost:389"
    base: "dc=example,dc=org"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
```

Passwords are sourced from environment variables, never committed to source control. `localhost` is only for environments running a local test directory; when connecting from containers, the hostname must match the network between the container/app and the LDAP server.

### ODM Entity Mapping an LDAP Entry

Given DN `uid=linh,ou=people,dc=example,dc=org` and configured base `dc=example,dc=org`:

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
    private Name dn;  // Entry's DN

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public DirectoryPerson() { }

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getFullName() { return fullName; }
    public void setFullName(String fullName) { this.fullName = fullName; }
    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

Here:

- `@Entry` specifies the entry's object classes and relative base DN. Under the `inetOrgPerson` schema, `cn` and `sn` are mandatory due to the inherited `person` class.
- `@Id` is a **Spring LDAP ODM** annotation and uses type `javax.naming.Name`. Do not confuse it with `jakarta.persistence.Id` or `org.springframework.data.annotation.Id`.
- `@Attribute(name="cn")` maps the Java field `fullName` to the LDAP attribute `cn`.
- You can use `@Transient` on fields meant solely for UI display, avoiding attempts to write an attribute name not permitted by the schema.

### Querying with a Repository Like a Java Interface

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    DirectoryPerson findByUid(String uid);
}
```

Using it in a service:

```java
DirectoryPerson person = personRepository.findByUid("linh");
if (person != null) {
    System.out.println(person.getFullName());
}
```

`LdapRepository<T>` takes **one** entity type parameter because the LDAP ID type is `Name`. Spring Data LDAP supports CRUD and module-supported query methods; it **does not become JPA** merely by sharing the repository abstraction. For example, `Page<T> findBy...(Pageable pageable)` from Spring Data JPA does not carry automatic meaning in an LDAP repository.

To create entries via a repository, you must manage **new/existing** state and exact DNs properly; if the application needs explicit entry creation control, Spring LDAP's `LdapTemplate.bind(...)` is an appropriate API. With LDAP, the server validates DN existence, `objectClass` schema rules, and write permissions.

## 7. When to Use `LdapTemplate` Instead of a Repository?

`LdapTemplate` is suitable when you need a specialized query that repository methods cannot easily express: varying bases/scopes, selective attribute projection, complex filters, or LDAP controls.

Example fetching user names by `uid` with a safely built filter:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public final class PersonLookup {

    private final LdapTemplate ldapTemplate;

    public PersonLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNamesByUid(String uid) {
        return ldapTemplate.search(
            query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid),
            (AttributesMapper<String>) attributes ->
                (String) attributes.get("cn").get()
        );
    }
}
```

`base("ou=people")` is a DN relative to `spring.ldap.base=dc=example,dc=org` in this example. `where(...).is(uid)` constructs a filter with properly escaped values; never concatenate strings directly like `"(uid=" + uid + ")"` with user input, as that risks **LDAP filter injection**. For attribute names taken from input, only allow a predefined allowlist of attributes; do not treat value escaping as sufficient if attribute names themselves are untrusted.

Note that `LdapTemplate.search(...)` in this example returns only a list of names. To read DNs and multiple attributes, use an appropriate mapper or ODM.

## 8. When Is a Directory Appropriate, and When Is an RDBMS Appropriate?

| Use Case | Typically Appropriate Choice | Reason |
| --- | --- | --- |
| Looking up employee accounts, email, display names, groups | **Directory/LDAP** | Entries, groups, and directory access are already shared across identity systems |
| Centralized enterprise authentication | **Appropriate identity provider/directory** | Accounts, policies, and authentication methods are centrally managed; LDAP bind is just one capability |
| Storing orders and order line items | **RDBMS** | Relationships and transactions ensure business consistency |
| Recording payment/invoice transactions | **RDBMS** | Data constraints and ACID across multiple tables are required |
| Read-heavy, infrequently modified hierarchical directory | **Directory may fit well** | Queries by base, scope, attributes, and indexes |
| Large analytical reporting, joins, and aggregations | **RDBMS/warehouse** | SQL, `JOIN`, `GROUP BY`, and analytical tooling |
| Application needing both internal accounts and business data | **Combine both** | LDAP as the identity source; RDBMS holding business data linked via a stable identifier |

Do not choose LDAP just because you "need to store users"; a standalone application with few users may be well served by an RDBMS and an appropriate auth solution. Conversely, in an organization that already operates a directory/identity platform, copying all passwords and groups into SQL tables creates security and operational risks. **Your decision should be driven by integration requirements, identity policies, access permissions, volume, consistency needs, and operations.**

### Common Hybrid Architecture

```mermaid
flowchart LR
    U["Employee logs in"] --> I["Identity service / Authentication"]
    I --> L["Directory: account, groups, status"]
    I --> A["Application API"]
    A --> DB["RDBMS: orders, invoices, business data"]
    A --> L2["Directory search (when profile lookup is needed)"]
```

In the RDBMS, store a **stable identifier** to reference accounts rather than assuming a DN is a permanent ID. If profiles are replicated from the directory to the RDBMS for display purposes, you must establish sync rules and handle updates, renames, account deletions, and privacy constraints. A synchronization step across both systems does not automatically belong to a single transaction.

## 9. How Do LDAP and RDBMS Differ in Security?

LDAP is not automatically synonymous with "secure authentication." Using LDAP to look up users and using LDAP to verify credentials are **two separate tasks**.

- **Connections:** with unencrypted LDAP (`ldap://`), avoid sending simple bind passwords over untrusted networks. When security is needed, use **LDAPS (`ldaps://`)** or **StartTLS** over LDAP depending on directory support; verify server certificates and the trust chain.
- **Bind accounts:** grant least privilege needed for the task. An API that only searches the directory generally does not need permission to edit users or groups.
- **Passwords:** do not read `userPassword` and compare plaintext in the application. For authentication, use an identity provider/Spring Security LDAP architecture and an appropriate bind method.
- **Filters and DNs:** escape filter values via `LdapQueryBuilder` and construct DNs via `LdapNameBuilder` when accepting input. DN escaping and LDAP filter escaping are **two different sets of rules**.
- **Authorization:** schemas govern data structure; ACLs/policies govern **who can read/write**. An entry with a valid `objectClass` can still fail with an insufficient-permissions error.
- **Sensitive data:** directories may contain emails, phone numbers, permission groups, and organizational details; restrict queried attributes, logging, and data retention.

An RDBMS also requires TLS, secret management, role-based access control, and parameterized SQL; preventing SQL injection does not prevent LDAP filter injection. Each API has its own parameterization/escaping mechanism.

## 10. Common Misconceptions

**"Is LDAP a database like MySQL?"**  
LDAP is a protocol for operating on a directory. Directory servers store data and handle searches, but the entry/DN/schema model and LDAP queries differ from relational tables and SQL.

**"Is LDAP read-only and unable to write?"**  
Incorrect. LDAPv3 has Add, Modify, Delete, and ModifyDN. Write capability depends on directory ACLs and policies.

**"Does using LDAP mean you must use Active Directory?"**  
No. AD DS is one directory service implementation that supports LDAP. OpenLDAP and many other directory servers can also serve LDAP.

**"Is a DN like a primary key that never changes?"**  
A DN is a distinguished name within the tree and can change when its RDN is renamed or the entry is moved. Durable reference identifiers should be designed explicitly around appropriate attributes/server features.

**"Does using `LdapRepository` automatically give you full SQL pagination, JOINs, and transactions?"**  
No. Spring Data LDAP only provides features compatible with the LDAP model. Tree/filter queries and controls differ from RDBMS JOINs, OFFSETs, and transactions; the repository documentation explicitly notes that repository-level paging and sorting are not supported.

**"Does a successful bind mean I have permission to edit any entry?"**  
No. Bind establishes identity; directory ACLs control each scope and operation.

## 11. Practice Exercises and Self-Check

### Exercise 1 — Identify Components

Suppose a system consists of a Java Spring Boot application, an OpenLDAP server, and a PostgreSQL database. Identify which is the **protocol**, which is the **directory service**, and which is the **RDBMS**.

**Hint:** LDAP is the protocol the application uses to communicate with OpenLDAP; OpenLDAP is the directory server; PostgreSQL is the RDBMS. Spring Data LDAP is a Java library providing repositories and ODM, not an LDAP server.

### Exercise 2 — Reading DNs and Queries

Given DN `uid=mai,ou=people,dc=example,dc=org` and base `dc=example,dc=org`:

1. What is the user's RDN? What is the immediate parent entry?
2. If you use `ONELEVEL` scope with base `dc=example,dc=org`, will the query see `uid=mai`? Why?
3. Write a filter to find `uid=mai` with `objectClass=inetOrgPerson`.

**Hint:** The RDN is `uid=mai`; the parent is `ou=people,dc=example,dc=org`. `ONELEVEL` at the root only sees immediate children such as `ou=people`, not reaching `uid=mai`; use `SUBTREE` or base `ou=people,...`. The filter is `(&(objectClass=inetOrgPerson)(uid=mai))`.

### Exercise 3 — Choosing Where to Store Data

A sales system has 5,000 employees, organizational permission groups, and millions of orders. Which data do you store in the directory and which in the RDBMS? When an employee changes departments, how do you link data between the two sources?

**Hint:** The directory is suited for managing account/group information if the organization already uses one; the RDBMS is suited for orders, invoices, and transactions. Use a stable user identifier, design synchronization for changing attributes, and avoid treating DNs as immutable keys.

### Exercise 4 — Comparing CRUD

Suppose you need to update a user's `mail` and add that user to the `developers` group. Can these two operations on two LDAP entries be treated as a single multi-entry transaction with guaranteed rollback under standard LDAPv3?

**Hint:** No. Each LDAP request has its own outcome; you must handle step-by-step errors, retries, or complementary directory/application mechanisms.

## 12. Checklist Before Starting with Spring Data LDAP

- [ ] I can distinguish **LDAP (protocol)**, **directory server (service)**, and **RDBMS (relational/SQL)**.
- [ ] I understand entry structure, DN/RDN, DIT, `objectClass`, `MUST`/`MAY`, and schemas.
- [ ] I know the components of an LDAP search: **base DN, scope, filter, attributes**.
- [ ] I know LDAP supports Add/Modify/Delete/ModifyDN and has limitations on multi-entry transactions.
- [ ] I know `LdapRepository` maps ODM entries, while `LdapTemplate` provides detailed search/write APIs.
- [ ] I do not impose `JOIN`, `Pageable`, and JPA transaction assumptions onto LDAP repositories.
- [ ] I use filter/DN escaping, LDAPS/StartTLS, and least-privilege bind accounts.
- [ ] I choose directory vs. RDBMS based on business needs and design stable identifiers when integrating both.
- [ ] I have a test directory (embedded LDAP or test server) to verify DNs, schemas, connections, and permissions.

## Standards and Spring Documentation

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 4512 — LDAP: Directory Information Models (DN, RDN, DIT, schema)](https://www.rfc-editor.org/rfc/rfc4512.html)
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513.html)
- [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html)
- [RFC 2696 — LDAP Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696.html)
- [Spring Boot — LDAP Auto-configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap)
- [Spring LDAP — Repository (ODM, ID type, paging/sorting)](https://docs.spring.io/spring-ldap/reference/repositories.html)
- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP — LdapQueryBuilder and search](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
