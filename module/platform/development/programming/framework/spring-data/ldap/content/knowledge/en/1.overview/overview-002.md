# What is LDAP and Why Do Applications Need to Access a Directory Service?

When an organization has thousands of employees, devices, groups, and applications, the question "**who is this user, which department do they belong to, which groups are they in, and where can their information be found?**" arises across many systems. If each application maintains its own copy of the directory, problems quickly appear: inconsistent data, slow updates, difficulty managing departing accounts, and difficulty enforcing shared access rules.

**LDAP (Lightweight Directory Access Protocol)** is a standard protocol for **accessing and managing information in a directory service**. Applications use LDAP to find entries, read attributes, verify certain identity details, and, when granted permissions, create or update data in the directory. In Java, **Spring Data LDAP** helps perform these operations via `LdapRepository`, `LdapTemplate`, and a mechanism for mapping LDAP entries to Java objects.

This **Overview** lesson clarifies what problems LDAP solves, how directory data differs from a typical database, and why Spring applications need to connect to a directory. Deeper topics such as DNs, `objectClass`, schemas, filters, CRUD, TLS, and testing are introduced through examples sufficient to understand the big picture.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Accurately explain the nature of LDAP and distinguish between the **protocol**, the **directory server**, and **Spring Data LDAP**.
2. Read a simple directory tree and understand entries, DNs, RDNs, attributes, `objectClass`, and schemas.
3. State the core LDAP operations: bind, search, compare, add, modify, delete, and modify DN.
4. Identify scenarios where applications need to access a directory, as well as when a transactional business database is more appropriate.
5. Describe the flow Spring Boot → `LdapTemplate`/repository → LDAP server, along with key security and testing considerations.

## 2. LDAP Is the Protocol; the Directory Is the Data Storage Service

In technical terminology, three concepts should be kept distinct:

| Concept | Role | Example |
| --- | --- | --- |
| **LDAP** | The protocol clients use to communicate with a directory server: bind authentication, searching, and modifying entries. | LDAPv3, `SearchRequest` request. |
| **Directory server/service** | The system that stores the entry tree, enforces schemas and ACLs, and processes LDAP requests. | OpenLDAP, 389 Directory Server, Microsoft Active Directory Domain Services. |
| **Spring Data LDAP** | A Java library that abstracts LDAP entry access into templates/repositories and object mapping. | `LdapTemplate`, `LdapRepository`, `@Entry`. |

Saying "store data **in LDAP**" is a common shorthand; more accurately, data resides **in a directory server with an LDAP interface**. LDAP does not define a specific product, nor does it require every implementation to support the same schemas, attributes, or authorization rules.

Directories are optimized for data that is **frequently looked up, relatively infrequently changed, and hierarchically structured**: user directories, groups, organizational units, device information, service accounts, and certain identity attributes. It is especially useful when multiple applications need to share a common source of information.

For example, the same employee account can be looked up via the directory by a directory app, internal tools, an admin portal, and a login service instead of each application creating its own out-of-sync copy.

### LDAP Is Not Synonymous with a Login Service

LDAP includes a **bind** operation, which can be used to verify credentials. However, a directory can also simply be a **data source** queried by an application using a service account. Conversely, a modern login system might use OpenID Connect, SAML, or other mechanisms instead of letting applications access LDAP directly.

Being able to **find a user entry** does not prove the request sender owns that entry. And a **successful bind** does not automatically mean the caller is allowed to invoke every business API: the application still needs to check authorization.

## 3. Data Model: A Directory Tree Instead of Relational Tables

A directory contains many **entries**, arranged in a tree structure called the **Directory Information Tree (DIT)**. Each entry has a **Distinguished Name (DN)** and a set of attributes.

Example of a hypothetical company directory:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=groups
│   ├── cn=developers
│   └── cn=hr-readers
└── ou=services
    └── cn=directory-reader
~~~

The diagram shows shortened names at each node. The **full** DN of employee Lan is:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

Meaning of each part:

