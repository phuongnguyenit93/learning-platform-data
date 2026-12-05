# Distinguishing LDAP from Relational Databases and Authentication Systems

When building an internal application, we often encounter three requirements: looking up employee information, storing business data, and letting users log in. All three requirements may involve the same user, yet they do not necessarily belong to the same technology. Understanding this boundary helps you choose where to store data, design authentication flows, and use **Spring LDAP** for the right purpose.

For example, in an enterprise, a centralized directory stores names, emails, and departments; a sales system stores orders in PostgreSQL; and a single sign-on (SSO) portal authenticates employees and issues login sessions. A Java application can use **Spring LDAP** to look up the directory, JDBC/JPA to work with PostgreSQL, and Spring Security with OpenID Connect for login. These components complement one another rather than being mutually exclusive.

## 1. Three Concepts Belonging to Three Different Layers

| Concept | Essence | Primary Question It Solves | Example |
| --- | --- | --- | --- |
| **LDAP** (Lightweight Directory Access Protocol) | Protocol for accessing and modifying data in a directory service | "Where is the entry for the employee with this ID? Which groups does the employee belong to?" | Sending LDAP requests to OpenLDAP or Active Directory Domain Services |
| **Relational Database** (RDBMS) | Data management system organized by tables, relations, and SQL queries | "Which orders belong to this customer? Which tables must a transaction update?" | PostgreSQL, MySQL, SQL Server |
| **Authentication system / Identity Provider** (IdP) | Component that verifies identity and typically manages login workflows | "Who is this user, have they logged in validly, and what proof does the application receive?" | An OpenID Connect-capable IdP, Kerberos system, or enterprise login service |

**Common pitfall:** LDAP is a **protocol**, while an *LDAP directory/server* is the directory service implementing that protocol. A directory service actually stores data using entries, attributes, and a hierarchical tree; it can support authentication via **bind**. However, merely having an LDAP server does not mean you have all the features of a modern login platform, such as browser-based SSO, MFA, session management, or token issuance.

Similarly, an RDBMS can store a user table with hashed passwords, and an IdP can fetch user information from LDAP or a database. Therefore, you should distinguish **where identities are stored**, **how identities are verified**, and **how the application consumes the authentication result**.

## 2. Data Model: Entry Tree vs. Relational Tables

### 2.1. LDAP Directory Service

An LDAP directory organizes data into a **Directory Information Tree (DIT)**. Each node is an **entry**, with a **Distinguished Name (DN)** that uniquely locates it in the tree and a set of *attributes*. A **Relative Distinguished Name (RDN)** is the component that distinguishes an entry from sibling entries under the same parent. **objectClass** values determine which attribute types are required or permitted according to the server's schema.

Illustrative data example in LDIF format:

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: cn=editors,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: editors
member: uid=linh,ou=people,dc=example,dc=org
~~~

Here, `uid=linh,ou=people,dc=example,dc=org` is a user's DN; `uid=linh` is the RDN; `mail` is an attribute; and `groupOfNames` represents a group holding member DNs via the `member` attribute. Root entries such as `dc=example,dc=org` are assumed to exist already. This is illustrative data, not a ready-to-run configuration for every server.

An LDAP attribute can have multiple values—for example, an entry with multiple phone numbers. How groups are stored also varies across products: some use `member`, `uniqueMember`, `memberUid`, or a derived attribute `memberOf`. In particular, **`memberOf` is not guaranteed to exist on every LDAP server**. Schema, permissions, and extensions determine how it works in practice.

### 2.2. Relational Database

The same information can be represented as tables:

~~~sql
CREATE TABLE employee (
    id BIGINT PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    email VARCHAR(320)
);

CREATE TABLE app_group (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL
);

CREATE TABLE employee_group (
    employee_id BIGINT REFERENCES employee(id),
    group_id BIGINT REFERENCES app_group(id),
    PRIMARY KEY (employee_id, group_id)
);
~~~

In an RDBMS, records are joined through keys and relations; queries typically use `JOIN`, `GROUP BY`, aggregations, and transactions. An RDBMS excels at business data requiring referential integrity and multi-table updates within a single transaction.

| Aspect | LDAP Directory Service | RDBMS |
| --- | --- | --- |
| Data unit | Entry with DN and attributes | Row in a table, with columns and keys |
| Organization | Hierarchical DIT tree | Tables linked via keys |
| Identifier | DN locating the entry in the tree | Primary key identifying a row |
| Querying | Base DN, search scope, LDAP filter, requested attributes | SQL, `WHERE` clauses, `JOIN`, aggregations |
| Modification | Add, modify attributes, delete, rename/move entry | `INSERT`, `UPDATE`, `DELETE`, transactions |
| Constraints | LDAP schema and server rules; DN links depend on implementation | Primary keys, foreign keys, `CHECK`, transaction mechanisms |
| Common usage pattern | Reading and looking up identities, org structure, groups | Business data, complex relationships, reporting, and transactions |