- `dc=example,dc=org`: the directory root corresponding to the example domain; `dc` stands for *domain component*.
- `ou=people`: the *organizational unit* branch containing users.
- `uid=lan`: the *relative distinguished name* (RDN) of Lan's entry, relative to its parent entry.
- Commas in a DN join RDNs from the **most specific entry** toward the **root**.

Each entry has a unique DN within its relevant namespace. **`uid` is not automatically unique across the entire directory** unless the schema or organizational rules enforce it; the DN is the actual unique identifier path. Moving an entry to another branch or changing its RDN can change its full DN.

### Entries, Attributes, and Values

A user entry might contain:

| Attribute | Example Value | Meaning |
| --- | --- | --- |
| `uid` | `lan` | Identifier name applications commonly use for lookups. |
| `cn` | `Lan Nguyen` | Display name (*common name*). |
| `sn` | `Nguyen` | Family name (*surname*). |
| `mail` | `lan@example.org` | Email address. |
| `ou` | `Engineering` | Department; whether it is stored on the entry depends on the schema. |
| `objectClass` | `top`, `person`, `organizationalPerson`, `inetOrgPerson` | Schema classes that the entry conforms to. |

LDAP supports both **single-valued** and **multi-valued** attributes, depending on schema definitions. For instance, an entry may have multiple `telephoneNumber` values or multiple values for a group attribute. Do not infer from an attribute's name that every directory uses the same syntax or constraints.

### `objectClass` and Schema Determine Valid Entries

In a directory, the **schema** defines attribute types, value syntaxes, matching rules, and `objectClass` definitions. Each `objectClass` specifies required (*MUST*) and optional (*MAY*) attributes and can inherit from another class. A class can be *structural*, *auxiliary*, or *abstract* under the LDAP schema model.

For `inetOrgPerson`, the classes in the inheritance chain typically include `top`, `person`, `organizationalPerson`, and `inetOrgPerson`. The `cn` and `sn` attributes are basic requirements of `person`; attributes like `uid` and `mail` may be used depending on the deployment's schema. Not every login entry uses `inetOrgPerson`; Active Directory has its own class/attribute model.

Example of an entry represented in **LDIF (LDAP Data Interchange Format)**:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
~~~

LDIF is a **text-based data interchange format**, not a query protocol. When importing LDIF into a real directory, the parent entry must exist, the schema must match, and the connecting account must have permission to create entries. The data above is purely illustrative, not real user information.

## 4. What Problems Do LDAP Operations Solve?

Applications interact with a directory using protocol-level operations, after which the server enforces schemas and access rules.

| Operation | Purpose | Business Example |
| --- | --- | --- |
| **Bind** | Establishes an authenticated identity on the LDAP connection. | A service account logs in to perform lookups; attempting a bind with a user's DN to verify a password. |
| **Search** | Finds entries in a branch using a filter and selects attributes to return. | Find `uid=lan` in `ou=people` and retrieve `cn`, `mail`. |
| **Compare** | Asks the server whether an attribute matches a given value. | Check a matching condition supported by the server. |
| **Add** | Creates a new entry under a DN. | Provision a new employee profile. |
| **Modify** | Adds/deletes/replaces attribute values on an entry. | Update a display name or phone number. |
| **Delete** | Deletes an entry, subject to server constraints. | Remove a test entry when no longer needed. |
| **Modify DN** | Changes the RDN and/or moves an entry depending on server capabilities. | Change the managing branch of an entry. |

In a Spring Data LDAP application, **read/search** and **CRUD** operations appear via repository APIs or `LdapTemplate`. Not every application should have write permissions; in many cases, a restricted read-only account is sufficient.

### A Search Is Defined by Three Factors

An LDAP query is not simply "SELECT from a table". It has at least three key factors:

1. **Search base DN:** which branch to start searching from, e.g., `ou=people,dc=example,dc=org`.
2. **Search scope:** only the base entry (`base`), immediate child entries (`one-level`), or the entire subtree (`subtree`).
3. **Search filter:** attribute matching criteria, e.g., `(uid=lan)` or `(&(objectClass=inetOrgPerson)(ou=Engineering))`.

You can limit which attributes are returned (fetching only `cn`, `mail`) and set result-size or time limits. Search scope and filters determine both correctness and performance, especially when an organization has hundreds of thousands of entries.

~~~text
Base:   ou=people,dc=example,dc=org
Scope:  subtree
Filter: (&(objectClass=inetOrgPerson)(uid=lan))
Return: dn, cn, mail
~~~

LDAP filters have their own syntax: `&` is AND, `|` is OR, `!` is NOT. For example, `(uid=*)` finds entries that have the `uid` attribute; it is not a query looking for a `uid` value equal to the literal character "*". With user-supplied input, you must **escape filter values** according to LDAP rules to avoid altering the meaning of the query.

## 5. Why Do Applications Need to Access a Directory Service?

### 5.1. Centralized Directory, More Consistent Data

An internal application needs to display colleague contact information. Instead of asking employees to re-enter their full name, email, department, and account status, the application can look up the entry in the directory.

**Scenario:** When an employee transfers from Engineering to Support, the change is updated at the directory's management source; lookup applications can then see the new value according to the system's sync/read policy. In practice, the original source of truth may be an HRIS, with the directory serving as a synchronized replica or an intermediary service. Do not assume LDAP is always the ultimate source of truth for every attribute.

### 5.2. Group and Membership Lookups for Authorization

An application may need to know which groups a user belongs to, such as `cn=developers` or `cn=hr-readers`. A directory may store group–member relationships using attributes such as `member`, `uniqueMember`, or server-specific mechanisms.

Finding membership **only provides input for authorization policies**. The application must map groups to authorities/roles and enforce permissions on the corresponding operations; do not treat mere group membership as full access. With Active Directory, nested groups and membership evaluation may require specialized query mechanisms.

### 5.3. Supporting Authentication When Designing Login Systems

Some systems use **LDAP bind authentication**: find the user's DN by username, attempt a bind with the password provided by the user, and let the directory decide whether the credentials are valid. Other architectures use a central identity provider communicating with the directory; the application receives tokens via OpenID Connect instead of directly handling LDAP passwords.

**Key takeaway:** Spring Data LDAP primarily handles **entry access**. If you need to protect HTTP endpoints, manage login sessions, create principals, and check roles, use the appropriate authentication/authorization mechanisms of **Spring Security**. A query like `findByUid("lan")` only tells you the entry exists—it does not authenticate the request caller.

### 5.4. Provisioning, Updating, and Account Lifecycle Management

Admin tools can create entries when new employees join, update attributes, manage status or groups, and delete or disable accounts when users leave. These operations typically require:

- Approval workflows, data validation, and auditing.
- Narrowly scoped LDAP write permissions matching the exact branches and operation types.
- Validation against directory schemas and constraints.
- Error-handling and synchronization strategies between the directory and source systems.

Do not open up broad CRUD permissions to all users merely because a repository exposes `save` or `delete` methods.

### 5.5. Integrating Systems with an Existing Directory

Many enterprises have long used a directory to manage identities, devices, and groups. When building a new Java application, LDAP provides a direct way to integrate with the existing structure rather than creating a parallel account system. This interoperability is a practical reason to choose Spring Data LDAP for administration and lookup applications.

## 6. How Does LDAP Differ from a Relational Database?

Both an LDAP directory and a relational database can store information, but they are designed with different usage expectations.

| Criterion | Directory via LDAP | Relational Database |
| --- | --- | --- |
| Model | Entries in a DN tree, attributes following an LDAP schema. | Tables, rows, columns, and key relationships. |
| Querying | Search base, scope, LDAP filter, attribute list. | SQL, joins, aggregates, transactions. |
| Typical use cases | Directories, users, groups, identity lookups. | Orders, payments, transactions, reports, business data. |
| Writes | Supports Add/Modify/Delete, though many systems are primarily read-heavy. | Typically supports write-intensive workflows and complex transactions. |
| Consistency and transactions | Depends on LDAP implementation, replication, and operation; no default RDBMS-style multi-entry transactions. | Typically provides ACID transactions according to database capabilities. |
| Access control | Server ACLs on entries/attributes plus application policies. | Database privileges on schemas/tables/rows plus application policies. |