**Do not infer** that LDAP cannot write data or that an RDBMS is unsuitable for read-heavy workloads. Both support searching and updating. The difference lies in **the data model, protocol, and query patterns each is optimized for**, not that one system is read-only and the other is write-only. Capabilities such as multi-entry transactions, referential constraints, or replica synchronization depend on the specific LDAP product.

## 3. Comparing How Searches Work

Suppose an application needs to retrieve the name and email of the employee with `uid=linh`.

With LDAP, you must specify the **base DN**, **search scope**, **filter**, and **attributes to return**:

~~~text
Base DN: ou=people,dc=example,dc=org
Scope:   SUBTREE
Filter:  (&(objectClass=inetOrgPerson)(uid=linh))
Attrs:   cn, mail
~~~

In the filter, `&` means AND; only entries matching both conditions are returned. Scope `SUBTREE` searches the entire subtree under the base; `ONELEVEL` checks only immediate children; `OBJECT` checks only the specified entry itself. To search employees by surname, department, or group, you must know the actual attributes and schema provided by the server.

A roughly corresponding SQL query:

~~~sql
SELECT display_name, email
FROM employee
WHERE username = :uid;
~~~

The two queries share a similar goal, but **LDAP search is not SQL**. LDAP filters do not support `JOIN` or `GROUP BY` the way SQL does. When you need to combine directory data with orders, application permissions, or transaction history, an application typically looks up identity via LDAP and processes business data in an RDBMS.