For example, data like `uid=lan` and the `developers` group are reasonable candidates for directory lookups. However, **orders, shopping carts, transaction histories, and summary reports** generally belong in a business database. Do not use LDAP to store all data just because the application already has an LDAP connection.

A practical architecture might use **LDAP for identities/directories**, **Spring Security for API access**, and **PostgreSQL/MySQL for business data**. Some systems also add caches or intermediary services; in that case, refresh intervals and stale-data handling must be clearly defined.

## 7. How Does Spring Data LDAP Help Java Applications?

Without an abstraction layer, a Java application would work directly with **JNDI** and low-level LDAP APIs: creating connections/contexts, building filters, searching for entries, and reading attributes. Spring LDAP provides `LdapTemplate` to reduce boilerplate; Spring Data LDAP adds an **entity + repository** model so entry access mirrors standard Spring Data programming.

~~~mermaid
flowchart LR
    A["Java Controller / Service"] --> B["Spring Data LDAP: LdapRepository"]
    A --> C["Spring LDAP: LdapTemplate"]
    B --> D["LdapContextSource"]
    C --> D
    D --> E["LDAP server"]
    E --> F["DIT: users, groups, devices"]
~~~

In this diagram, `LdapContextSource` manages connection details: URL, base DN, and bind identity. Repositories and templates are **two ways to access data over the same LDAP protocol**; which one fits best depends on the problem.

### 7.1. Connection Configuration in Spring Boot

Add the starter to your Spring Boot project (for example, Gradle Kotlin DSL):

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

Example `application.yml`:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE_DN:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Three groups of settings determine the connection:

- **URL:** `ldaps://ldap.example.org:636` points to the host, protocol, and port.
- **Base DN:** `dc=example,dc=org` is the default root for relative DNs when the application performs operations.
- **Bind DN and password:** credentials of the service account, e.g., `cn=directory-reader,ou=services,dc=example,dc=org`, used to query entries permitted by ACLs.

The `LDAP_BIND_PASSWORD` parameter must be supplied from the deployment environment or a secret manager; never store real passwords in Git. The example only works when the corresponding server, schema, account, and permissions have been prepared.

**Note:** An `ldaps://` URL uses TLS immediately upon connecting; a plain `ldap://` URL does not guarantee encryption. StartTLS over `ldap://` requires a separate connection/TLS-upgrade strategy and does not activate automatically merely from setting the URL.

### 7.2. Mapping an LDAP Entry to a Java Object

Suppose the directory contains `inetOrgPerson` entries under `ou=people`, with `uid`, `cn`, and `sn`. A simple entity:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
    public String getSurname() { return surname; }
}
~~~

**Understanding the annotations:**

- `@Entry` indicates which entry type the class corresponds to and under which relative branch it resides.
- `@Id` is declared using `org.springframework.ldap.odm.annotations.Id` on a DN field of type `javax.naming.Name`, not the JPA annotation.
- `@Attribute` maps an LDAP attribute to a Java field.
- If `spring.ldap.base=dc=example,dc=org`, `@Entry(base = "ou=people")` targets the `ou=people,dc=example,dc=org` branch.

The entity must match the actual directory schema. For Active Directory, do not assume a user entry has all the object classes and attributes shown in the `inetOrgPerson` example above.

### 7.3. Looking Up Data with a Repository

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    Optional<PersonEntry> findByUid(String uid);
}
~~~

In a service:

~~~java
import org.springframework.stereotype.Service;
import java.util.Optional;

@Service
public class PeopleDirectoryService {
    private final PersonRepository people;

    public PeopleDirectoryService(PersonRepository people) {
        this.people = people;
    }

    public Optional<String> displayNameOf(String uid) {
        return people.findByUid(uid).map(PersonEntry::getCommonName);
    }
}
~~~

The application can call `displayNameOf("lan")` to retrieve the display name. Finding an entry **does not mean** the caller has proven the identity `lan`. If the result is exposed over an API, authentication/authorization must be checked at the appropriate application layer before allowing reads.

### 7.4. Flexible Queries with `LdapTemplate`

When you need explicit control over filters and search scope, `LdapTemplate` lets you fine-tune the query:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class PeopleSearchService {
    private final LdapTemplate ldap;

    public PeopleSearchService(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public List<String> searchNames(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .where("uid").is(uid);

        return ldap.search(
            query,
            (AttributesMapper<String>) attrs ->
                String.valueOf(attrs.get("cn").get())
        );
    }
}
~~~

`where("uid").is(uid)` builds the filter and handles escaping values appropriately. Avoid directly concatenating untrusted input into `"(uid=" + uid + ")"`, as this can cause **LDAP filter injection**. When building DNs from dynamic values, use a DN API such as `LdapNameBuilder` to escape RDNs; escaping for **filters** and escaping for **DNs** are two separate concerns.

Repositories fit common CRUD/queries based on an entity model; `LdapTemplate` offers greater flexibility for customized queries. Both must obey server schemas, base DNs, ACLs, filters, and operational limits.

## 8. Connection Accounts, User Authentication, and Access Permissions

A common pattern uses a **read-only service account** for data queries:

~~~text
HTTP Client
    |
    v
Spring Application (checks request authorization)
    |
    +-- Repository / LdapTemplate
          |
          +-- bind: cn=directory-reader,ou=services,dc=example,dc=org
          |
          +-- search: ou=people,dc=example,dc=org
                |
                +-- LDAP server checks ACLs of the bound account
~~~

The LDAP server enforces operation permissions based on the **currently bound identity**. Having a user `lan` logged into the application **does not automatically** cause repository operations to execute under `lan`'s DN. In a real system, both layers must be protected:

1. **Application-level authorization:** which data is the HTTP caller allowed to view or edit?
2. **Directory-level ACLs:** which entries and attributes is the LDAP connection account allowed to read or modify?

If LDAP is needed to verify user passwords, architectures typically use a dedicated authentication component such as **Spring Security LDAP authentication**. Never read `userPassword` yourself and compare strings; many servers forbid reading this attribute and enforce their own password storage and account-lockout policies.

### Secure Practices from the Start

- **Encrypt communication:** prefer LDAPS with valid certificates or explicitly configured StartTLS; verify hostnames and trust the appropriate CAs.
- **Manage secrets:** use environment variables or a secret manager and restrict read access; never write passwords into logs, committed example files, or command-line arguments containing passwords.
- **Least privilege:** grant the service account only the operations, branches, and attributes it needs; consider separate accounts for reading and writing.
- **Safe queries:** use query builders and DN-building APIs, and avoid concatenating filter/DN strings directly from untrusted input.
- **Control load:** specify narrow search bases, limit result counts and timeouts, and use paging or appropriate APIs when reading large datasets.
- **Protect personal data:** return only attributes required by business logic, enforce authorization in APIs/services, and never assume every directory attribute is public.

## 9. Verifying the Directory Independently Before Writing Code

To verify the environment, you can use the OpenLDAP client command-line utility `ldapsearch`. Example against a test directory:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan))" dn uid cn mail
~~~

Explanation:

- `-H` sets the server URL; `-D` provides the bind DN of the service account.
- `-W` prompts for the password interactively; avoid placing passwords directly on the command line.
- `-b` selects the search base; `-s sub` searches the entire subtree.
- The filter argument narrows results; the trailing list asks the server to return `dn`, `uid`, `cn`, and `mail` if permitted.

If the output finds:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
uid: lan
cn: Lan Nguyen
mail: lan@example.org
~~~

then you have proven **the service account can access that entry with the chosen base and filter**. This **is not yet** verification of `lan`'s login password, nor does it prove Spring Security allows an API caller to view the data.

To test queries safely, use a test directory with clear permissions. Avoid running Add/Modify/Delete against an organizational directory without an approval process and isolated test data.

### First Errors to Check