When writing application code, **never concatenate user input directly into an LDAP filter or DN**. Characters like `*`, `(`, `)`, `\`, and NUL have special meaning in filter syntax; unsafe string concatenation can cause **LDAP injection**. Always use filter- and DN-building APIs with proper escaping; DN escaping and filter escaping are two distinct concerns.

## 4. How Does Authentication Differ from Directory Lookup?

**Directory lookup** retrieves entry data; **authentication** verifies that a user has provided valid credentials; **authorization** decides what the user is permitted to do. They often appear together, yet they are not equivalent.

### 4.1. Direct Authentication via LDAP Bind

A typical LDAP login flow consists of these steps:

1. The application uses a connection granted minimal lookup permissions to find the account's DN by user identifier (e.g., `uid`).
2. The application attempts to **bind** to the LDAP server with the resolved DN and the user-entered password over a certificate-verified TLS channel.
3. The LDAP server returns the bind result. The application handles success/failure according to its security policy.
4. If login succeeds, the application determines access permissions, creates a session, or hands the result to the appropriate security component.

The example above describes **simple bind** with DN/password; LDAP also supports SASL mechanisms and other authentication policies. Looking up the DN with a service account is only needed when the application does not already know the DN; not every architecture requires that step.

**Never read the `userPassword` attribute and compare it yourself against the entered password.** The server may forbid reading that attribute, or store values in its own format. In standard LDAP login, the server performs the verification during bind. The bind outcome must also be evaluated alongside account status, access permissions, and system policies.

### 4.2. Authentication via an Identity Provider and SSO

A modern IdP typically provides centralized login, MFA, account policies, and application-facing login protocols. With **OpenID Connect (OIDC)**, the application can redirect the user to the IdP, receive the login flow result, and validate the **ID token** against protocol requirements (such as signature, issuer, audience, and expiration). The application then manages sessions or handles tokens according to its chosen architecture.

An IdP may query LDAP in the backend to find users or verify credentials, yet **the browser and application typically communicate with the IdP over OIDC/SAML rather than sending LDAP searches directly**. LDAP, OIDC, and SAML operate at different protocol layers. OAuth 2.0 is primarily an **authorization framework**; OIDC adds an identity authentication layer on top of OAuth 2.0.

~~~mermaid
flowchart TD
    U["User"] --> APP["Spring Application"]
    APP -->|"Look up profile/groups via Spring LDAP"| DIR["LDAP Directory Service"]
    APP -->|"SSO login via OIDC"| IDP["Identity Provider"]
    IDP -.->|"May look up or verify identity"| DIR
    APP -->|"Read, write business data"| DB["RDBMS"]
~~~

The diagram shows three integration paths serving three needs. It does not require the IdP to use LDAP; many IdPs use their own user store, LDAP, or multiple combined sources.

### 4.3. Authorization Does Not Automatically Come from LDAP

An entry may belong to the group `cn=editors,ou=groups,dc=example,dc=org`, yet that does **not automatically allow** the user to edit articles in every application. The application must map groups to specific permissions, such as `ROLE_EDITOR`, and enforce those permissions at endpoints or in business logic. You must also consider nested groups, sync latency, and how the server represents membership if those traits exist in your environment.

You should also distinguish **Active Directory Domain Services (AD DS)** from **LDAP**: AD DS is Microsoft's directory service that supports LDAP for data access; an Active Directory environment can also use Kerberos and other mechanisms for authentication. Therefore, "logging in with AD" does not mean all communication uses LDAP.

## 5. Where Does Spring LDAP Sit in a Spring Architecture?

In the Spring ecosystem, **Spring LDAP** provides APIs to connect to and interact with an LDAP directory in Java:

| Component | Responsibility |
| --- | --- |
| `ContextSource` (typically `LdapContextSource`) | Configures how to create LDAP contexts, server URL, base DN, and connection credentials |
| `LdapTemplate` | Executes search, bind, modify, unbind, rename, and directory operations, reducing JNDI boilerplate |
| `LdapClient` | Fluent-style API for LDAP operations in Spring LDAP versions that support it |
| LDAP ODM | Maps LDAP entries and attributes to Java objects when the data model fits |
| Spring Security | Integrates authentication, sessions, and authorization; can use LDAP or OIDC depending on requirements |

Example of a service using `LdapTemplate` to look up emails by `uid`:

~~~java
import java.util.List;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public class EmployeeDirectoryService {
    private final LdapTemplate ldapTemplate;

    public EmployeeDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findEmails(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(query, (AttributesMapper<String>) attrs -> {
            Attribute mail = attrs.get("mail");
            return mail == null ? null : (String) mail.get();
        });
    }
}
~~~

The example assumes `LdapContextSource` is already configured with base DN `dc=example,dc=org`, so `ou=people` in the query is a **relative path**. The query builder expresses search criteria without manually concatenating `uid` into a filter string. In production systems, return a DTO instead of allowing `null` elements in a list, and handle missing entries, missing data, access rights, and connection errors.

The snippet above **only looks up information**. It does not prove the user is logged in, nor does it establish a security session. When LDAP authentication is needed, use Spring LDAP's authentication capabilities or integrate **Spring Security LDAP**; when web SSO is needed, Spring Security is typically integrated with OIDC according to enterprise policy.

For real-world connections, consider **LDAPS or StartTLS**, server certificate verification, limiting lookup account permissions, timeouts, connection controls, and protecting personal data. Pooling must be configured for the usage context—in particular, avoid improperly reusing a connection bound with an end-user identity. Never place passwords in logs or embed them directly in commands or connection strings.

## 6. When to Choose Which Solution?

Suppose an enterprise operates an HR portal, an ordering system, and multiple web applications:

| Need | Component to Consider | Reason |
| --- | --- | --- |
| Shared employee directory: DN, email, unit, groups | LDAP directory service | Fits directory structure and centralized attribute lookups |
| Orders, payments, inventory needing transactions and reports | RDBMS | Fits business relations, SQL, constraints, and transactions |
| Employees logging in once across multiple apps | OIDC- or SAML-capable IdP | Provides SSO flows and application identity mechanisms |
| Java backend needing to read current department or groups from directory | Spring LDAP | Communicates with the directory service via LDAP APIs |
| Application needing to enforce "can approve orders" permission | Authorization rules in the app or policy service | Business permissions cannot be inferred solely from LDAP bind capability |

A common architecture is **LDAP manages employee data → IdP uses that identity source when needed → applications receive login results via OIDC → applications use an RDBMS for business data**. Spring LDAP only needs to appear in services that must read or manage LDAP entries directly.

## 7. Misconceptions to Avoid

1. **"LDAP is a kind of SQL database."** Wrong at the model level: LDAP is a directory access protocol, whereas an RDBMS uses tables and SQL; you cannot translate arbitrary SQL statements into LDAP filters.
2. **"If you have LDAP, you don't need a login system."** Inaccurate: LDAP bind can participate in authentication, but an SSO solution usually also needs an IdP, tokens, sessions, and security policies.
3. **"Finding a user in LDAP means they are authenticated."** Wrong: search returns entry data; it does not prove the person entering a username knows the password or holds a valid session.
4. **"Having `memberOf` automatically grants permissions in every app."** Wrong: that attribute may not exist; even when it does, the application must still verify and map it to business permissions.
5. **"Spring LDAP replaces Spring Security."** No: Spring LDAP operates on directories; Spring Security provides the authentication and authorization framework for Spring applications.
6. **"Simple bind can be done over an unencrypted connection."** Do not do this: credentials can be exposed. Configure TLS properly, verify certificates, and never silently fall back to an unprotected connection.

## 8. Short Design Exercise

**Scenario:** A company has 30 internal applications and already manages employee profiles in LDAP. Employees want single sign-on; each application has its own transactional data and its own authorization rules.

**Question:** Where should employee profiles, transactions, login, and business permissions live?

**Suggested solution:**

- Keep shared directory information centralized in the **directory service**, and use Spring LDAP in backends that genuinely need to query entries/groups.
- Use an **SSO-capable IdP** as the unified login entry point; the IdP can integrate with LDAP as a user source.
- Store **transactions and business relationships** in the RDBMS of each application or data-owning service.
- Enforce **business permissions** in the application or policy service; use LDAP groups only as an input source to map when appropriate.
- Place LDAP connections under TLS and control service accounts, read permissions, and error handling so directory lookups never leak data.

Self-check: if the application successfully looks up `uid=linh` but the user's bind fails, should a login session be opened? **No.** If the bind succeeds but the user lacks order-approval permission, should the order-approval API be allowed? **No.** These two cases highlight that **lookup**, **authentication**, and **authorization** are three separate decisions.