| Symptom | Possibilities to Check | Priority Inspection |
| --- | --- | --- |
| Unable to connect | Wrong host, port, DNS, firewall, or server down. | LDAP URL/port, network connectivity. |
| `SSLHandshakeException` | Truststore/CA, server certificate, or invalid hostname. | TLS configuration and JVM CA truststore. |
| LDAP result code `49` | Bind DN, password, or account policy. | Test bind independently with `ldapsearch -W`. |
| LDAP result code `32` | Base DN or target DN does not exist or wrong branch. | Verify DN tree and relative base. |
| LDAP result code `50` | Bound identity lacks sufficient permissions. | Server ACLs on branch/attribute/operation. |
| Valid query returns empty | Search base, scope, filter, schema, or ACL hiding data. | Run the same base/filter with `ldapsearch`; check attributes. |
| Java object missing fields | Wrong attribute name, ACL hiding attributes, or entity mapping mismatching schema. | Inspect LDIF output and `@Attribute` annotations. |

LDAP implementations and policies vary; the same issue may produce slightly different error messages. Moreover, `ldapsearch` succeeding does not guarantee the JVM trusts the same LDAP certificate, since the two tools may use different truststores.

## 10. When Should and Shouldn't an Application Connect Directly to LDAP?

**Consider direct LDAP access when:** an internal application needs to read entries, attributes, or groups from an existing directory; well-authorized entry administration workflows are needed; or you want Java repositories to search by DN and LDAP filters.

**Consider an intermediary service or another system when:** a public-facing application is not allowed to connect directly to the internal network, multiple directory sources must be merged, complex data rules must be applied, or you only need "single sign-on" where an identity provider already supports OIDC/SAML. For transactional data requiring multi-table relationships, joins, and transactions, a business database is usually a better fit.

Direct access means the application must manage connection configuration, timeouts, secrets, TLS, ACLs, and directory schema changes. An intermediary API can centralize those responsibilities, though it also requires its own authorization and reliability design.

## 11. Scenario Exercise

A company has a directory under `dc=company,dc=internal`, consisting of three branches:

~~~text
ou=staff,dc=company,dc=internal
ou=teams,dc=company,dc=internal
ou=services,dc=company,dc=internal
~~~

An internal application wants to display employee names/emails, look up group members, and allow administrators to update phone numbers. The service account `cn=directory-reader,ou=services,dc=company,dc=internal` only has read permissions.

1. Give three reasons why this application can use LDAP instead of storing its own contact directory.
2. For entry `uid=an` under `ou=staff`, write the full DN and choose a search base to find that entry.
3. If using `spring.ldap.base=dc=company,dc=internal`, what value should be passed to `LdapQueryBuilder.query().base(...)` to search for employees?
4. Can the `directory-reader` account be used for the admin feature to update phone numbers? What conditions are required?
5. If the repository finds entry `uid=an`, can we conclude that the HTTP caller is authenticated as `an`? Explain.
6. If a user enters a `uid` containing special characters in an LDAP filter, how should the API construct the query?

**Suggested Answers:**

1. It provides a centralized directory source, enables data reuse across multiple applications, and leverages existing group/organizational unit data.
2. DN `uid=an,ou=staff,dc=company,dc=internal`; the search base can be `ou=staff,dc=company,dc=internal` with an appropriate scope.
3. Pass the relative base `ou=staff`, because `dc=company,dc=internal` is already configured in `spring.ldap.base`.
4. Not sufficient: a read-only account cannot perform writes. You need an authorized business workflow in the application and a connection identity granted appropriately scoped write ACLs by the LDAP server, plus schema validation and auditing.
5. No. The query only confirms that the data exists; authenticating the caller must happen through an independent login mechanism.
6. Use a query builder such as `where("uid").is(uid)` to escape filter values; never concatenate filter strings from input.

## 12. Knowledge Summary

LDAP is a **standard protocol for accessing a hierarchically structured directory**. Applications need LDAP when looking up or managing shared information such as users, groups, and identity attributes from a directory service.

Mastering **entry → DN/RDN → attribute/objectClass/schema → bind/search/CRUD → base DN/filter/ACL** will help you understand practical operations. **Spring Data LDAP** provides repositories and templates to bring those operations into Java applications, while **Spring Security** handles HTTP authentication and authorization when required.

Before writing a repository, confirm the directory being used, the DN branches to access, the actual schema, bind identity, ACL permissions, TLS connection, and data purpose. That is the foundation for building correct and secure Spring Data LDAP applications.

### References

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514)
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/)
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/)
